"""Escena de dibujo común a SVG y DXF: las mismas geometrías, cotas y cortes para las dos puertas."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from shapely.geometry import LineString, Point, Polygon, box, shape
from shapely.geometry.base import BaseGeometry
from shapely.ops import nearest_points

from .emplazar import RequisitoArista
from .formato import m as fm
from .formato import num_es
from .geometria import TOL, Marco, aristas, limpiar, partes
from .modelos import Punto
from .motor import Evaluacion
from .verificar import REGIMEN_TXT, condicion_dict

ANCHO_CALLE_DIBUJO = 6.0  # si no hay ancho de calle, se dibuja una calle nominal (rotulada «sin dato»)
VEREDICTO_TXT = {
    "cabe": "Cabe", "cabe_con_complementos": "Cabe con complementos",
    "cabe_sujeto_a_confirmacion": "Cabe, sujeto a confirmar",
    "no_cabe": "No cabe", "faltan_datos": "Faltan datos",
}


@dataclass
class Cota:
    p0: Punto  # en el deslinde (o primer vértice del lado)
    p1: Punto  # en la huella (o segundo vértice)
    texto: str
    tipo: str  # "lado" | "retiro"
    ok: bool | None = None
    lado: str | None = None
    exigido: float | None = None


@dataclass
class Rasante:
    s0: float  # origen en el eje del corte
    grados: float
    sentido: int  # +1 sube hacia s creciente; −1 hacia s decreciente
    etiqueta: str


@dataclass
class Corte:
    nombre: str
    titulo: str
    izquierda: str  # rótulo del extremo s mínimo
    derecha: str
    suelo: tuple[float, float]  # extensión del lote en el corte
    calle: tuple[float, float] | None
    edificio: tuple[float, float] | None  # (s0, s1)
    altura: float | None
    altura_max: float | None
    rasantes: list[Rasante]
    marcas: list[tuple[float, str]]
    fallas: list[Polygon]
    ok: bool
    dudas: list[Polygon] = field(default_factory=list)  # excesos sobre una regla «por confirmar» (rasante en 6.2.9)
    rasante_por_confirmar: bool = False

    @property
    def extension(self) -> tuple[float, float, float]:
        s0 = min(self.suelo[0], self.calle[0] if self.calle else self.suelo[0])
        s1 = self.suelo[1]
        zmax = max([self.altura or 0, self.altura_max or 0, 3.0]) * 1.25
        return s0, s1, zmax


@dataclass
class Escena:
    titulo: str
    subtitulo: str
    veredicto: str
    lote: Polygon
    frente: tuple[Punto, Punto]
    marco: Marco
    calle: Polygon
    eje_calle: LineString
    ancho_calle: float | None
    antejardin: BaseGeometry
    franja: BaseGeometry
    edificable: BaseGeometry
    huella: Polygon
    huella_ok: bool
    fallas: list[tuple[str, BaseGeometry]]
    cotas: list[Cota]
    cortes: list[Corte]
    chequeos: list[dict[str, Any]]
    definiciones: dict[str, str]
    notas: list[str] = field(default_factory=list)
    resultado: dict[str, Any] = field(default_factory=dict)
    regimen: str = "general"  # "general" | "art_6_2_9"
    regimen_txt: str = REGIMEN_TXT["general"]
    adosamientos: list[LineString] = field(default_factory=list)  # muros adosados al deslinde (mundo)
    condiciones: list[dict[str, Any]] = field(default_factory=list)  # condiciones_regimen (art. 6.2.9)
    dudas: list[tuple[str, BaseGeometry]] = field(default_factory=list)  # zonas de chequeos «por confirmar»
    titular: str = ""  # el veredicto en una línea, con complementos y datos faltantes
    calles_extra: list[Polygon] = field(default_factory=list)  # lote esquina: las otras calles
    # para el cuadro de rótulos del DXF (nombres y resúmenes cortos) y los rótulos de los deslindes
    vit_nombre: str = ""
    vit_resumen: str = ""  # «69,5 m² de huella · 3 pisos · 8,21 m»
    lote_nombre: str = ""
    lote_resumen: str = ""  # «lote ficticio de 640 m² · El Quisco · zona ZR1»
    avisos_vit: list[str] = field(default_factory=list)
    deslindes: list[tuple[int, str, bool]] = field(default_factory=list)  # (arista, lado, da a una calle)
    contexto: Any = None  # entorno OSM (`contexto.Contexto`, metros del lote) o None: solo dibujo, fondo suave


def _cota_retiro(e, r: RequisitoArista) -> Cota | None:
    huella = e.huella
    seg = r.segmento
    ret = e.retiro(r.arista)
    if r.es_frente and r.principal:
        # perpendicular a la línea oficial, desde el centro del borde más cercano de la huella
        hf = e.marco.a_marco(huella)
        y0 = hf.bounds[1]
        xs = [x for x, y in hf.exterior.coords if abs(y - y0) < 1e-6]
        xm = (min(xs) + max(xs)) / 2
        a, b = e.marco.punto_a_mundo(xm, 0.0), e.marco.punto_a_mundo(xm, y0)
    else:
        # desde el punto medio de la parte del deslinde que «ve» la huella, si da la distancia mínima
        p0, p1 = r.p0, r.p1
        lg = seg.length or 1.0
        ux, uy = (p1[0] - p0[0]) / lg, (p1[1] - p0[1]) / lg
        nx, ny = -uy, ux  # normal hacia adentro (lote antihorario)
        proy = [((x - p0[0]) * ux + (y - p0[1]) * uy) for x, y in huella.exterior.coords]
        t0, t1 = max(0.0, min(proy)), min(lg, max(proy))
        a = b = None
        if t1 > t0:
            tm = (t0 + t1) / 2
            pa = (p0[0] + ux * tm, p0[1] + uy * tm)
            rayo = LineString([pa, (pa[0] + nx * 1e4, pa[1] + ny * 1e4)])
            corte = rayo.intersection(huella.exterior)
            if not corte.is_empty:
                cand = min(partes(corte), key=lambda g: Point(pa).distance(g))
                pb = nearest_points(Point(pa), cand)[1]
                if abs(Point(pa).distance(pb) - ret) < 1e-6:
                    a, b = pa, (pb.x, pb.y)
        if a is None:
            pb, pa = nearest_points(huella, seg)
            a, b = (pa.x, pa.y), (pb.x, pb.y)
    if math.dist(a, b) < 1e-6:
        return None
    ok = None if r.exigido_m is None else (ret >= r.exigido_m - TOL or e.adosado(r.arista))
    return Cota(a, b, fm(ret), "retiro", ok, r.lado, r.exigido_m)


def _corte(ev: Evaluacion, eje: str) -> Corte | None:
    v = ev.verificacion
    e = v.emplazamiento
    zona = v.zona
    en_629 = v.regimen == "art_6_2_9"
    altura_max = None if (en_629 or zona is None) else zona.altura_max_m
    lote_f = e.marco.a_marco(e.lote)
    hf = e.marco.a_marco(e.huella)
    fx0, fy0, fx1, fy1 = hf.bounds
    cx, cy = (fx0 + fx1) / 2, (fy0 + fy1) / 2
    lx0, ly0, lx1, ly1 = lote_f.bounds
    if eje == "longitudinal":
        linea = LineString([(cx, ly0 - 1), (cx, ly1 + 1)])
        coord = 1
    else:
        linea = LineString([(lx0 - 1, cy), (lx1 + 1, cy)])
        coord = 0
    def tramo(g: BaseGeometry) -> tuple[float, float] | None:
        c = g.intersection(linea)
        vals = [p[coord] for gg in partes(c) for p in getattr(gg, "coords", [])]
        return (min(vals), max(vals)) if vals else None
    suelo = tramo(lote_f)
    if suelo is None:
        return None
    edif = tramo(hf)
    h = e.altura_m
    reqs = e.requisitos
    pt = Point
    def req_en(s: float) -> RequisitoArista | None:
        p = pt(cx, s) if coord == 1 else pt(s, cy)
        pw = e.marco.a_mundo(p)
        return min(reqs, key=lambda r: r.segmento.distance(pw))
    r_ini, r_fin = req_en(suelo[0]), req_en(suelo[1])
    rasantes: list[Rasante] = []
    marcas: list[tuple[float, str]] = []
    calle = None
    for r, s, sentido in ((r_ini, suelo[0], +1), (r_fin, suelo[1], -1)):
        if r is None:
            continue
        s_or = s
        if r.es_frente:
            if coord == 1 and r.principal:
                anc = ev.verificacion.lote.ancho_calle_m
                calle = (s - (anc if anc else ANCHO_CALLE_DIBUJO), s)
                s_or = s - r.rasante_desfase_m
            elif not r.principal:  # lote esquina: la otra calle, la rasante nace en su eje
                s_or = s - sentido * r.rasante_desfase_m
            if r.exigido_m is not None:
                marcas.append((s + sentido * r.exigido_m, f"antejardín {fm(r.exigido_m)}"))
        elif e.adosado(r.arista):
            marcas.append((s, "adosado al deslinde"))
        elif r.exigido_m is not None:
            marcas.append((s + sentido * r.exigido_m, f"distanciamiento {fm(r.exigido_m)}"))
        if r.rasante_grados is not None and not e.adosado(r.arista):
            desde = "eje de la calle" if (r.es_frente and r.rasante_desfase_m) else "deslinde"
            extra = ""
            rasantes.append(Rasante(s_or, r.rasante_grados, sentido,
                                    f"rasante {num_es(r.rasante_grados, 1)}° desde el {desde}{extra}"))
    fallas: list[Polygon] = []
    dudas: list[Polygon] = []
    if edif is not None and h is not None:
        rect = box(edif[0], 0, edif[1], h)
        for ra in rasantes:
            tg = math.tan(math.radians(min(ra.grados, 89.999)))
            big = 1e4
            if ra.sentido > 0:
                permitido = Polygon([(ra.s0, 0), (ra.s0 + big, 0), (ra.s0 + big, big * tg), (ra.s0, 0)])
            else:
                permitido = Polygon([(ra.s0, 0), (ra.s0 - big, 0), (ra.s0 - big, big * tg), (ra.s0, 0)])
            exceso = limpiar(rect.difference(permitido), 1e-6)
            fallas.extend(g for g in partes(exceso) if isinstance(g, Polygon))
        if altura_max is not None and h > altura_max + TOL:
            fallas.append(box(edif[0], altura_max, edif[1], h))
    titulo = "Corte de la calle al fondo" if coord == 1 else "Corte de lado a lado (mirando desde la calle)"
    izq, der = ("calle", "fondo") if coord == 1 else ("izquierda", "derecha")
    return Corte(eje, titulo, izq, der, suelo, calle, edif, h, altura_max, rasantes, marcas,
                 fallas, not fallas, dudas, False)


def contexto_para(ev: Evaluacion, contexto: Any = True) -> Any:
    """El entorno a dibujar: `True` → el que trae la evaluación (`ev.contexto`); `False`/None → ninguno;
    un `Contexto` → ese."""
    if contexto is True:
        return getattr(ev, "contexto", None)
    return contexto or None


def construir(ev: Evaluacion, contexto: Any = True) -> Escena:
    """Escena de un régimen. `contexto` (opcional, por omisión el de la evaluación) agrega el entorno OSM
    como fondo; no cambia ninguna geometría ni chequeo de la escena."""
    if not isinstance(ev, Evaluacion):
        raise TypeError("construir() dibuja un solo régimen: pasa ev.general o ev.art_6_2_9, no la evaluación «ambos».")
    v = ev.verificacion
    e = v.emplazamiento
    lote = v.lote
    pts = lote.poligono
    f0, f1 = pts[lote.frente_arista], pts[(lote.frente_arista + 1) % len(pts)]
    lote_f = e.marco.a_marco(e.lote)
    lx0, _, lx1, _ = lote_f.bounds
    anc = lote.ancho_calle_m if lote.ancho_calle_m else ANCHO_CALLE_DIBUJO
    ext = min(3.0, 0.15 * (lx1 - lx0))
    calle = e.marco.a_mundo(box(lx0 - ext, -anc, lx1 + ext, 0))
    eje = e.marco.a_mundo(LineString([(lx0 - ext, -anc / 2), (lx1 + ext, -anc / 2)]))
    fallas, dudas = [], []
    for c in v.chequeos:
        if c.geometria_falla and c.estado in ("no_cumple", "por_confirmar"):
            g = shape(c.geometria_falla)
            if not g.is_empty:
                (fallas if c.estado == "no_cumple" else dudas).append((c.id, g))
    cotas = []
    for (a, b) in aristas(pts):
        cotas.append(Cota(a, b, fm(math.dist(a, b)), "lado"))
    for r in e.requisitos:
        c = _cota_retiro(e, r)
        if c:
            cotas.append(c)
    cortes = [c for c in (_corte(ev, "longitudinal"), _corte(ev, "transversal")) if c]
    vit = v.vit
    titulo = f"¿Cabe «{vit.nombre or vit.id}» en «{lote.nombre or lote.id}»?"
    zona = v.zona
    from .verificar import avisos_vit, origen_lote

    alto_txt = fm(vit.altura_total_m) if vit.altura_total_m is not None else "altura no publicada"
    avisos = [a["texto"] for a in avisos_vit(vit) if a["id"] != "altura_no_publicada"]
    zona_txt = f"zona {zona.zona}" if zona else "zona sin dato"
    lote_txt = f"{origen_lote(lote)['etiqueta']} de {num_es(e.lote.area, 1)} m²"
    sub = " · ".join(x for x in [
        lote.comuna, zona_txt, lote_txt,
        f"VIT {num_es(Polygon(vit.huella).area, 1)} m² de huella, {vit.pisos} pisos, {alto_txt}",
        *avisos,
    ] if x)
    notas = list(dict.fromkeys(v.observaciones + e.observaciones))
    calles_extra = []
    for r in e.requisitos:
        if r.es_frente and not r.principal:
            a_ = r.ancho_calle_m or ANCHO_CALLE_DIBUJO
            lado = r.segmento.buffer(a_, cap_style="flat", single_sided=True)  # un lado del deslinde...
            if lado.intersection(e.lote).area > 0.5 * lado.area:  # ...el que no es el lote
                lado = r.segmento.buffer(-a_, cap_style="flat", single_sided=True)
            calles_extra.append(lado.difference(e.lote))
    condiciones = [condicion_dict(c) for c in v.condiciones]
    estados = [c.estado for c in v.chequeos] + [c["estado"] for c in condiciones]
    if lote.ancho_calle_m is None:
        notas.append("Ancho de calle sin dato: la calle se dibuja con un ancho nominal.")
    return Escena(
        titulo=titulo, subtitulo=sub, veredicto=ev.veredicto, lote=e.lote, frente=(f0, f1), marco=e.marco,
        calle=calle, eje_calle=eje, ancho_calle=lote.ancho_calle_m, antejardin=e.antejardin,
        franja=e.franja_distanciamiento, edificable=e.area_edificable, huella=e.huella,
        huella_ok="no_cumple" not in estados, fallas=fallas, cotas=cotas,
        cortes=cortes, chequeos=[c.a_dict() for c in v.chequeos], definiciones=ev.definiciones, notas=notas,
        resultado=ev.a_dict(), regimen=v.regimen, regimen_txt=REGIMEN_TXT.get(v.regimen, v.regimen),
        adosamientos=[g for _, g in e.adosamientos()], condiciones=condiciones, dudas=dudas,
        titular=v.titular, calles_extra=[c for c in calles_extra if not c.is_empty],
        vit_nombre=vit.nombre or vit.id,
        vit_resumen=f"{num_es(Polygon(vit.huella).area, 1)} m² de huella · {vit.pisos} "
                    f"{'piso' if vit.pisos == 1 else 'pisos'} · {alto_txt}",
        lote_nombre=lote.nombre or lote.id,
        lote_resumen=" · ".join(x for x in [lote_txt, lote.comuna, zona_txt] if x),
        avisos_vit=avisos,
        deslindes=[(r.arista, r.lado, r.es_frente) for r in e.requisitos],
        contexto=contexto_para(ev, contexto),
    )
