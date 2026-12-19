"""El único punto de contacto con un modelo de lenguaje: Anthropic u OpenAI, por variable de entorno.

Elección del proveedor:
  - `LLM_PROVIDER` = `anthropic` | `openai`, si su clave está cargada;
  - si no viene, el primero con clave: `ANTHROPIC_API_KEY`, después `OPENAI_API_KEY`;
  - sin clave: None, y quien llama sigue sin modelo (plantilla, persona o aviso).

Anthropic usa `messages.parse` con `output_format` (igual que antes de este módulo); OpenAI usa
la Responses API con `responses.parse(text_format=...)`. Ambos reciben el PDF en base64 como
documento. Cualquier falla, corte o negativa devuelve una respuesta vacía con su motivo: el
modelo nunca rompe el flujo. El código que llama sigue validando todo lo que el modelo entrega.

Toda llamada pasa por `pedir_con_tope`: primero la caché de respuestas ya pagadas, después el
cortacircuito (si el modelo viene fallando, ni se intenta) y el tope diario de llamadas (`gasto`,
variable `LLM_MAX_LLAMADAS_DIA`). Cada llamada tiene el `timeout` de su cliente (por omisión
`llm_fallas.timeout_s()`, 12 s; el PDF pide más) y como mucho un reintento rápido en 429/5xx.
Los tokens de cada llamada real (`usage` de la respuesta) se suman en `costo` para estimar
cuánto se gasta.
"""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import os
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Protocol

from pydantic import BaseModel

from nextbrick_estudio import costo, gasto, llm_fallas
from nextbrick_estudio.costo import Tokens

logger = logging.getLogger("nextbrick.estudio.llm")

Proveedor = Literal["anthropic", "openai"]
Esfuerzo = Literal["low", "medium", "high"]

CLAVES: dict[Proveedor, str] = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY"}
MODELO_ANTHROPIC = "claude-opus-5-5"
# Recomendado por OpenAI como punto de partida (developers.openai.com/api/docs/models, 2026-12).
MODELO_OPENAI = "gpt-6.3-astra"
# Los SDK no reintentan por su cuenta: el único reintento (rápido, 429/5xx) es `llm_fallas`.
MAX_RETRIES = 0


@dataclass(frozen=True)
class Respuesta:
    """`salida` es la instancia del esquema, o None con el `motivo` en palabras simples.
    `tokens`: lo que informó el proveedor en `usage` (None si no hubo respuesta).
    `falla` es el motivo corto (`llm_fallas.Motivo`) cuando el modelo falló de verdad: cuenta
    para el cortacircuito y se muestra como `aviso_modelo`."""

    salida: BaseModel | None
    motivo: str = ""
    tokens: Tokens | None = None
    falla: str | None = None

    @property
    def aviso_modelo(self) -> str | None:
        return self.motivo if self.falla else None


class ClienteLLM(Protocol):
    nombre: Proveedor

    def pedir(self, system: str | None, user: str, schema: type[BaseModel],
              documento_pdf: Path | None = None, *, esfuerzo: Esfuerzo = "low",
              max_tokens: int = 2000) -> Respuesta: ...


def _pdf_base64(documento: Path) -> str:
    return base64.standard_b64encode(documento.read_bytes()).decode("ascii")


SIN_RESPUESTA = Respuesta(None, "el modelo no respondió")


def _falla(nombre: str, exc: Exception) -> Respuesta:
    motivo = llm_fallas.clasificar(exc)
    logger.warning("El modelo (%s) falló (%s: %s); se sigue con el respaldo", nombre, motivo,
                   type(exc).__name__, exc_info=True)
    return Respuesta(None, llm_fallas.aviso(motivo), falla=motivo)


def _sin_formato(tokens: Tokens | None = None) -> Respuesta:
    return Respuesta(None, llm_fallas.aviso("formato"), tokens, falla="formato")


class ClaudeLLM:
    """Anthropic: el mismo `messages.parse` de siempre, con revisión de `stop_reason`."""

    nombre: Proveedor = "anthropic"

    def __init__(self, cliente: Any, modelo: str = MODELO_ANTHROPIC,
                 timeout: float | None = None) -> None:
        self._cliente = cliente
        self.modelo = modelo
        self.timeout = timeout  # presupuesto por llamada; None → `llm_fallas.timeout_s()`

    def pedir(self, system: str | None, user: str, schema: type[BaseModel],
              documento_pdf: Path | None = None, *, esfuerzo: Esfuerzo = "low",
              max_tokens: int = 2000) -> Respuesta:
        try:
            contenido: Any = user
            if documento_pdf is not None:
                documento = {"type": "document", "source": {
                    "type": "base64", "media_type": "application/pdf",
                    "data": _pdf_base64(documento_pdf)}}
                contenido = [documento, {"type": "text", "text": user}]
            extra = {"system": system} if system else {}
            r = llm_fallas.con_reintento(lambda t: self._cliente.messages.parse(
                model=self.modelo, max_tokens=max_tokens, output_config={"effort": esfuerzo},
                messages=[{"role": "user", "content": contenido}], output_format=schema,
                timeout=t, **extra,
            ), presupuesto_s=self.timeout)
        except Exception as e:
            return _falla(self.nombre, e)
        tokens = costo.tokens_anthropic(r)
        if r.stop_reason != "end_turn":
            logger.warning("El modelo terminó con %s; no se usa su respuesta", r.stop_reason)
            return Respuesta(None, f"el modelo terminó con «{r.stop_reason}»", tokens)
        if not isinstance(r.parsed_output, schema):
            return _sin_formato(tokens)
        return Respuesta(r.parsed_output, tokens=tokens)


