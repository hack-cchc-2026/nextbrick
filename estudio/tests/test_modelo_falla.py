"""Si el modelo FALLA (no solo si falta la clave), cada flujo cae solo y rápido a su respaldo.

Fallas: timeout, 429, 429 sin saldo, 500, 503, 401, respuesta que no calza con el esquema y
conexión rechazada. Flujos: agente (→ guion), consulta al oferente (→ plantilla), PDF de
cotización (→ 422 «sube el Excel o CSV») y resumen de la respuesta del oferente (→ primeras
líneas). Se usan los SDK reales contra un proveedor local que falla (`proveedor_caido`).
"""

from __future__ import annotations

import re
import time
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from conftest import LICITACION
from fastapi import FastAPI
from fastapi.testclient import TestClient
from fpdf import FPDF
from proveedor_caido import ESPERA_COLGADO_S, ProveedorCaido, puerto_cerrado

from nextbrick_estudio import llm_fallas
from nextbrick_estudio.agente import correr_modelo
from nextbrick_estudio.agente_herramientas import Herramientas
from nextbrick_estudio.agente_modelo import Llamada, Turno
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.consultas import crear_redactor
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.llm import crear_cliente
from nextbrick_estudio.llm_fallas import Cortacircuito, con_reintento
from nextbrick_estudio.modelos import ValorUF

BASE = f"/api/estudio/licitaciones/{LICITACION}"
PVC = f"{LICITACION}-cantidad_baja-redes-del-pacifico-nb-alc-pvc-110"
LIMITE_S = 15.0
TIMEOUT_TEST_S = 1.0  # el modo colgado usa un timeout corto para no alargar la suite

AVISO = {
    "colgado": "el modelo no respondió (timeout)",
    "429": "el modelo no respondió (límite de uso)",
    "sin_saldo": "el modelo no respondió (sin saldo)",
    "500": "el modelo no respondió (error del proveedor)",
    "503": "el modelo no respondió (error del proveedor)",
    "401": "el modelo no respondió (clave inválida)",
    "formato": "el modelo respondió en un formato inesperado",
    "conexion": "el modelo no respondió (sin conexión)",
}
FALLAS = list(AVISO)
PEDIDOS = {"429": 2, "500": 2, "503": 2}  # un solo reintento rápido; el resto, uno


class Caido:
    def __init__(self, modo: str, servidor: ProveedorCaido | None) -> None:
        self.modo = modo
        self.servidor = servidor

    @property
    def pedidos(self) -> int:
        return self.servidor.pedidos if self.servidor else 0


def _preparar(monkeypatch: pytest.MonkeyPatch, modo: str, proveedor: str) -> Iterator[Caido]:
    servidor = None if modo == "conexion" else ProveedorCaido(modo)
    url = puerto_cerrado() if servidor is None else servidor.url
    if proveedor == "openai":
        monkeypatch.setenv("OPENAI_API_KEY", "sk-invalida")
        monkeypatch.setenv("OPENAI_BASE_URL", f"{url}/v1")
    else:
        monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-invalida")
        monkeypatch.setenv("ANTHROPIC_BASE_URL", url)
    if modo == "colgado":
        for variable in ("LLM_TIMEOUT_S", "LLM_TIMEOUT_AGENTE_S", "LLM_TIMEOUT_PDF_S"):
            monkeypatch.setenv(variable, str(TIMEOUT_TEST_S))
    crear_cliente()  # importa el SDK antes de cronometrar (en producción se paga una vez)
    yield Caido(modo, servidor)
    if servidor:
        servidor.cerrar()


