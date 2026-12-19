"""Rutas del ciclo de vida de la licitación (las monta `api.crear_router`). Nada se envía.

  PATCH  /licitaciones/{id}                         {fecha_cierre?: ISO|null, estado?:
         "abierta"|"cerrada", autor?}: fecha de cierre y estado (en demo, override)
  GET    /licitaciones/{id}/invitados               invitados con su estado y resumen
  POST   /licitaciones/{id}/invitados               [{nombre, rut?, contacto?}] (o
         {invitados: [...], autor?}); máx. 10/min por IP
  POST   /licitaciones/{id}/invitados/{iid}/declino {motivo?, autor?}
  DELETE /licitaciones/{id}/invitados/{iid}
  POST   /licitaciones/{id}/invitados/{iid}/recordatorio  {autor?}: borrador del recordatorio
         (modelo o plantilla); no se envía, queda la fecha. Máx. 10/min por IP
Cada escritura deja un evento en la auditoría.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from nextbrick_estudio import auditoria, invitados, recordatorio
from nextbrick_estudio.limite import LimitePorIP, ip_de
from nextbrick_estudio.llm import ClienteLLM
from nextbrick_estudio.servicio import NoEncontrado, Servicio

Json = dict[str, Any]


class CuerpoCiclo(BaseModel):
    fecha_cierre: str | None = Field(None, max_length=40)
    estado: str | None = Field(None, max_length=20)
    autor: str | None = None


class CuerpoInvitado(BaseModel):
    nombre: str = Field(max_length=500)
    rut: str | None = Field(None, max_length=40)
    contacto: str | None = Field(None, max_length=500)


class CuerpoInvitados(BaseModel):
    invitados: list[CuerpoInvitado]
    autor: str | None = None


class CuerpoDeclino(BaseModel):
    motivo: str | None = Field(None, max_length=2000)
    autor: str | None = None


def _404(e: LookupError) -> HTTPException:
    return HTTPException(status_code=404, detail=str(e).strip("'"))


def _429(limite: LimitePorIP, que: str) -> HTTPException:
    return HTTPException(status_code=429, headers={"Retry-After": "60"}, detail=(
        f"Demasiados {que} desde tu conexión (máximo {limite.maximo} por minuto). "
        "Espera un minuto y vuelve a intentarlo."))


def _escritura(funcion: Callable[[], Any]) -> Any:
    """Traduce los errores del dominio a HTTP; la base caída es 503."""
    try:
        return funcion()
    except (NoEncontrado, invitados.InvitadoNoEncontrado) as e:
        raise _404(e) from e
    except invitados.DatoInvalido as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except (invitados.LicitacionCerrada, invitados.InvitadoYaRespondio) as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    except HTTPException:
        raise
    except Exception as e:
        invitados.logger.error("No se pudo guardar el ciclo de la licitación", exc_info=True)
        raise HTTPException(status_code=503, detail=(
            "No se pudo guardar. Intenta de nuevo en un momento.")) from e


def agregar_rutas(router: APIRouter, obtener: Callable[[], Servicio],
                  llm: Callable[[], ClienteLLM | None], limite: LimitePorIP) -> None:

    @router.patch("/licitaciones/{licitacion_id}")
    def patch_licitacion(licitacion_id: str, cuerpo: CuerpoCiclo, request: Request) -> Json:
        servicio = obtener()
        cambios = {k: getattr(cuerpo, k) for k in ("fecha_cierre", "estado")
                   if k in cuerpo.model_fields_set}
        antes, despues = _escritura(lambda: invitados.cambiar(servicio, licitacion_id, cambios))
        auditoria.registrar(servicio.repo, licitacion_id=licitacion_id,
                            accion="cambiar_ciclo_licitacion", objetivo=licitacion_id,
                            antes={k: antes[k] for k in ("estado", "fecha_cierre")},
                            despues={k: despues[k] for k in ("estado", "fecha_cierre")},
                            autor=auditoria.autor_de(request, cuerpo.autor))
        return invitados.con_ciclo(servicio, servicio.licitacion(licitacion_id))

    @router.get("/licitaciones/{licitacion_id}/invitados")
    def get_invitados(licitacion_id: str) -> Json:
        try:
            return invitados.lista(obtener(), licitacion_id)
        except NoEncontrado as e:
            raise _404(e) from e

    @router.post("/licitaciones/{licitacion_id}/invitados", status_code=201)
    def post_invitados(licitacion_id: str, request: Request,
                       cuerpo: list[CuerpoInvitado] | CuerpoInvitados) -> Json:
        if not limite.permitir(ip_de(request)):
            raise _429(limite, "pedidos de invitados")
        servicio = obtener()
        lista = cuerpo.invitados if isinstance(cuerpo, CuerpoInvitados) else cuerpo
        autor = auditoria.autor_de(request, cuerpo.autor if isinstance(cuerpo, CuerpoInvitados)
                                   else None)
        respuesta = _escritura(lambda: invitados.invitar(
            servicio, licitacion_id, [c.model_dump() for c in lista]))
        por_id = {i["id"]: i for i in respuesta["invitados"]}
        for iid in respuesta["agregados"]:
            auditoria.registrar(servicio.repo, licitacion_id=licitacion_id,
                                accion="invitar_oferente", objetivo=por_id[iid]["nombre"],
                                antes=None, despues={"invitado_id": iid,
                                                     "rut": por_id[iid].get("rut")},
                                autor=autor)
        return respuesta

    @router.post("/licitaciones/{licitacion_id}/invitados/{invitado_id}/declino")
    def post_declino(licitacion_id: str, invitado_id: str, request: Request,
                     cuerpo: CuerpoDeclino | None = None) -> Json:
        servicio = obtener()
        motivo = cuerpo.motivo if cuerpo else None
        antes, despues = _escritura(lambda: invitados.declinar(
            servicio, licitacion_id, invitado_id, motivo))
        auditoria.registrar(servicio.repo, licitacion_id=licitacion_id,
                            accion="declinar_invitacion", objetivo=despues["nombre"],
                            antes={"estado": antes["estado"]},
                            despues={"estado": despues["estado"],
                                     "motivo": despues["declino"]["motivo"]},
                            autor=auditoria.autor_de(request, cuerpo.autor if cuerpo else None))
        return despues

    @router.delete("/licitaciones/{licitacion_id}/invitados/{invitado_id}")
    def delete_invitado(licitacion_id: str, invitado_id: str, request: Request) -> Json:
        servicio = obtener()
        quitado = _escritura(lambda: invitados.quitar(servicio, licitacion_id, invitado_id))
        auditoria.registrar(servicio.repo, licitacion_id=licitacion_id,
                            accion="quitar_invitado", objetivo=quitado["nombre"],
                            antes={"invitado_id": invitado_id}, despues=None,
                            autor=auditoria.autor_de(request))
        return {"ok": True, "id": invitado_id}

    @router.post("/licitaciones/{licitacion_id}/invitados/{invitado_id}/recordatorio")
    def post_recordatorio(licitacion_id: str, invitado_id: str, request: Request,
                          cuerpo: auditoria.CuerpoAutor | None = None) -> Json:
        servicio = obtener()
        invitado, ciclo = _escritura(lambda: invitados.para_recordatorio(
            servicio, licitacion_id, invitado_id))
        if not limite.permitir(ip_de(request)):
            raise _429(limite, "recordatorios")
        lic = servicio.resultado_base(licitacion_id).licitacion
        borrador = recordatorio.redactar(invitado, {"nombre": lic.nombre, "obra": lic.obra},
                                         ciclo, llm())
        fecha = _escritura(lambda: invitados.registrar_recordatorio(
            servicio, licitacion_id, invitado, borrador))
        auditoria.registrar(servicio.repo, licitacion_id=licitacion_id,
                            accion="registrar_recordatorio", objetivo=invitado["nombre"],
                            antes={"recordatorios": invitado.get("recordatorios") or 0},
                            despues={"recordatorios": (invitado.get("recordatorios") or 0) + 1,
                                     "generado_por": borrador["generado_por"]},
                            autor=auditoria.autor_de(request, cuerpo.autor if cuerpo else None))
        return {"invitado_id": invitado_id, "oferente": invitado["nombre"],
                "para": invitado.get("contacto"), **borrador,
                "fecha_cierre": ciclo["fecha_cierre"],
                "dias_para_cierre": ciclo["dias_para_cierre"], "enviado": False,
                "registrado_en": fecha,
                "recordatorios": (invitado.get("recordatorios") or 0) + 1,
                "nota": "Borrador: no se envía; lo revisa y envía la persona."}
