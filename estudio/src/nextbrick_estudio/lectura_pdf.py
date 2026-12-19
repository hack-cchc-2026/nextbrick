"""Paso 02 · Lee: separa una cotización en PDF en líneas.

Primero, extracción determinista: `pdfplumber` saca las tablas de cada página y se reusan las
heurísticas de encabezado de `lectura` (las mismas del Excel). Si no hay una tabla de precios
legible (PDF escaneado o diagramación libre), se le entrega el PDF completo al modelo, que
solo transcribe; el código recalcula y valida cada línea y marca lo leído por el modelo.
Sin clave o si el modelo falla: cero líneas y un aviso, nunca una excepción.
"""

from __future__ import annotations

import base64
import logging
import os
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from nextbrick_estudio.lectura import (
    Encabezado,
    Grilla,
    clasificar,
    extraer_lineas,
    mapear_por_heuristica,
    neto_ofertado,
    total_declarado,
)
from nextbrick_estudio.modelos import LineaCruda, Origen, TipoLinea
from nextbrick_estudio.numeros import normalizar_unidad

logger = logging.getLogger("nextbrick.estudio.lectura_pdf")

MODELO = "claude-opus-5-5"
MAX_TOKENS = 16000
MAX_BYTES_PDF = 32 * 1024 * 1024  # límite de la API para un request con PDF
AVISO_SIN_MODELO = "No se pudo leer el PDF sin el modelo"
INSTRUCCION = (
    "Este PDF es una cotización de subcontrato de construcción (Chile). Transcribe, en el orden "
    "del documento, cada fila de la tabla de precios: partidas, subtotales, gastos generales, "
    "utilidades, neto, IVA y total. Copia los números tal como están escritos, convertidos a "
    "número (en Chile el punto separa miles y la coma decimales). No calcules ni corrijas nada: "
    "si un valor no aparece o no se lee, usa null. Indica la página (desde 1) de cada fila."
)


class LineaPDFLLM(BaseModel):
    """Una fila tal como la transcribe el modelo."""

    descripcion: str
    unidad: str | None = None
    cantidad: float | None = None
    pu: float | None = Field(default=None, description="Precio unitario en CLP")
    total: float | None = Field(default=None, description="Total de la fila en CLP")
    pagina: int | None = Field(default=None, description="Página del PDF, desde 1")


class LecturaPDFLLM(BaseModel):
    lineas: list[LineaPDFLLM]


@dataclass(frozen=True)
class LecturaPDF:
    """Resultado completo: `leido_por_modelo` marca que las líneas no salen de una tabla."""

    lineas: tuple[LineaCruda, ...]
    declarado: float | None
    avisos: tuple[str, ...]
    leido_por_modelo: bool


# --- Camino determinista ------------------------------------------------------------------


def _limpiar(celda: object) -> object:
    """pdfplumber parte las celdas largas en varias líneas: se unen con espacio."""
    return " ".join(str(celda).split()) if celda is not None else None


def tablas_del_pdf(archivo: Path) -> list[tuple[str, Grilla]]:
    """(etiqueta, filas) por cada tabla. La etiqueta es «página n» (o «página n, tabla k»)."""
    import pdfplumber

    tablas: list[tuple[str, Grilla]] = []
    with pdfplumber.open(archivo) as pdf:
        for n, pagina in enumerate(pdf.pages, start=1):
            for k, tabla in enumerate(pagina.extract_tables(), start=1):
                etiqueta = f"página {n}" if k == 1 else f"página {n}, tabla {k}"
                tablas.append((etiqueta, tuple(tuple(_limpiar(c) for c in f) for f in tabla)))
    return tablas


