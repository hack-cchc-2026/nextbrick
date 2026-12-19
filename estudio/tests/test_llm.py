"""Proveedor del modelo por variable de entorno. Los SDK (borde externo) van simulados."""

from __future__ import annotations

import base64
from pathlib import Path
from types import SimpleNamespace

import pytest
from nextbrick_estudio import gasto, llm
from nextbrick_estudio.consultas import BorradorLLM, RedactorLLM, consulta
from nextbrick_estudio.interprete import InterpreteLLM, PropuestaCodigoLLM
from nextbrick_estudio.lectura_pdf import (
    AVISO_SIN_MODELO,
    LecturaPDFLLM,
    LineaPDFLLM,
    leer_con_modelo,
)
from nextbrick_estudio.llm import (
    ClaudeLLM,
    OpenAILLM,
    crear_cliente,
    estructurado,
    proveedor_activo,
)
from nextbrick_estudio.modelos import LineaCruda, Origen, TipoLinea
from nextbrick_estudio.repositorio import RepositorioMemoria
from pydantic import BaseModel


class Salida(BaseModel):
    texto: str


class OpenAIFalso:
    """Imita `openai.OpenAI().responses.parse` sin red."""

    def __init__(self, salida: object = None, status: str = "completed", razon: str | None = None,
                 negativa: str | None = None, error: Exception | None = None) -> None:
        self.llamadas: list[dict] = []
        self.responses = SimpleNamespace(parse=self._parse)
        contenido = [SimpleNamespace(type="refusal", refusal=negativa)] if negativa else []
        self._respuesta = SimpleNamespace(
            status=status, incomplete_details=SimpleNamespace(reason=razon) if razon else None,
            output=[SimpleNamespace(type="message", content=contenido)], output_parsed=salida)
        self._error = error

    def _parse(self, **kwargs: object) -> SimpleNamespace:
        self.llamadas.append(kwargs)
        if self._error:
            raise self._error
        return self._respuesta


class AnthropicFalso:
    def __init__(self, salida: object = None, stop_reason: str = "end_turn") -> None:
        self.llamadas: list[dict] = []
        self.messages = SimpleNamespace(parse=self._parse)
        self._respuesta = SimpleNamespace(stop_reason=stop_reason, parsed_output=salida)

    def _parse(self, **kwargs: object) -> SimpleNamespace:
        self.llamadas.append(kwargs)
        return self._respuesta


# --- Selección por entorno ------------------------------------------------------------------


@pytest.mark.parametrize(("entorno", "esperado"), [
    ({}, None),
    ({"ANTHROPIC_API_KEY": "a"}, "anthropic"),
    ({"OPENAI_API_KEY": "o"}, "openai"),
    ({"ANTHROPIC_API_KEY": "a", "OPENAI_API_KEY": "o"}, "anthropic"),
    ({"ANTHROPIC_API_KEY": "a", "OPENAI_API_KEY": "o", "LLM_PROVIDER": "openai"}, "openai"),
    ({"ANTHROPIC_API_KEY": "a", "OPENAI_API_KEY": "o", "LLM_PROVIDER": " Anthropic "}, "anthropic"),
    ({"ANTHROPIC_API_KEY": "a", "LLM_PROVIDER": "openai"}, None),  # pedido sin su clave
    ({"OPENAI_API_KEY": "o", "LLM_PROVIDER": "gemini"}, "openai"),  # valor inválido: por clave
])
def test_proveedor_activo_segun_entorno(monkeypatch: pytest.MonkeyPatch, entorno: dict,
                                        esperado: str | None) -> None:
    for nombre, valor in entorno.items():
        monkeypatch.setenv(nombre, valor)
    assert proveedor_activo() == esperado


def test_crear_cliente_usa_el_sdk_del_proveedor(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "o")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-prueba")
    cliente = crear_cliente("claude-opus-5-5")
    assert isinstance(cliente, OpenAILLM) and cliente.modelo == "gpt-prueba"

    monkeypatch.delenv("OPENAI_MODEL")
    assert crear_cliente().modelo == llm.MODELO_OPENAI  # type: ignore[union-attr]

    monkeypatch.setenv("ANTHROPIC_API_KEY", "a")
    cliente = crear_cliente("claude-opus-5-5")
    assert isinstance(cliente, ClaudeLLM) and cliente.modelo == "claude-opus-5-5"


def test_sin_clave_estructurado_devuelve_none() -> None:
    assert crear_cliente() is None
    assert estructurado(None, "hola", Salida) is None


# --- OpenAI ---------------------------------------------------------------------------------


