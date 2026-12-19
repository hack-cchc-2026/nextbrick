"""PDF digital sin bordes de tabla y resoluciones con grupos de columnas. Fixtures sintéticas
modeladas sobre documentos públicos reales (informe de evaluación con columnas alineadas sin
líneas; resolución SERVIU de aumento y disminución de obras)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fpdf import FPDF

ESTUDIO = Path(__file__).resolve().parents[1]
if str(ESTUDIO / "src") not in sys.path:
    sys.path.insert(0, str(ESTUDIO / "src"))

from nextbrick_estudio.lectura_pdf import AVISO_SIN_MODELO, leer_pdf_detallado  # noqa: E402
from nextbrick_estudio.lectura_pdf_texto import fila_de_renglon  # noqa: E402
from nextbrick_estudio.modelos import TipoLinea  # noqa: E402

COLUMNAS_X = (20, 32, 110, 125, 145, 170)
FILAS_SIN_BORDES = (
    ("1.1", "Instalacion de faena", "un", "1", "$2.748.811", "$2.748.811"),
    ("1.2", "Aseo permanente de obra", "mes", "2", "$845.000", "$1.690.000"),
    ("2.1", "Demolicion de pavimento", "m2", "242,5", "$11.297", "$2.739.523"),
    ("3.1", "Demolicion de escalera", "m3", "12,28", "$270.834", "$3.325.844"),
    ("3.2", "Picados", "ml", "50", "$20.526", "$1.026.285"),
)


@pytest.fixture(autouse=True)
def sin_clave(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


def _renglon(pdf: FPDF, valores: tuple[str, ...]) -> None:
    y = pdf.get_y()
    for x, v in zip(COLUMNAS_X, valores, strict=True):
        pdf.text(x, y, v)
    pdf.set_y(y + 6)


@pytest.fixture
def pdf_sin_bordes(tmp_path: Path) -> Path:
    """Columnas alineadas, sin ninguna línea: pdfplumber no encuentra tabla."""
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=9)
    pdf.set_y(30)
    pdf.text(20, 20, "Informe de evaluacion: itemizado del oferente")
    _renglon(pdf, ("ITEM", "TAREAS", "Unidad", "Cantidad", "P. Unitario", "P. Total"))
    _renglon(pdf, ("1", "OBRAS PRELIMINARES", "", "", "", ""))
    for fila in FILAS_SIN_BORDES:
        _renglon(pdf, fila)
    _renglon(pdf, ("", "Total neto", "", "", "", "$11.530.463"))
    with pdf.rotation(90, 10, 120):  # nombre del oferente escrito en vertical al margen
        pdf.text(10, 120, "OFERENTE CFAST")
    ruta = tmp_path / "informe-evaluacion.pdf"
    pdf.output(str(ruta))
    return ruta


def test_reconstruye_la_tabla_desde_el_texto_sin_modelo(pdf_sin_bordes: Path) -> None:
    lectura = leer_pdf_detallado(pdf_sin_bordes)

    assert not lectura.leido_por_modelo
    partidas = [l for l in lectura.lineas if l.tipo == TipoLinea.PARTIDA]
    assert [(l.descripcion, l.cantidad, l.pu, l.total) for l in partidas] == [
        ("Instalacion de faena", 1, 2748811, 2748811),
        ("Aseo permanente de obra", 2, 845000, 1690000),
        ("Demolicion de pavimento", 242.5, 11297, 2739523),
        ("Demolicion de escalera", 12.28, 270834, 3325844),
        ("Picados", 50, 20526, 1026285),
    ]
    assert partidas[2].unidad == "m2" and partidas[4].unidad == "m"
    assert partidas[0].origen.hoja == "página 1"
    assert lectura.declarado == 11530463
    assert "reconstruidas desde el texto" in lectura.avisos[0]
    assert not any("no da" in a for a in lectura.avisos)


def test_texto_corrido_con_cifras_no_se_lee_como_tabla(tmp_path: Path) -> None:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=10)
    for texto in ("Resolucion exenta 1221 de 2026", "Garantia por 380,47 UF de 10 a 12",
                  "Total neto 183.441.648"):
        pdf.cell(0, 8, texto, new_x="LMARGIN", new_y="NEXT")
    ruta = tmp_path / "resolucion.pdf"
    pdf.output(str(ruta))

    lectura = leer_pdf_detallado(ruta)

    assert lectura.lineas == ()
    assert lectura.avisos[0].startswith(AVISO_SIN_MODELO)


@pytest.fixture
def pdf_aumento_obras(tmp_path: Path) -> Path:
    """Resolución con grupos de columnas: el total es P.U. × disminución, no × la contratada."""
    filas = (
        ("1.1", "Demolicion de calzada", "m2", "8.342", "$15.075", "", "930", "$14.019.750"),
        ("1.2", "Demolicion de veredas", "m2", "1.401", "$22.861", "27", "707", "$16.162.727"),
        ("2.2", "Excavacion a botadero", "m3", "3.697", "$66.118", "12", "582", "$38.480.676"),
        ("3.1", "Base granular CBR 100%", "m3", "1.880", "$72.713", "4", "157", "$11.415.941"),
    )
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=8)
    with pdf.table(col_widths=(10, 50, 12, 18, 22, 14, 18, 28)) as tabla:
        for valores in (("N°", "Partida", "Und.", "Cant. contratada", "P. Unit", "Aum.",
                         "Dism. de obra", "Total ($)"), *filas):
            fila = tabla.row()
            for v in valores:
                fila.cell(v)
    ruta = tmp_path / "rex-aumento-disminucion.pdf"
    pdf.output(str(ruta))
    return ruta


def test_grupos_de_columnas_toma_la_cantidad_que_cuadra_con_el_total(
        pdf_aumento_obras: Path) -> None:
    lectura = leer_pdf_detallado(pdf_aumento_obras)

    assert [(l.cantidad, l.pu, l.total) for l in lectura.lineas] == [
        (930, 15075, 14019750), (707, 22861, 16162727), (582, 66118, 38480676),
        (157, 72713, 11415941),
    ]
    assert not any("no da el total" in a for a in lectura.avisos)


def test_une_un_grupo_de_miles_partido_si_la_fila_cuadra() -> None:
    fila, cuadra = fila_de_renglon(["Excavacion", "m3", "10", "$", "32", "651", "$", "326.510"])
    assert cuadra
    assert fila == ("Excavacion", "m3", 10, 32651, 326510)


def test_no_une_cifras_si_la_fila_ya_cuadra() -> None:
    fila, cuadra = fila_de_renglon(["Picados", "ml", "50", "20.526", "1.026.300"])
    assert cuadra and fila[2:] == (50, 20526, 1026300)


def test_montos_partidos_tras_el_signo_peso_se_unen() -> None:
    # Como sale de una resolución SERVIU: «$ 1 30.613» es 130.613 y «$ 1 98.837.394» 198.837.394
    fila, cuadra = fila_de_renglon(
        ["2.2", "Excavacion", "a", "botadero", "m3", "1.522", "$", "1", "30.613", "$", "1",
         "98.837.394"])
    assert cuadra
    assert fila == ("Excavacion a botadero", "m3", 1522, 130613, 198837394)


def test_monto_partido_que_no_cuadra_se_lee_entero_y_se_avisa() -> None:
    fila, cuadra = fila_de_renglon(["Corte", "y", "relleno", "m3", "5", "$", "2", "9.849", "$",
                                    "1", "61.185"])
    assert not cuadra
    assert fila == ("Corte y relleno", "m3", 5, 29849, 161185)


def test_monto_partido_antes_del_punto_de_miles() -> None:
    fila, cuadra = fila_de_renglon(["Imprimacion", "de", "base", "m2", "973", "$", "4", ".602",
                                    "$", "4.477.976"])
    assert cuadra and fila[2:] == (973, 4602, 4477976)
