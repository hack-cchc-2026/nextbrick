"""La hoja de detalles de Cady dentro del DXF del proyecto, y las mejoras óptimas sobre la planta y el 3D.

Lo que agrega al dibujo de `dxf3d.documento`:

  NBDET-*        la hoja «un detalle, sus alternativas», a la derecha de la planta: una fila por detalle (D1 muro y
                 canto de losa, D2 hormigón, D3 ventanas, D4 cubierta) y, en cada fila, el detalle actual y sus
                 alternativas, cada una con su corte dibujado, lo que gana, lo que cuesta y su fuente. Se ve en 2D.
  NBOPT-ECO-*    las mejores mejoras «más ecológicas»: -2D (el marco sobre la alternativa elegida y la línea de la
  NBOPT-UF-*     aislación en la planta), -3D (la piel de aislación, las bandas en los cantos, la cubierta y las
                 ventanas sobre el edificio) y -TXT (la lista, que NBOPTIMAL también escribe en la línea de
                 comandos). -UF es lo mismo para «más económicas». Apagadas al abrir: las prende NBOPTIMAL.
  NB2D-RELLENO   los muros de la planta rellenos (la versión visual de la planta): la prende NBAESTHETIC.

Vistas guardadas (comando VIEW de AutoCAD; nextbrick.lsp las usa para encuadrar): NB-2D (planta y primera fila de
detalles), NB-PLANTA, NB-DETALLES (la hoja entera) y NB-D1, NB-D2… (una por detalle).

Los cortes se dibujan a 6 veces el tamaño de la planta (el dibujo está en metros): el rótulo lo dice.
"""

from __future__ import annotations

import textwrap
from typing import Any

from shapely.geometry import Polygon
from shapely.ops import unary_union

from .detalles import texto_exigencia

PREFIJO_DET = "NBDET-"
PREFIJO_OPT = "NBOPT-"
CAPA_RELLENO = "NB2D-RELLENO"
ENFOQUE_CAPA = {"ecologica": "ECO", "economica": "UF"}
ENFOQUE_COLOR = {"ecologica": "#2E9E5B", "economica": "#2F6FDE"}
ENFOQUE_ROTULO = {"ecologica": "MÁS ECOLÓGICA", "economica": "MÁS ECONÓMICA"}
CAPAS = {   # capa: (color, índice ACI, descripción)
    "NBDET-MARCO": ("#8A9099", 8, "Hoja de detalles: marcos"),
    "NBDET-TEXTO": ("#E8EAED", 7, "Hoja de detalles: textos"),
    "NBDET-TITULO": ("#F2B134", 40, "Hoja de detalles: títulos"),
    "NBDET-ACTUAL": ("#C4502F", 30, "Hoja de detalles: lo que trae el proyecto"),
    "NBDET-CORTE": ("#C9CDD3", 254, "Hoja de detalles: los cortes (el color de cada material va en el relleno)"),
    "NBDET-NUEVO": ("#2E9E5B", 94, "Hoja de detalles: lo que cada alternativa agrega"),
    "NBDET-FLUJO": ("#E0453A", 10, "Hoja de detalles: por dónde se va el calor"),
    "NBOPT-ECO-2D": ("#2E9E5B", 94, "Mejoras óptimas, más ecológicas: en la planta y en la hoja"),
    "NBOPT-ECO-3D": ("#2E9E5B", 94, "Mejoras óptimas, más ecológicas: sobre el edificio en 3D"),
    "NBOPT-ECO-TXT": ("#2E9E5B", 94, "Mejoras óptimas, más ecológicas: la lista"),
    "NBOPT-UF-2D": ("#2F6FDE", 150, "Mejoras óptimas, más económicas: en la planta y en la hoja"),
    "NBOPT-UF-3D": ("#2F6FDE", 150, "Mejoras óptimas, más económicas: sobre el edificio en 3D"),
    "NBOPT-UF-TXT": ("#2F6FDE", 150, "Mejoras óptimas, más económicas: la lista"),
    CAPA_RELLENO: ("#9BA1A8", 253, "Planta: muros rellenos (versión visual)"),
}
ESTILO = "NB-DET"
S = 6.0            # los cortes van a 6 veces el tamaño de la planta
ANCHO, ALTO = 15.5, 11.5   # un panel
SEP = 1.0
MARGEN_PLANTA = 6.0
H_TXT, H_TIT = 0.24, 0.34
COLOR_HORMIGON = "#9BA1A8"


