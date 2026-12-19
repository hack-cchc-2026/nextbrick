"""Conexiones a Postgres reutilizadas dentro de la instancia (pool chico, sin dependencias).

Abrir una conexión a Neon (TLS + autenticación) cuesta varias idas y vueltas; una consulta,
una. Antes cada operación del repositorio abría y cerraba la suya (4 a 20 por request). Ahora
se presta una conexión ya abierta y se devuelve al terminar.

Reglas para no cambiar el comportamiento:
- Mismas opciones que antes: `autocommit=True`, sin sentencias preparadas (PgBouncer en modo
  transacción) y el mismo `connect_timeout`. Cada operación sigue viendo lo último de la base:
  no se guarda ningún dato, solo el socket.
- Solo vuelve al pool una conexión sana y sin transacción abierta; las demás se cierran.
- Si una conexión estuvo quieta más de `PING_TRAS_S` (p. ej. la instancia serverless estuvo
  congelada), se prueba con `SELECT 1` antes de prestarla; si falla, se abre otra. Pasado
  `MAX_INACTIVA_S` se cierra sin probar.
- `NEXTBRICK_PG_REUTILIZAR=0` vuelve al modo anterior (una conexión por operación).
Nunca se registra la DSN.
"""

from __future__ import annotations

import os
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

import psycopg
from psycopg.pq import TransactionStatus

MAX_INACTIVAS = 4
PING_TRAS_S = 2.0
MAX_INACTIVA_S = 240.0
VARIABLE_REUTILIZAR = "NEXTBRICK_PG_REUTILIZAR"


@dataclass(frozen=True)
class _Inactiva:
    conexion: psycopg.Connection
    desde: float


def _abrir(dsn: str, tiempo_conexion_s: int) -> psycopg.Connection:
    return psycopg.connect(dsn, connect_timeout=tiempo_conexion_s, autocommit=True,
                           prepare_threshold=None)


def _reutilizar_por_entorno() -> bool:
    return os.environ.get(VARIABLE_REUTILIZAR, "1").strip().lower() not in {"0", "false", "no"}


def _cerrar(conexion: psycopg.Connection) -> None:
    try:
        conexion.close()
    except Exception:  # noqa: BLE001 - cerrar nunca debe tapar el error original
        pass


def _sana(conexion: psycopg.Connection) -> bool:
    return (not conexion.closed and not conexion.broken
            and conexion.info.transaction_status == TransactionStatus.IDLE)


class Pool:
    """Conexiones inactivas de una DSN. Seguro entre hilos (FastAPI corre las rutas en hilos)."""

    def __init__(self, dsn: str, tiempo_conexion_s: int, max_inactivas: int = MAX_INACTIVAS,
                 reloj: Callable[[], float] = time.monotonic,
                 abrir: Callable[[str, int], psycopg.Connection] = _abrir) -> None:
        self._dsn = dsn
        self._tiempo_conexion_s = tiempo_conexion_s
        self._max_inactivas = max_inactivas
        self._reloj = reloj
        self._abrir = abrir
        self._candado = threading.Lock()
        self._inactivas: tuple[_Inactiva, ...] = ()

    def __repr__(self) -> str:  # nunca mostrar la DSN
        return f"Pool(dsn=***, inactivas={len(self._inactivas)})"

    def _sacar(self) -> _Inactiva | None:
        with self._candado:
            if not self._inactivas:
                return None
            *resto, ultima = self._inactivas  # la más reciente: la que menos riesgo tiene
            self._inactivas = tuple(resto)
            return ultima

    def _utilizable(self, inactiva: _Inactiva) -> bool:
        quieta = self._reloj() - inactiva.desde
        if quieta > MAX_INACTIVA_S or not _sana(inactiva.conexion):
            return False
        if quieta <= PING_TRAS_S:
            return True
        try:
            inactiva.conexion.execute("SELECT 1")
        except psycopg.Error:
            return False
        return _sana(inactiva.conexion)

    def prestar(self) -> psycopg.Connection:
        """Una conexión abierta (reutilizada si hay una sana). Lanza `psycopg.Error`."""
        while (inactiva := self._sacar()) is not None:
            if self._utilizable(inactiva):
                return inactiva.conexion
            _cerrar(inactiva.conexion)
        return self._abrir(self._dsn, self._tiempo_conexion_s)

    def devolver(self, conexion: psycopg.Connection) -> None:
        """La guarda para el próximo uso si está sana y hay cupo; si no, la cierra. Si se cortó
        (`broken`), las demás inactivas probablemente también: se cierran todas."""
        if conexion.broken:
            _cerrar(conexion)
            self.vaciar()
            return
        if self._max_inactivas > 0 and _reutilizar_por_entorno() and _sana(conexion):
            with self._candado:
                if len(self._inactivas) < self._max_inactivas:
                    self._inactivas = (*self._inactivas, _Inactiva(conexion, self._reloj()))
                    return
        _cerrar(conexion)

    def vaciar(self) -> None:
        with self._candado:
            inactivas, self._inactivas = self._inactivas, ()
        for inactiva in inactivas:
            _cerrar(inactiva.conexion)


_pools: dict[tuple[str, int], Pool] = {}
_candado_pools = threading.Lock()


def pool_de(dsn: str, tiempo_conexion_s: int) -> Pool:
    """El pool compartido de la instancia para esa DSN (repositorio, histórico y bandeja)."""
    clave = (dsn, tiempo_conexion_s)
    with _candado_pools:
        pool = _pools.get(clave)
        if pool is None:
            pool = Pool(dsn, tiempo_conexion_s)
            _pools[clave] = pool
        return pool


def vaciar_todos() -> None:
    """Cierra las conexiones inactivas de todos los pools (tests, cierre ordenado)."""
    with _candado_pools:
        pools = tuple(_pools.values())
    for pool in pools:
        pool.vaciar()
