"""Agregados diarios de métricas en Postgres (`estudio_metricas`), si hay `DATABASE_URL`.

Barato y sin romper nada:
  - el volcado corre en un hilo aparte, a lo más uno a la vez y cada `INTERVALO_S`; suma lo
    pendiente con un UPSERT (n, errores y suma se suman; el máximo se queda con el mayor);
  - si la base falla se avisa en el log y lo pendiente vuelve para el próximo intento;
  - la lectura (para `/api/salud`) devuelve None si falla, y salud usa lo de la instancia.
Conexiones cortas con `prepare_threshold=None` (Neon pooled / PgBouncer). Nunca se registra la DSN.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from collections.abc import Callable

from api.metricas import Agregado, Metricas, Pendientes

logger = logging.getLogger("nextbrick.metricas")

DSN_ENV_VARS = ("DATABASE_URL", "POSTGRES_URL")
INTERVALO_S = 10.0
TIEMPO_CONEXION_S = 3

ESQUEMA = """
CREATE TABLE IF NOT EXISTS estudio_metricas (
    dia            date             NOT NULL,
    ruta           text             NOT NULL,
    n              bigint           NOT NULL DEFAULT 0,
    errores        bigint           NOT NULL DEFAULT 0,
    suma_ms        double precision NOT NULL DEFAULT 0,
    max_ms         double precision NOT NULL DEFAULT 0,
    actualizado_en timestamptz      NOT NULL DEFAULT now(),
    PRIMARY KEY (dia, ruta)
)
"""

UPSERT = """
INSERT INTO estudio_metricas (dia, ruta, n, errores, suma_ms, max_ms)
VALUES (%s, %s, %s, %s, %s, %s)
ON CONFLICT (dia, ruta) DO UPDATE SET
    n = estudio_metricas.n + EXCLUDED.n,
    errores = estudio_metricas.errores + EXCLUDED.errores,
    suma_ms = estudio_metricas.suma_ms + EXCLUDED.suma_ms,
    max_ms = GREATEST(estudio_metricas.max_ms, EXCLUDED.max_ms),
    actualizado_en = now()
"""

LEER_DIA = "SELECT ruta, n, errores, suma_ms, max_ms FROM estudio_metricas WHERE dia = %s"


def dsn_del_entorno() -> str | None:
    for nombre in DSN_ENV_VARS:
        valor = (os.environ.get(nombre) or "").strip()
        if valor:
            return valor
    return None


class AlmacenPostgres:
    def __init__(self, dsn: str) -> None:
        self._dsn = dsn
        self._esquema_listo = False

    def _conectar(self):
        import psycopg
        return psycopg.connect(self._dsn, connect_timeout=TIEMPO_CONEXION_S,
                               prepare_threshold=None)

    def _asegurar_esquema(self, conexion) -> None:
        if not self._esquema_listo:
            conexion.execute(ESQUEMA)
            self._esquema_listo = True

    def guardar(self, pendientes: Pendientes) -> None:
        filas = [(dia, ruta, a.n, a.errores, a.suma_ms, a.max_ms)
                 for (dia, ruta), a in pendientes.items()]
        with self._conectar() as conexion:
            self._asegurar_esquema(conexion)
            with conexion.cursor() as cursor:
                cursor.executemany(UPSERT, filas)

    def leer(self, dia: str) -> dict[str, Agregado]:
        with self._conectar() as conexion:
            self._asegurar_esquema(conexion)
            filas = conexion.execute(LEER_DIA, (dia,)).fetchall()
        return {ruta: Agregado(int(n), int(err), float(suma), float(mx))
                for ruta, n, err, suma, mx in filas}


class Volcador:
    """Sube lo pendiente de `metricas` al almacén sin bloquear el request."""

    def __init__(self, metricas: Metricas, almacen, intervalo_s: float = INTERVALO_S,
                 reloj: Callable[[], float] = time.monotonic, en_hilo: bool = True) -> None:
        self._metricas = metricas
        self._almacen = almacen
        self._intervalo_s = intervalo_s
        self._reloj = reloj
        self._en_hilo = en_hilo
        self._ultimo: float | None = None
        self._ocupado = threading.Lock()

    def quizas_volcar(self) -> None:
        ahora = self._reloj()
        if self._ultimo is not None and ahora - self._ultimo < self._intervalo_s:
            return
        if not self._ocupado.acquire(blocking=False):
            return
        self._ultimo = ahora
        if self._en_hilo:
            threading.Thread(target=self._volcar, daemon=True, name="volcar-metricas").start()
        else:
            self._volcar()

    def _volcar(self) -> None:
        try:
            pendientes = self._metricas.tomar_pendientes()
            if not pendientes:
                return
            try:
                self._almacen.guardar(pendientes)
            except Exception as error:
                logger.warning("No se pudieron guardar las métricas (%s); se reintenta luego",
                               type(error).__name__)
                self._metricas.devolver_pendientes(pendientes)
        finally:
            self._ocupado.release()

    def leer(self, dia: str) -> dict[str, Agregado] | None:
        try:
            return self._almacen.leer(dia)
        except Exception as error:
            logger.warning("No se pudieron leer las métricas (%s); se usa la instancia",
                           type(error).__name__)
            return None
