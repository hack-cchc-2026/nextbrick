"""Interpretación de planillas con el modelo (vía `llm`). El modelo lee e interpreta; nunca calcula.

Dos usos, ambos opcionales:
  (a) mapear las columnas del encabezado cuando la heurística de `lectura` no lo encuentra;
  (b) proponer un código NextBrick para una línea que no está en el diccionario.
Sin clave del modelo (ver `llm`), o si la llamada falla o el modelo se niega, devuelve None y la
línea queda dudosa para una persona. Los tests inyectan un intérprete falso.
"""

from __future__ import annotations

import json
from typing import Protocol

from pydantic import BaseModel, Field

from nextbrick_estudio.lectura import Encabezado, Grilla
from nextbrick_estudio.llm import ClienteLLM, crear_cliente, estructurado
from nextbrick_estudio.modelos import LineaCruda
from nextbrick_estudio.normaliza import Catalogo, Propuesta

MAX_TOKENS = 2000
CAMPOS = ("descripcion", "unidad", "cantidad", "pu", "total")


class MapeoEncabezadoLLM(BaseModel):
    """Índices (desde 0) de la fila de encabezado y de cada columna; null si no existe."""

    fila_encabezado: int = Field(ge=0)
    descripcion: int = Field(ge=0)
    cantidad: int = Field(ge=0)
    unidad: int | None = None
    pu: int | None = None
    total: int | None = None


class PropuestaCodigoLLM(BaseModel):
    codigo: str | None = Field(description="Código del catálogo, o null si ninguno calza")
    confianza: float = Field(ge=0, le=1)
    razon: str


class Interprete(Protocol):
    def mapear_encabezado(self, grilla: Grilla) -> Encabezado | None: ...

    def proponer_codigo(self, linea: LineaCruda, catalogo: Catalogo) -> Propuesta | None: ...


class InterpreteLLM:
    """Implementación con el proveedor activo (Anthropic u OpenAI) y salidas estructuradas."""

    def __init__(self, llm: ClienteLLM) -> None:
        self._llm = llm

    def _preguntar(self, instruccion: str, formato: type[BaseModel]) -> BaseModel | None:
        return estructurado(None, instruccion, formato, cliente=self._llm, max_tokens=MAX_TOKENS)

    def mapear_encabezado(self, grilla: Grilla) -> Encabezado | None:
        filas = [[("" if c is None else str(c)) for c in f] for f in grilla]
        instruccion = (
            "Estas son las primeras filas de una cotización de subcontrato de construcción "
            "(Chile), como JSON. Indica el índice (desde 0) de la fila de encabezado y de las "
            "columnas descripción, unidad, cantidad, precio unitario y total. Usa null si una "
            "columna no existe.\n\n" + json.dumps(filas, ensure_ascii=False)
        )
        r = self._preguntar(instruccion, MapeoEncabezadoLLM)
        if not isinstance(r, MapeoEncabezadoLLM):
            return None
        mapeo = {c: getattr(r, c) for c in CAMPOS if getattr(r, c) is not None}
        return r.fila_encabezado, mapeo

    def proponer_codigo(self, linea: LineaCruda, catalogo: Catalogo) -> Propuesta | None:
        opciones = [
            {"codigo": c.codigo, "nombre": c.nombre, "unidad": c.unidad} for c in catalogo.values()
        ]
        instruccion = (
            "Asigna a esta línea de una cotización de instalaciones sanitarias el código del "
            "catálogo NextBrick que corresponda. Si ninguno corresponde con seguridad, responde "
            "codigo null. No inventes códigos.\n\n"
            f"Línea: {linea.descripcion!r}, unidad {linea.unidad!r}, cantidad {linea.cantidad}\n"
            f"Catálogo: {json.dumps(opciones, ensure_ascii=False)}"
        )
        r = self._preguntar(instruccion, PropuestaCodigoLLM)
        if not isinstance(r, PropuestaCodigoLLM):
            return None
        return r.codigo, r.confianza


def crear_interprete(modelo: str) -> Interprete | None:
    """Con clave, el intérprete real; sin clave (o sin SDK), None: todo sigue sin modelo."""
    llm = crear_cliente(modelo, timeout=30.0)
    return InterpreteLLM(llm) if llm is not None else None
