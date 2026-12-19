"""Copiar una licitación: el punto de partida de un estudio que se parece a uno anterior.

`POST /licitaciones/{id}/copiar` con `{nombre, obra?, region?, especialidad?,
criterio_mandante?, autor?}` crea una licitación nueva (igual que `POST /licitaciones`, se
guarda en `estudio_licitaciones_creadas`) con el mismo itemizado del estudio. Lo que no se
manda se hereda de la original. Sirve desde una demo o desde una creada.

NO copia cotizaciones, decisiones, adjudicación, consultas ni corridas del agente: la copia
parte limpia y las cotizaciones se suben después. Tampoco copia las versiones de cotización
ni las rondas de mejor oferta (#87): sin cotizaciones no hay qué versionar ni a quién pedir
mejor oferta (el respaldo sí las lleva, en `versiones_y_rondas`). La licitación guardada
lleva `copiada_de`.
Sí copia los invitados (quiénes son, sin su cotizó/declinó ni recordatorios: la respuesta trae
`invitados_copiados`); la fecha de cierre no, porque la copia arranca abierta.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from nextbrick_estudio import auditoria, invitados
from nextbrick_estudio import licitaciones_creadas as creadas
from nextbrick_estudio.limite import LimitePorIP, ip_de
from nextbrick_estudio.modelos import Linea
from nextbrick_estudio.servicio import NoEncontrado, Servicio
from nextbrick_estudio.subida import SubidaInvalida

logger = logging.getLogger("nextbrick.estudio.copiar_licitacion")

Json = dict[str, Any]


class CuerpoCopia(BaseModel):
    nombre: str | None = None
    obra: str | None = None
    region: str | None = None
    especialidad: str | None = None
    criterio_mandante: str | None = None
    autor: str | None = None


@dataclass(frozen=True)
class Origen:
    """Lo que se copia de la licitación original."""

    heredados: Mapping[str, str]  # obra, region, especialidad, criterio
    itemizado: tuple[Linea, ...]
    archivo: str
    presupuesto_estimado: Mapping[str, float]  # la columna P.U. del itemizado (creadas)
    presupuesto_cargado: Mapping[str, Any] | None  # lo subido con PUT /presupuesto
    invitados: tuple[Mapping[str, Any], ...] = ()  # {nombre, rut, contacto}


def _cargado(servicio: Servicio, licitacion_id: str) -> Mapping[str, Any] | None:
    try:
        cargado = servicio.repo.presupuesto_cargado(licitacion_id)
    except Exception:
        logger.warning("No se pudo leer el presupuesto a copiar", exc_info=True)
        return None
    return cargado if cargado and cargado.get("partidas") else None


def _origen(servicio: Servicio, licitacion_id: str) -> Origen:
    """El presupuesto FICTICIO de las demo no se copia: es utilería de la demo."""
    datos = None if servicio.es_demo(licitacion_id) else servicio.repo.licitacion_creada(
        licitacion_id)
    if datos is not None:
        lic = datos["licitacion"]
        return Origen({"obra": lic["obra"], "region": lic["region"],
                       "especialidad": datos.get("especialidad") or "",
                       "criterio": datos["criterio_mandante"]},
                      creadas.lineas_de(datos), datos["archivo_itemizado"],
                      dict(datos.get("presupuesto_estimado") or {}),
                      _cargado(servicio, licitacion_id))
    r = servicio.resultado_base(licitacion_id)  # NoEncontrado -> 404
    return Origen({"obra": r.licitacion.obra, "region": r.licitacion.region,
                   "especialidad": "", "criterio": creadas.CRITERIO_POR_DEFECTO},
                  r.itemizado, f"itemizado de {licitacion_id}", {},
                  _cargado(servicio, licitacion_id))


def _campos(cuerpo: CuerpoCopia, heredados: Mapping[str, str]) -> dict[str, str]:
    """Valida lo que mandó la persona; lo que no viene se hereda de la original."""
    def o_heredado(valor: str | None, clave: str) -> str:
        return valor if valor is not None and valor.strip() else heredados[clave]

    return {"nombre": creadas.validar_nombre(cuerpo.nombre),
            "obra": creadas.validar_texto("obra", o_heredado(cuerpo.obra, "obra")),
            "region": creadas.validar_region(o_heredado(cuerpo.region, "region")),
            "especialidad": creadas.validar_texto(
                "especialidad", o_heredado(cuerpo.especialidad, "especialidad")),
            "criterio": creadas.validar_criterio(
                o_heredado(cuerpo.criterio_mandante, "criterio"))}


Preparada = tuple[dict[str, str], Origen]


def preparar(servicio: Servicio, licitacion_id: str, cuerpo: CuerpoCopia) -> Preparada:
    """(campos validados, origen). `NoEncontrado` -> 404, `SubidaInvalida` -> 400."""
    origen = _origen(servicio, licitacion_id)
    origen = replace(origen, invitados=tuple(invitados.para_copia(servicio, licitacion_id)))
    return _campos(cuerpo, origen.heredados), origen


def guardar(servicio: Servicio, licitacion_id: str, preparada: Preparada) -> Json:
    """Guarda la copia y devuelve su detalle (mismo formato que `POST /licitaciones`)."""
    campos, origen = preparada
    if len(servicio.repo.licitaciones_creadas()) >= creadas.MAX_LICITACIONES:
        raise creadas.DemasiadasLicitaciones(
            f"Ya hay {creadas.MAX_LICITACIONES} licitaciones creadas: borra alguna antes.")
    nuevo = creadas.nuevo_id(campos["nombre"], lambda i: servicio.es_demo(i)
                             or servicio.repo.licitacion_creada(i) is not None)
    datos = {**creadas.datos_licitacion(nuevo, campos["nombre"], campos["obra"],
                                        campos["region"], campos["especialidad"],
                                        campos["criterio"], origen.itemizado, origen.archivo,
                                        servicio.uf),
             "presupuesto_estimado": dict(origen.presupuesto_estimado),
             "copiada_de": licitacion_id}
    servicio.repo.guardar_licitacion_creada(nuevo, datos)
    if origen.presupuesto_cargado is not None:
        servicio.repo.guardar_presupuesto_cargado(nuevo, {
            **dict(origen.presupuesto_cargado), "copiado_de": licitacion_id})
    copiados = invitados.copiar_a(servicio, nuevo, origen.invitados)
    con_presupuesto = bool(origen.presupuesto_estimado or origen.presupuesto_cargado)
    return {**creadas.detalle(datos, servicio.recursos_demo), "copiada_de": licitacion_id,
            "presupuesto_copiado": con_presupuesto, "invitados_copiados": copiados}


def registrar(router: APIRouter, obtener: Callable[[], Servicio],
              limite: LimitePorIP) -> None:
    """Agrega `POST /licitaciones/{id}/copiar`. Comparte el límite de `POST /licitaciones`."""

    @router.post("/licitaciones/{licitacion_id}/copiar", status_code=201)
    def post_copiar(licitacion_id: str, request: Request,
                    cuerpo: CuerpoCopia | None = None) -> Json:
        servicio = obtener()
        cuerpo = cuerpo or CuerpoCopia()
        try:
            preparada = preparar(servicio, licitacion_id, cuerpo)
        except NoEncontrado as e:
            raise HTTPException(status_code=404, detail=str(e).strip("'")) from e
        except SubidaInvalida as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
        if not limite.permitir(ip_de(request)):
            raise HTTPException(status_code=429, headers={"Retry-After": "60"}, detail=(
                f"Demasiadas licitaciones creadas desde tu conexión (máximo "
                f"{limite.maximo} por minuto). Espera un minuto."))
        try:
            copia = guardar(servicio, licitacion_id, preparada)
        except creadas.DemasiadasLicitaciones as e:
            raise HTTPException(status_code=409, detail=str(e)) from e
        except Exception as e:  # la base no respondió al guardar
            logger.error("No se pudo guardar la copia de la licitación", exc_info=True)
            raise HTTPException(status_code=503, detail=(
                "No se pudo guardar la copia. Intenta de nuevo en un momento.")) from e
        auditoria.registrar(servicio.repo, licitacion_id=copia["id"],
                            accion="copiar_licitacion", objetivo=licitacion_id, antes=None,
                            despues={"id": copia["id"], "copiada_de": licitacion_id,
                                     "partidas": copia["partidas"]},
                            autor=auditoria.autor_de(request, cuerpo.autor))
        return copia
