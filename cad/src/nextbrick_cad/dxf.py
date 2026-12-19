"""DXF para quien trabaja en CAD: la misma escena que el SVG, en capas, y de vuelta al motor.

Ida: `exportar_dxf(ev)` arma en memoria una lámina de emplazamiento (DXF R2010, en metros, 1:1):
la planta del lote en sus coordenadas locales, los cortes A-A y B-B a su derecha, cotas reales
(entidades DIMENSION) y un cuadro de rótulos con el veredicto y solo lo que falla o queda
pendiente; el detalle de cada chequeo con su fuente va en la capa NB-DETALLE, apagada. La escala de
lámina (`lamina_para`) fija letras, trazos y achurados en mm de papel; un colocador de rótulos
(`Rotulos`) evita que un texto pise a otro o a la línea que rotula. `dxf_bytes` y `guardar_dxf` lo
serializan. AutoCAD dibuja exactamente este documento (cad/autocad/vivo.py).

Vuelta: `leer_dxf` lee un DXF que respeta las capas (el lote es la polilínea cerrada más grande
de NB-LOTE y la huella la de NB-HUELLA) y `verificar_dxf` vuelve a verificar la huella tal como
quedó dibujada, por ejemplo después de que la arquitecta la movió en CAD.

Capas (ver ESQUEMAS.md): solo la planta pone entidades en NB-LOTE y NB-HUELLA, para que la
lectura no confunda el corte con el lote.
"""

from __future__ import annotations

import dataclasses
import functools
import io
import math
from pathlib import Path
from typing import Any, Iterable

import ezdxf
from ezdxf import bbox
from ezdxf import const as dxfconst
from ezdxf.document import Drawing
from ezdxf.enums import MTextEntityAlignment, TextEntityAlignment
from ezdxf.layouts import Modelspace
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.base import BaseGeometry
from shapely.ops import nearest_points, polylabel, unary_union

from .datos import Datos
from .emplazar import emplazar
from .escena import VEREDICTO_TXT, Corte, Escena, construir
from .formato import m as fm
from .formato import lista_es, num_es
from .geometria import partes
from .modelos import Punto
from .motor import Evaluacion, evaluar_objetos
from .verificar import REGIMEN_TXT

__all__ = [
    "CAPAS", "exportar_dxf", "dxf_bytes", "guardar_dxf", "leer_dxf", "verificar_dxf", "lineas_detalle",
]

CAPA_LOTE = "NB-LOTE"
CAPA_ANTEJARDIN = "NB-ANTEJARDIN"
CAPA_DISTANCIAMIENTO = "NB-DISTANCIAMIENTO"
CAPA_RASANTE = "NB-RASANTE"
CAPA_HUELLA = "NB-HUELLA"
CAPA_FALLA = "NB-FALLA"
CAPA_COTA = "NB-COTA"
CAPA_NOTA = "NB-NOTA"
CAPA_DETALLE = "NB-DETALLE"

# nombre → (color ACI, grosor de línea en centésimas de mm, descripción)
# Colores que se leen sobre el fondo oscuro de AutoCAD y también impresos en blanco: 7 (blanco en
# pantalla, negro en papel) para el lote y los textos; el resto, tonos de luminancia media.
CAPAS: dict[str, tuple[int, int, str]] = {
    CAPA_LOTE: (7, 50, "Deslinde del lote: una polilínea cerrada (se lee de vuelta)"),
    CAPA_ANTEJARDIN: (42, 13, "Antejardín: franja donde no se construye"),
    CAPA_DISTANCIAMIENTO: (93, 13, "Distancia a los vecinos, área edificable y muros adosados"),
    CAPA_RASANTE: (200, 18, "Cortes: rasantes, altura máxima y volumen de la vivienda"),
    CAPA_HUELLA: (150, 35, "Huella de la vivienda: una polilínea cerrada (se lee de vuelta)"),
    CAPA_FALLA: (1, 25, "Lo que no cumple"),
    CAPA_COTA: (8, 13, "Cotas en metros"),
    CAPA_NOTA: (7, 18, "Calle, rótulos, norte, escala, títulos y cuadro de rótulos"),
    CAPA_DETALLE: (8, 13, "Detalle de cada chequeo con su fuente (apagada; en AutoCAD la enciende NBDETALLE)"),
}
CAPAS_APAGADAS = frozenset({CAPA_DETALLE})  # se crean apagadas

ESTILO_TEXTO = "NB-TEXTO"
ESTILO_COTA = "NB-METROS"  # el estilo de cota de cada escala: NB-METROS-250, NB-METROS-500…
BYLAYER = 256
GRIS = 8
COLOR_CASA = 150
REGIMENES = ("general", "art_6_2_9")

# La lámina: el dibujo es 1:1 en metros, pero letras, flechas, trazos y achurados se miden en mm de una
# lámina impresa a una escala normal (1:200, 1:250, 1:500…) elegida para que la planta mida a lo más
# PLANTA_MM. Así todo guarda proporción con el lote, sea de 14 m o de 110 m.
ESCALAS = (100, 150, 200, 250, 300, 400, 500, 750, 1000, 1500, 2000, 2500, 5000, 10000)
PLANTA_MM = 165.0
MM_COTA = 2.2
MM_ROTULO = 2.4
MM_CHICO = 1.9
MM_TITULO_VISTA = 3.8
MM_CAJETIN = 100.0  # ancho del cuadro de rótulos
MM_MARGEN = 8.0

# tipos de línea propios (en mm de lámina; cada entidad lleva su escala de tipo de línea): no chocan con un
# DASHED que el dibujo ya tenga cargado en otras unidades
TIPOS_LINEA: dict[str, tuple[list[float], str]] = {
    "NB-TRAZOS": ([4.5, 3.0, -1.5], "NextBrick trazos __ __ __"),
    "NB-EJE": ([14.0, 9.0, -2.0, 1.0, -2.0], "NextBrick eje __ . __ ."),
    "NB-PUNTOS": ([1.2, 0.0, -1.2], "NextBrick puntos . . . ."),
}

# respaldo por si escena.VEREDICTO_TXT no trae algún veredicto
VEREDICTO_DXF = {
    "cabe": "Cabe", "cabe_con_complementos": "Cabe con complementos",
    "cabe_sujeto_a_confirmacion": "Cabe sujeto a confirmación",
    "no_cabe": "No cabe", "faltan_datos": "Faltan datos",
}
COLOR_VEREDICTO = {"cabe": 92, "cabe_con_complementos": 42, "cabe_sujeto_a_confirmacion": 150, "no_cabe": 1,
                   "faltan_datos": 8}
ESTADO_TXT = {
    "cumple": "cumple", "no_cumple": "no cumple", "sin_dato": "sin dato",
    "requiere_complemento": "requiere complemento", "por_confirmar": "por confirmar",
}
COLOR_ESTADO = {"cumple": 92, "no_cumple": 1, "sin_dato": 8, "requiere_complemento": 42, "por_confirmar": 150}
MARCA_ESTADO = {"no_cumple": "×", "por_confirmar": "!", "requiere_complemento": "+", "sin_dato": "?", "cumple": "·"}
ORDEN_ESTADO = {"no_cumple": 0, "por_confirmar": 1, "requiere_complemento": 2, "sin_dato": 3, "cumple": 4}
GRUPO_TXT = {"plan_regulador": "Plan regulador", "aprobacion_vit": "Aprobación de la VIT"}
TITULO_CONDICION = {
    "uso_residencial": "Uso residencial", "superficie_min": "Tamaño del predio",
    "unidades_por_superficie": "Viviendas según el tamaño del predio", "patio_min": "Patio",
    "beneficiarios": "Beneficiarios", "financiamiento": "Financiamiento", "predio_elegible": "Predio elegible",
}
LADO_TXT = {"frente": "línea oficial", "izquierda": "deslinde izquierdo", "derecha": "deslinde derecho",
            "fondo": "deslinde de fondo", "lateral": "deslinde lateral"}
# notas que dicen que un dato es inventado o supuesto: van siempre a la vista en el cuadro de rótulos
NOTA_A_LA_VISTA = ("ficti", "supuest", "nominal", "invent", "Régimen de densificación")
MAX_RENGLONES_CAJETIN = 6
REGIMEN_CORTO = {"general": "norma general (plan regulador + OGUC)",
                 "art_6_2_9": "densificación predial (OGUC art. 6.2.9)"}

# variables de cabecera con lo necesario para volver a verificar
VAR_VIT, VAR_LOTE, VAR_FRENTE, VAR_REGIMEN, VAR_ANCHO = (
    "NB_VIT", "NB_LOTE", "NB_FRENTE_ARISTA", "NB_REGIMEN", "NB_ANCHO_CALLE",
)
VAR_MODO = "NB_MODO_DISTANCIAMIENTO"
VAR_FORMATO = "NB_FORMATO"
VAR_ESCALA = "NB_ESCALA"
FORMATO = "1"
APPID = "NEXTBRICK"  # XDATA de la huella exportada
MARCA_ORDEN_VIT = "huella_en_orden_de_la_vit"


# --------------------------------------------------------------------------- lámina y textos


@dataclasses.dataclass(frozen=True)
class Lamina:
    """Escala de la lámina (1:`escala`): convierte mm de lámina en metros del dibujo."""

    escala: int

    @property
    def k(self) -> float:
        return self.escala / 1000.0

    def mm(self, x: float) -> float:
        return x * self.escala / 1000.0

    @property
    def estilo_cota(self) -> str:
        return f"{ESTILO_COTA}-{self.escala}"

    @property
    def estilo_cota_roja(self) -> str:
        return f"{ESTILO_COTA}-{self.escala}-ROJO"


def lamina_para(esc: Escena) -> Lamina:
    """La escala normal más grande con la que la planta (lote y calles) mide a lo más PLANTA_MM."""
    x0, y0, x1, y1 = unary_union([esc.lote, esc.calle, *esc.calles_extra]).bounds
    lado = max(x1 - x0, y1 - y0, 1.0)
    for e in ESCALAS:
        if lado * 1000.0 / e <= PLANTA_MM:
            return Lamina(e)
    return Lamina(ESCALAS[-1])


@functools.lru_cache(maxsize=1)
def _fuente() -> Any:
    try:
        from ezdxf.fonts import fonts

        return fonts.make_font("arial.ttf", 1.0)
    except Exception:  # sin fuentes: se estima
        return None


@functools.lru_cache(maxsize=4096)
def _ancho_1(s: str) -> float:
    f = _fuente()
    if f is not None:
        try:
            return float(f.text_width(s))
        except Exception:
            pass
    return 0.62 * len(s)


def ancho_texto(s: str, h: float) -> float:
    """Ancho aproximado de un texto de alto `h` en el estilo NB-TEXTO (Arial)."""
    return _ancho_1(str(s)) * h


def envolver(s: str, h: float, ancho: float) -> list[str]:
    """Corta un texto en renglones que caben en `ancho` (por palabras)."""
    out: list[str] = []
    actual = ""
    for palabra in str(s).split():
        prueba = f"{actual} {palabra}" if actual else palabra
        if actual and ancho_texto(prueba, h) > ancho:
            out.append(actual)
            actual = palabra
        else:
            actual = prueba
    if actual:
        out.append(actual)
    return out or [""]


_ALIN = {
    "BL": TextEntityAlignment.LEFT, "BC": TextEntityAlignment.CENTER, "BR": TextEntityAlignment.RIGHT,
    "ML": TextEntityAlignment.MIDDLE_LEFT, "MC": TextEntityAlignment.MIDDLE_CENTER,
    "MR": TextEntityAlignment.MIDDLE_RIGHT, "TL": TextEntityAlignment.TOP_LEFT,
    "TC": TextEntityAlignment.TOP_CENTER, "TR": TextEntityAlignment.TOP_RIGHT,
}
_ALIN_MT = {
    "BL": MTextEntityAlignment.BOTTOM_LEFT, "BC": MTextEntityAlignment.BOTTOM_CENTER,
    "BR": MTextEntityAlignment.BOTTOM_RIGHT, "ML": MTextEntityAlignment.MIDDLE_LEFT,
    "MC": MTextEntityAlignment.MIDDLE_CENTER, "MR": MTextEntityAlignment.MIDDLE_RIGHT,
    "TL": MTextEntityAlignment.TOP_LEFT, "TC": MTextEntityAlignment.TOP_CENTER,
    "TR": MTextEntityAlignment.TOP_RIGHT,
}


def caja_texto(s: str, p: Punto, h: float, rot: float = 0.0, alin: str = "MC", margen: float = 0.3) -> Polygon:
    """Rectángulo (girado) que ocupa un texto, con un margen de `margen`·h alrededor."""
    w = ancho_texto(s, h)
    x0 = {"L": 0.0, "C": -w / 2, "R": -w}[alin[1]]
    y0, y1 = {"B": (-0.3 * h, h), "M": (-0.8 * h, 0.5 * h), "T": (-1.3 * h, 0.0)}[alin[0]]
    m = margen * h
    mx = m + 0.25 * h  # a lo largo, algo más: dos rótulos seguidos no deben leerse como uno
    r = box(x0 - mx, y0 - m, x0 + w + mx, y1 + m)
    if rot:
        r = affinity.rotate(r, rot, origin=(0, 0))
    return affinity.translate(r, p[0], p[1])


# --------------------------------------------------------------------------- utilidades de dibujo


def _attrs(capa: str, color: int | None = None, **extra: Any) -> dict[str, Any]:
    d: dict[str, Any] = {"layer": capa}
    if color is not None:
        d["color"] = color
    d.update(extra)
    return d


def _angulo_legible(grados: float) -> float:
    """Ángulo de un texto para que no quede de cabeza: en (−90°, 90°]."""
    a = (grados + 180.0) % 360.0 - 180.0
    if a > 90:
        a -= 180
    elif a <= -90:
        a += 180
    return a


