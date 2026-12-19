"""Lee el juego de planos DXF de un proyecto (planta tipo, corte, estructura, sanitario, eléctrico y
subterráneo) y lo deja como geometría simple, en metros, lista para levantarla a 3D y medirla.

Los planos vienen dibujados por capas, y cada capa dice de qué está hecho lo que dibuja:

    A-MURO-HA / E-MURO   muros de hormigón armado, cada uno un rectángulo con su espesor real
    A-TABIQUE            el contorno de cada recinto (eje a eje); los tabiques son sus bordes compartidos
    A-VENTANA            ventanas: tres líneas paralelas sobre el muro de fachada
    A-PUERTA             puertas: la hoja y el arco de su giro
    A-NUCLEO             shafts, cajas de ascensor y los peldaños de la escalera
    S-AP-FRIA, S-AP-CAL, S-ALC, S-ARTEF      agua fría, agua caliente, alcantarillado y artefactos
    EL-ALUMB, EL-ENCH, EL-TABL, EL-CIRC      centros de luz, enchufes, tableros y canalización
    A-ESTAC              estacionamientos y bodegas del subterráneo

Las alturas no están en la planta: salen del corte (rótulos «PISO 2   NPT +2,50») y de las notas del plano
de estructura («L-1 e=14 cm», «M-1 e=15»). Aquí no se supone nada; lo que el plano no trae queda en `None`
o en la lista `avisos`, y los supuestos los pone (y los declara) `modelo3d`.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

Caja = tuple[float, float, float, float]  # x0, y0, x1, y1
Tramo = tuple[float, float, float, float]  # x0, y0, x1, y1 de un eje

TOL = 0.02  # m: dos puntos más cerca que esto son el mismo


@dataclass
class Muro:
    caja: Caja                # el rectángulo dibujado, con su espesor
    eje: Tramo                # su eje, de cruce a cruce
    espesor_dibujado: float
    espesor: float            # el rotulado en el plano de estructura más parecido al dibujado
    perimetral: bool
    rotulo: str | None = None  # «M-1», «M-2»…

    @property
    def largo(self) -> float:
        return math.hypot(self.eje[2] - self.eje[0], self.eje[3] - self.eje[1])

    @property
    def horizontal(self) -> bool:
        return abs(self.eje[3] - self.eje[1]) < TOL


@dataclass
class Recinto:
    nombre: str
    puntos: list[tuple[float, float]]
    area: float
    perimetro: float
    tipo: str  # bano | cocina | logia | estar | dormitorio | otro

    @property
    def humedo(self) -> bool:
        return self.tipo in ("bano", "cocina")


@dataclass
class Vano:
    eje: Tramo
    tipo: str  # ventana | puerta

    @property
    def largo(self) -> float:
        return math.hypot(self.eje[2] - self.eje[0], self.eje[3] - self.eje[1])


@dataclass
class Tuberia:
    red: str  # agua_fria | agua_caliente | alcantarillado | canalizacion
    puntos: list[tuple[float, float]]

    @property
    def largo(self) -> float:
        return LineString(self.puntos).length


@dataclass
class Punto:
    tipo: str  # WC, LAV, DUCHA… | luminaria | enchufe | tablero | shaft
    x: float
    y: float
    rotulo: str | None = None


@dataclass
class Nivel:
    nombre: str
    npt: float
    tipo: str  # piso | subterraneo | cubierta


@dataclass
class Subterraneo:
    muros: list[Muro]
    envolvente: Caja
    proyeccion_torre: Caja | None
    nucleos: list[Caja]
    estacionamientos: list[Caja]
    rotulo: str | None


@dataclass
class Planos:
    carpeta: Path
    archivos: dict[str, str]
    muros: list[Muro]
    recintos: list[Recinto]
    ventanas: list[Vano]
    puertas: list[Vano]
    barandas: list[Tramo]
    tabiques: list[Tramo]
    nucleos: list[tuple[Caja, str | None]]
    peldanos: list[Tramo]
    tuberias: list[Tuberia]
    artefactos: list[Punto]
    shafts: list[Punto]
    luminarias: list[Punto]
    enchufes: list[Punto]
    tableros: list[Punto]
    niveles: list[Nivel]
    envolvente: Caja              # planta bruta, a ejes (incluye pasillos en voladizo)
    caja_muros: Caja              # el rectángulo que encierran los ejes de los muros
    espesor_losa: float | None
    espesores_muro: dict[str, float]
    deptos: list[str]
    notas_estructura: list[str]
    rotulos: dict[str, str]
    subterraneo: Subterraneo | None = None
    avisos: list[str] = field(default_factory=list)

    @property
    def pisos(self) -> list[Nivel]:
        return [n for n in self.niveles if n.tipo == "piso"]

    @property
    def subterraneos(self) -> list[Nivel]:
        return [n for n in self.niveles if n.tipo == "subterraneo"]

    @property
    def cubierta(self) -> Nivel | None:
        return next((n for n in self.niveles if n.tipo == "cubierta"), None)

    @property
    def altura_piso(self) -> float | None:
        p = self.pisos
        if len(p) >= 2:
            return round(p[1].npt - p[0].npt, 3)
        c = self.cubierta
        return round(c.npt - p[0].npt, 3) if p and c else None

    @property
    def altura_subterraneo(self) -> float | None:
        s = sorted(self.subterraneos, key=lambda n: n.npt)
        if len(s) >= 2:
            return round(s[1].npt - s[0].npt, 3)
        return round(self.pisos[0].npt - s[0].npt, 3) if s and self.pisos else None


# --------------------------------------------------------------------------- lectura cruda

def _leer(ruta: Path):
    import ezdxf

    return ezdxf.readfile(ruta).modelspace()


def _pts(e) -> list[tuple[float, float]]:
    return [(round(float(p[0]), 4), round(float(p[1]), 4)) for p in e.get_points()]


def _caja(pts: list[tuple[float, float]]) -> Caja:
    xs, ys = [float(p[0]) for p in pts], [float(p[1]) for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def _pos_texto(e) -> tuple[float, float]:
    _, p1, _ = e.get_placement()
    return (float(p1.x), float(p1.y))


def _textos(msp, capas: tuple[str, ...]) -> list[tuple[str, float, float]]:
    return [(e.dxf.text.strip(), *_pos_texto(e)) for e in msp.query("TEXT") if e.dxf.layer in capas]


def _cerradas(msp, capa: str) -> list[list[tuple[float, float]]]:
    return [_pts(e) for e in msp.query("LWPOLYLINE") if e.dxf.layer == capa and e.closed and len(e) >= 3]


def _lineas(msp, capa: str) -> list[Tramo]:
    return [(round(e.dxf.start.x, 4), round(e.dxf.start.y, 4), round(e.dxf.end.x, 4), round(e.dxf.end.y, 4))
            for e in msp.query("LINE") if e.dxf.layer == capa]


def _num(s: str) -> float:
    return float(s.replace("−", "-").replace("+", "").replace(",", "."))


# --------------------------------------------------------------------------- muros

def _muros(cajas: list[Caja], rotulados: dict[str, float], rotulos_pos: list[tuple[str, float, float]]) -> list[Muro]:
    crudos = []
    for c in cajas:
        dx, dy = c[2] - c[0], c[3] - c[1]
        e = min(dx, dy)
        if dx >= dy:
            y = (c[1] + c[3]) / 2
            eje = (c[0] + e / 2, y, c[2] - e / 2, y)
        else:
            x = (c[0] + c[2]) / 2
            eje = (x, c[1] + e / 2, x, c[3] - e / 2)
        crudos.append((c, tuple(round(float(v), 3) for v in eje), round(float(e), 3)))
    # un muro dibujado encima de otro (el del núcleo, más grueso, sobre el divisorio) cuenta una sola vez
    unicos: list[tuple[Caja, Tramo, float]] = []
    for c, eje, e in sorted(crudos, key=lambda m: -m[2]):
        linea = LineString([eje[:2], eje[2:]])
        tapado = any(box(*o[0]).buffer(TOL).contains(linea) for o in unicos)
        if not tapado:
            unicos.append((c, eje, e))
    xs = [v for _, eje, _ in unicos for v in (eje[0], eje[2])]
    ys = [v for _, eje, _ in unicos for v in (eje[1], eje[3])]
    x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
    grosores = sorted(set(rotulados.values()))
    muros = []
    for c, eje, e in unicos:
        horizontal = abs(eje[3] - eje[1]) < TOL
        borde = (abs(eje[1] - y0) < TOL or abs(eje[1] - y1) < TOL) if horizontal else (
            abs(eje[0] - x0) < TOL or abs(eje[0] - x1) < TOL)
        espesor = min(grosores, key=lambda g: abs(g - e)) if grosores else e
        rot = None
        if rotulos_pos:
            linea = LineString([eje[:2], eje[2:]])
            cerca = min(rotulos_pos, key=lambda r: linea.distance(Point(r[1], r[2])))
            if linea.distance(Point(cerca[1], cerca[2])) < 0.8:
                rot = cerca[0]
        muros.append(Muro(caja=c, eje=eje, espesor_dibujado=e, espesor=espesor, perimetral=bool(borde), rotulo=rot))
    return muros


def _union_largo(tramos: list[Tramo]) -> float:
    if not tramos:
        return 0.0
    return float(unary_union([LineString([t[:2], t[2:]]) for t in tramos]).length)


def largo_muros(muros: list[Muro], *, perimetral: bool) -> float:
    """Metros de eje de los muros perimetrales (o de los interiores), sin contar dos veces lo que se traslapa."""
    return round(_union_largo([m.eje for m in muros if m.perimetral == perimetral]), 3)


# --------------------------------------------------------------------------- recintos y tabiques

def _tipo_recinto(nombre: str) -> str:
    n = nombre.lower()
    if n.startswith("baño") or n.startswith("bano"):
        return "bano"
    if "cocina" in n:
        return "cocina"
    if "logia" in n or "acceso" in n:
        return "logia"
    if "dorm" in n:
        return "dormitorio"
    if "estar" in n or "comedor" in n or "living" in n:
        return "estar"
    return "otro"


def _recintos(poligonos, textos) -> list[Recinto]:
    nombres = [t for t in textos if "m²" not in t[0] and not t[0].upper().startswith(("DEPTO", "PLANTA", "SUPERFICIE"))
               and len(t[0]) > 1]
    recintos = []
    for pts in poligonos:
        pol = Polygon(pts)
        dentro = [t[0] for t in nombres if pol.contains(Point(t[1], t[2]))]
        nombre = dentro[0] if dentro else "Recinto"
        recintos.append(Recinto(nombre=nombre, puntos=pts, area=round(pol.area, 3),
                                perimetro=round(pol.length, 3), tipo=_tipo_recinto(nombre)))
    return recintos


def _tabiques(recintos: list[Recinto], muros: list[Muro]) -> list[Tramo]:
    """Los bordes de los recintos que no caen sobre un muro de hormigón: eso es tabique."""
    if not recintos:
        return []
    bordes = unary_union([Polygon(r.puntos).exterior for r in recintos])
    hormigon = unary_union([box(*m.caja).buffer(TOL) for m in muros]) if muros else None
    resto = bordes.difference(hormigon) if hormigon is not None else bordes
    tramos: list[Tramo] = []
    for g in getattr(resto, "geoms", [resto]):
        c = list(g.coords)
        for a, b in zip(c, c[1:]):
            if math.hypot(b[0] - a[0], b[1] - a[1]) > 0.05:
                tramos.append((round(a[0], 3), round(a[1], 3), round(b[0], 3), round(b[1], 3)))
    return _fundir(tramos)


def _fundir(tramos: list[Tramo]) -> list[Tramo]:
    """Une los tramos colineales que se tocan, para que cada tabique sea una sola pieza."""
    horiz: dict[float, list[tuple[float, float]]] = {}
    vert: dict[float, list[tuple[float, float]]] = {}
    otros: list[Tramo] = []
    for x0, y0, x1, y1 in tramos:
        if abs(y1 - y0) < 1e-6:
            horiz.setdefault(round(y0, 3), []).append((min(x0, x1), max(x0, x1)))
        elif abs(x1 - x0) < 1e-6:
            vert.setdefault(round(x0, 3), []).append((min(y0, y1), max(y0, y1)))
        else:
            otros.append((x0, y0, x1, y1))

    def unir(tr):
        tr = sorted(tr)
        res = [list(tr[0])]
        for a, b in tr[1:]:
            if a <= res[-1][1] + 1e-6:
                res[-1][1] = max(res[-1][1], b)
            else:
                res.append([a, b])
        return res

    salida = list(otros)
    for y, tr in horiz.items():
        salida += [(a, y, b, y) for a, b in unir(tr)]
    for x, tr in vert.items():
        salida += [(x, a, x, b) for a, b in unir(tr)]
    return salida


# --------------------------------------------------------------------------- vanos

def _sobre_eje(t: Tramo, muros: list[Muro]) -> bool:
    linea = LineString([t[:2], t[2:]])
    return any(LineString([m.eje[:2], m.eje[2:]]).buffer(0.005).contains(linea) for m in muros)


def _puertas(msp, muros: list[Muro]) -> list[Vano]:
    puertas = []
    ejes = [LineString([m.eje[:2], m.eje[2:]]) for m in muros]
    for a in msp.query("ARC"):
        if a.dxf.layer != "A-PUERTA":
            continue
        c, r = a.dxf.center, a.dxf.radius
        eje = next((e for e in ejes if e.distance(Point(c.x, c.y)) < TOL), None)
        if eje is None:
            continue
        (ax, ay), (bx, by) = eje.coords[0], eje.coords[-1]
        for ang in (a.dxf.start_angle, a.dxf.end_angle):
            p = (c.x + r * math.cos(math.radians(ang)), c.y + r * math.sin(math.radians(ang)))
            # el otro extremo del vano cae sobre la misma recta del muro (aunque el dibujo lo pase del extremo)
            colineal = abs((bx - ax) * (p[1] - ay) - (by - ay) * (p[0] - ax)) / max(eje.length, 1e-9) < TOL
            if colineal:
                q = eje.interpolate(eje.project(Point(p)))
                if math.hypot(q.x - c.x, q.y - c.y) > 0.3:
                    puertas.append(Vano(eje=(round(c.x, 3), round(c.y, 3), round(q.x, 3), round(q.y, 3)), tipo="puerta"))
                break
    return puertas


# --------------------------------------------------------------------------- corte

_NPT = re.compile(r"^(PISO|NIVEL|CUBIERTA)\s*(-?\d+)?\s+NPT\s*([+\-−±]?\d+[.,]\d+)", re.I)


def _niveles(textos) -> list[Nivel]:
    niveles = []
    for t, _x, _y in textos:
        m = _NPT.match(t)
        if not m:
            continue
        clase, numero, npt = m.group(1).upper(), m.group(2), _num(m.group(3).replace("±", ""))
        if clase == "CUBIERTA":
            niveles.append(Nivel("Cubierta", npt, "cubierta"))
        elif clase == "NIVEL" or npt < 0:
            niveles.append(Nivel(f"Subterráneo {numero}" if numero else "Subterráneo", npt, "subterraneo"))
        else:
            niveles.append(Nivel(f"Piso {numero}", npt, "piso"))
    return sorted(niveles, key=lambda n: n.npt)


# --------------------------------------------------------------------------- juego completo

def _buscar(carpeta: Path, prefijo: str) -> Path | None:
    return next(iter(sorted(carpeta.glob(f"{prefijo}*.dxf"))), None)


def leer_planos(carpeta: str | Path) -> Planos:
    carpeta = Path(carpeta)
    avisos: list[str] = []
    rutas = {k: _buscar(carpeta, p) for k, p in {
        "planta": "ARQ-01", "subterraneo": "ARQ-02", "corte": "ARQ-03", "estructura": "EST-01",
        "sanitario": "SAN-01", "electrico": "ELE-01"}.items()}
    if rutas["planta"] is None:
        raise FileNotFoundError(f"No hay planta de arquitectura (ARQ-01*.dxf) en {carpeta}.")
    arq = _leer(rutas["planta"])

    # estructura: espesores rotulados y notas
    rotulados: dict[str, float] = {}
    rotulos_pos: list[tuple[str, float, float]] = []
    espesor_losa, notas = None, []
    cajas_est: list[Caja] = []
    if rutas["estructura"]:
        est = _leer(rutas["estructura"])
        cajas_est = [_caja(p) for p in _cerradas(est, "E-MURO")]
        for t, x, y in _textos(est, ("E-TEXTO", "E-LOSA")):
            m = re.match(r"^(M-\d+)\s+e=(\d+(?:[.,]\d+)?)", t)
            if m:
                rotulados[m.group(1)] = round(_num(m.group(2)) / 100, 3)
                rotulos_pos.append((m.group(1), x, y))
            m = re.match(r"^L-\d+\s+e=(\d+(?:[.,]\d+)?)\s*cm", t)
            if m and espesor_losa is None:
                espesor_losa = round(_num(m.group(1)) / 100, 3)
            if re.match(r"^\d+\.\s", t):
                notas.append(t)
    else:
        avisos.append("No hay plano de estructura: los espesores salen del dibujo de arquitectura.")

    cajas = cajas_est or [_caja(p) for p in _cerradas(arq, "A-MURO-HA")]
    muros = _muros(cajas, rotulados, rotulos_pos)
    xs = [v for m in muros for v in (m.eje[0], m.eje[2])]
    ys = [v for m in muros for v in (m.eje[1], m.eje[3])]
    caja_muros = (min(xs), min(ys), max(xs), max(ys))

    textos_arq = _textos(arq, ("A-TEXTO",))
    recintos = _recintos(_cerradas(arq, "A-TABIQUE"), textos_arq)
    tabiques = _tabiques(recintos, muros)
    deptos = [t[0] for t in textos_arq if t[0].upper().startswith("DEPTO")]

    lineas_v = _lineas(arq, "A-VENTANA")
    perimetrales = [m for m in muros if m.perimetral]
    ventanas = [Vano(eje=t, tipo="ventana") for t in lineas_v if _sobre_eje(t, perimetrales)]
    dentro = unary_union([box(*m.caja).buffer(TOL) for m in muros])
    barandas = [t for t in lineas_v if not dentro.contains(LineString([t[:2], t[2:]]))]
    puertas = _puertas(arq, muros)

    ex = [caja_muros[0], caja_muros[2]] + [v for t in barandas for v in (t[0], t[2])]
    ey = [caja_muros[1], caja_muros[3]] + [v for t in barandas for v in (t[1], t[3])]
    envolvente = (min(ex), min(ey), max(ex), max(ey))

    textos_nucleo = _textos(arq, ("A-NUCLEO",))
    nucleos = []
    for p in _cerradas(arq, "A-NUCLEO"):
        pol = Polygon(p)
        rot = next((t[0] for t in textos_nucleo if pol.contains(Point(t[1], t[2]))), None)
        nucleos.append((_caja(p), rot))
    peldanos = _lineas(arq, "A-NUCLEO")

    # corte
    niveles: list[Nivel] = []
    if rutas["corte"]:
        niveles = _niveles(_textos(_leer(rutas["corte"]), ("A-TEXTO",)))
    if not niveles:
        avisos.append("No hay corte con niveles (NPT): no se puede levantar el edificio.")

    # instalaciones
    tuberias, artefactos, shafts = [], [], []
    if rutas["sanitario"]:
        san = _leer(rutas["sanitario"])
        redes = {"S-AP-FRIA": "agua_fria", "S-AP-CAL": "agua_caliente", "S-ALC": "alcantarillado"}
        for e in san.query("LWPOLYLINE"):
            if e.dxf.layer in redes and len(e) >= 2:
                tuberias.append(Tuberia(red=redes[e.dxf.layer], puntos=_pts(e)))
        rot_art = _textos(san, ("S-ARTEF",))
        for c in san.query("CIRCLE"):
            if c.dxf.layer != "S-ARTEF":
                continue
            x, y = float(c.dxf.center.x), float(c.dxf.center.y)
            cerca = min(rot_art, key=lambda t: math.hypot(t[1] - x, t[2] - y), default=None)
            artefactos.append(Punto(tipo=cerca[0] if cerca else "ARTEFACTO", x=round(x, 3), y=round(y, 3)))
        for p in _cerradas(san, "S-TEXTO"):
            c = _caja(p)
            if max(c[2] - c[0], c[3] - c[1]) <= 1.0:
                shafts.append(Punto(tipo="shaft", x=round((c[0] + c[2]) / 2, 3), y=round((c[1] + c[3]) / 2, 3), rotulo="SH"))
    luminarias, enchufes, tableros = [], [], []
    if rutas["electrico"]:
        ele = _leer(rutas["electrico"])
        for c in ele.query("CIRCLE"):
            p = Punto(tipo="", x=round(float(c.dxf.center.x), 3), y=round(float(c.dxf.center.y), 3))
            if c.dxf.layer == "EL-ALUMB":
                p.tipo = "luminaria"
                luminarias.append(p)
            elif c.dxf.layer == "EL-ENCH":
                p.tipo = "enchufe"
                enchufes.append(p)
        rot_td = [t for t in _textos(ele, ("EL-TEXTO",)) if t[0].upper().startswith("TD-")]
        for p in _cerradas(ele, "EL-TABL"):
            c = _caja(p)
            x, y = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2
            cerca = min(rot_td, key=lambda t: math.hypot(t[1] - x, t[2] - y), default=None)
            tableros.append(Punto(tipo="tablero", x=round(x, 3), y=round(y, 3), rotulo=cerca[0] if cerca else None))
        for t in _lineas(ele, "EL-CIRC"):
            tuberias.append(Tuberia(red="canalizacion", puntos=[t[:2], t[2:]]))

    # subterráneo
    sub = None
    if rutas["subterraneo"]:
        s = _leer(rutas["subterraneo"])
        ms = _muros([_caja(p) for p in _cerradas(s, "A-MURO-HA")], rotulados, [])
        sx = [v for m in ms for v in (m.eje[0], m.eje[2])]
        sy = [v for m in ms for v in (m.eje[1], m.eje[3])]
        torre = next((_caja(p) for p in _cerradas(s, "A-EJES")), None)
        rot = next((t[0] for t in _textos(s, ("A-TEXTO",)) if t[0].upper().startswith("PLANTA")), None)
        sub = Subterraneo(muros=ms, envolvente=(min(sx), min(sy), max(sx), max(sy)), proyeccion_torre=torre,
                          nucleos=[_caja(p) for p in _cerradas(s, "A-NUCLEO")],
                          estacionamientos=[_caja(p) for p in _cerradas(s, "A-ESTAC")], rotulo=rot)

    rotulos = {}
    marco = _textos(arq, ("A-MARCO",))
    claves = {"PROYECTO", "UBICACIÓN", "MANDANTE", "ARQUITECTURA", "CÁLCULO", "LÁMINA", "ESCALA", "FECHA", "CÓDIGO"}
    for t, x, y in marco:
        if t.upper() in claves:
            valor = min((o for o in marco if o[0] != t and abs(o[2] - y) < 0.3 and o[1] > x), key=lambda o: o[1], default=None)
            if valor:
                rotulos[t.lower()] = valor[0]

    return Planos(
        carpeta=carpeta, archivos={k: v.name for k, v in rutas.items() if v}, muros=muros, recintos=recintos,
        ventanas=ventanas, puertas=puertas, barandas=barandas, tabiques=tabiques, nucleos=nucleos, peldanos=peldanos,
        tuberias=tuberias, artefactos=artefactos, shafts=shafts, luminarias=luminarias, enchufes=enchufes,
        tableros=tableros, niveles=niveles, envolvente=envolvente, caja_muros=caja_muros, espesor_losa=espesor_losa,
        espesores_muro=rotulados, deptos=deptos, notas_estructura=notas, rotulos=rotulos, subterraneo=sub, avisos=avisos,
    )


def medidas(p: Planos) -> dict[str, dict[str, Any]]:
    """Lo que el juego de planos mide, con el mismo código que usa la hoja «Parámetros» del presupuesto
    y una frase que dice cómo se midió. Lo que el plano no permite medir no aparece."""
    m: dict[str, dict[str, Any]] = {}

    def pon(codigo: str, valor: float | None, como: str, decimales: int = 2) -> None:
        if valor is not None:
            m[codigo] = {"valor": round(valor, decimales), "como": como}

    e = p.envolvente
    pon("L", e[2] - e[0], "largo de la planta, de eje a eje (planta de arquitectura)")
    pon("W", e[3] - e[1], "ancho de la planta, de eje a eje, con el pasillo en voladizo si lo hay")
    pon("a_planta", (e[2] - e[0]) * (e[3] - e[1]), "largo por ancho de la planta bruta")
    if p.niveles:
        pon("pisos", len(p.pisos), "niveles «PISO n» rotulados en el corte", 0)
        pon("subt", len(p.subterraneos), "niveles bajo el ±0,00 rotulados en el corte", 0)
        pon("h_piso", p.altura_piso, "diferencia entre dos NPT seguidos del corte")
        if p.subterraneos:
            pon("h_subt", p.altura_subterraneo, "diferencia entre los NPT de los subterráneos en el corte")
    pon("e_losa", p.espesor_losa, "rótulo de las losas en el plano de estructura")
    perim = [x for x in p.muros if x.perimetral]
    inter = [x for x in p.muros if not x.perimetral]
    if perim:
        pon("e_ext", max(set(x.espesor for x in perim), key=[x.espesor for x in perim].count),
            "espesor rotulado de los muros perimetrales (plano de estructura)")
        pon("fach", largo_muros(p.muros, perimetral=True), "suma de los ejes de los muros perimetrales de hormigón")
    if inter:
        esp = [x.espesor for x in inter]
        pon("e_int", min(e for e in set(esp) if esp.count(e) == max(esp.count(v) for v in set(esp))),
            "espesor rotulado más frecuente de los muros interiores (plano de estructura)")
        pon("m_int", largo_muros(p.muros, perimetral=False),
            "suma de los ejes de los muros interiores de hormigón dibujados, sin contar dos veces los que se traslapan")
    if p.recintos:
        pon("tab", _union_largo(p.tabiques), "bordes de los recintos que no caen sobre un muro de hormigón")
        pon("a_hum", sum(r.area for r in p.recintos if r.humedo), "superficie de los recintos rotulados Baño y Cocina")
        pon("a_seca", sum(r.area for r in p.recintos if not r.humedo), "superficie del resto de los recintos")
        pon("per_bano", sum(r.perimetro for r in p.recintos if r.tipo == "bano"), "perímetro de los recintos rotulados Baño")
        pon("banos_piso", sum(1 for r in p.recintos if r.tipo == "bano"), "recintos rotulados Baño en la planta tipo", 0)
        pon("dorm_piso", sum(1 for r in p.recintos if r.tipo == "dormitorio"), "recintos rotulados Dormitorio en la planta tipo", 0)
    if p.deptos:
        pon("u_piso", len(p.deptos), "rótulos «DEPTO» de la planta tipo", 0)
    c = p.caja_muros
    fuera = (e[2] - e[0]) * (e[3] - e[1]) - (c[2] - c[0]) * (c[3] - c[1])
    if fuera > 0.5:
        pon("a_pasillo", fuera, "planta bruta menos el rectángulo que encierran los muros (pasillo exterior en voladizo)")
    if p.subterraneo:
        s = p.subterraneo.envolvente
        pon("a_subt", (s[2] - s[0]) * (s[3] - s[1]), "largo por ancho del subterráneo, de eje a eje")
        pon("p_subt", largo_muros(p.subterraneo.muros, perimetral=True), "suma de los ejes de los muros perimetrales del subterráneo")
    return m
