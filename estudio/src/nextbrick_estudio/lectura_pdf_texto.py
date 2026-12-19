"""Paso 02 con PDF digital sin bordes de tabla: reconstruye las filas desde el texto.

Muchos PDF públicos (informes de evaluación, presupuestos de resoluciones) traen las columnas
alineadas pero sin líneas, y `pdfplumber.extract_tables` no ve ninguna tabla. Aquí se arma cada
renglón con las palabras de la página (agrupadas por altura) y se leen los números del final:
«… unidad cantidad P.U. total». Solo cuentan las páginas con al menos `MIN_FILAS_CUADRAN`
renglones donde cantidad × P.U. da el total: así un texto corrido con cifras (bases,
considerandos) no se confunde con una tabla de precios.

Las filas salen como una grilla con encabezado propio y pasan por `lectura.extraer_lineas`: la
misma clasificación (partida, global, subtotal, recargo) que el Excel y las tablas con bordes.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from itertools import pairwise
from pathlib import Path

from nextbrick_estudio.lectura import Grilla, extraer_lineas, mapear_por_heuristica
from nextbrick_estudio.modelos import LineaCruda
from nextbrick_estudio.numeros import a_numero, normalizar_texto, normalizar_unidad, sin_tildes
from nextbrick_estudio.seguridad_archivos import MAX_PAGINAS_PDF

ENCABEZADO = ("Descripción", "Unidad", "Cantidad", "P.U.", "Total")
MIN_FILAS_CUADRAN = 3
TOLERANCIA_ALTURA = 3.0  # puntos: palabras a esta distancia vertical son del mismo renglón
TOLERANCIA_CUADRA = 0.01
_NUMERO = re.compile(r"^\$?-?\.?\d[\d.,]*(\.-)?$")
_ITEM = re.compile(r"^\d{1,3}([.,]\d{1,3})*\.?$")
_SUELTO = re.compile(r"^\W?\w?\W?$")  # letra o signo suelto: texto vertical al margen
_OTRAS_UNIDADES = {"mes", "meses", "hr", "hrs", "hh", "lt", "lts", "ton", "dia", "dias", "pza",
                   "jgo", "est", "sem", "cm", "km", "ha", "m2.", "m3.", "pa", "par", "kit"}
_SOLO_TOTAL = re.compile(r"^(sub ?total|total|neto|valor neto|costo directo|gastos generales|"
                         r"\bgg\b|utilidad|imprevist|iva\b)")
_GRUPO_MILES = re.compile(r"^\d{1,3}(\.\d{3})*$")
_TROZO = re.compile(r"^\.?\d{1,3}(\.\d{3})*(,\d+)?$")  # pedazo de un monto: «3», «.364», «6.187»


def _es_unidad(token: str) -> bool:
    return (normalizar_unidad(token) is not None
            or sin_tildes(token.lower()).rstrip(".") in _OTRAS_UNIDADES)


def cuadra(cantidad: float, pu: float, total: float) -> bool:
    return abs(cantidad * pu - total) <= max(1.0, TOLERANCIA_CUADRA * abs(total))


def _numeros(tokens: Sequence[str]) -> tuple[list[str], list[str]]:
    """Separa el renglón en (texto, números del final). Los «$» sueltos se conservan: marcan
    dónde empieza cada monto (ver `_por_signo`)."""
    corte = len(tokens)
    while corte > 0 and (tokens[corte - 1] == "$" or _NUMERO.match(tokens[corte - 1])):
        corte -= 1
    return list(tokens[:corte]), list(tokens[corte:])


def _por_signo(cifras: Sequence[str]) -> list[str] | None:
    """Cada «$» abre un monto: lo que viene hasta el siguiente «$» es una sola cifra que la
    extracción partió («$ 2 69.760» es 269.760). Lo que va antes del primer «$» queda igual.
    None si no hay ningún monto partido."""
    if "$" not in cifras:
        return None
    primero = cifras.index("$")
    grupos: list[list[str]] = []
    for t in cifras[primero:]:
        if t == "$":
            grupos.append([])
        else:
            grupos[-1].append(t)
    if all(len(g) <= 1 for g in grupos) or not all(
            _TROZO.match(t) for g in grupos if len(g) > 1 for t in g):
        return None
    montos = [g[0] if len(g) == 1 else "".join(t.replace(".", "") for t in g)
              for g in grupos if g]
    return [*cifras[:primero], *montos]


def _unir_miles(cifras: Sequence[str]) -> list[list[str]]:
    """Variantes de `cifras` con un grupo de miles partido en dos celdas («326» «510» o
    «2» «3.865»), vuelto a unir. Solo se usan si con eso la fila cuadra."""
    variantes = []
    for i, (izq, der) in enumerate(pairwise(cifras)):
        izq_l, der_l = izq.lstrip("$"), der.lstrip("$")
        if "," in izq_l or not _GRUPO_MILES.match(izq_l) or not _GRUPO_MILES.match(der_l):
            continue
        unido = izq_l.replace(".", "") + der_l.replace(".", "")
        variantes.append([*cifras[:i], unido, *cifras[i + 2:]])
    return variantes


def _triple(cifras: Sequence[str]) -> tuple[float, float, float] | None:
    """Cantidad, P.U. y total de las tres últimas cifras, si cuadran."""
    valores = [a_numero(c) for c in cifras[-3:]]
    if len(valores) < 3 or None in valores:
        return None
    cantidad, pu, total = valores
    if not total or not cuadra(cantidad, pu, total):  # type: ignore[arg-type]
        return None  # 0 × 0 = 0 cuadra siempre y no dice nada
    return cantidad, pu, total  # type: ignore[return-value]


def fila_de_renglon(tokens: Sequence[str]) -> tuple[tuple[object, ...], bool] | None:
    """(descripción, unidad, cantidad, P.U., total) y si cuadra, o None si el renglón no
    parece una fila de precios."""
    texto, cifras = _numeros(tokens)
    while len(texto) > 2 and _SUELTO.match(texto[0]) and not _ITEM.match(texto[0]):
        texto = texto[1:]
    if texto and _ITEM.match(texto[0]) and len(texto) > 1:
        texto = texto[1:]  # el N° de ítem no es parte de la descripción
    if not texto:
        return None
    unidad = texto[-1] if len(texto) > 1 and _es_unidad(texto[-1]) else None
    descripcion = " ".join(texto[:-1] if unidad else texto)
    agrupadas = _por_signo(cifras)
    cifras = [c for c in cifras if c != "$"]
    if len(cifras) >= 3:
        for variante in (cifras, *([agrupadas] if agrupadas else []), *_unir_miles(cifras)):
            triple = _triple(variante)
            if triple:
                return (descripcion, unidad, *triple), True
        leidas = agrupadas if agrupadas and len(agrupadas) >= 3 else cifras
        if unidad:  # columnas reconocibles que no cuadran: se lee igual y la validación avisa
            return (descripcion, unidad, *(a_numero(c) for c in leidas[-3:])), False
        return None
    if len(cifras) == 1 and _SOLO_TOTAL.match(normalizar_texto(" ".join(texto))):
        return (" ".join(texto), None, None, None, a_numero(cifras[0])), False
    return None


def _renglones(pagina: object) -> list[list[str]]:
    """Palabras horizontales agrupadas por altura y ordenadas de izquierda a derecha (los
    textos girados, como un nombre escrito en vertical al margen, se ignoran)."""
    derecha = pagina.filter(lambda o: o.get("object_type") != "char" or o.get("upright", True))
    palabras = sorted(derecha.extract_words(), key=lambda p: (round(p["top"]), p["x0"]))
    renglones: list[list[dict]] = []
    for p in palabras:
        if renglones and abs(renglones[-1][0]["top"] - p["top"]) <= TOLERANCIA_ALTURA:
            renglones[-1].append(p)
        else:
            renglones.append([p])
    return [[p["text"] for p in sorted(r, key=lambda p: p["x0"])] for r in renglones]


def grillas_de_texto(archivo: Path) -> list[tuple[str, Grilla]]:
    """(«página n», grilla) por cada página con una tabla de precios reconocible en el texto."""
    import pdfplumber

    grillas: list[tuple[str, Grilla]] = []
    with pdfplumber.open(archivo, pages=list(range(1, MAX_PAGINAS_PDF + 1))) as pdf:
        for n, pagina in enumerate(pdf.pages, start=1):
            filas = [f for f in map(fila_de_renglon, _renglones(pagina)) if f is not None]
            if sum(1 for _, ok in filas if ok) >= MIN_FILAS_CUADRAN:
                grillas.append((f"página {n}", (ENCABEZADO, *(f for f, _ in filas))))
    return grillas


def lineas_de_texto(archivo: Path) -> tuple[LineaCruda, ...]:
    lineas: tuple[LineaCruda, ...] = ()
    for etiqueta, grilla in grillas_de_texto(archivo):
        encabezado = mapear_por_heuristica(grilla)
        if encabezado is not None:
            lineas = lineas + extraer_lineas(archivo, etiqueta, grilla, encabezado)
    return lineas