def _texto(
    msp: Modelspace, txt: str, p: Punto, h: float, capa: str, *, rot: float = 0.0, alin: str = "MC",
    color: int | None = None, mascara: bool = False,
) -> Any:
    """TEXT; con `mascara`, un MTEXT de una línea con fondo del color del lienzo (tapa el achurado)."""
    if mascara:
        mt = msp.add_mtext(_mtexto(txt), dxfattribs=_attrs(capa, color, style=ESTILO_TEXTO, char_height=h,
                                                           rotation=rot, attachment_point=_ALIN_MT[alin]))
        mt.dxf.insert = (p[0], p[1], 0.0)
        mt.set_bg_color("canvas", scale=1.3)
        return mt
    t = msp.add_text(txt, height=h, rotation=rot, dxfattribs=_attrs(capa, color, style=ESTILO_TEXTO))
    t.set_placement((p[0], p[1]), align=_ALIN[alin])
    return t


def _polilinea(msp: Modelspace, pts: Iterable[Punto], capa: str, *, cerrada: bool = True, **extra: Any):
    color = extra.pop("color", None)
    return msp.add_lwpolyline([(float(x), float(y)) for x, y in pts], format="xy", close=cerrada,
                              dxfattribs=_attrs(capa, color, **extra))


def _anillos(pol: Polygon) -> list[list[Punto]]:
    return [list(a.coords)[:-1] for a in [pol.exterior, *pol.interiors]]


def _contornos(msp: Modelspace, g: BaseGeometry, capa: str, **extra: Any) -> None:
    """Bordes de polígonos (cerrados) y líneas (abiertas) de una geometría cualquiera."""
    for p in partes(g):
        if isinstance(p, Polygon) and p.area > 1e-6:
            for anillo in _anillos(p):
                _polilinea(msp, anillo, capa, cerrada=True, **dict(extra))
        elif isinstance(p, LineString) and p.length > 1e-6:
            _polilinea(msp, list(p.coords), capa, cerrada=False, **dict(extra))


def _sombreado(
    msp: Modelspace, g: BaseGeometry, capa: str, *, patron: str = "SOLID", escala: float = 1.0,
    angulo: float = 0.0, color: int = BYLAYER, transparencia: float | None = None,
) -> None:
    """Un HATCH por polígono (con sus agujeros). Color por capa salvo que se indique otro."""
    for p in partes(g):
        if not isinstance(p, Polygon) or p.area <= 1e-6:
            continue
        h = msp.add_hatch(color=color, dxfattribs=_attrs(capa))
        if patron == "SOLID":
            h.set_solid_fill(color=color, style=0)
        else:
            h.set_pattern_fill(patron, color=color, angle=angulo, scale=escala, style=0)
        for i, anillo in enumerate(_anillos(p)):
            flags = dxfconst.BOUNDARY_PATH_EXTERNAL if i == 0 else dxfconst.BOUNDARY_PATH_OUTERMOST
            h.paths.add_polyline_path(anillo, is_closed=True, flags=flags)
        if transparencia is not None:
            h.transparency = transparencia


def _achurado(msp: Modelspace, g: BaseGeometry, capa: str, lam: Lamina, *, separacion_mm: float,
              angulo: float = 0.0, color: int = BYLAYER, transparencia: float | None = None) -> None:
    """Líneas a 45° (ANSI31) separadas `separacion_mm` en la lámina."""
    _sombreado(msp, g, capa, patron="ANSI31", escala=lam.mm(separacion_mm) / 3.175, angulo=angulo, color=color,
               transparencia=transparencia)


def _linea(msp: Modelspace, a: Punto, b: Punto, capa: str, **extra: Any):
    return _polilinea(msp, [a, b], capa, cerrada=False, **extra)


def _trazo(lam: Lamina, tipo: str) -> dict[str, Any]:
    """Atributos de una línea de trazos (tipo propio + escala de la lámina)."""
    return {"linetype": tipo, "ltscale": lam.k}


def _cota(msp: Modelspace, lam: Lamina, p0: Punto, p1: Punto, distancia: float, color: int | None = None,
          rot: "Rotulos | None" = None) -> None:
    """Cota alineada real (DIMENSION) con el estilo de la lámina; `distancia` > 0 la corre a la izquierda de p0→p1.

    Si se pasa el acomodador, la línea de cota y su texto quedan como obstáculos para los rótulos."""
    if math.dist(p0, p1) < 1e-6:
        return
    a = math.degrees(math.atan2(p1[1] - p0[1], p1[0] - p0[0]))
    if a > 90 + 1e-9 or a <= -90 + 1e-9:
        # el texto sigue la dirección p0→p1: se invierte para que no quede de cabeza (misma línea de cota)
        p0, p1, distancia = p1, p0, -distancia
    estilo = lam.estilo_cota_roja if color == 1 else lam.estilo_cota
    d = msp.add_aligned_dim(p1=(p0[0], p0[1]), p2=(p1[0], p1[1]), distance=distancia, dimstyle=estilo,
                            dxfattribs=_attrs(CAPA_COTA, color))
    d.render()
    if rot is not None:
        L = math.dist(p0, p1)
        ux, uy = (p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L
        nx, ny = -uy, ux
        q0 = (p0[0] + nx * distancia, p0[1] + ny * distancia)
        q1 = (p1[0] + nx * distancia, p1[1] + ny * distancia)
        h = lam.mm(MM_COTA)
        rot.ocupar(LineString([q0, q1]).buffer(lam.mm(0.6), cap_style="flat"))
        mid = ((q0[0] + q1[0]) / 2, (q0[1] + q1[1]) / 2)
        w = ancho_texto(num_es(L, 2), h) + lam.mm(1.5)
        texto = affinity.rotate(box(-w / 2, -h * 1.7, w / 2, h * 1.7), math.degrees(math.atan2(uy, ux)), origin=(0, 0))
        rot.ocupar(affinity.translate(texto, mid[0], mid[1]))
        if abs(distancia) > 1e-9:
            for p, q in ((p0, q0), (p1, q1)):
                rot.ocupar(LineString([p, q]).buffer(lam.mm(0.3)))


def _mtexto(s: object) -> str:
    """Texto plano seguro dentro de un MTEXT (escapa los códigos de formato)."""
    t = str(s).replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")
    return t.replace("\r\n", "\n").replace("\n", "\\P")


# --------------------------------------------------------------------------- acomodador de rótulos


Candidato = tuple  # (punto, giro en grados, alineación) o (punto, giro, alineación, punto al que apunta)


@dataclasses.dataclass
class Rotulos:
    """Lo ya ocupado en el dibujo (en metros). `poner` prueba candidatos en orden y usa el primero libre:
    así ningún rótulo pisa a otro, ni una cota, ni la línea que rotula."""

    ocupado: list[BaseGeometry] = dataclasses.field(default_factory=list)

    def libre(self, g: BaseGeometry, dentro: BaseGeometry | None = None) -> bool:
        if dentro is not None and not dentro.contains(g):
            return False
        return not any(g.intersects(o) for o in self.ocupado)

    def ocupar(self, g: BaseGeometry) -> None:
        if not g.is_empty:
            self.ocupado.append(g)

    def poner(self, msp: Modelspace, txt: str, candidatos: list[Candidato], h: float, capa: str, *,
              color: int | None = None, mascara: bool = False, dentro: BaseGeometry | None = None,
              forzar: bool = False, guia_capa: str | None = None) -> Polygon | None:
        elegido = None
        for c in candidatos:
            g = caja_texto(txt, c[0], h, c[1], c[2])
            if self.libre(g, dentro):
                elegido = (c, g)
                break
        if elegido is None and forzar and candidatos:
            c = candidatos[0]
            elegido = (c, caja_texto(txt, c[0], h, c[1], c[2]))
        if elegido is None:
            return None
        c, g = elegido
        _texto(msp, txt, c[0], h, capa, rot=c[1], alin=c[2], color=color, mascara=mascara)
        self.ocupar(g)
        if len(c) > 3 and c[3] is not None:  # línea guía hasta lo que rotula
            objetivo = Point(c[3])
            desde = nearest_points(g.exterior, objetivo)[0]
            if desde.distance(objetivo) > 1e-6:
                _linea(msp, (desde.x, desde.y), (objetivo.x, objetivo.y), guia_capa or capa, color=color)
                msp.add_circle((objetivo.x, objetivo.y), h * 0.18, dxfattribs=_attrs(guia_capa or capa, color))
        return g


def _a_lo_largo(g: BaseGeometry) -> tuple[Point, float, float] | None:
    """Punto interior, ángulo legible del lado más largo y grosor medio de la pieza más grande de `g`."""
    pols = [p for p in partes(g) if isinstance(p, Polygon) and p.area > 1e-6]
    if not pols:
        return None
    mayor = max(pols, key=lambda p: p.area)
    pts = list(mayor.exterior.coords)
    a, b = max(zip(pts, pts[1:]), key=lambda s: math.dist(s[0], s[1]))
    largo = max(math.dist(a, b), 1e-6)
    return mayor.representative_point(), _angulo_legible(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))), \
        mayor.area / largo


def _rotulo_en(msp: Modelspace, rot: Rotulos, lam: Lamina, g: BaseGeometry, txt: str, capa: str, *,
               color: int | None = None, h_mm: float = MM_CHICO, afuera: list[Candidato] | None = None) -> None:
    """Rótulo dentro de la pieza más grande de `g`, paralelo a su lado más largo, sobre una máscara; si no
    cabe, en los candidatos de `afuera` (con línea guía)."""
    info = _a_lo_largo(g)
    if info is None:
        return
    rp, ang, grosor = info
    mayor = max((p for p in partes(g) if isinstance(p, Polygon)), key=lambda p: p.area)
    h = min(lam.mm(h_mm), grosor * 0.45)
    cands: list[Candidato] = []
    if h >= lam.mm(1.4):
        # a lo largo del eje de la pieza: puntos repartidos sobre la línea media
        c = mayor.centroid
        dx, dy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        eje = LineString([(c.x - dx * 1e4, c.y - dy * 1e4), (c.x + dx * 1e4, c.y + dy * 1e4)]).intersection(mayor)
        tramos = [t for t in partes(eje) if isinstance(t, LineString) and t.length > 0]
        puntos = [rp]
        for t in sorted(tramos, key=lambda t: -t.length):
            puntos += [t.interpolate(f, normalized=True) for f in (0.5, 0.3, 0.7, 0.15, 0.85)]
        cands = [((p.x, p.y), ang, "MC") for p in puntos]
        if rot.poner(msp, txt, cands, h, capa, color=color, mascara=True, dentro=mayor.buffer(lam.mm(0.2))):
            return
    if afuera:
        rot.poner(msp, txt, afuera, lam.mm(h_mm), capa, color=color)


# --------------------------------------------------------------------------- documento


def _documento(lam: Lamina) -> Drawing:
    doc = ezdxf.new("R2010", setup=False, units=6)
    doc.header["$INSUNITS"] = 6
    doc.header["$MEASUREMENT"] = 1
    doc.header["$LUNITS"] = 2
    doc.header["$LUPREC"] = 2
    doc.header["$DIMDSEP"] = ord(",")
    doc.header["$LWDISPLAY"] = 1  # que se vean los grosores (lote grueso, cotas finas)
    doc.header["$LTSCALE"] = 1.0
    doc.styles.new(ESTILO_TEXTO, dxfattribs={"font": "arial.ttf"})
    doc.header["$TEXTSTYLE"] = ESTILO_TEXTO
    for nombre, (patron, desc) in TIPOS_LINEA.items():
        doc.linetypes.add(nombre, pattern=patron, description=desc)
    for nombre, (color, grosor, desc) in CAPAS.items():
        capa = doc.layers.add(nombre, color=color, lineweight=grosor)
        capa.description = desc
        if nombre in CAPAS_APAGADAS:
            capa.off()
    cota = {
        "dimtxsty": ESTILO_TEXTO,
        "dimscale": lam.k,  # todo lo que sigue va en mm de lámina
        "dimtxt": MM_COTA,
        "dimasz": 1.8, "dimtsz": 1.0,  # trazos oblicuos en vez de flechas (cota de arquitectura)
        "dimdle": 1.2, "dimexe": 1.2, "dimexo": 1.0, "dimgap": 0.7,
        "dimdec": 2, "dimzin": 0, "dimlunit": 2, "dimdsep": ord(","),
        "dimtad": 1, "dimtih": 0, "dimtoh": 0, "dimjust": 0, "dimtix": 0, "dimtofl": 1, "dimatfit": 3, "dimtfill": 1,
        "dimtmove": 0, "dimlfac": 1.0,
        "dimclrd": 0, "dimclre": 0, "dimclrt": 0,  # por bloque: la cota toma el color de la capa
    }
    doc.dimstyles.new(lam.estilo_cota, dxfattribs=cota)
    # lo que no cumple: la cota entera en rojo (no depende de cómo cada programa resuelva «por bloque»)
    doc.dimstyles.new(lam.estilo_cota_roja, dxfattribs={**cota, "dimclrd": 1, "dimclre": 1, "dimclrt": 1})
    doc.header["$DIMSTYLE"] = lam.estilo_cota
    if APPID not in doc.appids:
        doc.appids.add(APPID)
    return doc


def _metadatos(doc: Drawing, esc: Escena, lote_pts: list[Punto], lam: Lamina) -> None:
    res = esc.resultado or {}
    frente = res.get("lote_frente_arista")
    if frente is None:
        frente = _indice_arista(lote_pts, esc.frente)
    regimen = res.get("regimen") or getattr(esc, "regimen", None) or "general"
    cv = doc.header.custom_vars
    cv.append(VAR_FORMATO, FORMATO)
    if res.get("vit"):
        cv.append(VAR_VIT, str(res["vit"]))
    if res.get("lote"):
        cv.append(VAR_LOTE, str(res["lote"]))
    cv.append(VAR_FRENTE, str(int(frente)))
    cv.append(VAR_REGIMEN, str(regimen))
    if esc.ancho_calle is not None:
        cv.append(VAR_ANCHO, repr(float(esc.ancho_calle)))
    modo = (res.get("emplazamiento") or {}).get("modo_distanciamiento")
    if modo:
        cv.append(VAR_MODO, str(modo))
    cv.append(VAR_ESCALA, str(lam.escala))


