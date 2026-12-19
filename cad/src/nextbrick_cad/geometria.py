"""Geometría pura (shapely): marco del frente, franjas y traslaciones factibles.

Marco del frente: origen en el primer vértice de la arista de frente, eje x a lo largo de esa
arista y eje y hacia el interior del lote. En ese marco la calle queda en y < 0 y la
«profundidad» desde la línea oficial es simplemente la coordenada y.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Iterable

from shapely import affinity, union_all
from shapely.errors import GEOSException
from shapely.geometry import (
    GeometryCollection, LineString, MultiLineString, MultiPoint, MultiPolygon, Point, Polygon, box, mapping,
)
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from .modelos import Punto

EPS = 1e-7  # holgura numérica al buscar posiciones (m)
TOL = 1e-5  # tolerancia al comparar con un límite (m): 0,01 mm


def poligono(pts: Iterable[Punto]) -> Polygon:
    p = Polygon(list(pts))
    if not p.is_valid:
        p = p.buffer(0)
    return p


def coords(geom: Polygon, dec: int = 6) -> list[list[float]]:
    """Polígono como lista de [x, y] sin repetir el primer punto (convención de ESQUEMAS.md)."""
    pts = list(geom.exterior.coords)[:-1]
    return [[round(x, dec) + 0.0, round(y, dec) + 0.0] for x, y in pts]


def a_geojson(geom: BaseGeometry | None, dec: int = 4) -> dict[str, Any] | None:
    """Geometría como GeoJSON en metros locales, sin piezas degeneradas. None si está vacía."""
    if geom is None or geom.is_empty:
        return None
    geom = limpiar(geom)
    if geom.is_empty:
        return None

    def redondear(o):
        if isinstance(o, (list, tuple)):
            if o and isinstance(o[0], (int, float)):
                return [round(float(v), dec) + 0.0 for v in o]
            return [redondear(v) for v in o]
        return o

    m = mapping(geom)
    return {"type": m["type"], "coordinates": redondear(m["coordinates"])}


def limpiar(geom: BaseGeometry, area_min: float = 1e-4) -> BaseGeometry:
    """Deja solo polígonos con área (o líneas si no hay polígonos)."""
    if geom.is_empty:
        return geom
    pols = [g for g in partes(geom) if isinstance(g, Polygon) and g.area > area_min]
    if pols:
        return pols[0] if len(pols) == 1 else MultiPolygon(pols)
    lineas = [g for g in partes(geom) if isinstance(g, LineString) and g.length > 1e-6]
    if lineas:
        return lineas[0] if len(lineas) == 1 else MultiLineString(lineas)
    return GeometryCollection()


def partes(geom: BaseGeometry) -> list[BaseGeometry]:
    if geom.is_empty:
        return []
    if isinstance(geom, (MultiPolygon, MultiLineString, MultiPoint, GeometryCollection)):
        out = []
        for g in geom.geoms:
            out.extend(partes(g))
        return out
    return [geom]


def poligonos(geom: BaseGeometry) -> list[Polygon]:
    return [g for g in partes(geom) if isinstance(g, Polygon) and not g.is_empty]


def aristas(pts: list[Punto]) -> list[tuple[Punto, Punto]]:
    n = len(pts)
    return [(pts[i], pts[(i + 1) % n]) for i in range(n)]


def normal_exterior(p0: Punto, p1: Punto) -> Punto:
    """Normal unitaria hacia afuera de una arista de un polígono antihorario (normal derecha)."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    lg = math.hypot(dx, dy) or 1.0
    return (dy / lg, -dx / lg)


def angulo_grados(p0: Punto, p1: Punto) -> float:
    return math.degrees(math.atan2(p1[1] - p0[1], p1[0] - p0[0]))


def norm_angulo(a: float) -> float:
    """Ángulo en [0, 360), redondeado para que 359,9999999 sea 0."""
    a = round(a % 360.0, 9)
    return 0.0 if a >= 360.0 else a + 0.0


@dataclass(frozen=True)
class Marco:
    """Transformación mundo ↔ marco del frente."""

    x0: float
    y0: float
    angulo_rad: float  # ángulo de la arista de frente en el mundo

    @classmethod
    def desde_frente(cls, p0: Punto, p1: Punto) -> "Marco":
        return cls(p0[0], p0[1], math.atan2(p1[1] - p0[1], p1[0] - p0[0]))

    @property
    def angulo_grados(self) -> float:
        return math.degrees(self.angulo_rad)

    def a_marco(self, g: BaseGeometry) -> BaseGeometry:
        c, s = math.cos(self.angulo_rad), math.sin(self.angulo_rad)
        return affinity.affine_transform(g, [c, s, -s, c, -(c * self.x0 + s * self.y0), s * self.x0 - c * self.y0])

    def a_mundo(self, g: BaseGeometry) -> BaseGeometry:
        c, s = math.cos(self.angulo_rad), math.sin(self.angulo_rad)
        return affinity.affine_transform(g, [c, -s, s, c, self.x0, self.y0])

    def punto_a_mundo(self, x: float, y: float) -> Punto:
        c, s = math.cos(self.angulo_rad), math.sin(self.angulo_rad)
        return (c * x - s * y + self.x0, s * x + c * y + self.y0)

    def punto_a_marco(self, x: float, y: float) -> Punto:
        c, s = math.cos(self.angulo_rad), math.sin(self.angulo_rad)
        dx, dy = x - self.x0, y - self.y0
        return (c * dx + s * dy, -s * dx + c * dy)

    def vector_a_mundo(self, x: float, y: float) -> Punto:
        c, s = math.cos(self.angulo_rad), math.sin(self.angulo_rad)
        return (c * x - s * y, s * x + c * y)


