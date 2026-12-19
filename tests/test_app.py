import sys
import types

from fastapi import APIRouter
from fastapi.testclient import TestClient

from api.index import crear_app


def test_salud_sin_modulos(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("POSTGRES_URL", raising=False)
    cliente = TestClient(crear_app())
    datos = cliente.get("/api/salud").json()
    assert datos["ok"] is True
    assert datos["base_datos"] is False
    assert set(datos["modulos"]) == {"estudio", "cad"}


def test_modulo_faltante_responde_pendiente(monkeypatch):
    monkeypatch.setitem(sys.modules, "cad", None)  # fuerza ImportError
    respuesta = TestClient(crear_app()).get("/api/cad/cualquier/cosa")
    assert respuesta.status_code == 503
    assert respuesta.json() == {"estado": "pendiente", "modulo": "cad"}


def test_modulo_presente_se_monta(monkeypatch):
    router = APIRouter()

    @router.get("/hola")
    def hola() -> dict:
        return {"hola": "estudio"}

    falso = types.ModuleType("nextbrick")
    falso.router = router
    monkeypatch.setitem(sys.modules, "nextbrick", falso)
    cliente = TestClient(crear_app())
    assert cliente.get("/api/estudio/hola").json() == {"hola": "estudio"}
    assert cliente.get("/api/salud").json()["modulos"]["estudio"] is True


def test_base_datos_no_expone_valor(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgres://secreto")
    cuerpo = TestClient(crear_app()).get("/api/salud").text
    assert "secreto" not in cuerpo
    assert '"base_datos":true' in cuerpo