def _negativa(respuesta: Any) -> str | None:
    """Texto de la negativa si el modelo se negó (un ítem `refusal` en la salida)."""
    for item in getattr(respuesta, "output", None) or ():
        for parte in getattr(item, "content", None) or ():
            if getattr(parte, "type", None) == "refusal":
                return getattr(parte, "refusal", "") or "sin detalle"
    return None


class OpenAILLM:
    """OpenAI: Responses API con salida estructurada (`responses.parse` + `text_format`)."""

    nombre: Proveedor = "openai"

    def __init__(self, cliente: Any, modelo: str = MODELO_OPENAI,
                 timeout: float | None = None) -> None:
        self._cliente = cliente
        self.modelo = modelo
        self.timeout = timeout  # presupuesto por llamada; None → `llm_fallas.timeout_s()`

    def pedir(self, system: str | None, user: str, schema: type[BaseModel],
              documento_pdf: Path | None = None, *, esfuerzo: Esfuerzo = "low",
              max_tokens: int = 2000) -> Respuesta:
        try:
            contenido: list[dict[str, Any]] = []
            if documento_pdf is not None:
                contenido.append({"type": "input_file", "filename": documento_pdf.name,
                                  "file_data": f"data:application/pdf;base64,"
                                               f"{_pdf_base64(documento_pdf)}"})
            contenido.append({"type": "input_text", "text": user})
            mensajes = [{"role": "system", "content": system}] if system else []
            r = llm_fallas.con_reintento(lambda t: self._cliente.responses.parse(
                model=self.modelo, max_output_tokens=max_tokens, reasoning={"effort": esfuerzo},
                input=[*mensajes, {"role": "user", "content": contenido}], text_format=schema,
                timeout=t,
            ), presupuesto_s=self.timeout)
        except Exception as e:
            return _falla(self.nombre, e)
        tokens = costo.tokens_openai(r)
        if getattr(r, "status", None) == "incomplete":
            razon = getattr(getattr(r, "incomplete_details", None), "reason", None) or "incomplete"
            logger.warning("El modelo terminó incompleto (%s); no se usa su respuesta", razon)
            return Respuesta(None, f"el modelo terminó con «{razon}»", tokens)
        negativa = _negativa(r)
        if negativa is not None:
            logger.warning("El modelo se negó: %s", negativa)
            return Respuesta(None, "el modelo terminó con «refusal»", tokens)
        if not isinstance(r.output_parsed, schema):
            return _sin_formato(tokens)
        return Respuesta(r.output_parsed, tokens=tokens)


def proveedor_activo() -> Proveedor | None:
    """Qué proveedor se usaría ahora. Solo mira si las claves existen; nunca las expone."""
    pedido = (os.environ.get("LLM_PROVIDER") or "").strip().lower()
    if pedido in CLAVES:
        return pedido if os.environ.get(CLAVES[pedido]) else None  # type: ignore[return-value]
    if pedido:
        logger.warning("LLM_PROVIDER=%r no es anthropic ni openai; se elige por clave", pedido)
    return next((p for p, clave in CLAVES.items() if os.environ.get(clave)), None)


def crear_cliente(modelo_anthropic: str = MODELO_ANTHROPIC,
                  timeout: float | None = None) -> ClienteLLM | None:
    """El cliente del proveedor activo, o None (sin clave o sin SDK): todo sigue sin modelo.
    `timeout` es el presupuesto de cada llamada; por omisión `llm_fallas.timeout_s()` (12 s)."""
    proveedor = proveedor_activo()
    timeout = timeout if timeout is not None else llm_fallas.timeout_s()
    try:
        if proveedor == "anthropic":
            import anthropic
            return ClaudeLLM(anthropic.Anthropic(timeout=timeout, max_retries=MAX_RETRIES),
                             modelo_anthropic, timeout)
        if proveedor == "openai":
            import openai
            return OpenAILLM(openai.OpenAI(timeout=timeout, max_retries=MAX_RETRIES),
                             os.environ.get("OPENAI_MODEL") or MODELO_OPENAI, timeout)
    except ImportError:
        logger.warning("SDK de %s no instalado; se sigue sin modelo", proveedor)
    return None


