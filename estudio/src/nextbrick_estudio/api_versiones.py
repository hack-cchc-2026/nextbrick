"""Rutas de versiones de cotización y rondas de mejor oferta (ver `versiones` y `rondas`).

  GET  /licitaciones/{id}/cotizaciones/{oferente}/versiones        versiones del oferente
  GET  /licitaciones/{id}/cotizaciones/{oferente}/versiones/diff?de=&a=
                                               diferencias por código entre dos versiones
                                               (por omisión: la vigente contra la anterior)
  POST /licitaciones/{id}/cotizaciones/{oferente}/versiones/{n}/vigente
                                               deja vigente la versión n (auditoría)
  POST /licitaciones/{id}/rondas               {oferentes?, fecha_limite, nota?, preset?}:
                                               abre una ronda de mejor oferta (máx. 10/min/IP)
  GET  /licitaciones/{id}/rondas               rondas con quién respondió
  POST /licitaciones/{id}/rondas/{n}/cerrar    cierra: ranking antes/después y ahorro

Las que escriben aceptan `autor` (cuerpo o cabecera `X-Autor`) y dejan un evento.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from nextbrick_estudio import auditoria, invitados, rondas, versiones
from nextbrick_estudio.limite import LimitePorIP, ip_de
from nextbrick_estudio.llm import ClienteLLM
from nextbrick_estudio.servicio import NoEncontrado, Servicio

MAX_RONDAS_POR_MINUTO = 10


class CuerpoRonda(BaseModel):
    oferentes: list[str] | None = None
    fecha_limite: str
    nota: str | None = None
    preset: str | None = None
    autor: str | None = None


def _404(e: LookupError) -> HTTPException:
    return HTTPException(status_code=404, detail=str(e).strip("'"))


def crear_router_versiones(obtener: Callable[[], Servicio],
                           cliente_llm: Callable[[], ClienteLLM | None],
                           limite: LimitePorIP | None = None) -> APIRouter:
    router = APIRouter()
    limite_rondas = limite or LimitePorIP(maximo=MAX_RONDAS_POR_MINUTO)
    base = "/licitaciones/{licitacion_id}/cotizaciones/{oferente}/versiones"

    @router.get(base)
    def get_versiones(licitacion_id: str, oferente: str) -> dict[str, Any]:
        try:
            return versiones.listar(obtener(), licitacion_id, oferente)
        except (NoEncontrado, versiones.VersionNoEncontrada) as e:
            raise _404(e) from e

    @router.get(base + "/diff")
    def get_diff(licitacion_id: str, oferente: str, de: int | None = None,
                 a: int | None = None) -> dict[str, Any]:
        try:
            return versiones.diff(obtener(), licitacion_id, oferente, de, a)
        except (NoEncontrado, versiones.VersionNoEncontrada) as e:
            raise _404(e) from e

    @router.post(base + "/{numero}/vigente")
    def post_vigente(licitacion_id: str, oferente: str, numero: int, request: Request,
                     cuerpo: auditoria.CuerpoAutor | None = None) -> dict[str, Any]:
        servicio = obtener()
        try:
            respuesta = versiones.volver(servicio, licitacion_id, oferente, numero)
        except (NoEncontrado, versiones.VersionNoEncontrada) as e:
            raise _404(e) from e
        except invitados.LicitacionCerrada as e:
            raise HTTPException(status_code=409, detail=str(e)) from e
        auditoria.registrar(servicio.repo, licitacion_id=licitacion_id,
                            accion="cambiar_version_vigente", objetivo=respuesta["oferente"],
                            antes={"version": respuesta["vigente_anterior"]},
                            despues={"version": respuesta["vigente"]},
                            autor=auditoria.autor_de(request, cuerpo.autor if cuerpo else None))
        return respuesta

    @router.get("/licitaciones/{licitacion_id}/rondas")
    def get_rondas(licitacion_id: str) -> list[dict[str, Any]]:
        try:
            return rondas.listar(obtener(), licitacion_id)
        except NoEncontrado as e:
            raise _404(e) from e

    @router.post("/licitaciones/{licitacion_id}/rondas")
    def post_ronda(licitacion_id: str, cuerpo: CuerpoRonda, request: Request) -> dict[str, Any]:
        servicio = obtener()
        try:
            servicio.resultado_base(licitacion_id)
        except NoEncontrado as e:
            raise _404(e) from e
        if not limite_rondas.permitir(ip_de(request)):
            raise HTTPException(status_code=429, headers={"Retry-After": "60"}, detail=(
                f"Demasiadas rondas desde tu conexión (máximo {limite_rondas.maximo} por "
                "minuto). Espera un minuto."))
        try:
            ronda = rondas.abrir(servicio, licitacion_id, cuerpo.oferentes, cuerpo.fecha_limite,
                                 cuerpo.nota, cuerpo.preset, cliente_llm())
        except NoEncontrado as e:
            raise _404(e) from e
        except rondas.RondaInvalida as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
        except rondas.RondaEnConflicto as e:
            raise HTTPException(status_code=409, detail=str(e)) from e
        auditoria.registrar(servicio.repo, licitacion_id=licitacion_id, accion="abrir_ronda",
                            objetivo=str(ronda["numero"]), antes=None,
                            despues={"oferentes": ronda["oferentes"],
                                     "fecha_limite": ronda["fecha_limite"],
                                     "preset": ronda["preset"]},
                            autor=auditoria.autor_de(request, cuerpo.autor))
        return ronda

    @router.post("/licitaciones/{licitacion_id}/rondas/{numero}/cerrar")
    def post_cerrar(licitacion_id: str, numero: int, request: Request,
                    cuerpo: auditoria.CuerpoAutor | None = None) -> dict[str, Any]:
        servicio = obtener()
        try:
            ronda = rondas.cerrar(servicio, licitacion_id, numero)
        except (NoEncontrado, rondas.RondaNoEncontrada) as e:
            raise _404(e) from e
        except rondas.RondaEnConflicto as e:
            raise HTTPException(status_code=409, detail=str(e)) from e
        res = ronda["resultado"]
        auditoria.registrar(servicio.repo, licitacion_id=licitacion_id, accion="cerrar_ronda",
                            objetivo=str(numero), antes={"lider": res["lider_antes"]},
                            despues={"lider": res["lider_despues"],
                                     "ahorro_total_clp": res["ahorro_total_clp"],
                                     "respondieron": res["respondieron"]},
                            autor=auditoria.autor_de(request, cuerpo.autor if cuerpo else None))
        return ronda

    return router