@pytest.fixture(params=FALLAS)
def caido(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> Iterator[Caido]:
    yield from _preparar(monkeypatch, request.param, "openai")


def _app(uf: ValorUF, con_redactor: bool = True) -> TestClient:
    servicio = crear_servicio_demo(uf=uf)
    holgado = LimitePorIP(maximo=1000)
    app = FastAPI()
    app.include_router(crear_router(
        lambda: servicio,
        redactor=(lambda: crear_redactor("claude-opus-5-5")) if con_redactor else (lambda: None),
        interprete=lambda: None, llm_respuestas=crear_cliente, limite=holgado,
        limite_agente=holgado, limite_subidas=holgado, limite_respuestas=holgado,
    ), prefix="/api/estudio")
    return TestClient(app)


def _cronometrar(fn):  # noqa: ANN001, ANN202
    inicio = time.perf_counter()
    r = fn()
    return r, time.perf_counter() - inicio


def _maximo_s(caido: Caido) -> float:
    return TIMEOUT_TEST_S + 1.5 if caido.modo == "colgado" else LIMITE_S


def _pdf_escaneado(tmp: Path) -> bytes:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=11)
    for texto in ("Presupuesto Instala Sur", "Excavacion de zanjas 809 m3 a 13.647"):
        pdf.cell(0, 8, texto, new_x="LMARGIN", new_y="NEXT")
    ruta = tmp / "escaneado.pdf"
    pdf.output(str(ruta))
    return ruta.read_bytes()


# --- un test por flujo, parametrizado por falla ---------------------------------------------


def test_consulta_cae_a_la_plantilla_y_lo_dice(caido: Caido, uf: ValorUF) -> None:
    c = _app(uf)
    r, s = _cronometrar(lambda: c.post(f"{BASE}/hallazgos/{PVC}/consulta"))
    assert r.status_code == 200 and s < _maximo_s(caido)
    assert r.json()["generado_por"] == "plantilla"
    assert r.json()["aviso_modelo"] == AVISO[caido.modo]
    if caido.servidor:
        assert caido.pedidos == PEDIDOS.get(caido.modo, 1)


def test_agente_cae_al_guion_y_lo_dice(caido: Caido, uf: ValorUF) -> None:
    c = _app(uf)
    r, s = _cronometrar(lambda: c.post(f"{BASE}/agente?nueva=1"))
    assert r.status_code == 200 and s < _maximo_s(caido)
    corrida = r.json()
    assert corrida["modo"] == "guion" and corrida["pasos"]
    assert corrida["pasos"][-1]["herramienta"] == "terminar"
    assert corrida["aviso_modelo"] == AVISO[caido.modo]


def test_pdf_sin_modelo_responde_422_pidiendo_excel(caido: Caido, uf: ValorUF,
                                                    tmp_path: Path) -> None:
    c = _app(uf, con_redactor=False)
    pdf = _pdf_escaneado(tmp_path)
    r, s = _cronometrar(lambda: c.post(f"{BASE}/cotizaciones", data={"oferente": "Escaneos SpA"},
                                       files={"archivo": ("escaneado.pdf", pdf,
                                                          "application/pdf")}))
    assert r.status_code == 422 and s < _maximo_s(caido)
    detalle = r.json()["detail"]
    assert detalle.startswith("No pude leer el PDF escaneado.pdf")
    assert "sube la cotización en Excel o CSV" in detalle and AVISO[caido.modo] in detalle
    assert "sk-" not in detalle and "Traceback" not in detalle


def test_resumen_de_la_respuesta_cae_a_las_primeras_lineas(caido: Caido, uf: ValorUF) -> None:
    c = _app(uf, con_redactor=False)
    assert c.post(f"{BASE}/hallazgos/{PVC}/consulta").status_code == 200
    assert c.post(f"{BASE}/hallazgos/{PVC}/consulta/enviada").status_code == 200
    texto = "Estimados:\nLa cantidad correcta es 3.000 ML.\nSe nos pasó una fila.\nSaludos"
    r, s = _cronometrar(lambda: c.post(f"{BASE}/hallazgos/{PVC}/consulta/respuesta",
                                       json={"texto": texto}))
    assert r.status_code == 200 and s < _maximo_s(caido)
    ultima = r.json()["consulta"]["ultima_respuesta"]
    assert ultima["resumen_por"] == "texto" and ultima["propone_resuelto"] is None
    assert ultima["resumen"] == "Estimados: La cantidad correcta es 3.000 ML."
    assert ultima["aviso_modelo"] == AVISO[caido.modo]


