"""Tope de gasto del modelo: caché de consultas, caché de respuestas, tope diario y 429 por IP.

El modelo (borde externo) va simulado: un `ClienteLLM` falso que cuenta cuántas veces lo llaman.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import LICITACION
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from nextbrick_estudio import gasto
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.config import LICITACION_DEMO
from nextbrick_estudio.consultas import BorradorLLM, RedactorLLM
from nextbrick_estudio.interprete import InterpreteLLM, PropuestaCodigoLLM
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.llm import Respuesta, estructurado
from nextbrick_estudio.modelos import ValorUF
from nextbrick_estudio.pipeline import Recursos, procesar
from nextbrick_estudio.repositorio import RepositorioMemoria

BASE = f"/api/estudio/licitaciones/{LICITACION}"
BORRADOR = BorradorLLM(asunto="Consulta por su cotización",
                       cuerpo="Estimados:\n\n¿Pueden confirmar lo cotizado en esta partida?")


class Salida(BaseModel):
    texto: str


class ModeloFalso:
    """`ClienteLLM` sin red: responde siempre `salida` y anota cada llamada."""

    nombre = "openai"
    modelo = "falso"

    def __init__(self, salida: BaseModel | None = None) -> None:
        self.salida = salida
        self.llamadas: list[str] = []

    def pedir(self, system: str | None, user: str, schema: type[BaseModel],
              documento_pdf: Path | None = None, **_: object) -> Respuesta:
        self.llamadas.append(user)
        if self.salida is not None and isinstance(self.salida, schema):
            return Respuesta(self.salida)
        return Respuesta(None, "falso sin respuesta")


def _app(uf: ValorUF, modelo: ModeloFalso | None, limite: LimitePorIP | None = None) -> TestClient:
    servicio = crear_servicio_demo(uf=uf, repo=RepositorioMemoria())
    redactor = RedactorLLM(modelo) if modelo else None
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, lambda: redactor, limite),
                       prefix="/api/estudio")
    return TestClient(app)


def _id_con_consulta(c: TestClient, tipo: str = "omision") -> str:
    return next(h["id"] for h in c.get(f"{BASE}/hallazgos").json() if h["tipo"] == tipo)


# --- caché de la consulta -------------------------------------------------------------------


def test_misma_consulta_sale_de_la_cache_sin_volver_a_llamar_al_modelo(uf: ValorUF) -> None:
    modelo = ModeloFalso(BORRADOR)
    c = _app(uf, modelo)
    hid = _id_con_consulta(c)
    primera = c.post(f"{BASE}/hallazgos/{hid}/consulta").json()
    segunda = c.post(f"{BASE}/hallazgos/{hid}/consulta").json()
    assert primera["generado_por"] == "modelo" and primera["desde_cache"] is False
    assert segunda["desde_cache"] is True
    assert {**segunda, "desde_cache": False} == primera
    assert len(modelo.llamadas) == 1
    assert gasto.uso()["llm_llamadas_hoy"] == 1


def test_reiniciar_no_borra_las_consultas_guardadas(uf: ValorUF) -> None:
    modelo = ModeloFalso(BORRADOR)
    c = _app(uf, modelo)
    hid = _id_con_consulta(c)
    c.post(f"{BASE}/hallazgos/{hid}/consulta")
    assert c.post(f"{BASE}/reiniciar").status_code == 200
    assert c.post(f"{BASE}/hallazgos/{hid}/consulta").json()["desde_cache"] is True
    assert len(modelo.llamadas) == 1


def test_la_plantilla_no_se_guarda(uf: ValorUF) -> None:
    c = _app(uf, None)
    hid = _id_con_consulta(c)
    for _ in range(2):
        datos = c.post(f"{BASE}/hallazgos/{hid}/consulta").json()
        assert (datos["generado_por"], datos["desde_cache"]) == ("plantilla", False)


# --- tope diario ----------------------------------------------------------------------------


def test_sobre_el_tope_no_se_llama_al_modelo_y_queda_la_plantilla(
        uf: ValorUF, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(gasto.VARIABLE_TOPE, "1")
    modelo = ModeloFalso(BORRADOR)
    c = _app(uf, modelo)
    ids = [h["id"] for h in c.get(f"{BASE}/hallazgos").json()
           if h["tipo"] in ("omision", "cantidad_baja")][:2]
    primera, segunda = (c.post(f"{BASE}/hallazgos/{i}/consulta").json() for i in ids)
    assert primera["generado_por"] == "modelo"
    assert segunda["generado_por"] == "plantilla"
    assert len(modelo.llamadas) == 1
    assert gasto.uso() == {"llm_llamadas_hoy": 1, "llm_tope_dia": 1}


def test_estructurado_devuelve_none_al_pasar_el_tope(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(gasto.VARIABLE_TOPE, "2")
    modelo = ModeloFalso(Salida(texto="ok"))
    respuestas = [estructurado(None, f"pregunta {i}", Salida, cliente=modelo) for i in range(3)]
    assert respuestas == [Salida(texto="ok"), Salida(texto="ok"), None]
    assert len(modelo.llamadas) == 2


def test_misma_pregunta_no_se_paga_dos_veces() -> None:
    modelo = ModeloFalso(Salida(texto="ok"))
    assert estructurado(None, "hola", Salida, cliente=modelo) == Salida(texto="ok")
    assert estructurado(None, "hola", Salida, cliente=modelo) == Salida(texto="ok")
    assert len(modelo.llamadas) == 1
    assert gasto.uso()["llm_llamadas_hoy"] == 1


def test_una_falla_del_modelo_no_se_guarda() -> None:
    modelo = ModeloFalso(None)
    assert estructurado(None, "hola", Salida, cliente=modelo) is None
    modelo.salida = Salida(texto="ok")
    assert estructurado(None, "hola", Salida, cliente=modelo) == Salida(texto="ok")


def test_si_el_contador_falla_no_se_llama_al_modelo(monkeypatch: pytest.MonkeyPatch) -> None:
    class Roto(RepositorioMemoria):
        def reservar_llamada_llm(self, dia: str, tope: int) -> bool:
            raise RuntimeError("base caída")

    gasto.usar_almacen(Roto())
    modelo = ModeloFalso(Salida(texto="ok"))
    assert estructurado(None, "hola", Salida, cliente=modelo) is None
    assert modelo.llamadas == []


@pytest.mark.parametrize(("valor", "tope"), [(None, 200), ("", 200), ("abc", 200), ("-3", 0),
                                             ("50", 50)])
def test_tope_sale_de_la_variable(monkeypatch: pytest.MonkeyPatch, valor: str | None,
                                  tope: int) -> None:
    if valor is not None:
        monkeypatch.setenv(gasto.VARIABLE_TOPE, valor)
    assert gasto.tope_dia() == tope


class InterpreteFalso(ModeloFalso):
    """Propone «ningún código» (la línea queda dudosa) y no sabe mapear encabezados."""

    def pedir(self, system: str | None, user: str, schema: type[BaseModel],
              documento_pdf: Path | None = None, **_: object) -> Respuesta:
        self.llamadas.append(schema.__name__)
        if schema is PropuestaCodigoLLM:
            return Respuesta(PropuestaCodigoLLM(codigo=None, confianza=0, razon="no calza"))
        return Respuesta(None, "sin encabezado")


def test_procesar_la_demo_de_nuevo_no_repite_lo_que_el_modelo_ya_respondio(
        recursos: Recursos, uf: ValorUF) -> None:
    """Un arranque en frío reprocesa la demo: lo ya respondido sale de la caché del repositorio.
    Lo que falló no se guarda (se reintenta, y cuenta contra el tope)."""
    modelo = InterpreteFalso()
    procesar(LICITACION_DEMO, recursos, uf, InterpreteLLM(modelo))
    propuestas = modelo.llamadas.count("PropuestaCodigoLLM")
    assert propuestas >= 1
    procesar(LICITACION_DEMO, recursos, uf, InterpreteLLM(modelo))
    assert modelo.llamadas.count("PropuestaCodigoLLM") == propuestas
    assert gasto.uso()["llm_llamadas_hoy"] == len(modelo.llamadas)


# --- límite por IP --------------------------------------------------------------------------


def test_la_consulta_numero_11_del_minuto_responde_429(uf: ValorUF) -> None:
    c = _app(uf, None)
    hid = _id_con_consulta(c)
    url = f"{BASE}/hallazgos/{hid}/consulta"
    ip = {"X-Forwarded-For": "203.0.113.7, 10.0.0.1"}
    assert all(c.post(url, headers=ip).status_code == 200 for _ in range(10))
    r = c.post(url, headers=ip)
    assert r.status_code == 429
    assert "máximo 10 por minuto" in r.json()["detail"]
    assert r.headers["Retry-After"] == "60"
    assert c.post(url, headers={"X-Forwarded-For": "198.51.100.2"}).status_code == 200


def test_el_limite_se_libera_al_pasar_la_ventana() -> None:
    ahora = [0.0]
    limite = LimitePorIP(maximo=2, ventana_s=60, reloj=lambda: ahora[0])
    assert [limite.permitir("a") for _ in range(3)] == [True, True, False]
    ahora[0] = 61.0
    assert limite.permitir("a") is True