def lineas_de_tablas(archivo: Path, tablas: Sequence[tuple[str, Grilla]]) -> tuple[LineaCruda, ...]:
    """Una tabla sin encabezado con las mismas columnas que la anterior es su continuación."""
    lineas: tuple[LineaCruda, ...] = ()
    previo: Encabezado | None = None
    columnas_previas = 0
    for etiqueta, grilla in tablas:
        columnas = max((len(f) for f in grilla), default=0)
        encabezado = mapear_por_heuristica(grilla)
        if encabezado is None and previo is not None and columnas == columnas_previas:
            encabezado = (-1, previo[1])  # sigue la tabla de la página anterior, sin títulos
        if encabezado is None:
            continue
        lineas = lineas + extraer_lineas(archivo, etiqueta, grilla, encabezado)
        previo, columnas_previas = encabezado, columnas
    return lineas


# --- Validación (el código calcula; el modelo nunca) ---------------------------------------


def _cita(linea: LineaCruda) -> str:
    partes = [linea.origen.archivo, linea.origen.hoja, f"fila {linea.origen.fila}"]
    return ", ".join(p for p in partes if p)


def validar_pdf(lineas: Sequence[LineaCruda], declarado: float | None,
                tolerancia_pct: float) -> tuple[str, ...]:
    """Cantidad × P.U. contra el total de cada línea y la suma contra el neto declarado.

    Igual que `lectura.validar`, pero el aviso cita la página. Nada se corrige: solo se avisa.
    """
    tol = tolerancia_pct / 100
    avisos = [
        f"{_cita(l)}: cantidad × P.U. ({l.cantidad * l.pu:,.0f}) no da el total de la línea "
        f"({l.total:,.0f})"
        for l in lineas
        if l.tipo in (TipoLinea.PARTIDA, TipoLinea.GLOBAL) and None not in (l.cantidad, l.pu, l.total)
        and abs(l.cantidad * l.pu - l.total) > max(1.0, tol * abs(l.cantidad * l.pu))
    ]
    suma = neto_ofertado(lineas)
    if declarado and abs(suma - declarado) > tol * declarado:
        avisos.append(f"La suma de las líneas ({suma:,.0f}) no da el neto declarado ({declarado:,.0f})")
    return tuple(avisos)


# --- Camino con el modelo -------------------------------------------------------------------


def _cliente_por_defecto() -> Any | None:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None
    try:
        import anthropic
    except ImportError:
        logger.warning("SDK de Anthropic no instalado; el PDF queda sin leer")
        return None
    return anthropic.Anthropic(timeout=120.0, max_retries=1)


def _pedir_al_modelo(archivo: Path, cliente: Any, modelo: str) -> tuple[LecturaPDFLLM | None, str]:
    """Devuelve la transcripción o (None, motivo). Nunca lanza."""
    import anthropic

    datos = base64.standard_b64encode(archivo.read_bytes()).decode("ascii")
    documento = {"type": "document",
                 "source": {"type": "base64", "media_type": "application/pdf", "data": datos}}
    try:
        respuesta = cliente.messages.parse(
            model=modelo,
            max_tokens=MAX_TOKENS,
            output_config={"effort": "medium"},
            messages=[{"role": "user", "content": [documento, {"type": "text", "text": INSTRUCCION}]}],
            output_format=LecturaPDFLLM,
        )
    except (anthropic.APIError, ValueError):
        logger.warning("El modelo no pudo leer %s", archivo.name, exc_info=True)
        return None, "el modelo no respondió"
    if respuesta.stop_reason != "end_turn":
        logger.warning("El modelo terminó con %s leyendo %s", respuesta.stop_reason, archivo.name)
        return None, f"el modelo terminó con «{respuesta.stop_reason}»"
    if not isinstance(respuesta.parsed_output, LecturaPDFLLM):
        return None, "la respuesta del modelo no tiene el formato esperado"
    return respuesta.parsed_output, ""


