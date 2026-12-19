"""El agente con herramientas: loop, tope de iteraciones, modo guion, caché y límites.

El proveedor del modelo es un borde externo: se reemplaza por un motor falso o por clientes
falsos de los SDK. Nada sale a la red ni toca una base real.
"""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

import pytest
from conftest import LICITACION
from fastapi import FastAPI
from fastapi.testclient import TestClient
from nextbrick_estudio import agente, gasto
from nextbrick_estudio.agente_herramientas import ESPECIFICACIONES, NOMBRES, PROHIBIDAS, Herramientas
from nextbrick_estudio.agente_modelo import Llamada, MotorAnthropic, MotorOpenAI, Turno
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.modelos import ValorUF
from nextbrick_estudio.repositorio import RepositorioMemoria
from nextbrick_estudio.servicio import Servicio

BASE = "/api/estudio"
DUDOSA = "mirador-sanitarias-codigo_dudoso-aqua-montaje-nb-alc-pvc-075-2523e96b"


def _ll(nombre: str, n: int = 0, **args: Any) -> Llamada:
    return Llamada(f"c{n}-{nombre}", nombre, {"motivo": f"quiero {nombre}", **args})


class MotorFalso:
    """Devuelve turnos guionados y registra lo que recibe."""

    proveedor = "openai"
    modelo = "falso"

    def __init__(self, turnos: list[Turno] | None = None, siempre: Turno | None = None) -> None:
        self._turnos = list(turnos or [])
        self._siempre = siempre
        self.recibidos: list[list[tuple[Llamada, dict]]] = []

    def turno(self, resultados: list[tuple[Llamada, dict]], timeout: float) -> Turno:
        self.recibidos.append(resultados)
        if self._turnos:
            return self._turnos.pop(0)
        assert self._siempre is not None
        return self._siempre


def _fabrica(motor: Any):
    return lambda *_: motor


@pytest.fixture
def servicio(uf: ValorUF) -> Servicio:
    return crear_servicio_demo(uf=uf, repo=RepositorioMemoria())


@pytest.fixture
def lic() -> dict:
    return {"licitacion_id": LICITACION}


def test_loop_llama_herramientas_y_termina(servicio: Servicio, lic: dict) -> None:
    motor = MotorFalso([
        Turno("", (_ll("listar_cotizaciones", 1, **lic),
                   _ll("leer_cotizacion", 1, **lic, oferente="Aqua Montaje"))),
        Turno("", (_ll("preguntar_a_la_persona", 2, **lic, hallazgo_id=DUDOSA,
                       pregunta="¿Es PVC 75?"),
                   _ll("ranking", 2, **lic, preset="equilibrado"))),
        Turno("", (_ll("terminar", 3, resumen="Revisé todo", recomendacion="Mira Aqua"),)),
    ])
    c = agente.correr(servicio, LICITACION, fabrica=_fabrica(motor))
    assert c["modo"] == "modelo" and c["terminado_por"] == "terminar"
    assert c["llamadas_modelo"] == 3
    assert [p["herramienta"] for p in c["pasos"]] == [
        "listar_cotizaciones", "leer_cotizacion", "preguntar_a_la_persona", "ranking", "terminar"]
    assert [p["personaje"] for p in c["pasos"]] == ["uni", "uni", "uni", "dell", "dell"]
    assert c["pasos"][0]["pensamiento_corto"] == "quiero listar_cotizaciones"
    assert "motivo" not in c["pasos"][0]["argumentos"]
    assert c["pasos"][1]["resultado"]["lineas_dudosas"][0]["hallazgo_id"] == DUDOSA
    assert (c["resumen"], c["recomendacion"]) == ("Revisé todo", "Mira Aqua")
    assert c["preguntas"] == [{"hallazgo_id": DUDOSA, "pregunta": "¿Es PVC 75?",
                               "personaje": "uni", "estado": "pendiente"}]
    # El segundo turno recibió los resultados de las dos herramientas del primero
    assert [ll.nombre for ll, _ in motor.recibidos[1]] == ["listar_cotizaciones", "leer_cotizacion"]
    assert all({"n", "pensamiento_corto", "herramienta", "argumentos", "resultado_resumido",
                "personaje"} <= set(p) for p in c["pasos"])


