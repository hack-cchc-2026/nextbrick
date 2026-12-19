"""Genera la cotización de Instala Sur en PDF: `uv run --with fpdf2 python estudio/demo/pdf/generar_pdf.py`.

Mismas partidas, cantidades y precios que `ppto IS.xlsx` (repite la semilla de `generar.py`),
con membrete, tabla, costo directo, gastos generales, utilidades, neto, IVA y total. Sirve para
probar el paso 02 con PDF sin cambiar los resultados de la demo. Documento sintético.
"""

from __future__ import annotations

import random
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from fpdf import FPDF

CARPETA = Path(__file__).resolve().parent
sys.path.insert(0, str(CARPETA.parent))

from formatos import GG_PCT, IVA_PCT, UTILIDAD_PCT, Linea  # noqa: E402
from generar import SEMILLA, lineas_de  # noqa: E402
import partidas  # noqa: E402

CLAVE = "IS"
SALIDA = CARPETA / "ppto-IS.pdf"
FECHA_FIJA = datetime(2026, 12, 16, 17, 30, tzinfo=UTC)  # PDF reproducible
ANCHOS = (14, 78, 14, 20, 30, 34)
ENCABEZADO = ("Ítem", "Descripción", "Unidad", "Cantidad", "Precio unitario", "Total")
PIE = "Documento sintético para demo · Hack CChC 2026 · no corresponde a ninguna empresa real"


def lineas_instala_sur() -> list[Linea]:
    """Repite el orden de `generar.escribir_licitacion` para obtener las mismas cifras."""
    rng = random.Random(SEMILLA)
    for oferente in partidas.OFERENTES:
        lineas = lineas_de(partidas, oferente, rng)
        if oferente["clave"] == CLAVE:
            return lineas
    raise ValueError(f"No existe el oferente {CLAVE} en la demo")


def resumen(lineas: Sequence[Linea]) -> tuple[tuple[str, float], ...]:
    """Las mismas filas de cierre que `formatos.con_recargos`."""
    directo = sum(l.total for l in lineas)
    gg, utilidad = round(directo * GG_PCT), round(directo * UTILIDAD_PCT)
    neto = directo + gg + utilidad
    iva = round(neto * IVA_PCT)
    return (("Costo directo", directo), ("Gastos generales 8%", gg), ("Utilidades 7%", utilidad),
            ("Total neto", neto), ("IVA 19%", iva), ("Total", neto + iva))


def cl(valor: float) -> str:
    """12892890 → '12.892.890' (sin decimales si el número es entero)."""
    decimales = 0 if float(valor).is_integer() else 2
    texto = f"{valor:,.{decimales}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


class CotizacionPDF(FPDF):
    def header(self) -> None:
        self.set_font("Helvetica", "B", 15)
        self.set_text_color(20, 70, 120)
        self.cell(0, 8, "INSTALA SUR SpA", new_x="LMARGIN", new_y="NEXT")
        self.set_font("Helvetica", "", 8.5)
        self.set_text_color(90, 90, 90)
        self.cell(0, 4.5, "RUT 78.444.444-4 · Instalaciones sanitarias y de gas",
                  new_x="LMARGIN", new_y="NEXT")
        self.cell(0, 4.5, "Av. Ficticia 1234, Concepción · contacto@instalasur.example",
                  new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(20, 70, 120)
        self.line(self.l_margin, self.get_y() + 2, self.w - self.r_margin, self.get_y() + 2)
        self.ln(6)
        self.set_text_color(0, 0, 0)

    def footer(self) -> None:
        self.set_y(-14)
        self.set_font("Helvetica", "I", 7.5)
        self.set_text_color(120, 120, 120)
        self.cell(0, 4, PIE, align="C", new_x="LMARGIN", new_y="NEXT")
        self.cell(0, 4, f"Página {self.page_no()}", align="C")


def _datos_cotizacion(pdf: FPDF) -> None:
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 7, "PRESUPUESTO N° IS-2026-0347", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    for texto in ("Señores: Constructora (mandante) · Atención: Departamento de Estudios",
                  "Obra: Mirador del Puerto · Valparaíso · Especialidad: instalaciones sanitarias",
                  "Fecha: 16 de diciembre de 2026 · Validez de la oferta: 30 días"):
        pdf.cell(0, 5, texto, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)


def _tabla(pdf: FPDF, lineas: Sequence[Linea]) -> None:
    pdf.set_font("Helvetica", "", 8.5)
    alineacion = ("CENTER", "LEFT", "CENTER", "RIGHT", "RIGHT", "RIGHT")
    with pdf.table(col_widths=ANCHOS, text_align=alineacion, line_height=5.5,
                   headings_style=None, first_row_as_headings=False) as tabla:
        fila = tabla.row()
        for titulo in ENCABEZADO:
            fila.cell(titulo)
        for i, l in enumerate(lineas, start=1):
            fila = tabla.row()
            for valor in (f"2.{i}", l.descripcion, l.unidad, cl(l.cantidad), cl(l.pu), cl(l.total)):
                fila.cell(valor)
        for texto, valor in resumen(lineas):
            fila = tabla.row()
            for valor_celda in ("", texto, "", "", "", cl(valor)):
                fila.cell(valor_celda)


def _condiciones(pdf: FPDF) -> None:
    pdf.ln(5)
    pdf.set_font("Helvetica", "B", 9)
    pdf.cell(0, 5, "Condiciones comerciales", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 8.5)
    for texto in ("Forma de pago: estados de pago mensuales contra avance, retención 5%.",
                  "Plazo de ejecución: 16 semanas desde la entrega de terreno.",
                  "Excluye: obras civiles no indicadas, empalmes y derechos de servicios."):
        pdf.cell(0, 4.5, f"- {texto}", new_x="LMARGIN", new_y="NEXT")


def generar(ruta: Path = SALIDA) -> Path:
    pdf = CotizacionPDF(format="A4")
    pdf.set_creation_date(FECHA_FIJA)
    pdf.set_title("Presupuesto IS-2026-0347 · Instala Sur (sintético)")
    pdf.set_author("Documento sintético para demo")
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()
    _datos_cotizacion(pdf)
    _tabla(pdf, lineas_instala_sur())
    _condiciones(pdf)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(ruta))
    return ruta


if __name__ == "__main__":
    print(f"PDF escrito en {generar()}")
