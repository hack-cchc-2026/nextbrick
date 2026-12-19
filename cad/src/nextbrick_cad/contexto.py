"""Contexto geográfico de un lote: calles, edificios vecinos, agua y áreas verdes de OpenStreetMap.

**Solo para dibujar.** Ningún chequeo lo lee: el veredicto es el mismo con contexto o sin él.

Las geometrías vienen en metros del lote (el mismo marco que `Lote.poligono`), listas para la planta,
la vista 3D o una capa `NB-CONTEXTO` del DXF. Se cargan con `Datos.contexto_de(lote_id)` desde
`data/contexto/<lote-id>.json` (los escribe `scripts/descargar_contexto.py`; forma en ESQUEMAS.md).

En los lotes ficticios la ubicación es **ilustrativa** (`ubicacion_ilustrativa`): un lugar real dentro de
su zona, con el frente sobre una calle real, para que el dibujo no flote en el vacío. Todo dibujo con
contexto de un lote así lleva el rótulo `ETIQUETA_ILUSTRATIVA`. Ahí el marco del lote puede estar girado
respecto del norte (`rotacion_grados`): `norte()` da hacia dónde queda el norte verdadero.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from shapely.geometry import box
from shapely.geometry.base import BaseGeometry

ATRIBUCION = "© colaboradores de OpenStreetMap (ODbL)"
ETIQUETA_ILUSTRATIVA = "ubicación ilustrativa: lote ficticio"
ALTURA_PISO_SUPUESTA_M = 3.0


@dataclass(frozen=True)
class CalleCtx:
    geom: BaseGeometry  # LineString / MultiLineString: el eje de la calle
    nombre: str | None
    highway: str
    ancho_m: float
    ancho_supuesto: bool  # OSM no trae `width`: ancho típico de su clase
    osm: str | None = None


@dataclass(frozen=True)
class EdificioCtx:
    geom: BaseGeometry  # Polygon / MultiPolygon
    altura_m: float
    altura_supuesta: bool  # OSM no trae ni `height` ni `building:levels`: 1 piso supuesto
    niveles: int | None = None
    nombre: str | None = None
    osm: str | None = None


@dataclass(frozen=True)
class AreaCtx:
    geom: BaseGeometry
    tipo: str  # "agua" | "verde"
    clase: str | None = None  # agua, playa, costa, river, park, grass, ...
    nombre: str | None = None
    osm: str | None = None


@dataclass(frozen=True)
class Contexto:
    lote_id: str
    calles: tuple[CalleCtx, ...]
    edificios: tuple[EdificioCtx, ...]
    agua: tuple[AreaCtx, ...]
    verde: tuple[AreaCtx, ...]
    ubicacion_ilustrativa: bool
    origen: dict[str, Any]  # {"lon", "lat", "rotacion_grados"} del (0, 0) del lote
    descargado: str | None = None
    fuente: dict[str, Any] = field(default_factory=dict)
    licencia: str = ATRIBUCION
    notas: tuple[str, ...] = ()

    @property
    def rotacion_grados(self) -> float:
        """Giro antihorario del eje x del lote respecto del este (0 en los lotes reales)."""
        return float(self.origen.get("rotacion_grados") or 0.0)

    def norte(self) -> tuple[float, float]:
        """Vector unitario hacia el norte verdadero, en metros del lote."""
        t = math.radians(self.rotacion_grados)
        return (math.sin(t), math.cos(t))

    @property
    def atribucion(self) -> str:
        return ATRIBUCION

    @property
    def etiqueta(self) -> str | None:
        """«ubicación ilustrativa: lote ficticio», o None si el lote es real."""
        return ETIQUETA_ILUSTRATIVA if self.ubicacion_ilustrativa else None

    @property
    def hay_alturas_supuestas(self) -> bool:
        return any(e.altura_supuesta for e in self.edificios)

    def recortar(self, ventana: BaseGeometry | tuple[float, float, float, float]) -> "Contexto":
        """El mismo contexto con cada geometría recortada a `ventana` (una geometría o (x0, y0, x1, y1))."""
        v = box(*ventana) if isinstance(ventana, tuple) else ventana

        def rc(items):
            out = []
            for it in items:
                if not it.geom.intersects(v):
                    continue
                g = it.geom.intersection(v)
                if not g.is_empty:
                    out.append(type(it)(**{**it.__dict__, "geom": g}))
            return tuple(out)

        return Contexto(self.lote_id, rc(self.calles), rc(self.edificios), rc(self.agua), rc(self.verde),
                        self.ubicacion_ilustrativa, dict(self.origen), self.descargado, dict(self.fuente),
                        self.licencia, self.notas)

    def resumen(self) -> dict[str, Any]:
        """Lo que dice el contexto, sin geometrías (para mostrar o para un JSON chico)."""
        return {
            "lote": self.lote_id, "ubicacion_ilustrativa": self.ubicacion_ilustrativa,
            "etiqueta": self.etiqueta, "origen": dict(self.origen), "descargado": self.descargado,
            "atribucion": self.atribucion, "fuente": dict(self.fuente), "notas": list(self.notas),
            "calles": sorted({c.nombre for c in self.calles if c.nombre}),
            "n_calles": len(self.calles), "n_edificios": len(self.edificios),
            "n_edificios_altura_supuesta": sum(1 for e in self.edificios if e.altura_supuesta),
        }
