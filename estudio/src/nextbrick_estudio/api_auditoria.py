"""Rutas de auditoría y sinónimos. `api.crear_router` las incluye bajo `/api/estudio`.

  GET    /licitaciones/{id}/auditoria   eventos de esa licitación más los de sinónimos
                                        que afectan sus líneas, en orden cronológico
  GET    /auditoria                     todos los eventos (los de sinónimos no tienen
                                        licitación); los últimos `MAX_EVENTOS_GLOBAL`
  GET    /sinonimos                     {aprendidos: [...], catalogo: [...]}
  POST   /sinonimos                     {texto, codigo, autor?} -> 201 con el sinónimo y
                                        `reemplazo` ({antes} o null); 422 si el código no
                                        está en el catálogo; 429 sobre el límite por IP
  DELETE /sinonimos/{id}                borra un aprendido (404 si no existe o es de catálogo)
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from nextbrick_estudio import auditoria, sinonimos
from nextbrick_estudio.limite import LimitePorIP, ip_de
from nextbrick_estudio.servicio import NoEncontrado, Servicio

MAX_EVENTOS_GLOBAL = 500
MAX_LARGO_CUERPO = 2000  # barrera contra cuerpos enormes; el recorte fino lo hace cada módulo
MAX_LARGO_CODIGO = 40
MAX_SINONIMOS_POR_MINUTO = 10  # el mismo tope que las otras escrituras (catálogo)


class CuerpoSinonimo(BaseModel):
    texto: str = Field(max_length=MAX_LARGO_CUERPO)  # `sinonimos` exige 200 con su mensaje
    codigo: str = Field(max_length=MAX_LARGO_CODIGO)
    autor: str | None = Field(None, max_length=MAX_LARGO_CUERPO)


def _404(e: LookupError) -> HTTPException:
    return HTTPException(status_code=404, detail=str(e).strip("'"))


def crear_router_auditoria(obtener: Callable[[], Servicio],
                           limite: LimitePorIP | None = None) -> APIRouter:
    router = APIRouter(tags=["estudio"])
    limite_sinonimos = limite or LimitePorIP(maximo=MAX_SINONIMOS_POR_MINUTO)

    @router.get("/licitaciones/{licitacion_id}/auditoria")
    def get_auditoria(licitacion_id: str) -> list[dict[str, Any]]:
        servicio = obtener()
        try:
            servicio.resultado_base(licitacion_id)
        except NoEncontrado as e:
            raise _404(e) from e
        return sinonimos.eventos_de_licitacion(servicio, licitacion_id)

    @router.get("/auditoria")
    def get_auditoria_global() -> list[dict[str, Any]]:
        return auditoria.eventos(obtener().repo)[-MAX_EVENTOS_GLOBAL:]

    @router.get("/sinonimos")
    def get_sinonimos() -> dict[str, Any]:
        return sinonimos.listar(obtener())

    @router.post("/sinonimos", status_code=201)
    def post_sinonimo(cuerpo: CuerpoSinonimo, request: Request) -> dict[str, Any]:
        if not limite_sinonimos.permitir(ip_de(request)):
            raise HTTPException(status_code=429, headers={"Retry-After": "60"}, detail=(
                f"Demasiados sinónimos desde tu conexión (máximo {limite_sinonimos.maximo} "
                "por minuto). Espera un minuto."))
        try:
            return sinonimos.agregar(obtener(), cuerpo.texto, cuerpo.codigo,
                                     auditoria.autor_de(request, cuerpo.autor))
        except sinonimos.SinonimoInvalido as e:
            raise HTTPException(status_code=422, detail=str(e)) from e

    @router.delete("/sinonimos/{sinonimo_id}")
    def delete_sinonimo(sinonimo_id: str, request: Request,
                        cuerpo: auditoria.CuerpoAutor | None = None) -> dict[str, Any]:
        try:
            return sinonimos.borrar(obtener(), sinonimo_id,
                                    auditoria.autor_de(request, cuerpo.autor if cuerpo else None))
        except NoEncontrado as e:
            raise _404(e) from e

    return router