def test_respeta_el_maximo_de_iteraciones(servicio: Servicio, lic: dict) -> None:
    motor = MotorFalso(siempre=Turno("", (_ll("listar_cotizaciones", **lic),)))
    caja = Herramientas(servicio)
    salida = agente.correr_modelo(motor, caja, max_iteraciones=4)
    assert salida["terminado_por"] == "max_iteraciones"
    assert salida["llamadas_modelo"] == 4 and len(motor.recibidos) == 4
    assert agente.MAX_ITERACIONES == 15


def test_corta_por_tiempo(servicio: Servicio, lic: dict) -> None:
    tiempos = iter([0.0, 0.0, 100.0])
    motor = MotorFalso(siempre=Turno("", (_ll("listar_cotizaciones", **lic),)))
    salida = agente.correr_modelo(motor, Herramientas(servicio), reloj=lambda: next(tiempos))
    assert salida["terminado_por"] == "tiempo" and salida["llamadas_modelo"] == 1


def test_respeta_el_tope_diario(servicio: Servicio, lic: dict,
                                monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_MAX_LLAMADAS_DIA", "2")
    motor = MotorFalso(siempre=Turno("", (_ll("listar_cotizaciones", **lic),)))
    salida = agente.correr_modelo(motor, Herramientas(servicio))
    assert salida["terminado_por"] == "tope_diario" and salida["llamadas_modelo"] == 2
    assert gasto.uso()["llm_llamadas_hoy"] == 2


def test_herramienta_con_error_vuelve_al_modelo_sin_romper(servicio: Servicio, lic: dict) -> None:
    motor = MotorFalso([
        Turno("", (_ll("leer_cotizacion", 1, **lic, oferente="Nadie"),)),
        Turno("", (_ll("terminar", 2, resumen="ok", recomendacion="ok"),)),
    ])
    c = agente.correr(servicio, LICITACION, fabrica=_fabrica(motor))
    assert "error" in motor.recibidos[1][0][1]
    assert c["pasos"][0]["resultado_resumido"].startswith("Error:")
    assert c["terminado_por"] == "terminar"


def test_modo_guion_sin_proveedor(servicio: Servicio) -> None:
    c = agente.correr(servicio, LICITACION)  # el conftest borra las claves: no hay proveedor
    assert c["modo"] == "guion" and c["llamadas_modelo"] == 0 and c["proveedor"] is None
    herramientas = [p["herramienta"] for p in c["pasos"]]
    assert herramientas[0] == "listar_cotizaciones" and herramientas[-1] == "terminar"
    assert {"leer_cotizacion", "comparar_con_oferentes", "precio_historico", "ficha_proveedor",
            "redactar_consulta", "preguntar_a_la_persona", "ranking"} <= set(herramientas)
    assert [p["n"] for p in c["pasos"]] == list(range(1, len(c["pasos"]) + 1))
    assert not any("error" in p["resultado"] for p in c["pasos"])
    assert c["preguntas"][0]["hallazgo_id"] == DUDOSA
    precio = next(p for p in c["pasos"] if p["herramienta"] == "precio_historico")
    assert precio["personaje"] == "billi" and precio["resultado"]["mediana_uf"] is not None
    assert c["resumen"] and "adjudicación es tuya" in c["recomendacion"]
    assert agente.correr(servicio, LICITACION)["pasos"][3]["resultado_resumido"] == \
        c["pasos"][3]["resultado_resumido"]  # determinista


def test_billi_dice_el_mismo_precio_en_pesos_en_la_bitacora_y_en_su_escena(
        servicio: Servicio) -> None:
    """Repaso de Felipe: la escena decía «$52.014 el metro» y la bitácora «1,251 UF/m»."""
    c = agente.correr(servicio, LICITACION)
    paso = next(p for p in c["pasos"] if p["herramienta"] == "precio_historico")
    r = paso["resultado"]
    alerta = next(h for h in servicio.hallazgos(LICITACION)
                  if h["tipo"] == "precio_fuera_de_rango" and h["codigo"] == r["codigo"])
    assert r["mediana_clp"] == alerta["pu_historico_mediana"]  # la cifra de la escena
    pesos = f"${r['mediana_clp']:,}".replace(",", ".")
    assert r["mediana_texto"].startswith(f"{pesos} por ")
    assert r["mediana_texto"].endswith(" UF)")  # la UF, solo junto al peso
    assert pesos in paso["resultado_resumido"] and "UF/" not in paso["resultado_resumido"]
    assert r["mediana_uf"] is not None and r["unidad"]  # los campos que lee el front, intactos


def test_si_el_modelo_falla_de_entrada_corre_el_guion(servicio: Servicio) -> None:
    class Roto(MotorFalso):
        def turno(self, resultados, timeout):  # type: ignore[override]
            raise TimeoutError("sin red")

    c = agente.correr(servicio, LICITACION, fabrica=_fabrica(Roto()))
    assert c["modo"] == "guion" and c["aviso"] and c["llamadas_modelo"] == 1


def test_el_agente_no_puede_confirmar_descartar_ni_adjudicar(servicio: Servicio) -> None:
    for nombre in NOMBRES:
        assert not any(p in nombre for p in PROHIBIDAS), nombre
    caja = Herramientas(servicio)
    for nombre in ("adjudicar", "confirmar_hallazgo", "decidir", "descartar"):
        assert "error" in caja.ejecutar(nombre, {"licitacion_id": LICITACION})
    c = agente.correr(servicio, LICITACION)
    assert all(h["estado"] == "pendiente" for h in servicio.hallazgos(LICITACION))
    assert servicio.licitacion(LICITACION)["adjudicacion"] is None
    assert c["terminado_por"] == "terminar"


def test_esquemas_son_estrictos() -> None:
    for e in ESPECIFICACIONES:
        p = e["parameters"]
        assert p["additionalProperties"] is False and set(p["required"]) == set(p["properties"])
        assert "motivo" in p["properties"]


# --- caché y endpoints -----------------------------------------------------------------------


@pytest.fixture
def app_agente(uf: ValorUF):
    servicio = crear_servicio_demo(uf=uf, repo=RepositorioMemoria())
    motores: list[MotorFalso] = []

    def fabrica(*_: Any) -> MotorFalso:
        m = MotorFalso([Turno("", (_ll("ranking", 1, licitacion_id=LICITACION,
                                       preset="equilibrado"),)),
                        Turno("", (_ll("terminar", 2, resumen="r", recomendacion="x"),))])
        motores.append(m)
        return m

    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    fabrica_motor=fabrica,
                                    limite_agente=LimitePorIP(maximo=2)), prefix=BASE)
    return TestClient(app), motores, servicio


