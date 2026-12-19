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
PREFIJO_3D = "NB3D-"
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
            malla.render_polyface(destino, dxfattribs={"layer": capa_de[material]})

    # cada planta es un bloque que se inserta en su nivel: el piso tipo se guarda una sola vez
    for nombre, piezas in modelo["plantas"].items():
        volcar(piezas, doc.blocks.new(BLOQUE + nombre.upper()))
    for n in modelo["niveles"]:
        msp.add_blockref(BLOQUE + n["planta"].upper(), (n["dx"], n["dy"], n["npt"]), dxfattribs={"layer": "0"})
    absolutas = [pz for pz, nivel in modelo3d.piezas_absolutas(modelo) if nivel is None or pz["tipo"] == "losa"]
    volcar(absolutas, msp)

    # el dibujo abre en la vista pedida: las capas de la otra, apagadas
    for c in capas_2d:
        if vista == "3d":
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
        vp.dxf.center = (cx, cy)
        vp.dxf.height = max(fondo * 1.6, ancho * 0.75)
        vp.dxf.render_mode = 0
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
