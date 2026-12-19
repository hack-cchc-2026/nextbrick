"""Bordes externos: UF de mindicador.cl y el modelo de Anthropic, ambos simulados."""

from __future__ import annotations

import json
from datetime import date
from types import SimpleNamespace

import pytest

from nextbrick_estudio.config import ConfigUF
from nextbrick_estudio.interprete import (
    InterpreteLLM, MapeoEncabezadoLLM, PropuestaCodigoLLM, crear_interprete,
)
from nextbrick_estudio.llm import ClaudeLLM
from nextbrick_estudio.modelos import LineaCruda, Origen, TipoLinea
from nextbrick_estudio.pipeline import Recursos
from nextbrick_estudio.uf import obtener_uf


HOY = date(2026, 12, 19)
URL = "https://mindicador.cl/api/uf"
URL_FECHA = "https://mindicador.cl/api/uf/19-12-2026"


def _cuerpo(valor: float = 41582.1) -> bytes:
    return json.dumps({"serie": [{"fecha": "2026-12-19T03:00:00.000Z", "valor": valor}]}).encode()


class RedFalsa:
    """Responde según la lista de resultados (bytes o excepción) y anota cada URL pedida."""

    def __init__(self, *resultados: bytes | Exception) -> None:
        self.resultados = list(resultados)
        self.urls: list[str] = []

    def __call__(self, url: str, timeout: float) -> bytes:
        self.urls.append(url)
        r = self.resultados.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def test_uf_del_dia_exacto_desde_la_url_por_fecha(recursos: Recursos) -> None:
    red = RedFalsa(_cuerpo())
    uf = obtener_uf(recursos.config.uf, red, lambda: HOY)
    assert (uf.fecha, uf.valor_clp, uf.ficticio) == ("2026-12-19", 41582.1, False)
    assert uf.fuente.url == URL_FECHA and red.urls == [URL_FECHA]


def test_uf_usa_la_url_general_si_falla_la_por_fecha(recursos: Recursos) -> None:
    red = RedFalsa(TimeoutError("lento"), _cuerpo(41574.08))
    uf = obtener_uf(recursos.config.uf, red, lambda: HOY)
    assert not uf.ficticio and uf.fuente.url == URL and red.urls == [URL_FECHA, URL]


def test_uf_reintenta_la_url_por_fecha(recursos: Recursos) -> None:
    red = RedFalsa(TimeoutError("lento"), OSError("ssl"), _cuerpo())
    uf = obtener_uf(recursos.config.uf, red, lambda: HOY)
    assert not uf.ficticio and uf.fuente.url == URL_FECHA
    assert red.urls == [URL_FECHA, URL, URL_FECHA]


def test_uf_cae_al_respaldo_marcado_ficticio(recursos: Recursos, caplog: pytest.LogCaptureFixture) -> None:
    config: ConfigUF = recursos.config.uf
    red = RedFalsa(*(TimeoutError("mindicador.cl no responde"),) * 3)
    uf = obtener_uf(config, red, lambda: HOY)
    assert uf.ficticio and uf.valor_clp == config.respaldo.valor_clp
    assert "respaldo" in caplog.text and "TimeoutError" in caplog.text
    vacio = b'{"serie": []}'
    assert obtener_uf(config, RedFalsa(vacio, vacio, vacio), lambda: HOY).ficticio


def test_uf_queda_en_cache_por_dia_y_el_respaldo_no(recursos: Recursos) -> None:
    config: ConfigUF = recursos.config.uf
    assert obtener_uf(config, RedFalsa(*(TimeoutError(),) * 3), lambda: HOY).ficticio
    red = RedFalsa(_cuerpo())
    primera = obtener_uf(config, red, lambda: HOY)
    assert obtener_uf(config, red, lambda: HOY) == primera and red.urls == [URL_FECHA]
    otro_dia = RedFalsa(_cuerpo(41600.0))
    assert obtener_uf(config, otro_dia, lambda: date(2026, 12, 20)).valor_clp == 41600.0


class ClienteFalso:
    """Imita `anthropic.Anthropic().messages.parse` sin red."""

    def __init__(self, stop_reason: str, salida: object) -> None:
        self.llamadas: list[dict] = []
        self.messages = SimpleNamespace(parse=self._parse)
        self._respuesta = SimpleNamespace(stop_reason=stop_reason, parsed_output=salida)

    def _parse(self, **kwargs: object) -> SimpleNamespace:
        self.llamadas.append(kwargs)
        return self._respuesta


def _linea() -> LineaCruda:
    return LineaCruda(descripcion="Cañ. fusión 32 AF", unidad="m", cantidad=3990.0, pu=5000.0,
                      total=19950000.0, tipo=TipoLinea.PARTIDA, origen=Origen(archivo="a.xlsx", fila=17))


def test_interprete_propone_codigo_con_salida_estructurada(recursos: Recursos) -> None:
    cliente = ClienteFalso("end_turn", PropuestaCodigoLLM(codigo="NB-APF-PPR-032", confianza=0.71,
                                                          razon="PPR 32 agua fría"))
    propuesta = InterpreteLLM(ClaudeLLM(cliente, "claude-opus-5-5")).proponer_codigo(_linea(), recursos.catalogo)
    assert propuesta == ("NB-APF-PPR-032", 0.71)
    llamada = cliente.llamadas[0]
    assert llamada["model"] == "claude-opus-5-5" and llamada["output_format"] is PropuestaCodigoLLM


def test_interprete_ignora_una_negativa(recursos: Recursos) -> None:
    cliente = ClienteFalso("refusal", None)
    assert InterpreteLLM(ClaudeLLM(cliente, "claude-opus-5-5")).proponer_codigo(
        _linea(), recursos.catalogo) is None


def test_interprete_mapea_encabezado() -> None:
    salida = MapeoEncabezadoLLM(fila_encabezado=2, descripcion=0, cantidad=2, unidad=1, pu=3, total=None)
    encabezado = InterpreteLLM(ClaudeLLM(ClienteFalso("end_turn", salida), "m")).mapear_encabezado((("a",),))
    assert encabezado == (2, {"descripcion": 0, "unidad": 1, "cantidad": 2, "pu": 3})


def test_sin_clave_no_hay_modelo() -> None:
    assert crear_interprete("claude-opus-5-5") is None
