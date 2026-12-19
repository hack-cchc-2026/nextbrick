"""`AlmacenHistorico` sobre Postgres (Neon), con las mismas reglas que `repositorio_pg`.

Una conexión del pool de la instancia por operación (`conexiones_pg`), sin sentencias
preparadas (PgBouncer en modo transacción) y tablas `estudio_historico_*` creadas solas con `CREATE TABLE IF NOT EXISTS`. Nunca se registra
la DSN.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Iterable, Iterator
from contextlib import contextmanager

import psycopg
from psycopg.types.json import Jsonb

from nextbrick_estudio.conexiones_pg import pool_de
from nextbrick_estudio.historico_almacen import (
    Modo, Modos, PrecioCargado, ProveedorCargado, validar_modo,
)
from nextbrick_estudio.repositorio_pg import TIEMPO_CONEXION_S, ErrorPersistencia

log = logging.getLogger(__name__)

ESQUEMA = (
    """
    CREATE TABLE IF NOT EXISTS estudio_historico_precios (
        clave     text        PRIMARY KEY,
        datos     jsonb       NOT NULL,
        cargado_en timestamptz NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS estudio_historico_proveedores (
        rut        text        PRIMARY KEY,
        datos      jsonb       NOT NULL,
        cargado_en timestamptz NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS estudio_historico_estado (
        clave          text        PRIMARY KEY,
        valor          text        NOT NULL,
        actualizado_en timestamptz NOT NULL DEFAULT now()
    )
    """,
)

_SUBIR_VERSION = """
    INSERT INTO estudio_historico_estado (clave, valor) VALUES ('version', '1')
    ON CONFLICT (clave) DO UPDATE
    SET valor = (estudio_historico_estado.valor::bigint + 1)::text, actualizado_en = now()
"""
_FIJAR = """
    INSERT INTO estudio_historico_estado (clave, valor) VALUES (%s, %s)
    ON CONFLICT (clave) DO UPDATE SET valor = EXCLUDED.valor, actualizado_en = now()
"""


class AlmacenHistoricoPostgres:
    persistencia = "postgres"

    def __init__(self, dsn: str, tiempo_conexion_s: int = TIEMPO_CONEXION_S) -> None:
        if not dsn:
            raise ValueError("Falta la DSN de Postgres")
        self._dsn = dsn
        self._tiempo_conexion_s = tiempo_conexion_s
        self._esquema_listo = False
        self._candado = threading.Lock()

    def __repr__(self) -> str:  # nunca mostrar la DSN
        return "AlmacenHistoricoPostgres(dsn=***)"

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
            log.error("Error de Postgres en el histórico (%s: %s)", type(error).__name__,
                      getattr(error, "sqlstate", None))
            raise ErrorPersistencia("La base de datos rechazó la operación") from error
        finally:
            pool.devolver(conexion)

    @contextmanager
    def _conexion(self) -> Iterator[psycopg.Connection]:
        if not self._esquema_listo:
            with self._candado, self._conectar() as conexion, conexion.transaction():
                for sentencia in ESQUEMA:
                    conexion.execute(sentencia)
            self._esquema_listo = True
        with self._conectar() as conexion:
            yield conexion

    def _estado(self) -> dict[str, str]:
        with self._conexion() as conexion:
            filas = conexion.execute("SELECT clave, valor FROM estudio_historico_estado").fetchall()
        return dict(filas)

    def version(self) -> int:
        return int(self._estado().get("version", "0"))

    def modos(self) -> Modos:
        estado = self._estado()
        return Modos(precios=validar_modo(estado.get("modo_precios", "sumar")),
                     proveedores=validar_modo(estado.get("modo_proveedores", "sumar")))

    def precios(self) -> tuple[PrecioCargado, ...]:
        with self._conexion() as conexion:
            filas = conexion.execute(
                "SELECT datos FROM estudio_historico_precios ORDER BY cargado_en, clave").fetchall()
        return tuple(PrecioCargado.model_validate(d) for (d,) in filas)

    def proveedores(self) -> tuple[ProveedorCargado, ...]:
        with self._conexion() as conexion:
            filas = conexion.execute(
                "SELECT datos FROM estudio_historico_proveedores ORDER BY cargado_en, rut"
            ).fetchall()
        return tuple(ProveedorCargado.model_validate(d) for (d,) in filas)

    def guardar_precios(self, precios: Iterable[PrecioCargado], modo: Modo) -> int:
        validar_modo(modo)
        nuevos = {p.clave: p for p in precios}
        agregados = 0
        with self._conexion() as conexion, conexion.transaction():
            if modo == "reemplazar":
                conexion.execute("DELETE FROM estudio_historico_precios")
            for clave, precio in nuevos.items():
                cursor = conexion.execute(
                    "INSERT INTO estudio_historico_precios (clave, datos) VALUES (%s, %s) "
                    "ON CONFLICT (clave) DO NOTHING",
                    (clave, Jsonb(precio.model_dump(mode="json"))))
                agregados += cursor.rowcount
            conexion.execute(_FIJAR, ("modo_precios", modo))
            conexion.execute(_SUBIR_VERSION)
        return agregados

    def guardar_proveedores(self, proveedores: Iterable[ProveedorCargado], modo: Modo) -> None:
        validar_modo(modo)
        with self._conexion() as conexion, conexion.transaction():
            if modo == "reemplazar":
                conexion.execute("DELETE FROM estudio_historico_proveedores")
            for p in proveedores:
                conexion.execute(
                    "INSERT INTO estudio_historico_proveedores (rut, datos) VALUES (%s, %s) "
                    "ON CONFLICT (rut) DO UPDATE SET datos = EXCLUDED.datos, cargado_en = now()",
                    (p.rut, Jsonb(p.model_dump(mode="json"))))
            conexion.execute(_FIJAR, ("modo_proveedores", modo))
            conexion.execute(_SUBIR_VERSION)

    def borrar(self) -> tuple[int, int]:
        with self._conexion() as conexion, conexion.transaction():
            precios = conexion.execute("DELETE FROM estudio_historico_precios").rowcount
            proveedores = conexion.execute("DELETE FROM estudio_historico_proveedores").rowcount
            conexion.execute(_FIJAR, ("modo_precios", "sumar"))
            conexion.execute(_FIJAR, ("modo_proveedores", "sumar"))
            conexion.execute(_SUBIR_VERSION)
        return precios, proveedores
