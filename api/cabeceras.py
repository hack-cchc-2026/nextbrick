"""Cabeceras de seguridad básicas en las respuestas de la API (`/api/...`).

- `X-Content-Type-Options: nosniff`: el navegador no adivina el tipo (un JSON o un Excel no se
  interpreta como HTML).
- `Referrer-Policy: no-referrer`: las URL de la API (con ids de licitaciones) no se filtran.
- `X-Frame-Options: DENY`: la API no se muestra dentro de un iframe.
No cambia el cuerpo ni las cabeceras que la ruta ya puso (descargas con `Content-Disposition`
incluidas). No hay CORS: la web se sirve desde el mismo origen.
"""

from __future__ import annotations

from typing import Any

PREFIJO_API = "/api"
CABECERAS = (
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"no-referrer"),
    (b"x-frame-options", b"DENY"),
)


class MiddlewareCabeceras:
    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope["type"] != "http" or not scope.get("path", "").startswith(PREFIJO_API):
            await self.app(scope, receive, send)
            return

        async def enviar(mensaje: dict[str, Any]) -> None:
            if mensaje["type"] == "http.response.start":
                previas = list(mensaje.get("headers", []))
                presentes = {nombre.lower() for nombre, _ in previas}
                nuevas = [(n, v) for n, v in CABECERAS if n not in presentes]
                mensaje = {**mensaje, "headers": [*previas, *nuevas]}
            await send(mensaje)

        await self.app(scope, receive, enviar)
