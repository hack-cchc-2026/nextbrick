"""Rutas de las corridas guardadas del agente (montadas en `/api/estudio`). Ver `corridas`.

  GET /licitaciones/{id}/corridas?limite=20     lista resumida, la más reciente primero
  GET /licitaciones/{id}/corridas/{corrida_id}  la corrida completa (404 si no es de ahí)
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from nextbrick_estudio import corridas
from nextbrick_estudio.servicio import NoEncontrado, Servicio


def crear_router_corridas(obtener: Callable[[], Servicio]) -> APIRouter:
    router = APIRouter(tags=["agente"])

    @router.get("/licitaciones/{licitacion_id}/corridas")
    def get_corridas(licitacion_id: str,
                     limite: int = Query(corridas.LIMITE_POR_DEFECTO, ge=1,
                                         le=corridas.LIMITE_MAXIMO)) -> dict[str, Any]:
        try:
            return corridas.listar(obtener(), licitacion_id, limite)
        except NoEncontrado as e:
            raise HTTPException(status_code=404, detail=str(e).strip("'")) from e

    @router.get("/licitaciones/{licitacion_id}/corridas/{corrida_id}")
    def get_corrida(licitacion_id: str, corrida_id: str) -> dict[str, Any]:
        try:
            return corridas.obtener(obtener(), licitacion_id, corrida_id)
        except (NoEncontrado, corridas.CorridaNoEncontrada) as e:
            raise HTTPException(status_code=404, detail=str(e).strip("'")) from e

    return router
