"""Aplica los metadatos de `contratos_rutas` al OpenAPI de la app (solo documentación).

- `documentar(schema, prefijo)` devuelve una copia del OpenAPI con resumen, descripción, área
  (tag), errores documentados y ejemplos de respuesta para cada ruta del estudio.
- `sin_documentar(schema_crudo, prefijo)` lista las rutas sin resumen o sin área; lo usa el test.

Los ejemplos salen de `contratos_ejemplos.json`, que regenera `scripts/contratos.py --ejemplos`
llamando a la API de verdad sobre la demo en memoria.
"""

from __future__ import annotations

import copy
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from nextbrick_estudio.contratos_rutas import AREAS, RUTAS

Json = dict[str, Any]

METODOS = ("get", "post", "put", "patch", "delete")
ARCHIVO_EJEMPLOS = Path(__file__).with_name("contratos_ejemplos.json")
ERROR_SCHEMA = {
    "title": "Error",
    "type": "object",
    "properties": {"detail": {"title": "Detalle", "description": "Mensaje en español para "
                              "mostrar a la persona (a veces un objeto con más contexto)."}},
    "required": ["detail"],
}
REF_ERROR = {"$ref": "#/components/schemas/Error"}


def clave(metodo: str, ruta: str) -> str:
    """`"GET /licitaciones/{licitacion_id}"`: la forma de las claves de `RUTAS`."""
    return f"{metodo.upper()} {ruta}"


@lru_cache(maxsize=1)
def ejemplos() -> Json:
    if not ARCHIVO_EJEMPLOS.is_file():
        return {}
    return json.loads(ARCHIVO_EJEMPLOS.read_text(encoding="utf-8"))


def operaciones(schema: Json, prefijo: str):
    """(método, ruta completa, ruta relativa, operación) de cada ruta bajo el prefijo."""
    for ruta, ops in schema.get("paths", {}).items():
        if not ruta.startswith(prefijo + "/"):
            continue
        for metodo, op in ops.items():
            if metodo in METODOS:
                yield metodo, ruta, ruta[len(prefijo):], op


def resumen_automatico(op: Json, ruta: str, metodo: str) -> str:
    """El resumen que FastAPI inventa con el nombre de la función (p. ej. «Get Licitacion»)."""
    sufijo = re.sub(r"\W", "_", ruta) + "_" + metodo
    nombre = op.get("operationId", "")
    nombre = nombre[: -len(sufijo)] if nombre.endswith(sufijo) else nombre
    return nombre.replace("_", " ").title()


def _areas(tags: list[str]) -> list[str]:
    return [t for t in tags if t in AREAS]


def sin_documentar(schema_crudo: Json, prefijo: str) -> list[str]:
    """Rutas sin resumen propio (ni en `RUTAS` ni en el decorador) o sin un área válida."""
    faltan = []
    for metodo, ruta, relativa, op in operaciones(schema_crudo, prefijo):
        meta = RUTAS.get(clave(metodo, relativa))
        con_resumen = meta is not None or (
            op.get("summary") and op["summary"] != resumen_automatico(op, ruta, metodo))
        con_area = (meta is not None and meta.area in AREAS) or bool(_areas(op.get("tags", [])))
        if not (con_resumen and con_area):
            faltan.append(clave(metodo, relativa))
    return faltan


def _codigo_exito(op: Json) -> str | None:
    return next((c for c in sorted(op.get("responses", {})) if c.startswith("2")), None)


def _con_ejemplo(op: Json, ejemplo: Any) -> None:
    codigo = _codigo_exito(op)
    if codigo is None:
        return
    contenido = op["responses"][codigo].setdefault("content", {})
    contenido.setdefault("application/json", {})["example"] = ejemplo


def _con_errores(op: Json, errores: dict[int, str]) -> None:
    respuestas = op.setdefault("responses", {})
    for codigo, texto in sorted(errores.items()):
        actual = respuestas.get(str(codigo))
        if actual is None:
            respuestas[str(codigo)] = {"description": texto,
                                       "content": {"application/json": {"schema": REF_ERROR}}}
        else:  # 422 de validación de FastAPI: se suma el caso propio a la descripción
            actual["description"] = f"{texto} También: cuerpo o parámetros inválidos."


def _documentar_operacion(op: Json, metodo: str, relativa: str) -> None:
    meta = RUTAS.get(clave(metodo, relativa))
    if meta is None:
        areas = _areas(op.get("tags", []))
        if areas:
            op["tags"] = areas
        return
    op["summary"] = meta.resumen
    if meta.descripcion:
        op["description"] = meta.descripcion
    op["tags"] = [meta.area]
    _con_errores(op, dict(meta.errores))
    ejemplo = ejemplos().get(clave(metodo, relativa))
    if ejemplo is not None:
        _con_ejemplo(op, ejemplo)


def documentar(schema: Json, prefijo: str) -> Json:
    """Copia del OpenAPI con los metadatos del estudio aplicados. No modifica `schema`."""
    nuevo = copy.deepcopy(schema)
    for metodo, _ruta, relativa, op in operaciones(nuevo, prefijo):
        _documentar_operacion(op, metodo, relativa)
    nuevo.setdefault("components", {}).setdefault("schemas", {})["Error"] = ERROR_SCHEMA
    usados = {t for ops in nuevo.get("paths", {}).values() for op in ops.values()
              if isinstance(op, dict) for t in op.get("tags", [])}
    nuevo["tags"] = [{"name": n, "description": d} for n, d in AREAS.items() if n in usados]
    return nuevo
