"""Bandeja de correos con cotizaciones: Postgres (`estudio_ingesta_correos`) o memoria.

Cada correo recibido queda como un registro `{id, recibido_en, remitente, asunto, estado,
motivo, licitacion_id, oferente, adjuntos, resultado, ...}`. No se guarda el cuerpo del
correo. Los adjuntos (en base64) solo se guardan mientras el correo espera que una persona lo
asigne (`sin_licitacion` o `error`); al procesarse se borran y queda solo su resumen.

Es aparte del `Repositorio` a propósito: `reiniciar` una licitación no borra la bandeja.
"""

from __future__ import annotations

import copy
import logging
import os
import threading
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from typing import Any, Protocol

log = logging.getLogger(__name__)

VARIABLE_DSN = "DATABASE_URL"
MAX_LISTADO = 100

Json = dict[str, Any]


class Bandeja(Protocol):
    def guardar(self, correo: Mapping[str, Any], adjuntos: list[Json] | None) -> None:
        """Crea o reemplaza el correo. `adjuntos` None borra los pendientes guardados."""
        ...

    def obtener(self, correo_id: str) -> Json | None: ...

    def adjuntos_pendientes(self, correo_id: str) -> list[Json]: ...

    def por_mensaje(self, id_mensaje: str) -> Json | None:
        """El correo con ese Message-ID (los proveedores reintentan el webhook). Si hay varios
        (uno archivado por «Limpiar demo» y el reenvío), el no archivado más nuevo."""
        ...

    def listar(self, limite: int = MAX_LISTADO) -> list[Json]:
        """Más nuevos primero."""
        ...


class BandejaMemoria:
    persistencia = "memoria"

    def __init__(self) -> None:
        self._candado = threading.Lock()
        self._correos: dict[str, Json] = {}
        self._adjuntos: dict[str, list[Json]] = {}

    def guardar(self, correo: Mapping[str, Any], adjuntos: list[Json] | None) -> None:
        with self._candado:
            self._correos[correo["id"]] = copy.deepcopy(dict(correo))
            if adjuntos:
                self._adjuntos[correo["id"]] = copy.deepcopy(adjuntos)
            else:
                self._adjuntos.pop(correo["id"], None)

    def obtener(self, correo_id: str) -> Json | None:
        with self._candado:
            correo = self._correos.get(correo_id)
            return copy.deepcopy(correo) if correo else None

    def adjuntos_pendientes(self, correo_id: str) -> list[Json]:
        with self._candado:
            return copy.deepcopy(self._adjuntos.get(correo_id, []))

    def por_mensaje(self, id_mensaje: str) -> Json | None:
        with self._candado:
            iguales = [c for c in self._correos.values() if c.get("id_mensaje") == id_mensaje]
        nuevos_primero = sorted(iguales, key=lambda c: c["recibido_en"], reverse=True)
        elegido = next((c for c in nuevos_primero if not c.get("archivado")),
                       nuevos_primero[0] if nuevos_primero else None)
        return copy.deepcopy(elegido) if elegido else None

    def listar(self, limite: int = MAX_LISTADO) -> list[Json]:
        with self._candado:
            ordenados = sorted(self._correos.values(), key=lambda c: c["recibido_en"],
                               reverse=True)
            return copy.deepcopy(ordenados[:limite])


_ESQUEMA = """
    CREATE TABLE IF NOT EXISTS estudio_ingesta_correos (
        id          text        PRIMARY KEY,
        id_mensaje  text,
        recibido_en timestamptz NOT NULL DEFAULT now(),
        datos       jsonb       NOT NULL,
        adjuntos    jsonb
    )
"""
_INDICE = """
    CREATE INDEX IF NOT EXISTS estudio_ingesta_correos_mensaje
    ON estudio_ingesta_correos (id_mensaje)
"""


