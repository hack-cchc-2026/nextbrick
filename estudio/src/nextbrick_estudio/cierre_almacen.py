"""Dónde viven los cierres de contrato (paso 11): tabla `estudio_cierres` o memoria.

Va aparte del histórico cargado a mano (`historico_almacen`) a propósito:
- `reiniciar` una licitación (o borrarla, si es creada, o readjudicarla a otro oferente) borra
  su cierre y, con él, todo lo que el cierre sumó a la memoria (precios y contrato en la ficha),
  sin tocar lo que la empresa cargó a mano.
- `DELETE /historico/cargado` borra solo lo cargado a mano: los cierres son la memoria que el
  propio producto generó al cerrar contratos, y se deshacen licitación por licitación con
  `reiniciar` (así un "volver a la demo" del histórico no borra obras ya cerradas).

Cada cierre guarda ya calculado lo que aporta (`precios`, `contrato`), así leerlo no recalcula.
Solo se guarda el RUT de la empresa proveedora: ningún dato de personas (salvo `autor`, un texto
corto como unas iniciales).
"""

from __future__ import annotations

import logging
import os
import threading
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import Any, Protocol

from nextbrick_estudio.historico_almacen import PrecioCargado, ProveedorCargado
from nextbrick_estudio.historico_vigente import fusionar_proveedor
from nextbrick_estudio.modelos import Contrato, FichaProveedor, Inmutable
from nextbrick_estudio.numeros import normalizar_texto
from nextbrick_estudio.proveedores import clave_proveedor

log = logging.getLogger(__name__)

VARIABLE_DSN = "DATABASE_URL"
PREFIJO_ORIGEN = "cierre:"


def origen_de(licitacion_id: str) -> str:
    return f"{PREFIJO_ORIGEN}{licitacion_id}"


class AumentoCierre(Inmutable):
    partida_codigo: str | None = None
    descripcion: str
    monto_clp: float
    motivo: str


class UFCierre(Inmutable):
    valor_clp: float
    fecha: str
    aproximada: bool


class Cierre(Inmutable):
    """Lo que pasó de verdad en la obra, más lo que eso aporta a la memoria de la empresa."""

    licitacion_id: str
    oferente: str
    rut: str
    obra: str
    region: str
    monto_adjudicado_clp: float
    monto_final_clp: float
    aumento_obra_pct: float
    fecha_termino: str
    atraso_dias: int
    aumentos: tuple[AumentoCierre, ...] = ()
    ppc: float | None = None
    nota: str | None = None
    autor: str
    registrado_en: str
    uf: UFCierre
    avisos: tuple[str, ...] = ()
    contrato: Contrato
    precios: tuple[PrecioCargado, ...] = ()
    precios_detalle: tuple[dict[str, Any], ...] = ()
    ficha_antes: dict[str, Any] | None = None

    @property
    def origen(self) -> str:
        return origen_de(self.licitacion_id)

    def proveedor(self) -> ProveedorCargado:
        """El aporte a la ficha: un contrato cerrado (y el PPC de la obra, si vino)."""
        return ProveedorCargado(rut=clave_proveedor(self.rut, self.oferente),
                                nombre=self.oferente, ppc=self.ppc,
                                contratos=(self.contrato,), archivo=self.origen)


class AlmacenCierres(Protocol):
    def version(self) -> str: ...

    def cierres(self) -> tuple[Cierre, ...]: ...

    def cierre(self, licitacion_id: str) -> Cierre | None: ...

    def guardar(self, cierre: Cierre) -> bool:
        """Guarda (o reemplaza) el cierre de su licitación. True si reemplazó uno previo."""
        ...

    def borrar(self, licitacion_id: str) -> bool:
        """Borra el cierre de esa licitación. True si había uno."""
        ...

    @property
    def persistencia(self) -> str: ...


def aportes(cierres: Sequence[Cierre], manuales: Sequence[ProveedorCargado]
            ) -> tuple[tuple[PrecioCargado, ...], tuple[ProveedorCargado, ...]]:
    """(precios de los cierres, fichas cargadas a mano con los contratos cerrados encima)."""
    precios = tuple(p for c in cierres for p in c.precios)
    fichas = {p.rut: p for p in manuales}
    for c in sorted(cierres, key=lambda c: c.registrado_en):
        clave = clave_proveedor(c.rut, c.oferente)
        fichas = {**fichas, clave: fusionar_proveedor(fichas.get(clave), c.proveedor())}
    return precios, tuple(fichas.values())


def ficha_sin_cierre(ficha: FichaProveedor, cierre: Cierre) -> FichaProveedor:
    """La ficha sin lo que le sumó ese cierre (su contrato y, si lo trajo, su PPC).

    Sirve para no mostrar, en la misma licitación que se cerró, un hallazgo que nace solo de
    ese cierre: la memoria del cierre es para las licitaciones que vienen."""
    obra = normalizar_texto(cierre.contrato.obra)
    contratos = tuple(c for c in ficha.contratos if normalizar_texto(c.obra) != obra)
    ppc = ficha.ppc
    if cierre.ppc is not None and ficha.ppc == cierre.ppc:
        ppc = (cierre.ficha_antes or {}).get("ppc")
    return ficha.model_copy(update={"contratos": contratos, "ppc": ppc})


