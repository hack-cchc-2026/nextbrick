"""Límite simple de pedidos por IP, en memoria de cada instancia (ventana deslizante).

No es global entre instancias de Vercel: es una barrera barata contra abusos de una sola
conexión. El tope global de gasto vive en `gasto`.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

from fastapi import Request

MAX_POR_MINUTO = 10
VENTANA_S = 60.0
MAX_IPS = 10_000  # sobre esto se limpian las IPs sin pedidos recientes


def ip_de(request: Request) -> str:
    """Vercel deja la IP real del cliente al inicio de `X-Forwarded-For`."""
    reenviada = request.headers.get("x-forwarded-for", "")
    primera = reenviada.split(",")[0].strip()
    if primera:
        return primera
    return request.client.host if request.client else "desconocida"


class LimitePorIP:
    def __init__(self, maximo: int = MAX_POR_MINUTO, ventana_s: float = VENTANA_S,
                 reloj: Callable[[], float] = time.monotonic) -> None:
        self._maximo = maximo
        self._ventana_s = ventana_s
        self._reloj = reloj
        self._candado = threading.Lock()
        self._pedidos: dict[str, tuple[float, ...]] = {}

    @property
    def maximo(self) -> int:
        return self._maximo

    def permitir(self, ip: str) -> bool:
        """Registra el pedido y dice si entra en la ventana. Los rechazados no cuentan."""
        ahora = self._reloj()
        desde = ahora - self._ventana_s
        with self._candado:
            recientes = tuple(t for t in self._pedidos.get(ip, ()) if t > desde)
            if len(recientes) >= self._maximo:
                self._pedidos = {**self._pedidos, ip: recientes}
                return False
            self._pedidos = {**self._limpios(desde), ip: (*recientes, ahora)}
            return True

    def _limpios(self, desde: float) -> dict[str, tuple[float, ...]]:
        if len(self._pedidos) < MAX_IPS:
            return self._pedidos
        return {ip: ts for ip, ts in self._pedidos.items() if ts and ts[-1] > desde}
