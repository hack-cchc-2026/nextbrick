"""DXF para quien trabaja en CAD: la misma escena que el SVG, en capas, y de vuelta al motor.

Ida: `exportar_dxf(ev)` arma el dibujo en memoria (DXF R2010, unidades en metros, escala 1:1):
planta del lote en sus coordenadas locales, cortes a la derecha de la planta, cotas reales
(entidades DIMENSION) y un bloque de notas con los chequeos. `dxf_bytes` y `guardar_dxf` lo
serializan.

Vuelta: `leer_dxf` lee un DXF que respeta las capas (el lote es la polilínea cerrada más grande
de NB-LOTE y la huella la de NB-HUELLA) y `verificar_dxf` vuelve a verificar la huella tal como
quedó dibujada, por ejemplo después de que la arquitecta la movió en CAD.

Capas (ver ESQUEMAS.md): solo la planta pone entidades en NB-LOTE y NB-HUELLA, para que la
lectura no confunda el corte con el lote.
"""

from __future__ import annotations

import dataclasses
import io
import math
from pathlib import Path
from typing import Any, Iterable

import ezdxf
from ezdxf import const as dxfconst
from ezdxf.document import Drawing
from ezdxf.enums import MTextEntityAlignment, TextEntityAlignment
from ezdxf.layouts import Modelspace
from shapely.geometry import LineString, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from .datos import Datos
from .emplazar import emplazar
from .escena import VEREDICTO_TXT, Corte, Escena, construir
from .formato import m as fm
from .formato import num_es
from .geometria import partes
from .modelos import Punto
from .motor import Evaluacion, evaluar_objetos

__all__ = [
    "CAPAS", "exportar_dxf", "dxf_bytes", "guardar_dxf", "leer_dxf", "verificar_dxf",
]

CAPA_LOTE = "NB-LOTE"
CAPA_ANTEJARDIN = "NB-ANTEJARDIN"
CAPA_DISTANCIAMIENTO = "NB-DISTANCIAMIENTO"
CAPA_RASANTE = "NB-RASANTE"
CAPA_HUELLA = "NB-HUELLA"
CAPA_FALLA = "NB-FALLA"
CAPA_COTA = "NB-COTA"
CAPA_NOTA = "NB-NOTA"

# nombre → (color ACI, grosor de línea en centésimas de mm, descripción)
CAPAS: dict[str, tuple[int, int, str]] = {
    CAPA_LOTE: (7, 50, "Deslinde del lote: una polilínea cerrada (se lee de vuelta)"),
    CAPA_ANTEJARDIN: (30, 25, "Antejardín: franja donde no se construye"),
    CAPA_DISTANCIAMIENTO: (3, 25, "Distancia a los vecinos, área edificable y muros adosados"),
    CAPA_RASANTE: (6, 25, "Cortes: rasantes, altura máxima y volumen de la vivienda"),
    CAPA_HUELLA: (5, 50, "Huella de la vivienda: una polilínea cerrada (se lee de vuelta)"),
    CAPA_FALLA: (1, 35, "Lo que no cumple"),
    CAPA_COTA: (4, 18, "Cotas en metros"),
    CAPA_NOTA: (8, 18, "Calle, textos, norte, escala y notas"),
}

ESTILO_TEXTO = "NB-TEXTO"
ESTILO_COTA = "NB-METROS"
BYLAYER = 256
GRIS_CLARO = 9
REGIMENES = ("general", "art_6_2_9")

# alturas de texto en metros (el dibujo es 1:1)
H_TEXTO = 0.35
H_NOTAS = 0.4
H_ROTULO = 0.45
H_TITULO_CORTE = 0.55
H_COTA = 0.3

# respaldo por si escena.VEREDICTO_TXT no trae algún veredicto
VEREDICTO_DXF = {
    "cabe": "Cabe", "cabe_con_complementos": "Cabe con complementos",
    "cabe_sujeto_a_confirmacion": "Cabe sujeto a confirmación",
    "no_cabe": "No cabe", "faltan_datos": "Faltan datos",
}
COLOR_VEREDICTO = {"cabe": 5, "cabe_con_complementos": 30, "cabe_sujeto_a_confirmacion": 40, "no_cabe": 1, "faltan_datos": 8}
ESTADO_TXT = {
    "cumple": "cumple", "no_cumple": "no cumple", "sin_dato": "sin dato",
    "requiere_complemento": "requiere complemento", "por_confirmar": "por confirmar",
}
COLOR_ESTADO = {"cumple": 3, "no_cumple": 1, "sin_dato": 8, "requiere_complemento": 30, "por_confirmar": 40}
GRUPO_TXT = {"plan_regulador": "Plan regulador", "aprobacion_vit": "Aprobación de la VIT"}

