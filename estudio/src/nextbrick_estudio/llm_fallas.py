"""Qué pasa cuando el modelo FALLA (no solo cuando falta la clave): rápido y al respaldo.

  - Cada llamada tiene un presupuesto según el flujo: consulta y resumen `timeout_s()`
    (`LLM_TIMEOUT_S`, 12 s), turno del agente `timeout_agente_s()` (`LLM_TIMEOUT_AGENTE_S`,
    20 s; la corrida completa sigue con su propio tope) y lectura de PDF `timeout_pdf_s()`
    (`LLM_TIMEOUT_PDF_S`, 45 s: es una subida deliberada y un PDF real puede tardar). Los SDK
    van sin reintentos propios: aquí se hace como mucho UN reintento rápido, y solo en 429
    (límite de uso) o 5xx, si queda presupuesto.
  - `clasificar` traduce cualquier excepción del SDK a un motivo corto; `aviso` lo deja en
    palabras para la persona («el modelo no respondió (timeout)»), sin detalles internos.
  - `Cortacircuito`: tras `UMBRAL_FALLAS` fallas seguidas, el modelo queda en pausa
    `PAUSA_S` segundos y todo va directo al respaldo (la demo no espera 12 s en cada clic).
    Es por instancia y en memoria. Al terminar la pausa se prueba de nuevo: un éxito lo
    cierra y una falla lo vuelve a abrir de inmediato.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Literal

logger = logging.getLogger("nextbrick.estudio.llm")

VARIABLE_TIMEOUT = "LLM_TIMEOUT_S"
TIMEOUT_POR_OMISION_S = 12.0
VARIABLE_TIMEOUT_AGENTE = "LLM_TIMEOUT_AGENTE_S"
TIMEOUT_AGENTE_POR_OMISION_S = 20.0
VARIABLE_TIMEOUT_PDF = "LLM_TIMEOUT_PDF_S"
TIMEOUT_PDF_POR_OMISION_S = 45.0
ESPERA_REINTENTO_S = 0.5
MIN_REINTENTO_S = 2.0  # si queda menos presupuesto que esto, no vale la pena reintentar
UMBRAL_FALLAS = 3
PAUSA_S = 120.0
ZONA_HORARIA = "America/Santiago"

Motivo = Literal["timeout", "conexion", "limite", "sin_saldo", "autenticacion", "proveedor",
                 "formato", "pausa", "error"]
REINTENTABLES: frozenset[str] = frozenset({"limite", "proveedor"})

AVISOS: dict[str, str] = {
    "timeout": "el modelo no respondió (timeout)",
    "conexion": "el modelo no respondió (sin conexión)",
    "limite": "el modelo no respondió (límite de uso)",
    "sin_saldo": "el modelo no respondió (sin saldo)",
    "autenticacion": "el modelo no respondió (clave inválida)",
    "proveedor": "el modelo no respondió (error del proveedor)",
    "formato": "el modelo respondió en un formato inesperado",
    "error": "el modelo no respondió",
}


def _segundos(variable: str, por_omision: float) -> float:
    crudo = (os.environ.get(variable) or "").strip()
    if not crudo:
        return por_omision
    try:
        valor = float(crudo)
    except ValueError:
        logger.warning("%s=%r no es un número; se usa %s", variable, crudo, por_omision)
        return por_omision
    return valor if valor > 0 else por_omision


def timeout_s() -> float:
    """Consulta al oferente, resumen de su respuesta y el resto de llamadas cortas."""
    return _segundos(VARIABLE_TIMEOUT, TIMEOUT_POR_OMISION_S)


def timeout_agente_s() -> float:
    """Un turno del agente (la corrida completa tiene su propio tope en `agente`)."""
    return _segundos(VARIABLE_TIMEOUT_AGENTE, TIMEOUT_AGENTE_POR_OMISION_S)


def timeout_pdf_s() -> float:
    """Lectura de un PDF de cotización por el modelo (subida deliberada)."""
    return _segundos(VARIABLE_TIMEOUT_PDF, TIMEOUT_PDF_POR_OMISION_S)


def _texto_error(exc: BaseException) -> str:
    partes = [getattr(exc, "code", None), getattr(exc, "type", None), getattr(exc, "body", None),
              str(exc)]
    return " ".join(str(p) for p in partes if p).lower()


def clasificar(exc: BaseException) -> Motivo:
    """Motivo corto de la falla. Mira la forma del error (sin importar los SDK)."""
    nombre = type(exc).__name__
    if isinstance(exc, TimeoutError) or "Timeout" in nombre:
        return "timeout"
    estado = getattr(exc, "status_code", None)
    if isinstance(estado, int):
        texto = _texto_error(exc)
        if estado == 429:
            sin_saldo = "insufficient_quota" in texto or "credit balance" in texto
            return "sin_saldo" if sin_saldo else "limite"
        if estado in (401, 403):
            return "autenticacion"
        if estado == 402 or (estado == 400 and "credit balance" in texto):
            return "sin_saldo"
        if estado >= 500:
            return "proveedor"
        return "error"
    if isinstance(exc, ConnectionError) or "Connection" in nombre or "Connect" in nombre:
        return "conexion"
    if nombre in ("ValidationError", "JSONDecodeError") or isinstance(exc, ValueError):
        return "formato"
    return "error"


def aviso(motivo: str) -> str:
    """Texto para la persona; `pausa` dice hasta qué hora."""
    if motivo == "pausa":
        hasta = cortacircuito.hasta()
        detalle = f" (hasta {hasta})" if hasta else ""
        return f"el modelo está en pausa tras fallas seguidas{detalle}"
    return AVISOS.get(motivo, AVISOS["error"])


def con_reintento[T](llamar: Callable[[float], T], *, presupuesto_s: float | None = None,
                     reloj: Callable[[], float] = time.monotonic,
                     dormir: Callable[[float], None] = time.sleep) -> T:
    """`llamar(timeout)` con como mucho un reintento rápido en 429/5xx. Relanza la excepción
    original si no corresponde reintentar o si ya no queda presupuesto."""
    presupuesto = presupuesto_s if presupuesto_s is not None else timeout_s()
    inicio = reloj()
    try:
        return llamar(presupuesto)
    except Exception as e:
        motivo = clasificar(e)
        restante = presupuesto - (reloj() - inicio) - ESPERA_REINTENTO_S
        if motivo not in REINTENTABLES or restante < MIN_REINTENTO_S:
            raise
        logger.info("El modelo falló (%s); un reintento con %.1f s", motivo, restante)
    dormir(ESPERA_REINTENTO_S)
    return llamar(restante)


def _hora_local(instante: float) -> str:
    try:
        from zoneinfo import ZoneInfo
        return datetime.fromtimestamp(instante, ZoneInfo(ZONA_HORARIA)).strftime("%H:%M")
    except Exception:  # sin base de zonas horarias: UTC, dicho explícitamente
        return datetime.fromtimestamp(instante, timezone.utc).strftime("%H:%M UTC")


class Cortacircuito:
    """Fallas seguidas → pausa. Seguro entre hilos; el reloj se inyecta en los tests."""

    def __init__(self, umbral: int = UMBRAL_FALLAS, pausa_s: float = PAUSA_S,
                 reloj: Callable[[], float] = time.time) -> None:
        self._umbral = umbral
        self._pausa_s = pausa_s
        self._reloj = reloj
        self._lock = threading.Lock()
        self._fallas = 0
        self._hasta: float | None = None

    def abierto(self) -> bool:
        """True si el modelo está en pausa: quien llama va directo al respaldo."""
        with self._lock:
            return self._hasta is not None and self._reloj() < self._hasta

    def exito(self) -> None:
        with self._lock:
            if self._hasta is not None:
                logger.info("El modelo volvió a responder: se cierra el cortacircuito")
            self._fallas, self._hasta = 0, None

    def falla(self, motivo: str) -> None:
        with self._lock:
            self._fallas += 1
            if self._fallas >= self._umbral:
                self._hasta = self._reloj() + self._pausa_s
                logger.warning("El modelo falló %d veces seguidas (último: %s): pausa hasta %s",
                               self._fallas, motivo, _hora_local(self._hasta))

    def hasta(self) -> str | None:
        """Hora (de Chile, HH:MM) en que termina la pausa, o None si no hay pausa."""
        with self._lock:
            if self._hasta is None or self._reloj() >= self._hasta:
                return None
            return _hora_local(self._hasta)

    def estado(self) -> str:
        """Para `/api/salud`: "ok" o "degradado (hasta HH:MM)" (hora de Chile)."""
        hasta = self.hasta()
        return f"degradado (hasta {hasta})" if hasta else "ok"

    def reiniciar(self) -> None:
        with self._lock:
            self._fallas, self._hasta = 0, None


cortacircuito = Cortacircuito()


def estado_llm() -> dict[str, str]:
    return {"llm_estado": cortacircuito.estado()}
