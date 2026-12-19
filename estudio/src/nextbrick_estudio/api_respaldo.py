"""Rutas de respaldo y restauración (ver `respaldo`). `api.crear_router` las incluye.

  GET  /licitaciones/{id}/respaldo          JSON versionado con todo lo de esa licitación
                                            (`formato: "nextbrick-respaldo"`, `version: 1`)
  POST /licitaciones/respaldo               cuerpo: el JSON del respaldo. Crea una licitación
       ?reemplazar=1                        con id nuevo; `reemplazar` usa el mismo id (solo
       ?sobre_demo=1                        creadas); `sobre_demo` reinicia la demo y carga el
                                            respaldo encima (sin el flag, una demo da 409).
                                            201 {ok, id, origen, modo, secciones, ...}
                                            400 no es un respaldo · 409 conflicto con el destino
                                            422 versión desconocida o datos inválidos
                                            413 más de 5 MB · 429 más de 5 por minuto por IP
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, HTTPException, Request

from nextbrick_estudio import auditoria, respaldo
from nextbrick_estudio.limite import LimitePorIP, ip_de
from nextbrick_estudio.servicio import NoEncontrado, Servicio

MAX_RESTAURACIONES_POR_MINUTO = 5


def crear_router_respaldo(obtener: Callable[[], Servicio],
                          limite: LimitePorIP | None = None) -> APIRouter:
    router = APIRouter(tags=["estudio"])
    limite_restaurar = limite or LimitePorIP(maximo=MAX_RESTAURACIONES_POR_MINUTO)

    @router.get("/licitaciones/{licitacion_id}/respaldo")
    def get_respaldo(licitacion_id: str) -> dict[str, Any]:
        try:
            return respaldo.exportar(obtener(), licitacion_id)
        except NoEncontrado as e:
            raise HTTPException(status_code=404, detail=str(e).strip("'")) from e

    @router.post("/licitaciones/respaldo", status_code=201)
    async def post_restaurar(request: Request, reemplazar: bool = False,
                             sobre_demo: bool = False) -> dict[str, Any]:
        crudo = await request.body()
        if len(crudo) > respaldo.MAX_BYTES:
            raise HTTPException(status_code=413, detail=(
                f"El respaldo pesa más de {respaldo.MAX_BYTES // (1024 * 1024)} MB."))
        if not limite_restaurar.permitir(ip_de(request)):
            raise HTTPException(status_code=429, headers={"Retry-After": "60"}, detail=(
                f"Demasiadas restauraciones desde tu conexión (máximo "
                f"{limite_restaurar.maximo} por minuto). Espera un minuto."))
        try:
            cuerpo = json.loads(crudo)
        except (ValueError, UnicodeDecodeError) as e:
            raise HTTPException(status_code=400, detail="El respaldo no es un JSON válido.") from e
        autor = auditoria.autor_de(request, cuerpo.get("autor") if isinstance(cuerpo, dict)
                                   else None)
        try:
            return respaldo.restaurar(obtener(), cuerpo, autor, reemplazar=reemplazar,
                                      sobre_demo=sobre_demo)
        except respaldo.RespaldoInvalido as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
        except (respaldo.VersionDesconocida, respaldo.DatosInvalidos) as e:
            raise HTTPException(status_code=422, detail=str(e)) from e
        except respaldo.ConflictoRestauracion as e:
            raise HTTPException(status_code=409, detail=str(e)) from e

    return router
