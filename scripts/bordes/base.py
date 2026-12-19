"""Licitación base de los casos borde y escritores genéricos de planillas (FICTICIO).

La base es la licitación de terminaciones del kit (19 partidas de la obra A, región 13): el
catálogo y el histórico del kit la reconocen, así que una oferta limpia no da hallazgos de
partida y los precios tienen contra qué compararse. Oferentes, RUT y correos son inventados
(dominio `.example`). Los escritores no dependen del modelo de datos del kit: cada caso arma sus
filas con `filas_base` y las cambia.
"""

from __future__ import annotations

import base64
import csv
import io
import json
import random
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from fpdf import FPDF
from openpyxl import Workbook

from kit_pruebas.escritura import FECHA_FIJA, chileno, reproducible
from kit_pruebas.partidas import A_TERMINACIONES, Partida
from kit_pruebas.planillas import UF_KIT
from kit_pruebas.rut import rut

SEMILLA = 20261220
MARCA_LICITACION = "{{LICITACION_ID}}"
DESTINO = "cotizaciones@nextbrick.example"
REGION_BASE = "13"
PARTIDAS = A_TERMINACIONES
ENCABEZADO = ("Ítem", "Descripción", "Unidad", "Cantidad", "Precio Unitario", "Precio Total")
PIE = "Documento FICTICIO de los casos borde de NextBrick."
TIPOS = {".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
         ".csv": "text/csv", ".pdf": "application/pdf"}
NOTAS_BASE = ("Valores netos, más IVA.", "Plazo de ejecución: 14 meses.",
              "Validez de la oferta: 30 días.", "Anticipo 10%.")
Celdas = list[object]


@dataclass(frozen=True)
class Oferente:
    nombre: str
    rut: str
    contacto: str


OFERENTE = Oferente("Acabados Borde SpA", rut(76512340), "ventas@acabadosborde.example")
INVITADOS = (OFERENTE,
             Oferente("Terminaciones Límite Ltda.", rut(77123450), "estudios@limite.example"))


@dataclass(frozen=True)
class Fila:
    item: str
    texto: str
    unidad: str | None
    cantidad: float | None
    pu: float | None
    total: float | None
    codigo: str = ""


def filas_base(semilla: str = "base", partidas: Sequence[Partida] = PARTIDAS,
               factor: float = 1.0) -> list[Fila]:
    """Una línea por partida, en pesos y neto, con P.U. ±3 % alrededor del de la organización."""
    rng = random.Random(f"{SEMILLA}-{semilla}")
    filas = []
    for p in partidas:
        pu = float(round(p.pu_uf * UF_KIT * rng.uniform(0.97, 1.03) * factor))
        filas.append(Fila(p.item, p.nombre, p.unidad, p.cantidad, pu,
                          round(p.cantidad * pu, 2), p.codigo))
    return filas


def con_cambio(filas: Sequence[Fila], codigo: str, **cambios: object) -> list[Fila]:
    """Copia de las filas con la del código cambiada (recalcula el total si cambia P.U./cant.)."""
    def cambiar(f: Fila) -> Fila:
        if f.codigo != codigo:
            return f
        nueva = replace(f, **cambios)  # type: ignore[arg-type]
        if "total" not in cambios and nueva.cantidad is not None and nueva.pu is not None:
            nueva = replace(nueva, total=round(nueva.cantidad * nueva.pu, 2))
        return nueva
    return [cambiar(f) for f in filas]


def neto(filas: Sequence[Fila]) -> float:
    return round(sum(f.total or 0 for f in filas), 2)


# --- tabla como celdas --------------------------------------------------------------------

def membrete(of: Oferente = OFERENTE, numero: str = "BRD-001") -> list[Celdas]:
    return [[of.nombre.upper()], [f"RUT {of.rut} · {of.contacto}"],
            [f"Cotización N° {numero} · Fecha: 19-12-2026"], []]


def cierre(filas: Sequence[Fila]) -> list[Celdas]:
    total = neto(filas)
    iva = round(total * 0.19, 2)
    return [[None, "Total neto", None, None, None, total],
            [None, "IVA 19%", None, None, None, iva],
            [None, "Total", None, None, None, round(total + iva, 2)]]


def celdas(f: Fila, texto: bool = False) -> Celdas:
    if not texto:
        return [f.item, f.texto, f.unidad, f.cantidad, f.pu, f.total]
    return [f.item, f.texto, f.unidad or "", chileno(f.cantidad, 2) if f.cantidad is not None
            else "", chileno(f.pu) if f.pu is not None else "",
            chileno(f.total) if f.total is not None else ""]