@pytest.mark.parametrize("modo", ["colgado", "429", "503", "401", "sin_saldo", "formato",
                                  "conexion"])
def test_consulta_con_anthropic_tambien_cae_a_la_plantilla(
        modo: str, uf: ValorUF, monkeypatch: pytest.MonkeyPatch) -> None:
    for caido in _preparar(monkeypatch, modo, "anthropic"):
        c = _app(uf)
        r, s = _cronometrar(lambda: c.post(f"{BASE}/hallazgos/{PVC}/consulta"))
        assert r.status_code == 200 and s < _maximo_s(caido)
        assert r.json()["generado_por"] == "plantilla"
        assert r.json()["aviso_modelo"] == AVISO[modo]


def test_el_timeout_corta_aunque_el_proveedor_siga_pensando(monkeypatch: pytest.MonkeyPatch,
                                                            uf: ValorUF) -> None:
    for _ in _preparar(monkeypatch, "colgado", "openai"):
        c = _app(uf)
        r, s = _cronometrar(lambda: c.post(f"{BASE}/hallazgos/{PVC}/consulta"))
        assert r.json()["generado_por"] == "plantilla"
        assert s < ESPERA_COLGADO_S  # no espera a que el proveedor conteste


# --- cortacircuito ------------------------------------------------------------------------


def test_tres_fallas_seguidas_dejan_el_modelo_en_pausa_sin_llamarlo(
        monkeypatch: pytest.MonkeyPatch, uf: ValorUF) -> None:
    for caido in _preparar(monkeypatch, "401", "openai"):
        c = _app(uf)
        for _ in range(3):
            assert c.post(f"{BASE}/hallazgos/{PVC}/consulta").json()["generado_por"] == "plantilla"
        assert caido.pedidos == 3 and llm_fallas.cortacircuito.abierto()

        r, s = _cronometrar(lambda: c.post(f"{BASE}/hallazgos/{PVC}/consulta"))
        assert caido.pedidos == 3 and s < 1.0  # ni lo intenta
        assert re.fullmatch(r"el modelo está en pausa tras fallas seguidas \(hasta \d\d:\d\d\)",
                            r.json()["aviso_modelo"])

        corrida = c.post(f"{BASE}/agente?nueva=1").json()
        assert caido.pedidos == 3
        assert corrida["modo"] == "guion" and corrida["pasos"]
        assert corrida["aviso_modelo"].startswith("el modelo está en pausa")


def test_salud_muestra_el_modelo_degradado(monkeypatch: pytest.MonkeyPatch) -> None:
    from api.index import crear_app

    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("POSTGRES_URL", raising=False)
    cliente = TestClient(crear_app())
    antes = cliente.get("/api/salud").json()
    assert antes["llm_estado"] == "ok"
    for _ in range(3):
        llm_fallas.cortacircuito.falla("timeout")
    datos = cliente.get("/api/salud").json()
    assert datos["llm_estado"].startswith("degradado (hasta ")
    assert {"ok", "modulos", "version", "base_datos", "llm", "llm_llamadas_hoy",
            "llm_tope_dia", "metricas_hoy"} <= set(datos)  # las claves de siempre siguen


def test_cortacircuito_con_reloj_falso() -> None:
    ahora = [1_766_160_000.0]  # instante fijo; la hora mostrada es la de Chile
    cc = Cortacircuito(umbral=3, pausa_s=120, reloj=lambda: ahora[0])
    cc.falla("timeout")
    cc.falla("429")
    assert not cc.abierto() and cc.estado() == "ok"
    cc.falla("503")
    hasta = datetime.fromtimestamp(ahora[0] + 120, ZoneInfo("America/Santiago"))
    assert cc.abierto() and cc.estado() == f"degradado (hasta {hasta:%H:%M})"

    ahora[0] += 119
    assert cc.abierto()
    ahora[0] += 1  # terminó la pausa: se vuelve a intentar
    assert not cc.abierto() and cc.estado() == "ok"
    cc.falla("timeout")  # sigue fallando: pausa de nuevo de inmediato
    assert cc.abierto()

    ahora[0] += 120
    cc.exito()  # respondió: se cierra y vuelve a contar desde cero
    cc.falla("timeout")
    cc.falla("timeout")
    assert not cc.abierto()