# variables de cabecera con lo necesario para volver a verificar
VAR_VIT, VAR_LOTE, VAR_FRENTE, VAR_REGIMEN, VAR_ANCHO = (
    "NB_VIT", "NB_LOTE", "NB_FRENTE_ARISTA", "NB_REGIMEN", "NB_ANCHO_CALLE",
)
VAR_MODO = "NB_MODO_DISTANCIAMIENTO"
VAR_FORMATO = "NB_FORMATO"
FORMATO = "1"
APPID = "NEXTBRICK"  # XDATA de la huella exportada
MARCA_ORDEN_VIT = "huella_en_orden_de_la_vit"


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
    msp: Modelspace, txt: str, p: Punto, h: float, capa: str, *, rot: float = 0.0,
    alin: TextEntityAlignment = TextEntityAlignment.MIDDLE_CENTER, color: int | None = None,
) -> None:
    t = msp.add_text(txt, height=h, rotation=rot, dxfattribs=_attrs(capa, color, style=ESTILO_TEXTO))
    t.set_placement((p[0], p[1]), align=alin)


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


def _cota(msp: Modelspace, p0: Punto, p1: Punto, distancia: float, color: int | None = None) -> None:
    """Cota alineada real (DIMENSION) con el estilo en metros; `distancia` > 0 la corre a la izquierda de p0→p1."""
    if math.dist(p0, p1) < 1e-6:
        return
    a = math.degrees(math.atan2(p1[1] - p0[1], p1[0] - p0[0]))
    if a > 90 + 1e-9 or a <= -90 + 1e-9:
        # el texto sigue la dirección p0→p1: se invierte para que no quede de cabeza (misma línea de cota)
        p0, p1, distancia = p1, p0, -distancia
    d = msp.add_aligned_dim(p1=(p0[0], p0[1]), p2=(p1[0], p1[1]), distance=distancia, dimstyle=ESTILO_COTA,
                            dxfattribs=_attrs(CAPA_COTA, color))
    d.render()


def _mtexto(s: object) -> str:
    """Texto plano seguro dentro de un MTEXT (escapa los códigos de formato)."""
    t = str(s).replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")
    return t.replace("\r\n", "\n").replace("\n", "\\P")


# --------------------------------------------------------------------------- documento


def _documento() -> Drawing:
    doc = ezdxf.new("R2010", setup=["linetypes"], units=6)
    doc.header["$INSUNITS"] = 6
    doc.header["$MEASUREMENT"] = 1
    doc.header["$LUNITS"] = 2
    doc.header["$LUPREC"] = 2
    doc.header["$DIMDSEP"] = ord(",")
    doc.styles.new(ESTILO_TEXTO, dxfattribs={"font": "arial.ttf"})
    doc.header["$TEXTSTYLE"] = ESTILO_TEXTO
    for nombre, (color, grosor, desc) in CAPAS.items():
        capa = doc.layers.add(nombre, color=color, lineweight=grosor)
        capa.description = desc
    doc.dimstyles.new(ESTILO_COTA, dxfattribs={
        "dimtxsty": ESTILO_TEXTO,
        "dimtxt": H_COTA,  # alto del texto (m)
        "dimasz": 0.15,  # flechas (m)
        "dimexe": 0.12, "dimexo": 0.06, "dimgap": 0.06,
        "dimdec": 2, "dimzin": 0, "dimlunit": 2, "dimdsep": ord(","),
        "dimtad": 1, "dimtih": 0, "dimtoh": 0, "dimjust": 0,
        "dimclrd": 0, "dimclre": 0, "dimclrt": 0,  # por bloque: la cota toma el color de la entidad
        "dimscale": 1.0, "dimlfac": 1.0,
    })
    doc.header["$DIMSTYLE"] = ESTILO_COTA
    if APPID not in doc.appids:
        doc.appids.add(APPID)
    return doc