def hoja(filas: Sequence[Fila], notas: Sequence[str] = NOTAS_BASE,
         of: Oferente = OFERENTE, encabezado: Sequence[str] = ENCABEZADO,
         texto: bool = False) -> list[Celdas]:
    """Membrete, encabezado, líneas, cierre (neto, IVA, total) y condiciones."""
    cierre_ = cierre(filas)
    if texto:
        cierre_ = [[c if not isinstance(c, float) else chileno(c) for c in fila]
                   for fila in cierre_]
    return [*membrete(of), list(encabezado), *(celdas(f, texto) for f in filas), *cierre_, [],
            [None, "Condiciones comerciales"], *([None, n] for n in notas), [], [None, PIE]]


# --- escritores ---------------------------------------------------------------------------

def escribir_xlsx(ruta: Path, hojas: Sequence[tuple[str, list[Celdas]]],
                  combinar: Sequence[tuple[int, str]] = ()) -> Path:
    """`combinar`: (índice de hoja, rango «A1:F1») a combinar."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    libro = Workbook()
    libro.remove(libro.active)
    for nombre, filas in hojas:
        h = libro.create_sheet(nombre)
        for fila in filas:
            h.append(fila)
        h.column_dimensions["B"].width = 60
    for indice, rango in combinar:
        libro.worksheets[indice].merge_cells(rango)
    libro.properties.created = libro.properties.modified = FECHA_FIJA
    libro.properties.creator = "Casos borde NextBrick (ficticio)"
    libro.save(ruta)
    return reproducible(ruta)


def texto_csv(filas: Sequence[Celdas], separador: str = ";", parejo: bool = True) -> str:
    """`parejo`: todas las filas con el mismo ancho, como exporta Excel."""
    buffer = io.StringIO()
    escritor = csv.writer(buffer, delimiter=separador, lineterminator="\n")
    ancho = max((len(f) for f in filas), default=0) if parejo else 0
    for fila in filas:
        escritor.writerow(["" if v is None else v for v in fila] + [""] * (ancho - len(fila)))
    return buffer.getvalue()


def escribir_csv(ruta: Path, filas: Sequence[Celdas], separador: str = ";",
                 codificacion: str = "utf-8", parejo: bool = True) -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(texto_csv(filas, separador, parejo).encode(codificacion))
    return ruta


class _PDF(FPDF):
    def footer(self) -> None:
        self.set_y(-14)
        self.set_font("Helvetica", "I", 7)
        self.cell(0, 4, f"{PIE} Página {self.page_no()}", align="C")


def pdf_nuevo() -> FPDF:
    pdf = _PDF(format="A4")
    pdf.set_creation_date(FECHA_FIJA)
    pdf.set_auto_page_break(auto=True, margin=20)
    return pdf


def tabla_pdf(pdf: FPDF, filas: Sequence[Sequence[str]]) -> None:
    pdf.set_font("Helvetica", "", 8)
    with pdf.table(col_widths=(14, 84, 14, 22, 26, 30), line_height=5, headings_style=None,
                   first_row_as_headings=False,
                   text_align=("CENTER", "LEFT", "CENTER", "RIGHT", "RIGHT", "RIGHT")) as t:
        for valores in filas:
            fila = t.row()
            for v in valores:
                fila.cell(str(v))


# --- insumos de la licitación y correos ---------------------------------------------------

def itemizado_filas(partidas: Sequence[Partida] = PARTIDAS) -> list[Celdas]:
    return [["Itemizado del estudio (FICTICIO)"], ["Código", "Descripción", "Unidad", "Cantidad"],
            *([p.codigo, p.nombre, p.unidad, chileno(p.cantidad, 2)] for p in partidas)]


def presupuesto_filas(partidas: Sequence[Partida] = PARTIDAS) -> list[Celdas]:
    return [["Presupuesto del estudio (FICTICIO)"],
            ["Código", "Descripción", "Unidad", "Cantidad", "P.U. presupuesto (UF)"],
            *([p.codigo, p.nombre, p.unidad, chileno(p.cantidad, 2), chileno(p.pu_uf, 4)]
              for p in partidas)]


def escribir_json(ruta: Path, datos: object) -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return ruta


def adjunto_postmark(nombre: str, contenido: bytes, tipo: str | None = None) -> dict:
    return {"Name": nombre, "ContentType": tipo or TIPOS.get(Path(nombre).suffix.lower(),
                                                           "application/octet-stream"),
            "Content": base64.b64encode(contenido).decode("ascii"),
            "ContentLength": len(contenido)}


def correo_postmark(asunto: str, adjuntos: Sequence[dict], id_mensaje: str,
                    de: str = OFERENTE.contacto, nombre: str = OFERENTE.nombre,
                    para: str = DESTINO) -> dict:
    return {"From": de, "FromName": nombre, "To": para, "OriginalRecipient": para,
            "Subject": asunto, "MessageID": id_mensaje,
            "Date": "Sat, 19 Dec 2026 09:00:00 -0300",
            "TextBody": "Adjuntamos cotización (correo FICTICIO de los casos borde).",
            "Attachments": list(adjuntos)}


def asunto_con_codigo(texto: str = "Cotización terminaciones") -> str:
    return f"{texto} [NB:{MARCA_LICITACION}]"
