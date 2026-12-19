"""Dónde viven los cambios al catálogo NextBrick que hace la empresa (sin tocar código).

El catálogo base sale de `datos/catalogo.json` y no se modifica. Aquí se guardan solo los
cambios: partidas **agregadas** (código nuevo) y partidas **base** con otro nombre visible.
Detrás de `AlmacenCatalogo`: Postgres (`catalogo_pg`, tabla `estudio_catalogo_partidas`) si hay
`DATABASE_URL`, si no memoria. Es aparte del `Repositorio` de las licitaciones (como el
histórico): `reiniciar` una licitación no lo toca.
"""

from __future__ import annotations

import logging
import os
import threading
from collections.abc import Iterable
from typing import Literal, Protocol

from nextbrick_estudio.modelos import Inmutable

log = logging.getLogger(__name__)

Origen = Literal["base", "agregada"]
VARIABLE_DSN = "DATABASE_URL"


class PartidaAdministrada(Inmutable):
    """Un cambio al catálogo. Con `origen="base"` solo cuenta `nombre` (el nombre visible)."""

    codigo: str
    nombre: str
    unidad: str
    especialidad: str | None = None
    origen: Origen = "agregada"
    autor: str | None = None
    actualizado_en: str = ""


class AlmacenCatalogo(Protocol):
    def partidas(self) -> tuple[PartidaAdministrada, ...]:
        """Todos los cambios, en orden de creación."""
        ...

    def guardar(self, partidas: Iterable[PartidaAdministrada]) -> None:
        """Crea o reemplaza (por código) esas partidas, todas juntas."""
        ...

    def borrar(self, codigo: str) -> bool:
        """Quita el cambio de ese código. False si no existía."""
        ...

    @property
    def persistencia(self) -> str: ...


class AlmacenCatalogoMemoria:
    """En memoria de la instancia. Cada escritura reemplaza el diccionario (no lo muta)."""

    persistencia = "memoria"

    def __init__(self) -> None:
        self._candado = threading.Lock()
        self._partidas: dict[str, PartidaAdministrada] = {}

    def partidas(self) -> tuple[PartidaAdministrada, ...]:
        return tuple(self._partidas.values())

    def guardar(self, partidas: Iterable[PartidaAdministrada]) -> None:
        nuevas = {p.codigo: p for p in partidas}
        with self._candado:  # el reemplazo conserva el lugar, igual que en Postgres
            self._partidas = {**self._partidas, **nuevas}

    def borrar(self, codigo: str) -> bool:
        with self._candado:
            if codigo not in self._partidas:
                return False
            self._partidas = {k: v for k, v in self._partidas.items() if k != codigo}
            return True


def crear_almacen_catalogo(dsn: str | None = None) -> AlmacenCatalogo:
    """Postgres si `dsn` (o `DATABASE_URL`) existe y responde; si no, memoria. Nunca loguea la DSN."""
    dsn = dsn if dsn is not None else os.environ.get(VARIABLE_DSN, "").strip()
    if not dsn:
        log.warning("Sin %s: el catálogo administrado vive en memoria (se pierde al reiniciar)",
                    VARIABLE_DSN)
        return AlmacenCatalogoMemoria()
    try:
        from nextbrick_estudio.catalogo_pg import AlmacenCatalogoPostgres
        from nextbrick_estudio.repositorio_pg import ErrorPersistencia
    except ImportError:
        log.warning("%s está definida pero falta psycopg: el catálogo vive en memoria",
                    VARIABLE_DSN)
        return AlmacenCatalogoMemoria()
    almacen = AlmacenCatalogoPostgres(dsn)
    try:
        almacen.partidas()
    except ErrorPersistencia as error:
        log.warning("Postgres no responde (%s): el catálogo vive en memoria",
                    type(error.__cause__).__name__)
        return AlmacenCatalogoMemoria()
    return almacen