def _metadatos(doc: Drawing, esc: Escena, lote_pts: list[Punto]) -> None:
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


def _planta(msp: Modelspace, esc: Escena, lote_pts: list[Punto]) -> None:
    marco = esc.marco
    ang = _angulo_legible(marco.angulo_grados)

    # calle (gris) y su eje
    anc = esc.ancho_calle
    _sombreado(msp, esc.calle, CAPA_NOTA, color=GRIS_CLARO, transparencia=0.5)
    _contornos(msp, esc.calle, CAPA_NOTA)
    _contornos(msp, esc.eje_calle, CAPA_NOTA, linetype="CENTER", ltscale=0.25)
    eje_f = marco.a_marco(esc.eje_calle)
    ex0, _, ex1, _ = eje_f.bounds
    anc_dib = abs(eje_f.bounds[1]) * 2 or 6.0
    p = marco.punto_a_mundo((ex0 + ex1) / 2, -0.75 * anc_dib)
    txt_calle = f"calle · {'ancho sin dato' if anc is None else fm(anc, 1)}"
    _texto(msp, txt_calle, p, 0.6, CAPA_NOTA, rot=ang, color=7)

    # franja de distanciamiento y área edificable
    if not esc.franja.is_empty:
        _sombreado(msp, esc.franja, CAPA_DISTANCIAMIENTO, transparencia=0.75)
        _contornos(msp, esc.franja, CAPA_DISTANCIAMIENTO)
        _rotulo_en(msp, esc.franja, "distancia a los vecinos", CAPA_NOTA, color=7)
    if not esc.edificable.is_empty:
        _contornos(msp, esc.edificable, CAPA_DISTANCIAMIENTO, linetype="DASHED", ltscale=0.15)

    # antejardín
    if not esc.antejardin.is_empty:
        _sombreado(msp, esc.antejardin, CAPA_ANTEJARDIN, patron="ANSI31", escala=0.12)
        _contornos(msp, esc.antejardin, CAPA_ANTEJARDIN)
        _rotulo_antejardin(msp, esc, ang)

    # muros adosados al deslinde
    for muro in getattr(esc, "adosamientos", None) or []:
        for ln in partes(muro):
            if not isinstance(ln, LineString) or ln.length < 1e-6:
                continue
            _polilinea(msp, list(ln.coords), CAPA_DISTANCIAMIENTO, cerrada=False, const_width=0.25)
            (ax, ay), (bx, by) = ln.coords[0], ln.coords[-1]
            c = ln.interpolate(0.5, normalized=True)
            _texto(msp, "muro adosado", (c.x, c.y), 0.3, CAPA_NOTA, color=3,
                   rot=_angulo_legible(math.degrees(math.atan2(by - ay, bx - ax))), alin=TextEntityAlignment.BOTTOM_CENTER)

    # lote: UNA polilínea cerrada, en el orden del lote, desde el vértice 0
    _polilinea(msp, lote_pts, CAPA_LOTE, cerrada=True)

    # huella: UNA polilínea cerrada, en el orden de la huella de la VIT
    _sombreado(msp, esc.huella, CAPA_HUELLA, transparencia=0.55)
    pl = _polilinea(msp, list(esc.huella.exterior.coords)[:-1], CAPA_HUELLA, cerrada=True)
    # marca: «el vértice 0 de esta polilínea es el vértice 0 de la VIT». Mover, girar o invertir la
    # polilínea en CAD la conserva; redibujarla (RECTANG, PLINE) no. Ver `asociar_fachadas`.
    pl.set_xdata(APPID, [(1000, MARCA_ORDEN_VIT)])
    hb = marco.a_marco(esc.huella).bounds
    hc = esc.huella.centroid
    _texto(msp, "vivienda", (hc.x, hc.y + 0.35), H_ROTULO, CAPA_HUELLA, color=7)
    _texto(msp, f"{num_es(hb[2] - hb[0], 2)} × {num_es(hb[3] - hb[1], 2)} m", (hc.x, hc.y - 0.35), 0.3, CAPA_HUELLA, color=7)

    # lo que no cumple
    for cid, g in esc.fallas:
        _sombreado(msp, g, CAPA_FALLA, patron="ANSI31", escala=0.07, angulo=90)
        for parte in partes(g):  # las fallas lineales van con grosor para que se vean
            _contornos(msp, parte, CAPA_FALLA, **({"const_width": 0.15} if isinstance(parte, LineString) else {}))
        tit = next((c["titulo"] for c in esc.chequeos if c["id"] == cid), cid)
        _rotulo_en(msp, g, f"no cumple: {tit.split(' (')[0].lower()}", CAPA_FALLA)

    # cotas: lados del lote (afuera) y retiros (de deslinde a huella)
    for c in esc.cotas:
        if c.tipo == "lado":
            _cota(msp, c.p0, c.p1, -1.2)  # el lote es antihorario: afuera queda a la derecha
        else:
            color = 8 if c.ok is None else (None if c.ok else 1)
            _cota(msp, c.p0, c.p1, 0.0, color)


