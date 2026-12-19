"""Ruta para corregir la moneda y el IVA detectados en una cotización (ver `normalizacion`).

  POST /licitaciones/{id}/cotizaciones/{oferente}/normalizacion   {moneda?, iva?, autor?}
      moneda: CLP | UF · iva: incluido | neto | exento | desconocido. Lo que no venga se
      mantiene. Recalcula hallazgos y ranking y devuelve la cotización como en
      `GET /licitaciones/{id}` (con `moneda_original`, `iva_original`, `factor_aplicado`,
      `uf_usada`). Deja el evento `corregir_normalizacion` en la auditoría.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, model_validator

from nextbrick_estudio import auditoria
from nextbrick_estudio.modelos import EstadoIVA, Moneda
from nextbrick_estudio.servicio import NoEncontrado, Servicio


class CuerpoNormalizacion(BaseModel):
    moneda: Moneda | None = None
    iva: EstadoIVA | None = None
    autor: str | None = None

    @model_validator(mode="after")
    def _algo(self) -> CuerpoNormalizacion:
        if self.moneda is None and self.iva is None:
            raise ValueError("Indica `moneda` (CLP o UF) y/o `iva` "
                             "(incluido, neto, exento o desconocido).")
        return self


def crear_router_normalizacion(obtener: Callable[[], Servicio]) -> APIRouter:
    router = APIRouter(tags=["estudio"])

    @router.post("/licitaciones/{licitacion_id}/cotizaciones/{oferente}/normalizacion")
    def post_normalizacion(licitacion_id: str, oferente: str, cuerpo: CuerpoNormalizacion,
                           request: Request) -> dict[str, Any]:
        try:
            return auditoria.corregir_normalizacion(
                obtener(), licitacion_id, oferente, cuerpo.moneda, cuerpo.iva,
                auditoria.autor_de(request, cuerpo.autor))
        except NoEncontrado as e:
            raise HTTPException(status_code=404, detail=str(e).strip("'")) from e

    return router
