"""`AlmacenCatalogo` sobre Postgres (Neon), con las mismas reglas que `historico_pg`.

Una conexión del pool de la instancia por operación (`conexiones_pg`), sin sentencias preparadas (PgBouncer en modo transacción) y la
tabla `estudio_catalogo_partidas` creada sola con `CREATE TABLE IF NOT EXISTS`. Nunca se
registra la DSN.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Iterable, Iterator
from contextlib import contextmanager

import psycopg
from psycopg.types.json import Jsonb

from nextbrick_estudio.catalogo_almacen import PartidaAdministrada
from nextbrick_estudio.conexiones_pg import pool_de
from nextbrick_estudio.repositorio_pg import TIEMPO_CONEXION_S, ErrorPersistencia

log = logging.getLogger(__name__)

ESQUEMA = """
    CREATE TABLE IF NOT EXISTS estudio_catalogo_partidas (
        codigo         text        PRIMARY KEY,
        orden          bigserial,
        datos          jsonb       NOT NULL,
        creado_en      timestamptz NOT NULL DEFAULT now(),
        actualizado_en timestamptz NOT NULL DEFAULT now()
    )
"""


class AlmacenCatalogoPostgres:
    persistencia = "postgres"

    def __init__(self, dsn: str, tiempo_conexion_s: int = TIEMPO_CONEXION_S) -> None:
        if not dsn:
            raise ValueError("Falta la DSN de Postgres")
        self._dsn = dsn
        self._tiempo_conexion_s = tiempo_conexion_s
        self._esquema_listo = False
        self._candado = threading.Lock()

    def __repr__(self) -> str:  # nunca mostrar la DSN
        return "AlmacenCatalogoPostgres(dsn=***)"

    @contextmanager
    def _conectar(self) -> Iterator[psycopg.Connection]:
        pool = pool_de(self._dsn, self._tiempo_conexion_s)
        try:
            conexion = pool.prestar()
        except psycopg.Error as error:
            log.error("No se pudo conectar a Postgres (%s)", type(error).__name__)
            raise ErrorPersistencia("No se pudo conectar a la base de datos") from error
        try:
            yield conexion
        except psycopg.Error as error:
            log.error("Error de Postgres en el catálogo (%s: %s)", type(error).__name__,
                      getattr(error, "sqlstate", None))
            raise ErrorPersistencia("La base de datos rechazó la operación") from error
        finally:
            pool.devolver(conexion)

    @contextmanager
    def _conexion(self) -> Iterator[psycopg.Connection]:
        if not self._esquema_listo:
            with self._candado, self._conectar() as conexion:
                conexion.execute(ESQUEMA)
            self._esquema_listo = True
        with self._conectar() as conexion:
            yield conexion

    def partidas(self) -> tuple[PartidaAdministrada, ...]:
        with self._conexion() as conexion:
            filas = conexion.execute(
                "SELECT datos FROM estudio_catalogo_partidas ORDER BY orden"
            ).fetchall()
        return tuple(PartidaAdministrada.model_validate(d) for (d,) in filas)

    def guardar(self, partidas: Iterable[PartidaAdministrada]) -> None:
        nuevas = {p.codigo: p for p in partidas}
        with self._conexion() as conexion, conexion.transaction():
            for codigo, partida in nuevas.items():
                conexion.execute(
                    "INSERT INTO estudio_catalogo_partidas (codigo, datos) VALUES (%s, %s) "
                    "ON CONFLICT (codigo) DO UPDATE SET datos = EXCLUDED.datos, "
                    "actualizado_en = now()",
                    (codigo, Jsonb(partida.model_dump(mode="json"))))

    def borrar(self, codigo: str) -> bool:
        with self._conexion() as conexion:
            cursor = conexion.execute(
                "DELETE FROM estudio_catalogo_partidas WHERE codigo = %s", (codigo,))
        return cursor.rowcount > 0
