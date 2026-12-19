"""SVG para quien no usa CAD: planta del lote, cortes con rasantes y la lista de chequeos en palabras.

Escrito a mano (plantillas de texto) para controlar el estilo. Autocontenido: sin fuentes externas
(usa listas de respaldo), norte arriba, ids y clases para que una página web agregue tooltips.
Para incrustarlo en la web: el <svg> raíz lleva solo `viewBox` (sin ancho ni alto en píxeles, así
escala con su contenedor) y el lienzo es transparente (sin fondo de página); los paneles tienen
borde pero no relleno. `dibujar_svg(ev)` devuelve el texto; `guardar_svg(ev, ruta)` lo escribe.
"""

from __future__ import annotations

import math
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

from shapely.geometry import LineString, Polygon
from shapely.geometry.base import BaseGeometry

from .escena import VEREDICTO_TXT, Corte, Escena, construir
from .formato import num_es
from .geometria import partes
from .motor import Evaluacion

TERRACOTA, GRAFITO, MORTERO, ALERTA, PLANO = "#C4502F", "#1E2227", "#F4EFE8", "#F2B134", "#2F6FDE"
ROJO, GRIS, CALLE, VERDE = "#D62828", "#8A8F98", "#D9D4CC", "#2E8B57"
SANS = "Inter, 'Helvetica Neue', Helvetica, Arial, sans-serif"
MONO = "'JetBrains Mono', Menlo, Consolas, 'DejaVu Sans Mono', monospace"
ANCHO = 1280

CONFIRMAR = "#8A6D1E"  # ámbar oscuro: «por confirmar» (legible sobre blanco)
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
PANEL = 'fill="none" stroke="#E4DED5" stroke-width="1.5" rx="10"'
DEF_CLAVES = {
    "antejardin": ("antejardin",), "distanciamiento": ("distanciamiento",), "rasante": ("rasante",),
    "cos": ("ocupacion",), "cc": ("constructibilidad",), "adosamiento": ("adosamiento",),
}


def _t(s: object) -> str:
    return escape(str(s))


def _a(s: object) -> str:
    return quoteattr(str(s))


def _f(x: float) -> str:
    return f"{x:.2f}".rstrip("0").rstrip(".") if abs(x) < 1e7 else "0"


def _definicion(esc: Escena, clave: str) -> str | None:
    for k, txt in esc.definiciones.items():
        if any(w in k for w in DEF_CLAVES.get(clave, (clave,))):
            return txt
    return None


def envolver(texto: str, max_chars: int) -> list[str]:
    lineas, actual = [], ""
    for palabra in texto.split():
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

    def ruta(self, g: BaseGeometry) -> str:
        d = []
        for pol in partes(g):
            if isinstance(pol, Polygon):
                for anillo in [pol.exterior, *pol.interiors]:
                    pts = [self.p(x, y) for x, y in list(anillo.coords)[:-1]]
                    d.append("M" + " L".join(f"{_f(a)},{_f(b)}" for a, b in pts) + " Z")
            elif isinstance(pol, LineString):
                pts = [self.p(x, y) for x, y in pol.coords]
                d.append("M" + " L".join(f"{_f(a)},{_f(b)}" for a, b in pts))
        return " ".join(d)


def _angulo_legible(dx: float, dy: float) -> float:
    """Ángulo SVG (grados) para un texto a lo largo de (dx, dy) en pantalla, sin quedar al revés."""
    a = math.degrees(math.atan2(dy, dx))
    if a > 90:
        a -= 180
    elif a <= -90:
        a += 180
    return a


def _texto(x, y, s, size=13, color=GRAFITO, ancla="middle", peso="normal", rot=0.0, familia=SANS, halo=True, clase=None):
    tr = f' transform="rotate({_f(rot)} {_f(x)} {_f(y)})"' if rot else ""
    h = ' stroke="#FFFFFF" stroke-width="3.5" stroke-linejoin="round" paint-order="stroke"' if halo else ""
    c = f' class="{clase}"' if clase else ""
    return (f'<text x="{_f(x)}" y="{_f(y)}" font-family={_a(familia)} font-size="{_f(size)}" fill="{color}" '
            f'text-anchor="{ancla}" dominant-baseline="middle" font-weight="{peso}"{h}{tr}{c}>{_t(s)}</text>')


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


