"""Costo del modelo: tokens de cada llamada real y costo estimado en USD.

El SDK del proveedor (borde externo) va simulado: devuelve una respuesta con `usage` fijo.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import BaseModel

from nextbrick_estudio import costo, gasto
from nextbrick_estudio.llm import ClaudeLLM, OpenAILLM, estructurado


class Salida(BaseModel):
    texto: str


class SDKOpenAIFalso:
    """`openai.OpenAI` sin red: `responses.parse` responde `Salida` con el `usage` dado."""

    def __init__(self, entrada: int, salida: int, cacheados: int,
                 status: str = "completed") -> None:
        usage = SimpleNamespace(input_tokens=entrada, output_tokens=salida,
                                input_tokens_details=SimpleNamespace(cached_tokens=cacheados))
        self.llamadas = 0

        def parse(**_: Any) -> SimpleNamespace:
            self.llamadas += 1
            return SimpleNamespace(status=status, output=[], usage=usage,
                                   output_parsed=Salida(texto="ok"),
                                   incomplete_details=SimpleNamespace(reason="max_output_tokens"))

        self.responses = SimpleNamespace(parse=parse)


class SDKAnthropicFalso:
    def __init__(self, entrada: int, salida: int, cacheados: int) -> None:
        usage = SimpleNamespace(input_tokens=entrada, output_tokens=salida,
                                cache_read_input_tokens=cacheados,
                                cache_creation_input_tokens=0)
        self.messages = SimpleNamespace(parse=lambda **_: SimpleNamespace(
            stop_reason="end_turn", parsed_output=Salida(texto="ok"), usage=usage))


def _precios(monkeypatch: pytest.MonkeyPatch, entrada: str, salida: str,
             cache: str | None = None) -> None:
    monkeypatch.setenv(costo.VARIABLE_PRECIO_ENTRADA, entrada)
    monkeypatch.setenv(costo.VARIABLE_PRECIO_SALIDA, salida)
    if cache is not None:
        monkeypatch.setenv(costo.VARIABLE_PRECIO_CACHE, cache)


def test_una_llamada_openai_suma_sus_tokens_sin_contar_dos_veces_los_cacheados() -> None:
    cliente = OpenAILLM(SDKOpenAIFalso(entrada=1000, salida=200, cacheados=300), "gpt-prueba")
    assert estructurado(None, "hola", Salida, cliente=cliente) == Salida(texto="ok")
    assert estructurado(None, "chao", Salida, cliente=cliente) == Salida(texto="ok")
    tokens = costo.resumen()["llm_tokens_hoy"]
    assert tokens == {"entrada": 1400, "salida": 400, "cacheados": 600,
                      "por_modelo": {"gpt-prueba": {"entrada": 1400, "salida": 400,
                                                    "cacheados": 600}}}


def test_lo_que_sale_de_la_cache_de_respuestas_no_suma_tokens() -> None:
    sdk = SDKOpenAIFalso(entrada=100, salida=10, cacheados=0)
    cliente = OpenAILLM(sdk, "gpt-prueba")
    estructurado(None, "hola", Salida, cliente=cliente)
    estructurado(None, "hola", Salida, cliente=cliente)
    assert sdk.llamadas == 1
    assert costo.resumen()["llm_tokens_hoy"]["entrada"] == 100


def test_una_respuesta_cortada_igual_suma_lo_que_se_pagó() -> None:
    cliente = OpenAILLM(SDKOpenAIFalso(50, 2000, 0, status="incomplete"), "gpt-prueba")
    assert estructurado(None, "hola", Salida, cliente=cliente) is None
    assert costo.resumen()["llm_tokens_hoy"]["salida"] == 2000


def test_anthropic_suma_entrada_salida_y_lectura_de_cache() -> None:
    cliente = ClaudeLLM(SDKAnthropicFalso(entrada=500, salida=80, cacheados=1000), "claude-x")
    assert estructurado(None, "hola", Salida, cliente=cliente) == Salida(texto="ok")
    por_modelo = costo.resumen()["llm_tokens_hoy"]["por_modelo"]
    assert por_modelo == {"claude-x": {"entrada": 500, "salida": 80, "cacheados": 1000}}


def test_sin_precio_el_costo_es_null_y_lo_dice() -> None:
    estructurado(None, "hola", Salida, cliente=OpenAILLM(SDKOpenAIFalso(10, 10, 0), "gpt-x"))
    resumen = costo.resumen()
    assert resumen["llm_costo_hoy_usd"] is None
    assert resumen["llm_costo_total_usd"] is None
    assert resumen["costo"] == "sin precio configurado"


def test_con_precio_calcula_el_costo_por_millon(monkeypatch: pytest.MonkeyPatch) -> None:
    _precios(monkeypatch, entrada="2", salida="8", cache="0.5")
    cliente = OpenAILLM(SDKOpenAIFalso(entrada=1_000_000, salida=500_000, cacheados=400_000),
                        "gpt-x")
    estructurado(None, "hola", Salida, cliente=cliente)
    resumen = costo.resumen()
    # 600k entrada * 2 + 500k salida * 8 + 400k cacheados * 0,5 (USD por millón)
    assert resumen["llm_costo_hoy_usd"] == pytest.approx(1.2 + 4.0 + 0.2)
    assert resumen["llm_costo_total_usd"] == pytest.approx(5.4)
    assert "costo" not in resumen


def test_sin_precio_de_cache_los_cacheados_se_cobran_como_entrada(
        monkeypatch: pytest.MonkeyPatch) -> None:
    _precios(monkeypatch, entrada="2", salida="8")
    assert costo.costo_usd({"m": costo.Tokens(entrada=0, salida=0, cacheados=1_000_000)}) == 2.0


def test_el_total_suma_dias_anteriores(monkeypatch: pytest.MonkeyPatch) -> None:
    _precios(monkeypatch, entrada="1", salida="1")
    gasto.almacen().sumar_tokens_llm("2026-01-01", "gpt-x", 1_000_000, 0, 0)
    gasto.almacen().sumar_tokens_llm(gasto.hoy(), "gpt-x", 0, 500_000, 0)
    resumen = costo.resumen()
    assert resumen["llm_costo_hoy_usd"] == pytest.approx(0.5)
    assert resumen["llm_costo_total_usd"] == pytest.approx(1.5)


@pytest.mark.parametrize("valor", ["abc", "-1", ""])
def test_un_precio_invalido_se_ignora(monkeypatch: pytest.MonkeyPatch, valor: str) -> None:
    _precios(monkeypatch, entrada=valor, salida="8")
    assert costo.precio("gpt-x") is None


def test_si_el_almacen_de_tokens_falla_la_llamada_sigue_y_salud_da_null() -> None:
    class Roto(type(gasto.almacen())):  # type: ignore[misc]
        def sumar_tokens_llm(self, *_: object) -> None:
            raise RuntimeError("base caída")

        def tokens_llm(self, dia: str | None = None) -> dict:
            raise RuntimeError("base caída")

    gasto.usar_almacen(Roto())
    cliente = OpenAILLM(SDKOpenAIFalso(10, 10, 0), "gpt-x")
    assert estructurado(None, "hola", Salida, cliente=cliente) == Salida(texto="ok")
    resumen = costo.resumen()
    assert resumen["llm_tokens_hoy"] is None and resumen["llm_costo_hoy_usd"] is None
