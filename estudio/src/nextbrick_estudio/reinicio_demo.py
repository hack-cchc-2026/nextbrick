"""Reiniciar una obra de demo a un punto conocido («Reiniciar demo»), con el MISMO id.

    GET  /licitaciones/{id}/reiniciar-demo           si tiene botón y a qué puntos vuelve
    POST /licitaciones/{id}/reiniciar-demo?punto=…   la deja en ese punto (por omisión
                                                     `antes_correo`)

Solo para obras de demo registradas, así una obra real nunca se borra por aquí:
  - las demo de la carpeta (Mirador, Alto Maule) vuelven a su estado inicial con el mismo
    reinicio de `POST /licitaciones/{id}/reiniciar` (el `punto` no cambia nada: hay uno solo);
  - las obras con respaldos en `ejemplos/<obra>/respaldos/` (hoy «Conjunto Los Coigües") se
    restauran desde el respaldo del punto (`respaldo.restaurar` en modo `reemplazar`, que
    conserva el id: los enlaces y el `[NB:<id>]` de los correos siguen sirviendo).
Cualquier otra licitación: 404 si no existe, 409 si existe pero no es de demo.

Antes de restaurar se olvidan los sinónimos aprendidos con las partidas dudosas de la obra
(`servicio.reiniciar` y la lista `olvidar_sinonimos` del manifiesto), para que la partida
dudosa vuelva a salir. Los respaldos los genera `scripts/generar_respaldos_coigues.py`
(deterministas, con la marca de fecha `FECHA_RESPALDO`, que al restaurar pasa a ser «ahora»).
Repetirlo deja siempre lo mismo. No gasta modelo. Queda un evento `reiniciar_demo` en la
auditoría. La bandeja de correo no se toca: un correo nuevo trae otro message_id y se procesa.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from nextbrick_estudio import auditoria, invitados, respaldo
from nextbrick_estudio.config import RAIZ_ESTUDIO
from nextbrick_estudio.repositorio import ahora_iso
from nextbrick_estudio.servicio import NoEncontrado, Servicio

logger = logging.getLogger("nextbrick.estudio.reinicio_demo")

Json = dict[str, Any]

PUNTO_POR_OMISION = "antes_correo"
PUNTO_INICIAL = "inicial"  # el único punto de las demo de la carpeta
FECHA_RESPALDO = "2026-12-01T12:00:00+00:00"  # marca fija de los respaldos (-> ahora)
MANIFIESTO = "demo.json"
# Obras con respaldos de demo: carpeta con `respaldos/demo.json` y un JSON por punto.
CARPETAS_DEMO: tuple[Path, ...] = (RAIZ_ESTUDIO / "ejemplos" / "obra-coigues" / "respaldos",)


class NoEsDemo(RuntimeError):
    """La licitación existe pero no tiene «Reiniciar demo» (409)."""


class PuntoDesconocido(ValueError):
    """El punto no es uno de los de esa obra (422)."""


@dataclass(frozen=True)
class ObraDemo:
    licitacion_id: str
    carpeta: Path
    puntos: Mapping[str, str]  # punto -> archivo del respaldo
    descripciones: Mapping[str, str]
    olvidar_sinonimos: tuple[str, ...]


class CuerpoReinicioDemo(BaseModel):
    punto: str | None = Field(None, max_length=40)
    autor: str | None = Field(None, max_length=200)


def _leer_manifiesto(carpeta: Path) -> ObraDemo | None:
    try:
        datos = json.loads((carpeta / MANIFIESTO).read_text(encoding="utf-8"))
        puntos = {p["punto"]: p["archivo"] for p in datos["puntos"]}
        return ObraDemo(licitacion_id=datos["licitacion_id"], carpeta=carpeta, puntos=puntos,
                        descripciones={p["punto"]: p.get("descripcion", "")
                                       for p in datos["puntos"]},
                        olvidar_sinonimos=tuple(datos.get("olvidar_sinonimos", ())))
    except (OSError, ValueError, KeyError, TypeError):
        logger.error("Manifiesto de demo ilegible en %s", carpeta, exc_info=True)
        return None


def obras_registradas(carpetas: tuple[Path, ...] = CARPETAS_DEMO) -> dict[str, ObraDemo]:
    obras = (_leer_manifiesto(c) for c in carpetas)
    return {o.licitacion_id: o for o in obras if o is not None}


def _es_demo_incorporada(s: Servicio, licitacion_id: str) -> bool:
    return respaldo._es_demo(s, licitacion_id)  # de la carpeta, no creada


def _existe(s: Servicio, licitacion_id: str) -> bool:
    try:
        s.resultado_base(licitacion_id)
    except NoEncontrado:
        return False
    return True


def disponibilidad(s: Servicio, licitacion_id: str,
                   obras: Mapping[str, ObraDemo] | None = None) -> Json:
    """Si la licitación tiene el botón y a qué puntos vuelve (nunca lanza por no ser demo)."""
    obras = obras_registradas() if obras is None else obras
    obra = obras.get(licitacion_id)
    if obra is not None:
        return {"id": licitacion_id, "disponible": True, "tipo": "respaldo",
                "punto_por_omision": PUNTO_POR_OMISION if PUNTO_POR_OMISION in obra.puntos
                else next(iter(obra.puntos)),
                "puntos": [{"punto": p, "descripcion": obra.descripciones.get(p, "")}
                           for p in obra.puntos]}
    if not _existe(s, licitacion_id):
        raise NoEncontrado(f"No existe la licitación {licitacion_id}")
    if _es_demo_incorporada(s, licitacion_id):
        return {"id": licitacion_id, "disponible": True, "tipo": "demo_incorporada",
                "punto_por_omision": PUNTO_INICIAL,
                "puntos": [{"punto": PUNTO_INICIAL,
                            "descripcion": "Como viene la demo: sus cotizaciones, sin "
                                           "decisiones ni adjudicación."}]}
    return {"id": licitacion_id, "disponible": False, "tipo": None,
            "punto_por_omision": None, "puntos": []}


def _con_fecha_de_hoy(valor: Any, ahora: str) -> Any:
    """Copia del respaldo con la marca `FECHA_RESPALDO` cambiada por ahora."""
    if isinstance(valor, str):
        return ahora if valor == FECHA_RESPALDO else valor
    if isinstance(valor, Mapping):
        return {k: _con_fecha_de_hoy(v, ahora) for k, v in valor.items()}
    if isinstance(valor, list):
        return [_con_fecha_de_hoy(v, ahora) for v in valor]
    return valor


def _leer_respaldo(obra: ObraDemo, punto: str) -> Json:
    datos = json.loads((obra.carpeta / obra.puntos[punto]).read_text(encoding="utf-8"))
    if datos.get("licitacion", {}).get("id") != obra.licitacion_id:
        raise respaldo.RespaldoInvalido(
            f"El respaldo «{punto}» no es de la licitación {obra.licitacion_id}.")
    return _con_fecha_de_hoy(datos, ahora_iso())


def _olvidar_lo_aprendido(s: Servicio, obra: ObraDemo) -> None:
    """Sinónimos de sus partidas dudosas (las del estado actual y las del manifiesto) y el
    estado de la licitación (si existe): así la partida dudosa vuelve a salir."""
    if _existe(s, obra.licitacion_id):
        s.reiniciar(obra.licitacion_id)
    s.repo.olvidar_sinonimos(obra.olvidar_sinonimos)


def _reiniciar_desde_respaldo(s: Servicio, obra: ObraDemo, punto: str, autor: str) -> Json:
    if punto not in obra.puntos:
        raise PuntoDesconocido(f"Punto desconocido: {punto[:40]}. Usa uno de "
                               f"{', '.join(obra.puntos)}.")
    datos = _leer_respaldo(obra, punto)  # antes de borrar nada
    antes = auditoria._estado_licitacion(s, obra.licitacion_id)
    _olvidar_lo_aprendido(s, obra)
    restaurado = respaldo.restaurar(s, datos, autor, reemplazar=True)
    return {"ok": True, "id": obra.licitacion_id, "punto": punto, "tipo": "respaldo",
            "antes": antes, "despues": auditoria._estado_licitacion(s, obra.licitacion_id),
            "secciones": restaurado["secciones"]}


def _reiniciar_incorporada(s: Servicio, licitacion_id: str, punto: str, autor: str) -> Json:
    if punto not in (PUNTO_INICIAL, PUNTO_POR_OMISION, "cero"):
        raise PuntoDesconocido(f"Punto desconocido: {punto[:40]}. Esta demo vuelve a "
                               f"«{PUNTO_INICIAL}».")
    antes = auditoria._estado_licitacion(s, licitacion_id)
    auditoria.reiniciar(s, licitacion_id, autor)
    invitados.reiniciar(s, licitacion_id)
    return {"ok": True, "id": licitacion_id, "punto": PUNTO_INICIAL, "tipo": "demo_incorporada",
            "antes": antes, "despues": auditoria._estado_licitacion(s, licitacion_id),
            "secciones": None}


def reiniciar_demo(s: Servicio, licitacion_id: str, punto: str | None, autor: str,
                   obras: Mapping[str, ObraDemo] | None = None) -> Json:
    """Deja la obra de demo en `punto`. Lanza `NoEncontrado`, `NoEsDemo` o `PuntoDesconocido`."""
    obras = obras_registradas() if obras is None else obras
    punto = (punto or "").strip().lower()
    obra = obras.get(licitacion_id)
    if obra is not None:
        respuesta = _reiniciar_desde_respaldo(s, obra, punto or PUNTO_POR_OMISION, autor)
    elif not _existe(s, licitacion_id):
        raise NoEncontrado(f"No existe la licitación {licitacion_id}")
    elif _es_demo_incorporada(s, licitacion_id):
        respuesta = _reiniciar_incorporada(s, licitacion_id, punto or PUNTO_INICIAL, autor)
    else:
        raise NoEsDemo(f"{licitacion_id} no es una obra de demo: «Reiniciar demo» solo sirve "
                       "para las demo (Mirador, Alto Maule y Conjunto Los Coigües). Para "
                       "volver atrás una obra real usa su respaldo.")
    auditoria.registrar(s.repo, licitacion_id=licitacion_id, accion="reiniciar_demo",
                        objetivo=licitacion_id, antes=respuesta["antes"],
                        despues={"punto": respuesta["punto"], "tipo": respuesta["tipo"],
                                 **respuesta["despues"]}, autor=autor)
    return respuesta


def registrar(router: APIRouter, obtener: Callable[[], Servicio]) -> None:
    """Agrega `GET` y `POST /licitaciones/{id}/reiniciar-demo`."""

    @router.get("/licitaciones/{licitacion_id}/reiniciar-demo")
    def get_reiniciar_demo(licitacion_id: str) -> Json:
        try:
            return disponibilidad(obtener(), licitacion_id)
        except NoEncontrado as e:
            raise HTTPException(status_code=404, detail=str(e).strip("'")) from e

    @router.post("/licitaciones/{licitacion_id}/reiniciar-demo")
    def post_reiniciar_demo(licitacion_id: str, request: Request, punto: str | None = None,
                            cuerpo: CuerpoReinicioDemo | None = None) -> Json:
        autor = auditoria.autor_de(request, cuerpo.autor if cuerpo else None)
        elegido = punto or (cuerpo.punto if cuerpo else None)
        try:
            return reiniciar_demo(obtener(), licitacion_id, elegido, autor)
        except NoEncontrado as e:
            raise HTTPException(status_code=404, detail=str(e).strip("'")) from e
        except NoEsDemo as e:
            raise HTTPException(status_code=409, detail=str(e)) from e
        except PuntoDesconocido as e:
            raise HTTPException(status_code=422, detail=str(e)) from e
        except (respaldo.RespaldoInvalido, respaldo.VersionDesconocida,
                respaldo.DatosInvalidos, respaldo.ConflictoRestauracion) as e:
            logger.error("No se pudo reiniciar la demo %s", licitacion_id, exc_info=True)
            raise HTTPException(status_code=409, detail=(
                f"No se pudo reiniciar la demo: {e}")) from e