def _rgb(hexa: str) -> tuple[int, int, int]:
    h = hexa.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _num(v: float, n: int = 2) -> str:
    return f"{v:.{n}f}".replace(".", ",")


class _Lapiz:
    """Dibuja en el modelo con lo mínimo: textos (TEXT, que AutoLISP lee sin trabajo), rellenos y polilíneas."""

    def __init__(self, doc, msp) -> None:
        self.doc, self.msp = doc, msp

    def texto(self, s: str, x: float, y: float, h: float = H_TXT, capa: str = "NBDET-TEXTO", color: str | None = None,
              centro: bool = False):
        from ezdxf.enums import TextEntityAlignment

        t = self.msp.add_text(s, height=h, dxfattribs={"layer": capa, "style": ESTILO})
        t.set_placement((x, y), align=TextEntityAlignment.MIDDLE_CENTER if centro else TextEntityAlignment.LEFT)
        if color:
            t.rgb = _rgb(color)
        return t

    def parrafo(self, s: str, x: float, y: float, ancho: float, h: float = H_TXT, capa: str = "NBDET-TEXTO",
                color: str | None = None, max_lineas: int | None = None) -> float:
        """Texto partido en líneas de `ancho`; devuelve la y donde sigue lo siguiente."""
        lineas = textwrap.wrap(s, max(8, int(ancho / (h * 0.62)))) or [""]
        if max_lineas and len(lineas) > max_lineas:
            lineas = lineas[:max_lineas]
            lineas[-1] = lineas[-1][:-1].rstrip() + "…"
        for linea in lineas:
            self.texto(linea, x, y, h, capa, color)
            y -= h * 1.55
        return y

    def caja(self, x0: float, y0: float, x1: float, y1: float, capa: str = "NBDET-MARCO", grosor: float = 0.0,
             color: str | None = None):
        p = self.msp.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True, dxfattribs={"layer": capa})
        if grosor:
            p.dxf.const_width = grosor
        if color:
            p.rgb = _rgb(color)
        return p

    def relleno(self, pts, color: str, capa: str = "NBDET-CORTE", borde: bool = True, transparencia: float | None = None):
        h = self.msp.add_hatch(dxfattribs={"layer": capa})
        h.set_solid_fill(style=0)
        h.rgb = _rgb(color)
        if transparencia is not None:
            h.transparency = transparencia
        h.paths.add_polyline_path([tuple(p) for p in pts], is_closed=True)
        if borde:
            self.msp.add_lwpolyline([tuple(p) for p in pts], close=True, dxfattribs={"layer": capa})

    def linea(self, pts, capa: str, grosor: float = 0.0, color: str | None = None, cerrada: bool = False):
        p = self.msp.add_lwpolyline([tuple(q) for q in pts], close=cerrada, dxfattribs={"layer": capa})
        if grosor:
            p.dxf.const_width = grosor
        if color:
            p.rgb = _rgb(color)
        return p

    def flecha(self, a, b, capa: str = "NBDET-FLUJO", grosor: float = 0.06):
        import math

        self.linea([a, b], capa, grosor)
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        for d in (2.6, -2.6):
            self.linea([b, (b[0] + 0.35 * math.cos(ang + d), b[1] + 0.35 * math.sin(ang + d))], capa, grosor)


# --------------------------------------------------------------------------- los cortes