def test_un_exito_entre_fallas_reinicia_la_cuenta() -> None:
    cc = Cortacircuito(umbral=3, pausa_s=120, reloj=lambda: 0.0)
    for _ in range(2):
        cc.falla("timeout")
    cc.exito()
    for _ in range(2):
        cc.falla("timeout")
    assert not cc.abierto()


# --- reintento --------------------------------------------------------------------------------


class _Estado(Exception):
    def __init__(self, status_code: int, code: str | None = None) -> None:
        super().__init__(f"HTTP {status_code}")
        self.status_code = status_code
        self.code = code


class APITimeoutError(Exception):
    pass


def _llamadas_hasta_rendirse(error: Exception, presupuesto: float = 12.0) -> tuple[int, list]:
    intentos: list[float] = []
    esperas: list[float] = []

    def llamar(timeout: float) -> str:
        intentos.append(timeout)
        raise error

    with pytest.raises(type(error)):
        con_reintento(llamar, presupuesto_s=presupuesto, reloj=lambda: 0.0,
                      dormir=esperas.append)
    return len(intentos), esperas


@pytest.mark.parametrize(("error", "intentos"), [
    (_Estado(429), 2), (_Estado(500), 2), (_Estado(503), 2),
    (_Estado(429, "insufficient_quota"), 1), (_Estado(401), 1), (APITimeoutError(), 1),
    (ConnectionError(), 1),
])
def test_un_solo_reintento_rapido_y_solo_en_429_o_5xx(error: Exception, intentos: int) -> None:
    n, esperas = _llamadas_hasta_rendirse(error)
    assert n == intentos
    assert esperas == ([llm_fallas.ESPERA_REINTENTO_S] if intentos == 2 else [])


def test_sin_presupuesto_no_reintenta() -> None:
    assert _llamadas_hasta_rendirse(_Estado(503), presupuesto=2.0)[0] == 1


def test_el_reintento_usa_lo_que_queda_del_presupuesto() -> None:
    t = [0.0]
    intentos: list[float] = []

    def llamar(timeout: float) -> str:
        intentos.append(timeout)
        if len(intentos) == 1:
            t[0] += 4.0  # el 503 tardó 4 s
            raise _Estado(503)
        return "ok"

    assert con_reintento(llamar, presupuesto_s=12.0, reloj=lambda: t[0],
                         dormir=lambda _: None) == "ok"
    assert intentos == [12.0, 12.0 - 4.0 - llm_fallas.ESPERA_REINTENTO_S]


# --- timeout por flujo ------------------------------------------------------------------------


def test_timeouts_por_flujo_y_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    assert (llm_fallas.timeout_s(), llm_fallas.timeout_agente_s(),
            llm_fallas.timeout_pdf_s()) == (12.0, 20.0, 45.0)
    monkeypatch.setenv("LLM_TIMEOUT_S", "8")
    monkeypatch.setenv("LLM_TIMEOUT_AGENTE_S", "15")
    monkeypatch.setenv("LLM_TIMEOUT_PDF_S", "60")
    assert (llm_fallas.timeout_s(), llm_fallas.timeout_agente_s(),
            llm_fallas.timeout_pdf_s()) == (8.0, 15.0, 60.0)
    monkeypatch.setenv("LLM_TIMEOUT_PDF_S", "no")
    assert llm_fallas.timeout_pdf_s() == 45.0


def _colgado_con(monkeypatch: pytest.MonkeyPatch, corto: str) -> Iterator[Caido]:
    """Proveedor colgado; solo la variable `corto` tiene un timeout corto (las demás, largo)."""
    for caido in _preparar(monkeypatch, "colgado", "openai"):
        for variable in ("LLM_TIMEOUT_S", "LLM_TIMEOUT_AGENTE_S", "LLM_TIMEOUT_PDF_S"):
            monkeypatch.setenv(variable, str(TIMEOUT_TEST_S) if variable == corto else "30")
        yield caido


