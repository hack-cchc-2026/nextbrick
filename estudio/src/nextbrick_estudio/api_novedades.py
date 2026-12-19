"""Rutas de novedades (ver `novedades`). `api.crear_router` las incluye bajo `/api/estudio`.

  GET /licitaciones/{id}/novedades?desde=ISO   lo que pasó en esa licitación después de `desde`
  GET /novedades?desde=ISO                      las últimas 50 de todas las licitaciones
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException

from nextbrick_estudio import novedades
from nextbrick_estudio.servicio import NoEncontrado, Servicio


def _desde(texto: str | None) -> datetime | None:
    if texto is None or not texto.strip():
        return None
    try:
        return novedades.leer_fecha(texto)
    except novedades.FechaInvalida as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


def crear_router_novedades(obtener: Callable[[], Servicio]) -> APIRouter:
    router = APIRouter(tags=["estudio"])

    @router.get("/licitaciones/{licitacion_id}/novedades")
    def get_novedades(licitacion_id: str, desde: str | None = None) -> dict[str, Any]:
        servicio = obtener()
        try:
            servicio.resultado_base(licitacion_id)
        except NoEncontrado as e:
            raise HTTPException(status_code=404, detail=str(e).strip("'")) from e
        return novedades.respuesta(novedades.de_licitacion(servicio, licitacion_id),
                                   _desde(desde), licitacion_id)

    @router.get("/novedades")
    def get_novedades_global(desde: str | None = None) -> dict[str, Any]:
        return novedades.globales(obtener(), _desde(desde))

    return router
