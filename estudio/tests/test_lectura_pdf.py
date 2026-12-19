"""Paso 02 con PDF: tabla determinista, modelo falso inyectado y sin clave. Nada sale a la red."""

from __future__ import annotations

import base64
import sys
from pathlib import Path
from types import SimpleNamespace

import anthropic
import httpx2
import pytest
from fpdf import FPDF

ESTUDIO = Path(__file__).resolve().parents[1]
for ruta in (ESTUDIO / "src", ESTUDIO / "demo", ESTUDIO / "demo" / "pdf"):
    if str(ruta) not in sys.path:
        sys.path.insert(0, str(ruta))

from generar_pdf import SALIDA, lineas_instala_sur, resumen  # noqa: E402
from nextbrick_estudio.lectura_pdf import (  # noqa: E402
    AVISO_SIN_MODELO,
    MODELO,
    LecturaPDFLLM,
    LineaPDFLLM,
    leer_pdf,
    leer_pdf_detallado,
)
from nextbrick_estudio.llm import ClaudeLLM  # noqa: E402
from nextbrick_estudio.modelos import TipoLinea  # noqa: E402
from nextbrick_estudio.numeros import normalizar_unidad  # noqa: E402


class ClienteFalso:
    """Imita `client.messages.parse` del SDK: guarda la llamada y devuelve lo preparado."""

    def __init__(self, respuesta: object = None, error: Exception | None = None) -> None:
        self.llamadas: list[dict] = []
        self._respuesta, self._error = respuesta, error
        self.messages = self

    def parse(self, **kwargs: object) -> object:
        self.llamadas.append(kwargs)
        if self._error is not None:
            raise self._error
        return self._respuesta


class ClienteProhibido:
    @property
    def messages(self) -> object:
        raise AssertionError("Con una tabla legible no se llama al modelo")


def _respuesta(lineas: list[LineaPDFLLM], stop_reason: str = "end_turn") -> SimpleNamespace:
    return SimpleNamespace(stop_reason=stop_reason, parsed_output=LecturaPDFLLM(lineas=lineas))


@pytest.fixture(autouse=True)
def sin_clave(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)


@pytest.fixture(scope="module")
def pdf_demo(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """El PDF versionado, o uno recién generado si alguien lo borró."""
    if SALIDA.exists():
        return SALIDA
    from generar_pdf import generar
    return generar(tmp_path_factory.mktemp("pdf") / SALIDA.name)


@pytest.fixture
def pdf_sin_tabla(tmp_path: Path) -> Path:
    """Como un escaneo: texto suelto, sin ninguna tabla que pdfplumber pueda extraer."""
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=11)
    for texto in ("Presupuesto Instala Sur", "Excavacion de zanjas 809 m3 a 13.647",
                  "Total neto 183.441.648"):
        pdf.cell(0, 8, texto, new_x="LMARGIN", new_y="NEXT")
    ruta = tmp_path / "escaneado.pdf"
    pdf.output(str(ruta))
    return ruta


# --- Camino determinista --------------------------------------------------------------------


def test_lee_la_tabla_del_pdf_igual_que_la_demo(pdf_demo: Path) -> None:
    lectura = leer_pdf_detallado(pdf_demo, cliente=ClaudeLLM(ClienteProhibido()))
    esperadas = lineas_instala_sur()
    partidas = [l for l in lectura.lineas if l.tipo in (TipoLinea.PARTIDA, TipoLinea.GLOBAL)]

    assert not lectura.leido_por_modelo
    assert lectura.avisos == ()
    assert [(l.descripcion, l.unidad, l.cantidad, l.pu, l.total) for l in partidas] == [
        (e.descripcion, normalizar_unidad(e.unidad), e.cantidad, e.pu, e.total) for e in esperadas
    ]
    neto = dict(resumen(esperadas))["Total neto"]
    assert lectura.declarado == neto


def test_clasifica_recargos_subtotales_y_global(pdf_demo: Path) -> None:
    lineas, _, _ = leer_pdf(pdf_demo)
    tipos = {l.descripcion: l.tipo for l in lineas}
    assert tipos["Gastos generales 8%"] == TipoLinea.RECARGO
    assert tipos["Utilidades 7%"] == TipoLinea.RECARGO
    assert tipos["IVA 19%"] == TipoLinea.RECARGO
    assert tipos["Costo directo"] == TipoLinea.SUBTOTAL
    assert tipos["Total neto"] == TipoLinea.SUBTOTAL
    assert tipos["Suministro e instalación de artefactos sanitarios"] == TipoLinea.GLOBAL


