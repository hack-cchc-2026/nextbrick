"""SVG para quien no usa CAD: planta del lote, cortes con rasantes y la lista de chequeos en palabras.

Escrito a mano (plantillas de texto) para controlar el estilo. Autocontenido: sin fuentes externas
(usa listas de respaldo), norte arriba, ids y clases para que una página web agregue tooltips.

Para incrustarlo en la web: el <svg> raíz lleva solo `viewBox` (sin ancho ni alto en píxeles, así
escala con su contenedor), el lienzo es transparente (sin fondo de página) y el texto y las líneas
«de tinta» usan `currentColor` (variables CSS `--nb-tinta`, `--nb-halo`; ver `estilo.py`), así
sirve sobre fondos claros y oscuros. Los rótulos de la planta pasan por un acomodador que evita
que se monten (`estilo.Rotulos`): si un rótulo no cabe en ninguna posición candidata, se omite y
lo cubren la leyenda y los tooltips.

`dibujar_svg(ev, vista="planta" | "isometrica")` devuelve el texto; `guardar_svg(ev, ruta)` lo escribe.
"""

from __future__ import annotations

import math
from pathlib import Path

from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from .escena import VEREDICTO_TXT, Corte, Escena, construir
from .estilo import (ALERTA, CALLE, CONFIRMAR, GRIS, MONO, MORTERO, PLANO, ROJO, SANS, TERRACOTA, VERDE, Candidato,
                     Rotulos, a, angulo_legible, caja_texto, estilo, f, t, texto)
from .formato import num_es
from .geometria import partes
from .motor import Evaluacion

GRAFITO = "#1E2227"
ANCHO = 1280
VISTAS = ("planta", "isometrica")

COLOR_VEREDICTO = {"cabe": PLANO, "cabe_con_complementos": ALERTA, "cabe_sujeto_a_confirmacion": "#8FB0F0",
                   "faltan_datos": GRIS, "no_cabe": TERRACOTA}
TEXTO_VEREDICTO = {"cabe": "#FFFFFF", "cabe_con_complementos": GRAFITO, "cabe_sujeto_a_confirmacion": GRAFITO,
                   "faltan_datos": "#FFFFFF", "no_cabe": "#FFFFFF"}
ICONO = {"cumple": ("✓", VERDE), "no_cumple": ("✗", ROJO), "requiere_complemento": ("+", ALERTA), "sin_dato": ("?", GRIS),
         "por_confirmar": ("!", CONFIRMAR)}
ESTADO_TXT = {"cumple": "cumple", "no_cumple": "no cumple", "requiere_complemento": "requiere complemento",
              "sin_dato": "sin dato", "por_confirmar": "por confirmar"}
TITULO_CONDICION = {
    "uso_residencial": "Uso residencial", "superficie_min": "Tamaño del predio",
    "unidades_por_superficie": "Viviendas según el tamaño del predio", "patio_min": "Patio",
    "beneficiarios": "Beneficiarios", "financiamiento": "Financiamiento", "predio_elegible": "Predio elegible",
}
DEF_CLAVES = {
    "antejardin": ("antejardin",), "distanciamiento": ("distanciamiento",), "rasante": ("rasante",),
    "cos": ("ocupacion",), "cc": ("constructibilidad",), "adosamiento": ("adosamiento",),
}
ROTULO_ANTEJARDIN = "antejardín: aquí no se construye"
ROTULO_FRANJA = "distancia a los vecinos"

# compatibilidad con quien importaba estos nombres
_t, _a, _f, _texto, _angulo_legible = t, a, f, texto, angulo_legible


def _definicion(esc: Escena, clave: str) -> str | None:
    for k, txt in esc.definiciones.items():
        if any(w in k for w in DEF_CLAVES.get(clave, (clave,))):
            return txt if isinstance(txt, str) else (txt or {}).get("texto")
    return None


def envolver(txt: str, max_chars: int) -> list[str]:
    lineas, actual = [], ""
    for palabra in txt.split():
        if actual and len(actual) + 1 + len(palabra) > max_chars:
            lineas.append(actual)
            actual = palabra
        else:
            actual = f"{actual} {palabra}" if actual else palabra
    if actual:
        lineas.append(actual)
    return lineas or [""]


class _Plano:
    """Transformación metros locales → píxeles, con norte arriba (y del SVG invertida)."""

    def __init__(self, bounds: tuple[float, float, float, float], x0: float, y0: float, w: float, h: float):
        minx, miny, maxx, maxy = bounds
        self.k = min(w / max(maxx - minx, 1e-6), h / max(maxy - miny, 1e-6))
        self.ox = x0 + (w - (maxx - minx) * self.k) / 2 - minx * self.k
        self.oy = y0 + (h - (maxy - miny) * self.k) / 2 + maxy * self.k

    def p(self, x: float, y: float) -> tuple[float, float]:
        return self.ox + x * self.k, self.oy - y * self.k

    def g(self, geom: BaseGeometry) -> BaseGeometry:
        from shapely.affinity import affine_transform

        return affine_transform(geom, [self.k, 0, 0, -self.k, self.ox, self.oy])

    def ruta(self, geom: BaseGeometry) -> str:
        d = []
        for pol in partes(geom):
            if isinstance(pol, Polygon):
                for anillo in [pol.exterior, *pol.interiors]:
                    pts = [self.p(x, y) for x, y in list(anillo.coords)[:-1]]
                    d.append("M" + " L".join(f"{f(x)},{f(y)}" for x, y in pts) + " Z")
            elif isinstance(pol, LineString):
                pts = [self.p(x, y) for x, y in pol.coords]
                d.append("M" + " L".join(f"{f(x)},{f(y)}" for x, y in pts))
        return " ".join(d)


def _defs() -> str:
    return f"""<defs>
  <pattern id="nb-rayado-antejardin" patternUnits="userSpaceOnUse" width="9" height="9" patternTransform="rotate(45)">
    <rect width="9" height="9" fill="{MORTERO}"/><line x1="0" y1="0" x2="0" y2="9" stroke="{ALERTA}" stroke-width="4"/>
  </pattern>
  <pattern id="nb-rayado-falla" patternUnits="userSpaceOnUse" width="7" height="7" patternTransform="rotate(-45)">
    <rect width="7" height="7" fill="{ROJO}" fill-opacity="0.35"/><line x1="0" y1="0" x2="0" y2="7" stroke="{ROJO}" stroke-width="3"/>
  </pattern>
  <pattern id="nb-rayado-confirmar" patternUnits="userSpaceOnUse" width="7" height="7" patternTransform="rotate(-45)">
    <rect width="7" height="7" fill="{ALERTA}" fill-opacity="0.35"/><line x1="0" y1="0" x2="0" y2="7" stroke="{CONFIRMAR}" stroke-width="2"/>
  </pattern>
  <marker id="nb-flecha" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
    <path d="M0,1 L9,5 L0,9 z" fill="context-stroke"/>
  </marker>
</defs>"""


