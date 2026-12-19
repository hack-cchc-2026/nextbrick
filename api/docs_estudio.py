"""Documentación de la API: OpenAPI con los metadatos del estudio y docs bajo `/api/estudio`.

- `/api/openapi.json` y `/api/docs`: toda la app (estudio, cad y salud), ya documentada.
- `/api/estudio/openapi.json` y `/api/estudio/docs`: solo las rutas del estudio.

Si el módulo del estudio no carga, el OpenAPI queda como lo genera FastAPI y la app arranca
igual. Solo agrega rutas de documentación: no cambia ninguna ruta existente.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse, JSONResponse

logger = logging.getLogger("nextbrick")

TITULO_ESTUDIO = "Brickies by NextBrick · API del estudio"


def _documentar(schema: dict[str, Any], prefijo: str) -> dict[str, Any]:
    try:
        from nextbrick_estudio.contratos import documentar
    except Exception:
        logger.warning("No se pudieron cargar los metadatos del estudio", exc_info=True)
        return schema
    return documentar(schema, prefijo)


def instalar(app: FastAPI, prefijo: str) -> None:
    """Reemplaza `app.openapi` por la versión documentada y agrega las docs del estudio.
    Llamar antes de montar los routers, para que ningún comodín tape estas rutas."""
    original = app.openapi
    cache: dict[str, dict[str, Any]] = {}

    def openapi_documentado() -> dict[str, Any]:
        if "schema" not in cache:
            cache["schema"] = _documentar(original(), prefijo)
        return cache["schema"]

    app.openapi = openapi_documentado  # type: ignore[method-assign]

    @app.get(f"{prefijo}/openapi.json", include_in_schema=False)
    def openapi_estudio() -> JSONResponse:
        completo = app.openapi()
        paths = {r: ops for r, ops in completo.get("paths", {}).items()
                 if r.startswith(prefijo + "/")}
        info = {**completo.get("info", {}), "title": TITULO_ESTUDIO}
        return JSONResponse({**completo, "info": info, "paths": paths})

    @app.get(f"{prefijo}/docs", include_in_schema=False)
    def docs_estudio() -> HTMLResponse:
        return get_swagger_ui_html(openapi_url=f"{prefijo}/openapi.json", title=TITULO_ESTUDIO)