def _indice_arista(pts: list[Punto], arista: tuple[Punto, Punto]) -> int:
    """Índice de la arista del polígono más parecida a (a, b); 0 si no hay polígono."""
    a, b = arista
    mejor, dist = 0, math.inf
    for i in range(len(pts)):
        p, q = pts[i], pts[(i + 1) % len(pts)]
        d = math.dist(p, a) + math.dist(q, b)
        if d < dist:
            mejor, dist = i, d
    return mejor


# --------------------------------------------------------------------------- planta


def _calle(msp: Modelspace, esc: Escena, lam: Lamina, rot: Rotulos, ang: float) -> None:
    """La calle: sus dos bordes, el eje (trazo y punto) y el rótulo con el ancho. Sin relleno."""
    marco = esc.marco
    cf = marco.a_marco(esc.calle)
    cx0, cy0, cx1, _ = cf.bounds
    anc = -cy0
    gris = {"color": GRIS}
    for y in (0.0, cy0):
        _linea(msp, marco.punto_a_mundo(cx0, y), marco.punto_a_mundo(cx1, y), CAPA_NOTA, **gris)
    _contornos(msp, esc.eje_calle, CAPA_NOTA, color=GRIS, **_trazo(lam, "NB-EJE"))
    for y in (0.0, cy0):
        rot.ocupar(LineString([marco.punto_a_mundo(cx0, y), marco.punto_a_mundo(cx1, y)]).buffer(lam.mm(0.3)))
    rot.ocupar(esc.eje_calle.buffer(lam.mm(0.3)))
    # la otra calle de una esquina: su borde de enfrente (el de acá es el deslinde); los tramos se juntan
    bordes = [(x, b) for x in esc.calles_extra if (b := _borde_lejano(x, esc.lote)) is not None]
    tramos = [list(b) for _, b in bordes]
    for i in range(len(bordes)):
        for j in range(i + 1, len(bordes)):
            if bordes[i][0].buffer(0.05).intersects(bordes[j][0]):
                _unir_tramos(tramos[i], tramos[j], 3.0 * max(math.dist(*bordes[i][1]), math.dist(*bordes[j][1])))
    for a, b in tramos:
        _linea(msp, a, b, CAPA_NOTA, color=GRIS)
        rot.ocupar(LineString([a, b]).buffer(lam.mm(0.3)))


def _unir_tramos(t1: list[Punto], t2: list[Punto], tope: float) -> None:
    """Alarga o recorta los extremos vecinos de dos tramos rectos hasta que se toquen (en su lugar)."""
    (x1, y1), (x2, y2) = t1
    (x3, y3), (x4, y4) = t2
    den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    if abs(den) < 1e-9:
        return
    t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / den
    q = (x1 + t * (x2 - x1), y1 + t * (y2 - y1))
    i = min((0, 1), key=lambda k: math.dist(t1[k], q))
    j = min((0, 1), key=lambda k: math.dist(t2[k], q))
    if math.dist(t1[i], q) < tope and math.dist(t2[j], q) < tope:
        t1[i], t2[j] = q, q


def _borde_lejano(calle: BaseGeometry, lote: Polygon) -> tuple[Punto, Punto] | None:
    """El lado de la franja de una calle más alejado del lote (su línea de enfrente)."""
    pols = [p for p in partes(calle) if isinstance(p, Polygon) and p.area > 1e-6]
    if not pols:
        return None
    pts = list(max(pols, key=lambda p: p.area).exterior.coords)
    lados = [(a, b) for a, b in zip(pts, pts[1:]) if math.dist(a, b) > 1e-6]
    a, b = max(lados, key=lambda s: (lote.exterior.distance(Point((s[0][0] + s[1][0]) / 2, (s[0][1] + s[1][1]) / 2)),
                                     math.dist(*s)))
    return (float(a[0]), float(a[1])), (float(b[0]), float(b[1]))


def _rotulos_calle(msp: Modelspace, esc: Escena, lam: Lamina, rot: Rotulos, ang: float) -> None:
    """«CALLE · ancho …» en la calle principal y «CALLE» en las otras (después de las cotas, que van encima)."""
    marco = esc.marco
    cx0, cy0, cx1, _ = marco.a_marco(esc.calle).bounds
    anc = -cy0
    txt = "CALLE · " + ("ancho sin dato (se dibuja de 6 m)" if esc.ancho_calle is None else f"ancho {fm(esc.ancho_calle)}")
    h = min(lam.mm(MM_ROTULO), anc * 0.18)
    xm = (cx0 + cx1) / 2
    cands = []
    for fy in (-0.75, -0.6, -0.4, -0.25):
        for fx in (0.0, -0.2, 0.2, -0.35, 0.35):
            cands.append((marco.punto_a_mundo(xm + fx * (cx1 - cx0), fy * anc), ang, "MC"))
    rot.poner(msp, txt, cands, h, CAPA_NOTA, forzar=True)
    for extra in esc.calles_extra:
        info = _a_lo_largo(extra)
        lejos = _borde_lejano(extra, esc.lote)
        if info is None or lejos is None:
            continue
        rp, a2, grosor = info
        (ax, ay), (bx, by) = lejos
        cerca = nearest_points(esc.lote.exterior, Point((ax + bx) / 2, (ay + by) / 2))[0]
        mx, my = (ax + bx) / 2, (ay + by) / 2
        nx, ny = (cerca.x - mx) / 2, (cerca.y - my) / 2  # del borde de enfrente a la mitad de la calle
        cands = [((ax + (bx - ax) * t + nx, ay + (by - ay) * t + ny), a2, "MC") for t in (0.5, 0.35, 0.65, 0.2, 0.8)]
        rot.poner(msp, "CALLE", cands, min(lam.mm(MM_ROTULO), grosor * 0.35), CAPA_NOTA)


def _planta(msp: Modelspace, esc: Escena, lote_pts: list[Punto], lam: Lamina, rot: Rotulos) -> None:
    marco = esc.marco
    ang = _angulo_legible(marco.angulo_grados)
    mm = lam.mm
    lote = Polygon(lote_pts)
    borde = LineString([*lote_pts, lote_pts[0]])

    # obstáculos fijos para los rótulos: el deslinde y la casa
    rot.ocupar(borde.buffer(mm(0.5)))
    rot.ocupar(esc.huella.buffer(mm(0.5)))

    _calle(msp, esc, lam, rot, ang)

    # franja de distanciamiento (achurado ralo) y área edificable (trazos)
    if not esc.franja.is_empty:
        _achurado(msp, esc.franja, CAPA_DISTANCIAMIENTO, lam, separacion_mm=2.6, angulo=90.0, transparencia=0.35)
        _contornos(msp, esc.franja, CAPA_DISTANCIAMIENTO)
    if not esc.edificable.is_empty:
        _contornos(msp, esc.edificable, CAPA_DISTANCIAMIENTO, lineweight=25, **_trazo(lam, "NB-TRAZOS"))

    # antejardín: achurado algo más denso; su contorno es una polilínea cerrada (la lectura deduce el frente)
    if not esc.antejardin.is_empty:
        _achurado(msp, esc.antejardin, CAPA_ANTEJARDIN, lam, separacion_mm=1.6, transparencia=0.3)
        _contornos(msp, esc.antejardin, CAPA_ANTEJARDIN)

    # muros adosados al deslinde
    for muro in getattr(esc, "adosamientos", None) or []:
        for ln in partes(muro):
            if isinstance(ln, LineString) and ln.length > 1e-6:
                _polilinea(msp, list(ln.coords), CAPA_DISTANCIAMIENTO, cerrada=False, const_width=mm(0.7))
                rot.ocupar(ln.buffer(mm(0.6)))

    # lote: UNA polilínea cerrada, en el orden del lote, desde el vértice 0 (grosor por capa: 0,50 mm)
    _polilinea(msp, lote_pts, CAPA_LOTE, cerrada=True)

    # huella: tinte suave + UNA polilínea cerrada, en el orden de la huella de la VIT
    _sombreado(msp, esc.huella, CAPA_HUELLA, transparencia=0.72)
    pl = _polilinea(msp, list(esc.huella.exterior.coords)[:-1], CAPA_HUELLA, cerrada=True)
    # marca: «el vértice 0 de esta polilínea es el vértice 0 de la VIT». Mover, girar o invertir la
    # polilínea en CAD la conserva; redibujarla (RECTANG, PLINE) no. Ver `asociar_fachadas`.
    pl.set_xdata(APPID, [(1000, MARCA_ORDEN_VIT)])

    # lo que no cumple: achurado rojo y su contorno
    for _, g in esc.fallas:
        _achurado(msp, g, CAPA_FALLA, lam, separacion_mm=0.9, angulo=90.0, transparencia=0.15)
        for parte in partes(g):  # las fallas lineales van con grosor para que se vean
            _contornos(msp, parte, CAPA_FALLA, **({"const_width": mm(0.5)} if isinstance(parte, LineString) else {}))

    # cotas: lados del lote (afuera) y distancias de la casa a cada deslinde
    for c in esc.cotas:
        if c.tipo == "lado":
            _cota(msp, lam, c.p0, c.p1, -mm(7.0), rot=rot)  # el lote es antihorario: afuera queda a la derecha
    # una cota por lado (la que no cumple o la más corta): un lado partido en tramos daría varias casi iguales
    puestas: list[tuple[Punto, Punto]] = []
    lados_vistos: set[str] = set()
    for c in sorted((c for c in esc.cotas if c.tipo != "lado"), key=lambda c: (c.ok is not False, math.dist(c.p0, c.p1))):
        if c.ok is not False and c.lado and c.lado in lados_vistos:
            continue
        if any(_cota_repetida(c.p0, c.p1, q0, q1, mm(2.5)) for q0, q1 in puestas):
            continue  # dos deslindes que se juntan en un vértice dan la misma cota: una basta
        lados_vistos.add(c.lado or "")
        puestas.append((c.p0, c.p1))
        _cota(msp, lam, c.p0, c.p1, 0.0, None if c.ok is None or c.ok else 1, rot=rot)

    _marcas_de_corte(msp, esc, lam, rot)

    # rótulos (lo más importante primero)
    _rotulos_vivienda(msp, esc, lam, rot)
    _rotulos_calle(msp, esc, lam, rot, ang)
    zonas: list[list[Any]] = []
    for cid, g in esc.fallas:
        tit = next((c["titulo"] for c in esc.chequeos if c["id"] == cid), cid).split(" (")[0].lower()
        for z in zonas:
            if z[0].buffer(lam.mm(1.0)).intersects(g):
                z[0] = unary_union([z[0], g])
                z[1].append(tit)
                break
        else:
            zonas.append([g, [tit]])
    for g, tits in zonas:
        _rotulo_falla(msp, esc, lam, rot, g, "no cumple: " + lista_es(list(dict.fromkeys(tits))))
    if not esc.antejardin.is_empty:
        _rotulo_en(msp, rot, lam, esc.antejardin, "antejardín · no se construye", CAPA_NOTA)
    if not esc.franja.is_empty:
        _rotulo_en(msp, rot, lam, esc.franja, "distanciamiento a los vecinos", CAPA_NOTA)
    if not esc.edificable.is_empty:
        _rotulo_edificable(msp, esc, lam, rot)
    for muro in getattr(esc, "adosamientos", None) or []:
        for ln in partes(muro):
            if isinstance(ln, LineString) and ln.length > 1e-6:
                (ax, ay), (bx, by) = ln.coords[0], ln.coords[-1]
                c = ln.interpolate(0.5, normalized=True)
                a2 = _angulo_legible(math.degrees(math.atan2(by - ay, bx - ax)))
                n = (-(by - ay) / ln.length * mm(2.5), (bx - ax) / ln.length * mm(2.5))
                rot.poner(msp, "muro adosado", [((c.x + n[0], c.y + n[1]), a2, "MC"), ((c.x - n[0], c.y - n[1]), a2, "MC")],
                          mm(MM_CHICO), CAPA_NOTA, mascara=True)
    _rotulos_deslindes(msp, esc, lote_pts, lam, rot)


def _cota_repetida(a0: Punto, a1: Punto, b0: Punto, b1: Punto, tol: float) -> bool:
    """¿Las dos cotas se dibujarían casi una encima de la otra? (mismo extremo y casi la misma dirección)"""
    if min(math.dist(a0, b0), math.dist(a1, b1), math.dist(a0, b1), math.dist(a1, b0)) > tol:
        return False
    ua = math.atan2(a1[1] - a0[1], a1[0] - a0[0])
    ub = math.atan2(b1[1] - b0[1], b1[0] - b0[0])
    d = abs((ua - ub + math.pi / 2) % math.pi - math.pi / 2)
    return d < math.radians(20.0)


