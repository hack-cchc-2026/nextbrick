"""Estilo común de los SVG (planta e isométrica) y un acomodador de rótulos sin choques.

Colores de texto y líneas «de tinta» van por CSS con `currentColor`, así el SVG sirve en páginas
claras y oscuras. La página anfitriona puede fijar estas variables (todas opcionales):

    --nb-tinta   color del texto y las líneas      (por omisión Grafito #1E2227)
    --nb-halo    borde de los textos sobre dibujo  (por omisión blanco)
    --nb-panel   borde de los paneles               (por omisión la tinta al 18 %)

Los rellenos con significado (lote, franjas, vivienda, fallas) llevan su color fijo de marca.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from xml.sax.saxutils import escape, quoteattr

from shapely.geometry import Polygon, box
from shapely.geometry.base import BaseGeometry

TERRACOTA, GRAFITO, MORTERO, ALERTA, PLANO = "#C4502F", "#1E2227", "#F4EFE8", "#F2B134", "#2F6FDE"
ROJO, GRIS, CALLE, VERDE = "#D62828", "#8A8F98", "#D9D4CC", "#2E8B57"
CONFIRMAR = "#8A6D1E"  # ámbar oscuro: «por confirmar»
SANS = "Inter, 'Helvetica Neue', Helvetica, Arial, sans-serif"
MONO = "'JetBrains Mono', Menlo, Consolas, 'DejaVu Sans Mono', monospace"

TINTA_PAPEL = "#1E2227"  # tinta fija sobre lo pintado con colores claros (lote, calle)

CSS = (
    ".nb-svg{color:var(--nb-tinta,#1E2227)}"
    ".nb-svg .nb-tx{fill:currentColor}"
    ".nb-svg .nb-tx2{fill:currentColor;fill-opacity:.62}"
    ".nb-svg .nb-halo{stroke:var(--nb-halo,#FFFFFF);stroke-width:3.5px;stroke-linejoin:round;paint-order:stroke}"
    ".nb-svg .nb-halo-fijo{stroke:#FFFFFF;stroke-width:3.5px;stroke-linejoin:round;paint-order:stroke}"
    ".nb-svg .nb-ln{stroke:currentColor}"
    ".nb-svg .nb-ln2{stroke:currentColor;stroke-opacity:.5}"
    ".nb-svg .nb-rl{fill:currentColor}"
    ".nb-svg .nb-panel{fill:none;stroke:var(--nb-panel,currentColor);stroke-opacity:.18;stroke-width:1.5px}"
)


def estilo() -> str:
    return f"<style>{CSS}</style>"


def t(s: object) -> str:
    return escape(str(s))


def a(s: object) -> str:
    return quoteattr(str(s))


def f(x: float) -> str:
    return f"{x:.2f}".rstrip("0").rstrip(".") if abs(x) < 1e7 else "0"


# --------------------------------------------------------------------------- medida aproximada de un texto

ANCHO_CAR = {"normal": 0.56, "600": 0.6, "700": 0.62, "800": 0.64}  # ancho medio de una letra / tamaño


def ancho_texto(s: str, size: float, peso: str = "normal", familia: str = SANS) -> float:
    k = 0.62 if familia == MONO else ANCHO_CAR.get(str(peso), 0.6)
    return len(s) * size * k


def caja_texto(x: float, y: float, s: str, size: float, ancla: str = "middle", peso: str = "normal",
               rot: float = 0.0, familia: str = SANS, margen: float = 1.0) -> Polygon:
    """Rectángulo (girado) que ocupa un texto con `dominant-baseline="middle"`, en píxeles del SVG."""
    w = ancho_texto(s, size, peso, familia)
    h = size * 1.15
    x0 = {"start": x, "middle": x - w / 2, "end": x - w}[ancla]
    r = box(x0 - margen, y - h / 2 - margen, x0 + w + margen, y + h / 2 + margen)
    if rot:
        c, sn = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        r = Polygon([(x + (px - x) * c - (py - y) * sn, y + (px - x) * sn + (py - y) * c) for px, py in r.exterior.coords])
    return r


def texto(x, y, s, size=13, color: str | None = None, ancla="middle", peso="normal", rot=0.0, familia=SANS,
          halo=True, clase: str | None = None, secundario: bool = False) -> str:
    """<text>. Sin `color`, usa la tinta (currentColor); con `color`, un color fijo (sobre rellenos de marca)."""
    clases = [] if color else ["nb-tx2" if secundario else "nb-tx"]
    if halo:
        clases.append("nb-halo")
    if clase:
        clases.append(clase)
    fill = f' fill="{color}"' if color else ""
    tr = f' transform="rotate({f(rot)} {f(x)} {f(y)})"' if rot else ""
    return (f'<text x="{f(x)}" y="{f(y)}" font-family={a(familia)} font-size="{f(size)}"{fill} '
            f'text-anchor="{ancla}" dominant-baseline="middle" font-weight="{peso}" class="{" ".join(clases)}"{tr}>{t(s)}</text>')


def angulo_legible(dx: float, dy: float) -> float:
    """Ángulo SVG (grados) para un texto a lo largo de (dx, dy) en pantalla, sin quedar al revés."""
    ang = math.degrees(math.atan2(dy, dx))
    if ang > 90:
        ang -= 180
    elif ang <= -90:
        ang += 180
    return ang


# --------------------------------------------------------------------------- acomodador de rótulos


@dataclass
class Candidato:
    x: float
    y: float
    rot: float = 0.0
    size: float | None = None  # None = el tamaño pedido
    guia: tuple[float, float] | None = None  # punto al que apunta una línea guía (rótulo desplazado)


@dataclass
class Rotulos:
    """Registro de lo ya ocupado en un panel. `poner` prueba candidatos en orden y usa el primero libre.

    Los obstáculos (norte, escala, leyenda, flechas de cota) se registran antes. Si ningún candidato
    queda libre, el rótulo se omite y se anota en `omitidos` (la leyenda y los tooltips lo cubren).
    """

    limite: Polygon | None = None  # el rótulo debe quedar dentro del panel
    ocupado: list[BaseGeometry] = field(default_factory=list)
    omitidos: list[str] = field(default_factory=list)
    # «papel»: zonas pintadas con colores claros fijos (lote, calle). Un rótulo de tinta que cae encima usa
    # tinta oscura fija con halo blanco, para que se lea también cuando el anfitrión tiene fondo oscuro.
    papel: BaseGeometry | None = None

    def libre(self, caja: BaseGeometry) -> bool:
        if self.limite is not None and not self.limite.contains(caja):
            return False
        return all(not caja.intersects(o) for o in self.ocupado)

    def ocupar(self, g: BaseGeometry) -> None:
        self.ocupado.append(g)

    def poner(self, s: str, candidatos: list[Candidato], size=13, color: str | None = None, peso="normal",
              familia=SANS, halo=True, clase: str | None = None, ancla="middle", obligatorio=False,
              secundario=False) -> str:
        for c in candidatos:
            tam = c.size or size
            caja = caja_texto(c.x, c.y, s, tam, ancla, peso, c.rot, familia)
            if self.libre(caja):
                self.ocupar(caja)
                out = ""
                if c.guia is not None:
                    gx, gy = c.guia
                    out = (f'<line x1="{f(gx)}" y1="{f(gy)}" x2="{f(c.x)}" y2="{f(c.y)}" class="nb-ln2 nb-guia" '
                           f'stroke-width="1" stroke-dasharray="2 2"/>')
                return out + self._texto(caja, c, s, tam, color, ancla, peso, familia, halo, clase, secundario)
        if obligatorio and candidatos:
            c = candidatos[0]
            tam = c.size or size
            caja = caja_texto(c.x, c.y, s, tam, ancla, peso, c.rot, familia)
            self.ocupar(caja)
            return self._texto(caja, c, s, tam, color, ancla, peso, familia, halo, clase, secundario)
        self.omitidos.append(s)
        return ""

    def _texto(self, caja, c, s, tam, color, ancla, peso, familia, halo, clase, secundario) -> str:
        if color is None and self.papel is not None and caja.intersects(self.papel):
            clases = " ".join(x for x in ("nb-sobre-papel", "nb-halo-fijo" if halo else "", clase or "") if x)
            return texto(c.x, c.y, s, tam, TINTA_PAPEL, ancla, peso, c.rot, familia, False, clases, secundario)
        return texto(c.x, c.y, s, tam, color, ancla, peso, c.rot, familia, halo, clase, secundario)