# --------------------------------------------------------------------------- planta


def _candidatos_sobre(geom_px: BaseGeometry, rot: float, eje: tuple[float, float], pasos=(0, -0.25, 0.25, -0.4, 0.4)) -> list[Candidato]:
    """Puntos dentro de una franja (en píxeles), corridos a lo largo de `eje` (vector unitario)."""
    c = geom_px.representative_point()
    minx, miny, maxx, maxy = geom_px.bounds
    largo = max(maxx - minx, maxy - miny)
    out = []
    for p in pasos:
        x, y = c.x + eje[0] * p * largo, c.y + eje[1] * p * largo
        if geom_px.buffer(-1).contains(Point(x, y)) or p == 0:
            out.append(Candidato(x, y, rot))
    return out


CTX_CALLE_OP, CTX_EDIF_OP, CTX_EDIF_BORDE_OP = 0.075, 0.09, 0.34  # entorno OSM: tinta muy diluida
CTX_AGUA, CTX_PLAYA, CTX_VERDE = "#5B9BD5", "#D9C27E", "#6FAA5E"


def _contexto_planta(esc: Escena, tr: _Plano, x0: float, y0: float, w: float, h: float) -> tuple[list[str], list]:
    """Fondo suave con el entorno OSM (áreas verdes, agua, calles con su ancho, edificios vecinos), recortado
    al panel. Devuelve (svg, calles con nombre para rotular). Va debajo de todo lo del motor."""
    from shapely.geometry import MultiLineString

    ctx = esc.contexto
    k = tr.k
    # la ventana visible, en metros del lote
    vx0, vx1 = (x0 + 1 - tr.ox) / k, (x0 + w - 1 - tr.ox) / k
    vy0, vy1 = (tr.oy - (y0 + h - 1)) / k, (tr.oy - (y0 + 1)) / k
    ctx = ctx.recortar((vx0 - 5, vy0 - 5, vx1 + 5, vy1 + 5))
    import re

    cid = "nb-ctx-recorte-" + re.sub(r"[^\w-]", "", f"{ctx.lote_id}-{esc.regimen}")  # único si hay varios SVG en una página
    out = ['<clipPath id="{}"><rect x="{}" y="{}" width="{}" height="{}" rx="9"/></clipPath>'.format(
        cid, f(x0 + 1), f(y0 + 1), f(w - 2), f(h - 2)),
        f'<g id="contexto" class="nb-contexto" clip-path="url(#{cid})">'
        f'<title>Entorno: {t(ctx.atribucion)}. Solo referencia visual: no entra en ningún chequeo.</title>']
    for a_ in ctx.verde:
        out.append(f'<path class="nb-ctx-verde" d="{tr.ruta(a_.geom)}" fill="{CTX_VERDE}" fill-opacity="0.16" stroke="none"/>')
    for a_ in ctx.agua:
        if a_.geom.geom_type in ("LineString", "MultiLineString"):
            out.append(f'<path class="nb-ctx-agua" d="{tr.ruta(a_.geom)}" fill="none" stroke="{CTX_AGUA}" '
                       f'stroke-opacity="0.55" stroke-width="2"/>')
        else:
            col = CTX_PLAYA if a_.clase == "playa" else CTX_AGUA
            out.append(f'<path class="nb-ctx-agua" d="{tr.ruta(a_.geom)}" fill="{col}" fill-opacity="0.2" stroke="none"/>')
    bandas = [c.geom.buffer(c.ancho_m / 2, join_style="round") for c in ctx.calles]
    if bandas:
        out.append(f'<path class="nb-ctx-calles" d="{tr.ruta(unary_union(bandas))}" fill="currentColor" '
                   f'fill-opacity="{CTX_CALLE_OP}" stroke="currentColor" stroke-opacity="0.18" stroke-width="0.8"/>')
    if ctx.edificios:
        d = " ".join(tr.ruta(e.geom) for e in ctx.edificios)
        out.append(f'<path class="nb-ctx-edificios" d="{d}" fill="currentColor" fill-opacity="{CTX_EDIF_OP}" '
                   f'stroke="currentColor" stroke-opacity="{CTX_EDIF_BORDE_OP}" stroke-width="0.9" stroke-linejoin="round"/>')
    out.append("</g>")
    # calles con nombre: una entrada por nombre, con todos sus tramos visibles
    por_nombre: dict[str, list] = {}
    for c in ctx.calles:
        if c.nombre:
            por_nombre.setdefault(c.nombre, []).extend(p for p in partes(c.geom) if isinstance(p, LineString))
    calles = [(n, MultiLineString(ls)) for n, ls in sorted(por_nombre.items()) if ls]
    return out, calles


def _rotular_calles_ctx(calles: list, tr: _Plano, esc: Escena, rot_: Rotulos) -> list[str]:
    """Nombre de cada calle del entorno, a lo largo de su tramo recto más largo, sin tapar el lote."""
    lote_px = tr.g(esc.lote).buffer(4)
    out = []
    for nombre, ml in calles:
        tramos = []
        for ls in ml.geoms:
            pts = [tr.p(*c) for c in ls.coords]
            tramos += [(a_, b_) for a_, b_ in zip(pts, pts[1:])]
        tramos.sort(key=lambda s: -math.dist(*s))
        cands = []
        ancho = 0.56 * 12 * len(nombre)
        for (ax, ay), (bx, by) in tramos[:4]:
            lg = math.dist((ax, ay), (bx, by))
            if lg < ancho * 0.8:
                continue
            rot = angulo_legible(bx - ax, by - ay)
            for s in (0.5, 0.3, 0.7, 0.18, 0.82):
                cx, cy = ax + (bx - ax) * s, ay + (by - ay) * s
                c = Candidato(cx, cy, rot)
                if not caja_texto(cx, cy, nombre, 12, "middle", "600", rot).intersects(lote_px):
                    cands.append(c)
        if cands:
            out.append(rot_.poner(nombre, cands, 12, None, peso="600", clase="nb-ctx-nombre-calle", secundario=True))
    return out