def _rect(x0: float, y0: float, x1: float, y1: float):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _corte_muro(lz: _Lapiz, ox: float, oy: float, op: dict[str, Any], e_muro: float, e_losa: float) -> None:
    """Corte por la fachada en el encuentro con una losa. Exterior a la izquierda. (ox, oy): la cara exterior del
    hormigón, a la altura de la cara de arriba de la losa."""
    capas = (op.get("termica") or {}).get("capas") or []
    arriba, abajo, largo_losa = 0.55, 0.45, 0.6

    def P(x: float, y: float):
        return (ox + x * S, oy + y * S)

    # el hormigón: muro y losa en una sola pieza
    lz.relleno([P(0, -abajo), P(e_muro, -abajo), P(e_muro, -e_losa), P(e_muro + largo_losa, -e_losa),
                P(e_muro + largo_losa, 0), P(e_muro, 0), P(e_muro, arriba), P(0, arriba)], COLOR_HORMIGON)
    x_int, x_ext = e_muro, 0.0
    for c in reversed([c for c in capas if c["lado"] == "interior"]):   # la última de la lista toca el muro
        e = c["mm"] / 1000
        for y0, y1 in ((0.0, arriba), (-abajo, -e_losa)):
            lz.relleno([P(*q) for q in _rect(x_int, y0, x_int + e, y1)], c["color"] or "#DDDDDD")
        x_int += e
    for c in [c for c in capas if c["lado"] == "exterior"]:
        e = c["mm"] / 1000
        lz.relleno([P(*q) for q in _rect(x_ext - e, -abajo, x_ext, arriba)], c["color"] or "#DDDDDD",
                   capa="NBDET-NUEVO" if c["nuevo"] else "NBDET-CORTE")
        x_ext -= e
    for c in [c for c in capas if c["lado"] == "canto"]:
        e = c["mm"] / 1000
        lz.relleno([P(*q) for q in _rect(-e, -e_losa - 0.10, 0.0, 0.10)], c["color"] or "#DDDDDD", capa="NBDET-NUEVO")
    lz.texto("EXT", *P(-0.22, arriba - 0.06), h=0.18, centro=True)
    lz.texto("INT", *P(e_muro + 0.36, arriba - 0.06), h=0.18, centro=True)
    canto = op.get("canto")
    t = op.get("termica") or {}
    if canto == "expuesto":
        lz.flecha(P(e_muro + 0.42, -e_losa / 2), P(-0.34, -e_losa / 2))
        if t.get("u_canto") is not None:
            lz.texto("Puente térmico", *P(e_muro + 0.12, -e_losa - 0.10), h=0.2, capa="NBDET-FLUJO")
            lz.texto(f"U = {_num(t['u_canto'])} W/m²K", *P(e_muro + 0.12, -e_losa - 0.17), h=0.2, capa="NBDET-FLUJO")
    elif canto in ("cubierto", "banda"):
        lz.texto("Canto de losa cubierto", *P(e_muro + 0.12, -e_losa - 0.10), h=0.2, capa="NBDET-NUEVO")


def _corte_capas(lz: _Lapiz, ox: float, oy: float, op: dict[str, Any]) -> None:
    """Corte de un elemento horizontal (cubierta): las capas apiladas, el exterior arriba."""
    capas = (op.get("termica") or {}).get("capas") or []
    ancho, y = 1.0, 0.0

    def P(x: float, yy: float):
        return (ox + x * S, oy + yy * S)

    lz.texto("EXTERIOR", *P(ancho / 2, 0.10), h=0.18, centro=True)
    lz.linea([P(-0.05, 0.0), P(ancho + 0.05, 0.0)], "NBDET-CORTE", 0.05, "#3C434B")   # la membrana
    for c in capas:
        e = c["mm"] / 1000
        lz.relleno([P(*q) for q in _rect(0, y - e, ancho, y)], c["color"] or "#DDDDDD",
                   capa="NBDET-NUEVO" if c["nuevo"] else "NBDET-CORTE")
        y -= e
    lz.texto("INTERIOR", *P(ancho / 2, y - 0.10), h=0.18, centro=True)
    if not any(c["nuevo"] or "aislacion" == c.get("trama") for c in capas):
        lz.flecha(P(ancho / 2, y - 0.02), P(ancho / 2, 0.22))


