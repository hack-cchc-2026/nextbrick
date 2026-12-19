"""Vista 3D (axonométrica) para quien no lee planos: el lote, el volumen donde se puede construir,
las rasantes como planos inclinados y la vivienda como una caja con sus pisos y ventanas.

Se mira desde la calle, un poco desde arriba y de lado, de modo que la fachada de frente queda hacia
quien mira. Lo que no cumple va en rojo; lo que queda por confirmar (rasantes del art. 6.2.9), en ámbar.
Las caras se dibujan de atrás hacia adelante (orden del pintor), así que no hace falta un motor 3D.

`dibujar_isometrico(ev)` devuelve el SVG como texto. Mismas reglas que la planta: el <svg> raíz lleva
solo `viewBox`, el lienzo es transparente y la tinta va por `currentColor` (ver `estilo`).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from shapely.geometry import LineString, Polygon, box
from shapely.geometry.base import BaseGeometry

from . import estilo as E
from .escena import VEREDICTO_TXT, Escena, construir
from .formato import m as fm
from .formato import num_es
from .geometria import Marco, partes
from .modelos import Normativa
from .motor import Evaluacion
from .verificar import REGIMEN_TXT

Punto3 = tuple[float, float, float]

ANCHO = 1000.0
ALTO_ESCENA_MAX = 620.0
MARGEN = 28.0
ALTO_CABEZA = 70.0
ELEVACION = math.radians(32.0)
AZIMUT = math.radians(30.0)
PASO_TROZO = 2.5  # m: las caras grandes se trozan para que el orden del pintor funcione
ALTURA_NOMINAL = 6.0  # si la VIT no informa su altura (se rotula «sin dato»)
COLOR_VEREDICTO = {"cabe": E.PLANO, "cabe_con_complementos": E.ALERTA, "cabe_sujeto_a_confirmacion": "#8FB0F0",
                   "faltan_datos": E.GRIS, "no_cabe": E.TERRACOTA}
TEXTO_VEREDICTO = {"cabe": "#FFFFFF", "cabe_con_complementos": E.GRAFITO, "cabe_sujeto_a_confirmacion": E.GRAFITO,
                   "faltan_datos": "#FFFFFF", "no_cabe": "#FFFFFF"}
VENTANA = "#EAF1FD"


# --------------------------------------------------------------------------- modelo 3D


@dataclass
class _Req:
    lado: str
    p0: tuple[float, float]  # mundo
    p1: tuple[float, float]
    es_frente: bool
    grados: float | None
    desfase: float
    adosado: bool


@dataclass
class _Modelo:
    regimen: str
    regimen_txt: str
    veredicto: str
    marco: Marco
    lote: Polygon
    calle: Polygon
    eje: LineString
    antejardin: BaseGeometry
    franja: BaseGeometry
    edificable: BaseGeometry
    huella: Polygon
    huella_ok: bool
    vanos: list[bool | None]
    h: float
    h_dato: bool
    pisos: int
    hp: float
    hlim: float | None
    hlim_txt: str
    reqs: list[_Req]
    fallas: list[tuple[str, str, BaseGeometry]]  # (id, título, geometría mundo)
    falla_altura: bool
    rasante_estado: str | None
    adosamientos: list[LineString]
    contexto: Any = None  # entorno OSM (metros del lote) o None


def _chequeo(chs: list[dict[str, Any]], id: str) -> dict[str, Any] | None:
    return next((c for c in chs if c.get("id") == id), None)


def _altura_629(chs: list[dict[str, Any]], alt_adosamiento: list[float], pisos: int, hp: float,
                normativa: Normativa | None) -> tuple[float | None, str]:
    """Altura que permite el art. 6.2.9: la de su tope de pisos (tabla de adosamiento por pisos)."""
    alt = _chequeo(chs, "altura_maxima")
    tope = alt.get("limite") if alt and alt.get("unidad") == "pisos" else None
    r = normativa.regimen_6_2_9 if normativa is not None else None
    if r is not None:
        tope = tope or r.pisos_max_hasta_4_unidades
        h = r.adosamiento.altura_permitida(int(tope)) if tope else None
    elif alt_adosamiento and (tope is None or pisos >= tope):
        h = max(alt_adosamiento)  # la tabla da la altura para los pisos de la VIT, que son el tope
    elif tope:
        h = tope * hp
    else:
        h = None
    if h is None:
        return None, "sin tope de altura conocido"
    return h, f"tope art. 6.2.9: {num_es(tope, 0)} pisos ({fm(h)})" if tope else f"tope art. 6.2.9: {fm(h)}"


def _modelo(ev: Evaluacion | Escena, normativa: Normativa | None, contexto: Any = True) -> _Modelo:
    if isinstance(ev, Evaluacion):
        esc = construir(ev, contexto=contexto)
        e = ev.emplazamiento
        v = ev.verificacion
        vit = v.vit
        h_raw = e.altura_m
        pisos_raw, hp_raw = vit.pisos, vit.altura_piso_m
        vanos = list(e.con_vano)
        reqs = [_Req(r.lado, r.p0, r.p1, r.es_frente, r.rasante_grados, r.rasante_desfase_m, e.adosado(r.arista))
                for r in e.requisitos]
        alt_ados = [r.adosamiento["altura_max_m"] for r in e.requisitos
                    if r.adosamiento and r.adosamiento.get("altura_max_m") is not None]
        zona = v.zona
        lim_general = ("sin_zona", None) if zona is None else \
            ("m", zona.altura_max_m) if zona.altura_max_m is not None else \
            ("pisos", zona.altura_max_pisos) if zona.altura_max_pisos is not None else ("sin_dato", None)
    elif isinstance(ev, Escena):
        esc = ev
        res = esc.resultado
        emp = res.get("emplazamiento") or {}
        h_raw = esc.cortes[0].altura if esc.cortes else None
        pisos_raw, hp_raw = None, None
        n = len(esc.huella.exterior.coords) - 1
        vanos = [None] * n
        lpts = [tuple(p) for p in res.get("lote_poligono") or list(esc.lote.exterior.coords)[:-1]]
        reqs, alt_ados = [], []
        for ra in emp.get("retiros_por_arista") or []:
            i = ra["arista"]
            for j in ra.get("fachadas_vit") or []:
                if 0 <= j < n and ra.get("con_vano") is not None and vanos[j] is None:
                    vanos[j] = ra["con_vano"]
            es_frente = ra.get("lado") == "frente"
            desfase = (esc.ancho_calle or 0.0) / 2 if es_frente else 0.0
            reqs.append(_Req(ra.get("lado", ""), lpts[i], lpts[(i + 1) % len(lpts)], es_frente,
                             ra.get("rasante_grados"), desfase, bool(ra.get("adosado"))))
        dist = _chequeo(esc.chequeos, "distanciamientos") or {}
        for d in (dist.get("detalle") or {}).values():
            a = (d or {}).get("adosamiento") or {}
            if a.get("altura_max_m") is not None:
                alt_ados.append(a["altura_max_m"])
        alt = _chequeo(esc.chequeos, "altura_maxima") or {}
        lim = alt.get("limite")
        lim_general = (alt.get("unidad") or "m", lim) if lim is not None else \
            ("sin_dato", None) if alt.get("estado") == "sin_dato" else ("sin_zona", None)
    else:
        raise TypeError("dibujar_isometrico() dibuja un solo régimen: pasa ev.general o ev.art_6_2_9, no la evaluación «ambos».")

    h_dato = h_raw is not None and h_raw > 0
    # Sin altura publicada se dibuja una altura ESTIMADA (pisos × altura de piso, o 2,6 m por piso), solo
    # para el dibujo y rotulada así: ningún chequeo la usa.
    h = float(h_raw) if h_dato else (pisos_raw * (hp_raw or 2.6) if pisos_raw else ALTURA_NOMINAL)
    pisos = int(pisos_raw) if pisos_raw else max(1, round(h / 2.6))
    hp = float(hp_raw) if hp_raw else h / pisos
    chs = esc.chequeos
    if esc.regimen == "art_6_2_9":
        hlim, hlim_txt = _altura_629(chs, alt_ados, pisos, hp, normativa)
    elif lim_general[0] == "m":
        hlim, hlim_txt = float(lim_general[1]), f"altura máxima {fm(lim_general[1])}"
    elif lim_general[0] == "pisos":
        hlim = lim_general[1] * hp
        hlim_txt = f"altura máxima {num_es(lim_general[1], 0)} pisos (≈ {fm(hlim, 1)})"
    elif lim_general[0] == "sin_dato":
        hlim, hlim_txt = None, "sin límite de altura informado"
    else:
        hlim, hlim_txt = None, "altura máxima sin dato (no se conoce la zona)"
    titulos = {c["id"]: c.get("titulo", c["id"]) for c in chs}
    fallas = [(cid, titulos.get(cid, cid), g) for cid, g in esc.fallas if cid != "rasante"]
    alt = _chequeo(chs, "altura_maxima")
    ras = _chequeo(chs, "rasante")
    return _Modelo(
        regimen=esc.regimen, regimen_txt=REGIMEN_TXT.get(esc.regimen, esc.regimen_txt), veredicto=esc.veredicto,
        marco=esc.marco, lote=esc.lote, calle=esc.calle, eje=esc.eje_calle, antejardin=esc.antejardin,
        franja=esc.franja, edificable=esc.edificable, huella=esc.huella, huella_ok=esc.huella_ok, vanos=vanos,
        h=h, h_dato=h_dato, pisos=pisos, hp=hp, hlim=hlim, hlim_txt=hlim_txt, reqs=reqs, fallas=fallas,
        falla_altura=bool(alt and alt.get("estado") == "no_cumple"), rasante_estado=ras.get("estado") if ras else None,
        adosamientos=list(esc.adosamientos),
        contexto=getattr(esc, "contexto", None) if contexto else None,
    )


# --------------------------------------------------------------------------- proyección y primitivas


@dataclass
class _Prim:
    tipo: str  # "poli" | "linea"
    pts: list[Punto3]
    attrs: str


@dataclass
class _Unidad:
    clase: str
    titulo: str | None
    prims: list[_Prim]
    prof: float = 0.0
    orden: int = 0
    extra: str = ""  # atributos extra del <g>
    capa: float = 1.0  # 0 detrás de la vivienda, 1 muros, 1.5 techo, 2 delante (vidrio del volumen, rasantes de cara)


@dataclass
class _Vista:
    beta: float
    k: float = 1.0
    ox: float = 0.0
    oy: float = 0.0

    def plano(self, x: float, y: float, z: float) -> tuple[float, float]:
        cb, sb = math.cos(self.beta), math.sin(self.beta)
        sx = x * cb - y * sb
        sy = -(z * math.cos(ELEVACION) + (x * sb + y * cb) * math.sin(ELEVACION))
        return sx, sy

    def px(self, p: Punto3) -> tuple[float, float]:
        sx, sy = self.plano(*p)
        return self.ox + self.k * sx, self.oy + self.k * sy

    def prof(self, p: Punto3) -> float:
        """Distancia a la cámara a lo largo de la mirada (mayor = más lejos)."""
        x, y, z = p
        return (x * math.sin(self.beta) + y * math.cos(self.beta)) * math.cos(ELEVACION) - z * math.sin(ELEVACION)

    def hacia_camara(self, n: Punto3) -> float:
        """Producto con la dirección hacia la cámara: > 0 si la cara con normal `n` se ve de frente."""
        cb, sb, ce, se = math.cos(self.beta), math.sin(self.beta), math.cos(ELEVACION), math.sin(ELEVACION)
        return -n[0] * sb * ce - n[1] * cb * ce + n[2] * se

    def visible(self, nx: float, ny: float) -> bool:
        """¿Una pared vertical con normal exterior (nx, ny) mira hacia la cámara?"""
        return nx * math.sin(self.beta) + ny * math.cos(self.beta) < -1e-9


def _poli(pts: list[Punto3], fill: str, op: float = 1.0, stroke: str | None = None, sw: float = 1.0,
          sop: float = 1.0, dash: str | None = None, clase: str | None = None) -> _Prim:
    a = [f'fill="{fill}"']
    if op < 1:
        a.append(f'fill-opacity="{E.f(op)}"')
    if stroke == "tinta":
        a.append('class="nb-ln' + (f" {clase}" if clase else "") + '"')
        a.append(f'stroke-width="{E.f(sw)}"')
    elif stroke:
        a.append(f'stroke="{stroke}" stroke-width="{E.f(sw)}"')
        if clase:
            a.append(f'class="{clase}"')
    else:
        a.append('stroke="none"')
        if clase:
            a.append(f'class="{clase}"')
    if stroke and sop < 1:
        a.append(f'stroke-opacity="{E.f(sop)}"')
    if dash:
        a.append(f'stroke-dasharray="{dash}"')
    a.append('stroke-linejoin="round"')
    return _Prim("poli", pts, " ".join(a))


def _linea(pts: list[Punto3], stroke: str = "tinta", sw: float = 1.0, sop: float = 1.0, dash: str | None = None,
           clase: str | None = None) -> _Prim:
    a = ['fill="none"']
    if stroke == "tinta":
        a.append('class="nb-ln' + (f" {clase}" if clase else "") + '"')
    else:
        a.append(f'stroke="{stroke}"')
        if clase:
            a.append(f'class="{clase}"')
    a.append(f'stroke-width="{E.f(sw)}"')
    if sop < 1:
        a.append(f'stroke-opacity="{E.f(sop)}"')
    if dash:
        a.append(f'stroke-dasharray="{dash}"')
    a.append('stroke-linecap="round"')
    return _Prim("linea", pts, " ".join(a))


def _mezcla(c1: str, c2: str, t: float) -> str:
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02X}" for x, y in zip(a, b))


def _anillos(g: BaseGeometry) -> list[list[tuple[float, float]]]:
    return [list(p.exterior.coords)[:-1] for p in partes(g) if isinstance(p, Polygon) and p.area > 1e-6]


def _orientacion(pts: list[tuple[float, float]]) -> float:
    return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1])) / 2


def _normal_ext(p0, p1, signo: float) -> tuple[float, float]:
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    lg = math.hypot(dx, dy) or 1.0
    n = (dy / lg, -dx / lg)  # antihorario: normal derecha
    return n if signo >= 0 else (-n[0], -n[1])


def _trozos_arista(p0, p1, paso: float = PASO_TROZO) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    lg = math.dist(p0, p1)
    n = max(1, math.ceil(lg / paso))
    return [((p0[0] + (p1[0] - p0[0]) * i / n, p0[1] + (p1[1] - p0[1]) * i / n),
             (p0[0] + (p1[0] - p0[0]) * (i + 1) / n, p0[1] + (p1[1] - p0[1]) * (i + 1) / n)) for i in range(n)]


def _trozos_poligono(g: BaseGeometry, a: tuple[float, float], u: tuple[float, float], largo: float,
                     paso: float = PASO_TROZO) -> list[Polygon]:
    """Corta `g` en franjas perpendiculares a la dirección `u` (desde `a`), de `paso` de ancho."""
    n = max(1, math.ceil(largo / paso))
    w = (-u[1], u[0])
    grande = 1e4
    out = []
    for i in range(n):
        t0 = -grande if i == 0 else largo * i / n
        t1 = grande if i == n - 1 else largo * (i + 1) / n
        banda = Polygon([(a[0] + u[0] * t0 - w[0] * grande, a[1] + u[1] * t0 - w[1] * grande),
                         (a[0] + u[0] * t1 - w[0] * grande, a[1] + u[1] * t1 - w[1] * grande),
                         (a[0] + u[0] * t1 + w[0] * grande, a[1] + u[1] * t1 + w[1] * grande),
                         (a[0] + u[0] * t0 + w[0] * grande, a[1] + u[1] * t0 + w[1] * grande)])
        out.extend(p for p in partes(g.intersection(banda)) if isinstance(p, Polygon) and p.area > 1e-6)
    return out


# --------------------------------------------------------------------------- construcción de la escena 3D


@dataclass
class _Plano:
    """Rasante de un deslinde en el marco: z = z0 + d·tan α, con d la distancia hacia adentro del lote."""

    a: tuple[float, float]
    u: tuple[float, float]
    n_in: tuple[float, float]
    largo: float
    z0: float
    tan: float
    grados: float
    lado: str

    def z(self, x: float, y: float) -> float:
        d = (x - self.a[0]) * self.n_in[0] + (y - self.a[1]) * self.n_in[1]
        return self.z0 + d * self.tan

    def suelo_hasta(self, z: float) -> Polygon:
        """Franja del suelo (en el marco) donde el plano está bajo la altura z."""
        d = (z - self.z0) / self.tan
        a, u, n = self.a, self.u, self.n_in
        ext = 1e3  # el plano sigue más allá de los extremos del deslinde; el lote lo recorta
        p0 = (a[0] - u[0] * ext, a[1] - u[1] * ext)
        p1 = (a[0] + u[0] * (self.largo + ext), a[1] + u[1] * (self.largo + ext))
        return Polygon([p0, p1, (p1[0] + n[0] * d, p1[1] + n[1] * d), (p0[0] + n[0] * d, p0[1] + n[1] * d)])


def _planos(md: _Modelo) -> list[_Plano]:
    out = []
    lote_pts = list(md.marco.a_marco(md.lote).exterior.coords)[:-1]
    signo = _orientacion(lote_pts)
    for r in md.reqs:
        if r.grados is None or r.adosado or r.grados >= 89.9 or r.grados <= 0:
            continue
        a = md.marco.punto_a_marco(*r.p0)
        b = md.marco.punto_a_marco(*r.p1)
        lg = math.dist(a, b)
        if lg < 1e-6:
            continue
        u = ((b[0] - a[0]) / lg, (b[1] - a[1]) / lg)
        n_ext = _normal_ext(a, b, signo)
        tan = math.tan(math.radians(r.grados))
        out.append(_Plano(a, u, (-n_ext[0], -n_ext[1]), lg, r.desfase * tan, tan, r.grados, r.lado))
    return out


def _prisma(pol2: Polygon, z0: float | _Plano, z1: float, vista: _Vista, fill: str, op: float, stroke: str,
            clase: str, titulo: str, sw: float = 1.6) -> list[_Unidad]:
    """Volumen de base `pol2` (marco) entre z0 (número o plano inclinado) y z1: caras visibles y tapa."""
    pts = list(pol2.exterior.coords)[:-1]
    signo = _orientacion(pts)

    def zb(p) -> float:
        return min(max(z0.z(*p), 0.0), z1) if isinstance(z0, _Plano) else z0

    unidades = []
    for p, q in zip(pts, pts[1:] + pts[:1]):
        nx, ny = _normal_ext(p, q, signo)
        if not vista.visible(nx, ny) or math.dist(p, q) < 1e-6:
            continue
        cara = [(p[0], p[1], zb(p)), (q[0], q[1], zb(q)), (q[0], q[1], z1), (p[0], p[1], z1)]
        unidades.append(_Unidad(clase, titulo, [_poli(cara, fill, op, stroke, sw, 0.9)]))
    unidades.append(_Unidad(clase, titulo, [_poli([(x, y, z1) for x, y in pts], fill, op, stroke, sw, 0.9)]))
    if isinstance(z0, _Plano):  # la cara inferior, sobre el plano de la rasante
        unidades.append(_Unidad(clase, titulo, [_poli([(x, y, zb((x, y))) for x, y in pts], fill, op * 0.7, stroke, 1.0, 0.7)]))
    return unidades


def _escena3d(md: _Modelo, vista: _Vista) -> tuple[list[_Unidad], list[_Unidad], list[_Unidad], dict[str, Any]]:
    """(suelo, unidades ordenables, marcas encima, anclas para rótulos)."""
    mc = md.marco
    suelo: list[_Unidad] = []
    anclas: dict[str, Any] = {}

    def z0(g: BaseGeometry, fill: str, op: float, clase: str, titulo: str, stroke: str | None = None,
           sw: float = 1.0, dash: str | None = None) -> None:
        prims = [_poli([(x, y, 0.0) for x, y in anillo], fill, op, stroke, sw, 1.0, dash) for anillo in _anillos(g)]
        if prims:
            suelo.append(_Unidad(clase, titulo, prims))

    calle_m = mc.a_marco(md.calle)
    z0(calle_m, E.CALLE, 1.0, "nb-iso-calle", "Calle")
    eje = list(mc.a_marco(md.eje).coords)
    suelo.append(_Unidad("nb-iso-eje", "Eje de la calle: de aquí nace la rasante del frente",
                         [_linea([(x, y, 0.0) for x, y in eje], "#FFFFFF", 2.0, 1.0, "8 6")]))
    lote_m = mc.a_marco(md.lote)
    z0(lote_m, E.MORTERO, 1.0, "nb-iso-lote", f"Lote: {num_es(md.lote.area, 1)} m²")
    if not md.antejardin.is_empty:
        z0(mc.a_marco(md.antejardin), E.ALERTA, 0.55, "nb-iso-antejardin", "Antejardín: aquí no se construye")
    if not md.franja.is_empty:
        z0(mc.a_marco(md.franja), E.ALERTA, 0.25, "nb-iso-distanciamiento", "Distancia a los vecinos")
    z0(lote_m, "none", 1.0, "nb-iso-lote-borde", "Deslindes del lote", stroke="tinta", sw=2.0)
    anclas["calle"] = calle_m.representative_point().coords[0]

    # flecha del norte, sobre el suelo, a la derecha del lote
    lx0, ly0, lx1, ly1 = lote_m.bounds
    norte = md.contexto.norte() if md.contexto is not None else (0.0, 1.0)  # ubicación ilustrativa: gira
    dn = mc.punto_a_marco(mc.x0 + norte[0], mc.y0 + norte[1])
    nvec = (dn[0], dn[1])
    largo = max(3.0, min(6.0, 0.18 * (lx1 - lx0 + ly1 - ly0)))
    base = (lx1 + 2.5, ly0 + 1.0)
    w = (-nvec[1], nvec[0])
    punta = (base[0] + nvec[0] * largo, base[1] + nvec[1] * largo)
    cuello = (base[0] + nvec[0] * largo * 0.62, base[1] + nvec[1] * largo * 0.62)
    cabeza = [punta, (cuello[0] + w[0] * largo * 0.16, cuello[1] + w[1] * largo * 0.16),
              (cuello[0] - w[0] * largo * 0.16, cuello[1] - w[1] * largo * 0.16)]
    suelo.append(_Unidad("nb-iso-norte", "Norte (sobre el suelo)", [
        _linea([(base[0], base[1], 0.0), (cuello[0], cuello[1], 0.0)], "tinta", 2.2),
        _poli([(x, y, 0.0) for x, y in cabeza], E.GRAFITO, 1.0, "tinta", 1.0)], extra=' id="iso-norte"'))
    anclas["norte"] = (punta[0] + nvec[0] * largo * 0.25, punta[1] + nvec[1] * largo * 0.25, 0.0)

    ordenables: list[_Unidad] = []
    hd = md.hlim if md.hlim is not None else max(1.25 * md.h, md.h + 2.0)
    anclas["hd"] = hd

    # volumen permitido: el área edificable extruida hasta la altura máxima
    edif = mc.a_marco(md.edificable) if not md.edificable.is_empty else Polygon()
    t_env = f"Volumen permitido: donde se puede construir (retiros y {md.hlim_txt})"
    mejor_esquina = None
    # es una caja de vidrio con la vivienda adentro: las caras que miran a la cámara van delante de la vivienda
    for anillo in _anillos(edif):
        sg = _orientacion(anillo)
        lados = list(zip(anillo, anillo[1:] + anillo[:1]))
        de_frente = [vista.visible(*_normal_ext(p, q, sg)) for p, q in lados]
        for i, (p, q) in enumerate(lados):
            for a, b in _trozos_arista(p, q):
                ordenables.append(_Unidad("nb-iso-envolvente", t_env, [_poli(
                    [(a[0], a[1], 0.0), (b[0], b[1], 0.0), (b[0], b[1], hd), (a[0], a[1], hd)], E.PLANO, 0.05)],
                    capa=2.0 if de_frente[i] else 0.0))
            esquina_delante = de_frente[i] or de_frente[i - 1]
            ordenables.append(_Unidad("nb-iso-envolvente", t_env, [_linea(
                [(p[0], p[1], 0.0), (p[0], p[1], hd)], E.PLANO, 1.0, 0.7, "4 4")], capa=2.0 if esquina_delante else 0.0))
            pp = vista.px((p[0], p[1], hd))
            if mejor_esquina is None or pp[0] < mejor_esquina[1][0]:
                mejor_esquina = ((p[0], p[1], hd), pp)
        ordenables.append(_Unidad("nb-iso-envolvente nb-iso-tope", t_env, [_poli(
            [(x, y, hd) for x, y in anillo], E.PLANO, 0.07, E.PLANO, 1.4, 0.85, "6 4")], capa=2.0))
    if mejor_esquina:
        anclas["tope"] = mejor_esquina[0]

    # rasantes: planos inclinados translúcidos desde cada deslinde (no en los muros adosados)
    planos = _planos(md)
    por_confirmar = md.rasante_estado == "por_confirmar"
    col_ras, col_ras_borde = (E.ALERTA, E.CONFIRMAR) if por_confirmar else (E.TERRACOTA, E.TERRACOTA)
    clase_ras = "nb-iso-rasante" + (" nb-por-confirmar" if por_confirmar else "")
    lote_pts = lote_m
    anclas["rasantes"] = []
    for pl in planos:
        if pl.z0 >= hd - 1e-6:
            continue
        pieza = lote_pts.intersection(pl.suelo_hasta(hd))
        if pieza.is_empty or pieza.area < 1e-4:
            continue
        # el plano queda delante de la vivienda si la cámara lo ve desde arriba (la vivienda está bajo él)
        capa = 2.0 if vista.hacia_camara((-pl.n_in[0] * pl.tan, -pl.n_in[1] * pl.tan, 1.0)) > 0 else 0.0
        tit = (f"Rasante de {num_es(pl.grados, 1)}° desde el deslinde {pl.lado}"
               + (" (nace en el eje de la calle)" if pl.z0 > 0 else "")
               + (": el art. 6.2.9 no la menciona, por confirmar con la DOM" if por_confirmar
                  else ": la casa debe quedar bajo este plano"))
        for tr in _trozos_poligono(pieza, pl.a, pl.u, pl.largo):
            pts = [(x, y, min(pl.z(x, y), hd)) for x, y in list(tr.exterior.coords)[:-1]]
            ordenables.append(_Unidad(clase_ras, tit, [_poli(pts, col_ras, 0.13 if not por_confirmar else 0.2)],
                                      extra=f' data-lado="{pl.lado}"', capa=capa))
        for p in partes(pieza):
            if isinstance(p, Polygon):
                borde = [(x, y, min(pl.z(x, y), hd)) for x, y in p.exterior.coords]
                ordenables.append(_Unidad(clase_ras, tit, [_linea(borde, col_ras_borde, 1.1, 0.7, "5 3")], capa=capa))
                c = p.representative_point()
                anclas["rasantes"].append(((c.x, c.y, min(pl.z(c.x, c.y), hd)), pl))

    # la vivienda: caja con pisos, ventanas en las fachadas con vano y muros ciegos lisos
    hm = mc.a_marco(md.huella)
    vpts = list(hm.exterior.coords)[:-1]
    signo = _orientacion(vpts)
    base_col = E.PLANO  # la vivienda va siempre en azul: lo que falla se marca encima, en rojo
    luz = (-0.45, -0.89)
    h, hp, pisos = md.h, md.hp, md.pisos
    for j, (p, q) in enumerate(zip(vpts, vpts[1:] + vpts[:1])):
        nx, ny = _normal_ext(p, q, signo)
        lg = math.dist(p, q)
        if lg < 1e-6 or not vista.visible(nx, ny):
            continue
        vano = md.vanos[j] if j < len(md.vanos) else None
        lam = max(0.0, nx * luz[0] + ny * luz[1])
        col = _mezcla(base_col, "#000000", 0.32 * (1 - lam))
        clase = "nb-iso-vivienda nb-iso-muro " + ("nb-fachada-ciega" if vano is False else "nb-fachada-vano")
        if vano is None:
            clase += " nb-fachada-sin-dato"
        tit = ("Fachada sin ventanas" if vano is False else
               "Fachada con ventanas" if vano else "Fachada sin dato de ventanas (se supone que tiene)")
        prims = [_poli([(p[0], p[1], 0.0), (q[0], q[1], 0.0), (q[0], q[1], h), (p[0], p[1], h)], col, 1.0, "tinta", 1.3)]
        for k in range(1, pisos):
            z = k * hp
            if z < h - 0.05:
                prims.append(_linea([(p[0], p[1], z), (q[0], q[1], z)], "#FFFFFF", 1.0, 0.55))
        if vano is not False and lg >= 1.5:
            u = ((q[0] - p[0]) / lg, (q[1] - p[1]) / lg)
            n_v = max(1, int(lg // 3.2))
            ancho_v = min(1.2, lg / n_v * 0.5)
            for k in range(pisos):
                za, zb = k * hp + 0.9, min(k * hp + 2.1, (k + 1) * hp - 0.3, h - 0.2)
                if zb - za < 0.4:
                    continue
                for i in range(n_v):
                    t = (i + 0.5) * lg / n_v
                    a = (p[0] + u[0] * (t - ancho_v / 2), p[1] + u[1] * (t - ancho_v / 2))
                    b = (p[0] + u[0] * (t + ancho_v / 2), p[1] + u[1] * (t + ancho_v / 2))
                    prims.append(_poli([(a[0], a[1], za), (b[0], b[1], za), (b[0], b[1], zb), (a[0], a[1], zb)],
                                       VENTANA, 0.92, "tinta", 0.7, 0.6, clase="nb-iso-ventana"))
        ordenables.append(_Unidad(clase, f"Vivienda · {tit} · {fm(h)} de alto, {pisos} pisos", prims))
    techo = _mezcla(base_col, "#FFFFFF", 0.28)
    ordenables.append(_Unidad("nb-iso-vivienda nb-iso-techo", f"Vivienda: techo a {fm(h)}",
                              [_poli([(x, y, h) for x, y in vpts], techo, 1.0, "tinta", 1.3)], capa=1.5))
    anclas["vivienda"] = vpts

    # encima: lo que no cumple (rojo) y lo que queda por confirmar (ámbar), y los muros adosados
    marcas: list[_Unidad] = []
    for cid, tit, g in md.fallas:
        for p in partes(mc.a_marco(g)):
            if isinstance(p, Polygon) and p.area > 1e-4:
                marcas += _prisma(p, 0.0, h, vista, E.ROJO, 0.6, E.ROJO, "nb-falla nb-iso-falla", f"No cumple: {tit}")
    if md.falla_altura and md.hlim is not None and h > md.hlim + 1e-6:
        marcas += _prisma(hm, md.hlim, h, vista, E.ROJO, 0.65, E.ROJO, "nb-falla nb-iso-falla nb-iso-sobre-altura",
                          f"No cumple: sobresale {fm(h - md.hlim)} sobre el {md.hlim_txt}")
        c = hm.centroid
        anclas["sobre_altura"] = ((c.x, c.y, h), f"sobran {fm(h - md.hlim)} de alto")
    if md.rasante_estado in ("no_cumple", "por_confirmar"):
        rojo = md.rasante_estado == "no_cumple"
        for pl in planos:
            if pl.z0 >= h - 1e-6:
                continue
            zona = hm.intersection(pl.suelo_hasta(h))
            for p in partes(zona):
                if not isinstance(p, Polygon) or p.area < 1e-4:
                    continue
                if min(pl.z(x, y) for x, y in p.exterior.coords) > h - 0.01:
                    continue
                if rojo:
                    marcas += _prisma(p, pl, h, vista, E.ROJO, 0.6, E.ROJO, "nb-falla nb-iso-falla nb-iso-sobre-rasante",
                                      f"No cumple: esta parte pasa la rasante de {num_es(pl.grados, 1)}° del deslinde {pl.lado}")
                else:
                    marcas += _prisma(p, pl, h, vista, E.ALERTA, 0.45, E.CONFIRMAR, "nb-por-confirmar nb-iso-sobre-rasante",
                                      f"Por confirmar: esta parte pasa la rasante de {num_es(pl.grados, 1)}° del deslinde "
                                      f"{pl.lado} (el art. 6.2.9 no la menciona)")
    anclas["adosamientos"] = []
    for muro in md.adosamientos:
        lm = list(mc.a_marco(muro).coords)
        a, b = lm[0], lm[-1]
        # ¿la pared mira a la cámara? su normal exterior apunta al deslinde (afuera de la huella)
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        c = hm.centroid
        nx, ny = mx - c.x, my - c.y
        tit = f"Muro adosado al deslinde: {fm(muro.length)} de largo, sin ventanas"
        de_frente = vista.visible(nx, ny)
        if de_frente:
            prims = [_poli([(a[0], a[1], 0.0), (b[0], b[1], 0.0), (b[0], b[1], h), (a[0], a[1], h)], E.GRAFITO, 0.6,
                           E.GRAFITO, 3.0)]
        else:
            prims = [_linea([(a[0], a[1], h), (b[0], b[1], h)], E.GRAFITO, 5.0)]
        marcas.append(_Unidad("nb-adosamiento nb-iso-adosamiento", tit, prims))
        anclas["adosamientos"].append(((a[0], a[1]), (b[0], b[1]), de_frente))
    return suelo, ordenables, marcas, anclas


# --------------------------------------------------------------------------- entorno (OSM): solo referencia visual


def _contexto3d(md: _Modelo, vista: _Vista) -> tuple[list[_Unidad], list[_Unidad]]:
    """(suelo del entorno, edificios vecinos) en el marco, recortados a una «maqueta» alrededor del lote.

    Las calles, el agua y las áreas verdes van planas en el suelo; los edificios vecinos, como cajas grises
    bajas (altura de OSM o 1 piso supuesto). Se dibujan antes que todo lo del motor: nunca tapan la
    vivienda, y los que quedan entre la cámara y el lote van más transparentes."""
    ctx = md.contexto
    mc = md.marco
    lote_m = mc.a_marco(md.lote)
    lx0, ly0, lx1, ly1 = lote_m.bounds
    s = max(lx1 - lx0, ly1 - ly0)
    w = max(10.0, min(30.0, 0.4 * s))
    calle_m = mc.a_marco(md.calle)
    ventana = box(lx0 - w, min(ly0, calle_m.bounds[1]) - 0.6 * w, lx1 + w, ly1 + w)
    suelo: list[_Unidad] = []
    vx = list(ventana.exterior.coords)[:-1]
    suelo.append(_Unidad("nb-iso-ctx nb-iso-ctx-base", "Entorno (OpenStreetMap): solo referencia visual",
                         [_poli([(x, y, 0.0) for x, y in vx], "currentColor", 0.035, "tinta", 0.8, 0.22)],
                         extra=' id="iso-ctx-base"'))

    def plano(g, fill: str, op: float, clase: str, titulo: str) -> None:
        g = mc.a_marco(g).intersection(ventana)
        prims = [_poli([(x, y, 0.0) for x, y in an], fill, op) for an in _anillos(g)]
        if prims:
            suelo.append(_Unidad(f"nb-iso-ctx {clase}", titulo, prims))

    for a_ in ctx.verde:
        plano(a_.geom, "#6FAA5E", 0.16, "nb-iso-ctx-verde", "Área verde (OSM)")
    for a_ in ctx.agua:
        if a_.geom.geom_type in ("Polygon", "MultiPolygon"):
            plano(a_.geom, "#5B9BD5", 0.2, "nb-iso-ctx-agua", "Agua (OSM)")
    bandas = [c.geom.buffer(c.ancho_m / 2, join_style="round") for c in ctx.calles]
    if bandas:
        from shapely.ops import unary_union

        plano(unary_union(bandas), "currentColor", 0.08, "nb-iso-ctx-calle", "Calles del entorno (OSM)")
    vecinos: list[tuple[float, _Unidad]] = []
    luz = (-0.45, -0.89)
    for e in ctx.edificios:
        for pol in partes(mc.a_marco(e.geom).intersection(ventana)):
            if not isinstance(pol, Polygon) or pol.area < 2.0:
                continue
            pts = list(pol.exterior.coords)[:-1]
            sg = _orientacion(pts)
            h = float(e.altura_m)
            delante = pol.centroid.y < ly0  # entre la cámara (la calle) y el lote
            op = 0.22 if delante else 0.5
            tit = (f"Edificio vecino (OSM): {num_es(h, 1)} m" + (" (altura supuesta: 1 piso; OSM no la trae)"
                                                                 if e.altura_supuesta else ""))
            prims = []
            for p, q in zip(pts, pts[1:] + pts[:1]):
                nx, ny = _normal_ext(p, q, sg)
                if not vista.visible(nx, ny) or math.dist(p, q) < 1e-6:
                    continue
                lam = max(0.0, nx * luz[0] + ny * luz[1])
                prims.append(_poli([(p[0], p[1], 0.0), (q[0], q[1], 0.0), (q[0], q[1], h), (p[0], p[1], h)],
                                   _mezcla("#C9C4BC", "#6E6A64", 0.55 * (1 - lam)), op, "tinta", 0.6, 0.35))
            prims.append(_poli([(x, y, h) for x, y in pts], "#E4E0D9", op, "tinta", 0.6, 0.35))
            c = pol.centroid
            u = _Unidad("nb-iso-ctx nb-iso-vecino" + (" nb-altura-supuesta" if e.altura_supuesta else ""), tit, prims)
            vecinos.append((vista.prof((c.x, c.y, 0.0)), u))
    vecinos.sort(key=lambda t: -t[0])  # de atrás hacia adelante
    return suelo, [u for _, u in vecinos]


# --------------------------------------------------------------------------- dibujo


def _d(vista: _Vista, pts: list[Punto3], cerrar: bool) -> str:
    q = [vista.px(p) for p in pts]
    s = "M" + " L".join(f"{E.f(x)},{E.f(y)}" for x, y in q)
    return s + (" Z" if cerrar else "")


def _svg_unidad(vista: _Vista, u: _Unidad) -> str:
    cuerpo = []
    for p in u.prims:
        cuerpo.append(f'<path d="{_d(vista, p.pts, p.tipo == "poli")}" {p.attrs}/>')
    tit = f"<title>{E.t(u.titulo)}</title>" if u.titulo else ""
    return f'<g class="{u.clase}"{u.extra}>{tit}{"".join(cuerpo)}</g>'


def _prof_unidad(vista: _Vista, u: _Unidad) -> float:
    pts = [p for pr in u.prims[:1] for p in pr.pts]  # la cara principal manda (las ventanas van con su muro)
    return sum(vista.prof(p) for p in pts) / max(len(pts), 1)


def _items_leyenda(md: _Modelo, hay: set[str]) -> list[tuple[str, float, str]]:
    items = [(E.PLANO, 1.0, "vivienda (fachada con ventanas)"), (_mezcla(E.PLANO, "#000000", 0.32), 1.0, "fachada sin ventanas")]
    if "envolvente" in hay:
        items.append((E.PLANO, 0.18, "volumen permitido"))
    if "rasante" in hay:
        items.append((E.ALERTA, 0.35, "rasante (por confirmar)") if md.rasante_estado == "por_confirmar" else (E.TERRACOTA, 0.3, "rasante"))
    items.append((E.ALERTA, 0.55, "antejardín"))
    if "falla" in hay:
        items.append((E.ROJO, 0.5, "no cumple"))
    if md.adosamientos:
        items.append((E.GRAFITO, 0.7, "muro adosado"))
    return items


def _filas_leyenda(items: list[tuple[str, float, str]]) -> int:
    filas, x = 1, MARGEN
    for _, _, txt in items:
        w = 16 + 6 + E.ancho_texto(txt, 12) + 20
        if x + w > ANCHO - MARGEN:
            filas, x = filas + 1, MARGEN
        x += w
    return filas


def _leyenda(items: list[tuple[str, float, str]], y: float, rot: E.Rotulos) -> list[str]:
    out = ['<g id="iso-leyenda" class="nb-leyenda">']
    x = MARGEN
    for fill, op, txt in items:
        w = 16 + 6 + E.ancho_texto(txt, 12) + 20
        if x + w > ANCHO - MARGEN:
            x = MARGEN
            y += 24
        out.append(f'<rect x="{E.f(x)}" y="{E.f(y - 8)}" width="16" height="16" fill="{fill}" fill-opacity="{E.f(op)}" '
                   f'class="nb-ln" stroke-width="0.8"/>')
        rot.ocupar(box(x, y - 8, x + 16, y + 8))
        out.append(rot.poner(txt, [E.Candidato(x + 22, y)], size=12, ancla="start", halo=False, obligatorio=True))
        x += w
    out.append("</g>")
    return out


def _poner(rot: E.Rotulos, s: str, opciones: list[tuple[float, float, str]], size: float = 12.5,
           color: str | None = None, peso: str = "normal", familia: str = E.SANS, clase: str | None = None) -> str:
    """Como `Rotulos.poner`, pero cada candidato trae su propio anclaje (start/middle/end)."""
    for x, y, ancla in opciones:
        caja = E.caja_texto(x, y, s, size, ancla, peso, 0.0, familia)
        if rot.libre(caja):
            rot.ocupar(caja)
            return E.texto(x, y, s, size, color, ancla, peso, 0.0, familia, True, clase)
    rot.omitidos.append(s)
    return ""


def _alrededor(x: float, y: float, d: float = 14.0) -> list[tuple[float, float, str]]:
    """Posiciones de rótulo alrededor de un punto: arriba, abajo, a la izquierda, a la derecha y más lejos."""
    return [(x, y - d, "middle"), (x, y + d, "middle"), (x - d, y, "end"), (x + d, y, "start"),
            (x - d, y - d, "end"), (x + d, y - d, "start"), (x - d, y + d, "end"), (x + d, y + d, "start"),
            (x, y - 2.4 * d, "middle"), (x, y + 2.4 * d, "middle"), (x - 2 * d, y, "end"), (x + 2 * d, y, "start")]


def dibujar_isometrico(ev: Evaluacion | Escena, normativa: Normativa | None = None, contexto: bool = True) -> str:
    """Vista 3D (axonométrica) como SVG. `normativa` (opcional) da la altura exacta del tope del art. 6.2.9;
    sin ella se deduce de la tabla de adosamiento que trae la verificación. `contexto=False` la dibuja sin el
    entorno de OpenStreetMap (es solo visual)."""
    md = _modelo(ev, normativa, contexto)

    # mirar desde el lado del muro adosado si lo hay (si no, desde la izquierda de la calle)
    beta = AZIMUT
    hm = md.marco.a_marco(md.huella)
    for muro in md.adosamientos:
        lm = list(md.marco.a_marco(muro).coords)
        mx = (lm[0][0] + lm[-1][0]) / 2
        if mx > hm.centroid.x:
            beta = -AZIMUT
            break
    vista = _Vista(beta)
    suelo, ordenables, marcas, anclas = _escena3d(md, vista)
    ctx_suelo, vecinos = _contexto3d(md, vista) if md.contexto is not None else ([], [])
    hay = {c for u in ordenables + marcas for c in ("envolvente", "rasante", "falla") if f"nb-iso-{c}" in u.clase}
    items = _items_leyenda(md, hay)
    if vecinos:
        items.append(("#B8B3AB", 0.6, "edificio vecino (OSM)"))
    nota_ctx = ""
    if md.contexto is not None:
        nota_ctx = "Entorno: " + md.contexto.atribucion + " · solo referencia visual"
        if any("nb-altura-supuesta" in u.clase for u in vecinos):
            nota_ctx += " · edificios sin altura en OSM: 1 piso supuesto"

    # encuadre: todo lo dibujado cabe en el ancho, con espacio para la cabecera, los rótulos y la leyenda
    pts = [vista.plano(*p) for u in ctx_suelo + vecinos + suelo + ordenables + marcas for pr in u.prims for p in pr.pts]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    bw, bh = max(max(xs) - min(xs), 1e-6), max(max(ys) - min(ys), 1e-6)
    ancho_util = ANCHO - 2 * MARGEN - 240  # aire a los lados para los rótulos
    vista.k = min(ancho_util / bw, ALTO_ESCENA_MAX / bh)
    vista.ox = MARGEN + 120 + (ancho_util - bw * vista.k) / 2 - min(xs) * vista.k
    vista.oy = ALTO_CABEZA + 36 - min(ys) * vista.k
    y_leyenda = ALTO_CABEZA + 36 + bh * vista.k + 44
    alto = y_leyenda + 24 * _filas_leyenda(items) + 6 + (22 if nota_ctx else 0)
    rot = E.Rotulos(limite=box(0, 0, ANCHO, alto))

    for lista in (ordenables, marcas):
        for i, u in enumerate(lista):
            u.prof, u.orden = round(_prof_unidad(vista, u), 6), i
        lista.sort(key=lambda u: (u.capa, -u.prof, u.orden))

    # cabecera
    vtxt = VEREDICTO_TXT.get(md.veredicto, md.veredicto)
    cab = ['<g id="iso-encabezado">']
    cab.append(rot.poner("Vista 3D", [E.Candidato(MARGEN, 30)], size=18, peso="800", familia=E.MONO, ancla="start",
                         halo=False, obligatorio=True))
    sub = f"{md.regimen_txt} · vista desde la calle"
    cab.append(rot.poner(sub, [E.Candidato(MARGEN, 54)], size=12.5, ancla="start", halo=False, obligatorio=True,
                         secundario=True))
    bw_v = 30 + E.ancho_texto(vtxt, 15, "800", E.MONO)
    xv = ANCHO - MARGEN - bw_v
    cab.append(f'<g class="nb-veredicto" data-veredicto="{md.veredicto}"><rect x="{E.f(xv)}" y="18" width="{E.f(bw_v)}" '
               f'height="34" rx="17" fill="{COLOR_VEREDICTO.get(md.veredicto, E.GRIS)}"/>')
    rot.ocupar(box(xv, 18, xv + bw_v, 52))
    cab.append(E.texto(xv + bw_v / 2, 35.5, vtxt, 15, TEXTO_VEREDICTO.get(md.veredicto, "#FFFFFF"), peso="800",
                       familia=E.MONO, halo=False) + "</g>")
    if md.contexto is not None and md.contexto.etiqueta:
        et = md.contexto.etiqueta
        ew = E.ancho_texto(et, 12, "700") + 22
        cab.append(f'<g id="iso-ubicacion-ilustrativa" class="nb-ilustrativa"><title>El lote es ficticio: se dibuja en un '
                   f'lugar real de su zona solo para dar contexto.</title><rect x="{E.f(MARGEN)}" y="{E.f(ALTO_CABEZA - 2)}" '
                   f'width="{E.f(ew)}" height="22" rx="11" fill="{E.ALERTA}"/>'
                   + E.texto(MARGEN + ew / 2, ALTO_CABEZA + 9.5, et, 12, E.GRAFITO, peso="700", halo=False) + "</g>")
        rot.ocupar(box(MARGEN - 2, ALTO_CABEZA - 4, MARGEN + ew + 2, ALTO_CABEZA + 22))
    cab.append("</g>")
    ley = _leyenda(items, y_leyenda, rot)
    if nota_ctx:
        y_nota = y_leyenda + 24 * _filas_leyenda(items) + 4
        ley.append('<g id="iso-atribucion-osm" class="nb-atribucion">'
                   + E.texto(MARGEN, y_nota, nota_ctx, 11, None, ancla="start", halo=False, secundario=True) + "</g>")

    rotulos = ['<g id="iso-rotulos">']
    # muro adosado: el rótulo va escrito sobre el muro si se ve y cabe; si no, al lado, afuera de la vivienda
    pendientes_muro = []
    for a2, b2, de_frente in anclas["adosamientos"]:
        pa, pb = vista.px((a2[0], a2[1], md.h * 0.5)), vista.px((b2[0], b2[1], md.h * 0.5))
        largo_px = math.dist(pa, pb)
        ang = E.angulo_legible(pb[0] - pa[0], pb[1] - pa[1])
        xm, ym = (pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2
        if de_frente and E.ancho_texto("muro adosado", 12, "700") < 0.85 * largo_px:
            caja = E.caja_texto(xm, ym, "muro adosado", 12, "middle", "700", ang)
            if rot.libre(caja):
                rot.ocupar(caja)
                rotulos.append(E.texto(xm, ym, "muro adosado", 12, "#FFFFFF", "middle", "700", ang, halo=False,
                                       clase="nb-rotulo-adosamiento"))
                continue
        pendientes_muro.append((xm, ym))
    # la vivienda es obstáculo para los rótulos (salvo la cota de altura, que va al costado)
    vpts = anclas["vivienda"]
    sil = Polygon([vista.px((x, y, z)) for x, y in vpts for z in (0.0, md.h)]).convex_hull
    rot.ocupar(sil.buffer(3))

    # altura de la vivienda: cota vertical en la esquina más a la izquierda de la pantalla
    izq = min(vpts, key=lambda p: vista.px((p[0], p[1], 0.0))[0])
    a, b = vista.px((izq[0], izq[1], 0.0)), vista.px((izq[0], izq[1], md.h))
    xc = a[0] - 16
    rotulos.append(f'<g class="nb-iso-cota-altura"><title>Altura de la vivienda</title>'
                   f'<line x1="{E.f(xc)}" y1="{E.f(a[1])}" x2="{E.f(xc)}" y2="{E.f(b[1])}" class="nb-ln" stroke-width="1.2"/>'
                   f'<line x1="{E.f(xc - 5)}" y1="{E.f(a[1])}" x2="{E.f(xc + 5)}" y2="{E.f(a[1])}" class="nb-ln" stroke-width="1.2"/>'
                   f'<line x1="{E.f(xc - 5)}" y1="{E.f(b[1])}" x2="{E.f(xc + 5)}" y2="{E.f(b[1])}" class="nb-ln" stroke-width="1.2"/></g>')
    rot.ocupar(box(xc - 6, min(a[1], b[1]), xc + 6, max(a[1], b[1])))
    h_txt = f"{fm(md.h)} de alto" if md.h_dato else f"altura estimada ≈ {fm(md.h, 1)} (no publicada)"
    ym = (a[1] + b[1]) / 2
    rotulos.append(_poner(rot, h_txt, [(xc - 8, ym + dy, "end") for dy in (0, -18, 18, -36, 36)]
                          + [(xc - 8, b[1] - 14, "end")], size=13, peso="700", clase="nb-iso-rotulo-altura"))
    # lo que sobra de alto (en rojo), junto al techo
    if "sobre_altura" in anclas:
        p3, txt = anclas["sobre_altura"]
        top = min(vista.px((x, y, md.h))[1] for x, y in vpts)
        cx = sum(vista.px((x, y, md.h))[0] for x, y in vpts) / len(vpts)
        rotulos.append(_poner(rot, txt, [(cx, top - 16, "middle"), (cx, top - 34, "middle")] + _alrededor(cx, top - 16, 20),
                              size=13, color=E.ROJO, peso="800", clase="nb-falla-rotulo"))
    # tope de altura, en la esquina izquierda del volumen permitido
    if "tope" in anclas:
        tx, ty = vista.px(anclas["tope"])
        rotulos.append(_poner(rot, md.hlim_txt,
                              _alrededor(tx, ty, 12), size=12.5, color=E.PLANO, peso="700", clase="nb-iso-rotulo-tope"))
    # calle
    cx, cy = vista.px((*anclas["calle"], 0.0))
    rotulos.append(_poner(rot, "calle", [(cx, cy, "middle")] + _alrededor(cx, cy, 16), size=14, peso="700",
                          clase="nb-iso-rotulo-calle"))
    # rasante: en el plano más cercano a la cámara donde quepa el rótulo
    if anclas["rasantes"]:
        txt = "rasante " + num_es(anclas["rasantes"][0][1].grados, 1) + "°" + (" (por confirmar)" if md.rasante_estado == "por_confirmar" else "")
        col = E.CONFIRMAR if md.rasante_estado == "por_confirmar" else E.TERRACOTA
        opciones = []
        for p3, _ in sorted(anclas["rasantes"], key=lambda t: vista.prof(t[0])):
            px, py = vista.px(p3)
            opciones += [(px, py, "middle")] + _alrededor(px, py, 16)
        rotulos.append(_poner(rot, txt, opciones, size=12.5, color=col, peso="700", clase="nb-iso-rotulo-rasante"))
    for px, py in pendientes_muro:
        cxv = sum(vista.px((x, y, 0.0))[0] for x, y in vpts) / len(vpts)
        lado = -1 if px < cxv else 1
        opciones = [(px + lado * d, py + dy, "end" if lado < 0 else "start") for d in (24, 44, 70) for dy in (0, -20, 20, -40)]
        rotulos.append(_poner(rot, "muro adosado", opciones, size=12, peso="700", clase="nb-rotulo-adosamiento"))
    # norte
    nx, ny = vista.px(anclas["norte"])
    rotulos.append(_poner(rot, "N", [(nx, ny, "middle")] + _alrededor(nx, ny, 10), size=13, peso="800", familia=E.MONO))
    rotulos.append("</g>")

    cuerpo = []
    if md.contexto is not None:
        cuerpo += ['<g id="iso-contexto" class="nb-contexto"><title>Entorno (OpenStreetMap): solo referencia visual, '
                   'no entra en ningún chequeo</title>', *(_svg_unidad(vista, u) for u in ctx_suelo), "</g>"]
    cuerpo += ['<g id="iso-suelo"><title>Lote y calle</title>', *(_svg_unidad(vista, u) for u in suelo), "</g>"]
    if vecinos:  # después del suelo del lote (lo tapan si quedan delante), antes de la vivienda (nunca la tapan)
        cuerpo += ['<g id="iso-vecinos" class="nb-contexto"><title>Edificios vecinos (OpenStreetMap)</title>',
                   *(_svg_unidad(vista, u) for u in vecinos), "</g>"]
    cuerpo += [
              '<g id="iso-escena">', *(_svg_unidad(vista, u) for u in ordenables), "</g>",
              '<g id="iso-marcas">', *(_svg_unidad(vista, u) for u in marcas), "</g>"]
    titulo = f"Vista 3D — {vtxt} ({md.regimen_txt})"
    cabeza = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {E.f(ANCHO)} {E.f(math.ceil(alto))}" '
              f'preserveAspectRatio="xMidYMin meet" role="img" aria-label={E.a(titulo)} class="nb-svg nb-isometrico" '
              f'data-veredicto="{md.veredicto}" data-regimen="{md.regimen}">')
    return "\n".join([cabeza, f"<title>{E.t(titulo)}</title>", E.estilo(), *cab, *cuerpo, *rotulos, *ley, "</svg>"]) + "\n"
