"""Un solo botón que deja TODA la demo como al principio («sin nada»).

    GET  /demo/reiniciar   vista previa: qué se reinicia y qué se borra (no cambia nada)
    POST /demo/reiniciar   lo hace y devuelve el resumen (misma forma que la vista previa)

Deja SOLO las obras base (`ejemplos/obras-base/*`: 3 obras reales y el respaldo de Lota). En orden:
  1. Las obras base vuelven a `inicial` (todas sus cotizaciones, sin decisiones ni
     adjudicación) y nunca se borran: si no existen, se crean.
  2. Las obras con respaldos que no son base (`reinicio_demo`: Lota del correo y Conjunto Los
     Coigües) vuelven a `sin_licitacion`: se borran con todo lo que cuelga de ellas (Lota, para
     crearla otra vez en vivo por correo `[NB:nueva]`).
  3. Las demo de la carpeta, si la instancia las procesa (en producción ninguna:
     `config.LICITACIONES_PRODUCCION`; en los tests, Mirador y Alto Maule), vuelven a su estado
     inicial: no se pueden borrar porque no están en la base de datos.
  4. TODAS las demás licitaciones creadas se BORRAN, digan lo que digan en `origen`: las
     ficticias (el kit de Parque Los Boldos, las de `origen: ejemplo`) y las creadas durante la
     demo (`correo`, `web`, `api`).
  5. Los correos de la bandeja que apuntaban a una licitación borrada (en 2 o 4) quedan
     archivados (`archivado: true`, `licitacion_id: null`, `licitacion_borrada: <id>`) y
     `GET /ingesta/bandeja` deja de mostrarlos. La bandeja no se borra. Un correo que llega
     después (otro, o el mismo Message-ID reenviado) no hereda el archivado: se procesa como
     nuevo, vuelve a crear la obra y se ve en la bandeja (`ingesta_correo.recibir`).
Repetirlo es seguro: la segunda vez no hay nada que borrar ni archivar. No gasta modelo. Cada
paso deja su evento en la auditoría (`reiniciar_demo`, `reiniciar`, `borrar_licitacion`).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from nextbrick_estudio import auditoria, invitados, origen, reinicio_demo
from nextbrick_estudio.ingesta_bandeja import Bandeja
from nextbrick_estudio.servicio import NoEncontrado, Servicio

logger = logging.getLogger("nextbrick.estudio.reinicio_total")

Json = dict[str, Any]
MAX_CORREOS = 5000  # correos de la bandeja que se revisan para archivar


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
    con_respaldo = [{"id": i, "nombre": nombres.get(i) or o.nombre_visible,
                     "punto": o.punto_limpiar, "base": o.base,
                     "existe": i in nombres} for i, o in obras.items()]
    incorporadas = [{"id": i, "nombre": s.resultado(i).licitacion.nombre,
                     "punto": reinicio_demo.PUNTO_INICIAL}
                    for i in s.ids_licitaciones() if s.es_demo(i)]
    borrar = creadas  # todo lo creado que no es obra con respaldo (base, Lota o Coigües)
    sin_licitacion = ({o["id"] for o in con_respaldo
                       if o["punto"] == reinicio_demo.PUNTO_SIN_LICITACION}
                      | {c["id"] for c in borrar})
    archivar = [{"id": c["id"], "licitacion_id": c.get("licitacion_id")}
                for c in bandeja.listar(MAX_CORREOS)
                if c.get("licitacion_id") in sin_licitacion and not c.get("archivado")]
    return {"reiniciadas": [*con_respaldo, *incorporadas], "borradas": borrar,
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
        else:
            reinicio_demo.reiniciar_demo(s, lid, reinicio_demo.PUNTO_INICIAL, autor, obras)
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