def _rotulo_antejardin(msp: Modelspace, esc: Escena, ang: float) -> None:
    """«antejardín: aquí no se construye», paralelo al frente y al costado de la cota del frente."""
    marco = esc.marco
    af = marco.a_marco(esc.antejardin)
    ax0, ay0, ax1, ay1 = af.bounds
    prof = ay1 - max(ay0, 0.0)
    # la cota del frente cruza la franja: el rótulo va en el tramo libre más largo
    xc = next((marco.punto_a_marco(*c.p0)[0] for c in esc.cotas if c.tipo == "retiro" and c.lado == "frente"), None)
    tramos = [(ax0, ax1)] if xc is None or not (ax0 < xc < ax1) else [(ax0, xc), (xc, ax1)]
    t0, t1 = max(tramos, key=lambda t: t[1] - t[0])
    txt = "antejardín: aquí no se construye"
    h = max(0.15, min(H_ROTULO, prof * 0.4, 0.85 * (t1 - t0) / (0.7 * len(txt))))  # ~0,7·h por letra
    _texto(msp, txt, marco.punto_a_mundo((t0 + t1) / 2, prof / 2), h, CAPA_NOTA, rot=ang, color=7)


def _rotulo_en(msp: Modelspace, g: BaseGeometry, txt: str, capa: str, *, color: int | None = None) -> None:
    """Rótulo dentro de la pieza más grande de `g`, paralelo a su lado más largo (o a la línea)."""
    pols = [p for p in partes(g) if isinstance(p, Polygon) and p.area > 1e-6]
    if pols:
        mayor = max(pols, key=lambda p: p.area)
        pts = list(mayor.exterior.coords)
        a, b = max(zip(pts, pts[1:]), key=lambda s: math.dist(s[0], s[1]))
        rp = mayor.representative_point()
        grosor = mayor.area / max(math.dist(a, b), 1e-6)
    else:
        lineas = [p for p in partes(g) if isinstance(p, LineString) and p.length > 1e-6]
        if not lineas:
            return
        mayor_l = max(lineas, key=lambda ln: ln.length)
        a, b = mayor_l.coords[0], mayor_l.coords[-1]
        rp = mayor_l.interpolate(0.5, normalized=True)
        grosor = 1.0
    h = max(0.15, min(H_TEXTO, grosor * 0.3))
    rot = _angulo_legible(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])))
    _texto(msp, txt, (rp.x, rp.y), h, capa, rot=rot, color=color)