def test_cache_no_vuelve_a_correr_sin_nueva(app_agente) -> None:
    cliente, motores, servicio = app_agente
    url = f"{BASE}/licitaciones/{LICITACION}/agente"
    assert cliente.get(url).status_code == 404
    primera = cliente.post(url).json()
    assert primera["desde_cache"] is False and primera["modo"] == "modelo"
    assert set(primera) >= {"corrida_id", "modo", "pasos", "resumen", "recomendacion",
                            "llamadas_modelo"}
    segunda = cliente.post(url).json()
    assert segunda["desde_cache"] is True and segunda["corrida_id"] == primera["corrida_id"]
    assert len(motores) == 1
    nueva = cliente.post(f"{url}?nueva=1").json()
    assert nueva["corrida_id"] != primera["corrida_id"] and len(motores) == 2
    assert cliente.get(url).json()["corrida_id"] == nueva["corrida_id"]
    json.dumps(nueva)  # serializable para Postgres


def test_reiniciar_borra_las_corridas(app_agente) -> None:
    cliente, motores, _ = app_agente
    url = f"{BASE}/licitaciones/{LICITACION}/agente"
    corrida = cliente.post(url).json()
    assert cliente.post(f"{BASE}/licitaciones/{LICITACION}/reiniciar").status_code == 200
    assert cliente.get(url).status_code == 404
    nueva = cliente.post(url).json()
    assert nueva["desde_cache"] is False and nueva["corrida_id"] != corrida["corrida_id"]
    assert len(motores) == 2