def _corte_ventana(lz: _Lapiz, ox: float, oy: float, op: dict[str, Any], lowe: bool) -> None:
    """Esquema de un termopanel en su marco (no es el corte de un perfil real)."""
    k = S * 3   # el vidrio es muy delgado: va más grande que los otros cortes

    def P(x: float, y: float):
        return (ox + x * k, oy + y * k)

    alto = 0.42
    for y0 in (-0.05, alto):   # el marco, abajo y arriba
        lz.relleno([P(*q) for q in _rect(-0.02, y0, 0.06, y0 + 0.05)], "#EDEDED")
    for x0 in (0.0, 0.016):   # dos vidrios de 4 mm con 12 mm de cámara
        lz.relleno([P(*q) for q in _rect(x0, 0.0, x0 + 0.004, alto)], "#7CC4E8")
    if lowe:
        lz.linea([P(0.016, 0.0), P(0.016, alto)], "NBDET-NUEVO", 0.05)
        lz.texto("Capa de baja emisividad", *P(0.05, alto / 2), h=0.2, capa="NBDET-NUEVO")
    lz.texto("EXT", *P(-0.045, alto + 0.07), h=0.18, centro=True)
    lz.texto("INT", *P(0.07, alto + 0.07), h=0.18, centro=True)


def _corte_mezcla(lz: _Lapiz, ox: float, oy: float, op: dict[str, Any], e_muro: float, e_losa: float, verde: bool) -> None:
    def P(x: float, y: float):
        return (ox + x * S, oy + y * S)

    lz.relleno([P(0, -0.45), P(e_muro, -0.45), P(e_muro, -e_losa), P(e_muro + 0.6, -e_losa), P(e_muro + 0.6, 0),
                P(e_muro, 0), P(e_muro, 0.55), P(0, 0.55)], "#9DB8A4" if verde else COLOR_HORMIGON,
               capa="NBDET-NUEVO" if verde else "NBDET-CORTE")


# --------------------------------------------------------------------------- un panel y la hoja

def _lineas_panel(d: dict[str, Any], op: dict[str, Any]) -> list[tuple[str, str]]:
    """(texto, capa) de lo que el panel dice de la opción: cifras, gana, cuesta, costo, fuente."""
    t, m, lineas = op.get("termica"), op.get("mejora") or {}, []
    if t:
        if t.get("u_pano") is not None:
            lineas.append((f"U muro {_num(t['u_pano'])} · canto de losa {_num(t['u_canto'])} · promedio {_num(t['u_medio'])} W/m²K", "NBDET-TEXTO"))
        elif t.get("u_medio") is not None:
            lineas.append((f"U = {_num(t['u_medio'])} W/m²K" + (" (vidrio solo)" if t.get("declarado") else ""), "NBDET-TEXTO"))
        if op["actual"] and t.get("perdida_por_canto_pct"):
            lineas.append((f"El canto de losa es el {_num(t['parte_canto_pct'], 1)} % de la fachada y el {t['perdida_por_canto_pct']} % de su pérdida de calor.", "NBDET-FLUJO"))
    ve = texto_exigencia(d, op)
    if ve:
        lineas.append((ve[0], {"ok": "NBDET-NUEVO", "mal": "NBDET-FLUJO", "duda": "NBDET-ACTUAL"}[ve[1]]))
    c = op.get("carbono")
    if c:
        lineas.append((f"{_num(c['kg_por_unidad'], 0)} kg CO2e por {c['unidad']}" + (f" · {_num(c['total_t'], 0)} t en la partida" if "total_t" in c else ""), "NBDET-TEXTO"))
    if m.get("perdida_envolvente_pct"):
        lineas.append((f"{m['perdida_envolvente_pct']} % menos pérdida de calor por este elemento", "NBDET-NUEVO"))
    if m.get("carbono_pct"):
        lineas.append((f"{m['carbono_pct']} % menos carbono incorporado" + (f" ({_num(m['carbono_t'], 0)} t CO2e)" if m.get("carbono_t") else ""), "NBDET-NUEVO"))
    if not op["actual"]:
        lineas.append((f"Gana: {op['gana']}", "NBDET-NUEVO"))
        lineas.append((f"Cuesta: {op['cuesta']}", "NBDET-ACTUAL"))
        co = op["costo"]
        if co.get("total_uf") is not None:
            lineas.append((f"Precio de referencia: {_num(co['uf_por_unidad'])} UF/{co['unidad']} · {_num(co['total_uf'], 0)} UF en este proyecto", "NBDET-TEXTO"))
        elif co.get("orden_txt"):
            lineas.append((f"Costo: {co['orden_txt']} (criterio del equipo, no un precio)", "NBDET-TEXTO"))
        if co.get("referencia"):
            lineas.append((co["referencia"]["texto"], "NBDET-MARCO"))
    elif op.get("descripcion"):
        lineas.append((op["descripcion"], "NBDET-TEXTO"))
    return lineas


