"""Dónde vive el ciclo de vida de cada licitación: fecha de cierre, estado y oferentes invitados.

Dos tablas nuevas (Postgres) o memoria, igual que el resto del estudio:
  - `estudio_licitacion_ciclo`: una fila por licitación con `{fecha_cierre, estado, sembrada}`
    (en las demo es un *override*: los datos de demo no se tocan);
  - `estudio_invitados`: un invitado por fila (`datos` jsonb), en orden de invitación.

El almacén sigue al repositorio del servicio (`almacen_de`): con `RepositorioPostgres` usa la
misma base; con memoria, una memoria propia por repositorio (cada test parte limpio).
Nunca se registra la DSN.
"""

from __future__ import annotations

import logging
import threading
import weakref
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from types import MappingProxyType
from typing import Any, Protocol

log = logging.getLogger(__name__)

Datos = Mapping[str, Any]

ESQUEMA = (
    """
    CREATE TABLE IF NOT EXISTS estudio_licitacion_ciclo (
        licitacion_id  text        PRIMARY KEY,
        datos          jsonb       NOT NULL,
        actualizado_en timestamptz NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS estudio_invitados (
        licitacion_id  text        NOT NULL,
        invitado_id    text        NOT NULL,
        datos          jsonb       NOT NULL,
        orden          bigserial,
        creado_en      timestamptz NOT NULL DEFAULT now(),
        actualizado_en timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY (licitacion_id, invitado_id)
    )
    """,
)


class AlmacenCiclo(Protocol):
    def ciclo(self, licitacion_id: str) -> Datos | None: ...

    def ciclos(self) -> Mapping[str, Datos]:
        """Todas las filas de ciclo (para el listado, en una sola lectura)."""
        ...

    def guardar_ciclo(self, licitacion_id: str, datos: Datos) -> None: ...

    def sembrar(self, licitacion_id: str, ciclo: Datos,
                invitados: Sequence[tuple[str, Datos]]) -> bool:
        """Crea el ciclo y sus invitados solo si la licitación no tenía ciclo (atómico).
        True si sembró; False si otra instancia ya lo había hecho."""
        ...

    def invitados(self, licitacion_id: str) -> tuple[Datos, ...]: ...

    def conteo_invitados(self) -> Mapping[str, tuple[Datos, ...]]:
        """Los invitados de todas las licitaciones (para el listado)."""
        ...

    def guardar_invitado(self, licitacion_id: str, invitado_id: str, datos: Datos) -> None:
        """Crea o reemplaza (conserva su lugar)."""
        ...

    def borrar_invitado(self, licitacion_id: str, invitado_id: str) -> bool: ...

    def borrar(self, licitacion_id: str) -> None:
        """Borra el ciclo y los invitados de esa licitación (reiniciar o borrar la creada)."""
        ...


