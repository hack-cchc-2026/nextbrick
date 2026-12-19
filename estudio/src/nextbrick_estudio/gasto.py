"""Tope de gasto del modelo: contador de llamadas por día y caché de respuestas ya pagadas.

La app es pública y la clave del modelo tiene un presupuesto chico. Por eso:
  - cada llamada real al modelo reserva un cupo del día (UTC) en el almacén (Postgres si hay
    `DATABASE_URL`, así el tope es global entre instancias); el tope sale de
    `LLM_MAX_LLAMADAS_DIA` (por omisión 200). Sin cupo, no se llama y quien llama sigue sin
    modelo (plantilla o persona), con un aviso en el log;
  - la respuesta del modelo se guarda con una clave hecha de la pregunta: la misma pregunta
    (p. ej. al procesar la licitación demo en cada arranque en frío) no se paga dos veces.
Si el almacén falla, no se llama al modelo (falla cerrado): el dinero importa más que el texto.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
from collections.abc import Mapping
from datetime import datetime, timezone
from typing import Any, Protocol

from pydantic import BaseModel, ValidationError

logger = logging.getLogger("nextbrick.estudio.gasto")

VARIABLE_TOPE = "LLM_MAX_LLAMADAS_DIA"
TOPE_POR_OMISION = 200


class AlmacenGasto(Protocol):
    """La parte de `Repositorio` que usa el tope de gasto."""

    def respuesta_llm(self, clave: str) -> Mapping[str, Any] | None: ...

    def guardar_respuesta_llm(self, clave: str, respuesta: Mapping[str, Any]) -> None: ...

    def reservar_llamada_llm(self, dia: str, tope: int) -> bool: ...

    def llamadas_llm(self, dia: str) -> int: ...

    def sumar_tokens_llm(self, dia: str, modelo: str, entrada: int, salida: int,
                         cacheados: int) -> None: ...

    def tokens_llm(self, dia: str | None = None) -> Mapping[str, Mapping[str, int]]: ...


def _almacen_memoria() -> AlmacenGasto:
    from nextbrick_estudio.repositorio import RepositorioMemoria
    return RepositorioMemoria()


_almacen: AlmacenGasto = _almacen_memoria()


def usar_almacen(almacen: AlmacenGasto) -> None:
    """Dónde se cuentan las llamadas y se guardan las respuestas (la API pasa el repositorio)."""
    global _almacen
    _almacen = almacen


def almacen() -> AlmacenGasto:
    return _almacen


def tope_dia() -> int:
    crudo = (os.environ.get(VARIABLE_TOPE) or "").strip()
    if not crudo:
        return TOPE_POR_OMISION
    try:
        return max(0, int(crudo))
    except ValueError:
        logger.warning("%s=%r no es un entero; se usa %d", VARIABLE_TOPE, crudo, TOPE_POR_OMISION)
        return TOPE_POR_OMISION


def hoy() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def reservar_llamada() -> bool:
    """True si hay cupo hoy (y lo consume). False si se llegó al tope o el almacén falla."""
    tope = tope_dia()
    try:
        reservada = _almacen.reservar_llamada_llm(hoy(), tope)
    except Exception:
        logger.warning("No se pudo contar la llamada al modelo; no se llama (falla cerrado)",
                       exc_info=True)
        return False
    if not reservada:
        logger.warning("Tope diario del modelo alcanzado (%s=%d): se sigue sin modelo",
                       VARIABLE_TOPE, tope)
    return reservada


def uso() -> dict[str, int | None]:
    """Para `/api/salud`: llamadas de hoy (None si el almacén no responde) y el tope."""
    try:
        llamadas: int | None = _almacen.llamadas_llm(hoy())
    except Exception:
        logger.warning("No se pudo leer el contador del modelo", exc_info=True)
        llamadas = None
    return {"llm_llamadas_hoy": llamadas, "llm_tope_dia": tope_dia()}


def clave(*partes: object) -> str:
    """Hash estable de la pregunta (proveedor, modelo, esquema, textos, hash del PDF)."""
    texto = json.dumps([str(p) for p in partes], ensure_ascii=False)
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def leer_respuesta[T: BaseModel](clave_: str, schema: type[T]) -> T | None:
    try:
        guardada = _almacen.respuesta_llm(clave_)
    except Exception:
        logger.warning("No se pudo leer la caché del modelo", exc_info=True)
        return None
    if guardada is None:
        return None
    try:
        return schema.model_validate(dict(guardada))
    except ValidationError:
        logger.warning("Respuesta guardada con otro formato; se ignora")
        return None


def guardar_respuesta(clave_: str, salida: BaseModel) -> None:
    try:
        _almacen.guardar_respuesta_llm(clave_, salida.model_dump(mode="json"))
    except Exception:
        logger.warning("No se pudo guardar la respuesta del modelo en la caché", exc_info=True)