def _a_lineas_crudas(archivo: Path, leidas: Sequence[LineaPDFLLM]) -> tuple[tuple[LineaCruda, ...], int]:
    """Origen: «página n» y como fila el orden de la línea dentro de esa página (desde 1)."""
    por_pagina: dict[int | None, int] = {}
    lineas: list[LineaCruda] = []
    calculados = 0
    for l in leidas:
        descripcion = l.descripcion.strip()
        if not descripcion or (l.cantidad is None and l.pu is None and l.total is None):
            continue
        pagina = l.pagina if l.pagina and l.pagina > 0 else None
        por_pagina = {**por_pagina, pagina: por_pagina.get(pagina, 0) + 1}
        unidad = normalizar_unidad(l.unidad)
        total = l.total
        if total is None and l.cantidad is not None and l.pu is not None:
            total, calculados = round(l.cantidad * l.pu, 2), calculados + 1
        origen = Origen(archivo=archivo.name, hoja=f"página {pagina}" if pagina else None,
                        fila=por_pagina[pagina])
        lineas.append(LineaCruda(
            descripcion=descripcion, unidad=unidad, cantidad=l.cantidad, pu=l.pu, total=total,
            tipo=clasificar(descripcion, unidad, l.cantidad, l.pu), origen=origen,
        ))
    return tuple(lineas), calculados


def leer_con_modelo(archivo: Path, cliente: Any | None, tolerancia_pct: float,
                    modelo: str = MODELO) -> LecturaPDF:
    cliente = cliente if cliente is not None else _cliente_por_defecto()
    if cliente is None:
        aviso = (f"{AVISO_SIN_MODELO}: {archivo.name} no trae una tabla legible y no hay "
                 "ANTHROPIC_API_KEY. Pide la cotización en Excel o revísala a mano.")
        return LecturaPDF((), None, (aviso,), False)
    if archivo.stat().st_size > MAX_BYTES_PDF:
        return LecturaPDF((), None, (f"{AVISO_SIN_MODELO}: {archivo.name} pesa más de 32 MB.",), False)
    leida, motivo = _pedir_al_modelo(archivo, cliente, modelo)
    if leida is None:
        return LecturaPDF((), None, (f"{AVISO_SIN_MODELO}: {archivo.name} ({motivo}).",), False)
    lineas, calculados = _a_lineas_crudas(archivo, leida.lineas)
    if not lineas:
        return LecturaPDF((), None, (f"El modelo no encontró líneas de precio en {archivo.name}",), True)
    declarado = total_declarado(lineas)
    avisos = [(f"{archivo.name}: líneas leídas por el modelo (el PDF no trae una tabla legible); "
               "revísalas contra el documento antes de adjudicar")]
    if calculados:
        avisos.append(f"{archivo.name}: {calculados} línea(s) sin total; se calculó cantidad × P.U.")
    if declarado is None:
        avisos.append(f"{archivo.name}: no se encontró un neto declarado; la suma no se pudo cuadrar")
    validacion = validar_pdf(lineas, declarado, tolerancia_pct)
    return LecturaPDF(lineas, declarado, (*avisos, *validacion), leido_por_modelo=True)


# --- Entrada pública ------------------------------------------------------------------------


def leer_pdf_detallado(archivo: Path, cliente: Any | None = None, tolerancia_pct: float = 1.0,
                       modelo: str = MODELO) -> LecturaPDF:
    """Tablas primero; el modelo solo si no hubo ninguna tabla de precios legible."""
    try:
        lineas = lineas_de_tablas(archivo, tablas_del_pdf(archivo))
    except Exception:  # PDF dañado o cifrado: pdfplumber lanza varios tipos distintos
        logger.warning("pdfplumber no pudo abrir %s; se intenta con el modelo", archivo.name,
                       exc_info=True)
        lineas = ()
    if lineas:
        declarado = total_declarado(lineas)
        return LecturaPDF(lineas, declarado, validar_pdf(lineas, declarado, tolerancia_pct), False)
    return leer_con_modelo(archivo, cliente, tolerancia_pct, modelo)


def leer_pdf(archivo: Path, cliente: Any | None = None, tolerancia_pct: float = 1.0
             ) -> tuple[tuple[LineaCruda, ...], float | None, tuple[str, ...]]:
    """Misma forma que `lectura.leer_cotizacion`: líneas, neto declarado y avisos."""
    lectura = leer_pdf_detallado(archivo, cliente, tolerancia_pct)
    return lectura.lineas, lectura.declarado, lectura.avisos