def colocar(huella: list[Punto], rotacion_grados: float, origen: Punto) -> Polygon:
    """Huella rotada (antihorario, en torno a su (0,0) local) y trasladada a `origen`."""
    p = affinity.rotate(Polygon(huella), rotacion_grados, origin=(0, 0))
    return affinity.translate(p, origen[0], origen[1])


def semiplano_marco(y_desde: float, y_hasta: float, ancho: float = 1e5) -> Polygon:
    """Franja horizontal en el marco del frente (y entre y_desde e y_hasta)."""
    return box(-ancho, y_desde, ancho, y_hasta)


def es_convexo(p: BaseGeometry) -> bool:
    return isinstance(p, Polygon) and not p.interiors and abs(p.convex_hull.area - p.area) <= 1e-9 * max(1.0, p.area)


def traslaciones_factibles(figura: Polygon, region: BaseGeometry) -> BaseGeometry:
    """Conjunto exacto de traslaciones t tales que `figura + t` ⊆ `region`.

    Región convexa: intersección de `region − v` para cada vértice v del casco convexo de la figura.
    Región cualquiera: complemento de la suma de Minkowski (complemento(region) ⊕ −figura), armada
    como unión de paralelogramos arista×arista más copias en los vértices (sirve para figuras no convexas).
    """
    if region.is_empty:
        return GeometryCollection()
    c = figura.centroid
    f0 = affinity.translate(figura, -c.x, -c.y)
    if es_convexo(region):
        t: BaseGeometry | None = None
        for x, y in list(f0.convex_hull.exterior.coords)[:-1]:
            rv = affinity.translate(region, -x, -y)
            t = rv if t is None else t.intersection(rv)
            if t.is_empty:
                return GeometryCollection()
        assert t is not None
        return affinity.translate(t, -c.x, -c.y)

    r = max(math.hypot(x, y) for x, y in f0.exterior.coords)
    minx, miny, maxx, maxy = region.bounds
    caja = box(minx - 3 * r - 1, miny - 3 * r - 1, maxx + 3 * r + 1, maxy + 3 * r + 1)
    comp = caja.difference(region)
    neg = affinity.scale(f0, -1, -1, origin=(0, 0))
    neg_pts = list(neg.exterior.coords)[:-1]
    neg_ar = aristas(neg_pts)
    piezas: list[BaseGeometry] = [affinity.translate(comp, neg_pts[0][0], neg_pts[0][1])]
    for pol in poligonos(comp):
        for anillo in [pol.exterior, *pol.interiors]:
            pts = list(anillo.coords)[:-1]
            for (a0, a1) in aristas(pts):
                piezas.append(affinity.translate(neg, a0[0], a0[1]))
                for (b0, b1) in neg_ar:
                    q = MultiPoint([
                        (a0[0] + b0[0], a0[1] + b0[1]), (a0[0] + b1[0], a0[1] + b1[1]),
                        (a1[0] + b0[0], a1[1] + b0[1]), (a1[0] + b1[0], a1[1] + b1[1]),
                    ]).convex_hull
                    if isinstance(q, Polygon) and q.area > 0:
                        piezas.append(q)
    try:
        suma = unary_union(piezas)
    except GEOSException:
        # GEOS puede fallar («Ring edge missing») con aristas casi coincidentes, como las de un polígono real con
        # muchos vértices: se repite la unión en una grilla de 1 µm. Abajo se comprueba igual cada trozo.
        suma = union_all(piezas, grid_size=1e-6)
    dentro = box(minx - 2 * r, miny - 2 * r, maxx + 2 * r, maxy + 2 * r).difference(suma)
    # El redondeo de la unión puede dejar astillas sin área que no son traslaciones válidas: cada
    # trozo se comprueba colocando la figura en un punto suyo (con 1 mm de holgura) y se descarta si no cabe.
    holgada = region.buffer(1e-3, join_style="mitre")
    buenos = []
    for g in partes(dentro):
        if g.is_empty:
            continue
        p = g.representative_point()
        if holgada.contains(affinity.translate(f0, p.x, p.y)):
            buenos.append(g)
    if not buenos:
        return GeometryCollection()
    return affinity.translate(unary_union(buenos), -c.x, -c.y)


def intervalos_en_y(geom: BaseGeometry, y: float) -> list[tuple[float, float]]:
    """Intervalos de x donde la recta horizontal y corta a `geom` (incluye bordes)."""
    if geom.is_empty:
        return []
    minx, _, maxx, _ = geom.bounds
    linea = LineString([(minx - 1, y), (maxx + 1, y)])
    corte = geom.intersection(linea)
    out = []
    for g in partes(corte):
        if isinstance(g, Point):
            out.append((g.x, g.x))
        elif isinstance(g, LineString):
            xs = [p[0] for p in g.coords]
            out.append((min(xs), max(xs)))
    return sorted(out)


def mas_cercano_en(intervalos: list[tuple[float, float]], x: float) -> float | None:
    mejor, dist = None, math.inf
    for a, b in intervalos:
        v = min(max(x, a), b)
        if abs(v - x) < dist:
            mejor, dist = v, abs(v - x)
    return mejor
