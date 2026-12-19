"""UF por fecha: mindicador.cl (un año entero por llamada) con caché en memoria y en Postgres.

`uf_en(fecha)` busca primero en memoria, luego en el almacén persistente (tabla
`estudio_uf_historica`) y solo si no está pide el año completo a mindicador.cl
(`/api/uf/{aaaa}`); si el año falla, intenta el día (`/api/uf/{dd-mm-aaaa}`). Si no hay valor,
devuelve la UF del día marcada como aproximada (igual que `uf.py`). La caché persistente es de
mejor esfuerzo: si Postgres falla se registra y se sigue con memoria.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from typing import Protocol

from nextbrick_estudio import uf as uf_hoy
from nextbrick_estudio.config import ConfigUF, cargar_config
from nextbrick_estudio.modelos import Fuente, ValorUF

logger = logging.getLogger("nextbrick.estudio.uf_historica")

FUENTE_TEXTO = "mindicador.cl (Banco Central de Chile)"
ESPERA_TRAS_FALLO_S = 60.0  # no reintentar un año que acaba de fallar (una fila tras otra)
FACTOR_TIMEOUT_ANIO = 2.0  # la serie anual pesa más que un día


@dataclass(frozen=True)
class UFEnFecha:
    valor: ValorUF
    aproximada: bool


class AlmacenUF(Protocol):
    def leer(self, fecha: date) -> float | None: ...

    def guardar(self, valores: Mapping[date, float]) -> None: ...


class AlmacenUFMemoria:
    def __init__(self) -> None:
        self._valores: dict[date, float] = {}

    def leer(self, fecha: date) -> float | None:
        return self._valores.get(fecha)

    def guardar(self, valores: Mapping[date, float]) -> None:
        self._valores.update(valores)


def _serie(cuerpo: bytes) -> dict[date, float]:
    """`{fecha: valor}` de una respuesta de mindicador; descarta filas inválidas."""
    salida: dict[date, float] = {}
    for fila in json.loads(cuerpo).get("serie") or []:
        try:
            valor = float(fila["valor"])
            dia = date.fromisoformat(str(fila["fecha"])[:10])
        except (KeyError, TypeError, ValueError):
            continue
        if valor > 0:
            salida[dia] = valor
    return salida


class UFPorFecha:
    def __init__(self, config: ConfigUF, almacen: AlmacenUF | None = None,
                 leer: uf_hoy.LectorURL = uf_hoy._leer_url,
                 hoy: uf_hoy.Hoy = uf_hoy.hoy_en_chile,
                 reloj: Callable[[], float] = time.monotonic) -> None:
        self._config = config
        self._almacen = almacen or AlmacenUFMemoria()
        self._leer = leer
        self._hoy = hoy
        self._reloj = reloj
        self._memoria: dict[date, float] = {}
        self._fallos: dict[int, float] = {}
        self._del_dia: tuple[float, ValorUF] | None = None
        self._candado = threading.Lock()

    def uf_en(self, fecha: date) -> UFEnFecha:
        valor = self._buscar(fecha)
        if valor is None:
            return UFEnFecha(self._uf_del_dia(), True)
        url = f"{self._config.url.rstrip('/')}/{fecha.strftime('%d-%m-%Y')}"
        return UFEnFecha(ValorUF(fecha=fecha.isoformat(), valor_clp=valor,
                                 fuente=Fuente(texto=FUENTE_TEXTO, url=url), ficticio=False),
                         False)

    def _uf_del_dia(self) -> ValorUF:
        """La UF del día; si es el respaldo, se recuerda un rato para no reintentar en cada fila."""
        if self._del_dia is not None and self._reloj() - self._del_dia[0] < ESPERA_TRAS_FALLO_S:
            return self._del_dia[1]
        valor = uf_hoy.obtener_uf(self._config, self._leer, self._hoy)
        self._del_dia = (self._reloj(), valor) if valor.ficticio else None
        return valor

    def cargar_anio(self, anio: int) -> int:
        """Pide el año completo de una vez y lo guarda. Devuelve cuántos días trajo."""
        url = f"{self._config.url.rstrip('/')}/{anio}"
        serie = _serie(self._leer(url, self._config.timeout_s * FACTOR_TIMEOUT_ANIO))
        self._recordar(serie)
        return len(serie)

    def _buscar(self, fecha: date) -> float | None:
        if fecha in self._memoria:
            return self._memoria[fecha]
        persistido = self._leer_almacen(fecha)
        if persistido is not None:
            self._memoria[fecha] = persistido
            return persistido
        with self._candado:
            if fecha in self._memoria:  # otro hilo lo trajo mientras esperábamos
                return self._memoria[fecha]
            if self._anio_en_pausa(fecha.year):
                return None
            self._traer(fecha)
        return self._memoria.get(fecha)

    def _traer(self, fecha: date) -> None:
        try:
            self.cargar_anio(fecha.year)
        except Exception as e:  # noqa: BLE001 - red, SSL, JSON: se intenta el día
            logger.warning("UF %d: falló el año completo (%s: %s)", fecha.year,
                           type(e).__name__, e)
        if fecha in self._memoria:
            return
        url = f"{self._config.url.rstrip('/')}/{fecha.strftime('%d-%m-%Y')}"
        try:
            serie = _serie(self._leer(url, self._config.timeout_s))
            self._recordar({d: v for d, v in serie.items() if d == fecha})
        except Exception as e:  # noqa: BLE001
            logger.warning("UF %s: falló el día (%s: %s)", fecha, type(e).__name__, e)
        if fecha not in self._memoria:
            self._fallos[fecha.year] = self._reloj()

    def _anio_en_pausa(self, anio: int) -> bool:
        ultimo = self._fallos.get(anio)
        return ultimo is not None and self._reloj() - ultimo < ESPERA_TRAS_FALLO_S

    def _recordar(self, valores: Mapping[date, float]) -> None:
        if not valores:
            return
        self._memoria.update(valores)
        try:
            self._almacen.guardar(valores)
        except Exception as e:  # noqa: BLE001 - la caché persistente es de mejor esfuerzo
            logger.warning("UF: no se pudo guardar en el almacén (%s)", type(e).__name__)

    def _leer_almacen(self, fecha: date) -> float | None:
        try:
            return self._almacen.leer(fecha)
        except Exception as e:  # noqa: BLE001
            logger.warning("UF: no se pudo leer el almacén (%s)", type(e).__name__)
            return None


def crear_almacen_uf(dsn: str | None = None) -> AlmacenUF:
    """Postgres si hay `DATABASE_URL`; si no, memoria."""
    dsn = dsn if dsn is not None else os.environ.get("DATABASE_URL", "").strip()
    if not dsn:
        return AlmacenUFMemoria()
    from nextbrick_estudio.uf_historica_pg import AlmacenUFPostgres
    return AlmacenUFPostgres(dsn)


@lru_cache(maxsize=1)
def uf_por_fecha_por_defecto() -> UFPorFecha:
    return UFPorFecha(cargar_config().uf, crear_almacen_uf())
