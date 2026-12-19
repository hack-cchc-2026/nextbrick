"""El proyecto como un DXF para AutoCAD con las dos vistas en el mismo dibujo:

    2D   la planta tipo tal como viene (capas A-*, E-*), más las redes sanitaria (S-*) y eléctrica (EL-*)
    3D   el edificio levantado, una capa por material: NB3D-HORMIGON-MUROS, NB3D-TABIQUE, NB3D-VENTANA…

Cada capa NB3D lleva el color de su material y, en la descripción, su nombre y la cantidad cubicada. La
geometría va como mallas policara (POLYFACE), una por material. Cada planta (tipo, subterráneo) es un bloque que se
inserta en el NPT de cada nivel, así el piso tipo se guarda una sola vez aunque el edificio tenga catorce.

El dibujo abre en la vista que se pida (`vista="3d"`: isométrica sombreada, con la planta apagada). Dentro de
AutoCAD se cambia con NB2DMODE y NB3DMODE (nextbrick.lsp), que prenden y apagan esas capas y giran la vista.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from . import modelo3d
from .proyectos import Proyecto

CAPAS_2D = ("A-*", "E-*", "S-*", "EL-*")   # las del juego de planos; nextbrick.lsp usa la misma lista
CAPAS_2D_INICIO = "A-"                      # las que se ven al abrir en 2D: arquitectura (las redes, con NBREDES)
PREFIJO_3D = "NB3D-"
PREFIJO_ENTORNO = "NBCTX-"                  # terreno y barrio: se ven en las dos vistas
CAPA_COTAS = "A-COTAS"                      # lo que el plano trae en la capa 0 (sus cotas): así se apaga con la planta
CAPAS_ENTORNO = {                           # capa: (color, índice ACI, descripción)
    "TERRENO": ("#5E7B4E", 94, "Terreno: rectángulo con la superficie y el perímetro del presupuesto (supuesto)"),
    "CALLE": ("#5F656E", 8, "Calles · OpenStreetMap"),
    "EDIFICIO": ("#A9A49A", 254, "Edificios vecinos · OpenStreetMap"),
    "VERDE": ("#4F7A4A", 96, "Áreas verdes · OpenStreetMap"),
    "AGUA": ("#3E78A8", 144, "Agua · OpenStreetMap"),
    "TEXTO": ("#E8EAED", 7, "Nombres de calle y fuente del entorno"),
}
BLOQUE = "NB3D_PLANTA_"


def _rgb(hexa: str) -> tuple[int, int, int]:
    h = hexa.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _caras_prisma(pts, z0: float, z1: float):
    n = len(pts)
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))
    if area < 0:
        pts = pts[::-1]
    arriba = [(x, y, z1) for x, y in pts]
    abajo = [(x, y, z0) for x, y in pts]
    if n <= 4:
        yield arriba
        yield abajo[::-1]
    else:
        from ezdxf.math.triangulation import mapbox_earcut_2d

        for tri in mapbox_earcut_2d(pts):
            t = [(v.x, v.y) for v in tri]
            yield [(x, y, z1) for x, y in t]
            yield [(x, y, z0) for x, y in t][::-1]
    for i in range(n):
        j = (i + 1) % n
        yield [abajo[i], abajo[j], arriba[j], arriba[i]]


def _circulo(x: float, y: float, r: float, lados: int = 8):
    return [(x + r * math.cos(2 * math.pi * i / lados), y + r * math.sin(2 * math.pi * i / lados)) for i in range(lados)]


def _caras(pz: dict[str, Any]):
    if pz["forma"] == "prisma":
        yield from _caras_prisma([tuple(p) for p in pz["puntos"]], pz["z0"], pz["z1"])
    elif pz["forma"] == "cilindro":
        yield from _caras_prisma(_circulo(*pz["centro"], pz["radio"]), pz["z0"], pz["z1"])
    else:
        d = pz["diametro"]
        for a, b in zip(pz["puntos"], pz["puntos"][1:]):
            dx, dy, dz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
            largo = math.hypot(dx, dy)
            if abs(dz) > largo:
                yield from _caras_prisma(_circulo(a[0], a[1], d / 2, 6), min(a[2], b[2]), max(a[2], b[2]))
            elif largo > 1e-6:
                nx, ny = -dy / largo * d / 2, dx / largo * d / 2
                yield from _caras_prisma([(a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny), (b[0] - nx, b[1] - ny),
                                          (a[0] - nx, a[1] - ny)], a[2] - d / 2, a[2] + d / 2)


def _importar_planta(doc, proyecto: Proyecto, dx: float, dy: float) -> None:
    """Copia la planta tipo con sus capas, y de las plantas de instalaciones solo sus redes."""
    import ezdxf
    from ezdxf.addons import Importer
    from ezdxf.math import Matrix44

    p = proyecto.planos
    carpeta = proyecto.carpeta / "planos"
    msp = doc.modelspace()
    antes = len(msp)
    for clave, solo in (("planta", None), ("sanitario", "S-"), ("electrico", "EL-")):
        nombre = p.archivos.get(clave)
        if not nombre:
            continue
        origen = ezdxf.readfile(carpeta / nombre)
        imp = Importer(origen, doc)
        ents = [e for e in origen.modelspace() if solo is None or e.dxf.layer.startswith(solo)]
        imp.import_entities(ents, msp)
        imp.finalize()
    if dx or dy:
        m = Matrix44.translate(dx, dy, 0)
        for e in list(msp)[antes:]:
            try:
                e.transform(m)
            except (NotImplementedError, AttributeError):
                pass


def _ocultar_diagonales(polifaz) -> None:
    """Deja invisibles las aristas que solo existen por la triangulación: las que comparten dos caras del mismo plano.
    Así una losa o una calle se ve como una pieza, no como un abanico de triángulos."""
    pos = [v.dxf.location for v in polifaz.vertices if not v.is_face_record]
    caras = [v for v in polifaz.vertices if v.is_face_record]
    aristas: dict[tuple[int, int], list[tuple[Any, int, Any]]] = {}
    for c in caras:
        idx = [abs(c.dxf.get(f"vtx{k}", 0)) for k in range(4)]
        idx = [i for i in idx if i]
        if len(idx) < 3:
            continue
        a, b, d = pos[idx[0] - 1], pos[idx[1] - 1], pos[idx[2] - 1]
        n = (b - a).cross(d - a)
        if n.magnitude < 1e-12:
            continue
        n = n.normalize()
        for k in range(len(idx)):
            i, j = idx[k], idx[(k + 1) % len(idx)]
            aristas.setdefault((min(i, j), max(i, j)), []).append((c, k, n))
    for usos in aristas.values():
        if len(usos) == 2 and abs(usos[0][2].dot(usos[1][2])) > 0.9999:
            for c, k, _ in usos:
                c.dxf.set(f"vtx{k}", -abs(c.dxf.get(f"vtx{k}")))


def _franjas(pts, ancho: float):
    for a, b in zip(pts, pts[1:]):
        largo = math.hypot(b[0] - a[0], b[1] - a[1])
        if largo < 0.05:
            continue
        ex, ey = (b[0] - a[0]) / largo * ancho / 2, (b[1] - a[1]) / largo * ancho / 2
        nx, ny = -ey, ex
        yield [(a[0] - ex + nx, a[1] - ey + ny), (b[0] + ex + nx, b[1] + ey + ny), (b[0] + ex - nx, b[1] + ey - ny),
               (a[0] - ex - nx, a[1] - ey - ny)]


def _dibujar_entorno(doc, msp, e: dict[str, Any], con_subterraneo: bool) -> None:
    """El terreno y el barrio como mallas en capas NBCTX-*: calles y áreas a ras de suelo, vecinos con su altura."""
    from ezdxf.render import MeshVertexMerger

    for nombre, (color, aci, desc) in CAPAS_ENTORNO.items():
        capa = doc.layers.add(PREFIJO_ENTORNO + nombre, color=aci)
        capa.rgb = _rgb(color)
        capa.description = desc
    if con_subterraneo:
        doc.layers.get(PREFIJO_ENTORNO + "TERRENO").transparency = 0.5

    def malla(capa: str, prismas) -> None:
        m = MeshVertexMerger()
        n = 0
        for pts, z0, z1 in prismas:
            if len(pts) >= 3:
                for cara in _caras_prisma([tuple(p) for p in pts], z0, z1):
                    m.add_face(cara)
                    n += 1
        if n:
            _ocultar_diagonales(m.render_polyface(msp, dxfattribs={"layer": PREFIJO_ENTORNO + capa}))

    malla("TERRENO", [(e["terreno"]["puntos"], -0.05, 0.0)])
    malla("VERDE", [(v["puntos"], -0.12, -0.08) for v in e["verdes"]])
    malla("AGUA", [(v["puntos"], -0.12, -0.07) for v in e["agua"]])
    _calles(msp, e["calles"])
    malla("EDIFICIO", [(b["puntos"], 0.0, b["alto"]) for b in e["edificios"]])
    mejor: dict[str, tuple[float, Any, Any]] = {}
    for c in e["calles"]:
        if not c["nombre"]:
            continue
        for a, b in zip(c["puntos"], c["puntos"][1:]):
            largo = math.hypot(b[0] - a[0], b[1] - a[1])
            if largo > mejor.get(c["nombre"], (0, None, None))[0]:
                mejor[c["nombre"]] = (largo, a, b)
    for nombre, (_, a, b) in mejor.items():
        if a[0] > b[0]:
            a, b = b, a
        msp.add_text(nombre, height=2.2, rotation=math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])),
                     dxfattribs={"layer": PREFIJO_ENTORNO + "TEXTO"}).set_placement(
            ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 0.0), align=_centro())
    t = e["terreno"]["puntos"]
    if e.get("licencia"):
        msp.add_text(f"Entorno: {e['licencia'].replace('©', '(c)')}. Ubicación ilustrativa: el proyecto es ficticio.", height=1.2,
                     dxfattribs={"layer": PREFIJO_ENTORNO + "TEXTO"}).set_placement((t[0][0], t[0][1] - 16.0, 0.0))


def _calles(msp, calles: list[dict[str, Any]], z: float = -0.06) -> None:
    """Las calles como una sola lámina: la unión de cada eje ensanchado a su ancho, sin traslapes en los cruces."""
    from ezdxf.math.triangulation import mapbox_earcut_2d
    from ezdxf.render import MeshVertexMerger
    from shapely.geometry import LineString
    from shapely.ops import unary_union

    cintas = [LineString(c["puntos"]).buffer(c["ancho"] / 2, quad_segs=2) for c in calles if len(c["puntos"]) >= 2]
    if not cintas:
        return
    union = unary_union(cintas).simplify(0.05)
    m = MeshVertexMerger()
    for pol in getattr(union, "geoms", [union]):
        if pol.is_empty:
            continue
        ext = list(pol.exterior.coords)[:-1]
        huecos = [list(h.coords)[:-1] for h in pol.interiors]
        for tri in mapbox_earcut_2d(ext, huecos):
            m.add_face([(v.x, v.y, z) for v in tri])
    _ocultar_diagonales(m.render_polyface(msp, dxfattribs={"layer": PREFIJO_ENTORNO + "CALLE"}))


def _centro():
    from ezdxf.enums import TextEntityAlignment

    return TextEntityAlignment.MIDDLE_CENTER


def documento(proyecto: Proyecto, *, vista: str = "3d", modelo: dict[str, Any] | None = None):
    import ezdxf
    from ezdxf import units
    from ezdxf.render import MeshVertexMerger

    if vista not in ("2d", "3d"):
        raise ValueError("La vista debe ser «2d» o «3d».")
    modelo = modelo or modelo3d.construir(proyecto)
    doc = ezdxf.new("R2010", setup=True)
    doc.units = units.M
    doc.header["$MEASUREMENT"] = 1
    msp = doc.modelspace()
    torre = next((n for n in modelo["niveles"] if n["tipo"] == "piso"), {"dx": 0.0, "dy": 0.0})
    _importar_planta(doc, proyecto, torre["dx"], torre["dy"])
    en_cero = [x for x in msp if x.dxf.layer == "0"]
    if en_cero:
        doc.layers.add(CAPA_COTAS, color=8)
        for x in en_cero:
            x.dxf.layer = CAPA_COTAS
    capas_2d = [c for c in doc.layers if c.dxf.name not in ("0", "Defpoints")]

    cantidades = {f["material"]: f for f in modelo3d.cubicar(modelo)}
    for m in modelo["materiales"]:
        capa = doc.layers.add(m["capa"], color=m["aci"])
        capa.rgb = _rgb(m["color"])
        if m.get("opacidad", 1) < 1:
            capa.transparency = 1 - m["opacidad"]
        f = cantidades.get(m["id"])
        capa.description = m["nombre"] + (f" · {f['cantidad']:.2f} {f['unidad_txt']}" if f else "")

    capa_de = {m["id"]: m["capa"] for m in modelo["materiales"]}

    def volcar(piezas, destino) -> None:
        mallas: dict[str, Any] = {}
        for pz in piezas:
            malla = mallas.setdefault(pz["material"], MeshVertexMerger())
            for cara in _caras(pz):
                malla.add_face(cara)
        for material, malla in mallas.items():
            _ocultar_diagonales(malla.render_polyface(destino, dxfattribs={"layer": capa_de[material]}))

    # cada planta es un bloque que se inserta en su nivel: el piso tipo se guarda una sola vez
    for nombre, piezas in modelo["plantas"].items():
        volcar(piezas, doc.blocks.new(BLOQUE + nombre.upper()))
    for n in modelo["niveles"]:
        msp.add_blockref(BLOQUE + n["planta"].upper(), (n["dx"], n["dy"], n["npt"]), dxfattribs={"layer": "0"})
    absolutas = [pz for pz, nivel in modelo3d.piezas_absolutas(modelo) if nivel is None or pz["tipo"] == "losa"]
    volcar(absolutas, msp)

    if modelo.get("entorno"):
        _dibujar_entorno(doc, msp, modelo["entorno"], any(n["tipo"] == "subterraneo" for n in modelo["niveles"]))

    # la hoja de detalles de Cady y sus mejoras óptimas (capas NBDET-*, NBOPT-*, NB2D-RELLENO)
    from . import detalles, dxf_detalles

    cajas = dxf_detalles.dibujar(doc, proyecto, modelo, detalles.detalles_de(proyecto))

    # el dibujo abre en la vista pedida: las capas de la otra, apagadas. En 2D se ve la planta de arquitectura y la
    # hoja de detalles: las redes (E-, S-, EL-) y el barrio quedan apagados (NBREDES y NB3DMODE los prenden).
    for c in doc.layers:
        n = c.dxf.name
        if n.startswith(dxf_detalles.PREFIJO_OPT) or n == dxf_detalles.CAPA_RELLENO:
            c.off()
        elif n.startswith(dxf_detalles.PREFIJO_DET):
            if vista == "3d":
                c.off()
        elif vista == "2d" and n.startswith(PREFIJO_ENTORNO):
            c.off()
    for c in capas_2d:
        if vista == "3d" or not c.dxf.name.startswith(CAPAS_2D_INICIO):
            c.off()
    if vista == "2d":
        for m in modelo["materiales"]:
            doc.layers.get(m["capa"]).off()

    c = modelo["caja"]
    cx, cy = (c["x0"] + c["x1"]) / 2, (c["y0"] + c["y1"]) / 2
    ancho, fondo, alto = c["x1"] - c["x0"], c["y1"] - c["y0"], c["z1"] - c["z0"]
    vp = doc.viewports.get("*Active")[0]
    if vista == "3d":
        vp.dxf.direction = (-1, -1, 0.9)
        vp.dxf.target = (cx, cy, (c["z0"] + c["z1"]) / 2)
        vp.dxf.center = (0, 0)
        vp.dxf.height = math.hypot(ancho, fondo) * 0.75 + alto
        vp.dxf.render_mode = 6   # sombreado con aristas
    else:
        vp.dxf.direction = (0, 0, 1)
        vp.dxf.target = (0, 0, 0)
        x0, y0, x1, y1 = cajas["NB-2D"]
        vp.dxf.center = ((x0 + x1) / 2, (y0 + y1) / 2)
        vp.dxf.height = max(y1 - y0, (x1 - x0) / 1.9) * 1.06
        vp.dxf.render_mode = 0
    # el encuadre del edificio para NB2DMODE / NB3DMODE: con el barrio en el dibujo, «zoom extensión» mostraría
    # el barrio entero y el edificio quedaría chico. nextbrick.lsp lo lee de estas variables del dibujo.
    barrio = bool(modelo.get("entorno") and modelo["entorno"]["calles"])
    doc.header["$USERI1"] = 3
    doc.header["$USERR1"], doc.header["$USERR2"], doc.header["$USERR3"] = cx, cy, (c["z0"] + c["z1"]) / 2
    doc.header["$USERR4"] = (math.hypot(ancho, fondo) * 0.75 + alto) * (1.7 if barrio else 1.05)
    doc.header["$USERR5"] = max(fondo * 1.6, ancho * 0.75) * (1.8 if barrio else 1.0)
    if vista == "3d":
        vp.dxf.height = doc.header["$USERR4"]
    doc.header["$EXTMIN"] = (c["x0"], c["y0"], c["z0"])
    doc.header["$EXTMAX"] = (c["x1"], c["y1"], c["z1"])
    return doc


def exportar_dxf_3d(proyecto: Proyecto, ruta: str | Path, *, vista: str = "3d") -> Path:
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    documento(proyecto, vista=vista).saveas(ruta)
    return ruta


def dxf_3d_texto(proyecto: Proyecto, *, vista: str = "3d") -> str:
    import io

    s = io.StringIO()
    documento(proyecto, vista=vista).write(s)
    return s.getvalue()
