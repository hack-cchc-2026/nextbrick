"""Las OBRAS BASE de la demo: obras protegidas que «Tus obras» muestra siempre.

    GET  /demo/obras-base                 cuáles son y si ya existen (no cambia nada)
    POST /demo/obras-base                 crea las que faltan (las que ya están no se tocan)
    POST /demo/obras-base?reiniciar=1     además deja las que ya están en `inicial`

Son las de `ejemplos/obras-base/*` (manifiesto `respaldos/demo.json` con `base: true`): 3 obras
reales de Mercado Público y el respaldo de Lota (la misma 3017-14-LE26 con sus 6 cotizaciones,
con otro nombre e id, por si falla el correo en vivo). Cada una se crea o reinicia restaurando su
respaldo `inicial` con el mismo id (`reinicio_demo`), y la de Lota suma su historial de
proveedores (modo `sumar`, no duplica). «Limpiar demo» (`reinicio_total`) también las deja en
`inicial` y nunca las borra.

`sembrar_faltantes` corre al armar el servicio de producción (`api.ServicioDemo`): una base de
datos nueva las tiene sin hacer nada. Si falla, solo lo deja en el log (la app sigue). No gasta
modelo. Repetirlo es seguro.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from typing import Any

from fastapi import APIRouter, HTTPException, Request

from nextbrick_estudio import auditoria, reinicio_demo, respaldo
from nextbrick_estudio.servicio import NoEncontrado, Servicio

logger = logging.getLogger("nextbrick.estudio.obras_base")

Json = dict[str, Any]
AUTOR_SEMILLA = "semilla de obras base"
ERRORES_RESTAURAR = (respaldo.RespaldoInvalido, respaldo.VersionDesconocida,
                     respaldo.DatosInvalidos, respaldo.ConflictoRestauracion, OSError, ValueError)


def registradas(obras: Mapping[str, reinicio_demo.ObraDemo] | None = None
                ) -> dict[str, reinicio_demo.ObraDemo]:
    obras = reinicio_demo.obras_registradas() if obras is None else obras
    return {i: o for i, o in obras.items() if o.base}


def _existe(s: Servicio, licitacion_id: str) -> bool:
    return s.repo.licitacion_creada(licitacion_id) is not None


def estado(s: Servicio, obras: Mapping[str, reinicio_demo.ObraDemo] | None = None) -> list[Json]:
    """`{id, nombre, existe}` de cada obra base."""
    return [{"id": i, "nombre": _nombre(o), "existe": _existe(s, i)}
            for i, o in registradas(obras).items()]


def _nombre(obra: reinicio_demo.ObraDemo) -> str:
    return obra.nombre or obra.carpeta.parent.name


def sembrar(s: Servicio, autor: str, reiniciar: bool = False,
            obras: Mapping[str, reinicio_demo.ObraDemo] | None = None) -> list[Json]:
    """Crea las obras base que faltan (y con `reiniciar`, deja las demás en `inicial`).
    Devuelve `{id, accion}` por obra: `creada`, `reiniciada` o `ya_estaba`."""
    todas = reinicio_demo.obras_registradas() if obras is None else obras
    hechas = []
    for lid, obra in registradas(todas).items():
        existia = _existe(s, lid)
        if existia and not reiniciar:
            hechas.append({"id": lid, "accion": "ya_estaba"})
            continue
        reinicio_demo.reiniciar_demo(s, lid, reinicio_demo.PUNTO_INICIAL, autor, todas)
        hechas.append({"id": lid, "accion": "reiniciada" if existia else "creada"})
    return hechas


def sembrar_faltantes(s: Servicio) -> None:
    """Al arrancar: crea las obras base que falten. Nunca lanza (lo deja en el log)."""
    try:
        creadas = [h["id"] for h in sembrar(s, AUTOR_SEMILLA) if h["accion"] == "creada"]
    except Exception:
        logger.error("No se pudieron sembrar las obras base", exc_info=True)
        return
    if creadas:
        logger.info("Obras base creadas al arrancar: %s", ", ".join(creadas))


def registrar(router: APIRouter, obtener: Callable[[], Servicio]) -> None:
    """Agrega `GET` y `POST /demo/obras-base`."""

    @router.get("/demo/obras-base")
    def get_obras_base() -> Json:
        return {"ok": True, "obras": estado(obtener())}

    @router.post("/demo/obras-base")
    def post_obras_base(request: Request, reiniciar: bool = False) -> Json:
        autor = auditoria.autor_de(request, None)
        try:
            return {"ok": True, "obras": sembrar(obtener(), autor, reiniciar)}
        except (NoEncontrado, *ERRORES_RESTAURAR) as e:
            logger.error("No se pudieron sembrar las obras base", exc_info=True)
            raise HTTPException(status_code=409, detail=(
                f"No se pudieron crear las obras base: {e}. Es seguro repetirlo.")) from e
