"""El histórico de ejemplo da el mismo hallazgo con o sin red, y los hallazgos dicen de dónde
viene el dato (demo, cargado o mixto)."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from nextbrick_estudio import historico_api
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.config import cargar_config
from nextbrick_estudio.modelos import ValorUF
from nextbrick_estudio.uf_historica import UFPorFecha

EJEMPLOS = Path(__file__).resolve().parents[1] / "ejemplos"
PRECIOS = EJEMPLOS / "historico-precios-ejemplo.csv"
PROVEEDORES = EJEMPLOS / "historico-proveedores-ejemplo.csv"
API = "/api/estudio"
ELECTRICAS = f"{API}/licitaciones/alto-maule-electricas"
OHMNIA_LED = ("precio_fuera_de_rango", "Ohmnia", "NB-LUM-LED-018")
OHMNIA_TABLERO = ("precio_fuera_de_rango", "Ohmnia", "NB-TAB-DIS-000")
CONFIG_UF = cargar_config().uf
BASE_UF = CONFIG_UF.url.rstrip("/")

# UF reales (mindicador.cl) de las fechas del CSV de ejemplo.
UF_REALES = {
    "2025": [("2025-02-10", 38377.09), ("2025-03-22", 38849.06), ("2025-04-11", 38950.0),
             ("2025-06-05", 39202.08), ("2025-07-07", 39270.0), ("2025-08-19", 39246.72),
             ("2025-09-30", 39485.0), ("2025-10-02", 39490.0), ("2025-11-03", 39612.97)],
    "2026": [("2026-01-21", 39720.0), ("2026-02-14", 39711.29), ("2026-03-18", 39820.0),
             ("2026-04-09", 39900.0), ("2026-05-27", 40543.07)],
}


def _red_con_uf_real(url: str, _timeout_s: float) -> bytes:
    anio = url.rsplit("/", 1)[-1]
    if anio not in UF_REALES:
        raise OSError("sin red")
    serie = [{"fecha": f"{d}T03:00:00.000Z", "valor": v} for d, v in UF_REALES[anio]]
    return json.dumps({"serie": serie}).encode()


@pytest.fixture
def con_red(monkeypatch: pytest.MonkeyPatch) -> None:
    """La carga convierte con la UF real de cada fecha (red simulada)."""
    uf = UFPorFecha(CONFIG_UF, leer=_red_con_uf_real, hoy=lambda: date(2026, 12, 19))
    monkeypatch.setattr(historico_api, "uf_por_fecha_por_defecto", lambda: uf)


@pytest.fixture
def cliente(uf: ValorUF) -> TestClient:
    servicio = crear_servicio_demo(uf=uf)
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio), prefix=API)
    return TestClient(app)


def _hallazgos(cliente: TestClient) -> list[dict]:
    return cliente.get(f"{ELECTRICAS}/hallazgos").json()


def _vistos(cliente: TestClient) -> set[tuple[str, str, str | None]]:
    return {(h["tipo"], h["oferente_corto"], h["codigo"]) for h in _hallazgos(cliente)}


def _uno(cliente: TestClient, clave: tuple[str, str, str | None]) -> dict:
    return next(h for h in _hallazgos(cliente)
                if (h["tipo"], h["oferente_corto"], h["codigo"]) == clave)


def _subir(cliente: TestClient, ruta: str, archivo: Path, modo: str = "sumar"):
    return cliente.post(f"{API}/historico/{ruta}?modo={modo}",
                        files={"archivo": (archivo.name, archivo.read_bytes())})


@pytest.mark.parametrize("red", [False, True], ids=["sin_red", "con_uf_real"])
def test_el_ejemplo_agrega_el_precio_de_ohmnia_con_o_sin_red(
        request: pytest.FixtureRequest, cliente: TestClient, red: bool) -> None:
    if red:
        request.getfixturevalue("con_red")
    antes = _vistos(cliente)

    r = _subir(cliente, "precios", PRECIOS)

    assert r.status_code == 200
    assert r.json()["filas_cargadas"] == 12
    assert _vistos(cliente) == antes | {OHMNIA_LED}


def test_precio_fuera_de_rango_dice_si_el_dato_es_demo_mixto_o_cargado(
        cliente: TestClient) -> None:
    assert _uno(cliente, OHMNIA_TABLERO)["origen_dato"] == "demo"

    _subir(cliente, "precios", PRECIOS)
    assert _uno(cliente, OHMNIA_LED)["origen_dato"] == "mixto"

    _subir(cliente, "precios", PRECIOS, modo="reemplazar")
    assert _uno(cliente, OHMNIA_LED)["origen_dato"] == "cargado"


def test_otros_hallazgos_no_traen_origen_dato(cliente: TestClient) -> None:
    otros = [h for h in _hallazgos(cliente)
             if h["tipo"] not in ("precio_fuera_de_rango", "ficha_proveedor")]
    assert otros and all("origen_dato" not in h for h in otros)


def _ficha(cliente: TestClient, corto: str) -> dict | None:
    return next((h for h in _hallazgos(cliente)
                 if h["tipo"] == "ficha_proveedor" and h["oferente_corto"] == corto), None)


def test_fichas_de_demo_quedan_ficticias_y_con_origen_demo(cliente: TestClient) -> None:
    fichas = [h for h in _hallazgos(cliente) if h["tipo"] == "ficha_proveedor"]
    assert fichas
    assert all(f["ficticio"] is True and f["origen_dato"] == "demo" for f in fichas)


def test_ficha_con_datos_cargados_deja_de_ser_ficticia(cliente: TestClient) -> None:
    _subir(cliente, "proveedores", PROVEEDORES)

    ficha = _ficha(cliente, "Ohmnia")
    assert ficha is not None
    assert (ficha["ficticio"], ficha["origen_dato"]) == (False, "mixto")


def test_ficha_solo_con_lo_cargado_es_origen_cargado(cliente: TestClient) -> None:
    _subir(cliente, "proveedores", PROVEEDORES, modo="reemplazar")

    ficha = _ficha(cliente, "Ohmnia")
    assert ficha is not None
    assert (ficha["ficticio"], ficha["origen_dato"]) == (False, "cargado")