class AlmacenCicloMemoria:
    """Cada escritura reemplaza el diccionario (no lo muta)."""

    def __init__(self) -> None:
        self._candado = threading.Lock()
        self._ciclos: dict[str, Datos] = {}
        self._invitados: dict[str, dict[str, Datos]] = {}

    def ciclo(self, licitacion_id: str) -> Datos | None:
        return self._ciclos.get(licitacion_id)

    def ciclos(self) -> Mapping[str, Datos]:
        return dict(self._ciclos)

    def guardar_ciclo(self, licitacion_id: str, datos: Datos) -> None:
        with self._candado:
            self._ciclos = {**self._ciclos, licitacion_id: MappingProxyType(dict(datos))}

    def sembrar(self, licitacion_id: str, ciclo: Datos,
                invitados: Sequence[tuple[str, Datos]]) -> bool:
        with self._candado:
            if licitacion_id in self._ciclos:
                return False
            self._ciclos = {**self._ciclos, licitacion_id: MappingProxyType(dict(ciclo))}
            self._invitados = {**self._invitados, licitacion_id: {
                iid: MappingProxyType(dict(d)) for iid, d in invitados}}
            return True

    def invitados(self, licitacion_id: str) -> tuple[Datos, ...]:
        return tuple(self._invitados.get(licitacion_id, {}).values())

    def conteo_invitados(self) -> Mapping[str, tuple[Datos, ...]]:
        return {k: tuple(v.values()) for k, v in self._invitados.items()}

    def guardar_invitado(self, licitacion_id: str, invitado_id: str, datos: Datos) -> None:
        with self._candado:
            previos = self._invitados.get(licitacion_id, {})
            self._invitados = {**self._invitados, licitacion_id: {
                **previos, invitado_id: MappingProxyType(dict(datos))}}

    def borrar_invitado(self, licitacion_id: str, invitado_id: str) -> bool:
        with self._candado:
            previos = self._invitados.get(licitacion_id, {})
            if invitado_id not in previos:
                return False
            self._invitados = {**self._invitados, licitacion_id: {
                k: v for k, v in previos.items() if k != invitado_id}}
            return True

    def borrar(self, licitacion_id: str) -> None:
        with self._candado:
            self._ciclos = {k: v for k, v in self._ciclos.items() if k != licitacion_id}
            self._invitados = {k: v for k, v in self._invitados.items() if k != licitacion_id}


