"""Un solo botón que deja TODA la demo como al principio («sin nada»).

    GET  /demo/reiniciar   vista previa: qué se reinicia y qué se borra (no cambia nada)
    POST /demo/reiniciar   lo hace y devuelve el resumen (misma forma que la vista previa)

Qué hace, en orden:
  1. Las obras con respaldos (`reinicio_demo`: Conjunto Los Coigües y Lota) vuelven a
     `sin_licitacion`: se borran con todo lo que cuelga de ellas, para crearlas en vivo por correo.
     Las OBRAS BASE (`ejemplos/obras-base/*`: 3 obras reales y el respaldo de Lota) vuelven a
     `inicial` (todas sus cotizaciones, sin decisiones ni adjudicación) y nunca se borran: si no
     existen, se crean.
  2. Las demo de la carpeta (Mirador, Alto Maule) vuelven a su estado inicial (el reinicio de
     siempre: sin decisiones, adjudicación ni cotizaciones subidas).
  3. Las licitaciones creadas con `origen = ejemplo` y las del kit (reconocidas por id, prefijo
     `sanitarias-los-boldos-kit`, o por «(kit)» en el nombre, digan lo que digan en `origen`:
     en producción el kit de Parque Los Boldos quedó con `origen: web`) se reinician igual que
     con `POST /licitaciones/{id}/reiniciar`. NUNCA se borran.
  4. Las demás licitaciones creadas (`origen` `correo`, `web` o `api`: las que se crearon durante
     la demo, por ejemplo copias de Lota por correos extra) se BORRAN.
  5. Los correos de la bandeja que apuntaban a una licitación borrada (en 1 o 4) quedan
     archivados (`archivado: true`, `licitacion_id: null`, `licitacion_borrada: <id>`) y
     `GET /ingesta/bandeja` deja de mostrarlos. La bandeja no se borra; el Message-ID sigue ahí,
     así un reintento del mismo correo no se procesa de nuevo.
Repetirlo es seguro: la segunda vez no hay nada que borrar ni archivar. No gasta modelo. Cada
paso deja su evento en la auditoría (`reiniciar_demo`, `reiniciar`, `borrar_licitacion`).
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from nextbrick_estudio import auditoria, invitados, origen, reinicio_demo
from nextbrick_estudio.ingesta_bandeja import Bandeja
from nextbrick_estudio.servicio import NoEncontrado, Servicio

logger = logging.getLogger("nextbrick.estudio.reinicio_total")

Json = dict[str, Any]
MAX_CORREOS = 5000  # correos de la bandeja que se revisan para archivar
ORIGEN_PROTEGIDO = "ejemplo"
# Obras fijas del kit: se reinician aunque su `origen` diga otra cosa (nunca se borran).
PREFIJOS_KIT: tuple[str, ...] = ("sanitarias-los-boldos-kit", "electricas-los-boldos-kit")
MARCA_KIT = "(kit)"


def _protegida(c: Json) -> bool:
    """Si la licitación creada es de ejemplo o del kit: se reinicia, no se borra."""
    nombre = (c.get("nombre") or "").lower()
    return (c["origen"] == ORIGEN_PROTEGIDO or c["id"].startswith(PREFIJOS_KIT)
            or MARCA_KIT in nombre)


class CuerpoReinicioTotal(BaseModel):
    autor: str | None = Field(None, max_length=200)


def _creadas(s: Servicio) -> list[Json]:
    """`{id, nombre, origen}` de cada licitación creada (no las de la carpeta)."""
    return [{"id": d["licitacion"]["id"], "nombre": d["licitacion"].get("nombre"),
             "origen": origen.de_licitacion_creada(d)}
            for d in s.repo.licitaciones_creadas()]


def _plan(s: Servicio, bandeja: Bandeja) -> Json:
    """Qué haría el botón ahora, sin cambiar nada."""
    obras = reinicio_demo.obras_registradas()
    todas = _creadas(s)
    nombres = {c["id"]: c["nombre"] for c in todas}
    creadas = [c for c in todas if c["id"] not in obras]
    con_respaldo = [{"id": i, "nombre": nombres.get(i) or o.carpeta.parent.name,
                     "punto": o.punto_limpiar, "base": o.base,
                     "existe": i in nombres} for i, o in obras.items()]
    incorporadas = [{"id": i, "nombre": s.resultado(i).licitacion.nombre,
                     "punto": reinicio_demo.PUNTO_INICIAL}
                    for i in s.ids_licitaciones() if s.es_demo(i)]
    ejemplo = [{**c, "punto": "inicial"} for c in creadas if _protegida(c)]
    borrar = [c for c in creadas if not _protegida(c)]
    sin_licitacion = ({o["id"] for o in con_respaldo
                       if o["punto"] == reinicio_demo.PUNTO_SIN_LICITACION}
                      | {c["id"] for c in borrar})
    archivar = [{"id": c["id"], "licitacion_id": c.get("licitacion_id")}
                for c in bandeja.listar(MAX_CORREOS)
                if c.get("licitacion_id") in sin_licitacion and not c.get("archivado")]
    return {"reiniciadas": [*con_respaldo, *incorporadas, *ejemplo], "borradas": borrar,
            "correos_archivados": archivar}


def _archivar(bandeja: Bandeja, correo_id: str) -> None:
    correo = bandeja.obtener(correo_id)
    if correo is None:
        return
    archivado = {**correo, "archivado": True, "licitacion_borrada": correo.get("licitacion_id"),
                 "licitacion_id": None}
    bandeja.guardar(archivado, bandeja.adjuntos_pendientes(correo_id) or None)


def reiniciar_todo(s: Servicio, bandeja: Bandeja, autor: str) -> Json:
    """Aplica el plan (ver el docstring del módulo) y devuelve lo que hizo."""
    plan = _plan(s, bandeja)
    obras = reinicio_demo.obras_registradas()
    for obra in plan["reiniciadas"]:
        lid = obra["id"]
        if lid in obras:
            reinicio_demo.reiniciar_demo(s, lid, obras[lid].punto_limpiar, autor, obras)
        elif s.es_demo(lid):
            reinicio_demo.reiniciar_demo(s, lid, reinicio_demo.PUNTO_INICIAL, autor, obras)
        else:
            auditoria.reiniciar(s, lid, autor)
            invitados.reiniciar(s, lid)
    for lic in plan["borradas"]:
        try:
            auditoria.borrar_licitacion(s, lic["id"], autor)
        except NoEncontrado:
            logger.info("La licitación %s ya no estaba al borrar", lic["id"])
        invitados.olvidar(s, lic["id"])
    for correo in plan["correos_archivados"]:
        _archivar(bandeja, correo["id"])
    return {"ok": True, **plan}


def registrar(router: APIRouter, obtener: Callable[[], Servicio],
              bandeja: Callable[[], Bandeja]) -> None:
    """Agrega `GET` y `POST /demo/reiniciar`."""

    @router.get("/demo/reiniciar")
    def get_reiniciar_todo() -> Json:
        return {"ok": True, **_plan(obtener(), bandeja())}

    @router.post("/demo/reiniciar")
    def post_reiniciar_todo(request: Request,
                            cuerpo: CuerpoReinicioTotal | None = None) -> Json:
        autor = auditoria.autor_de(request, cuerpo.autor if cuerpo else None)
        try:
            return reiniciar_todo(obtener(), bandeja(), autor)
        except Exception as e:
            logger.error("No se pudo reiniciar toda la demo", exc_info=True)
            raise HTTPException(status_code=500, detail=(
                "No se pudo reiniciar toda la demo; vuelve a intentarlo (es seguro "
                "repetirlo).")) from e