def test_cada_linea_cita_pagina_y_fila_de_la_tabla(pdf_demo: Path) -> None:
    lineas, _, _ = leer_pdf(pdf_demo)
    primera = lineas[0]
    assert primera.origen.archivo == pdf_demo.name
    assert primera.origen.hoja == "página 1"
    assert primera.origen.fila == 2  # la fila 1 de la tabla es el encabezado


# --- Camino con el modelo (cliente falso) ---------------------------------------------------


def test_sin_tabla_usa_el_modelo_y_valida_lo_que_transcribe(pdf_sin_tabla: Path) -> None:
    cliente = ClienteFalso(_respuesta([
        LineaPDFLLM(descripcion="Excavación de zanjas", unidad="m³", cantidad=809, pu=13647,
                    total=11040423, pagina=1),
        LineaPDFLLM(descripcion="Red agua fría PPR 32", unidad="ml", cantidad=3990, pu=5270,
                    total=99999999, pagina=1),  # no cuadra con cantidad × P.U.
        LineaPDFLLM(descripcion="Total neto", total=183441648, pagina=1),
    ]))

    lectura = leer_pdf_detallado(pdf_sin_tabla, cliente=ClaudeLLM(cliente))

    assert lectura.leido_por_modelo
    assert [l.tipo for l in lectura.lineas] == [TipoLinea.PARTIDA, TipoLinea.PARTIDA,
                                                TipoLinea.SUBTOTAL]
    assert lectura.lineas[1].total == 99999999  # se avisa, no se corrige
    assert lectura.lineas[0].unidad == "m3"
    assert lectura.lineas[1].origen.hoja == "página 1" and lectura.lineas[1].origen.fila == 2
    assert lectura.declarado == 183441648
    avisos = " | ".join(lectura.avisos)
    assert "leídas por el modelo" in avisos
    assert "escaneado.pdf, página 1, fila 2: cantidad × P.U." in avisos
    assert "no da el neto declarado" in avisos


def test_envia_el_pdf_como_documento_con_salida_estructurada(pdf_sin_tabla: Path) -> None:
    cliente = ClienteFalso(_respuesta([LineaPDFLLM(descripcion="Total neto", total=1.0)]))
    leer_pdf(pdf_sin_tabla, cliente=ClaudeLLM(cliente))

    (llamada,) = cliente.llamadas
    documento = llamada["messages"][0]["content"][0]
    assert llamada["model"] == MODELO == "claude-opus-5-5"
    assert llamada["output_format"] is LecturaPDFLLM
    assert documento["type"] == "document"
    assert documento["source"]["media_type"] == "application/pdf"
    assert base64.standard_b64decode(documento["source"]["data"]) == pdf_sin_tabla.read_bytes()


@pytest.mark.parametrize("stop_reason", ["refusal", "max_tokens"])
def test_respuesta_cortada_o_rechazada_no_se_usa(pdf_sin_tabla: Path, stop_reason: str) -> None:
    cliente = ClienteFalso(_respuesta([LineaPDFLLM(descripcion="X", total=1.0)], stop_reason))
    lineas, declarado, avisos = leer_pdf(pdf_sin_tabla, cliente=ClaudeLLM(cliente))
    assert lineas == () and declarado is None
    assert AVISO_SIN_MODELO in avisos[0] and stop_reason in avisos[0]


def test_falla_de_la_api_devuelve_aviso_sin_romper(pdf_sin_tabla: Path) -> None:
    error = anthropic.APIConnectionError(request=httpx2.Request("POST", "https://api.invalid"))
    lineas, declarado, avisos = leer_pdf(pdf_sin_tabla, cliente=ClaudeLLM(ClienteFalso(error=error)))
    assert lineas == () and declarado is None
    assert AVISO_SIN_MODELO in avisos[0]


# --- Sin clave ------------------------------------------------------------------------------


def test_sin_clave_devuelve_aviso_y_ninguna_linea(pdf_sin_tabla: Path) -> None:
    lineas, declarado, avisos = leer_pdf(pdf_sin_tabla)
    assert lineas == () and declarado is None
    assert len(avisos) == 1 and avisos[0].startswith(AVISO_SIN_MODELO)
