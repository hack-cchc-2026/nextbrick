"""Middleware ASGI de monitoreo: duración, log estructurado y errores con id corto.

Por cada request bajo `/api`:
  - una línea JSON en el logger `nextbrick.http` (stdout, se ve en los logs de Vercel) con método,
    plantilla de ruta (no la URL con ids), status y ms. Nada de cuerpos, query, IP ni cabeceras;
  - suma a los contadores (`Metricas`) y, si hay base, pide un volcado barato (`Volcador`).
A toda respuesta le agrega `X-Duracion-ms` y `Server-Timing: app;dur=...`.
Si la app lanza una excepción sin manejar, se loguea con traceback y un `error_id` de 8 caracteres
que vuelve al cliente en un 500 `{"detail": ..., "error_id": ...}`, sin detalles internos.
"""

from __future__ import annotations

import json
import logging
import secrets
import sys
import time
from typing import Any

from api.metricas import Metricas, clave_5xx

PREFIJO_API = "/api"
SIN_RUTA = "(sin ruta)"
DETALLE_500 = "Error interno. Si se repite, avísanos con este error_id."

logger = logging.getLogger("nextbrick.http")


def configurar_logger() -> None:
    """Un handler propio a stdout en INFO: sin esto Python solo muestra WARNING o más."""
    if logger.handlers:
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


def nuevo_error_id() -> str:
    return secrets.token_hex(4)


def plantilla_de_ruta(scope: dict[str, Any]) -> str:
    """La ruta con `{parametro}` en vez de los valores. FastAPI anida los routers incluidos, así
    que `scope["route"].path` no trae el prefijo: se reconstruye desde la URL y `path_params`.
    Sin ruta encontrada (404) no se usa la URL, que podría traer ids."""
    if scope.get("route") is None:
        return SIN_RUTA
    ruta = scope.get("path", "")
    parametros = sorted((scope.get("path_params") or {}).items(),
                        key=lambda par: len(str(par[1])), reverse=True)
    for nombre, valor in parametros:
        texto = str(valor)
        if not texto:
            continue
        segmentos = ruta.split("/")
        if "/" not in texto and texto in segmentos:
            ruta = "/".join(f"{{{nombre}}}" if s == texto else s for s in segmentos)
        elif "/" + texto in ruta:
            ruta = ruta.replace("/" + texto, f"/{{{nombre}}}", 1)
    return ruta


def _cabeceras_duracion(ms: float) -> list[tuple[bytes, bytes]]:
    valor = f"{ms:.1f}".encode("ascii")
    return [(b"x-duracion-ms", valor), (b"server-timing", b"app;dur=" + valor)]


class MiddlewareMonitoreo:
    def __init__(self, app: Any, metricas: Metricas, volcador: Any = None) -> None:
        self.app = app
        self._metricas = metricas
        self._volcador = volcador

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        inicio = time.perf_counter()
        estado = {"status": 500, "iniciada": False}

        async def enviar(mensaje: dict[str, Any]) -> None:
            if mensaje["type"] == "http.response.start":
                estado["status"], estado["iniciada"] = mensaje["status"], True
                ms = (time.perf_counter() - inicio) * 1000
                mensaje = {**mensaje,
                           "headers": [*mensaje.get("headers", []), *_cabeceras_duracion(ms)]}
            await send(mensaje)

        error_id, tipo = None, None
        try:
            await self.app(scope, receive, enviar)
        except Exception as error:
            error_id, tipo = nuevo_error_id(), type(error).__name__
            logger.error(json.dumps({"evento": "excepcion", "error_id": error_id,
                                     "metodo": scope.get("method"),
                                     "ruta": plantilla_de_ruta(scope), "tipo": tipo}),
                         exc_info=True)
            if estado["iniciada"]:
                raise
            await _responder_500(enviar, error_id)
        finally:
            self._registrar(scope, estado["status"], (time.perf_counter() - inicio) * 1000,
                            error_id, tipo)

    def _registrar(self, scope: dict[str, Any], status: int, ms: float,
                   error_id: str | None, tipo: str | None = None) -> None:
        if not scope.get("path", "").startswith(PREFIJO_API):
            return
        try:
            metodo, ruta = scope.get("method", "?"), plantilla_de_ruta(scope)
            linea = {"evento": "request", "metodo": metodo, "ruta": ruta, "status": status,
                     "ms": round(ms, 1)}
            if error_id:
                linea = {**linea, "error_id": error_id}
            logger.info(json.dumps(linea, ensure_ascii=False))
            self._metricas.registrar(f"{metodo} {ruta}", ms, error=status >= 500)
            if status >= 500:
                self._metricas.registrar(clave_5xx(metodo, ruta, status, tipo), ms, error=True)
            if self._volcador is not None:
                self._volcador.quizas_volcar()
        except Exception:
            logging.getLogger("nextbrick").warning("Falló el registro de métricas", exc_info=True)


async def _responder_500(enviar: Any, error_id: str) -> None:
    cuerpo = json.dumps({"detail": DETALLE_500, "error_id": error_id},
                        ensure_ascii=False).encode("utf-8")
    await enviar({"type": "http.response.start", "status": 500, "headers": [
        (b"content-type", b"application/json"),
        (b"content-length", str(len(cuerpo)).encode("ascii")),
    ]})
    await enviar({"type": "http.response.body", "body": cuerpo})
