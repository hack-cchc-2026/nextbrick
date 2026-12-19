"""Corridas guardadas del agente: lista, una por id, `canal` de llegada y reiniciar."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import LICITACION
from fastapi import FastAPI
from fastapi.testclient import TestClient
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.modelos import ValorUF
from nextbrick_estudio.repositorio import RepositorioMemoria

BASE = "/api/estudio"
LIC = f"{BASE}/licitaciones/{LICITACION}"
EJEMPLO = Path(__file__).resolve().parents[1] / "ejemplos" / "cotizacion-ejemplo.csv"
CLAVES_RESUMEN = {"corrida_id", "creada_en", "duracion_s", "modo", "alcance", "canal",
                  "terminado_por", "resumen", "recomendacion", "n_pasos", "n_preguntas"}


@pytest.fixture
def cliente(uf: ValorUF) -> TestClient:
    servicio = crear_servicio_demo(uf=uf, repo=RepositorioMemoria())
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None, fabrica_motor=lambda *_: None,
                                    limite_agente=LimitePorIP(maximo=100),
                                    limite_subidas=LimitePorIP(maximo=100)), prefix=BASE)
    return TestClient(app)


def _subir(cliente: TestClient, oferente: str = "Hidráulica Uno") -> dict:
    r = cliente.post(f"{LIC}/cotizaciones", data={"oferente": oferente},
                     files={"archivo": ("c.csv", EJEMPLO.read_bytes(), "text/csv")})
    assert r.status_code == 200, r.text
    return r.json()["corrida_agente"]


def test_sin_corridas_la_lista_esta_vacia(cliente: TestClient) -> None:
    r = cliente.get(f"{LIC}/corridas")
    assert r.status_code == 200
    assert r.json() == {"licitacion_id": LICITACION, "total": 0, "corridas": []}


def test_lista_resumida_la_mas_reciente_primero_y_con_limite(cliente: TestClient) -> None:
    subida = _subir(cliente)
    manual = cliente.post(f"{LIC}/agente?nueva=1").json()
    r = cliente.get(f"{LIC}/corridas").json()
    assert r["total"] == 2
    assert [c["corrida_id"] for c in r["corridas"]] == [manual["corrida_id"],
                                                         subida["corrida_id"]]
    assert all(set(c) == CLAVES_RESUMEN for c in r["corridas"])  # sin pasos completos
    assert r["corridas"][1]["n_pasos"] == len(subida["pasos"])
    limitada = cliente.get(f"{LIC}/corridas?limite=1").json()
    assert limitada["total"] == 2
    assert [c["corrida_id"] for c in limitada["corridas"]] == [manual["corrida_id"]]
    assert cliente.get(f"{LIC}/corridas?limite=0").status_code == 422
    assert cliente.get(f"{LIC}/corridas?limite=101").status_code == 422


def test_una_corrida_por_id_trae_todo_y_404_si_no_es_de_esa_licitacion(
        cliente: TestClient) -> None:
    subida = _subir(cliente)
    r = cliente.get(f"{LIC}/corridas/{subida['corrida_id']}")
    assert r.status_code == 200
    assert r.json()["pasos"] == subida["pasos"] and r.json()["resumen"] == subida["resumen"]
    assert cliente.get(f"{LIC}/corridas/no-existe").status_code == 404
    otra = f"{BASE}/licitaciones/alto-maule-electricas/corridas/{subida['corrida_id']}"
    assert cliente.get(otra).status_code == 404
    assert cliente.get(f"{BASE}/licitaciones/no-existe/corridas").status_code == 404


def test_canal_dice_por_donde_llego_lo_que_gatillo_la_corrida(cliente: TestClient) -> None:
    subida = _subir(cliente)
    assert subida["canal"] == "subida"
    manual = cliente.post(f"{LIC}/agente?nueva=1").json()
    assert manual["canal"] == "manual"
    assert cliente.get(f"{LIC}/agente").json()["canal"] == "manual"
    canales = [c["canal"] for c in cliente.get(f"{LIC}/corridas").json()["corridas"]]
    assert canales == ["manual", "subida"]


def test_corrida_antigua_sin_canal_lo_trae_en_null(uf: ValorUF) -> None:
    repo = RepositorioMemoria()
    servicio = crear_servicio_demo(uf=uf, repo=repo)
    repo.guardar_corrida(LICITACION, "vieja", {"modo": "guion", "pasos": []})
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio), prefix=BASE)
    cliente = TestClient(app)
    assert cliente.get(f"{LIC}/agente").json()["canal"] is None
    assert cliente.get(f"{LIC}/corridas/vieja").json()["canal"] is None
    assert cliente.get(f"{LIC}/corridas").json()["corridas"][0]["canal"] is None


def test_reiniciar_borra_las_corridas_de_esa_licitacion(cliente: TestClient) -> None:
    _subir(cliente)
    otra = f"{BASE}/licitaciones/alto-maule-electricas"
    cliente.post(f"{otra}/agente?nueva=1")
    assert cliente.post(f"{LIC}/reiniciar").status_code == 200
    assert cliente.get(f"{LIC}/corridas").json()["total"] == 0
    assert cliente.get(f"{LIC}/agente").status_code == 404
    assert cliente.get(f"{otra}/corridas").json()["total"] == 1
