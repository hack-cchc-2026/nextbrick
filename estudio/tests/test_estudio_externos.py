"""Bordes externos: UF de mindicador.cl y el modelo de Anthropic, ambos simulados."""

from __future__ import annotations

import json
from types import SimpleNamespace

from nextbrick_estudio.config import ConfigUF
from nextbrick_estudio.interprete import (
    InterpreteLLM, MapeoEncabezadoLLM, PropuestaCodigoLLM, crear_interprete,
)
from nextbrick_estudio.llm import ClaudeLLM
from nextbrick_estudio.modelos import LineaCruda, Origen, TipoLinea
from nextbrick_estudio.pipeline import Recursos
from nextbrick_estudio.uf import obtener_uf


def test_uf_desde_mindicador(recursos: Recursos) -> None:
    cuerpo = json.dumps({"serie": [{"fecha": "2026-12-18T03:00:00.000Z", "valor": 41574.08}]})
    uf = obtener_uf(recursos.config.uf, lambda url, t: cuerpo.encode())
    assert (uf.fecha, uf.valor_clp, uf.ficticio) == ("2026-12-18", 41574.08, False)
    assert uf.fuente.url == "https://mindicador.cl/api/uf"


def test_uf_cae_al_respaldo_marcado_ficticio(recursos: Recursos) -> None:
    def sin_red(url: str, timeout: float) -> bytes:
        raise TimeoutError("mindicador.cl no responde")

    config: ConfigUF = recursos.config.uf
    uf = obtener_uf(config, sin_red)
    assert uf.ficticio and uf.valor_clp == config.respaldo.valor_clp
    assert obtener_uf(config, lambda u, t: b'{"serie": []}').ficticio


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