def _norte_y_escala(msp: Modelspace, caja: tuple[float, float, float, float]) -> None:
    x0, y0, x1, y1 = caja
    # norte: flecha con muesca y una «N», arriba a la derecha de la planta
    nx, ny = x1 - 0.8, y1 + 0.4
    pts = [(nx, ny + 2.2), (nx + 0.7, ny), (nx, ny + 0.45), (nx - 0.7, ny)]
    _sombreado(msp, Polygon(pts), CAPA_NOTA, color=7)
    _polilinea(msp, pts, CAPA_NOTA, cerrada=True, color=7)
    _texto(msp, "N", (nx, ny + 2.75), 0.6, CAPA_NOTA, color=7)
    # escala gráfica y nota de unidades, abajo a la izquierda
    ancho = x1 - x0
    largo = next((L for L in (1, 2, 5, 10, 20, 50, 100) if L >= 0.18 * ancho), 100)
    sx, sy = x0, y0 - 1.2
    paso = largo / 2
    for i in range(2):
        celda = [(sx + i * paso, sy), (sx + (i + 1) * paso, sy), (sx + (i + 1) * paso, sy + 0.3), (sx + i * paso, sy + 0.3)]
        if i == 0:
            _sombreado(msp, Polygon(celda), CAPA_NOTA, color=7)
        _polilinea(msp, celda, CAPA_NOTA, cerrada=True, color=7)
    _texto(msp, "0", (sx, sy - 0.25), 0.3, CAPA_NOTA, alin=TextEntityAlignment.TOP_CENTER, color=7)
    _texto(msp, f"{largo} m", (sx + largo, sy - 0.25), 0.3, CAPA_NOTA, alin=TextEntityAlignment.TOP_CENTER, color=7)
    _texto(msp, "Unidades: metros · dibujo 1:1 (1 unidad = 1 m) · norte arriba", (sx + largo + 1.0, sy + 0.15), 0.3,
           CAPA_NOTA, alin=TextEntityAlignment.MIDDLE_LEFT, color=7)


# --------------------------------------------------------------------------- cortes


def _corte(msp: Modelspace, c: Corte, x0: float, y_tope: float) -> tuple[float, float]:
    """Dibuja un corte con su esquina superior izquierda en (x0, y_tope). Devuelve (y_inferior, x_derecha)."""
    s0, s1, zmax = c.extension
    base = y_tope - 1.4 - zmax

    def P(s: float, z: float) -> Punto:
        return (x0 + (s - s0), base + z)

    _texto(msp, c.titulo, (x0, y_tope - 0.4), H_TITULO_CORTE, CAPA_NOTA, alin=TextEntityAlignment.MIDDLE_LEFT, color=7)

    # suelo: calle y lote como franjas bajo la línea de terreno
    if c.calle:
        calle = [P(c.calle[0], -0.5), P(c.calle[1], -0.5), P(c.calle[1], 0), P(c.calle[0], 0)]
        _sombreado(msp, Polygon(calle), CAPA_NOTA, color=GRIS_CLARO, transparencia=0.5)
        _polilinea(msp, calle, CAPA_NOTA, cerrada=True)
        _texto(msp, "calle", P((c.calle[0] + c.calle[1]) / 2, -0.25), 0.28, CAPA_NOTA, color=7)
    lote = [P(c.suelo[0], -0.5), P(c.suelo[1], -0.5), P(c.suelo[1], 0), P(c.suelo[0], 0)]
    _polilinea(msp, lote, CAPA_NOTA, cerrada=True, color=7)
    _polilinea(msp, [P(s0, 0), P(s1, 0)], CAPA_NOTA, cerrada=False, color=7, lineweight=50)
    _texto(msp, c.izquierda, P(s0, -1.0), 0.32, CAPA_NOTA, alin=TextEntityAlignment.MIDDLE_LEFT, color=7)
    _texto(msp, c.derecha, P(s1, -1.0), 0.32, CAPA_NOTA, alin=TextEntityAlignment.MIDDLE_RIGHT, color=7)
    for s in c.suelo:
        _polilinea(msp, [P(s, 0), P(s, zmax * 0.9)], CAPA_NOTA, cerrada=False, linetype="DOT", ltscale=0.15)

    # marcas de antejardín y distanciamiento
    for s, txt in c.marcas:
        capa = CAPA_ANTEJARDIN if txt.startswith("antejard") else CAPA_DISTANCIAMIENTO
        _polilinea(msp, [P(s, 0), P(s, zmax * 0.55)], capa, cerrada=False, linetype="DASHED", ltscale=0.12)
        _texto(msp, txt, P(s - 0.15, zmax * 0.55), 0.26, CAPA_NOTA, rot=90.0, alin=TextEntityAlignment.BOTTOM_RIGHT, color=7)

    # vivienda en corte
    if c.edificio and c.altura is not None:
        e0, e1 = c.edificio
        rect = [P(e0, 0), P(e1, 0), P(e1, c.altura), P(e0, c.altura)]
        _sombreado(msp, Polygon(rect), CAPA_RASANTE, color=5, transparencia=0.6)
        _polilinea(msp, rect, CAPA_RASANTE, cerrada=True)
        _texto(msp, fm(c.altura), P((e0 + e1) / 2, c.altura / 2), 0.4, CAPA_NOTA, color=7)
        _cota(msp, P(e1, 0), P(e1, c.altura), -0.8)  # a la derecha del volumen

    # lo que no cumple
    for g in c.fallas:
        pol = Polygon([P(x, y) for x, y in list(g.exterior.coords)[:-1]])
        _sombreado(msp, pol, CAPA_FALLA, patron="ANSI31", escala=0.07, angulo=90)
        _contornos(msp, pol, CAPA_FALLA)

    # altura máxima del plan
    if c.altura_max is not None:
        _polilinea(msp, [P(c.suelo[0], c.altura_max), P(c.suelo[1], c.altura_max)], CAPA_RASANTE, cerrada=False,
                   linetype="DASHED2", ltscale=0.4)
        _texto(msp, f"altura máxima {fm(c.altura_max)}", P(c.suelo[0] + 0.3, c.altura_max + 0.3), 0.3, CAPA_NOTA,
               alin=TextEntityAlignment.BOTTOM_LEFT, color=7)

    # rasantes desde su origen y con su ángulo, hasta el borde del corte
    for r in c.rasantes:
        tg = math.tan(math.radians(min(r.grados, 89.9)))
        s_fin = min(max(r.s0 + r.sentido * zmax / tg, s0), s1)
        z_fin = abs(s_fin - r.s0) * tg
        _polilinea(msp, [P(r.s0, 0), P(s_fin, z_fin)], CAPA_RASANTE, cerrada=False)
        q = P(s_fin, z_fin)
        alin = TextEntityAlignment.TOP_RIGHT if r.sentido > 0 else TextEntityAlignment.TOP_LEFT
        _texto(msp, f"rasante {num_es(r.grados, 1)}°", (q[0] - r.sentido * 0.3, q[1] - 0.2), 0.3, CAPA_NOTA,
               alin=alin, color=6)
    return base - 1.6, x0 + (s1 - s0)