def test_nueva_tiene_limite_por_ip_y_404_si_no_existe(app_agente) -> None:
    cliente, _, _ = app_agente
    url = f"{BASE}/licitaciones/{LICITACION}/agente?nueva=1"
    assert [cliente.post(url).status_code for _ in range(3)] == [200, 200, 429]
    assert cliente.post(f"{BASE}/licitaciones/otra/agente").status_code == 404


# --- traducción a cada SDK (clientes falsos) -------------------------------------------------


class _ConOpciones:
    def with_options(self, **_: Any) -> "_ConOpciones":
        return self


def test_motor_openai_usa_responses_con_tools_estrictas() -> None:
    llamadas: list[dict] = []
    respuestas = iter([
        SimpleNamespace(id="r1", output_text="", output=[SimpleNamespace(
            type="function_call", call_id="k1", name="listar_cotizaciones",
            arguments=json.dumps({"motivo": "m", "licitacion_id": "x"}))]),
        SimpleNamespace(id="r2", output_text="listo", output=[]),
    ])
    cliente = _ConOpciones()
    cliente.responses = SimpleNamespace(create=lambda **kw: (llamadas.append(kw),
                                                             next(respuestas))[1])
    motor = MotorOpenAI(cliente, "gpt", "sys", "pedido", ESPECIFICACIONES)
    t1 = motor.turno([], timeout=10)
    assert t1.llamadas == (Llamada("k1", "listar_cotizaciones",
                                   {"motivo": "m", "licitacion_id": "x"}),)
    assert all(t["strict"] is True and t["type"] == "function" for t in llamadas[0]["tools"])
    assert "previous_response_id" not in llamadas[0]
    t2 = motor.turno([(t1.llamadas[0], {"ok": 1})], timeout=10)
    assert llamadas[1]["previous_response_id"] == "r1"
    assert llamadas[1]["input"] == [{"type": "function_call_output", "call_id": "k1",
                                     "output": '{"ok": 1}'}]
    assert t2 == Turno("listo", ())


def test_motor_anthropic_devuelve_tool_result() -> None:
    llamadas: list[dict] = []
    bloque = SimpleNamespace(type="tool_use", id="t1", name="ranking",
                             input={"motivo": "m", "licitacion_id": "x", "preset": "precio"})
    respuestas = iter([SimpleNamespace(content=[bloque]),
                       SimpleNamespace(content=[SimpleNamespace(type="text", text="fin")])])
    cliente = _ConOpciones()
    cliente.messages = SimpleNamespace(create=lambda **kw: (llamadas.append(
        {**kw, "messages": list(kw["messages"])}), next(respuestas))[1])
    motor = MotorAnthropic(cliente, "claude", "sys", "pedido", ESPECIFICACIONES)
    t1 = motor.turno([], timeout=10)
    assert t1.llamadas[0].nombre == "ranking"
    assert all("input_schema" in t for t in llamadas[0]["tools"])
    t2 = motor.turno([(t1.llamadas[0], {"ok": 1})], timeout=10)
    assert llamadas[1]["messages"][-1] == {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": "t1", "content": '{"ok": 1}'}]}
    assert t2 == Turno("fin", ())
