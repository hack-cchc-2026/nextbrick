"""`GET /uf?fecha=AAAA-MM-DD`: la UF de una fecha (para el front y para depurar)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

from fastapi import APIRouter, HTTPException

from nextbrick_estudio import historico_lectura as hl
from nextbrick_estudio.uf_historica import UFEnFecha, uf_por_fecha_por_defecto

MAX_DIAS_FUTURO = 366  # evita que una fecha absurda dispare llamadas a mindicador.cl


def crear_router_uf(uf_en: Callable[[date], UFEnFecha] | None = None) -> APIRouter:
    router = APIRouter(tags=["estudio-uf"])
    buscar = uf_en or (lambda dia: uf_por_fecha_por_defecto().uf_en(dia))

    @router.get("/uf")
    def get_uf(fecha: str) -> dict[str, Any]:
        try:
            dia = date.fromisoformat(fecha)
        except ValueError as e:
            raise HTTPException(status_code=422, detail="La fecha debe ser AAAA-MM-DD.") from e
        if dia < hl.FECHA_MINIMA or dia > date.today() + timedelta(days=MAX_DIAS_FUTURO):
            raise HTTPException(status_code=422, detail="Fecha fuera de rango.")
        r = buscar(dia)
        return {"fecha": r.valor.fecha, "valor_clp": r.valor.valor_clp,
                "fuente": r.valor.fuente.model_dump(mode="json"), "aproximada": r.aproximada}

    return router
