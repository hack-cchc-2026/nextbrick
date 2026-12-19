"""422 de validación en español para las rutas del estudio.

FastAPI responde los errores de validación (cuerpo, query o ruta que no cumplen el esquema)
con `detail` como una lista en inglés. En las rutas del estudio se cambia por:

  {"detail": "monto_final_clp: debe ser mayor que 0", "errores": [...lista original...]}

`detail` es un texto listo para mostrar; `errores` conserva la lista de FastAPI. Las rutas
fuera del prefijo siguen con la respuesta de siempre.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response

ORIGENES = {"body", "query", "path", "header", "cookie"}
SEPARADOR = "; "

_FECHA = "debe ser una fecha con formato AAAA-MM-DD"
_FECHA_HORA = "debe ser una fecha y hora ISO (AAAA-MM-DDTHH:MM)"
_ENTERO = "debe ser un número entero"
_NUMERO = "debe ser un número"

Mensaje = Callable[[Mapping[str, Any]], str]


def _num(valor: Any) -> str:
    """0.0 -> "0"; 2.5 -> "2,5" (como se escribe en Chile)."""
    if isinstance(valor, float):
        return str(int(valor)) if valor.is_integer() else str(valor).replace(".", ",")
    return str(valor)


def _largo(minimo: bool) -> Mensaje:
    def texto(ctx: Mapping[str, Any]) -> str:
        n = ctx.get("min_length" if minimo else "max_length")
        if minimo and n == 1:
            return "no puede estar vacío"
        return f"debe tener {'al menos' if minimo else 'como máximo'} {n} caracteres"
    return texto


def _elementos(minimo: bool) -> Mensaje:
    def texto(ctx: Mapping[str, Any]) -> str:
        n = ctx.get("min_length" if minimo else "max_length")
        if minimo and n == 1:
            return "no puede venir vacía"
        return f"debe tener {'al menos' if minimo else 'como máximo'} {n} elementos"
    return texto


MENSAJES: dict[str, Mensaje] = {
    "missing": lambda _c: "es obligatorio",
    "greater_than": lambda c: f"debe ser mayor que {_num(c.get('gt'))}",
    "greater_than_equal": lambda c: f"debe ser mayor o igual que {_num(c.get('ge'))}",
    "less_than": lambda c: f"debe ser menor que {_num(c.get('lt'))}",
    "less_than_equal": lambda c: f"debe ser menor o igual que {_num(c.get('le'))}",
    "string_too_short": _largo(minimo=True),
    "string_too_long": _largo(minimo=False),
    "too_short": _elementos(minimo=True),
    "too_long": _elementos(minimo=False),
    "string_type": lambda _c: "debe ser texto",
    "string_pattern_mismatch": lambda _c: "no tiene el formato esperado",
    "int_type": lambda _c: _ENTERO, "int_parsing": lambda _c: _ENTERO,
    "int_from_float": lambda _c: _ENTERO,
    "float_type": lambda _c: _NUMERO, "float_parsing": lambda _c: _NUMERO,
    "decimal_parsing": lambda _c: _NUMERO, "decimal_type": lambda _c: _NUMERO,
    "finite_number": lambda _c: "debe ser un número finito",
    "bool_type": lambda _c: "debe ser verdadero o falso",
    "bool_parsing": lambda _c: "debe ser verdadero o falso",
    "date_type": lambda _c: _FECHA, "date_parsing": lambda _c: _FECHA,
    "date_from_datetime_parsing": lambda _c: _FECHA,
    "date_from_datetime_inexact": lambda _c: _FECHA,
    "datetime_type": lambda _c: _FECHA_HORA, "datetime_parsing": lambda _c: _FECHA_HORA,
    "datetime_from_date_parsing": lambda _c: _FECHA_HORA,
    "list_type": lambda _c: "debe ser una lista",
    "dict_type": lambda _c: "debe ser un objeto",
    "model_type": lambda _c: "debe ser un objeto",
    "model_attributes_type": lambda _c: "debe ser un objeto",
    "json_invalid": lambda _c: "no es un JSON válido",
    "json_type": lambda _c: "no es un JSON válido",
    "extra_forbidden": lambda _c: "no es un campo permitido",
    "enum": lambda c: f"debe ser uno de: {c.get('expected')}",
    "literal_error": lambda c: f"debe ser uno de: {c.get('expected')}",
    "uuid_parsing": lambda _c: "debe ser un identificador UUID",
}


def _campo(loc: Sequence[Any]) -> str:
    """("body", "aumentos", 0, "monto_clp") -> "aumentos[0].monto_clp"."""
    partes = list(loc[1:] if loc and loc[0] in ORIGENES else loc)
    texto = ""
    for p in partes:
        texto += f"[{p}]" if isinstance(p, int) else (f".{p}" if texto else str(p))
    return texto or "cuerpo"


def _mensaje(error: Mapping[str, Any]) -> str:
    tipo = str(error.get("type", ""))
    armar = MENSAJES.get(tipo)
    if armar is not None:
        return armar(error.get("ctx") or {})
    texto = str(error.get("msg", "valor inválido"))
    return texto.removeprefix("Value error, ").removeprefix("Assertion failed, ")


def texto_errores(errores: Sequence[Mapping[str, Any]]) -> str:
    """Los errores de pydantic en una línea en español: «campo: problema; campo: problema»."""
    if not errores:
        return "Datos inválidos."
    return SEPARADOR.join(f"{_campo(e.get('loc') or ())}: {_mensaje(e)}" for e in errores)


def respuesta_422(exc: RequestValidationError) -> JSONResponse:
    errores = list(exc.errors())
    return JSONResponse(status_code=422, content={
        "detail": texto_errores(errores), "errores": jsonable_encoder(errores)})


def instalar(app: FastAPI, prefijo: str = "") -> None:
    """Instala el manejador en `app`: en las rutas bajo `prefijo` el 422 sale en español; en
    las demás, el de FastAPI."""
    async def manejar(request: Request, exc: Exception) -> Response:
        if not isinstance(exc, RequestValidationError):
            raise exc
        ruta = request.url.path
        if not prefijo or ruta == prefijo or ruta.startswith(prefijo.rstrip("/") + "/"):
            return respuesta_422(exc)
        return await request_validation_exception_handler(request, exc)

    app.add_exception_handler(RequestValidationError, manejar)


__all__ = ["instalar", "respuesta_422", "texto_errores"]
