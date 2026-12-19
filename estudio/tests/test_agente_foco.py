"""Corrida enfocada del agente: la que dispara subir una cotización.

El modelo es un borde externo: se reemplaza por motores falsos (y un reloj falso para medir
la latencia simulada). Nada sale a la red.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from conftest import LICITACION
from fastapi import FastAPI
from fastapi.testclient import TestClient
from nextbrick_estudio import agente, agente_foco
from nextbrick_estudio.agente_herramientas import NOMBRES, NOMBRES_FOCO, Herramientas
from nextbrick_estudio.agente_modelo import Llamada, MotorAnthropic, MotorOpenAI, Turno
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.modelos import ValorUF
from nextbrick_estudio.repositorio import RepositorioMemoria
from nextbrick_estudio.servicio import Servicio

BASE = "/api/estudio"
URL_SUBIDA = f"{BASE}/licitaciones/{LICITACION}/cotizaciones"
URL_AGENTE = f"{BASE}/licitaciones/{LICITACION}/agente"
EJEMPLO = Path(__file__).resolve().parents[1] / "ejemplos" / "cotizacion-ejemplo.csv"
OFERENTE = "Montajes Quebrada Verde"
CLAVES_SUBIDA = {"oferente", "partidas_leidas", "reemplazada", "avisos_lectura",
                 "hallazgos_nuevos", "corrida_agente",
                 "version", "version_anterior", "ronda",
                 "rut_valido", "aviso_rut"}  # claves nuevas


class MotorRegistro:
    """Motor falso que siempre pide una herramienta inocua y nunca termina."""

    proveedor = "openai"
    modelo = "falso"

    def __init__(self, system: str, pedido: str, specs: tuple[dict, ...],
                 llamada: Callable[[], Llamada]) -> None:
        self.system, self.pedido = system, pedido
        self.nombres = tuple(s["name"] for s in specs)
        self.turnos = 0
        self._llamada = llamada

    def turno(self, resultados: list, timeout: float) -> Turno:
        self.turnos += 1
        return Turno("", (self._llamada(),))


def _app(servicio: Servicio, fabrica: Any) -> TestClient:
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None, fabrica_motor=fabrica,
                                    limite_subidas=LimitePorIP(maximo=100),
                                    limite_agente=LimitePorIP(maximo=100)), prefix=BASE)
    return TestClient(app)


def _subir(cliente: TestClient, oferente: str = OFERENTE):
    return cliente.post(URL_SUBIDA, data={"oferente": oferente},
                        files={"archivo": ("cotizacion.csv", EJEMPLO.read_bytes(), "text/csv")})


@pytest.fixture
def servicio(uf: ValorUF) -> Servicio:
    return crear_servicio_demo(uf=uf, repo=RepositorioMemoria())


@pytest.fixture
def motores() -> list[MotorRegistro]:
    return []


@pytest.fixture
def cliente_modelo(servicio: Servicio, motores: list[MotorRegistro]) -> TestClient:
    def llamada() -> Llamada:
        return Llamada("k", "precio_historico", {"motivo": "m", "codigo": "NB-RSE-ACE-100",
                                                 "region": "05"})

    def fabrica(system: str, pedido: str, specs: tuple[dict, ...]) -> MotorRegistro:
        m = MotorRegistro(system, pedido, specs, llamada)
        motores.append(m)
        return m

    return _app(servicio, fabrica)


# --- la subida dispara una corrida enfocada ------------------------------------------------


def test_subida_corre_el_agente_enfocado_con_tope_bajo(cliente_modelo: TestClient,
                                                      motores: list[MotorRegistro]) -> None:
    r = _subir(cliente_modelo)
    assert r.status_code == 200, r.text
    corrida = r.json()["corrida_agente"]
    assert corrida["modo"] == "modelo" and corrida["alcance"] == f"cotizacion:{OFERENTE}"
    (motor,) = motores
    assert motor.system == agente_foco.SYSTEM_FOCO and OFERENTE in motor.pedido
    assert set(motor.nombres) == set(NOMBRES_FOCO)
    assert motor.turnos == corrida["llamadas_modelo"] == agente_foco.MAX_ITERACIONES_FOCO
    assert corrida["terminado_por"] == "max_iteraciones"
    # lectura, comparación y ficha ya vienen hechas por el código, sobre la cotización nueva
    previos = [p["herramienta"] for p in corrida["pasos"][:3]]
    assert previos == ["leer_cotizacion", "comparar_con_oferentes", "ficha_proveedor"]
    assert [p["n"] for p in corrida["pasos"]] == list(range(1, len(corrida["pasos"]) + 1))
    assert all(p["argumentos"].get("oferente", OFERENTE) == OFERENTE for p in corrida["pasos"])
    # aunque el modelo no cerró, el resumen habla de la cotización nueva
    assert OFERENTE in corrida["resumen"]
    guardada = cliente_modelo.get(URL_AGENTE).json()
    assert guardada["corrida_id"] == corrida["corrida_id"]
    assert guardada["alcance"] == f"cotizacion:{OFERENTE}"


def test_contrato_de_la_subida_no_cambia(cliente_modelo: TestClient) -> None:
    datos = _subir(cliente_modelo).json()
    assert set(datos) == CLAVES_SUBIDA
    assert set(datos["corrida_agente"]) >= {"corrida_id", "modo", "pasos", "resumen",
                                            "recomendacion", "llamadas_modelo", "preguntas",
                                            "desde_cache", "terminado_por", "alcance"}


def test_corrida_completa_sigue_igual(cliente_modelo: TestClient,
                                     motores: list[MotorRegistro]) -> None:
    assert _subir(cliente_modelo).status_code == 200
    completa = cliente_modelo.post(f"{URL_AGENTE}?nueva=1").json()
    motor = motores[-1]
    assert completa["alcance"] == "licitacion" and motor.system == agente.SYSTEM
    assert set(motor.nombres) == set(NOMBRES)
    assert motor.turnos == completa["llamadas_modelo"] == agente.MAX_ITERACIONES


def test_subida_sin_modelo_corre_el_guion_enfocado(servicio: Servicio) -> None:
    cliente = _app(servicio, lambda *_: None)
    corrida = _subir(cliente).json()["corrida_agente"]
    assert corrida["modo"] == "guion" and corrida["alcance"] == f"cotizacion:{OFERENTE}"
    herramientas = [p["herramienta"] for p in corrida["pasos"]]
    assert herramientas[:3] == ["leer_cotizacion", "comparar_con_oferentes", "ficha_proveedor"]
    assert herramientas[-1] == "terminar" and corrida["terminado_por"] == "terminar"
    assert "listar_cotizaciones" not in herramientas and "ranking" not in herramientas
    assert herramientas.count("redactar_consulta") <= 1
    assert all(p["argumentos"].get("oferente", OFERENTE) == OFERENTE for p in corrida["pasos"])
    assert all("error" not in p["resultado"] for p in corrida["pasos"])
    assert OFERENTE in corrida["resumen"]
    # y la corrida completa sin modelo sigue siendo el guion de siempre
    completa = cliente.post(f"{URL_AGENTE}?nueva=1").json()
    assert completa["modo"] == "guion" and completa["alcance"] == "licitacion"
    assert completa["pasos"][0]["herramienta"] == "listar_cotizaciones"


def test_uni_cuenta_las_mismas_partidas_en_la_subida_y_en_la_bitacora(servicio: Servicio) -> None:
    """El ejemplo trae 15 partidas y una fila «TOTAL NETO»: ambos números dicen 15."""
    cliente = _app(servicio, lambda *_: None)
    subida = _subir(cliente).json()
    leida = next(p["resultado"] for p in subida["corrida_agente"]["pasos"]
                 if p["herramienta"] == "leer_cotizacion")
    assert subida["partidas_leidas"] == 15
    assert leida["n_lineas"] == subida["partidas_leidas"]
    assert "15 líneas" in subida["corrida_agente"]["resumen"]


def test_si_el_modelo_falla_en_la_subida_corre_el_guion_enfocado(servicio: Servicio) -> None:
    class Roto:
        proveedor, modelo = "openai", "roto"

        def turno(self, resultados: list, timeout: float) -> Turno:
            raise RuntimeError("caído")

    corrida = _subir(_app(servicio, lambda *_: Roto())).json()["corrida_agente"]
    assert corrida["modo"] == "guion" and corrida["aviso"]
    assert corrida["alcance"] == f"cotizacion:{OFERENTE}"


# --- herramientas acotadas al oferente ---------------------------------------------------


def test_caja_enfocada_solo_deja_tocar_la_cotizacion_nueva(servicio: Servicio) -> None:
    hallazgos = [h for h in servicio.hallazgos(LICITACION) if h["tipo"] != "ficha_proveedor"]
    por_oferente = [h["oferente"] for h in hallazgos]
    foco = max(set(por_oferente), key=por_oferente.count)
    otro = next(c.oferente for c in servicio.resultado(LICITACION).cotizaciones
                if c.oferente != foco)
    caja = Herramientas(servicio, foco=foco)
    lic = {"licitacion_id": LICITACION}
    assert "error" not in caja.ejecutar("leer_cotizacion", {**lic, "oferente": foco})
    assert "error" in caja.ejecutar("leer_cotizacion", {**lic, "oferente": otro})
    assert "error" in caja.ejecutar("ranking", {**lic, "preset": "equilibrado"})
    suyos = [h["id"] for h in hallazgos if h["oferente"] == foco]
    ajeno = next(h["id"] for h in hallazgos if h["oferente"] != foco)
    assert "error" in caja.ejecutar("redactar_consulta", {**lic, "hallazgo_id": ajeno})
    assert len(suyos) >= 2
    assert "error" not in caja.ejecutar("redactar_consulta", {**lic, "hallazgo_id": suyos[0]})
    segunda = caja.ejecutar("redactar_consulta", {**lic, "hallazgo_id": suyos[1]})
    assert "error" in segunda  # a lo más una consulta por corrida enfocada
    sin_foco = Herramientas(servicio)
    assert "error" not in sin_foco.ejecutar("leer_cotizacion", {**lic, "oferente": otro})


def test_hallazgos_se_calculan_una_vez_por_corrida(servicio: Servicio) -> None:
    llamadas = {"hallazgos": 0}
    original = servicio.hallazgos

    def contar(licitacion_id: str) -> list[dict]:
        llamadas["hallazgos"] += 1
        return original(licitacion_id)

    servicio.hallazgos = contar  # type: ignore[method-assign]
    corrida = agente.correr(servicio, LICITACION, fabrica=lambda *_: None)
    consultas = sum(p["herramienta"] == "redactar_consulta" for p in corrida["pasos"])
    # una vez para toda la corrida (más la del propio servicio al redactar cada consulta)
    assert len(corrida["pasos"]) > 10 and llamadas["hallazgos"] == 1 + consultas


# --- esfuerzo del modelo en la corrida enfocada (clientes falsos de los SDK) ------------------


class _ConOpciones:
    def with_options(self, **_: Any) -> _ConOpciones:
        return self


class _Rechazo(Exception):
    status_code = 400


def _cliente_openai(llamadas: list[dict], rechaza: str | None = None) -> _ConOpciones:
    def crear(**kw: Any) -> SimpleNamespace:
        llamadas.append(kw)
        if kw["reasoning"]["effort"] == rechaza:
            raise _Rechazo(f"Unsupported value: reasoning.effort '{rechaza}'")
        return SimpleNamespace(id=f"r{len(llamadas)}", output_text="", output=[])

    cliente = _ConOpciones()
    cliente.responses = SimpleNamespace(create=crear)
    return cliente


def test_openai_foco_razona_menos_y_la_completa_igual() -> None:
    llamadas: list[dict] = []
    base = MotorOpenAI(_cliente_openai(llamadas), "gpt", "sys", "p", ())
    base.con_esfuerzo().turno([], timeout=5)
    base.turno([], timeout=5)
    assert [ll["reasoning"]["effort"] for ll in llamadas] == ["minimal", "low"]
    assert all(ll["parallel_tool_calls"] is True for ll in llamadas)


def test_openai_si_rechaza_el_esfuerzo_vuelve_al_de_siempre() -> None:
    llamadas: list[dict] = []
    motor = MotorOpenAI(_cliente_openai(llamadas, rechaza="minimal"), "gpt", "s", "p", ())
    foco = motor.con_esfuerzo()
    foco.turno([], timeout=5)
    foco.turno([], timeout=5)
    assert [ll["reasoning"]["effort"] for ll in llamadas] == ["minimal", "low", "low"]


def test_anthropic_foco_pide_esfuerzo_bajo_y_la_completa_no() -> None:
    llamadas: list[dict] = []
    cliente = _ConOpciones()
    cliente.messages = SimpleNamespace(create=lambda **kw: (llamadas.append(kw), SimpleNamespace(
        content=[SimpleNamespace(type="text", text="fin")]))[1])
    MotorAnthropic(cliente, "claude", "s", "p", ()).con_esfuerzo().turno([], timeout=5)
    MotorAnthropic(cliente, "claude", "s", "p", ()).turno([], timeout=5)
    assert llamadas[0]["output_config"] == {"effort": "low"}
    assert "output_config" not in llamadas[1]


# --- medición: pasos y tiempo con un modelo simulado (latencia artificial) -------------------


class RelojFalso:
    def __init__(self) -> None:
        self.t = 0.0

    def monotonic(self) -> float:
        return self.t


class ModeloSimulado:
    """Se comporta como el modelo: sigue el plan del guion del mismo alcance, pidiendo
    `por_turno` herramientas por turno, y cada turno «tarda» `latencia` segundos."""

    proveedor, modelo = "openai", "simulado"

    def __init__(self, plan: list[tuple[str, dict]], reloj: RelojFalso, latencia: float,
                 por_turno: int = 2) -> None:
        self._plan, self._reloj, self._latencia, self._por_turno = plan, reloj, latencia, por_turno

    def turno(self, resultados: list, timeout: float) -> Turno:
        self._reloj.t += self._latencia
        tanda, self._plan = self._plan[:self._por_turno], self._plan[self._por_turno:]
        return Turno("", tuple(Llamada(f"k{i}", n, {"motivo": "m", **a})
                               for i, (n, a) in enumerate(tanda)))


def _plan(corrida: dict, desde: int = 0) -> list[tuple[str, dict]]:
    return [(p["herramienta"], p["argumentos"]) for p in corrida["pasos"][desde:]]


def medir(servicio: Servicio, latencia: float, monkeypatch: pytest.MonkeyPatch) -> dict:
    """Antes: la subida corría la revisión completa. Después: la enfocada."""
    reloj = RelojFalso()
    monkeypatch.setattr(agente, "time", reloj)
    guion_completo = agente.correr(servicio, LICITACION, fabrica=lambda *_: None)
    guion_foco = agente.correr(servicio, LICITACION, fabrica=lambda *_: None, foco=OFERENTE)

    def fabrica_con(plan: list[tuple[str, dict]]) -> Callable[..., ModeloSimulado]:
        return lambda *_: ModeloSimulado(plan, reloj, latencia)

    reloj.t = 0.0
    antes = agente.correr(servicio, LICITACION, fabrica=fabrica_con(_plan(guion_completo)))
    reloj.t = 0.0
    despues = agente.correr(servicio, LICITACION, foco=OFERENTE,
                            fabrica=fabrica_con(_plan(guion_foco, desde=3)))
    return {"antes": antes, "despues": despues}


@pytest.fixture
def servicio_con_subida(servicio: Servicio, uf: ValorUF) -> Servicio:
    cliente = _app(servicio, lambda *_: None)
    assert _subir(cliente).status_code == 200
    return servicio


@pytest.mark.parametrize("latencia", [2.0, 4.0])
def test_la_corrida_enfocada_es_mas_corta_que_la_completa(
        servicio_con_subida: Servicio, latencia: float, monkeypatch: pytest.MonkeyPatch) -> None:
    m = medir(servicio_con_subida, latencia, monkeypatch)
    antes, despues = m["antes"], m["despues"]
    print(f"\n[latencia {latencia}s/turno] antes: {len(antes['pasos'])} pasos, "
          f"{antes['llamadas_modelo']} turnos, {antes['duracion_s']}s "
          f"({antes['terminado_por']}) | después: {len(despues['pasos'])} pasos, "
          f"{despues['llamadas_modelo']} turnos, {despues['duracion_s']}s "
          f"({despues['terminado_por']})")
    assert despues["terminado_por"] == "terminar"
    assert despues["llamadas_modelo"] <= agente_foco.MAX_ITERACIONES_FOCO
    assert despues["duracion_s"] <= agente_foco.TIEMPO_TOTAL_FOCO_S
    assert despues["llamadas_modelo"] < antes["llamadas_modelo"]
    assert despues["duracion_s"] < antes["duracion_s"] / 2