def _rotulos_vivienda(msp: Modelspace, esc: Escena, lam: Lamina, rot: Rotulos) -> None:
    """«VIVIENDA» y sus medidas al centro de la casa (en la capa de la casa: se mueven con ella)."""
    marco = esc.marco
    hb = marco.a_marco(esc.huella).bounds
    ancho, fondo = hb[2] - hb[0], hb[3] - hb[1]
    ang = _angulo_legible(marco.angulo_grados)
    c = esc.huella.representative_point() if not esc.huella.contains(esc.huella.centroid) else esc.huella.centroid
    zona: BaseGeometry = esc.huella
    if esc.fallas:  # el rótulo, en la parte de la casa que no está achurada en rojo (si es la mayor parte)
        libre = esc.huella.difference(unary_union([g for _, g in esc.fallas]).buffer(lam.mm(1.0)))
        pols = [p for p in partes(libre) if isinstance(p, Polygon)]
        if pols and max(p.area for p in pols) > 0.5 * esc.huella.area:
            zona = max(pols, key=lambda p: p.area)
            c = polylabel(zona, tolerance=0.05)
    t1, t2 = "VIVIENDA", f"{num_es(ancho, 2)} × {num_es(fondo, 2)} m"
    h0 = min(lam.mm(MM_ROTULO), 0.16 * min(ancho, fondo))
    # la letra más grande con la que ambos renglones caben en la casa (o solo «VIVIENDA», más chica)
    for f, con_medidas in ((1.0, True), (0.85, True), (0.72, True), (1.0, False), (0.8, False), (0.65, False)):
        h = h0 * f
        h2 = h * 0.8
        dx, dy = (-math.sin(math.radians(ang)) * 0.7 * h, math.cos(math.radians(ang)) * 0.7 * h) if con_medidas else (0, 0)
        cajas = [caja_texto(t1, (c.x + dx, c.y + dy), h, ang, margen=0.1)]
        if con_medidas:
            cajas.append(caja_texto(t2, (c.x - dx, c.y - dy), h2, ang, margen=0.1))
        if all(zona.contains(k) for k in cajas):
            break
    if not con_medidas:
        t2 = ""
    _texto(msp, t1, (c.x + dx, c.y + dy), h, CAPA_HUELLA, rot=ang, color=7)
    rot.ocupar(caja_texto(t1, (c.x + dx, c.y + dy), h, ang))
    if t2:
        _texto(msp, t2, (c.x - dx, c.y - dy), h2, CAPA_HUELLA, rot=ang, color=7)
        rot.ocupar(caja_texto(t2, (c.x - dx, c.y - dy), h2, ang))


def _rotulo_falla(msp: Modelspace, esc: Escena, lam: Lamina, rot: Rotulos, g: BaseGeometry, txt: str) -> None:
    """Rótulo rojo de una falla: adentro si cabe; si no, donde haya lugar alrededor, con una línea guía."""
    mm = lam.mm
    h = mm(MM_CHICO)
    info = _a_lo_largo(g)
    if info is not None:
        rp, ang, grosor = info
        hh = min(h, grosor * 0.45)
        if hh >= mm(1.4) and rot.poner(msp, txt, [((rp.x, rp.y), ang, "MC")], hh, CAPA_FALLA, mascara=True,
                                       dentro=g.buffer(mm(0.2))):
            return
    c = g.representative_point() if not g.is_empty else None
    if c is None:
        return
    cands: list[Candidato] = []
    w = ancho_texto(txt, h)
    if info is not None:  # a lo largo de la falla, a continuación de sus extremos (queda sobre la misma franja)
        rp, ang, _ = info
        ux, uy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        proy = [(x - rp.x) * ux + (y - rp.y) * uy for x, y in partes_coords(g)]
        for t in (max(proy) + w / 2 + mm(2.0), min(proy) - w / 2 - mm(2.0)):
            for extra in (0.0, mm(4.0), mm(8.0)):
                tt = t + (extra if t > 0 else -extra)
                cands.append(((rp.x + ux * tt, rp.y + uy * tt), ang, "MC"))
    x0, y0, x1, y1 = esc.lote.bounds
    limite = box(x0 - mm(22), y0 - mm(22), x1 + mm(22), y1 + mm(22))
    for r in (7, 10, 14, 19, 25, 32, 40):
        for grados in (180, 0, 150, 210, 30, 330, 120, 240, 60, 300, 90, 270):
            a = math.radians(grados)
            px, py = c.x + math.cos(a) * mm(r), c.y + math.sin(a) * mm(r)
            if not limite.contains(Point(px, py)):
                continue
            al = "ML" if math.cos(a) > 0.3 else ("MR" if math.cos(a) < -0.3 else ("BC" if math.sin(a) > 0 else "TC"))
            q = nearest_points(g, Point(px, py))[0]
            cands.append(((px, py), 0.0, al, (q.x, q.y)))
    caja = rot.poner(msp, txt, cands, h, CAPA_FALLA, mascara=True, forzar=True)
    if caja is not None:
        rot.ocupar(caja.buffer(mm(0.5)))


def partes_coords(g: BaseGeometry) -> list[Punto]:
    out: list[Punto] = []
    for p in partes(g):
        if isinstance(p, Polygon):
            out.extend(p.exterior.coords)
        elif isinstance(p, LineString):
            out.extend(p.coords)
    return out


def _rotulo_edificable(msp: Modelspace, esc: Escena, lam: Lamina, rot: Rotulos) -> None:
    """«área edificable» dentro del área, junto a su borde superior (en el marco del frente)."""
    marco = esc.marco
    ang = _angulo_legible(marco.angulo_grados)
    ef = marco.a_marco(esc.edificable)
    pols = [p for p in partes(ef) if isinstance(p, Polygon) and p.area > 1e-6]
    if not pols:
        return
    mayor = max(pols, key=lambda p: p.area)
    x0, y0, x1, y1 = mayor.bounds
    h = lam.mm(MM_CHICO)
    cands = []
    for fy in (1.0, 0.0):
        for fx in (0.5, 0.25, 0.75):
            y = y1 - 1.6 * h if fy else y0 + 1.6 * h
            cands.append((marco.punto_a_mundo(x0 + fx * (x1 - x0), y), ang, "MC"))
    # formas irregulares: alrededor del punto más adentro del área
    q = polylabel(mayor, tolerance=0.1)
    for dx, dy in ((0, 0), (0, 3), (0, -3), (-6, 0), (6, 0), (0, 6), (0, -6)):
        cands.append((marco.punto_a_mundo(q.x + dx * h, q.y + dy * h), ang, "MC"))
    rot.poner(msp, "área edificable", cands, h, CAPA_DISTANCIAMIENTO, dentro=marco.a_mundo(mayor))


def _rotulos_deslindes(msp: Modelspace, esc: Escena, lote_pts: list[Punto], lam: Lamina, rot: Rotulos) -> None:
    """«línea oficial», «deslinde izquierdo»…: afuera, paralelos al lado y más allá de su cota."""
    n = len(lote_pts)
    por_lado: dict[str, list[int]] = {}
    for arista, lado, _ in esc.deslindes:
        if 0 <= arista < n:
            por_lado.setdefault(lado, []).append(arista)
    calles = unary_union([esc.calle, *esc.calles_extra]).buffer(0.05)
    h = lam.mm(MM_CHICO)
    for lado, aristas in por_lado.items():
        largo = lambda i: math.dist(lote_pts[i], lote_pts[(i + 1) % n])  # noqa: E731
        for i in sorted(aristas, key=largo, reverse=True)[:1]:
            p, q = lote_pts[i], lote_pts[(i + 1) % n]
            L = math.dist(p, q)
            if L < 1e-6:
                continue
            ux, uy = (q[0] - p[0]) / L, (q[1] - p[1]) / L
            nx, ny = uy, -ux  # afuera (lote antihorario)
            seg = LineString([p, q])
            es_calle = seg.intersection(calles).length > 0.5 * L
            txt = LADO_TXT.get(lado, f"deslinde {lado}")
            if es_calle and lado != "frente":
                txt = "línea oficial (calle lateral)"
            a = _angulo_legible(math.degrees(math.atan2(uy, ux)))
            cands = []
            for d in ((lam.mm(2.2), lam.mm(13.5)) if es_calle else (lam.mm(13.0), lam.mm(2.2))):
                for f in (0.5, 0.3, 0.7, 0.18, 0.82):
                    cands.append(((p[0] + ux * L * f + nx * d, p[1] + uy * L * f + ny * d), a, "MC"))
            for f in (0.5, 0.3, 0.7):  # adentro, junto al deslinde
                cands.append(((p[0] + ux * L * f - nx * lam.mm(2.0), p[1] + uy * L * f - ny * lam.mm(2.0)), a, "MC"))
            rot.poner(msp, txt, cands, h, CAPA_NOTA, color=GRIS, mascara=True)


def _marcas_de_corte(msp: Modelspace, esc: Escena, lam: Lamina, rot: Rotulos) -> None:
    """Dónde se cortó: trazos gruesos con la letra del corte (A-A de la calle al fondo, B-B de lado a lado)
    y una flecha hacia donde se mira."""
    marco = esc.marco
    mm = lam.mm
    hf = marco.a_marco(esc.huella).bounds
    lf = marco.a_marco(esc.lote).bounds
    cf = marco.a_marco(esc.calle).bounds
    cx, cy = (hf[0] + hf[2]) / 2, (hf[1] + hf[3]) / 2
    nombres = [c.nombre for c in esc.cortes]
    marcas = []
    if "longitudinal" in nombres:  # A-A: a lo largo del eje y del marco; se mira hacia la izquierda (−x)
        marcas.append(("A", [(cx, cf[1] - mm(4.0)), (cx, cf[1] - mm(10.0))], (-1.0, 0.0)))
        marcas.append(("A", [(cx, lf[3] + mm(14.0)), (cx, lf[3] + mm(20.0))], (-1.0, 0.0)))
    if "transversal" in nombres:  # B-B: a lo ancho; se mira hacia el fondo (+y)
        marcas.append(("B", [(lf[0] - mm(14.0), cy), (lf[0] - mm(20.0), cy)], (0.0, 1.0)))
        marcas.append(("B", [(lf[2] + mm(14.0), cy), (lf[2] + mm(20.0), cy)], (0.0, 1.0)))
    for letra, (a, b), (vx, vy) in marcas:
        pa, pb = marco.punto_a_mundo(*a), marco.punto_a_mundo(*b)
        _linea(msp, pa, pb, CAPA_NOTA, lineweight=50)
        # flecha (triángulo lleno) en el extremo exterior, hacia donde se mira
        ex, ey = b
        t = mm(2.0)
        tri = [(ex + vx * t * 1.8, ey + vy * t * 1.8), (ex - vy * t * 0.6, ey + vx * t * 0.6),
               (ex + vy * t * 0.6, ey - vx * t * 0.6)]
        tri_w = [marco.punto_a_mundo(*p) for p in tri]
        _sombreado(msp, Polygon(tri_w), CAPA_NOTA)
        # la letra, más allá del extremo
        dx, dy = (b[0] - a[0]), (b[1] - a[1])
        L = math.hypot(dx, dy) or 1.0
        pl = marco.punto_a_mundo(b[0] + dx / L * mm(3.2), b[1] + dy / L * mm(3.2))
        _texto(msp, letra, pl, mm(3.0), CAPA_NOTA, rot=_angulo_legible(marco.angulo_grados))
        rot.ocupar(LineString([pa, pb]).buffer(mm(1.0)))
        rot.ocupar(Polygon(tri_w).buffer(mm(0.5)))
        rot.ocupar(Point(pl).buffer(mm(2.6)))


