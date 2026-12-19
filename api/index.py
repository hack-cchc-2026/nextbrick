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

from api import docs_estudio
from api.cabeceras import MiddlewareCabeceras
from api.metricas import PREFIJO_LLM, Metricas, hoy_utc, resumen, sumar
from api.metricas_pg import AlmacenPostgres, Volcador, dsn_del_entorno
from api.monitoreo import MiddlewareMonitoreo, configurar_logger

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


def _validacion_en_espanol(app: FastAPI) -> None:
    """422 de validación con `detail` en español en las rutas del estudio (y la lista
    original en `errores`). Si el módulo no carga, queda el 422 de FastAPI."""
    try:
        from nextbrick_estudio.validacion import instalar
    except Exception:
        logger.warning("No se pudo instalar el 422 en español del estudio", exc_info=True)
        return
    instalar(app, prefijo="/api/estudio")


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
    """Llamadas al modelo de hoy, tope diario, tokens y costo estimado; None si el módulo del
    estudio no responde."""
    try:
        from nextbrick_estudio.api import uso_llm
        return uso_llm()
    except Exception:
        logger.warning("No se pudo consultar el uso del modelo", exc_info=True)
        return {"llm_llamadas_hoy": None, "llm_tope_dia": None, "llm_tokens_hoy": None,
                "llm_costo_hoy_usd": None, "llm_costo_total_usd": None}


def _llm_estado() -> str | None:
    """"ok" o "degradado (hasta HH:MM)" si el modelo viene fallando (cortacircuito)."""
    try:
        from nextbrick_estudio.llm_fallas import cortacircuito
        return cortacircuito.estado()
    except Exception:
        logger.warning("No se pudo consultar el estado del modelo", exc_info=True)
        return None


def _escuchar_llm(metricas: Metricas) -> None:
    """Las llamadas reales al modelo suman a las métricas como `LLM <proveedor>`."""
    try:
        from nextbrick_estudio.llm import escuchar_llamadas
    except Exception:
        logger.warning("No se pudo medir las llamadas al modelo", exc_info=True)
        return
    escuchar_llamadas(lambda proveedor, ms, ok: metricas.registrar(
        f"{PREFIJO_LLM}{proveedor}", ms, error=not ok))


def _volcador(metricas: Metricas) -> Volcador | None:
    dsn = dsn_del_entorno()
    return Volcador(metricas, AlmacenPostgres(dsn)) if dsn else None


def _metricas_hoy(metricas: Metricas, volcador: Volcador | None) -> dict:
    """Con base: lo guardado por todas las instancias + lo que esta aún no sube. Sin base (o si
    falla la lectura): solo lo de esta instancia."""
    try:
        dia = hoy_utc()
        guardado = volcador.leer(dia) if volcador is not None else None
        if guardado is not None:
            return resumen(dia, sumar(guardado, metricas.pendientes_de(dia)), "base_datos")
        dia, tabla = metricas.hoy()
        return resumen(dia, tabla, "instancia")
    except Exception:
        logger.warning("No se pudieron calcular las métricas de hoy", exc_info=True)
        return {}


def crear_app() -> FastAPI:
    app = FastAPI(title="Brickies by NextBrick", docs_url="/api/docs", openapi_url="/api/openapi.json")
    configurar_logger()
    metricas = Metricas()
    volcador = _volcador(metricas)
    app.add_middleware(MiddlewareMonitoreo, metricas=metricas, volcador=volcador)
    app.add_middleware(MiddlewareCabeceras)  # el más externo: también cubre el 500 con error_id
    app.state.metricas = metricas

    _agregar_rutas_src()
    _escuchar_llm(metricas)
    _validacion_en_espanol(app)
    docs_estudio.instalar(app, prefijo="/api/estudio")
    cargados = {}
    for modulo in MODULOS:
        router = _cargar_router(modulo)
        cargados[modulo.nombre] = router is not None
        app.include_router(router or _router_pendiente(modulo), prefix=modulo.prefijo)

    @app.get("/api/salud", tags=["salud"], summary="Estado del servicio",
             description="Módulos cargados, versión, base de datos, proveedor y uso del "
                         "modelo (llamadas, tokens y costo del día) y métricas de hoy.")
    def salud() -> dict:
        return {
            "ok": True,
            "modulos": cargados,
            "version": _version(),
            "base_datos": any(os.environ.get(n) for n in DB_ENV_VARS),
            "llm": _llm_activo(),
            **_uso_llm(),
            "llm_estado": _llm_estado(),
            "metricas_hoy": _metricas_hoy(metricas, volcador),
        }

    app.frontend("/", directory=FRONTEND_DIR)
    return app


app = crear_app()