def test_openai_salida_estructurada_con_system() -> None:
    falso = OpenAIFalso(Salida(texto="ok"))
    assert estructurado("eres analista", "hola", Salida, cliente=OpenAILLM(falso, "gpt-x")) == Salida(texto="ok")
    (llamada,) = falso.llamadas
    assert llamada["model"] == "gpt-x" and llamada["text_format"] is Salida
    assert llamada["input"][0] == {"role": "system", "content": "eres analista"}
    assert llamada["input"][1]["content"] == [{"type": "input_text", "text": "hola"}]


@pytest.mark.parametrize("falso", [
    OpenAIFalso(Salida(texto="x"), status="incomplete", razon="max_output_tokens"),
    OpenAIFalso(None, negativa="no puedo ayudar con eso"),
    OpenAIFalso(error=TimeoutError("sin red")),
    OpenAIFalso("no es el esquema"),
])
def test_openai_corte_negativa_o_falla_devuelve_none(falso: OpenAIFalso) -> None:
    assert estructurado(None, "hola", Salida, cliente=OpenAILLM(falso)) is None


def test_openai_envia_el_pdf_como_input_file(tmp_path: Path) -> None:
    pdf = tmp_path / "escaneado.pdf"
    pdf.write_bytes(b"%PDF-1.4 falso")
    falso = OpenAIFalso(LecturaPDFLLM(lineas=[
        LineaPDFLLM(descripcion="Excavación", unidad="m3", cantidad=2, pu=10, total=20, pagina=1),
        LineaPDFLLM(descripcion="Total neto", total=20, pagina=1)]))
    lectura = leer_con_modelo(pdf, OpenAILLM(falso), tolerancia_pct=1.0)

    assert lectura.leido_por_modelo and lectura.declarado == 20
    archivo = falso.llamadas[0]["input"][-1]["content"][0]  # el mensaje del usuario
    assert archivo["type"] == "input_file" and archivo["filename"] == "escaneado.pdf"
    prefijo = "data:application/pdf;base64,"
    assert base64.standard_b64decode(archivo["file_data"].removeprefix(prefijo)) == pdf.read_bytes()


def test_openai_pdf_cortado_da_aviso_con_el_motivo(tmp_path: Path) -> None:
    pdf = tmp_path / "x.pdf"
    pdf.write_bytes(b"%PDF")
    falso = OpenAIFalso(None, status="incomplete", razon="max_output_tokens")
    lectura = leer_con_modelo(pdf, OpenAILLM(falso), tolerancia_pct=1.0)
    assert lectura.lineas == () and AVISO_SIN_MODELO in lectura.avisos[0]
    assert "max_output_tokens" in lectura.avisos[0]


def test_openai_propone_codigo(recursos) -> None:
    falso = OpenAIFalso(PropuestaCodigoLLM(codigo="NB-APF-PPR-032", confianza=0.7, razon="PPR"))
    linea = LineaCruda(descripcion="Cañ. fusión 32 AF", unidad="m", cantidad=1.0, pu=1.0, total=1.0,
                       tipo=TipoLinea.PARTIDA, origen=Origen(archivo="a.xlsx", fila=1))
    assert InterpreteLLM(OpenAILLM(falso)).proponer_codigo(linea, recursos.catalogo) == (
        "NB-APF-PPR-032", 0.7)


def test_openai_consulta_sigue_validando_las_cifras() -> None:
    h = {"id": "h1", "tipo": "omision", "oferente": "Acme", "referencia": 100.0, "unidad": "ML",
         "partida_nombre": "Cañería"}
    inventa = OpenAIFalso(BorradorLLM(asunto="Consulta", cuerpo="Respondan en 5 días; mediana 100 ML"))
    assert consulta(h, RedactorLLM(OpenAILLM(inventa)))["generado_por"] == "plantilla"
    gasto.usar_almacen(RepositorioMemoria())  # la misma pregunta no se repite: caché nueva
    limpio = OpenAIFalso(BorradorLLM(asunto="Consulta", cuerpo="La mediana es 100 ML. ¿Está incluida?"))
    assert consulta(h, RedactorLLM(OpenAILLM(limpio)))["generado_por"] == "modelo"


# --- Anthropic sin cambios -------------------------------------------------------------------


def test_anthropic_mantiene_la_llamada_de_siempre() -> None:
    falso = AnthropicFalso(Salida(texto="ok"))
    assert estructurado(None, "hola", Salida, cliente=ClaudeLLM(falso, "claude-opus-5-5")) == Salida(texto="ok")
    (llamada,) = falso.llamadas
    assert llamada == {"model": "claude-opus-5-5", "max_tokens": 2000, "output_config": {"effort": "low"},
                       "messages": [{"role": "user", "content": "hola"}], "output_format": Salida,
                       "timeout": 12.0}


def test_anthropic_negativa_devuelve_none() -> None:
    assert estructurado(None, "hola", Salida, cliente=ClaudeLLM(AnthropicFalso(None, "refusal"))) is None