def _norte(msp: Modelspace, lam: Lamina, rot: Rotulos, caja: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    """Norte: círculo con una flecha mitad llena y la «N». Arriba a la derecha de la planta, donde esté libre."""
    mm = lam.mm
    r = mm(5.0)
    x0, y0, x1, y1 = caja
    cands = [(x1 - r, y1 - r - mm(5)), (x0 + r, y1 - r - mm(5)), (x1 + r + mm(4), y1 - r - mm(5)),
             (x1 + r + mm(4), y1 - 3 * r - mm(8))]
    cx, cy = next(((x, y) for x, y in cands if rot.libre(Point(x, y).buffer(r + mm(4.5)))), cands[2])
    msp.add_circle((cx, cy), r, dxfattribs=_attrs(CAPA_NOTA))
    punta, base_i, base_d, centro = (cx, cy + r * 0.92), (cx - r * 0.42, cy - r * 0.72), (cx + r * 0.42, cy - r * 0.72), (cx, cy - r * 0.38)
    _sombreado(msp, Polygon([punta, centro, base_d]), CAPA_NOTA)
    _polilinea(msp, [punta, base_d, centro, base_i], CAPA_NOTA, cerrada=True)
    _texto(msp, "N", (cx, cy + r + mm(1.2)), mm(3.0), CAPA_NOTA, alin="BC")
    rot.ocupar(Point(cx, cy).buffer(r + mm(4.5)))
    return (min(x0, cx - r), min(y0, cy - r), max(x1, cx + r), max(y1, cy + r + mm(4.5)))


def _titulo_vista(msp: Modelspace, lam: Lamina, x: float, y: float, titulo: str, sub: str) -> float:
    """Título de una vista con su raya y una línea chica debajo («esc. 1:250»). Devuelve la y inferior."""
    mm = lam.mm
    h = mm(MM_TITULO_VISTA)
    _texto(msp, titulo, (x, y), h, CAPA_NOTA, alin="TL")
    w = ancho_texto(titulo, h)
    y_raya = y - h - mm(1.4)
    _linea(msp, (x, y_raya), (x + w, y_raya), CAPA_NOTA, lineweight=35)
    if sub:
        _texto(msp, sub, (x, y_raya - mm(1.2)), mm(MM_CHICO), CAPA_NOTA, alin="TL", color=GRIS)
        return y_raya - mm(1.2) - mm(MM_CHICO) * 1.3
    return y_raya


def _escala_grafica(msp: Modelspace, lam: Lamina, x: float, y: float) -> float:
    """Escala gráfica (0 … L m, en tramos alternados) con su esquina superior izquierda en (x, y). Devuelve x final."""
    mm = lam.mm
    largo = max((L for L in (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000) if L * 1000 / lam.escala <= 42.0),
                default=1)
    partes_ = 5 if largo in (5, 50, 500) else 4
    paso = largo / partes_
    alto = mm(1.4)
    for i in range(partes_):
        celda = [(x + i * paso, y - alto), (x + (i + 1) * paso, y - alto), (x + (i + 1) * paso, y), (x + i * paso, y)]
        if i % 2 == 0:
            _sombreado(msp, Polygon(celda), CAPA_NOTA)
        _polilinea(msp, celda, CAPA_NOTA, cerrada=True)
    h = mm(MM_CHICO)
    _texto(msp, "0", (x, y - alto - mm(1.0)), h, CAPA_NOTA, alin="TC")
    _texto(msp, num_es(largo / 2) if partes_ == 4 else num_es(2 * paso), (x + (2 * paso), y - alto - mm(1.0)), h,
           CAPA_NOTA, alin="TC")
    _texto(msp, f"{num_es(largo)} m", (x + largo, y - alto - mm(1.0)), h, CAPA_NOTA, alin="TC")
    return x + largo + ancho_texto(f"{num_es(largo)} m", h) / 2


# --------------------------------------------------------------------------- cortes


def _corte(msp: Modelspace, c: Corte, x0: float, y_tope: float, lam: Lamina, letra: str) -> tuple[float, float]:
    """Dibuja un corte con su esquina superior izquierda en (x0, y_tope). Devuelve (y_inferior, x_derecha).

    Primero toda la geometría (que queda como obstáculo) y después los rótulos, donde estén libres."""
    mm = lam.mm
    s0, s1, zmax = c.extension
    base = y_tope - zmax
    rot = Rotulos()
    h = mm(MM_CHICO)

    def P(s: float, z: float) -> Punto:
        return (x0 + (s - s0), base + z)

    def ocupar_linea(a: Punto, b: Punto, ancho_mm: float = 0.35) -> None:
        rot.ocupar(LineString([a, b]).buffer(mm(ancho_mm)))

    # terreno: línea gruesa y una franja achurada bajo ella
    _linea(msp, P(s0, 0), P(s1, 0), CAPA_NOTA, lineweight=50)
    terreno = Polygon([P(s0, 0), P(s1, 0), P(s1, -mm(2.2)), P(s0, -mm(2.2))])
    _achurado(msp, terreno, CAPA_NOTA, lam, separacion_mm=0.9, color=GRIS)
    rot.ocupar(terreno.buffer(mm(0.3)))
    # deslindes: eje vertical fino
    for s in c.suelo:
        _linea(msp, P(s, -mm(2.2)), P(s, zmax * 0.92), CAPA_NOTA, color=GRIS, **_trazo(lam, "NB-EJE"))
        ocupar_linea(P(s, 0), P(s, zmax * 0.92))

    # vivienda en corte
    if c.edificio and c.altura is not None:
        e0, e1 = c.edificio
        rect = [P(e0, 0), P(e1, 0), P(e1, c.altura), P(e0, c.altura)]
        _sombreado(msp, Polygon(rect), CAPA_RASANTE, color=COLOR_CASA, transparencia=0.72)
        _polilinea(msp, rect, CAPA_RASANTE, cerrada=True, color=COLOR_CASA, lineweight=35)
        rot.ocupar(Polygon(rect).buffer(mm(0.4)))
        _cota(msp, lam, P(e1, 0), P(e1, c.altura), -mm(5.0), rot=rot)  # a la derecha del volumen
        hv = min(h, 0.25 * (e1 - e0))
        if (e1 - e0) > ancho_texto("vivienda", hv) * 1.3:
            _texto(msp, "vivienda", P((e0 + e1) / 2, c.altura / 2), hv, CAPA_RASANTE, color=7)

    # lo que no cumple
    for g in c.fallas:
        pol = Polygon([P(x, y) for x, y in list(g.exterior.coords)[:-1]])
        _achurado(msp, pol, CAPA_FALLA, lam, separacion_mm=0.9, angulo=90.0, transparencia=0.15)
        _contornos(msp, pol, CAPA_FALLA)
        rot.ocupar(pol)

    # altura máxima del plan
    if c.altura_max is not None:
        a_max, b_max = P(c.suelo[0], c.altura_max), P(c.suelo[1], c.altura_max)
        _linea(msp, a_max, b_max, CAPA_RASANTE, **_trazo(lam, "NB-EJE"))
        ocupar_linea(a_max, b_max)

    # rasantes desde su origen y con su ángulo, hasta el borde del corte; el ángulo, con un arco en el origen
    rasantes = []
    for r in c.rasantes:
        tg = math.tan(math.radians(min(r.grados, 89.9)))
        s_fin = min(max(r.s0 + r.sentido * zmax / tg, s0), s1)
        z_fin = abs(s_fin - r.s0) * tg
        a, b = P(r.s0, 0), P(s_fin, z_fin)
        _linea(msp, a, b, CAPA_RASANTE, **_trazo(lam, "NB-TRAZOS"))
        ocupar_linea(a, b, 0.45)
        radio = mm(6.0)
        ini, fin = (0.0, r.grados) if r.sentido > 0 else (180.0 - r.grados, 180.0)
        msp.add_arc(a, radio, ini, fin, dxfattribs=_attrs(CAPA_RASANTE))
        arco = [(a[0] + radio * math.cos(math.radians(t)), a[1] + radio * math.sin(math.radians(t)))
                for t in (ini + (fin - ini) * i / 8 for i in range(9))]
        rot.ocupar(LineString(arco).buffer(mm(0.3)))
        rasantes.append((r, a, b, radio, ini, fin))

    # antejardín y distanciamientos: un trazo vertical
    marcas = []
    for s, txt in c.marcas:
        capa = CAPA_ANTEJARDIN if txt.startswith("antejard") else CAPA_DISTANCIAMIENTO
        a, b = P(s, 0), P(s, zmax * 0.72)
        _linea(msp, a, b, capa, **_trazo(lam, "NB-TRAZOS"))
        ocupar_linea(a, b)
        marcas.append((txt, a, b))

    # --- rótulos (primero los atados a un punto: el ángulo junto a su arco)
    for r, a, b, radio, ini, fin in rasantes:
        medio = math.radians((ini + fin) / 2)
        q = (a[0] + math.cos(medio) * (radio + mm(1.0)), a[1] + math.sin(medio) * (radio + mm(1.0)))
        al = "BL" if r.sentido > 0 else "BR"
        rot.poner(msp, f"{num_es(r.grados, 1)}°", [(q, 0.0, al), ((q[0], q[1] + mm(2.5)), 0.0, al)], h, CAPA_RASANTE,
                  forzar=True)
    # nombres de los deslindes bajo el terreno (en una segunda fila si los dos no caben en la primera)
    for s, txt, al in ((c.suelo[0], c.izquierda, "TL"), (c.suelo[1], c.derecha, "TR")):
        nombre = {"calle": "línea oficial", "fondo": "deslinde fondo", "izquierda": "deslinde izq.",
                  "derecha": "deslinde der."}.get(txt, txt)
        rot.poner(msp, nombre, [(P(s, -mm(3.4)), 0.0, al), (P(s, -mm(3.4) - 1.5 * h), 0.0, al)], h, CAPA_NOTA,
                  color=GRIS, forzar=True)
    if c.calle:
        cm = (c.calle[0] + c.calle[1]) / 2
        ancho_c = c.calle[1] - c.calle[0]
        rot.poner(msp, "calle", [(P(cm + f * ancho_c, -mm(3.4)), 0.0, "TC") for f in (0.0, -0.25, 0.25)]
                  + [(P(cm + f * ancho_c, mm(1.5)), 0.0, "BC") for f in (-0.25, 0.25)]
                  + [(P(cm, -mm(3.4) - 1.5 * h), 0.0, "TC")], h, CAPA_NOTA, color=GRIS)
    if c.altura_max is not None:
        txt = f"altura máxima {fm(c.altura_max)}"
        a_max, b_max = P(c.suelo[0], c.altura_max), P(c.suelo[1], c.altura_max)
        cands = []
        pasos = max(1, int((b_max[0] - a_max[0]) / mm(1.5)))
        for dy, al in ((mm(1.0), "BL"), (-mm(1.0), "TL")):
            cands += [((a_max[0] + mm(1.5) + i * mm(1.5), a_max[1] + dy), 0.0, al) for i in range(pasos)]
        if not rot.poner(msp, txt, cands, h, CAPA_RASANTE):
            # sin lugar entre los deslindes: como cota de nivel, afuera a la derecha, con la línea prolongada
            x_fuera = max([b_max[0]] + [x for _, a, b, radio, *_ in rasantes for x in (a[0] + radio, b[0])]) + mm(2.0)
            _linea(msp, b_max, (x_fuera, b_max[1]), CAPA_RASANTE, **_trazo(lam, "NB-EJE"))
            rot.poner(msp, txt, [((x_fuera + mm(1.0), b_max[1]), 0.0, "ML")], h, CAPA_RASANTE, forzar=True)
    for r, a, b, radio, ini, fin in rasantes:
        # «rasante» junto a la línea, por fuera (del lado de donde nace)
        cands = []
        for f in (0.92, 0.8, 0.68, 0.56):
            x, y = a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f
            if r.sentido > 0:
                cands.append(((x - mm(2.6), y), 0.0, "MR"))
            else:
                cands.append(((x + mm(2.6), y), 0.0, "ML"))
        rot.poner(msp, "rasante", cands, h, CAPA_RASANTE)
    for txt, a, b in marcas:
        gap_izq, gap_der = 0.7 * h + mm(0.6), 0.3 * h + mm(0.7)
        cands = []
        for dy in (0.0, -mm(3.0), -mm(6.0)):
            cands.append(((b[0] - gap_izq, b[1] + dy), 90.0, "BR"))
            cands.append(((b[0] + gap_der, b[1] + dy), 90.0, "TR"))
        cands.append(((b[0], b[1] + mm(1.0)), 0.0, "BC"))
        corto = txt.replace("distanciamiento", "dist.")
        if not rot.poner(msp, txt, cands, h, CAPA_NOTA, color=GRIS):
            rot.poner(msp, corto, cands, h, CAPA_NOTA, color=GRIS)

    # título bajo el corte
    y_tit = base - mm(8.0)
    nombre = {"longitudinal": "de la calle al fondo", "transversal": "de lado a lado, mirando desde la calle"}.get(
        c.nombre, c.titulo)
    y_fin = _titulo_vista(msp, lam, x0, y_tit, f"CORTE {letra}-{letra}", nombre)
    x_der = x0 + (s1 - s0)
    if rot.ocupado:
        x_der = max(x_der, unary_union(rot.ocupado).bounds[2])
    return y_fin, x_der + mm(6.0)


# --------------------------------------------------------------------------- cuadro de rótulos y detalle


def _estado(c: dict[str, Any]) -> str:
    return str(c.get("estado") or "sin_dato")


def _titulo_corto(c: dict[str, Any]) -> str:
    if c.get("id") in TITULO_CONDICION and not c.get("titulo"):
        return TITULO_CONDICION[c["id"]]
    t = c.get("titulo") or c.get("texto") or str(c.get("id") or "").replace("_", " ")
    return TITULO_CONDICION.get(c.get("id"), str(t).split(" (")[0])


def _num(v: Any, dec: int = 2) -> str:
    return num_es(float(v), dec)


def linea_corta(c: dict[str, Any]) -> str:
    """Un chequeo en una línea corta: qué es, lo medido y lo exigido. El detalle va en NB-DETALLE."""
    est = _estado(c)
    tit = _titulo_corto(c)
    cid, v, lim, u = c.get("id"), c.get("valor"), c.get("limite"), c.get("unidad")
    num = isinstance(v, (int, float)) and not isinstance(v, bool)
    nlim = isinstance(lim, (int, float)) and not isinstance(lim, bool)
    if est == "no_cumple":
        if cid == "rasante" and num and nlim:
            return f"{tit}: {_num(v)} m de alto; la rasante permite {_num(lim)} m"
        if cid in ("distanciamientos", "antejardin") and num and nlim:
            if v < 0:
                return f"{tit}: cruza el deslinde ({_num(-v)} m); mín. {_num(lim)} m"
            return f"{tit}: a {_num(v)} m; mín. {_num(lim)} m"
        if cid == "dentro_del_lote" and num:
            return f"{tit}: {num_es(float(v), 1)} m² fuera del lote"
        if cid in ("ocupacion_suelo",) and num and nlim:
            return f"{tit}: {num_es(100 * float(v), 1)} %; máx. {num_es(100 * float(lim), 1)} %"
        if num and nlim:
            unidad = {"m2": "m²", "coeficiente": ""}.get(str(u), str(u or ""))
            unidad = f" {unidad}" if unidad else ""
            signo = "máx." if float(v) > float(lim) else "mín."
            dec = 0 if u == "viviendas" else 2
            return f"{tit}: {_num(v, dec)}{unidad}; {signo} {_num(lim, dec)}{unidad}"
        frase = str(c.get("frase") or "").split(". ")[0].rstrip(".")
        return f"{tit}: {frase}" if frase else f"{tit}: no cumple"
    if est == "por_confirmar":
        return f"{tit}: a confirmar con la DOM"
    if est == "requiere_complemento":
        return f"{tit}: requiere complemento"
    if est == "sin_dato":
        return f"{tit}: sin dato"
    return f"{tit}: cumple"


def _fuente_txt(c: dict[str, Any]) -> str | None:
    f = c.get("fuente")
    return (f.get("texto") if isinstance(f, dict) else str(f)) if f else None


def _condiciones(esc: Escena) -> list[dict[str, Any]]:
    return [{**c, "titulo": TITULO_CONDICION.get(c["id"], str(c["id"]).replace("_", " ").capitalize()) + " (art. 6.2.9)"}
            for c in (getattr(esc, "condiciones", None) or [])]


def lineas_detalle(esc: Escena, otro: Evaluacion | None = None, ev: Evaluacion | None = None
                   ) -> list[tuple[str, str | None]]:
    """Todo lo que el motor revisó, en renglones (texto, estado o None): veredicto, cada chequeo con su
    frase y su fuente, las condiciones del régimen, los complementos y las notas. Es lo que muestra la capa
    NB-DETALLE y lo que NBDETALLE escribe en la línea de comandos."""
    L: list[tuple[str, str | None]] = []
    vtxt = VEREDICTO_TXT.get(esc.veredicto) or VEREDICTO_DXF.get(esc.veredicto) or esc.veredicto
    L.append((f"Detalle · {getattr(esc, 'vit_nombre', '') or esc.titulo} en {getattr(esc, 'lote_nombre', '')}", None))
    L.append((f"Régimen: {getattr(esc, 'regimen_txt', '')} · Veredicto: {vtxt}", None))
    if otro is not None:
        L.append((f"Con {REGIMEN_CORTO.get(otro.regimen, otro.regimen)}: "
                  f"{VEREDICTO_TXT.get(otro.veredicto, otro.veredicto).lower()}.", None))
        if ev is not None:
            from .verificar import frase_comparacion

            g, a = (ev, otro) if ev.regimen == "general" else (otro, ev)
            L.append((frase_comparacion(g.verificacion, a.verificacion), None))
    grupos = list(dict.fromkeys([*GRUPO_TXT, *(c.get("grupo") for c in esc.chequeos)]))
    for gr in grupos:
        chs = [c for c in esc.chequeos if c.get("grupo") == gr]
        if not chs:
            continue
        L.append(("", None))
        L.append((GRUPO_TXT.get(gr) or str(gr).replace("_", " ").capitalize(), None))
        for c in chs:
            L.append((_renglon_detalle(c), _estado(c)))
    cond = _condiciones(esc)
    if cond:
        L.append(("", None))
        L.append(("Condiciones para acogerse al régimen (OGUC art. 6.2.9)", None))
        for c in cond:
            L.append((_renglon_detalle(c), _estado(c)))
    fichas = (esc.resultado or {}).get("fichas") or []
    if fichas:
        L.append(("", None))
        L.append(("Lo que este lote le agrega a la VIT", None))
        for f in fichas:
            costo = "sin precio histórico todavía" if f.get("costo_minimo_uf") is None else f"desde {num_es(f['costo_minimo_uf'], 1)} UF"
            alts = ", ".join((a.get("titulo") or a.get("id") or "") + (" (más verde)" if a.get("mas_verde") else "")
                             for a in f.get("alternativas") or []) or "sin alternativas cargadas"
            L.append((f"{f.get('titulo') or f.get('id')}: {costo}. Alternativas: {alts}.", None))
    if esc.notas:
        L.append(("", None))
        L.append(("Notas", None))
        L.extend((f"· {n}", None) for n in esc.notas)
    return L


def _renglon_detalle(c: dict[str, Any]) -> str:
    est = _estado(c)
    tit = c.get("titulo") or c.get("texto") or str(c.get("id") or "").replace("_", " ")
    frase = c.get("frase") or ""
    fuente = _fuente_txt(c)
    return (f"[{ESTADO_TXT.get(est, est.replace('_', ' '))}] {tit}: {frase}" if frase else f"[{est}] {tit}") + \
        (f" (Fuente: {fuente})" if fuente else "")


def _detalle_mtext(lineas: list[tuple[str, str | None]]) -> str:
    out = []
    for i, (txt, est) in enumerate(lineas):
        if est is None:
            esc_h = "1.5" if i == 0 else ("1.2" if txt and not txt.startswith("·") and len(txt) < 70 else "1")
            out.append(("{\\H" + esc_h + "x;" + _mtexto(txt) + "}") if esc_h != "1" else _mtexto(txt))
        else:
            etiqueta, _, resto = txt.partition("] ")
            out.append("{\\C%d;%s]} %s" % (COLOR_ESTADO.get(est, 7), _mtexto(etiqueta), _mtexto(resto)))
    return "\\P".join(out)


@dataclasses.dataclass
class _Renglon:
    texto: str
    h_mm: float
    color: int | None = None
    antes_mm: float = 0.0  # espacio antes
    linea_antes: bool = False  # raya separadora antes


def _renglones_cajetin(esc: Escena, otro: Evaluacion | None, en_vivo: bool, lam: Lamina, ancho_mm: float
                       ) -> tuple[list[_Renglon], list[_Renglon], list[_Renglon]]:
    """(arriba, veredicto y lo que hay que mirar, notas y pie) del cuadro de rótulos, ya envueltos al ancho."""
    k = lam.k

    def env(txt: str, h: float, color: int | None = None, antes: float = 0.0, linea: bool = False) -> list[_Renglon]:
        rs = [_Renglon(t, h, color) for t in envolver(txt, h * k, ancho_mm * k)]
        rs[0].antes_mm, rs[0].linea_antes = antes, linea
        return rs

    arriba: list[_Renglon] = []
    arriba += env("NEXTBRICK · VIT EN EL LOTE · verificación normativa", 1.8, GRIS)
    arriba += env("VIVIENDA (VIT)", 1.6, GRIS, antes=2.4, linea=True)
    arriba += env(getattr(esc, "vit_nombre", "") or esc.titulo, 3.4, None, antes=0.6)
    if getattr(esc, "vit_resumen", ""):
        arriba += env(esc.vit_resumen, 2.0, GRIS, antes=0.4)
    for a in getattr(esc, "avisos_vit", None) or []:
        arriba += env(a, 1.8, 42, antes=0.3)
    arriba += env("LOTE", 1.6, GRIS, antes=2.4, linea=True)
    arriba += env(getattr(esc, "lote_nombre", "") or "", 2.8, None, antes=0.6)
    if getattr(esc, "lote_resumen", ""):
        arriba += env(esc.lote_resumen, 2.0, GRIS, antes=0.4)
    arriba += env("RÉGIMEN", 1.6, GRIS, antes=2.4, linea=True)
    arriba += env(getattr(esc, "regimen_txt", "") or "", 2.4, None, antes=0.6)

    medio: list[_Renglon] = []
    chequeos = sorted([*esc.chequeos, *_condiciones(esc)], key=lambda c: ORDEN_ESTADO.get(_estado(c), 5))
    malos = [c for c in chequeos if _estado(c) != "cumple"]
    buenos = len(chequeos) - len(malos)
    if malos:
        medio += env("LO QUE HAY QUE MIRAR", 1.6, GRIS, antes=3.0)
        for c in malos[:MAX_RENGLONES_CAJETIN]:
            est = _estado(c)
            rs = env(f"{MARCA_ESTADO.get(est, '?')}  {linea_corta(c)}", 2.6, COLOR_ESTADO.get(est), antes=1.0)
            medio += rs
        if len(malos) > MAX_RENGLONES_CAJETIN:
            medio += env(f"y {len(malos) - MAX_RENGLONES_CAJETIN} más", 2.0, GRIS, antes=0.6)
    detalle = "detalle: NBDETALLE" if en_vivo else "detalle en la capa NB-DETALLE (apagada)"
    medio += env(f"{buenos} chequeos cumplen · {detalle}", 2.2, GRIS, antes=1.8)
    fichas = (esc.resultado or {}).get("fichas") or []
    if fichas:
        partes_f = []
        for f in fichas:
            costo = "" if f.get("costo_minimo_uf") is None else f" desde {num_es(f['costo_minimo_uf'], 1)} UF"
            partes_f.append(f"{f.get('titulo') or f.get('id')}{costo}")
        medio += env("Complementos: " + "; ".join(partes_f), 2.0, 42, antes=1.0)
    if otro is not None:
        medio += env(f"Con {REGIMEN_CORTO.get(otro.regimen, otro.regimen)}: "
                     f"{VEREDICTO_TXT.get(otro.veredicto, otro.veredicto).lower()}"
                     + (" · NBREGIMEN" if en_vivo else ""), 2.2, COLOR_VEREDICTO.get(otro.veredicto), antes=1.2)

    abajo: list[_Renglon] = []
    vista = [n for n in esc.notas if any(p.lower() in n.lower() for p in NOTA_A_LA_VISTA)]
    if vista:
        abajo += env("NOTAS", 1.6, GRIS, antes=2.4, linea=True)
        for n in vista:
            abajo += env(n, 1.6, GRIS, antes=0.6)
    abajo += env(f"Escala 1:{lam.escala} · metros · norte arriba · 1 unidad = 1 m", 1.8, None, antes=2.4, linea=True)
    if en_vivo:
        abajo += env("NBMUEVE mueve y verifica la casa · NBVERIFICA · NBMEJOR · NBREGIMEN · NBLOTE · NBVIT · NBDETALLE · "
                     "NBAYUDA",
                     1.6, GRIS, antes=0.8)
    return arriba, medio, abajo


def _alto(renglones: list[_Renglon]) -> float:
    """Alto en mm de lámina (interlineado 1,45 × alto de letra)."""
    return sum(r.antes_mm + r.h_mm * 1.45 for r in renglones)


def _escribir(msp: Modelspace, lam: Lamina, renglones: list[_Renglon], x: float, y: float, ancho: float) -> float:
    """Escribe renglones desde (x, y) hacia abajo; devuelve la y final (en metros)."""
    for r in renglones:
        y -= lam.mm(r.antes_mm)
        if r.linea_antes:
            _linea(msp, (x - lam.mm(4.0), y + lam.mm(r.antes_mm) * 0.5), (x + ancho + lam.mm(4.0), y + lam.mm(r.antes_mm) * 0.5),
                   CAPA_NOTA, color=GRIS)
        h = lam.mm(r.h_mm)
        y -= h * 1.1
        _texto(msp, r.texto, (x, y), h, CAPA_NOTA, alin="BL", color=r.color)
        y -= h * 0.35
    return y


def _veredicto_alto_mm(esc: Escena, ancho_mm: float) -> tuple[str, float, float]:
    txt = (VEREDICTO_TXT.get(esc.veredicto) or VEREDICTO_DXF.get(esc.veredicto) or esc.veredicto).upper()
    h = 9.0
    w = ancho_texto(txt, h)
    if w > ancho_mm - 8.0:
        h = max(4.0, h * (ancho_mm - 8.0) / w)
    caja = h * 2.2
    return txt, h, caja


def _cajetin(msp: Modelspace, esc: Escena, otro: Evaluacion | None, en_vivo: bool, lam: Lamina,
             x0: float, y1: float, y0_min: float) -> float:
    """Cuadro de rótulos (columna derecha de la lámina) entre x0 y x0 + MM_CAJETIN. Devuelve su y inferior."""
    mm = lam.mm
    pad = 4.0
    ancho_mm = MM_CAJETIN - 2 * pad
    arriba, medio, abajo = _renglones_cajetin(esc, otro, en_vivo, lam, ancho_mm)
    vtxt, vh, vcaja = _veredicto_alto_mm(esc, ancho_mm)
    alto_mm = pad + _alto(arriba) + 3.0 + vcaja + _alto(medio) + 4.0 + _alto(abajo) + pad
    y0 = min(y0_min, y1 - mm(alto_mm))
    x = x0 + mm(pad)
    ancho = mm(ancho_mm)
    y = _escribir(msp, lam, arriba, x, y1 - mm(pad), ancho)
    # veredicto: grande, en su color, dentro de un recuadro grueso
    y -= mm(3.0)
    color = COLOR_VEREDICTO.get(esc.veredicto, 7)
    rect = [(x, y), (x + ancho, y), (x + ancho, y - mm(vcaja)), (x, y - mm(vcaja))]
    _polilinea(msp, rect, CAPA_NOTA, cerrada=True, color=color, lineweight=70)
    _texto(msp, vtxt, (x + ancho / 2, y - mm(vcaja) / 2), mm(vh), CAPA_NOTA, alin="MC", color=color)
    y -= mm(vcaja)
    y = _escribir(msp, lam, medio, x, y, ancho)
    # notas y pie: pegados abajo; entre medio, la simbología si cabe
    y_abajo = y0 + mm(pad) + mm(_alto(abajo))
    items = _items_simbologia(esc)
    if y - y_abajo >= mm(_alto_simbologia(items) + 8.0):
        _simbologia(msp, lam, items, x, y - mm(4.0), ancho)
    _escribir(msp, lam, abajo, x, y_abajo, ancho)
    return y0


def _items_simbologia(esc: Escena) -> list[str]:
    items = ["lote"]
    if not esc.antejardin.is_empty:
        items.append("antejardin")
    if not esc.franja.is_empty:
        items.append("franja")
    if not esc.edificable.is_empty:
        items.append("edificable")
    items.append("vivienda")
    if esc.fallas or any(c.fallas for c in esc.cortes):
        items.append("falla")
    if any(c.rasantes for c in esc.cortes):
        items.append("rasante")
    items.append("cota")
    return items


def _alto_simbologia(items: list[str]) -> float:
    return 5.0 + 4.6 * len(items)


def _simbologia(msp: Modelspace, lam: Lamina, items: list[str], x: float, y: float, ancho: float) -> float:
    """Simbología: una muestra de cada línea y achurado del dibujo con lo que significa (en NB-NOTA, con los
    colores de cada capa: así no se confunde con el lote ni con la casa al leer el dibujo)."""
    mm = lam.mm
    h = mm(1.9)
    _linea(msp, (x - mm(4.0), y + mm(1.5)), (x + ancho + mm(4.0), y + mm(1.5)), CAPA_NOTA, color=GRIS)
    _texto(msp, "SIMBOLOGÍA", (x, y - mm(1.6)), mm(1.6), CAPA_NOTA, alin="BL", color=GRIS)
    y -= mm(5.0)
    textos = {
        "lote": "deslinde del lote", "antejardin": "antejardín (no se construye)",
        "franja": "distanciamiento a los vecinos", "edificable": "área edificable",
        "vivienda": "vivienda (VIT)", "falla": "lo que no cumple",
        "rasante": "rasante y altura máxima (en los cortes)", "cota": "cotas en metros; en rojo, la que no cumple",
    }
    color = {k: v[0] for k, v in CAPAS.items()}
    w = mm(11.0)
    for it in items:
        cy = y - mm(1.8)
        rect = box(x, cy - mm(1.6), x + w, cy + mm(1.6))
        if it == "lote":
            _linea(msp, (x, cy), (x + w, cy), CAPA_NOTA, color=color[CAPA_LOTE], lineweight=50)
        elif it == "antejardin":
            _achurado(msp, rect, CAPA_NOTA, lam, separacion_mm=1.6, color=color[CAPA_ANTEJARDIN], transparencia=0.3)
            _contornos(msp, rect, CAPA_NOTA, color=color[CAPA_ANTEJARDIN], lineweight=13)
        elif it == "franja":
            _achurado(msp, rect, CAPA_NOTA, lam, separacion_mm=2.6, angulo=90.0, color=color[CAPA_DISTANCIAMIENTO],
                      transparencia=0.35)
            _contornos(msp, rect, CAPA_NOTA, color=color[CAPA_DISTANCIAMIENTO], lineweight=13)
        elif it == "edificable":
            _linea(msp, (x, cy), (x + w, cy), CAPA_NOTA, color=color[CAPA_DISTANCIAMIENTO], lineweight=25,
                   **_trazo(lam, "NB-TRAZOS"))
        elif it == "vivienda":
            _sombreado(msp, rect, CAPA_NOTA, color=COLOR_CASA, transparencia=0.72)
            _contornos(msp, rect, CAPA_NOTA, color=COLOR_CASA, lineweight=35)
        elif it == "falla":
            _achurado(msp, rect, CAPA_NOTA, lam, separacion_mm=0.9, angulo=90.0, color=1, transparencia=0.15)
            _contornos(msp, rect, CAPA_NOTA, color=1, lineweight=25)
        elif it == "rasante":
            _linea(msp, (x, cy - mm(1.4)), (x + w, cy + mm(1.4)), CAPA_NOTA, color=color[CAPA_RASANTE],
                   **_trazo(lam, "NB-TRAZOS"))
        elif it == "cota":
            _linea(msp, (x, cy), (x + w, cy), CAPA_NOTA, color=color[CAPA_COTA], lineweight=13)
            for xx in (x + mm(1.0), x + w - mm(1.0)):
                _linea(msp, (xx - mm(0.7), cy - mm(0.7)), (xx + mm(0.7), cy + mm(0.7)), CAPA_NOTA, color=color[CAPA_COTA])
        _texto(msp, textos[it], (x + w + mm(3.0), cy), h, CAPA_NOTA, alin="ML")
        y -= mm(4.6)
    return y


# --------------------------------------------------------------------------- exportar


def exportar_dxf(ev: Evaluacion | Escena, *, otro: Evaluacion | None = None, en_vivo: bool = False) -> Drawing:
    """Documento DXF en memoria (no toca el disco): una lámina con la planta de emplazamiento, los cortes,
    el cuadro de rótulos con el veredicto y, en la capa NB-DETALLE (apagada), el detalle de cada chequeo.

    `otro`: la misma casa evaluada con el otro régimen (se nombra en el cuadro de rótulos).
    `en_vivo`: para AutoCAD con nextbrick.lsp (el cuadro nombra los comandos NB*)."""
    if getattr(ev, "regimen", None) == "ambos":
        raise ValueError("Un DXF dibuja un régimen a la vez: exporte ev.general o ev.art_6_2_9.")
    esc = ev if isinstance(ev, Escena) else construir(ev)  # type: ignore[arg-type]
    lam = lamina_para(esc)
    doc = _documento(lam)
    msp = doc.modelspace()
    mm = lam.mm
    lote_pts = [(float(x), float(y)) for x, y in ((esc.resultado or {}).get("lote_poligono")
                                                  or list(esc.lote.exterior.coords)[:-1])]

    rot = Rotulos()
    _planta(msp, esc, lote_pts, lam, rot)
    b = bbox.extents(msp, fast=True)
    rx0, ry0, rx1, ry1 = unary_union(rot.ocupado).bounds if rot.ocupado else (b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y)
    caja = (min(b.extmin.x, rx0), min(b.extmin.y, ry0), max(b.extmax.x, rx1), max(b.extmax.y, ry1))
    caja = _norte(msp, lam, rot, caja)
    px0, py0, px1, py1 = caja

    # título de la planta y escala gráfica, debajo
    y = _titulo_vista(msp, lam, px0, py0 - mm(6.0), "PLANTA DE EMPLAZAMIENTO",
                      f"esc. 1:{lam.escala} · cotas en metros")
    _escala_grafica(msp, lam, px0, y - mm(2.5))
    y_planta = y - mm(2.5) - mm(1.4) - mm(1.0) - mm(MM_CHICO) * 1.4

    # cortes a la derecha de la planta, uno bajo el otro, alineados a la izquierda
    xc = px1 + mm(16.0)
    yc = py1
    x_der = px1
    y_inf = y_planta
    n0 = len(msp)
    for c, letra in zip(esc.cortes, ("A", "B")):
        yb, xd = _corte(msp, c, xc, yc, lam, letra)
        yc = yb - mm(10.0)
        x_der = max(x_der, xd)
        y_inf = min(y_inf, yb)
    y_sup = py1
    if len(msp) > n0:  # algún rótulo de los cortes (p. ej. «rasante») puede asomar sobre la planta
        bc = bbox.extents(list(msp)[n0:])
        if bc.has_data:
            y_sup = max(py1, bc.extmax.y)

    # lámina: marco y cuadro de rótulos a la derecha
    m = mm(MM_MARGEN)
    fx0, fy1 = px0 - m, y_sup + m
    xcaj = x_der + mm(10.0)
    fy0 = _cajetin(msp, esc, otro, en_vivo, lam, xcaj, fy1, y_inf - m)
    fx1 = xcaj + mm(MM_CAJETIN)
    _polilinea(msp, [(fx0, fy0), (fx1, fy0), (fx1, fy1), (fx0, fy1)], CAPA_NOTA, cerrada=True, lineweight=50)
    _linea(msp, (xcaj, fy0), (xcaj, fy1), CAPA_NOTA, lineweight=35)

    # detalle (apagado), a la derecha de la lámina
    lineas = lineas_detalle(esc, otro, ev if isinstance(ev, Evaluacion) else None)
    hd = mm(2.2)
    ancho_det = mm(170.0)
    mt = msp.add_mtext(_detalle_mtext(lineas), dxfattribs=_attrs(CAPA_DETALLE, 7, style=ESTILO_TEXTO, char_height=hd,
                                                                  width=ancho_det))
    mt.set_location((fx1 + mm(15.0), fy1), attachment_point=MTextEntityAlignment.TOP_LEFT)

    _metadatos(doc, esc, lote_pts, lam)
    # vista inicial: la lámina entera
    doc.set_modelspace_vport(height=max(fy1 - fy0, (fx1 - fx0) / 1.6) * 1.06, center=((fx0 + fx1) / 2, (fy0 + fy1) / 2))
    return doc


def caja_lamina(doc: Drawing) -> tuple[float, float, float, float]:
    """Lo que ocupa la lámina (todo lo NB-* salvo el detalle apagado): x0, y0, x1, y1."""
    ents = [e for e in doc.modelspace() if e.dxf.layer.upper() not in CAPAS_APAGADAS]
    b = bbox.extents(ents, fast=True)
    if not b.has_data:
        return (0.0, 0.0, 10.0, 10.0)
    return (b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y)


def alto_mtext(texto_plano: list[str], h: float, ancho: float) -> float:
    """Alto aproximado de un MTEXT de renglones `texto_plano` envueltos a `ancho` (interlineado 5/3·h)."""
    n = sum(len(envolver(t, h, ancho)) if t else 1 for t in texto_plano)
    return n * h * 5 / 3


def dxf_bytes(ev: Evaluacion | Escena, *, otro: Evaluacion | None = None) -> bytes:
    """El DXF como bytes (texto UTF-8), listo para descargar o pasar a `leer_dxf`. Con `otro` (la misma
    VIT y lote con el otro régimen), el cuadro de rótulos dice también qué pasa con ese régimen."""
    s = io.StringIO()
    exportar_dxf(ev, otro=otro).write(s)
    return s.getvalue().encode("utf-8")


def guardar_dxf(ev: Evaluacion | Escena, ruta: str | Path) -> Path:
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(dxf_bytes(ev))
    return ruta


# --------------------------------------------------------------------------- leer


def _abrir(fuente: str | Path | bytes | Drawing) -> Drawing:
    """Documento desde una ruta, desde bytes o texto DXF en memoria, o un documento ya abierto."""
    if isinstance(fuente, Drawing):
        return fuente
    if isinstance(fuente, (bytes, bytearray, memoryview)):
        datos = bytes(fuente)
        try:
            return ezdxf.read(io.StringIO(datos.decode("utf-8")))
        except (UnicodeDecodeError, ezdxf.DXFError):
            from ezdxf import recover

            doc, _ = recover.read(io.BytesIO(datos))
            return doc
    if isinstance(fuente, str) and "\n" in fuente:
        return ezdxf.read(io.StringIO(fuente))
    ruta = Path(fuente)
    if not ruta.exists():
        raise FileNotFoundError(f"No existe el archivo DXF {ruta}")
    try:
        return ezdxf.readfile(ruta)
    except ezdxf.DXFStructureError:
        from ezdxf import recover

        doc, _ = recover.readfile(ruta)
        return doc


def _area_firmada(pts: list[Punto]) -> float:
    a = 0.0
    for i, (x0, y0) in enumerate(pts):
        x1, y1 = pts[(i + 1) % len(pts)]
        a += x0 * y1 - x1 * y0
    return a / 2


def _marcada(e: Any) -> bool:
    """¿La polilínea trae la marca de que su vértice 0 es el vértice 0 de la VIT?"""
    try:
        return e.has_xdata(APPID) and any(v == MARCA_ORDEN_VIT for _, v in e.get_xdata(APPID))
    except Exception:  # XDATA ilegible: se trata como sin marca (lo más prudente)
        return False


def _polilineas_cerradas(msp: Modelspace, capa: str) -> list[tuple[list[Punto], bool, bool]]:
    """Polilíneas cerradas de una capa: (vértices en el mundo sin repetir el primero, tiene arcos,
    trae la marca de orden de la VIT)."""
    out = []
    for e in msp.query("LWPOLYLINE POLYLINE"):
        if e.dxf.layer.upper() != capa:
            continue
        if e.dxftype() == "LWPOLYLINE":
            pts = [(v.x, v.y) for v in e.vertices_in_wcs()]
            cerrada, arcos = bool(e.closed), bool(e.has_arc)
        else:
            if not (e.is_2d_polyline or e.is_3d_polyline):
                continue
            pts = [(v.x, v.y) for v in e.points_in_wcs()]
            cerrada = bool(e.is_closed)
            arcos = e.is_2d_polyline and any(v.dxf.bulge for v in e.vertices)
        # sin vértices repetidos seguidos; el punto de cierre repetido también cierra
        limpios: list[Punto] = []
        for p in pts:
            if not limpios or math.dist(p, limpios[-1]) > 1e-9:
                limpios.append((float(p[0]), float(p[1])))
        if len(limpios) > 3 and math.dist(limpios[0], limpios[-1]) <= 1e-9:
            limpios.pop()
            cerrada = True
        if cerrada and len(limpios) >= 3 and abs(_area_firmada(limpios)) > 1e-9:
            out.append((limpios, arcos, _marcada(e)))
    return out


def _mayor(candidatos: list[tuple[list[Punto], bool, bool]], capa: str, que: str,
           avisos: list[str]) -> tuple[list[Punto], bool]:
    """(vértices, marca de orden de la VIT) de la polilínea cerrada de mayor área de la capa."""
    if not candidatos:
        raise ValueError(f"El DXF no tiene {que} en la capa {capa}: se espera una polilínea cerrada.")
    pts, arcos, marcada = max(candidatos, key=lambda c: abs(_area_firmada(c[0])))
    if len(candidatos) > 1:
        avisos.append(f"La capa {capa} tiene {len(candidatos)} polilíneas cerradas: se usó la de mayor área como {que}.")
    if arcos:
        avisos.append(f"{que.capitalize()} tiene arcos: se usaron sus cuerdas (vértice a vértice).")
    return pts, marcada


def _frente_por_antejardin(pts: list[Punto], msp: Modelspace) -> int | None:
    """Arista del lote cubierta por el antejardín dibujado (la que más se superpone), o None."""
    pols = [Polygon(p) for p, _, _ in _polilineas_cerradas(msp, CAPA_ANTEJARDIN)]
    pols = [p if p.is_valid else p.buffer(0) for p in pols]
    if not pols:
        return None
    ante = unary_union(pols).buffer(0.05)
    mejor, clave = None, (0.5, 0.0)
    for i in range(len(pts)):
        seg = LineString([pts[i], pts[(i + 1) % len(pts)]])
        if seg.length <= 1e-9:
            continue
        sup = seg.intersection(ante).length
        k = (sup / seg.length, sup)
        if k > clave:
            mejor, clave = i, k
    return mejor


def _entero(v: Any) -> int | None:
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return None


def _real(v: Any) -> float | None:
    try:
        x = float(str(v).strip().replace(",", "."))
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def leer_dxf(fuente: str | Path | bytes | Drawing) -> dict[str, Any]:
    """Lee un DXF con la convención de capas y devuelve lote, huella, arista de frente y metadatos.

    `fuente`: ruta, bytes (o texto) del DXF en memoria, o un documento de ezdxf ya abierto.
    Los polígonos salen antihorarios y sin repetir el primer punto; lo que se corrigió va en `avisos`.
    """
    doc = _abrir(fuente)
    msp = doc.modelspace()
    avisos: list[str] = []
    unidades = doc.header.get("$INSUNITS", 0)
    if unidades != 6:
        avisos.append(f"El DXF declara unidades $INSUNITS={unidades} (6 = metros): se supone que las coordenadas están en metros.")

    lote, _ = _mayor(_polilineas_cerradas(msp, CAPA_LOTE), CAPA_LOTE, "el lote", avisos)
    huella, huella_marcada = _mayor(_polilineas_cerradas(msp, CAPA_HUELLA), CAPA_HUELLA, "la huella", avisos)
    n = len(lote)

    cv = doc.header.custom_vars
    frente = _entero(cv.get(VAR_FRENTE))
    if frente is not None and not 0 <= frente < n:
        avisos.append(f"{VAR_FRENTE}={frente} no es una arista del lote ({n} aristas): se ignora.")
        frente = None
    lote_invertido = _area_firmada(lote) < 0
    if lote_invertido:
        lote = lote[::-1]
        avisos.append("El lote venía en sentido horario (¿reflejado en CAD?): se invirtió a antihorario.")
        if frente is not None:
            frente = (n - 2 - frente) % n  # la arista i pasa a ser la n−2−i
    geo = _frente_por_antejardin(lote, msp)
    if frente is None:
        if geo is not None:
            frente = geo
            avisos.append(f"Sin {VAR_FRENTE}: la arista de frente ({frente}) se dedujo del antejardín dibujado.")
        else:
            frente = 0
            avisos.append(f"Sin {VAR_FRENTE} ni antejardín dibujado: se supone que la arista 0 del lote da a la calle.")
    elif geo is not None and geo != frente:
        avisos.append(f"La arista de frente guardada ({frente}) no coincide con el antejardín dibujado "
                      f"(arista {geo}): se usó la guardada.")

    huella_invertida = _area_firmada(huella) < 0
    if huella_invertida:
        huella = huella[::-1]
        avisos.append("La huella venía en sentido horario: se invirtió a antihorario (la forma no cambia).")
    if not Polygon(lote).is_valid:
        avisos.append("El polígono del lote se cruza a sí mismo: se corrige antes de verificar.")
    if not Polygon(huella).is_valid:
        avisos.append("El polígono de la huella se cruza a sí mismo.")

    def texto(v: Any) -> str | None:
        return None if v is None else (str(v).strip() or None)

    return {
        "lote_poligono": [[x + 0.0, y + 0.0] for x, y in lote],
        "huella": [[x + 0.0, y + 0.0] for x, y in huella],
        "frente_arista": int(frente),
        "vit": texto(cv.get(VAR_VIT)),
        "lote": texto(cv.get(VAR_LOTE)),
        "regimen": texto(cv.get(VAR_REGIMEN)),
        "ancho_calle_m": _real(cv.get(VAR_ANCHO)),
        "modo_distanciamiento": texto(cv.get(VAR_MODO)),
        "avisos": avisos,
        "lote_invertido": lote_invertido,
        "huella_invertida": huella_invertida,
        # la polilínea de la huella es la que exportó el motor (movida, girada o invertida en CAD, pero no
        # redibujada): su vértice 0 tal como venía es el vértice 0 de la VIT
        "huella_en_orden_vit": huella_marcada,
    }


# --------------------------------------------------------------------------- huella dibujada ↔ VIT

TOL_LARGO_M = 0.05  # m: diferencia de largo de arista aceptada al reconocer la VIT en el dibujo
TOL_ANGULO_GRADOS = 1.0  # grados: diferencia de ángulo interior aceptada


def _largos(pts: list[Punto]) -> list[float]:
    n = len(pts)
    return [math.dist(pts[i], pts[(i + 1) % n]) for i in range(n)]


def _angulos_interiores(pts: list[Punto]) -> list[float]:
    """Ángulo interior en cada vértice de un polígono antihorario (grados, en (0, 360))."""
    n = len(pts)
    out = []
    for i in range(n):
        (x0, y0), (x1, y1), (x2, y2) = pts[i - 1], pts[i], pts[(i + 1) % n]
        giro = math.degrees(math.atan2(y2 - y1, x2 - x1) - math.atan2(y1 - y0, x1 - x0))
        giro = (giro + 180.0) % 360.0 - 180.0  # (−180, 180]: positivo = dobla a la izquierda
        out.append(180.0 - giro)
    return out


@dataclasses.dataclass(frozen=True)
class Correspondencia:
    """VIT ↔ huella dibujada (ambas antihorarias, n vértices).

    `reflejo=False`: el vértice k de la VIT es el vértice (k + desplazamiento) mod n del dibujo.
    `reflejo=True`: es el (desplazamiento − k) mod n (la VIT dibujada en espejo).
    """

    desplazamiento: int
    reflejo: bool
    dif_largo_m: float
    dif_angulo_grados: float

    @property
    def calza(self) -> bool:
        return self.dif_largo_m <= TOL_LARGO_M and self.dif_angulo_grados <= TOL_ANGULO_GRADOS

    def vertice(self, k: int, n: int) -> int:
        return (self.desplazamiento - k) % n if self.reflejo else (self.desplazamiento + k) % n

    def arista(self, k: int, n: int) -> int:
        """Arista del dibujo que corresponde a la arista k de la VIT (la que va del vértice k al k+1)."""
        return (self.desplazamiento - k - 1) % n if self.reflejo else (self.desplazamiento + k) % n


def correspondencias(vit_pts: list[Punto], dib_pts: list[Punto]) -> list[Correspondencia]:
    """Todas las formas de superponer la VIT al dibujo (cada desplazamiento cíclico, con y sin espejo),
    con la mayor diferencia de largo de arista y de ángulo interior de cada una."""
    n = len(vit_pts)
    if len(dib_pts) != n:
        return []
    lv, ld = _largos(vit_pts), _largos(dib_pts)
    av, ad = _angulos_interiores(vit_pts), _angulos_interiores(dib_pts)
    out = []
    for reflejo in (False, True):
        for s in range(n):
            c = Correspondencia(s, reflejo, 0.0, 0.0)
            dl = max(abs(lv[k] - ld[c.arista(k, n)]) for k in range(n))
            da = max(abs(av[k] - ad[c.vertice(k, n)]) for k in range(n))
            out.append(dataclasses.replace(c, dif_largo_m=dl, dif_angulo_grados=da))
    return out


def _giro(c: Correspondencia, vit_pts: list[Punto], dib_pts: list[Punto]) -> float:
    """Giro (grados, en (−180, 180]) que lleva la arista 0 de la VIT a su arista en el dibujo."""
    n = len(vit_pts)
    (a0, a1), (b0, b1) = (vit_pts[0], vit_pts[1]), (dib_pts[c.vertice(0, n)], dib_pts[c.vertice(1, n)])
    g = math.degrees(math.atan2(b1[1] - b0[1], b1[0] - b0[0]) - math.atan2(a1[1] - a0[1], a1[0] - a0[0]))
    return (g + 180.0) % 360.0 - 180.0


def asociar_fachadas(vit_pts: list[Punto], con_vano: list[bool | None], dib_pts: list[Punto],
                     inicio_dibujo: int | Iterable[int] | None = None) -> dict[str, Any]:
    """Reconoce la VIT en la huella dibujada y le asigna a cada arista dibujada si tiene ventanas.

    - Se prueban todos los desplazamientos cíclicos en los dos sentidos y se comparan largos de
      arista (±5 cm) y ángulos interiores (±1°). Dibujar desde otra esquina no cambia nada.
    - `inicio_dibujo`: solo cuando la polilínea es la que exportó el motor (trae su marca XDATA), el
      índice (o los índices posibles), en `dib_pts`, del vértice 0 de la VIT. Si de esas
      correspondencias calza una sola, se usa (mover, girar o invertir en CAD conserva el orden); si
      calzan varias, se juntan como abajo.
    - Si no, y calzan varias (formas simétricas, p. ej. un rectángulo redibujado), una fachada
      dibujada tiene ventanas si alguna de ellas lo dice; si unas dicen que no y otras no saben,
      queda sin dato (que se trata como con ventanas). Para ubicar la VIT se toma, de esas, la de
      menor giro.
    - Un espejo solo se acepta si ninguna correspondencia sin espejo calza; se avisa.

    Devuelve `huella` (el dibujo reordenado para que su vértice 0 sea el 0 de la VIT, antihoraria),
    `con_vano` (por arista de esa huella), `correspondencia` (la usada para ordenar), `calzan` (cuántas),
    `reflejo` y `avisos`.
    """
    n = len(dib_pts)
    todas = correspondencias(vit_pts, dib_pts)
    avisos: list[str] = []
    if inicio_dibujo is None:
        inicios: set[int] = set()
    elif isinstance(inicio_dibujo, int):
        inicios = {inicio_dibujo % n}
    else:
        inicios = {i % n for i in inicio_dibujo}
    directas = [c for c in todas if c.calza and not c.reflejo]
    espejos = [c for c in todas if c.calza and c.reflejo]
    calzan = directas or espejos
    reflejo = not directas and bool(espejos)
    if calzan:
        confiables = [c for c in calzan if c.desplazamiento in inicios]
        confiable = confiables[0] if len(confiables) == 1 else None
        usadas = confiables or calzan
        principal = min(usadas, key=lambda c: (round(abs(_giro(c, vit_pts, dib_pts)), 6), c.desplazamiento))
        if confiable is None and len(usadas) > 1:
            avisos.append("La huella dibujada no conserva el orden de vértices de la VIT y su forma es simétrica: "
                          f"calza de {len(usadas)} maneras; una fachada se toma con ventanas si en alguna de "
                          "ellas las tiene.")
        elif confiable is None:
            avisos.append("La huella dibujada empieza en otra esquina de la VIT: las fachadas se asociaron por "
                          "su forma (largos y ángulos).")
        if reflejo:
            avisos.append("La huella dibujada es el reflejo (espejo) de la VIT: las fachadas con ventanas se "
                          "asignaron reflejadas. Una VIT reflejada no es la planta aprobada: confírmelo.")
    else:
        principal = min(todas, key=lambda c: (c.dif_largo_m + c.dif_angulo_grados / 10, c.reflejo,
                                              c.desplazamiento not in inicios))
        usadas = [principal]
        detalle = f"difiere hasta {fm(principal.dif_largo_m)} en una arista"
        if principal.dif_angulo_grados > TOL_ANGULO_GRADOS:
            detalle += f" y {num_es(principal.dif_angulo_grados, 1)}° en un ángulo"
        avisos.append(f"La huella dibujada no tiene las medidas de la VIT ({detalle}): se verifica la huella "
                      "tal como está dibujada.")
        reflejo = principal.reflejo

    # ventanas por arista del dibujo, juntando las correspondencias usadas
    por_arista: list[list[bool | None]] = [[] for _ in range(n)]
    for c in usadas:
        for k in range(n):
            por_arista[c.arista(k, n)].append(con_vano[k])
    vano_dib: list[bool | None] = []
    for vals in por_arista:
        if any(v is True for v in vals):
            vano_dib.append(True)
        elif vals and all(v is False for v in vals):
            vano_dib.append(False)
        else:
            vano_dib.append(None)

    # reordenar el dibujo para que su vértice 0 sea el vértice 0 de la VIT (sigue antihorario)
    s0 = principal.vertice(0, n)
    huella = [dib_pts[(s0 + i) % n] for i in range(n)]
    con_vano_ord = [vano_dib[(s0 + i) % n] for i in range(n)]
    return {"huella": huella, "con_vano": con_vano_ord, "correspondencia": principal, "calzan": len(calzan),
            "reflejo": reflejo, "avisos": avisos}


# --------------------------------------------------------------------------- verificar


def verificar_dxf(
    datos: Datos, fuente: str | Path | bytes | Drawing, *, vit_id: str | None = None,
    lote_id: str | None = None, regimen: str | None = None, modo_distanciamiento: str | None = None,
) -> Evaluacion:
    """Vuelve a verificar la huella tal como está dibujada en el DXF (emplazamiento en modo «dxf»).

    La VIT y el lote salen de los argumentos o de los metadatos del DXF; el polígono del lote y su
    arista de frente, del dibujo. El régimen y el modo de distanciamiento, de los argumentos o de
    los metadatos (por omisión «general» y «por_fachada»). Los avisos de la lectura quedan en las
    observaciones del emplazamiento.
    """
    leido = leer_dxf(fuente)
    vid = vit_id or leido["vit"]
    lid = lote_id or leido["lote"]
    if not vid:
        raise ValueError(f"No se sabe qué VIT verificar: el DXF no trae {VAR_VIT}; indíquela con vit_id.")
    if not lid:
        raise ValueError(f"No se sabe qué lote verificar: el DXF no trae {VAR_LOTE}; indíquelo con lote_id.")
    reg = regimen or leido["regimen"] or "general"
    if reg not in REGIMENES:
        raise ValueError(f"Régimen desconocido: {reg!r} (use {' o '.join(REGIMENES)}).")
    modo = modo_distanciamiento or leido["modo_distanciamiento"] or "por_fachada"

    vit = datos.vit(vid)
    lote = datos.lote(lid)
    cambios: dict[str, Any] = {
        "poligono": [(float(x), float(y)) for x, y in leido["lote_poligono"]],
        "frente_arista": leido["frente_arista"],
    }
    if lote.ancho_calle_m is None and leido["ancho_calle_m"] is not None:
        cambios["ancho_calle_m"] = leido["ancho_calle_m"]
    lote2 = dataclasses.replace(lote, **cambios)
    zona = datos.zona_de_lote(lote)

    avisos = list(leido["avisos"])
    huella = [(float(x), float(y)) for x, y in leido["huella"]]
    n = len(huella)
    con_vano: list[bool | None] | None
    if n == len(vit.huella):
        # el vértice 0 tal como venía en el dibujo: si la polilínea era horaria, quedó al final al invertirla
        # Polilínea del motor (con su marca): su primer vértice es el 0 de la VIT. Si venía horaria (invertida
        # en CAD), según cómo se invirtió el 0 de la VIT quedó al principio o al final de la lista.
        inicio: list[int] | None = None
        if leido.get("huella_en_orden_vit"):
            inicio = [0, n - 1] if leido["huella_invertida"] else [0]
        asoc = asociar_fachadas(list(vit.huella), list(vit.con_vano), huella, inicio)
        huella, con_vano = asoc["huella"], asoc["con_vano"]
        avisos.extend(asoc["avisos"])
    else:
        con_vano = None
        avisos.append(f"La huella dibujada tiene {n} vértices y la de la VIT {len(vit.huella)}: no se pueden asociar "
                      "las fachadas con ventanas; se supone que todas tienen (lo más exigente).")

    emp = emplazar(vit, lote2, zona, datos.normativa(), huella_dada=Polygon(huella), con_vano_dado=con_vano,
                   modo="dxf", regimen=reg, modo_distanciamiento=modo)
    emp.observaciones.extend(f"DXF: {a}" for a in avisos)
    ev = evaluar_objetos(datos, vit, lote2, zona, emplazamiento=emp, regimen=reg, modo_distanciamiento=modo)
    assert isinstance(ev, Evaluacion)
    return ev
