"""Escribe las cotizaciones del kit en xlsx y csv con planillas distintas (columnas en otro
orden, encabezados distintos, subtotales, recargos, dos hojas). El PDF va en `escritura_pdf`.

Los xlsx quedan reproducibles: fecha fija en las propiedades y en las entradas del zip.
"""

from __future__ import annotations

import csv
import io
import re
import zipfile
from collections.abc import Callable, Sequence
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook

from kit_pruebas.modelo import Oferta
from kit_pruebas.planillas import Fila

FECHA_FIJA = datetime(2026, 12, 19, 9, 0, 0)
PIE = "Documento ficticio del kit de pruebas NextBrick (derivado de la Documentación Tipo Hack 2026 CChC)."
Celdas = list[object]

# Encabezados por planilla. Cada columna dice qué dato va: item, codigo, texto, unidad,
# cantidad, pu, total.
COLUMNAS: dict[str, tuple[tuple[str, str], ...]] = {
    "xlsx-estandar": (("Ítem", "item"), ("Partida", "texto"), ("Ud.", "unidad"),
                      ("Cant.", "cantidad"), ("Precio Unitario", "pu"), ("Precio Total", "total")),
    "xlsx-invertida": (("Total", "total"), ("P.U.", "pu"), ("Cantidad", "cantidad"),
                       ("Unidad", "unidad"), ("Descripción", "texto"), ("Ítem", "item")),
    "xlsx-uf": (("Ítem", "item"), ("Descripción", "texto"), ("Unidad", "unidad"),
                ("Cantidad", "cantidad"), ("P.U. (UF)", "pu"), ("Total (UF)", "total")),
    "xlsx-codigo": (("Código NB", "codigo"), ("Descripción", "texto"), ("Unidad", "unidad"),
                    ("Cantidad", "cantidad"), ("P.U.", "pu"), ("Total", "total")),
    "xlsx-recargos": (("Ítem", "item"), ("Descripción", "texto"), ("Unidad", "unidad"),
                      ("Cantidad", "cantidad"), ("P.U. $", "pu"), ("Total $", "total")),
    "xlsx-multihoja": (("Ítem", "item"), ("Descripción", "texto"), ("Unidad", "unidad"),
                       ("Cantidad", "cantidad"), ("P.U.", "pu"), ("Total", "total")),
    "csv-puntoycoma": (("Item", "item"), ("Descripcion", "texto"), ("Unidad", "unidad"),
                       ("Cantidad", "cantidad"), ("P.U.", "pu"), ("Total", "total")),
    "csv-coma": (("Glosa", "texto"), ("U.M.", "unidad"), ("Cubicación", "cantidad"),
                 ("Valor unitario", "pu"), ("Valor total", "total")),
}


def chileno(valor: float | None, decimales: int = 0) -> str:
    """1234567.5 -> «1.234.567,5» (punto de miles, coma decimal)."""
    if valor is None:
        return ""
    texto = f"{valor:,.{decimales}f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return texto.rstrip("0").rstrip(",") if decimales and "," in texto else texto


def _decimales(of: Oferta) -> int:
    return 0 if of.moneda == "CLP" else 3


def _celda(fila: Fila, dato: str, texto: bool, of: Oferta) -> object:
    valor = {"item": fila.item, "codigo": fila.codigo, "texto": fila.texto,
             "unidad": fila.unidad, "cantidad": fila.cantidad, "pu": fila.pu,
             "total": fila.total}[dato]
    if not texto or not isinstance(valor, float):
        return valor
    return chileno(valor, 2 if dato == "cantidad" else _decimales(of))


def fila_tabla(fila: Fila, columnas: Sequence[tuple[str, str]], of: Oferta,
               texto: bool = False) -> Celdas:
    """Una fila de la tabla; las de cierre solo llevan su texto y su total."""
    if fila.es_linea:
        return [_celda(fila, dato, texto, of) for _, dato in columnas]
    return [_celda(fila, dato, texto, of) if dato in ("texto", "total") else None
            for _, dato in columnas]


def membrete(of: Oferta, numero: str) -> list[Celdas]:
    return [[of.oferente.upper()], [f"RUT {of.rut} · {of.contacto}"],
            [f"Cotización N° {numero} · Fecha: 19-12-2026"], []]


def notas(of: Oferta, columna: int = 1) -> list[Celdas]:
    relleno: Celdas = [None] * columna
    return [[], [*relleno, "Condiciones comerciales"],
            *([*relleno, n] for n in of.notas), [], [*relleno, PIE]]


def _con_capitulos(lineas: Sequence[Fila], columnas, of: Oferta) -> list[Celdas]:
    """Título de capítulo, sus líneas y «Subtotal <capítulo>»."""
    i_texto = [d for _, d in columnas].index("texto")
    i_total = [d for _, d in columnas].index("total")
    filas: list[Celdas] = []
    capitulos = list(dict.fromkeys(f.capitulo for f in lineas))
    for capitulo in capitulos:
        del_cap = [f for f in lineas if f.capitulo == capitulo]
        titulo: Celdas = [None] * len(columnas)
        titulo[i_texto] = capitulo.upper()
        subtotal: Celdas = [None] * len(columnas)
        subtotal[i_texto] = f"Subtotal {capitulo.lower()}"
        subtotal[i_total] = round(sum(f.total for f in del_cap), 2)
        filas += [titulo, *(fila_tabla(f, columnas, of) for f in del_cap), subtotal]
    return filas


