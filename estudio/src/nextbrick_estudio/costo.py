"""Cuánto gastamos del modelo: tokens por llamada real y costo estimado en USD.

Cada llamada real (no las que salen de la caché) suma sus tokens al día (UTC) y al modelo en el
almacén de `gasto` (tabla `estudio_llm_tokens` si hay Postgres; en memoria si no). Se normaliza
igual para los dos proveedores:
  - `entrada`: tokens de entrada cobrados a precio completo (sin los cacheados);
  - `cacheados`: tokens de entrada leídos de la caché del proveedor;
  - `salida`: tokens de salida (en OpenAI incluye los de razonamiento).
OpenAI informa `input_tokens` con los cacheados adentro (`input_tokens_details.cached_tokens`), así
que se restan; Anthropic los informa aparte (`cache_read_input_tokens`) y suma la escritura en caché
(`cache_creation_input_tokens`) a la entrada.

Precios en USD por millón de tokens: `PRECIOS_POR_MODELO` (vacío a propósito: no se inventan
precios) o las variables `LLM_PRECIO_ENTRADA_USD_MTOK`, `LLM_PRECIO_SALIDA_USD_MTOK` y
`LLM_PRECIO_CACHE_USD_MTOK`, que valen para todos los modelos. Sin precio de entrada y salida el
costo es None. Sin precio de caché, los cacheados se cobran como entrada (cota superior).
"""

from __future__ import annotations

import logging
import os
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from nextbrick_estudio import gasto

logger = logging.getLogger("nextbrick.estudio.costo")

VARIABLE_PRECIO_ENTRADA = "LLM_PRECIO_ENTRADA_USD_MTOK"
VARIABLE_PRECIO_SALIDA = "LLM_PRECIO_SALIDA_USD_MTOK"
VARIABLE_PRECIO_CACHE = "LLM_PRECIO_CACHE_USD_MTOK"
SIN_PRECIO = "sin precio configurado"
MILLON = 1_000_000


@dataclass(frozen=True)
class Tokens:
    entrada: int = 0
    salida: int = 0
    cacheados: int = 0

    def __add__(self, otro: Tokens) -> Tokens:
        return Tokens(self.entrada + otro.entrada, self.salida + otro.salida,
                      self.cacheados + otro.cacheados)

    def como_dict(self) -> dict[str, int]:
        return {"entrada": self.entrada, "salida": self.salida, "cacheados": self.cacheados}


@dataclass(frozen=True)
class Precio:
    """USD por millón de tokens. `cache` None: los cacheados se cobran como entrada."""

    entrada: float
    salida: float
    cache: float | None = None


# Precio oficial por modelo, solo si se conoce de una fuente. Vacío: se configura por variable.
PRECIOS_POR_MODELO: Mapping[str, Precio] = {}


def _entero(valor: Any) -> int:
    try:
        return max(0, int(valor or 0))
    except (TypeError, ValueError):
        return 0


def tokens_openai(respuesta: Any) -> Tokens | None:
    """Tokens de una respuesta de la Responses API (`usage`), o None si no vienen."""
    uso = getattr(respuesta, "usage", None)
    if uso is None:
        return None
    detalle = getattr(uso, "input_tokens_details", None)
    cacheados = _entero(getattr(detalle, "cached_tokens", 0))
    entrada = _entero(getattr(uso, "input_tokens", 0))
    return Tokens(max(0, entrada - cacheados), _entero(getattr(uso, "output_tokens", 0)),
                  cacheados)


def tokens_anthropic(respuesta: Any) -> Tokens | None:
    """Tokens de una respuesta de Messages (`usage`), o None si no vienen."""
    uso = getattr(respuesta, "usage", None)
    if uso is None:
        return None
    entrada = (_entero(getattr(uso, "input_tokens", 0))
               + _entero(getattr(uso, "cache_creation_input_tokens", 0)))
    return Tokens(entrada, _entero(getattr(uso, "output_tokens", 0)),
                  _entero(getattr(uso, "cache_read_input_tokens", 0)))


def registrar(modelo: str, tokens: Tokens | None) -> None:
    """Suma los tokens de una llamada real. Nunca lanza: medir no rompe el flujo."""
    if tokens is None:
        return
    try:
        gasto.almacen().sumar_tokens_llm(gasto.hoy(), modelo or "desconocido", tokens.entrada,
                                         tokens.salida, tokens.cacheados)
    except Exception:
        logger.warning("No se pudieron guardar los tokens del modelo", exc_info=True)


def _precio_env(variable: str) -> float | None:
    crudo = (os.environ.get(variable) or "").strip()
    if not crudo:
        return None
    try:
        valor = float(crudo)
    except ValueError:
        logger.warning("%s=%r no es un número; se ignora", variable, crudo)
        return None
    if valor < 0:
        logger.warning("%s=%r es negativo; se ignora", variable, crudo)
        return None
    return valor


def precio(modelo: str) -> Precio | None:
    """Precio del modelo: las variables de entorno mandan; si no, `PRECIOS_POR_MODELO`."""
    base = PRECIOS_POR_MODELO.get(modelo)
    entrada = _precio_env(VARIABLE_PRECIO_ENTRADA)
    salida = _precio_env(VARIABLE_PRECIO_SALIDA)
    cache = _precio_env(VARIABLE_PRECIO_CACHE)
    entrada = entrada if entrada is not None else (base.entrada if base else None)
    salida = salida if salida is not None else (base.salida if base else None)
    cache = cache if cache is not None else (base.cache if base else None)
    if entrada is None or salida is None:
        return None
    return Precio(entrada, salida, cache)


def costo_usd(por_modelo: Mapping[str, Tokens]) -> float | None:
    """Costo estimado; None si algún modelo con tokens no tiene precio (o no hay precio)."""
    total = 0.0
    for modelo, tokens in por_modelo.items():
        p = precio(modelo)
        if p is None:
            return None
        cache = p.cache if p.cache is not None else p.entrada
        total += (tokens.entrada * p.entrada + tokens.salida * p.salida
                  + tokens.cacheados * cache) / MILLON
    if not por_modelo and precio("") is None:
        return None
    return round(total, 6)


def _leer(dia: str | None) -> dict[str, Tokens] | None:
    try:
        filas = gasto.almacen().tokens_llm(dia)
    except Exception:
        logger.warning("No se pudieron leer los tokens del modelo", exc_info=True)
        return None
    return {modelo: Tokens(_entero(t.get("entrada")), _entero(t.get("salida")),
                           _entero(t.get("cacheados")))
            for modelo, t in filas.items()}


def resumen() -> dict[str, Any]:
    """Para `/api/salud`: tokens de hoy por modelo y costo de hoy y total (None sin precio)."""
    hoy = _leer(gasto.hoy())
    total = _leer(None)
    tokens_hoy: dict[str, Any] | None = None
    if hoy is not None:
        suma = sum(hoy.values(), Tokens())
        tokens_hoy = {**suma.como_dict(),
                      "por_modelo": {m: t.como_dict() for m, t in sorted(hoy.items())}}
    costo_hoy = costo_usd(hoy) if hoy is not None else None
    costo_total = costo_usd(total) if total is not None else None
    salida: dict[str, Any] = {"llm_tokens_hoy": tokens_hoy, "llm_costo_hoy_usd": costo_hoy,
                              "llm_costo_total_usd": costo_total}
    if (hoy is not None and costo_hoy is None) or (total is not None and costo_total is None):
        salida["costo"] = SIN_PRECIO
    return salida
