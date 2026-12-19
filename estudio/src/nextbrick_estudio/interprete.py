"""Criterio del modelo (vía `llm`) sobre texto ambiguo de una cotización subida. Nunca calcula.

Un solo uso, opcional: sugerir un código NextBrick para una línea que ni el código declarado ni
el diccionario resolvieron. Es una sugerencia: la línea sigue dudosa y la persona la confirma
(ver `normaliza`). El encabezado y el histórico se leen solo con código. Sin clave del modelo
(ver `llm`), sobre el tope de gasto, o si la llamada falla o el modelo se niega, devuelve None y
la línea queda dudosa sin sugerencia del modelo. Los tests inyectan un intérprete falso.
"""

from __future__ import annotations

import json
from typing import Protocol

from pydantic import BaseModel, Field

from nextbrick_estudio import datos_terceros
from nextbrick_estudio.llm import ClienteLLM, crear_cliente, estructurado
from nextbrick_estudio.modelos import LineaCruda
from nextbrick_estudio.normaliza import Catalogo, Propuesta

MAX_TOKENS = 2000


class PropuestaCodigoLLM(BaseModel):
    codigo: str | None = Field(description="Código del catálogo, o null si ninguno calza")
    confianza: float = Field(ge=0, le=1)
    razon: str


class Interprete(Protocol):
    def proponer_codigo(self, linea: LineaCruda, catalogo: Catalogo) -> Propuesta | None: ...


class InterpreteLLM:
    """Implementación con el proveedor activo (Anthropic u OpenAI) y salidas estructuradas."""

    def __init__(self, llm: ClienteLLM) -> None:
        self._llm = llm

    def _preguntar(self, instruccion: str, formato: type[BaseModel]) -> BaseModel | None:
        return estructurado(datos_terceros.SISTEMA, instruccion, formato, cliente=self._llm,
                            max_tokens=MAX_TOKENS)

    def proponer_codigo(self, linea: LineaCruda, catalogo: Catalogo) -> Propuesta | None:
        opciones = [
            {"codigo": c.codigo, "nombre": c.nombre, "unidad": c.unidad} for c in catalogo.values()
        ]
        instruccion = (
            "Sugiere para esta línea de una cotización de subcontrato de construcción (Chile) el "
            "código del catálogo NextBrick que corresponda. Si ninguno corresponde con seguridad, "
            "responde codigo null. No inventes códigos.\n\nLínea de la cotización:\n"
            + datos_terceros.bloque({"descripcion": linea.descripcion, "unidad": linea.unidad,
                                     "cantidad": linea.cantidad})
            + f"\nCatálogo: {json.dumps(opciones, ensure_ascii=False)}"
        )
        r = self._preguntar(instruccion, PropuestaCodigoLLM)
        if not isinstance(r, PropuestaCodigoLLM):
            return None
        return r.codigo, r.confianza


def crear_interprete(modelo: str) -> Interprete | None:
    """Con clave, el intérprete real; sin clave (o sin SDK), None: todo sigue sin modelo."""
    llm = crear_cliente(modelo)
    return InterpreteLLM(llm) if llm is not None else None
