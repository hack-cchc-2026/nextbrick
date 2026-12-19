"""Cabeceras de seguridad en la API, sin romper descargas ni el 500 con error_id."""

import sys
import types

import pytest
from fastapi import APIRouter, Response
from fastapi.testclient import TestClient

from api.index import crear_app

SEGURIDAD = {"x-content-type-options": "nosniff", "referrer-policy": "no-referrer",
             "x-frame-options": "DENY"}


@pytest.fixture
def cliente(monkeypatch):
    for nombre in ("DATABASE_URL", "POSTGRES_URL"):
        monkeypatch.delenv(nombre, raising=False)
    router = APIRouter()

    @router.get("/descarga.xlsx")
    def descarga() -> Response:
        return Response(content=b"PK\x03\x04", media_type="application/vnd.ms-excel",
                        headers={"Content-Disposition": 'attachment; filename="c.xlsx"'})

    @router.get("/explota")
    def explota() -> dict:
        raise RuntimeError("SELECT * FROM secreto en /ruta/interna.py")

    falso = types.ModuleType("nextbrick_estudio.api")
    falso.router = router
    monkeypatch.setitem(sys.modules, "nextbrick_estudio.api", falso)
    return TestClient(crear_app(), raise_server_exceptions=False)


def _tiene_seguridad(respuesta) -> bool:
    return all(respuesta.headers.get(k) == v for k, v in SEGURIDAD.items())


def test_salud_trae_cabeceras_de_seguridad_y_sin_cors_abierto(cliente):
    r = cliente.get("/api/salud", headers={"Origin": "https://malo.example"})
    assert r.status_code == 200 and _tiene_seguridad(r)
    assert "access-control-allow-origin" not in r.headers


def test_descarga_mantiene_su_contenido_y_su_content_disposition(cliente):
    r = cliente.get("/api/estudio/descarga.xlsx")
    assert r.status_code == 200 and r.content == b"PK\x03\x04"
    assert r.headers["content-disposition"] == 'attachment; filename="c.xlsx"'
    assert _tiene_seguridad(r)


def test_500_no_filtra_sql_ni_rutas_y_trae_cabeceras(cliente):
    r = cliente.get("/api/estudio/explota")
    assert r.status_code == 500 and set(r.json()) == {"detail", "error_id"}
    assert "SELECT" not in r.text and "interna" not in r.text and "Traceback" not in r.text
    assert _tiene_seguridad(r)