def _plano(esc: Escena, x0: float, y0: float, w: float, h: float) -> list[str]:
    out: list[str] = []
    todo = unary_union([esc.lote, esc.calle, *(getattr(esc, "calles_extra", None) or [])])
    minx, miny, maxx, maxy = todo.bounds
    ctx = getattr(esc, "contexto", None)
    m = 0.10 * max(maxx - minx, maxy - miny) + 2.0
    if ctx is not None:  # con entorno se ve un poco más de barrio alrededor
        m = max(9.0, 0.2 * max(maxx - minx, maxy - miny) + 4.0)
    tr = _Plano((minx - m, miny - m, maxx + m, maxy + m), x0 + 10, y0 + 10, w - 20, h - 56)
    k = tr.k
    rot_ = Rotulos(limite=box(x0 + 2, y0 + 2, x0 + w - 2, y0 + h - 2), papel=tr.g(todo))
    capas: dict[str, list[str]] = {n: [] for n in ("fondo", "dibujo", "cotas", "rotulos")}

    out.append('<g id="planta" class="nb-planta">')
    out.append(f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" class="nb-panel" rx="10"/>')
    calles_ctx: list = []
    if ctx is not None:
        ctx_svg, calles_ctx = _contexto_planta(esc, tr, x0, y0, w, h)
        out.extend(ctx_svg)

    # ---- obstáculos fijos: norte, escala, leyenda
    nx0, ny0 = x0 + w - 34, y0 + 44
    giro = ctx.rotacion_grados if ctx is not None else 0.0  # ubicación ilustrativa: el norte verdadero gira
    giro_attr = f' transform="rotate({f(giro)} {f(nx0)} {f(ny0 - 9)})"' if abs(giro) > 1e-6 else ""
    flecha = (f'<path d="M{f(nx0)},{f(ny0 - 24)} L{f(nx0 + 10)},{f(ny0 + 6)} L{f(nx0)},{f(ny0)} L{f(nx0 - 10)},{f(ny0 + 6)} Z" class="nb-rl"/>'
              + texto(nx0, ny0 - 34, "N", 15, None, peso="700", familia=MONO, halo=ctx is not None))
    if giro_attr:
        flecha = f"<g{giro_attr}>{flecha}</g>"
    capas["fondo"].append(f'<g id="norte" class="nb-norte"><title>Norte</title>{flecha}</g>')
    rot_.ocupar(box(nx0 - 24, ny0 - 48, nx0 + 24, ny0 + 16) if giro_attr else box(nx0 - 14, ny0 - 44, nx0 + 14, ny0 + 8))
    if ctx is not None:  # rótulos honestos del entorno, arriba a la izquierda
        yy = y0 + 20
        if ctx.etiqueta:
            et = ctx.etiqueta
            ew = 7.0 * len(et) + 20
            capas["fondo"].append(f'<g id="ubicacion-ilustrativa" class="nb-ilustrativa"><title>El lote es ficticio: '
                                  f'se dibuja en un lugar real de su zona solo para dar contexto.</title>'
                                  f'<rect x="{f(x0 + 12)}" y="{f(yy - 11)}" width="{f(ew)}" height="22" rx="11" fill="{ALERTA}"/>'
                                  + texto(x0 + 12 + ew / 2, yy + 0.5, et, 12, GRAFITO, peso="700", halo=False) + "</g>")
            rot_.ocupar(box(x0 + 10, yy - 13, x0 + 14 + ew, yy + 13))
            yy += 24
        capas["fondo"].append(f'<g id="atribucion-osm" class="nb-atribucion">'
                              + texto(x0 + 14, yy, ctx.atribucion, 10.5, None, ancla="start", halo=True, secundario=True)
                              + "</g>")
        rot_.ocupar(caja_texto(x0 + 14, yy, ctx.atribucion, 10.5, "start"))
    largo = next((L for L in (1, 2, 5, 10, 20, 50, 100, 200) if L * k >= 70), 200)
    sx0, sy0 = x0 + 20, y0 + h - 24
    seg = largo * k / 2
    capas["fondo"].append(
        '<g id="escala" class="nb-escala"><title>Escala gráfica</title>'
        f'<rect x="{f(sx0)}" y="{f(sy0)}" width="{f(seg)}" height="7" class="nb-rl"/>'
        f'<rect x="{f(sx0 + seg)}" y="{f(sy0)}" width="{f(seg)}" height="7" fill="none" class="nb-ln" stroke-width="1"/>'
        + texto(sx0, sy0 - 10, "0", 12, None, halo=False) + texto(sx0 + 2 * seg, sy0 - 10, f"{largo} m", 12, None, halo=False)
        + "</g>")
    rot_.ocupar(box(sx0 - 8, sy0 - 20, sx0 + 2 * seg + 30, sy0 + 10))
    color = PLANO if esc.huella_ok else TERRACOTA
    items = [("url(#nb-rayado-antejardin)", "antejardín"), (ALERTA, "distancia a los vecinos"),
             (color, "vivienda"), ("url(#nb-rayado-falla)", "no cumple")]
    if esc.dudas:
        items.append(("url(#nb-rayado-confirmar)", "por confirmar"))
    if esc.adosamientos:
        items.append((GRAFITO, "muro adosado"))
    lx, ly = sx0 + 2 * seg + 46, sy0 + 3
    leyenda = ['<g id="leyenda" class="nb-leyenda">']
    for fill, txt in items:
        if lx + 30 + 6.8 * len(txt) > x0 + w - 8:
            break
        op = ' fill-opacity="0.3"' if fill == ALERTA else ""
        leyenda.append(f'<rect x="{f(lx)}" y="{f(ly - 8)}" width="16" height="16" fill="{fill}"{op} class="nb-ln" stroke-width="0.8"/>')
        leyenda.append(texto(lx + 22, ly, txt, 12, None, ancla="start", halo=False))
        rot_.ocupar(caja_texto(lx + 22, ly, txt, 12, "start"))
        rot_.ocupar(box(lx, ly - 8, lx + 16, ly + 8))
        lx += 34 + 6.6 * len(txt)
    leyenda.append("</g>")
    capas["fondo"].extend(leyenda)

    # ---- dibujo
    anc = "ancho sin dato" if esc.ancho_calle is None else f"{num_es(esc.ancho_calle, 1)} m"
    capas["dibujo"].append(f'<g id="calle" class="nb-calle"><title>Calle ({anc}). La rasante del frente se mide desde su eje.</title>')
    capas["dibujo"].append(f'<path d="{tr.ruta(esc.calle)}" fill="{CALLE}" stroke="none"/>')
    capas["dibujo"].append(f'<path d="{tr.ruta(esc.eje_calle)}" fill="none" stroke="#FFFFFF" stroke-width="2" stroke-dasharray="10 8"/>')
    capas["dibujo"].append("</g>")
    for i, cx in enumerate(getattr(esc, "calles_extra", None) or []):  # lote esquina: la otra calle
        capas["dibujo"].append(f'<g id="calle-{i + 2}" class="nb-calle nb-calle-esquina"><title>Otra calle de la esquina: '
                               'también lleva antejardín y la rasante se mide desde su eje.</title>'
                               f'<path d="{tr.ruta(cx)}" fill="{CALLE}" stroke="none"/></g>')
    capas["dibujo"].append(f'<g id="lote" class="nb-lote"><title>Lote: {t(num_es(esc.lote.area, 1))} m²</title>'
                           f'<path d="{tr.ruta(esc.lote)}" fill="{MORTERO}" stroke="none"/></g>')
    if not esc.franja.is_empty:
        d = _definicion(esc, "distanciamiento") or "Distancia mínima entre la casa y el deslinde con el vecino."
        capas["dibujo"].append(f'<g id="distanciamiento" class="nb-distanciamiento" data-def={a(d)}><title>{t(d)}</title>'
                               f'<path d="{tr.ruta(esc.franja)}" fill="{ALERTA}" fill-opacity="0.30" stroke="none"/></g>')
    if not esc.antejardin.is_empty:
        d = _definicion(esc, "antejardin") or "Franja entre la calle y la línea donde puede empezar la construcción."
        capas["dibujo"].append(f'<g id="antejardin" class="nb-antejardin" data-def={a(d)}><title>{t(d)}</title>'
                               f'<path d="{tr.ruta(esc.antejardin)}" fill="url(#nb-rayado-antejardin)" stroke="{ALERTA}" stroke-width="1"/></g>')
    if not esc.edificable.is_empty:
        capas["dibujo"].append('<g id="area-edificable" class="nb-area-edificable"><title>Área donde se puede construir</title>'
                               f'<path d="{tr.ruta(esc.edificable)}" fill="none" stroke="{PLANO}" stroke-width="1.5" stroke-dasharray="6 5"/></g>')
    capas["dibujo"].append(f'<path id="lote-borde" d="{tr.ruta(esc.lote)}" fill="none" stroke="{GRAFITO}" stroke-width="2.5" stroke-linejoin="round"/>')

    hc = esc.huella.centroid
    hx, hy = tr.p(hc.x, hc.y)
    hb = esc.marco.a_marco(esc.huella).bounds
    dims = f"{num_es(hb[2] - hb[0], 2)} × {num_es(hb[3] - hb[1], 2)} m"
    estado = "cabe en el lote" if esc.huella_ok else "no cumple: ver lo marcado en rojo"
    capas["dibujo"].append(f'<g id="huella" class="nb-huella {"nb-ok" if esc.huella_ok else "nb-no-ok"}"><title>Vivienda ({dims}): {estado}</title>'
                           f'<path d="{tr.ruta(esc.huella)}" fill="{color}" fill-opacity="0.88" stroke="{GRAFITO}" stroke-width="2"/></g>')
    for i, muro in enumerate(esc.adosamientos):
        capas["dibujo"].append(f'<g id="adosamiento-{i}" class="nb-adosamiento"><title>Muro adosado al deslinde: '
                               f'{t(num_es(muro.length, 2))} m, sin ventanas hacia el vecino</title>'
                               f'<path d="{tr.ruta(muro)}" fill="none" stroke="{GRAFITO}" stroke-width="7" stroke-linecap="butt"/></g>')
    for lista, clase, patron, col, pre in ((esc.fallas, "nb-falla", "nb-rayado-falla", ROJO, "no cumple"),
                                           (esc.dudas, "nb-por-confirmar", "nb-rayado-confirmar", CONFIRMAR, "por confirmar")):
        for cid, g in lista:
            tit = next((c["titulo"] for c in esc.chequeos if c["id"] == cid), cid)
            capas["dibujo"].append(f'<g id="{clase[3:]}-{cid}" class="{clase}" data-chequeo="{cid}"><title>{pre[:1].upper() + pre[1:]}: {t(tit)}</title>'
                                   f'<path d="{tr.ruta(g)}" fill="url(#{patron})" stroke="{col}" stroke-width="2"/></g>')

    # ---- cotas: primero las líneas (obstáculos), después sus números
    numeros: list[tuple] = []
    capas["cotas"].append('<g id="cotas" class="nb-cotas">')
    for c in esc.cotas:
        if c.tipo != "retiro":
            continue
        (ax, ay), (bx, by) = tr.p(*c.p0), tr.p(*c.p1)
        col = GRIS if c.ok is None else (None if c.ok else ROJO)
        exig = "" if c.exigido is None else f" (se exigen {num_es(c.exigido, 2)} m)"
        numeros.append((c, ax, ay, bx, by, col, exig))
        rot_.ocupar(LineString([(ax, ay), (bx, by)]).buffer(2.5))
    for c, ax, ay, bx, by, col, exig in numeros:
        stroke = f'stroke="{col or GRAFITO}"'
        capas["cotas"].append(f'<g class="nb-cota-retiro" data-lado="{c.lado}"><title>Retiro {c.lado}: {t(c.texto)}{t(exig)}</title>'
                              f'<line x1="{f(ax)}" y1="{f(ay)}" x2="{f(bx)}" y2="{f(by)}" {stroke} stroke-width="1.6" '
                              f'marker-start="url(#nb-flecha)" marker-end="url(#nb-flecha)"/>')
        L = math.hypot(bx - ax, by - ay) or 1
        ux, uy = (bx - ax) / L, (by - ay) / L
        rot = angulo_legible(bx - ax, by - ay)
        cands = []
        wtxt = 7.6 * len(c.texto) + 8
        if L >= wtxt:
            for off in (11, -11, 18, -18):  # al lado de la línea, paralelo a ella
                cands.append(Candidato((ax + bx) / 2 - uy * off, (ay + by) / 2 + ux * off, rot))
        for d in (wtxt / 2 * abs(ux) + 9 * abs(uy) + 6, wtxt / 2 * abs(ux) + 9 * abs(uy) + 20):
            cands.append(Candidato(ax - ux * d, ay - uy * d))  # afuera del lote, del lado del deslinde
        for off in (11, -11, 18, -18):  # cota corta: al lado igual, aunque el número sea más largo que la línea
            cands.append(Candidato((ax + bx) / 2 - uy * off, (ay + by) / 2 + ux * off, rot))
        cands.append(Candidato(bx + ux * (wtxt / 2 + 6), by + uy * (wtxt / 2 + 6)))  # último recurso: del lado de la vivienda
        capas["cotas"].append(rot_.poner(c.texto, cands, 13, col, peso="700", clase="nb-cota-num"))
        capas["cotas"].append("</g>")
    capas["cotas"].append("</g>")

    # ---- rótulos, por prioridad
    R = capas["rotulos"]
    (ax, ay), (bx, by) = [tr.p(*cc) for cc in esc.eje_calle.coords]
    L = math.hypot(bx - ax, by - ay) or 1
    ux, uy = (bx - ax) / L, (by - ay) / L
    rc = angulo_legible(bx - ax, by - ay)
    # antejardín
    (f0x, f0y), (f1x, f1y) = tr.p(*esc.frente[0]), tr.p(*esc.frente[1])
    lf = math.hypot(f1x - f0x, f1y - f0y) or 1
    fux, fuy = (f1x - f0x) / lf, (f1y - f0y) / lf
    rf = angulo_legible(f1x - f0x, f1y - f0y)
    if not esc.antejardin.is_empty:
        ante_px = tr.g(esc.antejardin)
        prof = esc.marco.a_marco(esc.antejardin).bounds[3] * k
        tam = max(8.0, min(13.0, prof * 0.62))
        pasos = (0, -0.3, 0.3, -0.2, 0.2, -0.38, 0.38)
        cands = [Candidato(c.x, c.y, c.rot, tam) for c in _candidatos_sobre(ante_px, rf, (fux, fuy), pasos)]
        cands += [Candidato(c.x, c.y, c.rot, min(tam, 9.5)) for c in _candidatos_sobre(ante_px, rf, (fux, fuy), pasos)]
        cp = ante_px.representative_point()
        # afuera, sobre la vereda/calle, con línea guía
        nfx, nfy = -fuy, fux  # hacia la calle (normal exterior del frente en pantalla)
        for o in (24, 38, 52, 66):
            for s in (0, -0.25, 0.25, -0.4, 0.4):
                cands.append(Candidato(cp.x + nfx * o + fux * s * lf, cp.y + nfy * o + fuy * s * lf, rf, 12, guia=(cp.x, cp.y)))
        R.append(rot_.poner(ROTULO_ANTEJARDIN, cands, 12, None, peso="600", clase="nb-rotulo-antejardin"))
    # vivienda
    hw = (hb[2] - hb[0]) * k
    if hw >= 46:
        tam = max(9.0, min(15.0, hw / 5.5))
        R.append(rot_.poner("vivienda", [Candidato(hx, hy - tam * 0.6), Candidato(hx, hy), Candidato(hx, hy - tam * 1.6),
                                         Candidato(hx, hy + tam * 0.9)], tam, "#FFFFFF", peso="700",
                            halo=False, clase="nb-rotulo-vivienda"))
        R.append(rot_.poner(dims, [Candidato(hx, hy + tam * 0.75), Candidato(hx, hy + tam * 1.6)], max(9.0, tam - 3),
                            "#FFFFFF", halo=False, clase="nb-rotulo-vivienda"))
    R.append(rot_.poner(f"calle · {anc}", [Candidato((ax + bx) / 2 + ux * p * L, (ay + by) / 2 + uy * p * L, rc)
                                           for p in (0, -0.22, 0.22, -0.35, 0.35)], 15, None, peso="700", halo=False,
                        clase="nb-rotulo-calle"))
    # franja de distancia a los vecinos
    if not esc.franja.is_empty:
        pols = sorted((p for p in partes(esc.franja) if isinstance(p, Polygon)), key=lambda p: -p.area)
        cands = []
        for pol in pols[:3]:
            pts = list(pol.exterior.coords)
            p0, p1 = max(zip(pts, pts[1:]), key=lambda s: math.dist(s[0], s[1]))
            (qa, qb), (qc, qd) = tr.p(*p0), tr.p(*p1)
            ll = math.hypot(qc - qa, qd - qb) or 1
            grosor = (pol.area / max(math.dist(p0, p1), 1e-6)) * k
            tam = max(8.0, min(13.0, grosor * 0.55))
            px = tr.g(pol)
            pasos = (0, -0.15, 0.15, -0.3, 0.3, -0.4, 0.4)
            for tt in (tam, min(tam, 9.5)):
                for c in _candidatos_sobre(px, angulo_legible(qc - qa, qd - qb), ((qc - qa) / ll, (qd - qb) / ll), pasos):
                    cands.append(Candidato(c.x, c.y, c.rot, tt))
        R.append(rot_.poner(ROTULO_FRANJA, cands, 12, None, peso="600", clase="nb-rotulo-franja"))
    # lados del lote
    R.append('<g class="nb-cotas-lado">')
    for c in esc.cotas:
        if c.tipo != "lado":
            continue
        (pax, pay), (pbx, pby) = tr.p(*c.p0), tr.p(*c.p1)
        dx, dy = pbx - pax, pby - pay
        lg = math.hypot(dx, dy) or 1
        nxx, nyy = -dy / lg, dx / lg  # normal exterior en pantalla (lote antihorario, y invertida)
        rr = angulo_legible(dx, dy)
        cands = [Candidato(pax + dx * s + nxx * o, pay + dy * s + nyy * o, rr) for o in (15, 27) for s in (0.5, 0.3, 0.7)]
        R.append(rot_.poner(c.texto, cands, 13, None, clase="nb-cota-lado"))
    R.append("</g>")
    # fallas y lo que queda por confirmar
    for lista, col, pre in ((esc.fallas, ROJO, "no cumple"), (esc.dudas, CONFIRMAR, "por confirmar")):
        for cid, g in lista:
            tit = next((c["titulo"] for c in esc.chequeos if c["id"] == cid), cid)
            rotulo = f"{pre}: {tit.split(' (')[0].lower()}"
            gp = tr.g(g)
            rp = gp.representative_point()
            cx_, cy_ = gp.centroid.x, gp.centroid.y
            cands = [Candidato(rp.x, rp.y), Candidato(cx_, cy_), Candidato(rp.x, rp.y + 16), Candidato(rp.x, rp.y - 16)]
            gx0, gy0, gx1, gy1 = gp.bounds
            for dy_ in (-26, 26, -44, 44):  # afuera, con línea guía
                cands.append(Candidato(cx_, (gy0 if dy_ < 0 else gy1) + dy_, guia=(cx_, cy_)))
            R.append(rot_.poner(rotulo, cands, 12, col, peso="700", clase="nb-rotulo-falla"))
    # muros adosados
    for muro in esc.adosamientos:
        (pax, pay), (pbx, pby) = tr.p(*muro.coords[0]), tr.p(*muro.coords[-1])
        dx, dy = pbx - pax, pby - pay
        lg = math.hypot(dx, dy) or 1
        mx, my = (pax + pbx) / 2, (pay + pby) / 2
        sg = 1 if math.dist((mx + dy / lg, my - dx / lg), (hx, hy)) > math.dist((mx - dy / lg, my + dx / lg), (hx, hy)) else -1
        cands = [Candidato(mx + sg * dy / lg * o + dx * s, my - sg * dx / lg * o + dy * s, angulo_legible(dx, dy))
                 for o in (14, 30, 46) for s in (0, -0.25, 0.25)]
        R.append(rot_.poner("muro adosado", cands, 11, None, peso="700", clase="nb-rotulo-adosado"))
    # nombres de las calles del entorno: lo último, solo donde no tapan nada
    if calles_ctx:
        R.extend(_rotular_calles_ctx(calles_ctx, tr, esc, rot_))

    out += capas["fondo"] + capas["dibujo"] + capas["cotas"] + capas["rotulos"]
    if rot_.omitidos:
        out.append(f'<desc class="nb-omitidos">Rótulos que no cupieron sin montarse: {t("; ".join(rot_.omitidos))}</desc>')
    out.append("</g>")
    return out


# --------------------------------------------------------------------------- cortes


def _corte_svg(c: Corte, x0: float, y0: float, w: float, h: float) -> list[str]:
    s0, s1, zmax = c.extension
    pad_l, pad_r, pad_t, pad_b = 46, 16, 40, 40
    k = min((w - pad_l - pad_r) / max(s1 - s0, 1e-6), (h - pad_t - pad_b) / max(zmax, 1e-6))
    ox = x0 + pad_l - s0 * k
    oy = y0 + h - pad_b
    rot_ = Rotulos(limite=box(x0 + 2, y0 + 2, x0 + w - 2, y0 + h - 2))

    def P(s: float, z: float) -> tuple[float, float]:
        return ox + s * k, oy - z * k

    out = [f'<g id="corte-{c.nombre}" class="nb-corte">',
           f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" class="nb-panel" rx="10"/>',
           texto(x0 + 14, y0 + 18, c.titulo, 14, None, ancla="start", peso="700", halo=False)]
    rot_.ocupar(caja_texto(x0 + 14, y0 + 18, c.titulo, 14, "start", "700"))
    rotulos: list[str] = []
    pa, pb = P(s0, 0), P(s1, 0)
    if c.calle:
        ca, cb = P(c.calle[0], 0), P(c.calle[1], 0)
        out.append(f'<rect x="{f(ca[0])}" y="{f(ca[1])}" width="{f(cb[0] - ca[0])}" height="8" fill="{CALLE}"/>')
    la, lb = P(c.suelo[0], 0), P(c.suelo[1], 0)
    out.append(f'<rect x="{f(la[0])}" y="{f(la[1])}" width="{f(lb[0] - la[0])}" height="8" fill="{MORTERO}" class="nb-ln" stroke-width="0.8"/>')
    out.append(f'<line x1="{f(pa[0])}" y1="{f(pa[1])}" x2="{f(pb[0])}" y2="{f(pb[1])}" class="nb-ln" stroke-width="2"/>')
    for txt_, x_, anc_ in ((c.izquierda, pa[0] + 2, "start"), (c.derecha, pb[0] - 2, "end")):
        out.append(texto(x_, pa[1] + 22, txt_, 12, None, ancla=anc_, peso="600", halo=False))
        rot_.ocupar(caja_texto(x_, pa[1] + 22, txt_, 12, anc_, "600"))
    for s in c.suelo:
        p, q = P(s, 0), P(s, zmax * 0.9)
        out.append(f'<line x1="{f(p[0])}" y1="{f(p[1])}" x2="{f(q[0])}" y2="{f(q[1])}" class="nb-ln2" stroke-width="1" stroke-dasharray="2 4"/>')
    for s, txt in c.marcas:
        p, q = P(s, 0), P(s, zmax * 0.55)
        out.append(f'<line x1="{f(p[0])}" y1="{f(p[1])}" x2="{f(q[0])}" y2="{f(q[1])}" stroke="{ALERTA}" stroke-width="1.5" '
                   f'stroke-dasharray="4 3"><title>{t(txt)}</title></line>')
    if c.edificio and c.altura is not None:
        p, q = P(c.edificio[0], c.altura), P(c.edificio[1], 0)
        color = PLANO if c.ok else TERRACOTA
        out.append(f'<rect class="nb-corte-edificio nb-ln" x="{f(p[0])}" y="{f(p[1])}" width="{f(q[0] - p[0])}" height="{f(q[1] - p[1])}" '
                   f'fill="{color}" fill-opacity="0.85" stroke-width="1.5"><title>Vivienda: {t(num_es(c.altura, 2))} m de alto</title></rect>')
        rot_.ocupar(box(p[0], p[1], q[0], q[1]).buffer(-2))
        rotulos.append(rot_.poner(f"{num_es(c.altura, 2)} m", [Candidato((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)], 13,
                                  "#FFFFFF", peso="700", halo=False, obligatorio=True))
    for g in c.fallas:
        pts = [P(x, y) for x, y in list(g.exterior.coords)[:-1]]
        out.append('<path class="nb-falla" d="M' + " L".join(f"{f(x)},{f(y)}" for x, y in pts) +
                   f' Z" fill="url(#nb-rayado-falla)" stroke="{ROJO}" stroke-width="1.5"/>')
    for g in c.dudas:
        pts = [P(x, y) for x, y in list(g.exterior.coords)[:-1]]
        out.append('<path class="nb-por-confirmar" d="M' + " L".join(f"{f(x)},{f(y)}" for x, y in pts) +
                   f' Z" fill="url(#nb-rayado-confirmar)" stroke="{CONFIRMAR}" stroke-width="1.5">'
                   '<title>Pasa la rasante; el art. 6.2.9 no la menciona: por confirmar con la DOM</title></path>')
    if c.altura_max is not None:
        p, q = P(c.suelo[0], c.altura_max), P(c.suelo[1], c.altura_max)
        out.append('<g class="nb-altura-maxima"><title>Altura máxima del plan regulador</title>'
                   f'<line x1="{f(p[0])}" y1="{f(p[1])}" x2="{f(q[0])}" y2="{f(q[1])}" class="nb-ln" stroke-width="1.5" stroke-dasharray="8 5"/></g>')
        lbl = f"altura máxima {num_es(c.altura_max, 2)} m"
        mid = (p[0] + q[0]) / 2
        xs_ = (mid, p[0] + 0.3 * (q[0] - p[0]), p[0] + 0.7 * (q[0] - p[0]))
        rotulos.append(rot_.poner(lbl, [Candidato(x_, p[1] - 9) for x_ in xs_] + [Candidato(x_, p[1] + 10) for x_ in xs_],
                                  12, None))
    for r in c.rasantes:
        tg = math.tan(math.radians(min(r.grados, 89.9)))
        # el tramo visible de la rasante: recortado al panel (nace fuera si nace en el eje de una calle lateral)
        tramo = LineString([(r.s0, 0.0), (r.s0 + r.sentido * zmax / tg, zmax)]).intersection(box(s0, 0.0, s1, zmax))
        if tramo.is_empty or not isinstance(tramo, LineString) or tramo.length < 1e-6:
            continue
        (sa, za), (sb, zb) = sorted(tramo.coords, key=lambda c_: c_[1])[0], sorted(tramo.coords, key=lambda c_: c_[1])[-1]
        p, q = P(sa, za), P(sb, zb)
        col = CONFIRMAR if c.rasante_por_confirmar else TERRACOTA
        out.append(f'<g class="nb-rasante"><title>{t(r.etiqueta)}</title>'
                   f'<line x1="{f(p[0])}" y1="{f(p[1])}" x2="{f(q[0])}" y2="{f(q[1])}" stroke="{col}" stroke-width="2" stroke-dasharray="7 4"/></g>')
        lbl = f"rasante {num_es(r.grados, 1)}°" + (" (por confirmar)" if c.rasante_por_confirmar else "")
        dirx = -r.sentido
        mitad = 0.62 * 12 * len(lbl) / 2 + 6
        cands = [Candidato(q[0] + dirx * mitad, q[1] + dy) for dy in (12, 26, -10, 40, 54)]
        rotulos.append(rot_.poner(lbl, cands, 12, col, peso="700"))
    out.extend(rotulos)
    out.append("</g>")
    return out


# --------------------------------------------------------------------------- listas


def _lista_chequeos(esc: Escena, x0: float, y0: float, w: float) -> tuple[list[str], float]:
    out = ['<g id="chequeos" class="nb-chequeos">']
    y = y0
    chars = int((w - 60) / 7.4)
    plan = "Plan regulador y OGUC" if esc.regimen == "general" else "Normas que rigen (art. 6.2.9 y OGUC)"
    condiciones = [{**c, "titulo": TITULO_CONDICION.get(c["id"], c["id"].replace("_", " ").capitalize()),
                    "grupo": "condiciones", "id": f"condicion-{c['id']}"} for c in esc.condiciones]
    grupos = [("plan_regulador", plan, esc.chequeos), ("aprobacion_vit", "Aprobación de la VIT", esc.chequeos)]
    if condiciones:
        grupos.append(("condiciones", "Condiciones del art. 6.2.9 (densificación predial)", condiciones))
    for grupo, titulo, lista in grupos:
        out.append(texto(x0, y, titulo, 17, None, ancla="start", peso="700", familia=MONO, halo=False))
        y += 26
        for c in [c for c in lista if c["grupo"] == grupo]:
            sim, col = ICONO[c["estado"]]
            fuente = c.get("fuente") or {}
            tip = f"{ESTADO_TXT[c['estado']]} · fuente: {fuente.get('texto') or 'sin fuente'}"
            url = f" · {fuente['url']}" if fuente.get("url") else ""
            out.append(f'<g id="chequeo-{c["id"]}" class="nb-chequeo nb-estado-{c["estado"]}" data-estado="{c["estado"]}" '
                       f'data-chequeo="{c["id"]}"><title>{t(tip + url)}</title>')
            out.append(f'<circle cx="{f(x0 + 10)}" cy="{f(y)}" r="10" fill="{col}"/>')
            out.append(texto(x0 + 10, y + 1, sim, 13, "#FFFFFF", peso="700", halo=False))
            tit = c["titulo"] + ":"
            for i, ln in enumerate(envolver(f"{tit} {c['frase']}", chars)):
                if i == 0 and ln.startswith(tit):
                    out.append(f'<text x="{f(x0 + 30)}" y="{f(y)}" font-family={a(SANS)} font-size="14" class="nb-tx" '
                               f'dominant-baseline="middle"><tspan font-weight="700">{t(tit)}</tspan>{t(ln[len(tit):])}</text>')
                else:
                    out.append(texto(x0 + 30, y, ln, 14, None, ancla="start", halo=False))
                y += 19
            if fuente.get("texto"):
                for ln in envolver(f"Fuente: {fuente['texto']}", chars + 12):
                    out.append(texto(x0 + 30, y - 2, ln, 11, None, ancla="start", halo=False, clase="nb-fuente", secundario=True))
                    y += 14
            y += 8
            out.append("</g>")
        y += 10
    no_aplican = (esc.resultado.get("no_aplican") or []) if esc.regimen == "art_6_2_9" else []
    if no_aplican:
        nombres = ", ".join(n.get("titulo") or n.get("norma") or str(n) for n in no_aplican)
        for ln in envolver(f"No se aplican con el art. 6.2.9: {nombres}.", chars + 4):
            out.append(texto(x0, y, ln, 13, None, ancla="start", halo=False, clase="nb-no-aplican", secundario=True))
            y += 18
        y += 8
    out.append("</g>")
    return out, y


def _fichas(esc: Escena, x0: float, y0: float, w: float) -> tuple[list[str], float]:
    fichas = esc.resultado.get("fichas") or []
    if not fichas:
        return [], y0
    out = ['<g id="complementos" class="nb-complementos">',
           texto(x0, y0, "Lo que este lote le agrega a la VIT", 17, None, ancla="start", peso="700", familia=MONO, halo=False)]
    y = y0 + 26
    etiqueta = esc.resultado.get("etiqueta_precios")
    hay_costo = False
    for fi in fichas:
        if fi.get("costo_minimo_uf") is not None:
            costo = f"desde {num_es(fi['costo_minimo_uf'], 1)} UF"
            hay_costo = True
        elif fi.get("gatillo") == "revision_obligatoria":
            costo = "hay que revisarlo con un especialista"
        elif fi.get("gatillo") == "opcional":
            costo = "opcional"
        else:
            costo = "sin costo completo todavía"
        alts = ", ".join((x["titulo"] or x["id"]) + (" (más verde)" if x.get("mas_verde") else "") for x in fi["alternativas"]) or "sin alternativas cargadas"
        for i, ln in enumerate(envolver(f"{fi['titulo']} — {costo}. Alternativas: {alts}.", int((w - 30) / 7.4))):
            out.append(texto(x0 + 12, y, ln, 14, None, ancla="start", peso="700" if i == 0 else "normal", halo=False))
            y += 19
        y += 4
    total = esc.resultado.get("costo_complementos_uf")
    txt = "Costo total de complementos: " + ("sin costo completo para todas las fichas todavía" if total is None else f"{num_es(total, 1)} UF")
    if total is not None and total > 0:
        hay_costo = True
    out.append(texto(x0 + 12, y, txt, 14, TERRACOTA, ancla="start", peso="700", halo=False))
    y += 20
    if hay_costo and etiqueta:
        out.append(f'<g class="nb-etiqueta-precios"><rect x="{f(x0 + 12)}" y="{f(y - 10)}" width="{f(ancho_etq := 7.4 * len(etiqueta) + 22)}" '
                   f'height="22" rx="11" fill="{ALERTA}"/>'
                   + texto(x0 + 12 + ancho_etq / 2, y + 1, etiqueta.upper(), 12, GRAFITO, peso="800", halo=False) + "</g>")
        y += 24
    estimadas = esc.resultado.get("cantidades_estimadas") or []
    if hay_costo and estimadas:
        for ln in envolver("Incluye cantidades estimadas con supuestos simples (ver cada partida): " + ", ".join(estimadas) + ".",
                           int((w - 30) / 6.6)):
            out.append(texto(x0 + 12, y, ln, 12, None, ancla="start", halo=False, secundario=True))
            y += 16
    out.append("</g>")
    return out, y + 18


# --------------------------------------------------------------------------- documento


def dibujar_svg(ev: Evaluacion | Escena, vista: str = "planta", contexto: bool = True) -> str:
    """SVG completo como texto (no escribe archivos). `vista`: «planta» (por omisión) o «isometrica».
    Con una evaluación «ambos», pasa `ev.general` o `ev.art_6_2_9`: cada régimen tiene su propio plano.
    `contexto=False` dibuja sin el entorno de OpenStreetMap (calles y edificios vecinos); es solo visual."""
    if vista not in VISTAS:
        raise ValueError(f"Vista desconocida «{vista}»: use {' o '.join(VISTAS)}.")
    if vista == "isometrica":
        from .isometrico import dibujar_isometrico

        return dibujar_isometrico(ev, getattr(ev, "normativa", None), contexto=contexto)
    esc = ev if isinstance(ev, Escena) else construir(ev, contexto=contexto)
    if isinstance(ev, Escena) and not contexto:
        import dataclasses

        esc = dataclasses.replace(esc, contexto=None)
    cuerpo: list[str] = []
    vtxt = VEREDICTO_TXT[esc.veredicto]
    bw = 30 + 11 * len(vtxt)
    disponible = ANCHO - 28 - bw - 24 - 28
    tam = max(14.0, min(22.0, disponible / (0.62 * max(len(esc.titulo), 1))))
    titulo = esc.titulo
    if 0.62 * tam * len(titulo) > disponible:
        titulo = titulo[: int(disponible / (0.62 * tam)) - 1] + "…"
    cuerpo.append(f'<g id="titulo"><title>{t(esc.titulo)}</title>'
                  + texto(28, 34, titulo, tam, None, ancla="start", peso="800", familia=MONO, halo=False) + "</g>")
    cuerpo.append(texto(28, 60, esc.subtitulo, 14, None, ancla="start", halo=False, secundario=True))
    rw = 24 + 7.6 * len(esc.regimen_txt)
    rcol = PLANO if esc.regimen == "general" else CONFIRMAR
    cuerpo.append(f'<g id="regimen" class="nb-regimen nb-regimen-{esc.regimen}" data-regimen="{esc.regimen}">'
                  f'<title>Régimen normativo con que se revisó el lote</title>'
                  f'<rect x="28" y="74" width="{f(rw)}" height="24" rx="12" fill="none" stroke="{rcol}" stroke-width="1.5"/>'
                  + texto(28 + rw / 2, 86.5, esc.regimen_txt, 12.5, rcol, peso="700", halo=False) + "</g>")
    tamb = _tambien_txt(esc)
    if tamb:  # lo que el veredicto no muestra (bajo el 6.2.9 el «por confirmar» tapa complementos y datos)
        disp = ANCHO - 28 - bw - 24 - (28 + rw + 14)
        if 0.56 * 12.5 * len(tamb) > disp:
            tamb = tamb[: int(disp / (0.56 * 12.5)) - 1] + "…"
        cuerpo.append(f'<g id="tambien" class="nb-tambien"><title>{t(_tambien_txt(esc))}</title>'
                      + texto(28 + rw + 14, 86.5, tamb, 12.5, None, ancla="start", peso="700", halo=False) + "</g>")
    vcol = COLOR_VEREDICTO[esc.veredicto]
    cuerpo.append(f'<g id="veredicto" class="nb-veredicto nb-veredicto-{esc.veredicto}" data-veredicto="{esc.veredicto}">'
                  f'<rect x="{ANCHO - 28 - bw}" y="20" width="{bw}" height="40" rx="20" fill="{vcol}"/>'
                  + texto(ANCHO - 28 - bw / 2, 41, vtxt, 18, TEXTO_VEREDICTO[esc.veredicto], peso="800", familia=MONO, halo=False)
                  + "</g>")
    cuerpo.extend(_plano(esc, 20, 110, 740, 700))
    yc = 110
    for c in esc.cortes:
        cuerpo.extend(_corte_svg(c, 780, yc, 480, 340))
        yc += 360
    lista, y = _lista_chequeos(esc, 28, 846, ANCHO - 56)
    cuerpo.extend(lista)
    fich, y = _fichas(esc, 28, y + 6, ANCHO - 56)
    cuerpo.extend(fich)
    no_rev = [x.get("corto") or x["id"] for x in (esc.resultado or {}).get("no_revisado") or []]
    notas = list(esc.notas) + ([f"No revisado (queda para el proyecto y la DOM): {', '.join(no_rev)}."] if no_rev else [])
    for n in notas:
        for ln in envolver(n, 170):
            cuerpo.append(texto(28, y, ln, 12, None, ancla="start", halo=False, clase="nb-nota", secundario=True))
            y += 16
    alto = int(y + 24)
    # sin width/height: escala con su contenedor; sin rectángulo de fondo: lienzo transparente
    cabeza = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {ANCHO} {alto}" preserveAspectRatio="xMidYMin meet" '
              f'role="img" aria-label={a(esc.titulo + " — " + vtxt)} class="nb-svg nb-vit-en-el-lote" '
              f'data-veredicto="{esc.veredicto}" data-regimen="{esc.regimen}" data-vista="planta">')
    return "\n".join([cabeza, f"<title>{t(esc.titulo)} — {t(vtxt)}</title>", estilo(), _defs(), *cuerpo, "</svg>"]) + "\n"


FICHA_TXT = {"termico": "paquete térmico", "fundacion": "refuerzo de fundación", "sanitario": "solución sanitaria"}


def _tambien_txt(esc: Escena) -> str:
    """«También: necesita paquete térmico · faltan datos de zona térmica», o vacío si el veredicto ya lo dice."""
    tb = (esc.resultado or {}).get("tambien") or {}
    partes = []
    comp = [FICHA_TXT.get(x, x) for x in tb.get("complementos") or []]
    if comp and esc.veredicto != "cabe_con_complementos":
        partes.append("necesita " + ", ".join(comp))
    faltan = [x.replace("_", " ") for x in tb.get("faltan_datos") or []]
    if faltan and esc.veredicto != "faltan_datos":
        partes.append("faltan datos de " + ", ".join(faltan))
    return ("También: " + " · ".join(partes)) if partes else ""


def guardar_svg(ev: Evaluacion | Escena, ruta: str | Path, vista: str = "planta", contexto: bool = True) -> Path:
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(dibujar_svg(ev, vista, contexto=contexto), encoding="utf-8")
    return ruta