def test_el_pdf_usa_su_propio_timeout(monkeypatch: pytest.MonkeyPatch, uf: ValorUF,
                                      tmp_path: Path) -> None:
    for _ in _colgado_con(monkeypatch, "LLM_TIMEOUT_PDF_S"):
        c = _app(uf, con_redactor=False)
        pdf = _pdf_escaneado(tmp_path)
        r, s = _cronometrar(lambda: c.post(f"{BASE}/cotizaciones", data={"oferente": "E SpA"},
                                           files={"archivo": ("e.pdf", pdf, "application/pdf")}))
        assert r.status_code == 422 and s < TIMEOUT_TEST_S + 1.5
        assert AVISO["colgado"] in r.json()["detail"]


def test_el_agente_usa_su_propio_timeout(monkeypatch: pytest.MonkeyPatch, uf: ValorUF) -> None:
    for _ in _colgado_con(monkeypatch, "LLM_TIMEOUT_AGENTE_S"):
        c = _app(uf, con_redactor=False)
        r, s = _cronometrar(lambda: c.post(f"{BASE}/agente?nueva=1"))
        assert r.json()["modo"] == "guion" and s < TIMEOUT_TEST_S + 1.5
        assert r.json()["aviso_modelo"] == AVISO["colgado"]


def test_la_consulta_no_usa_el_timeout_largo_del_pdf(monkeypatch: pytest.MonkeyPatch,
                                                     uf: ValorUF) -> None:
    for _ in _colgado_con(monkeypatch, "LLM_TIMEOUT_S"):
        c = _app(uf)
        r, s = _cronometrar(lambda: c.post(f"{BASE}/hallazgos/{PVC}/consulta"))
        assert r.json()["generado_por"] == "plantilla" and s < TIMEOUT_TEST_S + 1.5


class _MotorLento:
    """Cada turno «tarda» 18 s en el reloj falso y pide una herramienta inocua."""

    proveedor = "openai"
    modelo = "falso"

    def __init__(self, ahora: list[float]) -> None:
        self._ahora = ahora
        self.timeouts: list[float] = []

    def turno(self, resultados: list, timeout: float) -> Turno:
        self.timeouts.append(timeout)
        self._ahora[0] += 18.0
        return Turno("", (Llamada(f"k{len(self.timeouts)}", "listar_cotizaciones",
                                  {"motivo": "m", "licitacion_id": LICITACION}),))


def test_el_tope_total_del_agente_sigue_mandando(uf: ValorUF) -> None:
    servicio = crear_servicio_demo(uf=uf)
    ahora = [0.0]
    motor = _MotorLento(ahora)
    salida = correr_modelo(motor, Herramientas(servicio, None), tiempo_total_s=50.0,
                           reloj=lambda: ahora[0])
    # 20 s por turno, pero el tercero solo tiene lo que queda de los 50 s (50 - 36 = 14 s)
    assert motor.timeouts == [20.0, 20.0, 14.0]
    assert salida["terminado_por"] == "tiempo"  # no hay cuarto turno: quedan menos de 5 s


def test_el_tope_corto_de_la_subida_enfocada_tambien_manda(uf: ValorUF) -> None:
    from nextbrick_estudio.agente_foco import TIEMPO_TOTAL_FOCO_S

    servicio = crear_servicio_demo(uf=uf)
    ahora = [0.0]
    motor = _MotorLento(ahora)
    correr_modelo(motor, Herramientas(servicio, None), tiempo_total_s=TIEMPO_TOTAL_FOCO_S,
                  reloj=lambda: ahora[0])
    # 25 s en total: el primer turno tiene 20 s y el segundo solo lo que queda (25 - 18 = 7 s)
    assert TIEMPO_TOTAL_FOCO_S == 25.0 and motor.timeouts == [20.0, 7.0]