def hoja_cotizacion(of: Oferta, lineas: Sequence[Fila], cierre: Sequence[Fila],
                    numero: str, capitulos: bool = False) -> list[Celdas]:
    columnas = COLUMNAS[of.formato]
    cuerpo = (_con_capitulos(lineas, columnas, of) if capitulos
              else [fila_tabla(f, columnas, of) for f in lineas])
    i_texto = [d for _, d in columnas].index("texto")
    return [*membrete(of, numero), [t for t, _ in columnas], *cuerpo,
            *(fila_tabla(f, columnas, of) for f in cierre), *notas(of, i_texto)]


def hoja_resumen(of: Oferta, lineas: Sequence[Fila], cierre: Sequence[Fila],
                 numero: str) -> list[Celdas]:
    """Hoja «Resumen» de la planilla de dos hojas: montos por capítulo (sin cantidades, así que
    no es una tabla de precios) y las condiciones."""
    capitulos = list(dict.fromkeys(f.capitulo for f in lineas))
    montos = [[c, round(sum(f.total for f in lineas if f.capitulo == c), 2)] for c in capitulos]
    return [*membrete(of, numero), ["Capítulo", "Monto $"], *montos,
            *([f.texto, f.total] for f in cierre), *notas(of, 0)]


def escribir_xlsx(ruta: Path, hojas: Sequence[tuple[str, list[Celdas]]]) -> Path:
    libro = Workbook()
    libro.remove(libro.active)
    for nombre, filas in hojas:
        hoja = libro.create_sheet(nombre)
        for fila in filas:
            hoja.append(fila)
        hoja.column_dimensions["B"].width = 60
    libro.properties.created = libro.properties.modified = FECHA_FIJA
    libro.properties.creator = "Kit de pruebas NextBrick (ficticio)"
    libro.save(ruta)
    return reproducible(ruta)


def reproducible(ruta: Path) -> Path:
    """Reescribe el zip con fecha fija en cada entrada y en `dcterms:modified` (openpyxl la
    pone al guardar): mismo contenido, mismos bytes."""
    with zipfile.ZipFile(ruta) as origen:
        entradas = [(i.filename, origen.read(i.filename)) for i in origen.infolist()]
    fija = FECHA_FIJA.strftime("%Y-%m-%dT%H:%M:%SZ").encode()
    entradas = [(n, re.sub(rb"(<dcterms:modified[^>]*>)[^<]*", rb"\g<1>" + fija, d)
                 if n == "docProps/core.xml" else d) for n, d in entradas]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as destino:
        for nombre, datos in entradas:
            info = zipfile.ZipInfo(nombre, date_time=FECHA_FIJA.timetuple()[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            destino.writestr(info, datos)
    ruta.write_bytes(buffer.getvalue())
    return ruta


def escribir_csv(ruta: Path, filas: Sequence[Celdas], separador: str) -> Path:
    buffer = io.StringIO()
    quoting = csv.QUOTE_ALL if separador == "," else csv.QUOTE_MINIMAL
    escritor = csv.writer(buffer, delimiter=separador, quoting=quoting, lineterminator="\n")
    ancho = max(len(f) for f in filas)  # como exporta Excel: todas las filas con el mismo ancho
    for fila in filas:
        escritor.writerow(["" if v is None else v for v in fila] + [""] * (ancho - len(fila)))
    ruta.write_text(buffer.getvalue(), encoding="utf-8")
    return ruta


def cotizacion_csv(ruta: Path, of: Oferta, lineas: Sequence[Fila], cierre: Sequence[Fila],
                   numero: str) -> Path:
    columnas = COLUMNAS[of.formato]
    i_texto = [d for _, d in columnas].index("texto")
    filas = [*membrete(of, numero), [t for t, _ in columnas],
             *(fila_tabla(f, columnas, of, texto=True) for f in (*lineas, *cierre)),
             *notas(of, i_texto)]
    return escribir_csv(ruta, filas, "," if of.formato == "csv-coma" else ";")


def cotizacion_xlsx(ruta: Path, of: Oferta, lineas: Sequence[Fila], cierre: Sequence[Fila],
                    numero: str) -> Path:
    if of.formato == "xlsx-multihoja":
        return escribir_xlsx(ruta, [
            ("Resumen", hoja_resumen(of, lineas, cierre, numero)),
            ("Detalle", hoja_cotizacion(of, lineas, cierre, numero, capitulos=True))])
    capitulos = of.formato == "xlsx-recargos"
    return escribir_xlsx(ruta, [("Cotización", hoja_cotizacion(of, lineas, cierre, numero,
                                                               capitulos))])


Escritor = Callable[[Path, Oferta, Sequence[Fila], Sequence[Fila], str], Path]
