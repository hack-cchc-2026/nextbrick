"""Rutas del catálogo administrable. `api.crear_router` las incluye bajo `/api/estudio`.

  GET    /catalogo?especialidad=&q=     {partidas: [...], total, especialidades,
                                        unidades_validas, persistencia}
  GET    /catalogo/{codigo}             una partida (404 si no existe)
  POST   /catalogo                      {codigo?, nombre, unidad, especialidad, sinonimos?,
                                        autor?} -> 201 con la partida (422 datos inválidos,
                                        409 si el código ya existe)
  PATCH  /catalogo/{codigo}             {nombre?, unidad?, autor?}; las base solo el nombre
                                        visible (403 si se cambia su unidad)
  DELETE /catalogo/{codigo}             solo agregadas sin uso (403 base, 404, 409 con `usos`)
  POST   /catalogo/importar             multipart `archivo` (csv/xlsx, máx. 4 MB):
                                        {agregadas, actualizadas, dudosas: [{fila, motivo}]}

Las escrituras aceptan `autor` (cuerpo o cabecera `X-Autor`), quedan en la auditoría y tienen
límite por IP (`MAX_ESCRITURAS_POR_MINUTO`, 429).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel

from nextbrick_estudio import auditoria, catalogo, catalogo_importar
from nextbrick_estudio import historico_lectura as hl
from nextbrick_estudio.limite import LimitePorIP, ip_de
from nextbrick_estudio.servicio import NoEncontrado, Servicio

logger = logging.getLogger("nextbrick.estudio.catalogo")

MAX_ESCRITURAS_POR_MINUTO = 10


class CuerpoPartida(BaseModel):
    codigo: str | None = None
    nombre: str | None = None
    unidad: str | None = None
    especialidad: str | None = None
    sinonimos: list[str] | None = None
    autor: str | None = None


class CuerpoAjuste(BaseModel):
    nombre: str | None = None
    unidad: str | None = None
    autor: str | None = None


def _limitar(limite: LimitePorIP, request: Request) -> None:
    if not limite.permitir(ip_de(request)):
        raise HTTPException(status_code=429, headers={"Retry-After": "60"}, detail=(
            f"Demasiados cambios al catálogo desde tu conexión (máximo {limite.maximo} por "
            "minuto). Espera un minuto."))


def _guardado(accion: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    """Traduce los errores del catálogo a HTTP; si falla la base, 503."""
    try:
        return accion()
    except HTTPException:
        raise
    except NoEncontrado as e:
        raise HTTPException(status_code=404, detail=str(e).strip("'")) from e
    except catalogo.PartidaInvalida as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except catalogo.PartidaBase as e:
        raise HTTPException(status_code=403, detail=str(e)) from e
    except catalogo.PartidaDuplicada as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    except catalogo.PartidaEnUso as e:
        raise HTTPException(status_code=409, detail={"mensaje": str(e), "usos": e.usos}) from e
    except Exception as e:
        logger.error("No se pudo guardar el cambio al catálogo", exc_info=True)
        raise HTTPException(status_code=503, detail=(
            "No se pudo guardar el cambio al catálogo. Intenta de nuevo en un momento.")) from e


def _hojas(archivo: UploadFile | None) -> tuple[str, list]:
    try:
        if archivo is None:
            raise hl.HistoricoInvalido("Falta el archivo del catálogo (campo «archivo»).")
        contenido = archivo.file.read(hl.MAX_BYTES + 1)
        extension = hl.validar_archivo(archivo.filename, contenido)
        nombre = (archivo.filename or "").replace("\\", "/").rsplit("/", 1)[-1][:80]
        return nombre, hl.grillas(extension, contenido)
    except hl.HistoricoMuyGrande as e:
        raise HTTPException(status_code=413, detail=str(e)) from e
    except hl.HistoricoInvalido as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except hl.HistoricoIlegible as e:
        raise HTTPException(status_code=422, detail=str(e)) from e


def crear_router_catalogo(obtener: Callable[[], Servicio],
                          limite: LimitePorIP | None = None) -> APIRouter:
    router = APIRouter(tags=["estudio-catalogo"])
    limite_escrituras = limite or LimitePorIP(maximo=MAX_ESCRITURAS_POR_MINUTO)

    @router.get("/catalogo")
    def get_catalogo(especialidad: str | None = None, q: str | None = None) -> dict[str, Any]:
        return _guardado(lambda: catalogo.listar(obtener(), especialidad, q))

    @router.post("/catalogo/importar")
    def post_importar(request: Request, archivo: UploadFile | None = File(None),
                      autor: str | None = Form(None)) -> dict[str, Any]:
        nombre, hojas = _hojas(archivo)
        _limitar(limite_escrituras, request)
        quien = auditoria.autor_de(request, autor)

        def importar() -> dict[str, Any]:
            try:
                return catalogo_importar.importar(obtener(), hojas, nombre, quien)
            except hl.HistoricoInvalido as e:
                raise HTTPException(status_code=400, detail=str(e)) from e
            except hl.HistoricoIlegible as e:
                raise HTTPException(status_code=422, detail=str(e)) from e

        return _guardado(importar)

    @router.get("/catalogo/{codigo}")
    def get_partida(codigo: str) -> dict[str, Any]:
        return _guardado(lambda: catalogo.partida(obtener(), codigo.strip().upper()))

    @router.post("/catalogo", status_code=201)
    def post_partida(cuerpo: CuerpoPartida, request: Request) -> dict[str, Any]:
        _limitar(limite_escrituras, request)
        quien = auditoria.autor_de(request, cuerpo.autor)
        return _guardado(lambda: catalogo.agregar(obtener(), cuerpo.model_dump(), quien))

    @router.patch("/catalogo/{codigo}")
    def patch_partida(codigo: str, cuerpo: CuerpoAjuste, request: Request) -> dict[str, Any]:
        _limitar(limite_escrituras, request)
        quien = auditoria.autor_de(request, cuerpo.autor)
        return _guardado(lambda: catalogo.actualizar(obtener(), codigo, cuerpo.nombre,
                                                     cuerpo.unidad, quien))

    @router.delete("/catalogo/{codigo}")
    def delete_partida(codigo: str, request: Request,
                       cuerpo: auditoria.CuerpoAutor | None = None) -> dict[str, Any]:
        _limitar(limite_escrituras, request)
        quien = auditoria.autor_de(request, cuerpo.autor if cuerpo else None)
        return _guardado(lambda: catalogo.borrar(obtener(), codigo, quien))

    return router