# --------------------------------------------------------------------------- notas


def _notas(esc: Escena) -> str:
    """Contenido del bloque de notas (MTEXT): título, régimen, veredicto, chequeos, condiciones y notas."""
    L: list[str] = []
    L.append("{\\H1.8x;" + _mtexto(esc.titulo) + "}")
    if esc.subtitulo:
        L.append(_mtexto(esc.subtitulo))
    regimen_txt = getattr(esc, "regimen_txt", None)
    if regimen_txt:
        L.append("Régimen: " + _mtexto(regimen_txt))
    vtxt = VEREDICTO_TXT.get(esc.veredicto) or VEREDICTO_DXF.get(esc.veredicto) or esc.veredicto  # el mismo rótulo que el SVG
    L.append("Veredicto: {\\H1.3x;\\C%d;%s}" % (COLOR_VEREDICTO.get(esc.veredicto, 7), _mtexto(vtxt)))
    grupos = list(dict.fromkeys([*GRUPO_TXT, *(c.get("grupo") for c in esc.chequeos)]))
    for g in grupos:
        chs = [c for c in esc.chequeos if c.get("grupo") == g]
        if not chs:
            continue
        L.append("")
        L.append("{\\H1.25x;" + _mtexto(GRUPO_TXT.get(g) or str(g).replace("_", " ").capitalize()) + "}")
        for c in chs:
            L.append(_linea_estado(c))
    condiciones = getattr(esc, "condiciones", None) or []
    if condiciones:
        L.append("")
        L.append("{\\H1.25x;Condiciones para acogerse al régimen}")
        for c in condiciones:
            L.append(_linea_estado(c))
    fichas = (esc.resultado or {}).get("fichas") or []
    if fichas:
        L.append("")
        L.append("{\\H1.25x;Lo que este lote le agrega a la VIT}")
        for f in fichas:
            costo = "sin precio histórico todavía" if f.get("costo_minimo_uf") is None else f"desde {num_es(f['costo_minimo_uf'], 1)} UF"
            alts = ", ".join((a.get("titulo") or a.get("id") or "") + (" (más verde)" if a.get("mas_verde") else "")
                             for a in f.get("alternativas") or []) or "sin alternativas cargadas"
            L.append(_mtexto(f"{f.get('titulo') or f.get('id')} — {costo}. Alternativas: {alts}."))
    if esc.notas:
        L.append("")
        L.append("{\\H1.25x;Notas}")
        L.extend(_mtexto(f"· {n}") for n in esc.notas)
    return "\\P".join(L)


