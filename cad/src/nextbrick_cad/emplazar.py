"""Emplazar la huella de una VIT en un lote, según el régimen normativo.

Área edificable = lote − franja de antejardín (paralela a la arista de frente) − franja de
distanciamiento a cada otro deslinde. Lo que se exige a cada deslinde depende del régimen:

- `general` (plan regulador + OGUC art. 2.6.3): antejardín del plan; distanciamiento de la tabla
  del art. 2.6.3 según la altura y si la fachada que mira al deslinde tiene ventanas; si el plan
  fija uno propio, manda el mayor de los dos. Rasantes desde el deslinde (a nivel de suelo) y, hacia
  la calle, desde el eje de la calle. Se exigen las dos cosas a la vez.
- `art_6_2_9` (condominio de densificación predial): antejardín del plan rebajado al mínimo del
  artículo; distanciamientos propios (con vano / sin vano, en toda la altura, solo hacia vecinos);
  un muro sin ventanas puede ir pegado al deslinde (adosamiento) si su largo y su alto caben en el
  tope del artículo. Las rasantes se calculan pero el artículo no las menciona: no mandan.

Con un volumen prismático de altura H y ángulo α, la rasante pide H / tan α de distancia.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from shapely import affinity
from shapely.geometry import LineString, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from .formato import m as fm
from .geometria import (
    EPS, TOL, Marco, a_geojson, aristas, colocar, coords, intervalos_en_y, limpiar, mas_cercano_en,
    norm_angulo, normal_exterior, poligono, semiplano_marco, traslaciones_factibles,
)
from .modelos import REGIMENES, Fuente, Lote, Normativa, Punto, ReglaAdosamiento, Vit, Zona

MODOS_DISTANCIAMIENTO = ("por_fachada", "conservador")
ROTACIONES = (0.0, 90.0, 270.0, 180.0)  # orden de preferencia, relativo al frente
ADOSADO_TOL = 0.01  # m: a menos de 1 cm del deslinde, el muro se considera adosado

# Pasadas de la búsqueda automática: (exigir rasantes, permitir adosamiento). La primera que cabe gana.
PASADAS = {
    "general": ((True, False), (True, True)),
    "art_6_2_9": ((True, False), (True, True), (False, False), (False, True)),
}


def validar_regimen(regimen: str) -> str:
    if regimen not in REGIMENES:
        raise ValueError(f"régimen desconocido: {regimen!r} (use {REGIMENES} o «ambos»)")
    return regimen


@dataclass(frozen=True)
class Posicion:
    """Emplazamiento explícito: la huella se rota `rotacion_grados` (antihorario, en torno al (0,0)
    de la huella de la VIT) y su (0,0) se lleva a (x, y) del lote."""

    x: float
    y: float
    rotacion_grados: float = 0.0


@dataclass
class RequisitoArista:
    arista: int
    lado: str  # frente | fondo | izquierda | derecha | lateral
    p0: Punto
    p1: Punto
    es_frente: bool
    exigido_m: float | None  # antejardín (frente) o distanciamiento (vecinos). None = sin dato
    origen: str  # plan_regulador | oguc | oguc_supletorio | art_6_2_9 | sin_dato
    emplazar_m: float  # lo que se usa para ubicar cuando falta el exigido (o 0)
    con_vano: bool | None = None
    fachadas: list[int] = field(default_factory=list)
    plan_m: float | None = None  # lo que fija el plan, si fija algo
    oguc_m: float | None = None  # lo que pide la tabla de la OGUC
    tope_m: float | None = None  # art. 6.2.9: el antejardín no puede exigir más que esto
    rasante_grados: float | None = None  # None = sin dato
    rasante_origen: str = "sin_dato"
    rasante_m: float | None = None  # distancia que pide la rasante a un volumen de altura H
    rasante_desfase_m: float = 0.0  # frente: la rasante nace en el eje de la calle (ancho/2 afuera)
    adosable: bool = False
    adosamiento: dict[str, Any] | None = None  # largo del muro, del deslinde, %, alto permitido, motivo
    fuente: Fuente | None = None
    fuente_rasante: Fuente | None = None
    nota: str | None = None

    @property
    def segmento(self) -> LineString:
        return LineString([self.p0, self.p1])

    def distancia_ubicar(self, con_rasante: bool, adosar: bool) -> float:
        """Distancia al deslinde que se pide al buscar la posición."""
        if adosar and self.adosable:
            return 0.0
        d = self.exigido_m if self.exigido_m is not None else self.emplazar_m
        if con_rasante and self.rasante_m is not None:
            d = max(d, self.rasante_m - self.rasante_desfase_m)
        return max(d, 0.0)


@dataclass
class Emplazamiento:
    huella: Polygon
    origen: Punto
    rotacion_grados: float
    rotacion_respecto_frente_grados: float
    modo: str  # automatico | mejor_esfuerzo | manual | dxf
    cabe: bool  # dentro del área que exige el régimen
    requisitos: list[RequisitoArista]
    lote: Polygon
    marco: Marco
    altura_m: float | None
    con_vano: list[bool | None]
    antejardin: BaseGeometry
    franja_distanciamiento: BaseGeometry
    area_edificable: BaseGeometry
    regimen: str = "general"
    modo_distanciamiento: str = "por_fachada"
    observaciones: list[str] = field(default_factory=list)

    def retiro(self, i: int) -> float:
        """Distancia medida de la huella al deslinde i (frente: a la línea oficial, con signo)."""
        r = self.requisitos[i]
        if r.es_frente:
            return self.marco.a_marco(self.huella).bounds[1]
        return self.huella.distance(r.segmento)

    def adosado(self, i: int) -> bool:
        r = self.requisitos[i]
        return not r.es_frente and self.retiro(i) <= ADOSADO_TOL

    def adosamientos(self) -> list[tuple[RequisitoArista, LineString]]:
        """Muros pegados al deslinde: (requisito del deslinde, tramo del muro sobre el deslinde)."""
        out = []
        for r in self.requisitos:
            if not self.adosado(r.arista):
                continue
            tramo = self.huella.boundary.intersection(r.segmento.buffer(ADOSADO_TOL * 2, cap_style="flat"))
            lineas = [g for g in getattr(tramo, "geoms", [tramo]) if g.geom_type == "LineString" and g.length > ADOSADO_TOL]
            if lineas:
                out.append((r, max(lineas, key=lambda g: g.length)))
        return out

    def retiros_m(self) -> dict[str, float]:
        out: dict[str, float] = {}
        for r in self.requisitos:
            v = round(self.retiro(r.arista), 3) + 0.0
            out[r.lado] = min(out.get(r.lado, math.inf), v)
        orden = ["frente", "fondo", "izquierda", "derecha", "lateral"]
        return {k: out[k] for k in orden if k in out}

    def a_dict(self) -> dict[str, Any]:
        return {
            "huella": coords(self.huella, 4),
            "origen": [round(self.origen[0], 4) + 0.0, round(self.origen[1], 4) + 0.0],
            "rotacion_grados": round(self.rotacion_grados, 6) + 0.0,
            "rotacion_respecto_frente_grados": round(self.rotacion_respecto_frente_grados, 6) + 0.0,
            "modo": self.modo,
            "regimen": self.regimen,
            "modo_distanciamiento": self.modo_distanciamiento,
            "cabe_en_area_edificable": self.cabe,
            "retiros_m": self.retiros_m(),
            "retiros_por_arista": [
                {
                    "arista": r.arista, "lado": r.lado, "retiro_m": round(self.retiro(r.arista), 3) + 0.0,
                    "exigido_m": r.exigido_m, "origen": r.origen, "con_vano": r.con_vano,
                    "fachadas_vit": r.fachadas, "rasante_grados": r.rasante_grados,
                    "rasante_m": None if r.rasante_m is None else round(r.rasante_m, 3),
                    "adosable": r.adosable, "adosado": self.adosado(r.arista),
                }
                for r in self.requisitos
            ],
            "adosamientos": [
                {"arista": r.arista, "lado": r.lado, "largo_m": round(g.length, 3), "linea": a_geojson(g)}
                for r, g in self.adosamientos()
            ],
            "area_edificable": a_geojson(self.area_edificable),
            "observaciones": list(dict.fromkeys(self.observaciones)),
        }


# --------------------------------------------------------------------------- reglas


def distancia_oguc(normativa: Normativa, altura: float | None, con_vano: bool | None) -> float | None:
    """Distanciamiento del art. 2.6.3 para un muro prismático de altura H.

    La tabla se aplica «en cada una de las alturas consideradas separadamente»: un muro que llega
    a H pasa por todos los tramos que empiezan bajo H, y la parte más alta manda en toda la
    fachada (el volumen es un prisma). Se toma el mayor de esos tramos. Vano desconocido = con vano.
    """
    if altura is None or not normativa.tramos_distanciamiento:
        return None
    tramos = [t for t in normativa.tramos_distanciamiento if t.desde_m < altura - 1e-9] or normativa.tramos_distanciamiento[:1]
    return max(t.sin_vano_m if con_vano is False else t.con_vano_m for t in tramos)


def distancia_oguc_max(normativa: Normativa, altura: float | None) -> float | None:
    vals = [v for v in (distancia_oguc(normativa, altura, True), distancia_oguc(normativa, altura, False)) if v is not None]
    return max(vals) if vals else None


def rasante_oguc(normativa: Normativa, region: str | None) -> float | None:
    return normativa.rasante_por_region.get(region) if region else None


def distancia_rasante(altura: float | None, grados: float | None) -> float | None:
    """Distancia horizontal mínima a la línea de origen para que un volumen de altura H no la pase."""
    if altura is None or grados is None or grados <= 0:
        return None
    if grados >= 90:
        return 0.0
    return altura / math.tan(math.radians(grados))


def _lado(n: Punto) -> str:
    """Lado del deslinde según su normal exterior en el marco del frente (la calle está en −y)."""
    nx, ny = n
    if ny >= abs(nx) - 1e-9:
        return "fondo"
    if ny < -abs(nx) + 1e-9:
        return "lateral"  # mira hacia la calle pero no es la arista de frente
    return "derecha" if nx > 0 else "izquierda"


def _adosable(regla: ReglaAdosamiento | None, vit: Vit, cv: bool | None, largo_muro: float,
              largo_deslinde: float, modo: str) -> tuple[bool, dict[str, Any] | None]:
    """¿Puede ir pegado a este deslinde el muro que lo mira? Solo un muro sin ventanas."""
    if regla is None or modo == "conservador":
        return False, None
    alto_max = regla.altura_permitida(vit.pisos)
    pct = 100.0 * largo_muro / largo_deslinde if largo_deslinde > 0 else math.inf
    det = {
        "articulo": regla.articulo, "largo_muro_m": round(largo_muro, 3), "largo_deslinde_m": round(largo_deslinde, 3),
        "pct_deslinde": round(pct, 1), "pct_max": regla.pct_max_deslinde,
        "altura_m": vit.altura_total_m, "altura_max_m": alto_max,
    }
    motivos = []
    if cv is not False:
        motivos.append("la fachada que lo mira tiene ventanas" if cv else "no sabemos si la fachada que lo mira tiene ventanas")
    if alto_max is None or vit.altura_total_m is None:
        motivos.append("falta la altura de la VIT o el tope de altura del adosamiento")
    elif vit.altura_total_m > alto_max + TOL:
        motivos.append(f"la vivienda mide {fm(vit.altura_total_m)} y el adosamiento admite hasta {fm(alto_max)}")
    if pct > regla.pct_max_deslinde + 1e-6:
        motivos.append(f"el muro ocuparía el {pct:.0f}% del deslinde y se permite hasta el {regla.pct_max_deslinde:.0f}%")
    det["motivo"] = "; ".join(motivos) if motivos else None
    return not motivos, det


def requisitos(
    vit: Vit, lote: Lote, zona: Zona | None, normativa: Normativa, huella: Polygon,
    con_vano: list[bool | None], modo: str = "por_fachada", regimen: str = "general",
) -> list[RequisitoArista]:
    """Exigencia de retiro, rasante y adosamiento para cada deslinde del lote, según la huella ya orientada."""
    if modo not in MODOS_DISTANCIAMIENTO:
        raise ValueError(f"modo de distanciamiento desconocido: {modo!r} (use {MODOS_DISTANCIAMIENTO})")
    validar_regimen(regimen)
    r629 = normativa.regimen_6_2_9
    if regimen == "art_6_2_9" and r629 is None:
        raise ValueError("oguc.json no trae densificacion_predial_6_2_9: no se puede usar el régimen art_6_2_9")
    pts = lote.poligono
    marco = Marco.desde_frente(pts[lote.frente_arista], pts[(lote.frente_arista + 1) % len(pts)])
    h = vit.altura_total_m
    hpts = list(huella.exterior.coords)[:-1]
    h_ar = aristas(hpts)
    h_normales = [normal_exterior(a, b) for a, b in h_ar]
    h_largos = [math.dist(a, b) for a, b in h_ar]
    if len(con_vano) != len(h_ar):
        con_vano = [None] * len(h_ar)

    # rasante: bajo la norma general, la de la zona o la OGUC por región; bajo el 6.2.9 no rige
    # el plan, así que se calcula con la OGUC (y queda por confirmar)
    ras_oguc = rasante_oguc(normativa, lote.region_codigo)
    if regimen == "general" and zona is not None and zona.rasante is not None and zona.rasante.tipo == "valor":
        ras_grados, ras_origen, ras_fuente = zona.rasante.grados, "plan_regulador", zona.fuente
    elif regimen == "general" and zona is not None and zona.rasante is not None:
        ras_grados, ras_origen, ras_fuente = ras_oguc, "oguc", normativa.fuente_rasante
    else:
        ras_grados, ras_origen, ras_fuente = ras_oguc, "oguc_supletorio" if regimen == "general" else "oguc", normativa.fuente_rasante
    if ras_grados is None:
        ras_origen = "sin_dato"
    ras_m = distancia_rasante(h, ras_grados)

    out = []
    for i, (p0, p1) in enumerate(aristas(pts)):
        n_mundo = normal_exterior(p0, p1)
        fp0, fp1 = marco.punto_a_marco(*p0), marco.punto_a_marco(*p1)
        es_frente = i == lote.frente_arista
        lado = "frente" if es_frente else _lado(normal_exterior(fp0, fp1))
        fachadas = [j for j, nm in enumerate(h_normales) if nm[0] * n_mundo[0] + nm[1] * n_mundo[1] > 1e-6]
        vanos = [con_vano[j] for j in fachadas]
        if any(v is True for v in vanos):
            cv: bool | None = True
        elif vanos and all(v is False for v in vanos):
            cv = False
        else:
            cv = None
        # el muro que mira a este deslinde: el de mayor componente hacia él
        frontal = [j for j in fachadas if h_normales[j][0] * n_mundo[0] + h_normales[j][1] * n_mundo[1] > 0.999]
        largo_muro = max((h_largos[j] for j in frontal), default=0.0)
        nota = None
        plan_m = oguc_m = tope = None
        adosable, ados = False, None
        if es_frente:
            plan_m = zona.antejardin_m if zona else None
            fuente = zona.fuente if zona else None
            if regimen == "general":
                exigido = plan_m
                origen = "plan_regulador" if exigido is not None else "sin_dato"
                emplazar_m = exigido if exigido is not None else 0.0
            else:  # art. 6.2.9: el antejardín del plan puede bajar hasta el mínimo; si el plan no pide, no se pide
                tope = r629.antejardin_min_m  # type: ignore[union-attr]
                fuente = (r629.fuente or Fuente()).unir(zona.fuente if zona else None)  # type: ignore[union-attr]
                if plan_m is None:
                    exigido, origen, emplazar_m = None, "sin_dato", tope
                    nota = f"el plan no informa el antejardín; con el art. 6.2.9 nunca se exigen más de {fm(tope)}"
                else:
                    exigido, origen, emplazar_m = min(plan_m, tope), "art_6_2_9", min(plan_m, tope)
        elif regimen == "general":
            reg = zona.distanciamiento if zona else None
            oguc_m = distancia_oguc(normativa, h, cv) if modo == "por_fachada" else distancia_oguc_max(normativa, h)
            if reg is not None and reg.tipo == "valor":
                plan_m = reg.metros
            if oguc_m is None and plan_m is None:
                exigido, origen, fuente = None, "sin_dato", zona.fuente if zona else None
            elif plan_m is not None and (oguc_m is None or plan_m >= oguc_m - 1e-9):
                exigido, origen, fuente = plan_m, "plan_regulador", zona.fuente if zona else None
            else:
                exigido, fuente = oguc_m, normativa.fuente_distanciamiento
                if plan_m is not None:
                    origen = "oguc"
                    nota = f"el plan fija {fm(plan_m)} y la OGUC pide {fm(oguc_m)}: manda el mayor"
                else:
                    origen = "oguc" if (reg is not None and reg.tipo == "oguc") else "oguc_supletorio"
            emplazar_m = exigido or 0.0
            adosable, ados = _adosable(normativa.adosamiento, vit, cv, largo_muro, math.dist(p0, p1), modo)
        else:  # art. 6.2.9: con vano / sin vano en toda la altura, solo hacia los vecinos
            con, sin = r629.distanciamiento_con_vano_m, r629.distanciamiento_sin_vano_m  # type: ignore[union-attr]
            exigido = (sin if cv is False else con) if modo == "por_fachada" else max(con, sin)
            origen, fuente, emplazar_m = "art_6_2_9", r629.fuente, exigido  # type: ignore[union-attr]
            adosable, ados = _adosable(r629.adosamiento, vit, cv, largo_muro, math.dist(p0, p1), modo)  # type: ignore[union-attr]
        out.append(RequisitoArista(
            arista=i, lado=lado, p0=p0, p1=p1, es_frente=es_frente, exigido_m=exigido, origen=origen,
            emplazar_m=emplazar_m, con_vano=cv, fachadas=fachadas, plan_m=plan_m, oguc_m=oguc_m, tope_m=tope,
            rasante_grados=ras_grados, rasante_origen=ras_origen, rasante_m=ras_m,
            rasante_desfase_m=((lote.ancho_calle_m or 0.0) / 2 if es_frente else 0.0),
            adosable=adosable, adosamiento=ados, fuente=fuente, fuente_rasante=ras_fuente, nota=nota,
        ))
    return out


# --------------------------------------------------------------------------- áreas


def _franjas(lote_pol: Polygon, marco: Marco, reqs: list[RequisitoArista], *, con_rasante: bool,
             adosar: bool | set[int] = False):
    """(antejardín, franja de distanciamiento, área libre) en coordenadas del mundo.

    `adosar`: True = todo deslinde adosable va a 0; un conjunto = solo esas aristas (las adosadas).
    """
    frente = next(r for r in reqs if r.es_frente)
    a = frente.distancia_ubicar(con_rasante, False)
    lote_f = marco.a_marco(lote_pol)
    ante_f = lote_f.intersection(semiplano_marco(-1e5, a)) if a > 0 else Polygon()
    ante = marco.a_mundo(ante_f) if not ante_f.is_empty else Polygon()
    bandas = []
    for r in reqs:
        if r.es_frente:
            continue
        ados = (r.arista in adosar) if isinstance(adosar, set) else adosar
        d = r.distancia_ubicar(con_rasante, ados)
        if d > 0:
            bandas.append(r.segmento.buffer(d))
    franja = lote_pol.intersection(unary_union(bandas)).difference(ante) if bandas else Polygon()
    libre = lote_pol.difference(ante)
    if bandas:
        libre = libre.difference(unary_union(bandas))
    return ante, franja, libre


def _huella_marco(vit: Vit, rot_rel: float) -> Polygon:
    """Huella en el marco del frente: su fachada de frente mira a la calle (−y) y luego gira rot_rel."""
    return affinity.rotate(Polygon(vit.huella), -_angulo_frente_vit(vit) + rot_rel, origin=(0, 0))


def _angulo_frente_vit(vit: Vit) -> float:
    h = vit.huella
    a0, a1 = h[vit.frente_arista], h[(vit.frente_arista + 1) % len(h)]
    return math.degrees(math.atan2(a1[1] - a0[1], a1[0] - a0[0]))


def _objetivo_x(lote_f: Polygon, f: Polygon, ty: float) -> float:
    """tx que centra la caja de la huella en el ancho del lote a la profundidad donde queda."""
    _, fy0, _, fy1 = f.bounds
    banda = lote_f.intersection(semiplano_marco(ty + fy0, ty + fy1))
    bx0, _, bx1, _ = (banda if not banda.is_empty else lote_f).bounds
    fx0, _, fx1, _ = f.bounds
    return (bx0 + bx1) / 2 - (fx0 + fx1) / 2


def _buscar(f: Polygon, libre_f: BaseGeometry, lote_f: Polygon, hacia: float | None = None) -> tuple[float, float] | None:
    """Traslación (tx, ty) más cercana a la línea de antejardín y luego al centro (o, con `hacia`
    = −1/+1, lo más a la izquierda/derecha posible), o None si no cabe."""
    if libre_f.is_empty:
        return None
    t = traslaciones_factibles(f, libre_f.buffer(EPS, join_style="mitre"))
    if t.is_empty:
        return None
    ymin = t.bounds[1]
    # En un lote girado el borde inferior de la región factible puede quedar inclinado por el
    # redondeo: a la altura exacta ymin solo hay un punto. Se prueban alturas apenas mayores
    # (hasta 0,01 mm) y se toma la más baja que deja la huella tan centrada como la mejor.
    cands = []
    for dy in (0.0, 1e-9, 1e-7, 1e-6, 1e-5):
        ivs = intervalos_en_y(t, ymin + dy)
        if not ivs:
            continue
        objetivo = _objetivo_x(lote_f, f, ymin + dy) if hacia is None else hacia * 1e6
        tx = mas_cercano_en(ivs, objetivo)
        if tx is not None:
            cands.append((abs(tx - objetivo), dy, tx))
    if not cands:
        return None
    mejor = min(c[0] for c in cands)
    _, dy, tx = next(c for c in cands if c[0] <= mejor + 1e-6)
    return tx, ymin + dy


def _hacia(reqs: list[RequisitoArista]) -> float | None:
    """Hacia qué lado empujar la huella para adosarla: el deslinde izquierdo primero."""
    lados = {r.lado for r in reqs if r.adosable}
    if "izquierda" in lados:
        return -1.0
    if "derecha" in lados:
        return 1.0
    return None


def emplazar(
    vit: Vit, lote: Lote, zona: Zona | None, normativa: Normativa, *,
    regimen: str = "general", posicion: Posicion | None = None, modo_distanciamiento: str = "por_fachada",
    huella_dada: Polygon | None = None, con_vano_dado: list[bool | None] | None = None, modo: str | None = None,
) -> Emplazamiento:
    """Pone la VIT en el lote bajo `regimen` («general» o «art_6_2_9»).

    Sin `posicion`: prueba rotaciones 0/90/270/180 respecto del frente (0 = la fachada de frente
    de la VIT mira a la calle) y toma la primera que cabe, lo más cerca posible de la línea de
    antejardín y centrada. Primero exige también las rasantes y no adosa; si no cabe, prueba
    adosando los muros sin ventanas que el régimen permite; bajo el art. 6.2.9 prueba además sin
    rasantes (quedan por confirmar). Si nada cabe, devuelve el mejor esfuerzo (rotación 0, centrada,
    sobre la línea de antejardín) para poder dibujar la falla.
    Con `posicion`: usa esa (ver `Posicion`). Con `huella_dada`: usa ese polígono tal cual (DXF).
    """
    validar_regimen(regimen)
    obs: list[str] = []
    lote_pol = poligono(lote.poligono)
    pts = lote.poligono
    marco = Marco.desde_frente(pts[lote.frente_arista], pts[(lote.frente_arista + 1) % len(pts)])
    lote_f = marco.a_marco(lote_pol)
    altura = vit.altura_total_m
    if altura is None:
        obs.append("La VIT no informa su altura: no se pueden calcular rasantes ni el tramo de distanciamiento.")
    phi = _angulo_frente_vit(vit)
    theta = marco.angulo_grados
    vanos = list(vit.con_vano)
    if modo_distanciamiento == "por_fachada" and all(v is None for v in vanos):
        obs.append("La VIT no informa qué fachadas tienen ventanas: se supone que todas (lo más exigente).")

    def reqs_de(h: Polygon, cv: list[bool | None]) -> list[RequisitoArista]:
        return requisitos(vit, lote, zona, normativa, h, cv, modo_distanciamiento, regimen)

    if huella_dada is not None:
        huella = huella_dada
        vanos = con_vano_dado if con_vano_dado is not None else [None] * (len(huella.exterior.coords) - 1)
        h0 = list(huella.exterior.coords)
        v0, v1 = vit.huella[0], vit.huella[1]
        rot_abs = norm_angulo(math.degrees(math.atan2(h0[1][1] - h0[0][1], h0[1][0] - h0[0][0]))
                              - math.degrees(math.atan2(v1[1] - v0[1], v1[0] - v0[0])))
        c, s_ = math.cos(math.radians(rot_abs)), math.sin(math.radians(rot_abs))
        origen = (h0[0][0] - (c * v0[0] - s_ * v0[1]), h0[0][1] - (s_ * v0[0] + c * v0[1]))
        modo_final = modo or "dxf"
    elif posicion is not None:
        huella = colocar(vit.huella, posicion.rotacion_grados, (posicion.x, posicion.y))
        origen, rot_abs, modo_final = (posicion.x, posicion.y), norm_angulo(posicion.rotacion_grados), modo or "manual"
    else:
        elegido = None
        for con_rasante, adosar in PASADAS[regimen]:
            for rot in ROTACIONES:
                f = _huella_marco(vit, rot)
                reqs = reqs_de(marco.a_mundo(f), vanos)
                hacia = _hacia(reqs) if adosar else None
                if adosar and hacia is None:
                    continue  # nada que adosar: esta pasada sería igual a la anterior
                _, _, libre = _franjas(lote_pol, marco, reqs, con_rasante=con_rasante, adosar=adosar)
                sol = _buscar(f, marco.a_marco(libre), lote_f, hacia)
                if sol is not None:
                    elegido = (rot, f, sol, con_rasante, adosar)
                    break
            if elegido:
                break
        if elegido is None:
            rot = 0.0
            f = _huella_marco(vit, rot)
            reqs = reqs_de(marco.a_mundo(f), vanos)
            a = next(r for r in reqs if r.es_frente).distancia_ubicar(False, False)
            ty = a - f.bounds[1]
            sol = (_objetivo_x(lote_f, f, ty), ty)
            modo_final = modo or "mejor_esfuerzo"
            obs.append("La vivienda no cabe en el área edificable con ninguna orientación: se muestra centrada sobre la línea de antejardín.")
        else:
            rot, f, sol, con_rasante, adosar = elegido
            modo_final = modo or "automatico"
            if not con_rasante:
                obs.append("Solo cabe sin respetar las rasantes, que el art. 6.2.9 no menciona: queda por confirmar con la Dirección de Obras Municipales.")
        huella = marco.a_mundo(affinity.translate(f, sol[0], sol[1]))
        rot_abs = norm_angulo(theta - phi + rot)
        origen = marco.punto_a_mundo(sol[0], sol[1])  # el (0,0) de la huella rotada queda en la traslación

    rot_rel = norm_angulo(rot_abs - theta + phi)
    reqs = reqs_de(huella, vanos)
    for r in reqs:
        if r.nota:
            obs.append(f"Deslinde {r.lado}: {r.nota}.")
    emp = Emplazamiento(
        huella=huella, origen=origen, rotacion_grados=rot_abs, rotacion_respecto_frente_grados=rot_rel,
        modo=modo_final, cabe=False, requisitos=reqs, lote=lote_pol, marco=marco, altura_m=altura,
        con_vano=vanos, antejardin=Polygon(), franja_distanciamiento=Polygon(), area_edificable=Polygon(),
        regimen=regimen, modo_distanciamiento=modo_distanciamiento, observaciones=obs,
    )
    adosadas = {r.arista for r in reqs if emp.adosado(r.arista) and r.adosable}
    # «cabe» = dentro de lo que el régimen exige: bajo el 6.2.9 las rasantes no mandan
    _, _, libre = _franjas(lote_pol, marco, reqs, con_rasante=(regimen == "general"), adosar=adosadas)
    emp.cabe = bool(libre.buffer(TOL, join_style="mitre").contains(huella))
    ante, franja, edificable = _franjas(lote_pol, marco, reqs, con_rasante=False, adosar=adosadas)
    emp.antejardin, emp.franja_distanciamiento, emp.area_edificable = limpiar(ante), limpiar(franja), limpiar(edificable)
    return emp
