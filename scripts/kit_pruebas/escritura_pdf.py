"""Cotizaciones del kit en PDF (fpdf2, ya es dependencia del proyecto): membrete, tabla con
bordes que `pdfplumber` puede leer, cierre y condiciones. Con `partir_en`, la tabla sigue en la
página siguiente sin repetir el encabezado (prueba la continuación de tablas)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from fpdf import FPDF

from kit_pruebas.escritura import PIE, chileno
from kit_pruebas.modelo import Oferta
from kit_pruebas.planillas import Fila

FECHA_FIJA = datetime(2026, 12, 19, 9, 0, tzinfo=UTC)
ANCHOS = (14, 84, 14, 22, 26, 30)
ENCABEZADO = ("Ítem", "Descripción", "Unidad", "Cantidad", "Precio unitario", "Total")
ALINEACION = ("CENTER", "LEFT", "CENTER", "RIGHT", "RIGHT", "RIGHT")


class _PDF(FPDF):
    def __init__(self, of: Oferta) -> None:
        super().__init__(format="A4")
        self.of = of

    def header(self) -> None:
        self.set_font("Helvetica", "B", 14)
        self.cell(0, 7, self.of.oferente.upper(), new_x="LMARGIN", new_y="NEXT")
        self.set_font("Helvetica", "", 8.5)
        self.cell(0, 4.5, f"RUT {self.of.rut} · {self.of.contacto}", new_x="LMARGIN",
                  new_y="NEXT")
        self.ln(4)

    def footer(self) -> None:
        self.set_y(-14)
        self.set_font("Helvetica", "I", 7)
        self.cell(0, 4, PIE, align="C", new_x="LMARGIN", new_y="NEXT")
        self.cell(0, 4, f"Página {self.page_no()}", align="C")


def _celdas(f: Fila, of: Oferta) -> tuple[str, ...]:
    dec = 0 if of.moneda == "CLP" else 3
    if not f.es_linea:
        return ("", f.texto, "", "", "", chileno(f.total, dec))
    return (f.item, f.texto, f.unidad or "", chileno(f.cantidad, 2), chileno(f.pu, dec),
            chileno(f.total, dec))


def _tabla(pdf: FPDF, filas: Sequence[tuple[str, ...]], con_encabezado: bool) -> None:
    pdf.set_font("Helvetica", "", 8)
    with pdf.table(col_widths=ANCHOS, text_align=ALINEACION, line_height=5,
                   headings_style=None, first_row_as_headings=False) as tabla:
        for valores in ((ENCABEZADO,) if con_encabezado else ()) + tuple(filas):
            fila = tabla.row()
            for v in valores:
                fila.cell(v)


def cotizacion_pdf(ruta: Path, of: Oferta, lineas: Sequence[Fila], cierre: Sequence[Fila],
                   numero: str, partir_en: int | None = None) -> Path:
    pdf = _PDF(of)
    pdf.set_creation_date(FECHA_FIJA)
    pdf.set_title(f"Cotización {numero} (ficticia)")
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 6, f"COTIZACIÓN N° {numero}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    filas = [_celdas(f, of) for f in (*lineas, *cierre)]
    corte = partir_en or len(filas)
    _tabla(pdf, filas[:corte], con_encabezado=True)
    if corte < len(filas):
        pdf.add_page()
        _tabla(pdf, filas[corte:], con_encabezado=False)
    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 9)
    pdf.cell(0, 5, "Condiciones comerciales", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 8.5)
    for nota in of.notas:
        pdf.cell(0, 4.5, f"- {nota}", new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(ruta))
    return ruta