SIN_CUPO = Respuesta(None, "se alcanzó el tope diario de llamadas al modelo")

# Quien quiera medir las llamadas reales al modelo (la API, para `/api/salud`): proveedor, ms, ok.
OyenteLlamadas = Callable[[str, float, bool], None]
_oyente: OyenteLlamadas | None = None


def escuchar_llamadas(oyente: OyenteLlamadas | None) -> None:
    global _oyente
    _oyente = oyente


def _avisar(proveedor: str, ms: float, ok: bool) -> None:
    if _oyente is None:
        return
    try:
        _oyente(proveedor, ms, ok)
    except Exception:
        logger.warning("El oyente de llamadas al modelo falló", exc_info=True)


def _clave(cliente: ClienteLLM, system: str | None, user: str, schema: type[BaseModel],
           documento_pdf: Path | None, esfuerzo: Esfuerzo) -> str:
    pdf = hashlib.sha256(documento_pdf.read_bytes()).hexdigest() if documento_pdf else None
    return gasto.clave(cliente.nombre, getattr(cliente, "modelo", ""), schema.__name__,
                       json.dumps(schema.model_json_schema(), sort_keys=True), system, user, pdf,
                       esfuerzo)


def pedir_con_tope(cliente: ClienteLLM, system: str | None, user: str, schema: type[BaseModel],
                   documento_pdf: Path | None = None, *, esfuerzo: Esfuerzo = "low",
                   max_tokens: int = 2000) -> Respuesta:
    """`cliente.pedir`, pero primero la caché, el cortacircuito y el cupo del día. Nunca lanza."""
    try:
        clave = _clave(cliente, system, user, schema, documento_pdf, esfuerzo)
    except OSError:
        logger.warning("No se pudo leer el documento para la clave de caché", exc_info=True)
        return SIN_RESPUESTA
    guardada = gasto.leer_respuesta(clave, schema)
    if guardada is not None:
        return Respuesta(guardada)
    if llm_fallas.cortacircuito.abierto():
        logger.info("Modelo en pausa por fallas seguidas: se usa el respaldo sin llamarlo")
        return Respuesta(None, llm_fallas.aviso("pausa"), falla="pausa")
    if not gasto.reservar_llamada():
        return SIN_CUPO
    inicio = time.perf_counter()
    respuesta = cliente.pedir(system, user, schema, documento_pdf, esfuerzo=esfuerzo,
                              max_tokens=max_tokens)
    _avisar(cliente.nombre, (time.perf_counter() - inicio) * 1000,
            ok=isinstance(respuesta.salida, schema))
    costo.registrar(str(getattr(cliente, "modelo", "") or cliente.nombre), respuesta.tokens)
    if isinstance(respuesta.salida, schema):
        llm_fallas.cortacircuito.exito()
        gasto.guardar_respuesta(clave, respuesta.salida)
    elif respuesta.falla:
        llm_fallas.cortacircuito.falla(respuesta.falla)
    return respuesta


SIN_MODELO = Respuesta(None, "sin modelo configurado")


def pedir_estructurado(system: str | None, user: str, schema: type[BaseModel],
                       documento_pdf: Path | None = None, *, cliente: ClienteLLM | None = None,
                       esfuerzo: Esfuerzo = "low", max_tokens: int = 2000,
                       timeout: float | None = None) -> Respuesta:
    """Como `estructurado`, pero con el motivo: quien llama puede mostrar `aviso_modelo`."""
    cliente = cliente or crear_cliente(timeout=timeout)
    if cliente is None:
        return SIN_MODELO
    respuesta = pedir_con_tope(cliente, system, user, schema, documento_pdf, esfuerzo=esfuerzo,
                               max_tokens=max_tokens)
    if respuesta.salida is not None and not isinstance(respuesta.salida, schema):
        return _sin_formato()
    return respuesta


def estructurado[T: BaseModel](system: str | None, user: str, schema: type[T],
                               documento_pdf: Path | None = None,
                               *, cliente: ClienteLLM | None = None, esfuerzo: Esfuerzo = "low",
                               max_tokens: int = 2000, timeout: float | None = None) -> T | None:
    """Instancia de `schema` respondida por el modelo, o None si no hay modelo o algo falla."""
    salida = pedir_estructurado(system, user, schema, documento_pdf, cliente=cliente,
                                esfuerzo=esfuerzo, max_tokens=max_tokens, timeout=timeout).salida
    return salida if isinstance(salida, schema) else None
