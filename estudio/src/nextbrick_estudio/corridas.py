"""Corridas guardadas del agente (`estudio_corridas`): lista resumida y una por id.

La bitácora «Lo que hice solo» necesita ver las revisiones anteriores, no solo la última
(`GET /agente`). Cada corrida guardada trae `canal`: por dónde llegó lo que la gatilló.

- `subida`: una cotización subida desde la web (corrida enfocada en ese oferente).
- `correo`: cotizaciones que llegaron por correo (ingesta o asignación desde la bandeja).
- `manual`: la persona pidió revisar (`POST /agente`).
- `None`: corridas guardadas antes de este campo.

`reiniciar` borra las corridas de la licitación (la bitácora no cuenta revisiones de
cotizaciones que ya no están).
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Literal

from nextbrick_estudio import textos

if TYPE_CHECKING:
    from nextbrick_estudio.servicio import Servicio

logger = logging.getLogger("nextbrick.estudio.corridas")

Json = dict[str, Any]
Canal = Literal["subida", "correo", "manual"]
CANALES: tuple[str, ...] = ("subida", "correo", "manual")
LIMITE_POR_DEFECTO = 20
LIMITE_MAXIMO = 100


class CorridaNoEncontrada(LookupError):
    """La licitación no tiene una corrida con ese id (404)."""


def con_canal(corrida: Mapping[str, Any]) -> Json:
    """La corrida con `canal` siempre presente (None en las guardadas antes del campo) y el
    resumen con el texto de hoy (las guardadas antes traen plurales y frases viejas)."""
    return {"canal": None, **dict(corrida),
            "resumen": textos.resumen_vigente(corrida.get("resumen")),
            **({"pasos": textos.pasos_vigentes(corrida["pasos"])} if "pasos" in corrida else {})}


def resumen(corrida: Mapping[str, Any]) -> Json:
    """Lo justo para listar: sin pasos ni preguntas (solo cuántos)."""
    return {
        "corrida_id": corrida.get("corrida_id"),
        "creada_en": corrida.get("creada_en"),
        "duracion_s": corrida.get("duracion_s"),
        "modo": corrida.get("modo"),
        "alcance": corrida.get("alcance"),
        "canal": corrida.get("canal"),
        "terminado_por": corrida.get("terminado_por"),
        "resumen": textos.resumen_vigente(corrida.get("resumen")),
        "recomendacion": corrida.get("recomendacion"),
        "n_pasos": len(corrida.get("pasos") or ()),
        "n_preguntas": len(corrida.get("preguntas") or ()),
    }


def listar(servicio: Servicio, licitacion_id: str,
           limite: int = LIMITE_POR_DEFECTO) -> Json:
    """`{licitacion_id, total, corridas: [resumen]}`, de la más reciente a la más antigua.
    Lanza `NoEncontrado` si la licitación no existe."""
    servicio.resultado(licitacion_id)
    todas = servicio.repo.corridas(licitacion_id)
    recientes = tuple(reversed(todas))[:max(1, min(limite, LIMITE_MAXIMO))]
    return {"licitacion_id": licitacion_id, "total": len(todas),
            "corridas": [resumen(c) for c in recientes]}


def obtener(servicio: Servicio, licitacion_id: str, corrida_id: str) -> Json:
    """La corrida completa (como `GET /agente`). Lanza `NoEncontrado` o `CorridaNoEncontrada`."""
    servicio.resultado(licitacion_id)
    corrida = next((c for c in servicio.repo.corridas(licitacion_id)
                    if c.get("corrida_id") == corrida_id), None)
    if corrida is None:
        raise CorridaNoEncontrada(
            f"No hay una corrida {corrida_id} del agente en {licitacion_id}")
    return con_canal(corrida)