def _plano(esc: Escena, x0: float, y0: float, w: float, h: float) -> list[str]:
    out: list[str] = []
    todo = esc.lote.union(esc.calle)
    minx, miny, maxx, maxy = todo.bounds
    m = 0.08 * max(maxx - minx, maxy - miny) + 1.5
    tr = _Plano((minx - m, miny - m, maxx + m, maxy + m), x0, y0, w, h - 40)
    k = tr.k
    out.append('<g id="planta" class="nb-planta">')
    out.append(f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" {PANEL}/>')

    # calle y eje
    anc = "ancho sin dato" if esc.ancho_calle is None else f"{num_es(esc.ancho_calle, 1)} m"
    out.append(f'<g id="calle" class="nb-calle"><title>Calle ({anc}). La rasante del frente se mide desde su eje.</title>')
    out.append(f'<path d="{tr.ruta(esc.calle)}" fill="{CALLE}" stroke="none"/>')
    out.append(f'<path d="{tr.ruta(esc.eje_calle)}" fill="none" stroke="#FFFFFF" stroke-width="2" stroke-dasharray="10 8"/>')
    (ax, ay), (bx, by) = [tr.p(*c) for c in esc.eje_calle.coords]
    out.append(_texto((ax + bx) / 2, (ay + by) / 2, f"calle · {anc}", 15, GRAFITO, peso="700",
                      rot=_angulo_legible(bx - ax, by - ay), halo=False))
    out.append("</g>")

    # lote
    out.append(f'<g id="lote" class="nb-lote"><title>Lote: {_t(num_es(esc.lote.area, 1))} m²</title>')
    out.append(f'<path d="{tr.ruta(esc.lote)}" fill="{MORTERO}" stroke="none"/></g>')

    # franja de distanciamiento
    if not esc.franja.is_empty:
        d = _definicion(esc, "distanciamiento") or "Distancia mínima entre la casa y el deslinde con el vecino."
        out.append(f'<g id="distanciamiento" class="nb-distanciamiento" data-def={_a(d)}><title>{_t(d)}</title>')
        out.append(f'<path d="{tr.ruta(esc.franja)}" fill="{ALERTA}" fill-opacity="0.30" stroke="none"/>')
        out.extend(_rotulo_franja(esc, tr, "distancia a los vecinos"))
        out.append("</g>")

    # antejardín
    if not esc.antejardin.is_empty:
        d = _definicion(esc, "antejardin") or "Franja entre la calle y la línea donde puede empezar la construcción."
        out.append(f'<g id="antejardin" class="nb-antejardin" data-def={_a(d)}><title>{_t(d)}</title>')
        out.append(f'<path d="{tr.ruta(esc.antejardin)}" fill="url(#nb-rayado-antejardin)" stroke="{ALERTA}" stroke-width="1"/>')
        (f0x, f0y), (f1x, f1y) = tr.p(*esc.frente[0]), tr.p(*esc.frente[1])
        prof = esc.marco.a_marco(esc.antejardin).bounds[3] * k
        c = esc.antejardin.representative_point()
        px, py = tr.p(c.x, c.y)
        size = max(8.0, min(14.0, prof * 0.55))
        out.append(_texto(px, py, "antejardín: aquí no se construye", size, GRAFITO, peso="600",
                          rot=_angulo_legible(f1x - f0x, f1y - f0y)))
        out.append("</g>")

    # área edificable (contorno)
    if not esc.edificable.is_empty:
        out.append('<g id="area-edificable" class="nb-area-edificable"><title>Área donde se puede construir</title>')
        out.append(f'<path d="{tr.ruta(esc.edificable)}" fill="none" stroke="{PLANO}" stroke-width="1.5" stroke-dasharray="6 5"/></g>')

    # borde del lote encima de las franjas
    out.append(f'<path id="lote-borde" d="{tr.ruta(esc.lote)}" fill="none" stroke="{GRAFITO}" stroke-width="2.5" stroke-linejoin="round"/>')

    # huella
    color = PLANO if esc.huella_ok else TERRACOTA
    hc = esc.huella.centroid
    hx, hy = tr.p(hc.x, hc.y)
    hb = esc.marco.a_marco(esc.huella).bounds
    dims = f"{num_es(hb[2] - hb[0], 2)} × {num_es(hb[3] - hb[1], 2)} m"
    estado = "cabe en el lote" if esc.huella_ok else "no cumple: ver lo marcado en rojo"
    out.append(f'<g id="huella" class="nb-huella {"nb-ok" if esc.huella_ok else "nb-no-ok"}"><title>Vivienda ({dims}): {estado}</title>')
    out.append(f'<path d="{tr.ruta(esc.huella)}" fill="{color}" fill-opacity="0.88" stroke="{GRAFITO}" stroke-width="2"/>')
    hw = (hb[2] - hb[0]) * k
    if hw >= 7.0 * len(dims):
        out.append(_texto(hx, hy - 9, "vivienda", 15, "#FFFFFF", peso="700", halo=False))
        out.append(_texto(hx, hy + 10, dims, 12, "#FFFFFF", halo=False))
    elif hw >= 50:
        out.append(_texto(hx, hy, "vivienda", max(8.0, min(13.0, hw / 6)), "#FFFFFF", peso="700", halo=False))
    out.append("</g>")

    # muros adosados al deslinde (solo si el régimen lo permite y la vivienda se pegó al vecino)
    for i, muro in enumerate(esc.adosamientos):
        out.append(f'<g id="adosamiento-{i}" class="nb-adosamiento"><title>Muro adosado al deslinde: '
                   f'{_t(num_es(muro.length, 2))} m, sin ventanas hacia el vecino</title>')
        out.append(f'<path d="{tr.ruta(muro)}" fill="none" stroke="{GRAFITO}" stroke-width="7" stroke-linecap="butt"/>')
        (ax, ay), (bx, by) = tr.p(*muro.coords[0]), tr.p(*muro.coords[-1])
        dx, dy = bx - ax, by - ay
        lg = math.hypot(dx, dy) or 1
        mx, my = (ax + bx) / 2, (ay + by) / 2
        # rótulo hacia afuera de la vivienda (del lado del vecino)
        sg = 1 if math.dist((mx + dy / lg, my - dx / lg), (hx, hy)) > math.dist((mx - dy / lg, my + dx / lg), (hx, hy)) else -1
        out.append(_texto(mx + sg * dy / lg * 34, my - sg * dx / lg * 34, "muro adosado", 11, GRAFITO,
                          peso="700", rot=_angulo_legible(dx, dy)))
        out.append("</g>")

    # fallas (rojo) y lo que queda por confirmar (ámbar)
    for lista, clase, patron, col, pre in ((esc.fallas, "nb-falla", "nb-rayado-falla", ROJO, "no cumple"),
                                           (esc.dudas, "nb-por-confirmar", "nb-rayado-confirmar", CONFIRMAR, "por confirmar")):
        for cid, g in lista:
            tit = next((c["titulo"] for c in esc.chequeos if c["id"] == cid), cid)
            out.append(f'<g id="{clase[3:]}-{cid}" class="{clase}" data-chequeo="{cid}"><title>{pre[:1].upper() + pre[1:]}: {_t(tit)}</title>')
            out.append(f'<path d="{tr.ruta(g)}" fill="url(#{patron})" stroke="{col}" stroke-width="2"/>')
            rotulo = f"{pre}: {tit.split(' (')[0].lower()}"
            gx0, gy0, gx1, gy1 = g.bounds
            rp = g.representative_point()
            px, py = tr.p(rp.x, rp.y)
            # solo si cabe y no tapa el rótulo de la vivienda; si no, bastan el rayado, el tooltip y la lista
            if max(gx1 - gx0, gy1 - gy0) * k >= 6.6 * len(rotulo) and math.dist((px, py), (hx, hy)) > 40:
                out.append(_texto(px, py, rotulo, 12, col, peso="700"))
            out.append("</g>")

    # cotas
    out.append('<g id="cotas" class="nb-cotas">')
    for c in esc.cotas:
        (ax, ay), (bx, by) = tr.p(*c.p0), tr.p(*c.p1)
        if c.tipo == "lado":
            dx, dy = bx - ax, by - ay
            lg = math.hypot(dx, dy) or 1
            # normal exterior en pantalla: el lote es antihorario en el mundo y la y se invierte
            nx, ny = -dy / lg, dx / lg
            mx, my = (ax + bx) / 2 + nx * 16, (ay + by) / 2 + ny * 16
            out.append(_texto(mx, my, c.texto, 13, GRAFITO, rot=_angulo_legible(dx, dy), clase="nb-cota-lado"))
        else:
            col = GRIS if c.ok is None else (GRAFITO if c.ok else ROJO)
            exig = "" if c.exigido is None else f" (se exigen {num_es(c.exigido, 2)} m)"
            out.append(f'<g class="nb-cota-retiro" data-lado="{c.lado}"><title>Retiro {c.lado}: {_t(c.texto)}{_t(exig)}</title>')
            out.append(f'<line x1="{_f(ax)}" y1="{_f(ay)}" x2="{_f(bx)}" y2="{_f(by)}" stroke="{col}" stroke-width="1.6" '
                       f'marker-start="url(#nb-flecha)" marker-end="url(#nb-flecha)"/>')
            largo_px = math.hypot(bx - ax, by - ay)
            ancho_txt = 7.8 * len(c.texto) + 10
            if largo_px >= ancho_txt:
                out.append(_texto((ax + bx) / 2, (ay + by) / 2, c.texto, 13, col, peso="700", rot=_angulo_legible(bx - ax, by - ay)))
            else:
                # cota corta: el número va afuera, del lado del deslinde (a), en horizontal
                ux, uy = (ax - bx) / (largo_px or 1), (ay - by) / (largo_px or 1)
                d = ancho_txt / 2 * abs(ux) + 9 * abs(uy) + 6
                out.append(_texto(ax + ux * d, ay + uy * d, c.texto, 13, col, peso="700"))
            out.append("</g>")
    out.append("</g>")

    # norte y escala
    nx0, ny0 = x0 + w - 40, y0 + 46
    out.append('<g id="norte" class="nb-norte"><title>Norte</title>'
               f'<path d="M{_f(nx0)},{_f(ny0 - 24)} L{_f(nx0 + 10)},{_f(ny0 + 6)} L{_f(nx0)},{_f(ny0)} L{_f(nx0 - 10)},{_f(ny0 + 6)} Z" fill="{GRAFITO}"/>'
               + _texto(nx0, ny0 - 34, "N", 15, GRAFITO, peso="700", familia=MONO, halo=False) + "</g>")
    largo = next((L for L in (1, 2, 5, 10, 20, 50, 100, 200) if L * k >= 70), 200)
    sx0, sy0 = x0 + 24, y0 + h - 26
    seg = largo * k / 2
    out.append('<g id="escala" class="nb-escala"><title>Escala gráfica</title>'
               f'<rect x="{_f(sx0)}" y="{_f(sy0)}" width="{_f(seg)}" height="7" fill="{GRAFITO}"/>'
               f'<rect x="{_f(sx0 + seg)}" y="{_f(sy0)}" width="{_f(seg)}" height="7" fill="#FFFFFF" stroke="{GRAFITO}"/>'
               + _texto(sx0, sy0 - 10, "0", 12, GRAFITO, halo=False)
               + _texto(sx0 + 2 * seg, sy0 - 10, f"{largo} m", 12, GRAFITO, halo=False) + "</g>")
    # leyenda
    lx, ly = x0 + 24 + 2 * seg + 50, sy0 + 3
    items = [("url(#nb-rayado-antejardin)", "antejardín"), (ALERTA, "distancia a los vecinos"),
             (color, "vivienda"), ("url(#nb-rayado-falla)", "no cumple")]
    if esc.adosamientos:
        items.append((GRAFITO, "muro adosado"))
    out.append('<g id="leyenda" class="nb-leyenda">')
    for fill, txt in items:
        op = ' fill-opacity="0.3"' if fill == ALERTA else ""
        out.append(f'<rect x="{_f(lx)}" y="{_f(ly - 8)}" width="16" height="16" fill="{fill}"{op} stroke="{GRAFITO}" stroke-width="0.8"/>')
        out.append(_texto(lx + 22, ly, txt, 13, GRAFITO, ancla="start", halo=False))
        lx += 30 + 7.2 * len(txt)
    out.append("</g></g>")
    return out


def _rotulo_franja(esc: Escena, tr: _Plano, texto: str) -> list[str]:
    """Rótulo en la pieza más grande de la franja de distanciamiento, paralelo a su lado más largo."""
    pols = [p for p in partes(esc.franja) if isinstance(p, Polygon)]
    if not pols:
        return []
    mayor = max(pols, key=lambda p: p.area)
    pts = list(mayor.exterior.coords)
    a, b = max(zip(pts, pts[1:]), key=lambda s: math.dist(s[0], s[1]))
    (ax, ay), (bx, by) = tr.p(*a), tr.p(*b)
    rp = mayor.representative_point()
    px, py = tr.p(rp.x, rp.y)
    grosor = (mayor.area / max(math.dist(a, b), 1e-6)) * tr.k
    size = max(8.0, min(14.0, grosor * 0.5))
    return [_texto(px, py, texto, size, GRAFITO, peso="600", rot=_angulo_legible(bx - ax, by - ay))]


def _corte_svg(c: Corte, x0: float, y0: float, w: float, h: float) -> list[str]:
    s0, s1, zmax = c.extension
    pad_l, pad_r, pad_t, pad_b = 46, 16, 34, 40
    k = min((w - pad_l - pad_r) / max(s1 - s0, 1e-6), (h - pad_t - pad_b) / max(zmax, 1e-6))
    ox = x0 + pad_l - s0 * k
    oy = y0 + h - pad_b

    def P(s: float, z: float) -> tuple[float, float]:
        return ox + s * k, oy - z * k

    out = [f'<g id="corte-{c.nombre}" class="nb-corte">',
           f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" {PANEL}/>',
           _texto(x0 + 14, y0 + 18, c.titulo, 14, GRAFITO, ancla="start", peso="700", halo=False)]
    a, b = P(s0, 0), P(s1, 0)
    if c.calle:
        ca, cb = P(c.calle[0], 0), P(c.calle[1], 0)
        out.append(f'<rect x="{_f(ca[0])}" y="{_f(ca[1])}" width="{_f(cb[0] - ca[0])}" height="8" fill="{CALLE}"/>')
    la, lb = P(c.suelo[0], 0), P(c.suelo[1], 0)
    out.append(f'<rect x="{_f(la[0])}" y="{_f(la[1])}" width="{_f(lb[0] - la[0])}" height="8" fill="{MORTERO}" stroke="{GRAFITO}" stroke-width="0.8"/>')
    out.append(f'<line x1="{_f(a[0])}" y1="{_f(a[1])}" x2="{_f(b[0])}" y2="{_f(b[1])}" stroke="{GRAFITO}" stroke-width="2"/>')
    out.append(_texto(a[0] + 2, a[1] + 22, c.izquierda, 12, GRAFITO, ancla="start", peso="600", halo=False))
    out.append(_texto(b[0] - 2, b[1] + 22, c.derecha, 12, GRAFITO, ancla="end", peso="600", halo=False))
    for s in c.suelo:
        p, q = P(s, 0), P(s, zmax * 0.9)
        out.append(f'<line x1="{_f(p[0])}" y1="{_f(p[1])}" x2="{_f(q[0])}" y2="{_f(q[1])}" stroke="{GRIS}" stroke-width="1" stroke-dasharray="2 4"/>')
    for s, txt in c.marcas:
        p, q = P(s, 0), P(s, zmax * 0.55)
        out.append(f'<line x1="{_f(p[0])}" y1="{_f(p[1])}" x2="{_f(q[0])}" y2="{_f(q[1])}" stroke="{ALERTA}" stroke-width="1.5" '
                   f'stroke-dasharray="4 3"><title>{_t(txt)}</title></line>')
    if c.edificio and c.altura is not None:
        p, q = P(c.edificio[0], c.altura), P(c.edificio[1], 0)
        color = PLANO if c.ok else TERRACOTA
        out.append(f'<rect class="nb-corte-edificio" x="{_f(p[0])}" y="{_f(p[1])}" width="{_f(q[0] - p[0])}" height="{_f(q[1] - p[1])}" '
                   f'fill="{color}" fill-opacity="0.85" stroke="{GRAFITO}" stroke-width="1.5"><title>Vivienda: {_t(num_es(c.altura, 2))} m de alto</title></rect>')
        out.append(_texto((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, f"{num_es(c.altura, 2)} m", 13, "#FFFFFF", peso="700", halo=False))
    for g in c.fallas:
        pts = [P(x, y) for x, y in list(g.exterior.coords)[:-1]]
        out.append('<path class="nb-falla" d="M' + " L".join(f"{_f(x)},{_f(y)}" for x, y in pts) +
                   f' Z" fill="url(#nb-rayado-falla)" stroke="{ROJO}" stroke-width="1.5"/>')
    for g in c.dudas:
        pts = [P(x, y) for x, y in list(g.exterior.coords)[:-1]]
        out.append('<path class="nb-por-confirmar" d="M' + " L".join(f"{_f(x)},{_f(y)}" for x, y in pts) +
                   f' Z" fill="url(#nb-rayado-confirmar)" stroke="{CONFIRMAR}" stroke-width="1.5">'
                   '<title>Pasa la rasante; el art. 6.2.9 no la menciona: por confirmar con la DOM</title></path>')
    if c.altura_max is not None:
        p, q = P(c.suelo[0], c.altura_max), P(c.suelo[1], c.altura_max)
        out.append('<g class="nb-altura-maxima"><title>Altura máxima del plan regulador</title>'
                   f'<line x1="{_f(p[0])}" y1="{_f(p[1])}" x2="{_f(q[0])}" y2="{_f(q[1])}" stroke="{GRAFITO}" stroke-width="1.5" stroke-dasharray="8 5"/>'
                   + _texto(p[0] + 4, p[1] - 9, f"altura máxima {num_es(c.altura_max, 2)} m", 12, GRAFITO, ancla="start") + "</g>")
    for r in c.rasantes:
        tg = math.tan(math.radians(min(r.grados, 89.9)))
        s_fin = min(max(r.s0 + r.sentido * zmax / tg, s0), s1)
        z_fin = abs(s_fin - r.s0) * tg
        p, q = P(r.s0, 0), P(s_fin, z_fin)
        col = CONFIRMAR if c.rasante_por_confirmar else TERRACOTA
        rot = f"rasante {num_es(r.grados, 1)}°" + (" (por confirmar)" if c.rasante_por_confirmar else "")
        out.append(f'<g class="nb-rasante"><title>{_t(r.etiqueta)}</title>'
                   f'<line x1="{_f(p[0])}" y1="{_f(p[1])}" x2="{_f(q[0])}" y2="{_f(q[1])}" stroke="{col}" stroke-width="2" stroke-dasharray="7 4"/>'
                   + _texto(q[0] - r.sentido * 4, q[1] + 12, rot, 12, col, peso="700",
                            ancla="end" if r.sentido > 0 else "start") + "</g>")
    out.append("</g>")
    return out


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
        out.append(_texto(x0, y, titulo, 17, GRAFITO, ancla="start", peso="700", familia=MONO, halo=False))
        y += 26
        for c in [c for c in lista if c["grupo"] == grupo]:
            sim, col = ICONO[c["estado"]]
            fuente = c.get("fuente") or {}
            tip = f"{ESTADO_TXT[c['estado']]} · fuente: {fuente.get('texto') or 'sin fuente'}"
            url = f" · {fuente['url']}" if fuente.get("url") else ""
            out.append(f'<g id="chequeo-{c["id"]}" class="nb-chequeo nb-estado-{c["estado"]}" data-estado="{c["estado"]}" '
                       f'data-chequeo="{c["id"]}"><title>{_t(tip + url)}</title>')
            out.append(f'<circle cx="{_f(x0 + 10)}" cy="{_f(y)}" r="10" fill="{col}"/>')
            out.append(_texto(x0 + 10, y + 1, sim, 13, "#FFFFFF", peso="700", halo=False))
            tit = c["titulo"] + ":"
            for i, ln in enumerate(envolver(f"{tit} {c['frase']}", chars)):
                if i == 0 and ln.startswith(tit):
                    out.append(f'<text x="{_f(x0 + 30)}" y="{_f(y)}" font-family={_a(SANS)} font-size="14" fill="{GRAFITO}" '
                               f'dominant-baseline="middle"><tspan font-weight="700">{_t(tit)}</tspan>{_t(ln[len(tit):])}</text>')
                else:
                    out.append(_texto(x0 + 30, y, ln, 14, GRAFITO, ancla="start", halo=False))
                y += 19
            if fuente.get("texto"):
                for ln in envolver(f"Fuente: {fuente['texto']}", chars + 12):
                    out.append(_texto(x0 + 30, y - 2, ln, 11, GRIS, ancla="start", halo=False, clase="nb-fuente"))
                    y += 14
            y += 8
            out.append("</g>")
        y += 10
    no_aplican = (esc.resultado.get("no_aplican") or []) if esc.regimen == "art_6_2_9" else []
    if no_aplican:
        nombres = ", ".join(n.get("titulo") or n.get("norma") or str(n) for n in no_aplican)
        for ln in envolver(f"No se aplican con el art. 6.2.9: {nombres}.", chars + 4):
            out.append(_texto(x0, y, ln, 13, GRIS, ancla="start", halo=False, clase="nb-no-aplican"))
            y += 18
        y += 8
    out.append("</g>")
    return out, y


def _fichas(esc: Escena, x0: float, y0: float, w: float) -> tuple[list[str], float]:
    fichas = esc.resultado.get("fichas") or []
    if not fichas:
        return [], y0
    out = ['<g id="complementos" class="nb-complementos">',
           _texto(x0, y0, "Lo que este lote le agrega a la VIT", 17, GRAFITO, ancla="start", peso="700", familia=MONO, halo=False)]
    y = y0 + 26
    for f in fichas:
        if f.get("costo_minimo_uf") is not None:
            costo = f"desde {num_es(f['costo_minimo_uf'], 1)} UF"
        elif f.get("gatillo") == "revision_obligatoria":
            costo = "hay que revisarlo con un especialista"
        else:
            costo = "sin precio histórico todavía"
        alts = ", ".join((a["titulo"] or a["id"]) + (" (más verde)" if a.get("mas_verde") else "") for a in f["alternativas"]) or "sin alternativas cargadas"
        for i, ln in enumerate(envolver(f"{f['titulo']} — {costo}. Alternativas: {alts}.", int((w - 30) / 7.4))):
            out.append(_texto(x0 + 12, y, ln, 14, GRAFITO, ancla="start", peso="700" if i == 0 else "normal", halo=False))
            y += 19
        y += 4
    total = esc.resultado.get("costo_complementos_uf")
    txt = "Costo total de complementos: " + ("sin precio para todas las fichas todavía" if total is None else f"{num_es(total, 1)} UF")
    out.append(_texto(x0 + 12, y, txt, 14, TERRACOTA, ancla="start", peso="700", halo=False))
    out.append("</g>")
    return out, y + 24


def dibujar_svg(ev: Evaluacion | Escena) -> str:
    """SVG completo como texto (no escribe archivos). Con una evaluación «ambos», pasa
    `ev.general` o `ev.art_6_2_9`: cada régimen tiene su propio plano."""
    esc = ev if isinstance(ev, Escena) else construir(ev)
    cuerpo: list[str] = []
    vtxt = VEREDICTO_TXT[esc.veredicto]
    bw = 30 + 11 * len(vtxt)
    disponible = ANCHO - 28 - bw - 24 - 28
    tam = max(14.0, min(22.0, disponible / (0.62 * max(len(esc.titulo), 1))))
    titulo = esc.titulo
    if 0.62 * tam * len(titulo) > disponible:
        titulo = titulo[: int(disponible / (0.62 * tam)) - 1] + "…"
    cuerpo.append(f'<g id="titulo"><title>{_t(esc.titulo)}</title>'
                  + _texto(28, 34, titulo, tam, GRAFITO, ancla="start", peso="800", familia=MONO, halo=False) + "</g>")
    cuerpo.append(_texto(28, 60, esc.subtitulo, 14, GRIS, ancla="start", halo=False))
    rw = 24 + 7.6 * len(esc.regimen_txt)
    cuerpo.append(f'<g id="regimen" class="nb-regimen nb-regimen-{esc.regimen}" data-regimen="{esc.regimen}">'
                  f'<title>Régimen normativo con que se revisó el lote</title>'
                  f'<rect x="28" y="74" width="{_f(rw)}" height="24" rx="12" fill="none" stroke="{PLANO if esc.regimen == "general" else CONFIRMAR}" stroke-width="1.5"/>'
                  + _texto(28 + rw / 2, 86.5, esc.regimen_txt, 12.5, PLANO if esc.regimen == "general" else CONFIRMAR,
                           peso="700", halo=False) + "</g>")
    vcol = COLOR_VEREDICTO[esc.veredicto]
    cuerpo.append(f'<g id="veredicto" class="nb-veredicto nb-veredicto-{esc.veredicto}" data-veredicto="{esc.veredicto}">'
                  f'<rect x="{ANCHO - 28 - bw}" y="20" width="{bw}" height="40" rx="20" fill="{vcol}"/>'
                  + _texto(ANCHO - 28 - bw / 2, 41, vtxt, 18, TEXTO_VEREDICTO[esc.veredicto],
                           peso="800", familia=MONO, halo=False) + "</g>")
    cuerpo.extend(_plano(esc, 20, 110, 740, 700))
    yc = 110
    for c in esc.cortes:
        cuerpo.extend(_corte_svg(c, 780, yc, 480, 340))
        yc += 360
    lista, y = _lista_chequeos(esc, 28, 846, ANCHO - 56)
    cuerpo.extend(lista)
    fich, y = _fichas(esc, 28, y + 6, ANCHO - 56)
    cuerpo.extend(fich)
    for n in esc.notas:
        for ln in envolver(n, 170):
            cuerpo.append(_texto(28, y, ln, 12, GRIS, ancla="start", halo=False, clase="nb-nota"))
            y += 16
    alto = int(y + 24)
    # sin width/height: escala con su contenedor; sin rectángulo de fondo: lienzo transparente
    cabeza = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {ANCHO} {alto}" preserveAspectRatio="xMidYMin meet" '
              f'role="img" aria-label={_a(esc.titulo + " — " + vtxt)} class="nb-vit-en-el-lote" '
              f'data-veredicto="{esc.veredicto}" data-regimen="{esc.regimen}">')
    return "\n".join([cabeza, f"<title>{_t(esc.titulo)} — {_t(vtxt)}</title>", _defs(), *cuerpo, "</svg>"]) + "\n"


def guardar_svg(ev: Evaluacion | Escena, ruta: str | Path) -> Path:
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(dibujar_svg(ev), encoding="utf-8")
    return ruta
