"""Punto de entrada de NextBrick en Vercel (FastAPI).

Monta dos módulos de forma defensiva:
- /api/estudio -> paquete `nextbrick` (pasos 01-06)
- /api/cad     -> paquete `cad` (pasos 07-10)

Cada paquete debe exponer `router` (un `fastapi.APIRouter`) en su `__init__.py`.
Si el paquete aún no existe o falla al importarse, la app igual arranca y la
ruta responde un JSON de "pendiente".
"""

import importlib
import logging
import os
from dataclasses import dataclass

from fastapi import APIRouter, FastAPI
from fastapi.responses import JSONResponse

logger = logging.getLogger("nextbrick")

FRONTEND_DIR = "web"
DB_ENV_VARS = ("DATABASE_URL", "POSTGRES_URL")
VERSION_ENV_VARS = ("VERCEL_GIT_COMMIT_SHA", "NEXTBRICK_VERSION")


@dataclass(frozen=True)
class Modulo:
    nombre: str
    paquete: str
    prefijo: str


MODULOS = (
    Modulo(nombre="estudio", paquete="nextbrick", prefijo="/api/estudio"),
    Modulo(nombre="cad", paquete="cad", prefijo="/api/cad"),
)


def _cargar_router(modulo: Modulo) -> APIRouter | None:
    """Importa `<paquete>.router`; devuelve None si no está disponible."""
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


def crear_app() -> FastAPI:
    app = FastAPI(title="NextBrick", docs_url="/api/docs", openapi_url="/api/openapi.json")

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
        }

    app.frontend("/", directory=FRONTEND_DIR)
    return app


app = crear_app()