class AlmacenCicloPostgres:
    """Conexiones del pool de la instancia (`conexiones_pg`), como `repositorio_pg`."""

    def __init__(self, dsn: str) -> None:
        if not dsn:
            raise ValueError("Falta la DSN de Postgres")
        self._dsn = dsn
        self._esquema_listo = False
        self._candado = threading.Lock()

    def __repr__(self) -> str:  # nunca mostrar la DSN
        return "AlmacenCicloPostgres(dsn=***)"

    @contextmanager
    def _conectar(self) -> Iterator[Any]:
        import psycopg

        from nextbrick_estudio.conexiones_pg import pool_de
        from nextbrick_estudio.repositorio_pg import TIEMPO_CONEXION_S, ErrorPersistencia
        pool = pool_de(self._dsn, TIEMPO_CONEXION_S)  # el mismo pool del repositorio
        try:
            conexion = pool.prestar()
        except psycopg.Error as error:
            log.error("No se pudo conectar a Postgres (%s)", type(error).__name__)
            raise ErrorPersistencia("No se pudo conectar a la base de datos") from error
        try:
            yield conexion
        except psycopg.Error as error:
            log.error("Error de Postgres en el ciclo de licitación (%s: %s)",
                      type(error).__name__, getattr(error, "sqlstate", None))
            raise ErrorPersistencia("La base de datos rechazó la operación") from error
        finally:
            pool.devolver(conexion)

    @contextmanager
    def _conexion(self) -> Iterator[Any]:
        if not self._esquema_listo:
            with self._candado:
                if not self._esquema_listo:
                    with self._conectar() as conexion, conexion.transaction():
                        for sentencia in ESQUEMA:
                            conexion.execute(sentencia)
                    self._esquema_listo = True
        with self._conectar() as conexion:
            yield conexion

    @staticmethod
    def _jsonb(datos: Datos) -> Any:
        from psycopg.types.json import Jsonb
        return Jsonb(dict(datos))

    def ciclo(self, licitacion_id: str) -> Datos | None:
        with self._conexion() as c:
            fila = c.execute("SELECT datos FROM estudio_licitacion_ciclo WHERE licitacion_id = %s",
                             (licitacion_id,)).fetchone()
        return MappingProxyType(fila[0]) if fila else None

    def ciclos(self) -> Mapping[str, Datos]:
        with self._conexion() as c:
            filas = c.execute("SELECT licitacion_id, datos FROM estudio_licitacion_ciclo").fetchall()
        return {f[0]: MappingProxyType(f[1]) for f in filas}

    def guardar_ciclo(self, licitacion_id: str, datos: Datos) -> None:
        with self._conexion() as c:
            c.execute("""
                INSERT INTO estudio_licitacion_ciclo (licitacion_id, datos) VALUES (%s, %s)
                ON CONFLICT (licitacion_id)
                DO UPDATE SET datos = EXCLUDED.datos, actualizado_en = now()
                """, (licitacion_id, self._jsonb(datos)))

    def sembrar(self, licitacion_id: str, ciclo: Datos,
                invitados: Sequence[tuple[str, Datos]]) -> bool:
        with self._conexion() as c, c.transaction():
            fila = c.execute("""
                INSERT INTO estudio_licitacion_ciclo (licitacion_id, datos) VALUES (%s, %s)
                ON CONFLICT (licitacion_id) DO NOTHING RETURNING licitacion_id
                """, (licitacion_id, self._jsonb(ciclo))).fetchone()
            if fila is None:
                return False
            for iid, datos in invitados:
                c.execute("""
                    INSERT INTO estudio_invitados (licitacion_id, invitado_id, datos)
                    VALUES (%s, %s, %s) ON CONFLICT (licitacion_id, invitado_id) DO NOTHING
                    """, (licitacion_id, iid, self._jsonb(datos)))
        return True

    def invitados(self, licitacion_id: str) -> tuple[Datos, ...]:
        with self._conexion() as c:
            filas = c.execute("SELECT datos FROM estudio_invitados WHERE licitacion_id = %s "
                              "ORDER BY orden", (licitacion_id,)).fetchall()
        return tuple(MappingProxyType(f[0]) for f in filas)

    def conteo_invitados(self) -> Mapping[str, tuple[Datos, ...]]:
        with self._conexion() as c:
            filas = c.execute("SELECT licitacion_id, datos FROM estudio_invitados "
                              "ORDER BY orden").fetchall()
        agrupados: dict[str, tuple[Datos, ...]] = {}
        for lic, datos in filas:
            agrupados = {**agrupados, lic: (*agrupados.get(lic, ()), MappingProxyType(datos))}
        return agrupados

    def guardar_invitado(self, licitacion_id: str, invitado_id: str, datos: Datos) -> None:
        with self._conexion() as c:
            c.execute("""
                INSERT INTO estudio_invitados (licitacion_id, invitado_id, datos) VALUES (%s, %s, %s)
                ON CONFLICT (licitacion_id, invitado_id)
                DO UPDATE SET datos = EXCLUDED.datos, actualizado_en = now()
                """, (licitacion_id, invitado_id, self._jsonb(datos)))

    def borrar_invitado(self, licitacion_id: str, invitado_id: str) -> bool:
        with self._conexion() as c:
            fila = c.execute("DELETE FROM estudio_invitados WHERE licitacion_id = %s AND "
                             "invitado_id = %s RETURNING invitado_id",
                             (licitacion_id, invitado_id)).fetchone()
        return fila is not None

    def borrar(self, licitacion_id: str) -> None:
        with self._conexion() as c, c.transaction():
            c.execute("DELETE FROM estudio_invitados WHERE licitacion_id = %s", (licitacion_id,))
            c.execute("DELETE FROM estudio_licitacion_ciclo WHERE licitacion_id = %s",
                      (licitacion_id,))


_POR_REPO: "weakref.WeakKeyDictionary[Any, AlmacenCiclo]" = weakref.WeakKeyDictionary()
_CANDADO = threading.Lock()


def almacen_de(repo: Any) -> AlmacenCiclo:
    """El almacén que acompaña a ese repositorio (uno por repositorio, perezoso)."""
    with _CANDADO:
        almacen = _POR_REPO.get(repo)
        if almacen is None:
            dsn = getattr(repo, "_dsn", None) if type(repo).__name__ == "RepositorioPostgres" \
                else None
            almacen = AlmacenCicloPostgres(dsn) if dsn else AlmacenCicloMemoria()
            _POR_REPO[repo] = almacen
        return almacen