def _linea_estado(c: dict[str, Any]) -> str:
    """«[estado] Título: frase (Fuente: texto)», con el estado en su color."""
    estado = str(c.get("estado") or "sin_dato")
    # chequeos: titulo + frase; condiciones del régimen: texto (la condición) + frase
    tit = c.get("titulo") or c.get("texto") or str(c.get("id") or "").replace("_", " ")
    frase = c.get("frase") or ""
    fuente = c.get("fuente") or {}
    ftxt = fuente.get("texto") if isinstance(fuente, dict) else str(fuente)
    cuerpo = (f"{tit}: {frase}" if frase else str(tit)) + (f" (Fuente: {ftxt})" if ftxt else "")
    etiqueta = ESTADO_TXT.get(estado, estado.replace("_", " "))
    return "{\\C%d;[%s]} %s" % (COLOR_ESTADO.get(estado, 7), _mtexto(etiqueta), _mtexto(cuerpo))


# --------------------------------------------------------------------------- exportar


def exportar_dxf(ev: Evaluacion | Escena) -> Drawing:
    """Documento DXF en memoria (no toca el disco): planta, cortes, cotas, notas y metadatos."""
    if getattr(ev, "regimen", None) == "ambos":
        raise ValueError("Un DXF dibuja un régimen a la vez: exporte ev.general o ev.art_6_2_9.")
    esc = ev if isinstance(ev, Escena) else construir(ev)  # type: ignore[arg-type]
    doc = _documento()
    msp = doc.modelspace()
    lote_pts = [(float(x), float(y)) for x, y in ((esc.resultado or {}).get("lote_poligono")
                                                  or list(esc.lote.exterior.coords)[:-1])]

    _planta(msp, esc, lote_pts)
    x0, y0, x1, y1 = unary_union([esc.lote, esc.calle]).bounds
    caja = (x0 - 2.5, y0 - 2.5, x1 + 2.5, y1 + 2.5)
    _texto(msp, "Planta", (caja[0], caja[3] + 1.0), 0.7, CAPA_NOTA, alin=TextEntityAlignment.MIDDLE_LEFT, color=7)
    _norte_y_escala(msp, caja)

    # cortes a la derecha de la planta, uno bajo el otro
    xc = caja[2] + max(4.0, 0.12 * (caja[2] - caja[0]))
    y = caja[3] + 1.6
    x_der = caja[2]
    for c in esc.cortes:
        y, xd = _corte(msp, c, xc, y)
        y -= 2.0
        x_der = max(x_der, xd)
    y_inf = min(caja[1] - 3.0, y)

    # bloque de notas bajo todo, del ancho del dibujo
    ancho = max(x_der - caja[0], 30.0)
    notas = _notas(esc)
    mt = msp.add_mtext(notas, dxfattribs=_attrs(CAPA_NOTA, 7, style=ESTILO_TEXTO, char_height=H_NOTAS, width=ancho))
    mt.set_location((caja[0], y_inf), attachment_point=MTextEntityAlignment.TOP_LEFT)

    _metadatos(doc, esc, lote_pts)
    # vista inicial: todo el dibujo (alto de las notas estimado: líneas × interlineado, con holgura)
    y_sup = caja[3] + 3.5
    y_fin = y_inf - (notas.count("\\P") + 1) * H_NOTAS * 1.7 * 1.3
    doc.set_modelspace_vport(height=(y_sup - y_fin) * 1.05, center=((caja[0] + x_der) / 2, (y_sup + y_fin) / 2))
    return doc


def dxf_bytes(ev: Evaluacion | Escena) -> bytes:
    """El DXF como bytes (texto UTF-8), listo para descargar o pasar a `leer_dxf`."""
    s = io.StringIO()
    exportar_dxf(ev).write(s)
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
