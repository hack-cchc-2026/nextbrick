import json
import logging
import sys
import types

import pytest
from fastapi import APIRouter, HTTPException
from fastapi.testclient import TestClient

from api.index import crear_app
from api.metricas import Agregado, Metricas
from api.metricas_pg import Volcador


@pytest.fixture
def sin_base(monkeypatch):
    for nombre in ("DATABASE_URL", "POSTGRES_URL"):
        monkeypatch.delenv(nombre, raising=False)


@pytest.fixture
def estudio_falso(monkeypatch, sin_base):
    router = APIRouter()

    @router.get("/licitaciones/{licitacion_id}")
    def licitacion(licitacion_id: str) -> dict:
        return {"id": licitacion_id}

    @router.get("/explota")
    def explota() -> dict:
        raise RuntimeError("contraseña=supersecreta en /ruta/interna.py")

    @router.get("/falla-http")
    def falla_http() -> dict:
        raise HTTPException(status_code=503, detail="no disponible")

    falso = types.ModuleType("nextbrick_estudio.api")
    falso.router = router
    monkeypatch.setitem(sys.modules, "nextbrick_estudio.api", falso)
    return TestClient(crear_app())


def test_salud_trae_metricas_hoy_y_mantiene_sus_claves(sin_base):
    datos = TestClient(crear_app()).get("/api/salud").json()
    for clave in ("ok", "modulos", "version", "base_datos", "llm", "llm_llamadas_hoy",
                  "llm_tope_dia"):
        assert clave in datos
    metricas = datos["metricas_hoy"]
    assert metricas["fuente"] == "instancia"
    assert {"requests", "errores_5xx", "rutas_lentas", "llm", "dia"} <= set(metricas)
    assert {"llamadas", "media_ms", "max_ms", "fallidas"} <= set(metricas["llm"])


def test_contadores_suben_por_plantilla_de_ruta(estudio_falso):
    for licitacion in ("1234-56-LE26", "9999-01-LP26"):
        assert estudio_falso.get(f"/api/estudio/licitaciones/{licitacion}").status_code == 200
    metricas = estudio_falso.get("/api/salud").json()["metricas_hoy"]
    assert metricas["requests"] == 2
    assert metricas["errores_5xx"] == 0
    ruta = next(r for r in metricas["rutas_lentas"]
                if r["ruta"] == "GET /api/estudio/licitaciones/{licitacion_id}")
    assert ruta["n"] == 2 and ruta["max_ms"] >= ruta["media_ms"] >= 0
    assert "1234-56-LE26" not in json.dumps(metricas)


def test_excepcion_da_500_con_error_id_sin_detalles_internos(estudio_falso, caplog):
    with caplog.at_level(logging.INFO, logger="nextbrick.http"):
        respuesta = estudio_falso.get("/api/estudio/explota")
    assert respuesta.status_code == 500
    cuerpo = respuesta.json()
    assert set(cuerpo) == {"detail", "error_id"} and len(cuerpo["error_id"]) == 8
    assert "supersecreta" not in respuesta.text and "interna" not in respuesta.text
    registro = next(r for r in caplog.records if r.exc_info)
    assert cuerpo["error_id"] in registro.getMessage()
    metricas = estudio_falso.get("/api/salud").json()["metricas_hoy"]
    assert metricas["errores_5xx"] == 1


def test_respuestas_traen_la_duracion(estudio_falso):
    respuesta = estudio_falso.get("/api/estudio/falla-http")
    assert respuesta.status_code == 503
    assert float(respuesta.headers["x-duracion-ms"]) >= 0
    assert respuesta.headers["server-timing"].startswith("app;dur=")


def test_log_por_request_es_json_sin_ids_ni_query(estudio_falso, caplog):
    with caplog.at_level(logging.INFO, logger="nextbrick.http"):
        estudio_falso.get("/api/estudio/licitaciones/1234-56-LE26?token=abc")
    lineas = [json.loads(r.getMessage()) for r in caplog.records
              if r.getMessage().startswith('{"evento": "request"')]
    assert lineas == [{"evento": "request", "metodo": "GET",
                       "ruta": "/api/estudio/licitaciones/{licitacion_id}", "status": 200,
                       "ms": lineas[0]["ms"]}]


def test_llamadas_al_modelo_cuentan_en_salud(sin_base):
    from nextbrick_estudio import llm

    cliente = TestClient(crear_app())
    llm._avisar("anthropic", 1200.0, ok=True)
    llm._avisar("anthropic", 800.0, ok=False)
    datos = cliente.get("/api/salud").json()["metricas_hoy"]["llm"]
    assert datos == {"llamadas": 2, "fallidas": 1, "media_ms": 1000.0, "max_ms": 1200.0}


class AlmacenFalso:
    def __init__(self, falla: bool = False) -> None:
        self.falla = falla
        self.guardado: dict = {}

    def guardar(self, pendientes):
        if self.falla:
            raise OSError("base caída")
        self.guardado = {**self.guardado, **pendientes}

    def leer(self, dia):
        if self.falla:
            raise OSError("base caída")
        return {ruta: agg for (d, ruta), agg in self.guardado.items() if d == dia}


def test_volcado_sube_lo_pendiente_y_si_la_base_falla_lo_conserva():
    metricas = Metricas(dia=lambda: "2026-12-19")
    metricas.registrar("GET /api/salud", 10.0, error=False)
    caido = AlmacenFalso(falla=True)
    volcador = Volcador(metricas, caido, en_hilo=False)
    volcador.quizas_volcar()  # no lanza
    assert volcador.leer("2026-12-19") is None
    assert metricas.pendientes_de("2026-12-19") == {"GET /api/salud": Agregado(1, 0, 10.0, 10.0)}

    sano = AlmacenFalso()
    Volcador(metricas, sano, en_hilo=False).quizas_volcar()
    assert sano.leer("2026-12-19") == {"GET /api/salud": Agregado(1, 0, 10.0, 10.0)}
    assert metricas.pendientes_de("2026-12-19") == {}


def test_salud_dice_que_ruta_dio_5xx_y_con_que_tipo_sin_datos_del_pedido(estudio_falso):
    estudio_falso.get("/api/estudio/licitaciones/1234-56-LE26")
    estudio_falso.get("/api/estudio/explota")
    estudio_falso.get("/api/estudio/falla-http")
    estudio_falso.get("/api/estudio/falla-http")
    metricas = estudio_falso.get("/api/salud").json()["metricas_hoy"]
    assert metricas["errores_5xx"] == 3
    assert metricas["requests"] == 4  # el detalle no suma requests de más
    assert metricas["detalle_5xx"] == [
        {"ruta": "GET /api/estudio/falla-http", "status": 503, "tipo": "respuesta", "n": 2},
        {"ruta": "GET /api/estudio/explota", "status": 500, "tipo": "RuntimeError", "n": 1},
    ]
    assert all(not r["ruta"].startswith("5XX") for r in metricas["rutas_lentas"])
    assert "supersecreta" not in json.dumps(metricas)


def test_log_de_la_excepcion_trae_su_tipo(estudio_falso, caplog):
    with caplog.at_level(logging.INFO, logger="nextbrick.http"):
        estudio_falso.get("/api/estudio/explota")
    linea = next(json.loads(r.getMessage()) for r in caplog.records if r.exc_info)
    assert linea["tipo"] == "RuntimeError" and linea["ruta"] == "/api/estudio/explota"
