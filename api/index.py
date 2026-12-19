"""Punto de entrada de NextBrick en Vercel (FastAPI).

Monta dos módulos de forma defensiva; cada uno expone `router` (un
`fastapi.APIRouter` sin prefijo):
- /api/estudio -> módulo `nextbrick_estudio.api` (pasos 01-06), en
  `estudio/src/nextbrick_estudio/api.py`.
- /api/cad     -> módulo `nextbrick_cad.api` (pasos 07-10), en
  `cad/src/nextbrick_cad/api.py`.

Si un módulo aún no existe o falla al importarse, la app igual arranca y la
ruta responde un JSON de "pendiente".
"""

import importlib
import logging
import os
import sys
from dataclasses import dataclass
from pathlib import Path

from fastapi import APIRouter, FastAPI
from fastapi.responses import JSONResponse

logger = logging.getLogger("nextbrick")

RAIZ = Path(__file__).resolve().parent.parent
FRONTEND_DIR = "web"
# Carpetas con layout `src/` que no se instalan como paquete en el entorno.
RUTAS_SRC = (RAIZ / "estudio" / "src", RAIZ / "cad" / "src")
DB_ENV_VARS = ("DATABASE_URL", "POSTGRES_URL")
VERSION_ENV_VARS = ("VERCEL_GIT_COMMIT_SHA", "NEXTBRICK_VERSION")


@dataclass(frozen=True)
class Modulo:
    nombre: str
    paquete: str
    prefijo: str


MODULOS = (
    Modulo(nombre="estudio", paquete="nextbrick_estudio.api", prefijo="/api/estudio"),
    Modulo(nombre="cad", paquete="nextbrick_cad.api", prefijo="/api/cad"),
)


def _agregar_rutas_src() -> None:
    """Hace importables los paquetes con layout `src/` sin instalarlos."""
    for ruta in RUTAS_SRC:
        if ruta.is_dir() and str(ruta) not in sys.path:
            sys.path.append(str(ruta))


def _cargar_router(modulo: Modulo) -> APIRouter | None:
    """Importa `<modulo>.router`; devuelve None si no está disponible."""
    try:
        paquete = importlib.import_module(modulo.paquete)
    except Exception:
        logger.warning("Módulo %s no disponible", modulo.paquete, exc_info=True)
        return None
    router = getattr(paquete, "router", None)
    if not isinstance(router, APIRouter):
        logger.warning("El paquete %s no expone un APIRouter `router`", modulo.paquete)
        return None
    return router


def _router_pendiente(modulo: Modulo) -> APIRouter:
    router = APIRouter()

    @router.api_route("/{resto:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    def pendiente(resto: str) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content={"estado": "pendiente", "modulo": modulo.nombre},
        )

    return router


def _version() -> str:
    for nombre in VERSION_ENV_VARS:
        valor = os.environ.get(nombre)
        if valor:
            return valor[:12]
    return "dev"


def _llm_activo() -> str | None:
    """Proveedor del modelo activo ("anthropic" | "openai") o None. Nunca expone la clave."""
    try:
        from nextbrick_estudio.llm import proveedor_activo
    except Exception:
        logger.warning("No se pudo consultar el proveedor del modelo", exc_info=True)
        return None
    return proveedor_activo()


def _uso_llm() -> dict:
    """Llamadas al modelo de hoy y tope diario; None si el módulo del estudio no responde."""
    try:
        from nextbrick_estudio.api import uso_llm
        return uso_llm()
    except Exception:
        logger.warning("No se pudo consultar el uso del modelo", exc_info=True)
        return {"llm_llamadas_hoy": None, "llm_tope_dia": None}


def crear_app() -> FastAPI:
    app = FastAPI(title="NextBrick", docs_url="/api/docs", openapi_url="/api/openapi.json")

    _agregar_rutas_src()
    cargados = {}
    for modulo in MODULOS:
        router = _cargar_router(modulo)
        cargados[modulo.nombre] = router is not None
        app.include_router(router or _router_pendiente(modulo), prefix=modulo.prefijo)

    @app.get("/api/salud")
    def salud() -> dict:
        return {
            "ok": True,
            "modulos": cargados,
            "version": _version(),
            "base_datos": any(os.environ.get(n) for n in DB_ENV_VARS),
            "llm": _llm_activo(),
            **_uso_llm(),
        }

    app.frontend("/", directory=FRONTEND_DIR)
    return app


app = crear_app()