class BandejaPostgres:
    """Mismas reglas que `historico_pg`: conexión corta, sin sentencias preparadas, tabla
    creada sola. Nunca se registra la DSN."""

    persistencia = "postgres"

    def __init__(self, dsn: str) -> None:
        if not dsn:
            raise ValueError("Falta la DSN de Postgres")
        self._dsn = dsn
        self._esquema_listo = False
        self._candado = threading.Lock()

    def __repr__(self) -> str:  # nunca mostrar la DSN
        return "BandejaPostgres(dsn=***)"

    @contextmanager
    def _conectar(self) -> Iterator[Any]:
        import psycopg

        from nextbrick_estudio.conexiones_pg import pool_de
        from nextbrick_estudio.repositorio_pg import (
            TIEMPO_CONEXION_S,
            ErrorPersistencia,
        )
        pool = pool_de(self._dsn, TIEMPO_CONEXION_S)
        try:
            conexion = pool.prestar()
        except psycopg.Error as error:
            log.error("No se pudo conectar a Postgres (%s)", type(error).__name__)
            raise ErrorPersistencia("No se pudo conectar a la base de datos") from error
        try:
            if not self._esquema_listo:
                with self._candado:
                    conexion.execute(_ESQUEMA)
                    conexion.execute(_INDICE)
                self._esquema_listo = True
            yield conexion
        except psycopg.Error as error:
            log.error("Error de Postgres en la bandeja (%s: %s)", type(error).__name__,
                      getattr(error, "sqlstate", None))
            raise ErrorPersistencia("La base de datos rechazó la operación") from error
        finally:
            pool.devolver(conexion)

    def verificar(self) -> None:
        with self._conectar() as conexion:
            conexion.execute("SELECT 1")

    def guardar(self, correo: Mapping[str, Any], adjuntos: list[Json] | None) -> None:
        from psycopg.types.json import Jsonb
        with self._conectar() as conexion:
            conexion.execute(
                "INSERT INTO estudio_ingesta_correos (id, id_mensaje, recibido_en, datos, adjuntos)"
                " VALUES (%s, %s, %s, %s, %s) ON CONFLICT (id) DO UPDATE SET"
                " datos = EXCLUDED.datos, adjuntos = EXCLUDED.adjuntos",
                (correo["id"], correo.get("id_mensaje"), correo["recibido_en"],
                 Jsonb(dict(correo)), Jsonb(adjuntos) if adjuntos else None))

    def obtener(self, correo_id: str) -> Json | None:
        with self._conectar() as conexion:
            fila = conexion.execute("SELECT datos FROM estudio_ingesta_correos WHERE id = %s",
                                    (correo_id,)).fetchone()
        return dict(fila[0]) if fila else None

    def adjuntos_pendientes(self, correo_id: str) -> list[Json]:
        with self._conectar() as conexion:
            fila = conexion.execute("SELECT adjuntos FROM estudio_ingesta_correos WHERE id = %s",
                                    (correo_id,)).fetchone()
        return list(fila[0]) if fila and fila[0] else []

    def por_mensaje(self, id_mensaje: str) -> Json | None:
        with self._conectar() as conexion:
            fila = conexion.execute(
                "SELECT datos FROM estudio_ingesta_correos WHERE id_mensaje = %s ORDER BY"
                " COALESCE((datos->>'archivado')::boolean, false), recibido_en DESC LIMIT 1",
                (id_mensaje,)).fetchone()
        return dict(fila[0]) if fila else None

    def listar(self, limite: int = MAX_LISTADO) -> list[Json]:
        with self._conectar() as conexion:
            filas = conexion.execute(
                "SELECT datos FROM estudio_ingesta_correos ORDER BY recibido_en DESC LIMIT %s",
                (limite,)).fetchall()
        return [dict(d) for (d,) in filas]


def crear_bandeja(dsn: str | None = None) -> Bandeja:
    """Postgres si `dsn` (o `DATABASE_URL`) existe y responde; si no, memoria."""
    dsn = dsn if dsn is not None else os.environ.get(VARIABLE_DSN, "").strip()
    if not dsn:
        log.warning("Sin %s: la bandeja de correos vive en memoria", VARIABLE_DSN)
        return BandejaMemoria()
    try:
        from nextbrick_estudio.repositorio_pg import ErrorPersistencia
    except ImportError:
        log.warning("%s está definida pero falta psycopg: la bandeja vive en memoria",
                    VARIABLE_DSN)
        return BandejaMemoria()
    bandeja = BandejaPostgres(dsn)
    try:
        bandeja.verificar()
    except ErrorPersistencia as error:
        log.warning("Postgres no responde (%s): la bandeja vive en memoria",
                    type(error.__cause__).__name__)
        return BandejaMemoria()
    return bandeja