def _panel(lz: _Lapiz, x: float, y: float, d: dict[str, Any], op: dict[str, Any], e_muro: float, e_losa: float) -> None:
    """Un panel de ANCHO x ALTO con (x, y) arriba a la izquierda: el corte a la izquierda, el texto a la derecha."""
    lz.caja(x, y - ALTO, x + ANCHO, y, "NBDET-ACTUAL" if op["actual"] else "NBDET-MARCO", 0.05 if op["actual"] else 0.0)
    cab = "ACTUAL · lo que trae el proyecto" if op["actual"] else f"{op['letra']} · {op.get('titulo') or ''}".strip(" ·")
    lz.texto(cab, x + 0.35, y - 0.55, H_TXT, "NBDET-ACTUAL" if op["actual"] else "NBDET-TITULO")
    yy = lz.parrafo(op["nombre"], x + 0.35, y - 1.15, ANCHO - 0.7, H_TIT, "NBDET-TITULO" if not op["actual"] else "NBDET-TEXTO", max_lineas=2)
    cx, cy = x + 2.9, y - 5.6   # el centro de la zona del corte
    dib = d.get("dibujo")
    if dib == "muro_canto":
        _corte_muro(lz, cx - 0.2, cy + 0.1, op, e_muro, e_losa)
    elif dib == "capas":
        _corte_capas(lz, cx - 2.4, cy + 1.0, op)
    elif dib == "ventana":
        _corte_ventana(lz, cx - 1.2, cy - 2.6, op, lowe=not op["actual"])
    elif dib == "mezcla":
        _corte_mezcla(lz, cx - 1.6, cy + 0.4, op, e_muro, e_losa, verde=not op["actual"])
    # la leyenda de capas, bajo el corte
    ly = y - ALTO + 0.35 + 0.42 * len((op.get("termica") or {}).get("capas") or [])
    for c in (op.get("termica") or {}).get("capas") or []:
        if c.get("color"):
            lz.relleno(_rect(x + 0.35, ly - 0.08, x + 0.75, ly + 0.2), c["color"], capa="NBDET-NUEVO" if c["nuevo"] else "NBDET-CORTE")
        lz.texto(f"{c['nombre']} · {_num(c['mm'], 0)} mm" + (" (nuevo)" if c["nuevo"] else ""), x + 0.95, ly, 0.2,
                 "NBDET-NUEVO" if c["nuevo"] else "NBDET-TEXTO")
        ly -= 0.42
    # el texto, a la derecha
    tx, ancho_tx = x + 6.9, ANCHO - 7.2
    yy -= 0.25
    for txt, capa in _lineas_panel(d, op):
        yy = lz.parrafo(txt, tx, yy, ancho_tx, H_TXT, capa, max_lineas=5) - 0.12
    fuentes = [f for f in op.get("fuentes", []) if f.get("titulo")]
    if fuentes:
        fy = y - ALTO + 0.35 + 0.34 * min(len(fuentes), 2) * 2
        for f in fuentes[:2]:
            fy = lz.parrafo("Fuente: " + f["titulo"] + (f" ({f['organismo']})" if f.get("organismo") else ""), tx, fy,
                            ancho_tx, 0.18, "NBDET-MARCO", max_lineas=2)


