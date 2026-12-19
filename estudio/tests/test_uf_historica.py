"""UF por fecha: red mockeada, caché y carga del histórico con la UF de cada fecha."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.config import cargar_config
from nextbrick_estudio.historico_api import crear_router_historico
from nextbrick_estudio.modelos import ValorUF
from nextbrick_estudio.uf_api import crear_router_uf
from nextbrick_estudio.uf_historica import AlmacenUFMemoria, UFPorFecha

CONFIG = cargar_config().uf
BASE = CONFIG.url.rstrip("/")
PRECIOS = Path(__file__).resolve().parents[1] / "ejemplos" / "historico-precios-ejemplo.csv"


class RedFalsa:
    """Responde por URL con series de mindicador; cuenta las llamadas."""

    def __init__(self, respuestas: dict[str, list[tuple[str, float]]]) -> None:
        self.respuestas = respuestas
        self.llamadas: list[str] = []

    def __call__(self, url: str, timeout_s: float) -> bytes:
        self.llamadas.append(url)
        if url not in self.respuestas:
            raise OSError("sin red")
        serie = [{"fecha": f"{d}T03:00:00.000Z", "valor": v} for d, v in self.respuestas[url]]
        return json.dumps({"serie": serie}).encode()


def _anio_2024() -> list[tuple[str, float]]:
    return [("2024-06-03", 37500.5), ("2024-06-04", 37510.0), ("2024-01-02", 36800.0)]


def _uf(red: RedFalsa, almacen: AlmacenUFMemoria | None = None) -> UFPorFecha:
    return UFPorFecha(CONFIG, almacen, leer=red, hoy=lambda: date(2026, 12, 19))


def test_uf_de_una_fecha_viene_del_anio_y_no_es_aproximada() -> None:
    red = RedFalsa({f"{BASE}/2024": _anio_2024()})
    r = _uf(red).uf_en(date(2024, 6, 3))
    assert (r.valor.valor_clp, r.valor.fecha, r.aproximada) == (37500.5, "2024-06-03", False)
    assert r.valor.ficticio is False


def test_un_anio_completo_se_carga_con_una_sola_llamada() -> None:
    red = RedFalsa({f"{BASE}/2024": _anio_2024()})
    uf = _uf(red)
    valores = [uf.uf_en(date(2024, m, d)).valor.valor_clp
               for m, d in ((6, 3), (6, 4), (1, 2))]
    assert valores == [37500.5, 37510.0, 36800.0]
    assert red.llamadas == [f"{BASE}/2024"]


def test_la_cache_persistente_evita_pedir_dos_veces() -> None:
    almacen = AlmacenUFMemoria()
    red = RedFalsa({f"{BASE}/2024": _anio_2024()})
    _uf(red, almacen).uf_en(date(2024, 6, 3))
    otra_red = RedFalsa({})
    r = _uf(otra_red, almacen).uf_en(date(2024, 6, 4))  # instancia nueva, mismo almacén
    assert r.valor.valor_clp == 37510.0 and not r.aproximada
    assert otra_red.llamadas == []


def test_si_falla_el_anio_se_intenta_el_dia() -> None:
    red = RedFalsa({f"{BASE}/03-06-2024": [("2024-06-03", 37500.5)]})
    r = _uf(red).uf_en(date(2024, 6, 3))
    assert (r.valor.valor_clp, r.aproximada) == (37500.5, False)
    assert red.llamadas == [f"{BASE}/2024", f"{BASE}/03-06-2024"]


def test_sin_red_usa_la_uf_del_dia_como_aproximada() -> None:
    red = RedFalsa({})
    r = _uf(red).uf_en(date(2024, 6, 3))
    assert r.aproximada is True
    assert r.valor.ficticio is True  # sin red tampoco hay UF del día: respaldo fijo


def test_sin_red_no_se_insiste_en_cada_fila() -> None:
    red = RedFalsa({})
    uf = _uf(red)
    uf.uf_en(date(2024, 6, 3))
    uf.uf_en(date(2024, 6, 4))
    uf.uf_en(date(2024, 7, 9))
    assert red.llamadas.count(f"{BASE}/2024") == 1  # el año fallido queda en pausa
    assert red.llamadas.count(BASE) == 2  # y el respaldo de la UF del día no se reintenta


def test_fecha_sin_valor_en_el_anio_cae_a_la_uf_del_dia() -> None:
    hoy = f"{BASE}"
    red = RedFalsa({f"{BASE}/2024": _anio_2024(), hoy: [("2026-12-19", 41600.0)]})
    r = _uf(red).uf_en(date(2024, 7, 1))
    assert (r.aproximada, r.valor.valor_clp) == (True, 41600.0)


def test_endpoint_uf_devuelve_valor_fuente_y_aproximada() -> None:
    red = RedFalsa({f"{BASE}/2024": _anio_2024()})
    app = FastAPI()
    app.include_router(crear_router_uf(_uf(red).uf_en), prefix="/api/estudio")
    c = TestClient(app)
    r = c.get("/api/estudio/uf", params={"fecha": "2024-06-03"})
    cuerpo = r.json()
    assert r.status_code == 200
    assert (cuerpo["fecha"], cuerpo["valor_clp"], cuerpo["aproximada"]) == (
        "2024-06-03", 37500.5, False)
    assert "mindicador" in cuerpo["fuente"]["texto"]


@pytest.mark.parametrize("fecha", ["03-06-2024", "hola", "1999-01-01", "9999-01-01"])
def test_endpoint_uf_rechaza_fechas_invalidas(fecha: str) -> None:
    app = FastAPI()
    app.include_router(crear_router_uf(_uf(RedFalsa({})).uf_en))
    assert TestClient(app).get("/uf", params={"fecha": fecha}).status_code == 422


def test_la_carga_del_historico_usa_la_uf_de_cada_fecha(uf: ValorUF) -> None:
    anios = {f"{BASE}/2025": [("2025-02-10", 38000.0), ("2025-03-22", 39000.0),
                              ("2025-06-05", 39500.0)]}
    red = RedFalsa(anios)
    servicio = crear_servicio_demo(uf=uf)
    app = FastAPI()
    app.include_router(crear_router_historico(lambda: servicio, uf_en=_uf(red).uf_en),
                       prefix="/api/estudio")
    csv = ("fecha;region;descripcion;unidad;precio_unitario;moneda\n"
           "2025-02-10;07;Luminaria LED 18 W espacios comunes;un;22.800;CLP\n"
           "2025-06-05;07;Luminaria LED 18 W espacios comunes;un;23.700;CLP\n")
    r = TestClient(app).post("/api/estudio/historico/precios",
                             files={"archivo": ("h.csv", csv.encode())})
    assert r.status_code == 200, r.text
    cuerpo = r.json()
    assert cuerpo["uf_aproximada"] is False
    precios = sorted(servicio.historico.precios(), key=lambda p: p.fecha)
    assert [p.precio_uf for p in precios] == [round(22800 / 38000.0, 6),
                                              round(23700 / 39500.0, 6)]
    assert not any(p.uf_aproximada for p in precios)
    assert red.llamadas == [f"{BASE}/2025"]


def test_la_carga_sin_uf_de_la_fecha_sigue_marcando_aproximada(uf: ValorUF) -> None:
    servicio = crear_servicio_demo(uf=uf)
    app = FastAPI()
    app.include_router(crear_router_historico(lambda: servicio,
                                              uf_en=_uf(RedFalsa({})).uf_en),
                       prefix="/api/estudio")
    r = TestClient(app).post("/api/estudio/historico/precios",
                             files={"archivo": ("h.csv", PRECIOS.read_bytes())})
    assert r.status_code == 200
    assert r.json()["uf_aproximada"] is True


def test_el_router_completo_expone_uf(uf: ValorUF) -> None:
    servicio = crear_servicio_demo(uf=uf)
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio), prefix="/api/estudio")
    r = TestClient(app).get("/api/estudio/uf", params={"fecha": "2024-06-03"})
    assert r.status_code == 200 and r.json()["aproximada"] is True  # sin red en tests
