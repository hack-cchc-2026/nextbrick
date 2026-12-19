"""`AlmacenUF` sobre Postgres: tabla `estudio_uf_historica` (fecha -> valor en pesos).

Conexión corta por operación, sin sentencias preparadas (PgBouncer). Nunca se registra la DSN.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Mapping
from datetime import date

import psycopg

from nextbrick_estudio.repositorio_pg import TIEMPO_CONEXION_S

log = logging.getLogger(__name__)

ESQUEMA = """
    CREATE TABLE IF NOT EXISTS estudio_uf_historica (
        fecha      date             PRIMARY KEY,
        valor_clp  double precision NOT NULL CHECK (valor_clp > 0),
        cargado_en timestamptz      NOT NULL DEFAULT now()
    )
"""


class AlmacenUFPostgres:
    def __init__(self, dsn: str, tiempo_conexion_s: int = TIEMPO_CONEXION_S) -> None:
        if not dsn:
            raise ValueError("Falta la DSN de Postgres")
        self._dsn = dsn
        self._tiempo_conexion_s = tiempo_conexion_s
        self._esquema_listo = False
        self._candado = threading.Lock()

    def __repr__(self) -> str:  # nunca mostrar la DSN
        return "AlmacenUFPostgres(dsn=***)"

    def _conectar(self) -> psycopg.Connection:
        conexion = psycopg.connect(self._dsn, connect_timeout=self._tiempo_conexion_s,
                                   autocommit=True, prepare_threshold=None)
        if not self._esquema_listo:
            with self._candado:
                conexion.execute(ESQUEMA)
                self._esquema_listo = True
        return conexion

    def leer(self, fecha: date) -> float | None:
        with self._conectar() as conexion:
            fila = conexion.execute(
                "SELECT valor_clp FROM estudio_uf_historica WHERE fecha = %s", (fecha,)
            ).fetchone()
        return float(fila[0]) if fila else None

    def guardar(self, valores: Mapping[date, float]) -> None:
        with self._conectar() as conexion, conexion.transaction(), conexion.cursor() as cur:
            cur.executemany(
                "INSERT INTO estudio_uf_historica (fecha, valor_clp) VALUES (%s, %s) "
                "ON CONFLICT (fecha) DO NOTHING", list(valores.items()))