def _vista(doc, nombre: str, caja: tuple[float, float, float, float], margen: float = 0.06) -> None:
    x0, y0, x1, y1 = caja
    w, h = (x1 - x0) * (1 + margen), (y1 - y0) * (1 + margen)
    if doc.views.has_entry(nombre):
        doc.views.remove(nombre)
    doc.views.new(nombre, dxfattribs={"center": ((x0 + x1) / 2, (y0 + y1) / 2), "height": max(h, w / 1.9), "width": max(w, h * 1.9),
                                      "target": (0, 0, 0), "direction": (0, 0, 1)})


def _contorno(modelo: dict[str, Any]) -> Polygon | None:
    """El contorno de la planta tipo que encierra los recintos (sin el pasillo exterior), en coordenadas del dibujo."""
    torre = next((n for n in modelo["niveles"] if n["tipo"] == "piso"), None)
    if torre is None:
        return None
    pols = []
    for pz in modelo["plantas"].get(torre["planta"], []):
        if pz.get("forma") != "prisma" or len(pz.get("puntos", [])) < 3:
            continue
        if pz["tipo"] in ("muro_perimetral", "muro_interior") or (pz["tipo"] == "piso" and pz["material"] != "piso_pasillo"):
            pols.append(Polygon(pz["puntos"]).buffer(0))
    if not pols:
        return None
    u = unary_union(pols).buffer(0.4).buffer(-0.4)
    if u.geom_type == "MultiPolygon":
        u = max(u.geoms, key=lambda g: g.area)
    from shapely.affinity import translate

    return translate(Polygon(u.exterior), torre["dx"], torre["dy"]).simplify(0.02)


def _optimas(lz: _Lapiz, modelo: dict[str, Any], datos: dict[str, Any], marcos: dict[tuple[str, str], tuple], lista_xy: tuple[float, float]) -> None:
    from ezdxf.render import MeshVertexMerger

    from .dxf3d import _caras_prisma, _ocultar_diagonales

    contorno = _contorno(modelo)
    pisos = [n for n in modelo["niveles"] if n["tipo"] == "piso"]
    e_losa = modelo.get("supuestos", {}).get("e_losa") if isinstance(modelo.get("supuestos"), dict) else None
    z_techo = modelo["caja"]["z1"]
    por_id = {d["id"]: d for d in datos["detalles"]}
    for enfoque, sufijo in ENFOQUE_CAPA.items():
        c2, c3, ct = (f"{PREFIJO_OPT}{sufijo}-{x}" for x in ("2D", "3D", "TXT"))
        color = ENFOQUE_COLOR[enfoque]
        malla = MeshVertexMerger()
        caras = 0
        for fila in datos["optimas"][enfoque]:
            d = por_id[fila["detalle"]]
            op = next(a for a in d["alternativas"] if a["id"] == fila["alternativa"])
            if (d["id"], op["id"]) in marcos:   # el marco y la cinta sobre el panel elegido
                x0, y0, x1, y1 = marcos[(d["id"], op["id"])]
                lz.caja(x0 - 0.12, y0 - 0.12, x1 + 0.12, y1 + 0.12, c2, 0.14)
                lz.texto(f"ÓPTIMA · {ENFOQUE_ROTULO[enfoque]}", x0 + 0.3, y1 + (0.3 if enfoque == "ecologica" else 0.75), 0.3, c2)
            capas = (op.get("termica") or {}).get("capas") or []
            nuevas = [c for c in capas if c["nuevo"]]
            if d["dibujo"] == "muro_canto" and contorno is not None and nuevas and pisos:
                dentro = all(c["lado"] == "interior" for c in nuevas)
                grosor = max(0.12, sum(c["mm"] for c in nuevas) / 1000 * 2)
                piel = contorno.buffer(-grosor if dentro else grosor, join_style=2)
                if piel.is_empty or piel.geom_type != "Polygon":
                    piel = contorno
                anillo = list(piel.exterior.coords)
                z0 = pisos[0]["npt"]
                if op.get("canto") == "banda":
                    el = d_losa = 0.15
                    tramos = [(n["npt"] - d_losa - 0.12, n["npt"] + 0.12) for n in pisos[1:]] + [(z_techo - el - 0.12, z_techo)]
                    rot = "Banda aislante en el canto de cada losa"
                elif dentro:   # por dentro no se ve desde afuera: solo la línea en la planta
                    tramos = []
                    rot = op["nombre"]
                else:
                    tramos = [(z0, z_techo)]
                    rot = "Aislación continua por el exterior"
                for za, zb in tramos:
                    for a, b in zip(anillo, anillo[1:]):
                        malla.add_face([(a[0], a[1], za), (b[0], b[1], za), (b[0], b[1], zb), (a[0], a[1], zb)])
                        caras += 1
                lz.linea(anillo, c2, 0.18, cerrada=True)
                bx0, by0, bx1, by1 = piel.bounds
                lz.texto(f"{d['codigo']}·{op['letra']}  {rot}", bx0, by1 + 0.5, 0.32, c2)
            elif d["dibujo"] == "capas" and contorno is not None and nuevas:
                for cara in _caras_prisma([tuple(p) for p in list(contorno.exterior.coords)[:-1]], z_techo + 0.02, z_techo + 0.22):
                    malla.add_face(cara)
                    caras += 1
            elif d["dibujo"] == "ventana":
                for pz, nivel in _ventanas(modelo):
                    pts = [tuple(p) for p in list(Polygon(pz["puntos"]).buffer(0.05, join_style=2).exterior.coords)[:-1]]
                    for cara in _caras_prisma(pts, pz["z0"] - 0.03, pz["z1"] + 0.03):
                        malla.add_face(cara)
                        caras += 1
        if caras:
            _ocultar_diagonales(malla.render_polyface(lz.msp, dxfattribs={"layer": c3}))
        # la lista: en la hoja y, por NBOPTIMAL, en la línea de comandos
        x, y = lista_xy
        lz.texto(f"MEJORAS ÓPTIMAS · {ENFOQUE_ROTULO[enfoque]}", x, y, 0.42, ct)
        y -= 0.85
        for fila in datos["optimas"][enfoque]:
            y = lz.parrafo(fila["linea"], x, y, 30.0, 0.3, ct) - 0.15
        lz.parrafo("Cady no decide: elige quien firma el proyecto. " + datos["aviso"], x, y - 0.2, 30.0, 0.2, ct)


