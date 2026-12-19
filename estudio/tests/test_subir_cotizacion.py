"""POST /licitaciones/{id}/cotizaciones: subir una cotización desde la web."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import LICITACION
from fastapi import FastAPI
from fastapi.testclient import TestClient

from nextbrick_estudio import subida
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.modelos import ValorUF

BASE = "/api/estudio"
URL = f"{BASE}/licitaciones/{LICITACION}/cotizaciones"
EJEMPLO = Path(__file__).resolve().parents[1] / "ejemplos" / "cotizacion-ejemplo.csv"
OFERENTE = "Montajes Quebrada Verde"


@pytest.fixture
def cliente(uf: ValorUF) -> TestClient:
    servicio = crear_servicio_demo(uf=uf)
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None,
                                    limite_subidas=LimitePorIP(maximo=100)), prefix=BASE)
    return TestClient(app)


def _subir(cliente: TestClient, oferente: str = OFERENTE, nombre: str = "cotizacion.csv",
           contenido: bytes | None = None):
    datos = EJEMPLO.read_bytes() if contenido is None else contenido
    return cliente.post(URL, data={"oferente": oferente},
                        files={"archivo": (nombre, datos, "text/csv")})


def _oferentes_ranking(cliente: TestClient) -> set[str]:
    rk = cliente.get(f"{BASE}/licitaciones/{LICITACION}/ranking").json()
    return {o["oferente"] for o in rk["oferentes"]}


def test_csv_ok_suma_la_cotizacion_en_todos_los_endpoints(cliente: TestClient) -> None:
    r = _subir(cliente, oferente=f"  {OFERENTE}  ")
    assert r.status_code == 200, r.text
    datos = r.json()
    assert datos["oferente"] == OFERENTE and datos["partidas_leidas"] == 15
    assert datos["hallazgos_nuevos"] and all(h["oferente"] == OFERENTE
                                             for h in datos["hallazgos_nuevos"])
    corrida = datos["corrida_agente"]
    assert corrida["modo"] == "guion" and corrida["desde_cache"] is False
    leidas = [p for p in corrida["pasos"] if p["herramienta"] == "leer_cotizacion"]
    assert any(p["argumentos"]["oferente"] == OFERENTE for p in leidas)
    assert cliente.get(f"{BASE}/licitaciones/{LICITACION}").json()["n_cotizaciones"] == 6
    assert OFERENTE in {h["oferente"] for h in
                        cliente.get(f"{BASE}/licitaciones/{LICITACION}/hallazgos").json()}
    assert OFERENTE in _oferentes_ranking(cliente)
    assert cliente.get(f"{BASE}/licitaciones/{LICITACION}/agente").json()["corrida_id"] == \
        corrida["corrida_id"]


def test_extension_invalida_y_oferente_vacio_dan_400(cliente: TestClient) -> None:
    r = _subir(cliente, nombre="virus.exe")
    assert r.status_code == 400 and "Formato no admitido" in r.json()["detail"]
    assert _subir(cliente, oferente="   ").status_code == 400
    assert _subir(cliente, oferente="x" * 200).status_code == 400
    assert cliente.post(URL, data={"oferente": OFERENTE}).status_code == 400


def test_archivo_muy_grande_da_413(cliente: TestClient) -> None:
    r = _subir(cliente, contenido=b"a;b\n" * (subida.MAX_BYTES // 4 + 1))
    assert r.status_code == 413 and "5 MB" in r.json()["detail"]


def test_422_sin_tabla_dice_la_frase_una_vez_y_las_columnas_esperadas(cliente: TestClient) -> None:
    r = _subir(cliente, contenido="hola;mundo\n1;2\n".encode())
    assert r.status_code == 422
    detalle = r.json()["detail"]
    assert detalle.count("No se encontró una tabla de precios") == 1
    assert "descripción" in detalle and "precio" in detalle


def test_archivo_sin_tabla_da_422_y_licitacion_inexistente_404(cliente: TestClient) -> None:
    assert _subir(cliente, contenido="hola;mundo\n1;2\n".encode()).status_code == 422
    r = cliente.post(f"{BASE}/licitaciones/otra/cotizaciones", data={"oferente": OFERENTE},
                     files={"archivo": ("c.csv", EJEMPLO.read_bytes(), "text/csv")})
    assert r.status_code == 404


def test_mismo_oferente_reemplaza_su_cotizacion(cliente: TestClient) -> None:
    assert _subir(cliente).json()["reemplazada"] is False
    recortado = b"\n".join(EJEMPLO.read_bytes().splitlines()[:6])
    r = _subir(cliente, oferente=OFERENTE.upper(), contenido=recortado)
    assert r.status_code == 200 and r.json()["reemplazada"] is True
    assert r.json()["partidas_leidas"] == 4
    assert cliente.get(f"{BASE}/licitaciones/{LICITACION}").json()["n_cotizaciones"] == 6


def test_subir_un_oferente_de_la_demo_reemplaza_el_suyo(cliente: TestClient) -> None:
    r = _subir(cliente, oferente="Hidro Norte")
    assert r.status_code == 200 and r.json()["reemplazada"] is True
    assert cliente.get(f"{BASE}/licitaciones/{LICITACION}").json()["n_cotizaciones"] == 5


def test_reiniciar_borra_las_subidas(cliente: TestClient) -> None:
    _subir(cliente)
    assert cliente.post(f"{BASE}/licitaciones/{LICITACION}/reiniciar").status_code == 200
    assert cliente.get(f"{BASE}/licitaciones/{LICITACION}").json()["n_cotizaciones"] == 5
    assert OFERENTE not in _oferentes_ranking(cliente)


def test_limite_por_ip(uf: ValorUF) -> None:
    servicio = crear_servicio_demo(uf=uf)
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None,
                                    limite_subidas=LimitePorIP(maximo=1)), prefix=BASE)
    c = TestClient(app)
    assert _subir(c).status_code == 200
    assert _subir(c).status_code == 429