class AlmacenCierresMemoria:
    """En memoria de la instancia. Cada escritura reemplaza el diccionario (no lo muta)."""

    persistencia = "memoria"

    def __init__(self) -> None:
        self._candado = threading.Lock()
        self._version = 0
        self._cierres: dict[str, Cierre] = {}

    def version(self) -> str:
        return str(self._version)

    def cierres(self) -> tuple[Cierre, ...]:
        return tuple(self._cierres.values())

    def cierre(self, licitacion_id: str) -> Cierre | None:
        return self._cierres.get(licitacion_id)

    def guardar(self, cierre: Cierre) -> bool:
        with self._candado:
            habia = cierre.licitacion_id in self._cierres
            self._cierres = {**self._cierres, cierre.licitacion_id: cierre}
            self._version += 1
            return habia

    def borrar(self, licitacion_id: str) -> bool:
        with self._candado:
            if licitacion_id not in self._cierres:
                return False
            self._cierres = {k: v for k, v in self._cierres.items() if k != licitacion_id}
            self._version += 1
            return True


ESQUEMA = """
    CREATE TABLE IF NOT EXISTS estudio_cierres (
        licitacion_id  text        PRIMARY KEY,
        datos          jsonb       NOT NULL,
        actualizado_en timestamptz NOT NULL DEFAULT now()
    )
"""


class AlmacenCierresPostgres:
    """Misma receta que `historico_pg`: conexión corta, sin sentencias preparadas, tabla sola."""

    persistencia = "postgres"

    def __init__(self, dsn: str) -> None:
        if not dsn:
            raise ValueError("Falta la DSN de Postgres")
        self._dsn = dsn
        self._esquema_listo = False
        self._candado = threading.Lock()

    def __repr__(self) -> str:  # nunca mostrar la DSN
        return "AlmacenCierresPostgres(dsn=***)"

    @contextmanager
    def _conexion(self) -> Iterator[object]:
        import psycopg

        from nextbrick_estudio.conexiones_pg import pool_de
        from nextbrick_estudio.repositorio_pg import TIEMPO_CONEXION_S, ErrorPersistencia
        pool = pool_de(self._dsn, TIEMPO_CONEXION_S)
        try:
            conexion = pool.prestar()
        except psycopg.Error as error:
            log.error("No se pudo conectar a Postgres (%s)", type(error).__name__)
            raise ErrorPersistencia("No se pudo conectar a la base de datos") from error
        try:
            if not self._esquema_listo:
                with self._candado:
                    conexion.execute(ESQUEMA)
                self._esquema_listo = True
            yield conexion
        except psycopg.Error as error:
            log.error("Error de Postgres en los cierres (%s: %s)", type(error).__name__,
                      getattr(error, "sqlstate", None))
            raise ErrorPersistencia("La base de datos rechazó la operación") from error
        finally:
            pool.devolver(conexion)

    def version(self) -> str:
        with self._conexion() as c:
            n, ultimo = c.execute(  # type: ignore[attr-defined]
                "SELECT count(*), max(actualizado_en) FROM estudio_cierres").fetchone()
        return f"{n}|{ultimo}"

    def cierres(self) -> tuple[Cierre, ...]:
        with self._conexion() as c:
            filas = c.execute(  # type: ignore[attr-defined]
                "SELECT datos FROM estudio_cierres ORDER BY actualizado_en").fetchall()
        return tuple(Cierre.model_validate(d) for (d,) in filas)

    def cierre(self, licitacion_id: str) -> Cierre | None:
        with self._conexion() as c:
            fila = c.execute(  # type: ignore[attr-defined]
                "SELECT datos FROM estudio_cierres WHERE licitacion_id = %s",
                (licitacion_id,)).fetchone()
        return Cierre.model_validate(fila[0]) if fila else None

    def guardar(self, cierre: Cierre) -> bool:
        from psycopg.types.json import Jsonb
        with self._conexion() as c:
            habia = c.execute(  # type: ignore[attr-defined]
                "SELECT 1 FROM estudio_cierres WHERE licitacion_id = %s",
                (cierre.licitacion_id,)).fetchone() is not None
            c.execute(  # type: ignore[attr-defined]
                "INSERT INTO estudio_cierres (licitacion_id, datos) VALUES (%s, %s) "
                "ON CONFLICT (licitacion_id) DO UPDATE SET datos = EXCLUDED.datos, "
                "actualizado_en = now()",
                (cierre.licitacion_id, Jsonb(cierre.model_dump(mode="json"))))
        return habia

    def borrar(self, licitacion_id: str) -> bool:
        with self._conexion() as c:
            cursor = c.execute(  # type: ignore[attr-defined]
                "DELETE FROM estudio_cierres WHERE licitacion_id = %s", (licitacion_id,))
        return cursor.rowcount > 0


def crear_almacen_cierres(dsn: str | None = None) -> AlmacenCierres:
    """Postgres si `dsn` (o `DATABASE_URL`) existe y responde; si no, memoria. Nunca loguea la DSN."""
    dsn = dsn if dsn is not None else os.environ.get(VARIABLE_DSN, "").strip()
    if not dsn:
        return AlmacenCierresMemoria()
    try:
        import psycopg  # noqa: F401
    except ImportError:
        log.warning("%s está definida pero falta psycopg: los cierres viven en memoria",
                    VARIABLE_DSN)
        return AlmacenCierresMemoria()
    almacen = AlmacenCierresPostgres(dsn)
    try:
        almacen.version()
    except Exception as error:  # noqa: BLE001 - cualquier fallo: memoria
        log.warning("Postgres no responde (%s): los cierres viven en memoria",
                    type(error.__cause__ or error).__name__)
        return AlmacenCierresMemoria()
    return almacen
