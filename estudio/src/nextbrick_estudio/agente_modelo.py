"""Tool calling con el proveedor activo: OpenAI (Responses API) o Anthropic (Messages API).

Cada `Motor` mantiene la conversación de una corrida y expone un solo paso: mandar lo pendiente
(el pedido inicial o los resultados de herramientas) y devolver las llamadas que pidió el modelo.
El loop vive en `agente`; aquí solo se traduce al formato de cada SDK.

  - OpenAI: `responses.create` con function tools `strict`, encadenado por
    `previous_response_id`; cada resultado vuelve como ítem `function_call_output`.
  - Anthropic: `messages.create` con `tools`; el turno del asistente se reenvía tal cual y los
    resultados vuelven como bloques `tool_result` en un mensaje `user`.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from typing import Any, Protocol

from nextbrick_estudio import costo
from nextbrick_estudio.llm import MAX_RETRIES, MODELO_ANTHROPIC, MODELO_OPENAI, proveedor_activo
from nextbrick_estudio.llm_fallas import timeout_s

logger = logging.getLogger("nextbrick.estudio.agente")

MAX_TOKENS_TURNO = 2500


@dataclass(frozen=True)
class Llamada:
    id: str
    nombre: str
    argumentos: dict[str, Any]


@dataclass(frozen=True)
class Turno:
    """Lo que respondió el modelo: texto (si hubo) y las herramientas que pidió."""

    texto: str
    llamadas: tuple[Llamada, ...]


class Motor(Protocol):
    proveedor: str
    modelo: str

    def turno(self, resultados: list[tuple[Llamada, dict[str, Any]]], timeout: float) -> Turno:
        """Primer turno con `resultados` vacío; después, los resultados del turno anterior."""
        ...


def _argumentos(crudo: Any) -> dict[str, Any]:
    if isinstance(crudo, dict):
        return crudo
    try:
        valor = json.loads(crudo or "{}")
    except (TypeError, ValueError):
        return {}
    return valor if isinstance(valor, dict) else {}


def _json(resultado: dict[str, Any]) -> str:
    return json.dumps(resultado, ensure_ascii=False, default=str)


class MotorOpenAI:
    proveedor = "openai"

    def __init__(self, cliente: Any, modelo: str, system: str, pedido: str,
                 herramientas: tuple[dict[str, Any], ...]) -> None:
        self._cliente = cliente
        self.modelo = modelo
        self._system = system
        self._pedido = pedido
        self._tools = [{"type": "function", "name": h["name"], "description": h["description"],
                        "parameters": h["parameters"], "strict": True} for h in herramientas]
        self._anterior: str | None = None

    def turno(self, resultados: list[tuple[Llamada, dict[str, Any]]], timeout: float) -> Turno:
        if self._anterior is None:
            entrada: list[dict[str, Any]] = [{"role": "user", "content": self._pedido}]
        else:
            entrada = [{"type": "function_call_output", "call_id": ll.id, "output": _json(res)}
                       for ll, res in resultados]
        extra = {"previous_response_id": self._anterior} if self._anterior else {}
        r = self._cliente.with_options(timeout=timeout).responses.create(
            model=self.modelo, instructions=self._system, input=entrada, tools=self._tools,
            reasoning={"effort": "low"}, max_output_tokens=MAX_TOKENS_TURNO, **extra)
        costo.registrar(self.modelo, costo.tokens_openai(r))
        self._anterior = r.id
        llamadas = tuple(Llamada(o.call_id, o.name, _argumentos(o.arguments))
                         for o in (r.output or ()) if getattr(o, "type", None) == "function_call")
        return Turno(getattr(r, "output_text", "") or "", llamadas)


class MotorAnthropic:
    proveedor = "anthropic"

    def __init__(self, cliente: Any, modelo: str, system: str, pedido: str,
                 herramientas: tuple[dict[str, Any], ...]) -> None:
        self._cliente = cliente
        self.modelo = modelo
        self._system = system
        self._tools = [{"name": h["name"], "description": h["description"],
                        "input_schema": h["parameters"], "strict": True} for h in herramientas]
        self._mensajes: list[dict[str, Any]] = [{"role": "user", "content": pedido}]

    def turno(self, resultados: list[tuple[Llamada, dict[str, Any]]], timeout: float) -> Turno:
        mensajes = self._mensajes
        if resultados:  # se guardan solo si el modelo responde: un reintento no los duplica
            bloques = [{"type": "tool_result", "tool_use_id": ll.id, "content": _json(res)}
                       for ll, res in resultados]
            mensajes = [*mensajes, {"role": "user", "content": bloques}]
        r = self._cliente.with_options(timeout=timeout).messages.create(
            model=self.modelo, max_tokens=MAX_TOKENS_TURNO, system=self._system,
            tools=self._tools, messages=mensajes)
        costo.registrar(self.modelo, costo.tokens_anthropic(r))
        self._mensajes = [*mensajes, {"role": "assistant", "content": r.content}]
        texto = " ".join(b.text for b in r.content if getattr(b, "type", None) == "text")
        llamadas = tuple(Llamada(b.id, b.name, _argumentos(b.input))
                         for b in r.content if getattr(b, "type", None) == "tool_use")
        return Turno(texto.strip(), llamadas)


def crear_motor(system: str, pedido: str, herramientas: tuple[dict[str, Any], ...],
                modelo_anthropic: str = MODELO_ANTHROPIC) -> Motor | None:
    """Motor del proveedor activo, o None (sin clave o sin SDK): el agente corre el guion."""
    proveedor = proveedor_activo()
    try:
        if proveedor == "openai":
            import openai
            cliente = openai.OpenAI(max_retries=MAX_RETRIES, timeout=timeout_s())
            modelo = os.environ.get("OPENAI_MODEL") or MODELO_OPENAI
            return MotorOpenAI(cliente, modelo, system, pedido, herramientas)
        if proveedor == "anthropic":
            import anthropic
            cliente = anthropic.Anthropic(max_retries=MAX_RETRIES, timeout=timeout_s())
            return MotorAnthropic(cliente, modelo_anthropic, system, pedido, herramientas)
    except ImportError:
        logger.warning("SDK de %s no instalado; el agente corre el guion", proveedor)
    return None
