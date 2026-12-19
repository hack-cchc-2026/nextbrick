"""Rutas del paso 11 (cierre de contrato). Ver `cierre`.

  POST /licitaciones/{id}/cierre   registra el cierre (409 si no está adjudicada)
  GET  /licitaciones/{id}/cierre   el cierre guardado (404 si no hay)
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import date
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from nextbrick_estudio import auditoria, cierre
from nextbrick_estudio.servicio import NoEncontrado, Servicio

logger = logging.getLogger("nextbrick.estudio.cierre_api")


class CuerpoAumento(BaseModel):
    partida_codigo: str | None = Field(None, max_length=40)
    descripcion: str = Field(min_length=1, max_length=200)
    monto_clp: float = Field(ge=0)
    motivo: str = Field(min_length=1, max_length=200)


class CuerpoCierre(BaseModel):
    monto_final_clp: float = Field(gt=0)
    fecha_termino: date
    atraso_dias: int = Field(ge=0, le=3650)
    aumentos: list[CuerpoAumento] = Field(default_factory=list, max_length=200)
    ppc: float | None = Field(None, ge=0, le=100)
    nota: str | None = Field(None, max_length=1000)
    autor: str | None = None


def crear_router_cierre(obtener: Callable[[], Servicio],
                        uf_en: cierre.UFHistorica | None = None) -> APIRouter:
    """`uf_en(fecha)` da la UF de una fecha (por defecto, `uf_historica`)."""
    router = APIRouter(tags=["estudio-cierre"])

    def historica() -> cierre.UFHistorica:
        return uf_en or cierre.uf_por_defecto()

    @router.post("/licitaciones/{licitacion_id}/cierre")
    def post_cierre(licitacion_id: str, cuerpo: CuerpoCierre,
                    request: Request) -> dict[str, Any]:
        datos = {**cuerpo.model_dump(exclude={"autor", "fecha_termino"}),
                 "fecha_termino": cuerpo.fecha_termino.isoformat(),
                 "aumentos": [a.model_dump() for a in cuerpo.aumentos]}
        autor = auditoria.autor_de(request, cuerpo.autor)
        try:
            return cierre.cerrar(obtener(), licitacion_id, datos, autor, historica())
        except NoEncontrado as e:
            raise HTTPException(status_code=404, detail=str(e).strip("'")) from e
        except cierre.SinAdjudicar as e:
            raise HTTPException(status_code=409, detail=str(e)) from e
        except cierre.CierreInvalido as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
        except cierre.CierreNoGuardado as e:
            raise HTTPException(status_code=503, detail=str(e)) from e

    @router.get("/licitaciones/{licitacion_id}/cierre")
    def get_cierre(licitacion_id: str) -> dict[str, Any]:
        try:
            return cierre.leer(obtener(), licitacion_id)
        except LookupError as e:  # NoEncontrado también es LookupError
            raise HTTPException(status_code=404, detail=str(e).strip("'")) from e

    return router
