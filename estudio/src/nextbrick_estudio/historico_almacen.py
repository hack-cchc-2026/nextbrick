"""Dónde vive el histórico que carga la empresa (precios pagados y fichas de proveedores).

Detrás de `AlmacenHistorico`: Postgres (`historico_pg`) si hay `DATABASE_URL`, si no memoria.
Es aparte del `Repositorio` de las licitaciones a propósito: `reiniciar` una licitación no lo
toca; solo `borrar()` (DELETE /historico/cargado) lo quita.

Cada escritura sube `version`, así el servicio sabe cuándo recalcular sin releer las filas.
Solo se guarda el RUT de la empresa proveedora (y su razón social): ningún dato de personas.
"""

from __future__ import annotations

import hashlib
import logging
import os
import threading
from collections.abc import Iterable
from typing import Literal, Protocol, get_args

from nextbrick_estudio.modelos import Contrato, Inmutable

log = logging.getLogger(__name__)

Modo = Literal["sumar", "reemplazar"]
MODOS: tuple[str, ...] = get_args(Modo)
VARIABLE_DSN = "DATABASE_URL"


class PrecioCargado(Inmutable):
    """Un precio pagado que subió la empresa, ya llevado a código NextBrick y a UF."""

    codigo: str
    region: str
    fecha: str
    precio_uf: float
    unidad: str
    obra: str
    rut_proveedor: str | None = None
    uf_aproximada: bool = False
    archivo: str = ""

    @property
    def clave(self) -> str:
        """El mismo contrato subido dos veces no cuenta doble en la mediana."""
        base = "|".join((self.codigo, self.region, self.fecha, f"{self.precio_uf:.6f}",
                         self.obra, self.rut_proveedor or ""))
        return hashlib.sha256(base.encode()).hexdigest()[:32]


class ProveedorCargado(Inmutable):
    """Ficha de un proveedor según la empresa: contratos cerrados y PPC (Last Planner)."""

    rut: str
    nombre: str | None = None
    ppc: float | None = None
    semanas: int | None = None
    contratos: tuple[Contrato, ...] = ()
    archivo: str = ""


class Modos(Inmutable):
    precios: Modo = "sumar"
    proveedores: Modo = "sumar"


class AlmacenHistorico(Protocol):
    def version(self) -> int: ...

    def modos(self) -> Modos: ...

    def precios(self) -> tuple[PrecioCargado, ...]: ...

    def proveedores(self) -> tuple[ProveedorCargado, ...]: ...

    def guardar_precios(self, precios: Iterable[PrecioCargado], modo: Modo) -> int:
        """`sumar` agrega (sin duplicar por `clave`); `reemplazar` deja solo estos.
        Devuelve cuántos precios nuevos quedaron guardados."""
        ...

    def guardar_proveedores(self, proveedores: Iterable[ProveedorCargado], modo: Modo) -> None:
        """`sumar` reemplaza la ficha cargada de esos RUT (ya fusionada por quien llama);
        `reemplazar` deja solo estas."""
        ...

    def borrar(self) -> tuple[int, int]:
        """Borra todo lo cargado y vuelve los modos a `sumar`. Devuelve (precios, proveedores)."""
        ...

    @property
    def persistencia(self) -> str: ...


def validar_modo(modo: str) -> Modo:
    if modo not in MODOS:
        raise ValueError(f"Modo inválido: {modo!r}. Usa sumar o reemplazar.")
    return modo  # type: ignore[return-value]


class AlmacenHistoricoMemoria:
    """En memoria de la instancia. Cada escritura reemplaza los contenedores (no los muta)."""

    persistencia = "memoria"

    def __init__(self) -> None:
        self._candado = threading.Lock()
        self._version = 0
        self._modos = Modos()
        self._precios: dict[str, PrecioCargado] = {}
        self._proveedores: dict[str, ProveedorCargado] = {}

    def version(self) -> int:
        return self._version

    def modos(self) -> Modos:
        return self._modos

    def precios(self) -> tuple[PrecioCargado, ...]:
        return tuple(self._precios.values())

    def proveedores(self) -> tuple[ProveedorCargado, ...]:
        return tuple(self._proveedores.values())

    def guardar_precios(self, precios: Iterable[PrecioCargado], modo: Modo) -> int:
        nuevos = {p.clave: p for p in precios}
        with self._candado:
            previos = {} if modo == "reemplazar" else self._precios
            agregados = sum(1 for c in nuevos if c not in previos)
            self._precios = {**previos, **{c: p for c, p in nuevos.items() if c not in previos}}
            self._modos = self._modos.model_copy(update={"precios": modo})
            self._version += 1
            return agregados

    def guardar_proveedores(self, proveedores: Iterable[ProveedorCargado], modo: Modo) -> None:
        nuevos = {p.rut: p for p in proveedores}
        with self._candado:
            previos = {} if modo == "reemplazar" else self._proveedores
            self._proveedores = {**previos, **nuevos}
            self._modos = self._modos.model_copy(update={"proveedores": modo})
            self._version += 1

    def borrar(self) -> tuple[int, int]:
        with self._candado:
            borrados = (len(self._precios), len(self._proveedores))
            self._precios, self._proveedores, self._modos = {}, {}, Modos()
            self._version += 1
            return borrados


def crear_almacen_historico(dsn: str | None = None) -> AlmacenHistorico:
    """Postgres si `dsn` (o `DATABASE_URL`) existe y responde; si no, memoria. Nunca loguea la DSN."""
    dsn = dsn if dsn is not None else os.environ.get(VARIABLE_DSN, "").strip()
    if not dsn:
        log.warning("Sin %s: el histórico cargado vive en memoria (se pierde al reiniciar)",
                    VARIABLE_DSN)
        return AlmacenHistoricoMemoria()
    try:
        from nextbrick_estudio.historico_pg import AlmacenHistoricoPostgres
        from nextbrick_estudio.repositorio_pg import ErrorPersistencia
    except ImportError:
        log.warning("%s está definida pero falta psycopg: el histórico vive en memoria",
                    VARIABLE_DSN)
        return AlmacenHistoricoMemoria()
    almacen = AlmacenHistoricoPostgres(dsn)
    try:
        almacen.version()
    except ErrorPersistencia as error:
        log.warning("Postgres no responde (%s): el histórico vive en memoria",
                    type(error.__cause__).__name__)
        return AlmacenHistoricoMemoria()
    return almacen