def _ventanas(modelo: dict[str, Any]):
    from . import modelo3d

    for pz, nivel in modelo3d.piezas_absolutas(modelo):
        if pz.get("tipo") == "ventana" and pz.get("forma") == "prisma":
            yield pz, nivel


def _relleno_muros(lz: _Lapiz, modelo: dict[str, Any]) -> None:
    torre = next((n for n in modelo["niveles"] if n["tipo"] == "piso"), None)
    if torre is None:
        return
    for pz in modelo["plantas"].get(torre["planta"], []):
        if pz["tipo"] in ("muro_perimetral", "muro_interior") and pz.get("forma") == "prisma":
            pts = [(x + torre["dx"], y + torre["dy"]) for x, y in pz["puntos"]]
            lz.relleno(pts, COLOR_HORMIGON, capa=CAPA_RELLENO, borde=False)


def dibujar(doc, proyecto, modelo: dict[str, Any], datos: dict[str, Any]) -> dict[str, tuple[float, float, float, float]]:
    """Agrega la hoja de detalles, las mejoras óptimas y el relleno de muros. Devuelve las cajas de las vistas."""
    msp = doc.modelspace()
    for nombre, (color, aci, desc) in CAPAS.items():
        capa = doc.layers.add(nombre, color=aci)
        capa.rgb = _rgb(color)
        capa.description = desc
    for sufijo in ENFOQUE_CAPA.values():
        doc.layers.get(f"{PREFIJO_OPT}{sufijo}-3D").transparency = 0.45
    if not doc.styles.has_entry(ESTILO):
        doc.styles.new(ESTILO, dxfattribs={"font": "arial.ttf"})
    lz = _Lapiz(doc, msp)
    c = modelo["caja"]
    e_muro = float(proyecto.parametros.get("e_ext", {}).get("valor", 0.2))
    e_losa = float(proyecto.parametros.get("e_losa", {}).get("valor", 0.15))
    torre = next((n for n in modelo["niveles"] if n["tipo"] == "piso"), {"dx": 0.0, "dy": 0.0})
    planta = (torre["dx"], torre["dy"], torre["dx"] + float(proyecto.parametros["L"]["valor"]),
              torre["dy"] + float(proyecto.parametros["W"]["valor"]))
    # la lámina de la planta trae su marco y su viñeta, más grandes que el edificio: la hoja va a su derecha
    from ezdxf import bbox

    ext = bbox.extents((e for e in msp if e.dxf.layer.startswith(("A-", "E-", "S-", "EL-"))), fast=True)
    if ext.has_data:
        planta = (ext.extmin.x, ext.extmin.y, ext.extmax.x, ext.extmax.y)
    x0 = max(c["x1"], planta[2]) + MARGEN_PLANTA
    y_arriba = planta[3] - 3.2
    lz.texto(f"CADY · Detalles de {proyecto.nombre}", x0, y_arriba + 2.3, 0.6, "NBDET-TITULO")
    lz.texto(datos["regla"], x0, y_arriba + 1.45, 0.26)
    lz.texto("Cortes dibujados a 6 veces el tamaño de la planta. " + datos["aviso"], x0, y_arriba + 0.95, 0.2, "NBDET-MARCO")
    cajas: dict[str, tuple[float, float, float, float]] = {"NB-PLANTA": (planta[0] - 1, planta[1] - 1, planta[2] + 1, planta[3] + 1)}
    marcos: dict[tuple[str, str], tuple] = {}
    y, x_max = y_arriba, x0
    for d in datos["detalles"]:
        lz.texto(f"{d['codigo']} · {d['nombre']}", x0, y - 0.6, 0.48, "NBDET-TITULO")
        lz.texto(d["por_que"], x0, y - 1.25, 0.24)
        if d.get("partida"):
            pa = d["partida"]
            lz.texto(f"Presupuesto {pa['item']}: {pa['descripcion'][:70]} · {_num(pa['cantidad'], 0)} {pa['unidad']} · {_num(pa['total_uf'], 0)} UF",
                     x0, y - 1.7, 0.2, "NBDET-MARCO")
        fila_y = y - 2.1
        opciones = [d["actual"]] + d["alternativas"]
        for i, op in enumerate(opciones):
            px = x0 + i * (ANCHO + SEP)
            _panel(lz, px, fila_y, d, op, e_muro, e_losa)
            marcos[(d["id"], op["id"])] = (px, fila_y - ALTO, px + ANCHO, fila_y)
        ancho_fila = len(opciones) * (ANCHO + SEP) - SEP
        if d.get("metodo"):
            lz.parrafo("Cómo se calculó: " + d["metodo"], x0, fila_y - ALTO - 0.4, ancho_fila, 0.18, "NBDET-MARCO")
        for des in d.get("descartadas", []):
            pass   # lo que no tiene fuente no se dibuja
        x_max = max(x_max, x0 + ancho_fila)
        cajas[f"NB-{d['codigo']}"] = (x0 - 0.5, fila_y - ALTO - 1.2, x0 + ancho_fila + 0.5, y + 0.2)
        y = fila_y - ALTO - 2.4
    cajas["NB-DETALLES"] = (x0 - 1, y, x_max + 1, y_arriba + 3.2)
    primera = cajas.get(f"NB-{datos['detalles'][0]['codigo']}") if datos["detalles"] else None
    cajas["NB-2D"] = (planta[0] - 1, min(planta[1] - 8.5, primera[1]) if primera else planta[1] - 8.5,
                      primera[2] if primera else planta[2] + 1, max(planta[3] + 1, y_arriba + 3.2))
    _optimas(lz, modelo, datos, marcos, (planta[0], planta[1] - 2.0))
    _relleno_muros(lz, modelo)
    for nombre, caja in cajas.items():
        _vista(doc, nombre, caja)
    return cajas
