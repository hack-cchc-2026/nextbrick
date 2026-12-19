"""Manda un correo de prueba del kit (Postmark inbound JSON) a la ingesta de NextBrick.

    INGESTA_SECRETO=... uv run python scripts/enviar_correo_prueba.py \\
        http://127.0.0.1:8765 estudio/ejemplos/kit/B-sanitarias/correo-s5.json \\
        --licitacion <id-de-la-licitacion>

El secreto se lee SOLO de la variable de entorno INGESTA_SECRETO (nunca como argumento ni en el
repo). `--licitacion` reemplaza la marca {{LICITACION_ID}} del asunto ([NB:<id>]); sin él, el
correo llega sin licitación y queda en la bandeja como `sin_licitacion`. Cada envío lleva un
MessageID nuevo (para que reenviar funcione); `--mismo-id` deja el del archivo y así se puede
probar que un reenvío se marca como duplicado. Imprime estado, motivo y resumen.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path

RUTA = "/api/estudio/ingesta/correo"
MARCA = "{{LICITACION_ID}}"
TIMEOUT_S = 90  # la ingesta lee el adjunto y corre el agente


def _argumentos() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Manda un correo de prueba a la ingesta.")
    p.add_argument("url_base", help="p. ej. http://127.0.0.1:8765 (sin /api/estudio)")
    p.add_argument("correo", type=Path, help="archivo JSON en formato Postmark inbound")
    p.add_argument("--licitacion", help="id de la licitación (reemplaza {{LICITACION_ID}})")
    p.add_argument("--mismo-id", action="store_true", help="no cambiar el MessageID")
    return p.parse_args()


def _payload(ruta: Path, licitacion: str | None, mismo_id: bool) -> dict:
    texto = ruta.read_text(encoding="utf-8")
    if licitacion:
        texto = texto.replace(MARCA, licitacion.strip())
    datos = json.loads(texto)
    if not mismo_id:
        datos = {**datos, "MessageID": f"<kit-{uuid.uuid4().hex[:12]}@kit.example>"}
    return datos


def enviar(url_base: str, datos: dict, secreto: str) -> tuple[int, dict]:
    pedido = urllib.request.Request(
        url_base.rstrip("/") + RUTA, data=json.dumps(datos).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json", "X-Ingesta-Secreto": secreto})
    try:
        with urllib.request.urlopen(pedido, timeout=TIMEOUT_S) as r:  # noqa: S310 - URL del usuario
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        cuerpo = e.read() or b"{}"
        try:
            return e.code, json.loads(cuerpo)
        except ValueError:
            return e.code, {"detail": cuerpo.decode("utf-8", "replace")[:300]}


def main() -> int:
    args = _argumentos()
    secreto = os.environ.get("INGESTA_SECRETO", "").strip()
    if not secreto:
        print("Falta la variable de entorno INGESTA_SECRETO.", file=sys.stderr)
        return 2
    if not args.correo.is_file():
        print(f"No existe {args.correo}.", file=sys.stderr)
        return 2
    try:
        codigo, respuesta = enviar(args.url_base, _payload(args.correo, args.licitacion,
                                                           args.mismo_id), secreto)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        print(f"No se pudo conectar con {args.url_base}: {e}", file=sys.stderr)
        return 1
    if codigo != 200:
        print(f"HTTP {codigo}: {respuesta.get('detail', respuesta)}", file=sys.stderr)
        return 1
    print(f"estado: {respuesta.get('estado')}")
    print(f"motivo: {respuesta.get('motivo')}")
    print(f"licitación: {respuesta.get('licitacion_id')} · oferente: {respuesta.get('oferente')}")
    print(f"resumen: {json.dumps(respuesta.get('resumen'), ensure_ascii=False)}")
    if respuesta.get("duplicado"):
        print("(duplicado: ese MessageID ya había llegado)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
