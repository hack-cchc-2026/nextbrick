"""Contadores de requests y llamadas al modelo, por día (UTC) y por ruta, en memoria de la instancia.

Cada clave es `"<MÉTODO> <plantilla de ruta>"` (p. ej. `GET /api/estudio/licitaciones/{licitacion_id}`)
o `"LLM <proveedor>"`; nunca la URL real. Se guarda n, errores, suma y máximo de la duración, que
basta para la media y el peor caso sin guardar cada muestra.

Cada respuesta 5xx suma además a `"5XX <MÉTODO> <plantilla> <status> <tipo>"` (`tipo`: la clase
de la excepción sin manejar, o `respuesta` si la ruta devolvió el 5xx a propósito), sin mensaje
ni datos del pedido: `/api/salud` lo muestra en `detalle_5xx`.

Además de lo acumulado del día se lleva lo `pendiente` de volcar a la base (ver `metricas_pg`):
así `/api/salud` puede sumar lo ya guardado por todas las instancias más lo que esta aún no subió.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone

PREFIJO_LLM = "LLM "
PREFIJO_5XX = "5XX "
TIPO_RESPUESTA = "respuesta"
MAX_RUTAS_LENTAS = 5
MAX_DETALLE_5XX = 10


def hoy_utc() -> str:
    return datetime.now(timezone.utc).date().isoformat()


@dataclass(frozen=True)
class Agregado:
    n: int = 0
    errores: int = 0
    suma_ms: float = 0.0
    max_ms: float = 0.0

    def con(self, ms: float, error: bool) -> Agregado:
        return Agregado(self.n + 1, self.errores + int(error), self.suma_ms + ms,
                        max(self.max_ms, ms))

    def mas(self, otro: Agregado) -> Agregado:
        return Agregado(self.n + otro.n, self.errores + otro.errores,
                        self.suma_ms + otro.suma_ms, max(self.max_ms, otro.max_ms))

    @property
    def media_ms(self) -> float:
        return self.suma_ms / self.n if self.n else 0.0


Tabla = Mapping[str, Agregado]
# Lo pendiente de volcar va por (día, clave): una instancia puede cruzar la medianoche.
Pendientes = Mapping[tuple[str, str], Agregado]


def sumar(a: Tabla, b: Tabla) -> dict[str, Agregado]:
    return {clave: a.get(clave, Agregado()).mas(b.get(clave, Agregado())) for clave in {*a, *b}}


class Metricas:
    def __init__(self, dia: Callable[[], str] = hoy_utc) -> None:
        self._dia = dia
        self._candado = threading.Lock()
        self._fecha = dia()
        self._hoy: dict[str, Agregado] = {}
        self._pendientes: dict[tuple[str, str], Agregado] = {}

    def registrar(self, clave: str, ms: float, error: bool) -> None:
        dia = self._dia()
        with self._candado:
            if dia != self._fecha:
                self._fecha, self._hoy = dia, {}
            self._hoy = {**self._hoy, clave: self._hoy.get(clave, Agregado()).con(ms, error)}
            llave = (dia, clave)
            self._pendientes = {**self._pendientes,
                                llave: self._pendientes.get(llave, Agregado()).con(ms, error)}

    def hoy(self) -> tuple[str, dict[str, Agregado]]:
        """Lo acumulado hoy por esta instancia."""
        dia = self._dia()
        with self._candado:
            return dia, (dict(self._hoy) if dia == self._fecha else {})

    def pendientes_de(self, dia: str) -> dict[str, Agregado]:
        with self._candado:
            return {clave: agg for (d, clave), agg in self._pendientes.items() if d == dia}

    def tomar_pendientes(self) -> dict[tuple[str, str], Agregado]:
        """Entrega lo pendiente y lo deja vacío (para volcarlo a la base)."""
        with self._candado:
            tomados, self._pendientes = self._pendientes, {}
            return tomados

    def devolver_pendientes(self, devueltos: Pendientes) -> None:
        """Si el volcado falló, lo pendiente vuelve para el próximo intento."""
        with self._candado:
            self._pendientes = {
                llave: self._pendientes.get(llave, Agregado()).mas(devueltos.get(llave, Agregado()))
                for llave in {*self._pendientes, *devueltos}
            }


def clave_5xx(metodo: str, ruta: str, status: int, tipo: str | None) -> str:
    return f"{PREFIJO_5XX}{metodo} {ruta} {status} {tipo or TIPO_RESPUESTA}"


def _redondear(ms: float) -> float:
    return round(ms, 1)


def _detalle_5xx(tabla: Tabla) -> list[dict]:
    """Qué rutas dieron 5xx hoy, con su status y tipo de excepción (más frecuentes primero)."""
    filas = []
    for clave, agg in tabla.items():
        if not clave.startswith(PREFIJO_5XX):
            continue
        partes = clave[len(PREFIJO_5XX):].rsplit(" ", 2)
        if len(partes) != 3 or not partes[1].isdigit():
            continue
        filas.append({"ruta": partes[0], "status": int(partes[1]), "tipo": partes[2],
                      "n": agg.n})
    return sorted(filas, key=lambda f: (-f["n"], f["ruta"]))[:MAX_DETALLE_5XX]


def resumen(dia: str, tabla: Tabla, fuente: str) -> dict:
    """El bloque `metricas_hoy` de `/api/salud`."""
    rutas = {c: a for c, a in tabla.items()
             if not c.startswith(PREFIJO_LLM) and not c.startswith(PREFIJO_5XX)}
    llm = Agregado()
    for clave, agg in tabla.items():
        if clave.startswith(PREFIJO_LLM):
            llm = llm.mas(agg)
    lentas = sorted(rutas.items(), key=lambda par: par[1].media_ms, reverse=True)
    return {
        "dia": dia,
        "fuente": fuente,
        "requests": sum(a.n for a in rutas.values()),
        "errores_5xx": sum(a.errores for a in rutas.values()),
        "rutas_lentas": [
            {"ruta": clave, "n": agg.n, "errores_5xx": agg.errores,
             "media_ms": _redondear(agg.media_ms), "max_ms": _redondear(agg.max_ms)}
            for clave, agg in lentas[:MAX_RUTAS_LENTAS]
        ],
        "detalle_5xx": _detalle_5xx(tabla),
        "llm": {"llamadas": llm.n, "fallidas": llm.errores,
                "media_ms": _redondear(llm.media_ms), "max_ms": _redondear(llm.max_ms)},
    }
