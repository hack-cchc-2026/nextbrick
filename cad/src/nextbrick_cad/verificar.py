"""Chequeos de la VIT emplazada: normas urbanísticas y condiciones de su aprobación.

Cada chequeo devuelve el objeto `chequeo` de ESQUEMAS.md con una frase que entiende cualquier
persona (coma decimal, «7,5 m») y su fuente. Un parámetro en `null` nunca hace fallar un
chequeo: deja `sin_dato` y la frase dice qué dato falta. Si el plan no trae distanciamiento o
rasante, se aplica la OGUC y la frase lo dice.

Dos regímenes (ver `emplazar.py`): `general` y `art_6_2_9`. Con `regimen="ambos"`, `verificar`
devuelve los dos resultados y una frase que los compara.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import Any, Callable

from shapely.ops import unary_union

from .emplazar import (ADOSADO_TOL, DENTRO_TOL, Emplazamiento, Posicion, RequisitoArista, emplazar, rasante_oguc,
                       validar_regimen)
from .formato import falta_es, lista_es, m, m2, normalizar, num_es, par_es, pct, region_oficial
from .geometria import TOL, a_geojson, poligono, semiplano_marco
from .modelos import POR_CONFIRMAR_DOM, Chequeo, Fuente, Lote, Normativa, Vit, Zona, falta_dato, veredicto

PR, AV = "plan_regulador", "aprobacion_vit"
LADO_TXT = {
    "fondo": "del fondo", "izquierda": "de la izquierda", "derecha": "de la derecha",
    "lateral": "lateral", "frente": "de la calle",
}
REGIMEN_TXT = {
    "general": "Norma general: plan regulador + OGUC",
    "art_6_2_9": "Densificación predial: OGUC art. 6.2.9",
}
FICHA_POR_CHEQUEO = {"zona_termica": "termico", "zona_sismica": "fundacion", "suelo": "fundacion", "sanitario": "sanitario"}
GEOIDE_OGUC = "el plan regulador (según geoide) no trae un valor propio; se aplica la OGUC"
FICHA_TXT = {"termico": "paquete térmico", "fundacion": "refuerzo de fundación", "sanitario": "solución sanitaria"}
FUENTE_OGUC_112 = Fuente("OGUC art. 1.1.2: el distanciamiento se mide desde el deslinde del predio y el adosamiento "
                         "es contiguo a él; se construye dentro del propio predio",
                         "https://www.bcn.cl/leychile/navegar?idNorma=8201")
NOTA_RASANTE_629 = ("El art. 6.2.9 solo deja fuera normas del plan regulador, y la rasante es de la OGUC: no exime de "
                    "rasantes (criterio a confirmar con la DOM).")

# Lo que el motor NO revisa: va en todo resultado, para que «cabe» no se lea como «cumple todo».
NO_REVISADO: list[dict[str, str]] = [
    {"id": "estacionamientos", "corto": "estacionamientos", "texto": "Dotación de estacionamientos que pide el plan regulador (el art. 6.2.9 no la "
                                        "exige hasta 4 viviendas)."},
    {"id": "cierros_ochavos", "corto": "cierros y ochavos", "texto": "Cierros, ochavos y líneas de edificación especiales de la ordenanza local."},
    {"id": "envolvente_adosamiento", "corto": "envolvente de 45° del adosamiento", "texto": "Envolvente de 45° del adosamiento desde su altura máxima, y el 80 % en "
                                              "primer piso (arts. 2.6.2 y 6.2.9 N° 4)."},
    {"id": "agrupamiento", "corto": "agrupamiento pareado o continuo", "texto": "Agrupamiento pareado o continuo: se verifica como edificación aislada."},
    {"id": "distanciamiento_calle", "corto": "distanciamiento hacia la calle", "texto": "Distanciamiento del art. 2.6.3 hacia la calle: hacia la calle se revisan "
                                             "el antejardín y la rasante."},
    {"id": "tramos_con_y_sin_vano", "corto": "tramos de fachada con y sin vanos", "texto": "Fachadas con tramos con y sin vanos: se usa la fachada completa (si tiene "
                                             "algún vano, cuenta con vano)."},
    {"id": "superficie_5_1_11", "corto": "superficie según art. 5.1.11", "texto": "Superficie edificada medida según el art. 5.1.11 (cara exterior de los "
                                         "muros, partes al 50 %): se usa la superficie declarada en la aprobación."},
    {"id": "area_verde_y_calles_anchas", "corto": "rasante frente a áreas verdes o calles anchas", "texto": "Rasante frente a un área verde pública o a calles de más de 100 m: "
                                                  "siempre se mide desde el eje de la calle."},
    {"id": "accesibilidad", "corto": "accesibilidad universal", "texto": "Accesibilidad universal (art. 4.1.7) y condiciones de habitabilidad del Título 4."},
    {"id": "proyectos_especialidad", "corto": "cálculo y especialidades", "texto": "Proyecto de cálculo estructural, mecánica de suelos y proyectos de "
                                              "especialidades (agua, alcantarillado, electricidad, gas)."},
    {"id": "terreno", "corto": "pendiente del terreno", "texto": "Pendiente del terreno y nivel de suelo natural: se supone un lote plano."},
]


@dataclass
class Verificacion:
    vit: Vit
    lote: Lote
    zona: Zona | None
    emplazamiento: Emplazamiento
    chequeos: list[Chequeo]
    observaciones: list[str] = field(default_factory=list)
    regimen: str = "general"
    condiciones: list[Chequeo] = field(default_factory=list)  # condiciones del régimen (art. 6.2.9)
    no_aplican: list[dict[str, Any]] = field(default_factory=list)  # normas del plan que el régimen deja fuera

    @property
    def veredicto(self) -> str:
        return veredicto(self.chequeos, self.condiciones)

    def chequeo(self, id: str) -> Chequeo:
        return next(c for c in self.chequeos if c.id == id)

    def condicion(self, id: str) -> Chequeo:
        return next(c for c in self.condiciones if c.id == id)

    @property
    def tambien(self) -> dict[str, list[str]]:
        """Lo que el veredicto no muestra: complementos que pide el lote, datos que faltan y lo que no se revisa."""
        todos = [*self.chequeos, *self.condiciones]
        comp = [c.ficha or FICHA_POR_CHEQUEO.get(c.id, c.id) for c in todos if c.estado == "requiere_complemento"]
        return {"complementos": list(dict.fromkeys(comp)),
                "faltan_datos": [c.id for c in todos if falta_dato(c)],
                "no_revisado": [x["id"] for x in NO_REVISADO]}

    @property
    def titular(self) -> str:
        """El veredicto en una línea, sin esconder complementos ni datos faltantes."""
        return _mayus(_parte(self)) + "."

    def a_dict(self) -> dict[str, Any]:
        d = {
            "vit": self.vit.id, "lote": self.lote.id, "regimen": self.regimen,
            "zona": self.zona.zona if self.zona else None,
            "comuna": self.lote.comuna,
            "emplazamiento": self.emplazamiento.a_dict(),
            "chequeos": [c.a_dict() for c in self.chequeos],
            "veredicto": self.veredicto,
            "titular": self.titular,
            "tambien": self.tambien,
            "avisos_vit": avisos_vit(self.vit),
            "origen_lote": origen_lote(self.lote),
            "observaciones": list(dict.fromkeys(self.observaciones + self.emplazamiento.observaciones)),
            "no_revisado": [dict(x) for x in NO_REVISADO],
        }
        if self.regimen == "art_6_2_9":
            d["condiciones_regimen"] = [condicion_dict(c) for c in self.condiciones]
            d["no_aplican"] = list(self.no_aplican)
        return d


@dataclass
class VerificacionAmbos:
    """Resultado con `regimen="ambos"`: los dos regímenes lado a lado y una frase que los compara."""

    general: Verificacion
    art_6_2_9: Verificacion

    regimen = "ambos"

    @property
    def comparacion(self) -> str:
        return frase_comparacion(self.general, self.art_6_2_9)

    @property
    def veredictos(self) -> dict[str, str]:
        return {"general": self.general.veredicto, "art_6_2_9": self.art_6_2_9.veredicto}

    def a_dict(self) -> dict[str, Any]:
        return {
            "vit": self.general.vit.id, "lote": self.general.lote.id, "regimen": "ambos",
            "veredictos": self.veredictos, "comparacion": self.comparacion,
            "general": self.general.a_dict(), "art_6_2_9": self.art_6_2_9.a_dict(),
        }


def condicion_dict(c: Chequeo) -> dict[str, Any]:
    det = c.detalle or {}
    out = {"id": c.id, "texto": det.get("texto"), "verificable": det.get("verificable"), "estado": c.estado,
           "frase": c.frase, "valor": c.valor, "limite": c.limite, "unidad": c.unidad,
           "fuente": c.fuente.a_dict() if c.fuente else None}
    extra = {k: v for k, v in det.items() if k not in ("texto", "verificable")}
    if extra:
        out["detalle"] = extra
    return out


def _ch(id, grupo, titulo, frase, estado, valor=None, limite=None, unidad=None, fuente=None, geom=None, ficha=None, detalle=None):
    return Chequeo(id=id, grupo=grupo, titulo=titulo, frase=frase, estado=estado, valor=valor, limite=limite,
                   unidad=unidad, fuente=fuente,
                   geometria_falla=a_geojson(geom) if geom is not None and not geom.is_empty else None,
                   ficha=ficha, detalle=detalle)


def _r(x: float | None, dec: int = 3) -> float | None:
    return None if x is None or not math.isfinite(x) else round(x, dec) + 0.0


def _zona_txt(zona: Zona | None) -> str:
    if zona is None:
        return "esta zona"
    return f"la zona {zona.zona}" + (f" de {zona.comuna}" if zona.comuna else "")


def _minus(s: str) -> str:
    return s[:1].lower() + s[1:] if s[:2] != s[:2].upper() else s


def _mayus(s: str) -> str:
    return s[:1].upper() + s[1:]


def _es_629(e: Emplazamiento) -> bool:
    return e.regimen == "art_6_2_9"


# --------------------------------------------------------------------------- normas urbanísticas


def _sin_zona(id: str, titulo: str, lote: Lote) -> Chequeo:
    return _ch(id, PR, titulo,
               f"No encontramos la zona del plan regulador de este lote (comuna {lote.comuna or 'sin dato'}, "
               f"zona {lote.zona or 'sin dato'}): no se puede verificar.", "sin_dato")


def avisos_vit(vit: Vit) -> list[dict[str, str]]:
    """Marcas visibles de una VIT con datos incompletos: dimensiones inferidas, altura no publicada."""
    out = []
    crudo = vit.crudo if isinstance(vit.crudo, dict) else {}
    if crudo.get("dimensiones_inferidas"):
        out.append({"id": "dimensiones_inferidas", "texto": "dimensiones inferidas",
                    "detalle": "Las medidas de la huella se infirieron de la ficha (no están acotadas): el resultado "
                               "depende de esa lectura."})
    if vit.altura_total_m is None:
        out.append({"id": "altura_no_publicada", "texto": "altura no publicada",
                    "detalle": "La ficha no publica la altura total: lo que depende de ella (distanciamiento por tramo "
                               "de la OGUC, rasantes, altura en metros) queda sin dato."})
    return out


ETIQUETA_MINVU = "polígono de proyecto Minvu (geoide)"
NOTA_CONJUNTO = "sitio de un conjunto completo, no un lote individual"


def es_conjunto(lote: Lote) -> bool:
    """El polígono es el sitio de un conjunto habitacional entero (`escala: "conjunto"`), no un predio."""
    return isinstance(lote.crudo, dict) and lote.crudo.get("escala") == "conjunto"


def origen_lote(lote: Lote) -> dict[str, Any]:
    """«polígono de proyecto Minvu (geoide)», «lote real (OpenStreetMap)» o «lote ficticio», con su fuente.

    `tipo`: real_minvu | real_osm | real | ficticio. Si el polígono es el sitio de un conjunto entero, además
    `escala: "conjunto"` y `nota_escala` (en palabras); si no, esas claves no van.
    """
    crudo = lote.crudo if isinstance(lote.crudo, dict) else {}
    f = crudo.get("fuente") if isinstance(crudo.get("fuente"), dict) else {}
    txt_f = str(f.get("texto") or "")
    if lote.ficticio:
        tipo, etiqueta = "ficticio", "lote ficticio"
    elif crudo.get("origen") == "minvu_geoide":
        tipo, etiqueta = "real_minvu", ETIQUETA_MINVU
    elif "openstreetmap" in (txt_f + str(f.get("url") or "")).lower():
        tipo, etiqueta = "real_osm", "lote real (OpenStreetMap)"
    else:
        tipo, etiqueta = "real", "lote real"
    out = {"tipo": tipo, "etiqueta": etiqueta, "nota": lote.nota_ficticio, "fuente": txt_f or None, "url": f.get("url")}
    if es_conjunto(lote):  # solo entonces: la respuesta de los demás lotes queda byte a byte igual que antes
        out.update(escala="conjunto", nota_escala=NOTA_CONJUNTO)
    return out


def chequeo_dentro_lote(vit: Vit, lote: Lote, zona: Zona | None, e: Emplazamiento, nv: Normativa) -> Chequeo:
    """La huella entera dentro del lote (1 mm de tolerancia). Si no, «no cumple» y se dibuja lo que sobresale."""
    t = "Dentro del lote"
    fuera = e.fuera
    if fuera.is_empty:
        return _ch("dentro_del_lote", PR, t, "La vivienda queda entera dentro del lote.", "cumple", 0.0, 0.0, "m2",
                   FUENTE_OGUC_112)
    cruces = {r.arista: -e.retiro(r.arista) for r in e.requisitos if e.retiro(r.arista) < -DENTRO_TOL}
    partes_txt = []
    for i, d in sorted(cruces.items(), key=lambda x: -x[1]):
        r = e.requisitos[i]
        donde = "hacia la calle" if r.es_frente else f"dentro del predio vecino {LADO_TXT[r.lado]}"
        partes_txt.append(f"{falta_es(d)} {donde}")
    area = fuera.area
    frase = (f"La vivienda sale del lote: {m2(area, 2) if area < 0.1 else m2(area)} quedan fuera"
             + (f", hasta {lista_es(partes_txt)}" if partes_txt else "") + ". Se construye dentro del propio predio.")
    hb = e.marco.a_marco(e.huella).bounds
    lb = e.marco.a_marco(e.lote).bounds
    if hb[2] - hb[0] > lb[2] - lb[0] + DENTRO_TOL and hb[3] - hb[1] > lb[2] - lb[0] + DENTRO_TOL:
        frase += (f" El lote mide {m(lb[2] - lb[0])} de ancho y la vivienda {m(hb[2] - hb[0])}: no cabe ni pegada a "
                  "los deslindes.")
    return _ch("dentro_del_lote", PR, t, frase, "no_cumple", _r(area, 3), 0.0, "m2", FUENTE_OGUC_112, fuera,
               detalle={"fuera_m2": _r(area, 3), "cruza_m": {e.requisitos[i].lado: _r(d) for i, d in cruces.items()}})


def chequeo_uso(vit: Vit, lote: Lote, zona: Zona | None, e: Emplazamiento, nv: Normativa) -> Chequeo:
    t = "Uso de suelo: vivienda"
    if zona is None:
        return _sin_zona("uso_suelo", t, lote)
    z = _zona_txt(zona)
    usos = (zona.usos_permitidos_txt or "").strip()
    cita = f"«{usos[:140]}{'…' if len(usos) > 140 else ''}»" if usos else ""
    if zona.vivienda_permitida is True:
        return _ch("uso_suelo", PR, t, f"En {z} se permite construir vivienda.", "cumple", "vivienda", None, None, zona.fuente)
    if zona.vivienda_permitida is False:
        extra = f" Usos permitidos: {cita}." if cita else ""
        return _ch("uso_suelo", PR, t, f"En {z} no se permite vivienda.{extra}", "no_cumple", "vivienda", None, None, zona.fuente)
    extra = f" Hay que leer los usos permitidos: {cita}." if cita else ""
    return _ch("uso_suelo", PR, t, f"No pudimos decidir si en {z} se permite vivienda.{extra}", "sin_dato",
               "vivienda", None, None, zona.fuente)


def chequeo_sdpm(vit: Vit, lote: Lote, zona: Zona | None, e: Emplazamiento, nv: Normativa) -> Chequeo:
    t = "Tamaño mínimo del lote (subdivisión predial mínima)"
    if zona is None:
        return _sin_zona("subdivision_predial_minima", t, lote)
    a = e.lote.area
    if zona.sdpm_m2 is None:
        return _ch("subdivision_predial_minima", PR, t,
                   f"El plan regulador no informa la subdivisión predial mínima de {_zona_txt(zona)}: no se puede verificar.",
                   "sin_dato", _r(a, 2), None, "m2", zona.fuente)
    if a >= zona.sdpm_m2 - 1e-6:
        return _ch("subdivision_predial_minima", PR, t,
                   f"El lote tiene {m2(a)}; en {_zona_txt(zona)} un lote debe tener al menos {m2(zona.sdpm_m2)}.",
                   "cumple", _r(a, 2), zona.sdpm_m2, "m2", zona.fuente)
    va, vl = par_es(a, zona.sdpm_m2, 1, "m²")
    return _ch("subdivision_predial_minima", PR, t,
               f"El lote tiene {va}, menos que los {vl} mínimos de {_zona_txt(zona)}. "
               "(La regla es para lotes nuevos: si el lote ya existe, revisar con la Dirección de Obras.)",
               "no_cumple", _r(a, 2), zona.sdpm_m2, "m2", zona.fuente)


def chequeo_antejardin(vit: Vit, lote: Lote, zona: Zona | None, e: Emplazamiento, nv: Normativa) -> Chequeo:
    t = "Antejardín"
    frentes = [r for r in e.requisitos if r.es_frente]

    def holgura(r: RequisitoArista) -> float:
        lim = r.exigido_m if r.exigido_m is not None else (r.tope_m or 0.0)
        return e.retiro(r.arista) - lim

    req = min(frentes, key=holgura)
    ret = e.retiro(req.arista)
    esquina = len(frentes) > 1
    cual = ("" if not esquina else
            (" (frente principal)" if req.principal else f" (la calle {LADO_TXT[req.lado]}, en la esquina)"))
    if zona is None and not _es_629(e):
        return _sin_zona("antejardin", t, lote)
    fuente = req.fuente or (zona.fuente if zona else None)
    if _es_629(e):
        tope = req.tope_m or 0.0
        if req.exigido_m is None:
            if ret >= tope - TOL:
                return _ch("antejardin", PR, t,
                           f"El plan regulador no informa el antejardín de {_zona_txt(zona)}, pero con el art. 6.2.9 nunca se "
                           f"exigen más de {m(tope)} y la vivienda queda a {m(ret)} de la calle.",
                           "cumple", _r(ret), tope, "m", fuente)
            return _ch("antejardin", PR, t,
                       f"La vivienda queda a {m(max(ret, 0))} de la calle. El plan regulador no informa el antejardín de "
                       f"{_zona_txt(zona)}; con el art. 6.2.9 se exige el del plan rebajado hasta {m(tope)}: no se puede verificar.",
                       "sin_dato", _r(ret), tope, "m", fuente)
        if req.plan_m == 0:
            motivo = "el plan no pide antejardín, así que el art. 6.2.9 tampoco"
        elif req.plan_m is not None and req.plan_m > tope:
            motivo = f"el plan pide {m(req.plan_m)} y el art. 6.2.9 lo rebaja a {m(tope)}"
        else:
            motivo = f"el plan pide {m(req.exigido_m)}, que no supera el mínimo de {m(tope)} del art. 6.2.9"
    else:
        if req.exigido_m is None:
            return _ch("antejardin", PR, t,
                       f"El plan regulador no informa el antejardín de {_zona_txt(zona)}: no se puede verificar. "
                       f"La vivienda queda a {m(max(ret, 0))} de la calle.", "sin_dato", _r(ret), None, "m", fuente)
        motivo = f"el antejardín exige {m(req.exigido_m)}"
    if ret >= req.exigido_m - TOL:
        todos = " (lo más justo de sus {} frentes)".format(len(frentes)) if esquina else ""
        return _ch("antejardin", PR, t, f"La vivienda queda a {m(ret)} de la reja de la calle{todos}; {motivo}.",
                   "cumple", _r(ret), req.exigido_m, "m", fuente)
    if req.principal:
        franja = e.marco.a_mundo(semiplano_marco(-1e5, req.exigido_m))
    else:
        franja = req.segmento.buffer(req.exigido_m, cap_style="flat")
    falla = e.huella.intersection(franja)
    va, vl = par_es(max(ret, 0.0), req.exigido_m)
    lugar = f"queda a {va} de la calle{cual}" if ret >= 0 else f"se mete {m(-ret)} en la calle{cual}"
    return _ch("antejardin", PR, t,
               f"La vivienda {lugar} y {motivo.replace(m(req.exigido_m), vl)}: entra {falta_es(req.exigido_m - ret)} en "
               "la franja donde no se construye.", "no_cumple", _r(ret), req.exigido_m, "m", fuente, falla)


def _vano_txt(r: RequisitoArista, modo: str) -> str:
    if modo == "conservador":
        return "en modo conservador se usa la mayor distancia de la tabla"
    if r.con_vano is True:
        return "la fachada que mira hacia allá tiene ventanas"
    if r.con_vano is False:
        return "la fachada que mira hacia allá no tiene ventanas"
    return "no sabemos si la fachada que mira hacia allá tiene ventanas (se supone que sí)"


def _origen_txt(r: RequisitoArista, vit: Vit, modo: str) -> str:
    """Por qué se exige esa distancia, en una frase corta."""
    h = m(vit.altura_total_m)
    if r.origen in ("plan_regulador", "plan_sin_altura"):
        extra = f"; la OGUC pediría {m(r.oguc_m)}" if r.oguc_m is not None else ""
        return f"lo fija el plan regulador{extra}"
    if r.origen == "oguc_supletorio":
        return f"{GEOIDE_OGUC}: con {h} de alto, y como {_vano_txt(r, modo)}, pide {m(r.exigido_m)}"
    if r.origen == "oguc":
        base = f"con {h} de alto la OGUC exige {m(r.exigido_m)}, porque {_vano_txt(r, modo)}"
        return base + (f", más que los {m(r.plan_m)} del plan" if r.plan_m is not None else "")
    if r.origen == "art_6_2_9":
        return f"el art. 6.2.9 pide {m(r.exigido_m)} en toda la altura, porque {_vano_txt(r, modo)}"
    return "sin dato"


def _ados_txt(r: RequisitoArista, largo: float, ret: float = 0.0) -> str:
    a = r.adosamiento or {}
    pct_muro = 100 * largo / max(r.segmento.length, 1e-9)
    donde = (f"va pegada al deslinde {LADO_TXT[r.lado]}" if ret <= ADOSADO_TOL else
             f"va a {m(ret)} del deslinde {LADO_TXT[r.lado]} (el art. 6.2.9 N° 4 permite el muro de adosamiento hasta a "
             f"{m(r.adosado_max_m)} del deslinde en proyectos de hasta 4 viviendas, cerrando ese espacio)")
    art = "2.6.2" if a.get("articulo") in (None, "2.6.2") else a.get("articulo")
    return (f"{donde} con un muro sin ventanas de {m(largo)} ({num_es(pct_muro, 1 if pct_muro < 10 else 0)} % del "
            f"deslinde; el art. {art} admite hasta {num_es(a.get('pct_max'), 0)} % y {m(a.get('altura_max_m'))} de alto); "
            "la parte adosada no lleva distanciamiento ni rasante en ese deslinde")


def chequeo_distanciamientos(vit: Vit, lote: Lote, zona: Zona | None, e: Emplazamiento, nv: Normativa) -> Chequeo:
    t = "Distancia a los vecinos (distanciamientos)"
    if zona is None and not _es_629(e):
        return _sin_zona("distanciamientos", t, lote)
    reqs = [r for r in e.requisitos if not r.es_frente]
    adosados = {r.arista: g.length for r, g in e.adosamientos()}
    filas = []
    for r in reqs:
        ret = e.retiro(r.arista)
        if r.arista in adosados:
            est = "cumple" if r.adosable else "no_cumple"
        elif r.exigido_m is None:
            est = "sin_dato"
        else:
            est = "cumple" if ret >= r.exigido_m - TOL else "no_cumple"
            if est == "cumple" and r.oguc_max_sin_altura_m is not None and ret < r.oguc_max_sin_altura_m - TOL:
                est = "sin_dato"  # cumple con el plan, pero la OGUC podría pedir más según la altura, que no se conoce
        filas.append((r, ret, est))
    detalle = {
        f"{r.lado}_{r.arista}": {
            "lado": r.lado, "retiro_m": _r(ret), "exigido_m": r.exigido_m, "con_vano": r.con_vano, "origen": r.origen,
            "plan_m": r.plan_m, "oguc_m": r.oguc_m, "rasante_m": _r(r.rasante_m), "adosado": r.arista in adosados,
            "adosamiento": r.adosamiento, "estado": est,
        }
        for r, ret, est in filas
    }
    if not filas:
        return _ch("distanciamientos", PR, t, "El lote no tiene deslindes con vecinos.", "cumple", detalle=detalle)
    malos = [(r, ret) for r, ret, est in filas if est == "no_cumple"]
    if malos:
        def falta(x):
            r, ret = x
            return (r.exigido_m or 0) - ret if r.arista not in adosados else math.inf
        peor, ret = max(malos, key=falta)
        if peor.arista in adosados:
            motivo = (peor.adosamiento or {}).get("motivo") or "este régimen no permite adosar"
            frase = (f"La vivienda queda pegada al deslinde {LADO_TXT[peor.lado]}, y ahí no se puede adosar: {motivo}. "
                     f"Tendría que quedar a {m(peor.exigido_m)} ({_origen_txt(peor, vit, e.modo_distanciamiento)}).")
        elif ret < 0:
            frase = (f"La vivienda cruza el deslinde {LADO_TXT[peor.lado]}: se mete {m(-ret)} en el predio vecino, y "
                     f"tendría que quedar a {m(peor.exigido_m)} ({_origen_txt(peor, vit, e.modo_distanciamiento)}).")
        else:
            va, vl = par_es(ret, peor.exigido_m or 0.0)
            frase = (f"La vivienda queda a {va} del vecino {LADO_TXT[peor.lado]} y se exigen {vl} "
                     f"({_origen_txt(peor, vit, e.modo_distanciamiento)}): le faltan {falta_es((peor.exigido_m or 0) - ret)}.")
        otros = [r for r, _ in malos if r is not peor]
        if otros:
            frase += " También falla hacia " + lista_es([f"el vecino {LADO_TXT[r.lado]}" for r in otros]) + "."
        geom = unary_union([e.huella.intersection(r.segmento.buffer(max(r.exigido_m or 0, ADOSADO_TOL * 5)))
                            for r, _ in malos])
        return _ch("distanciamientos", PR, t, frase, "no_cumple", _r(ret), peor.exigido_m, "m",
                   peor.fuente, geom, detalle=detalle)
    sin = [r for r, _, est in filas if est == "sin_dato"]
    if sin:
        motivo = ("la VIT no informa su altura, y la distancia exigida depende de ella" if vit.altura_total_m is None
                  else "falta la tabla de distanciamientos de la OGUC (art. 2.6.3)")
        cerca = min(filas, key=lambda f: f[1])
        con_plan = [(r, ret) for r, ret, est in filas if est == "sin_dato" and r.oguc_max_sin_altura_m is not None]
        if con_plan:
            r0, ret0 = min(con_plan, key=lambda f: f[1])
            return _ch("distanciamientos", PR, t,
                       f"La vivienda queda a {m(ret0)} del vecino {LADO_TXT[r0.lado]}: cumple los {m(r0.exigido_m)} del plan "
                       f"regulador, pero la OGUC pide más según la altura (hasta {m(r0.oguc_max_sin_altura_m)}) y manda el "
                       "mayor; la VIT no informa su altura, así que no se puede verificar.",
                       "sin_dato", _r(ret0), r0.exigido_m, "m", r0.fuente, detalle=detalle)
        return _ch("distanciamientos", PR, t,
                   f"No se puede verificar: {motivo}. La vivienda queda a {m(cerca[1])} del vecino {LADO_TXT[cerca[0].lado]}.",
                   "sin_dato", _r(cerca[1]), None, "m", zona.fuente if zona else None, detalle=detalle)
    separados = [(r, ret) for r, ret, _ in filas if r.arista not in adosados]
    partes = []
    valor = limite = fuente = None
    if separados:
        cerca, ret = min(separados, key=lambda f: f[1])
        partes.append(f"La vivienda queda a {m(ret)} del vecino {LADO_TXT[cerca.lado]}, el más cercano; ahí se exigen "
                      f"{m(cerca.exigido_m)} ({_origen_txt(cerca, vit, e.modo_distanciamiento)})")
        justo, rj = min(separados, key=lambda f: f[1] - (f[0].exigido_m or 0))
        if justo is not cerca:
            partes.append(f"el margen más justo es hacia el vecino {LADO_TXT[justo.lado]}: {m(rj)} contra {m(justo.exigido_m)}")
        valor, limite, fuente = _r(ret), cerca.exigido_m, cerca.fuente
    for r in reqs:
        if r.arista in adosados:
            partes.append(_ados_txt(r, adosados[r.arista], e.retiro(r.arista)))
            fa = r.fuente_adosamiento or r.fuente
            fuente = fa if fuente is None else (fuente.unir(fa) if fa else fuente)
            if valor is None:
                valor = _r(max(e.retiro(r.arista), 0.0))
    frase = _mayus("; ".join(partes)) + "."
    return _ch("distanciamientos", PR, t, frase, "cumple", valor, limite, "m", fuente, detalle=detalle)


def chequeo_rasante(vit: Vit, lote: Lote, zona: Zona | None, e: Emplazamiento, nv: Normativa) -> Chequeo:
    t = "Rasantes"
    if zona is None and not _es_629(e):
        return _sin_zona("rasante", t, lote)
    h = vit.altura_total_m
    fuente_zona = zona.fuente if zona else None
    if h is None:
        return _ch("rasante", PR, t, "La VIT no informa su altura: no se pueden revisar las rasantes.", "sin_dato",
                   None, None, "m", fuente_zona)
    reqs = e.requisitos
    if all(r.rasante_grados is None for r in reqs):
        return _ch("rasante", PR, t,
                   f"No se puede verificar: falta el ángulo de rasante de la OGUC para la región {lote.region_codigo or 'sin dato'}.",
                   "sin_dato", h, None, "m", fuente_zona)
    filas = []
    exentos = []
    for r in reqs:
        if r.rasante_grados is None:
            continue
        if e.adosado(r.arista) and r.adosable:
            exentos.append(r)  # art. 2.6.2, inciso final (y 6.2.9 N° 4): la parte adosada no lleva rasante
            continue
        d = e.retiro(r.arista) + (r.rasante_desfase_m if r.es_frente else 0.0)
        tg = math.inf if r.rasante_grados >= 90 else math.tan(math.radians(r.rasante_grados))
        permitida = max(d, 0.0) * tg
        filas.append((permitida - h, r, d, permitida))
    filas.sort(key=lambda f: f[0])
    art_ados = "6.2.9 N° 4" if _es_629(e) else "2.6.2, inciso final"
    exento_txt = (" Hacia " + lista_es([f"el deslinde {LADO_TXT[r.lado]}" for r in exentos]) +
                  f" la vivienda va adosada: la parte adosada no lleva rasante (art. {art_ados})."
                  if exentos else "")
    if not filas:
        return _ch("rasante", PR, t, f"Con {m(h)} de alto.{exento_txt}", "cumple", h, None, "m",
                   exentos[0].fuente_adosamiento if exentos else fuente_zona)
    margen, peor, d, permitida = filas[0]
    ang = num_es(peor.rasante_grados, 1)
    pide = peor.rasante_m or 0.0
    fuente = peor.fuente_rasante
    detalle: dict[str, Any] = {
        f"{r.lado}_{r.arista}": {"lado": r.lado, "distancia_m": _r(dd), "altura_permitida_m": _r(p, 2),
                                 "grados": r.rasante_grados, "distancia_pedida_m": _r(r.rasante_m),
                                 "desde": "eje de la calle" if r.es_frente else "deslinde a nivel de suelo"}
        for _, r, dd, p in filas
    }
    detalle["origen"] = peor.rasante_origen
    origen = {"oguc_supletorio": f" ({GEOIDE_OGUC}: {ang}° en la {region_oficial(lote.region_codigo)})",
              "oguc": f" (OGUC, {ang}° en la {region_oficial(lote.region_codigo)})",
              "oguc_sobre_plan": (f" (OGUC, {ang}° en la {region_oficial(lote.region_codigo)}: el plan fija "
                                  f"{num_es(peor.rasante_plan_grados, 1)}°, menos exigente, y el art. 2.6.3 solo le "
                                  "permite ser más exigente)"),
              "plan_regulador": f" (la fija el plan regulador en {ang}°)"}.get(peor.rasante_origen, "")
    r_oguc = rasante_oguc(nv, lote.region_codigo)
    if peor.rasante_origen == "plan_regulador" and r_oguc is not None and (peor.rasante_grados or 0) > r_oguc + 1e-9:
        origen = (f" (la fija el plan regulador en {ang}°, menos exigente que los {num_es(r_oguc, 1)}° de la OGUC: en la "
                  f"región {lote.region_codigo} el art. 2.6.3 permite que el plan pida menos)")
    desde = ("desde el eje de la calle" if peor.es_frente and lote.ancho_calle_m else
             "desde la línea de la calle (sin ancho de calle)" if peor.es_frente else f"desde el deslinde {LADO_TXT[peor.lado]}")
    base = (f"Con {m(h)} de alto, la rasante de {ang}°{origen} pide quedar a {m(pide)} de cada deslinde "
            f"(hacia la calle, medido desde el eje)")
    detalle["exentos_por_adosamiento"] = [r.lado for r in exentos]
    if margen >= -TOL:
        frase = (f"{base}. El punto más justo está {desde}: a {m(d)} la rasante permite {m(permitida)} y la vivienda "
                 f"mide {m(h)}.{exento_txt}")
        if _es_629(e):
            frase += " " + NOTA_RASANTE_629
        return _ch("rasante", PR, t, frase, "cumple", h, _r(permitida, 2), "m", fuente, detalle=detalle)
    piezas, malos = [], []
    for mg, r, dd, p in filas:
        if mg >= -TOL:
            continue
        malos.append(r)
        dr = r.rasante_m or 0.0
        if r.es_frente and r.principal:
            piezas.append(e.huella.intersection(e.marco.a_mundo(semiplano_marco(-1e5, dr - r.rasante_desfase_m))))
        elif r.es_frente:
            piezas.append(e.huella.intersection(r.segmento.buffer(max(dr - r.rasante_desfase_m, ADOSADO_TOL * 5),
                                                                  cap_style="flat")))
        else:
            piezas.append(e.huella.intersection(r.segmento.buffer(max(dr, ADOSADO_TOL * 5))))
    vp, vh = par_es(permitida, h)
    frase = (f"{base}. {_mayus(desde)} la vivienda queda a {m(max(d, 0.0))}, donde la rasante permite solo {vp} de "
             f"alto y la vivienda mide {vh}: el techo pasa la rasante y faltan {falta_es(pide - d)} de distancia.")
    otros = [r for r in malos if r is not peor]
    if otros:
        frase += " También pasa la rasante hacia " + lista_es(
            ["la calle" if r.es_frente else f"el vecino {LADO_TXT[r.lado]}" for r in otros]) + "."
    frase += exento_txt
    if _es_629(e):
        frase += " " + NOTA_RASANTE_629
    return _ch("rasante", PR, t, frase, "no_cumple", h, _r(permitida, 2), "m", fuente, unary_union(piezas), detalle=detalle)


def chequeo_cos(vit: Vit, lote: Lote, zona: Zona | None, e: Emplazamiento, nv: Normativa) -> Chequeo:
    t = "Ocupación de suelo (COS)"
    if zona is None:
        return _sin_zona("ocupacion_suelo", t, lote)
    a, hu = e.lote.area, poligono(vit.huella).area
    ratio = hu / a if a > 0 else math.inf
    if zona.cos is None:
        return _ch("ocupacion_suelo", PR, t,
                   f"La vivienda ocupa {m2(hu)} del suelo, el {pct(ratio)} del lote; el plan regulador no informa "
                   f"el máximo de {_zona_txt(zona)}.", "sin_dato", _r(ratio, 4), None, "coeficiente", zona.fuente)
    ok = ratio <= zona.cos + 1e-9
    vr, vl = par_es(100 * ratio, 100 * zona.cos, 1, "%")
    frase = (f"La vivienda ocupa {m2(hu)} del suelo, el {vr} del lote de {m2(a)}; "
             f"{'aquí se permite' if ok else 'pero aquí se permite solo'} hasta el {vl}.")
    return _ch("ocupacion_suelo", PR, t, frase, "cumple" if ok else "no_cumple", _r(ratio, 4), zona.cos, "coeficiente", zona.fuente)


def chequeo_cc(vit: Vit, lote: Lote, zona: Zona | None, e: Emplazamiento, nv: Normativa) -> Chequeo:
    t = "Constructibilidad (CC)"
    if zona is None:
        return _sin_zona("constructibilidad", t, lote)
    a = e.lote.area
    sup = vit.sup_edificada_total_m2
    nota = ""
    if sup is None and vit.pisos:
        sup = poligono(vit.huella).area * vit.pisos
        nota = " (superficie estimada como huella × pisos)"
    if sup is None:
        return _ch("constructibilidad", PR, t, "La VIT no informa su superficie edificada: no se puede verificar.",
                   "sin_dato", None, zona.cc, "coeficiente", zona.fuente)
    ratio = sup / a if a > 0 else math.inf
    nota_5111 = ("" if nota else " La superficie es la declarada en la aprobación de la VIT; el art. 5.1.11 la mide "
                 "hasta la cara exterior de los muros, lo que puede dar algo más.")
    if zona.cc is None:
        base = f"Se construyen {m2(sup)} en total{nota} en un lote de {m2(a)}: {num_es(ratio, 2)} veces la superficie del lote"
        return _ch("constructibilidad", PR, t, f"{base}; el plan regulador no informa el máximo de {_zona_txt(zona)}.{nota_5111}",
                   "sin_dato", _r(ratio, 4), None, "coeficiente", zona.fuente)
    ok = ratio <= zona.cc + 1e-9
    vr, vl = par_es(ratio, zona.cc, 2, "")
    base = f"Se construyen {m2(sup)} en total{nota} en un lote de {m2(a)}: {vr} veces la superficie del lote"
    frase = f"{base}; {'aquí se permite' if ok else 'pero aquí se permite solo'} hasta {vl} veces.{nota_5111}"
    return _ch("constructibilidad", PR, t, frase, "cumple" if ok else "no_cumple", _r(ratio, 4), zona.cc, "coeficiente", zona.fuente)


def chequeo_altura(vit: Vit, lote: Lote, zona: Zona | None, e: Emplazamiento, nv: Normativa) -> Chequeo:
    t = "Altura máxima"
    h, p = vit.altura_total_m, vit.pisos
    if _es_629(e):
        r = nv.regimen_6_2_9
        assert r is not None
        tope = r.pisos_max_hasta_4_unidades
        if p is None:
            return _ch("altura_maxima", PR, t, "La VIT no informa cuántos pisos tiene.", "sin_dato", None, tope, "pisos", r.fuente)
        if vit.unidades is not None and vit.unidades > 4:
            tope5 = r.pisos_max_hasta_12_unidades
            ok = p <= tope5
            return _ch("altura_maxima", PR, t,
                       f"Con {vit.unidades} viviendas (más de 4, en un programa de densificación del Minvu) el art. 6.2.9 "
                       f"permite hasta {tope5} pisos más mansarda; la VIT tiene {p}.", "cumple" if ok else "no_cumple",
                       p, tope5, "pisos", r.fuente)
        ok = p <= tope
        return _ch("altura_maxima", PR, t,
                   f"Con hasta 4 viviendas, el art. 6.2.9 permite {tope} pisos más mansarda (en vez de la altura del plan "
                   f"regulador); la VIT tiene {p}.", "cumple" if ok else "no_cumple", p, tope, "pisos", r.fuente)
    if zona is None:
        return _sin_zona("altura_maxima", t, lote)
    lim_m, lim_p = zona.altura_max_m, zona.altura_max_pisos
    if lim_m is None and lim_p is None:
        return _ch("altura_maxima", PR, t,
                   f"La vivienda mide {m(h)} de alto; el plan regulador no informa la altura máxima de {_zona_txt(zona)}.",
                   "sin_dato", h, None, "m", zona.fuente)
    partes, estados = [], []
    if lim_m is not None:
        if h is None:
            partes.append(f"aquí se permiten {m(lim_m)}, pero la VIT no informa su altura")
            estados.append("sin_dato")
        else:
            ok = h <= lim_m + TOL
            vh, vl = par_es(h, lim_m)
            partes.append(f"la vivienda mide {vh} de alto y aquí se permiten {vl}"
                          + ("" if ok else f": sobran {falta_es(h - lim_m)}"))
            estados.append("cumple" if ok else "no_cumple")
            cub = (vit.crudo.get("alturas_m") or {}).get("nivel_cubierta") if isinstance(vit.crudo, dict) else None
            if isinstance(cub, (int, float)) and cub < h - 1e-6:
                partes.append(f"se compara la altura total hasta el coronamiento; la losa de cubierta está a {m(cub)}"
                              + ("" if ok or cub > lim_m + TOL else ", así que con otra lectura de la ordenanza sí cabría"))
    if lim_p is not None:  # solo si el plan trae pisos (geoide no los trae: se revisan solo los metros)
        if p is None:
            partes.append(f"se permiten {num_es(lim_p, 0)} pisos, pero la VIT no informa los suyos")
            estados.append("sin_dato")
        else:
            ok = p <= lim_p + 1e-9
            partes.append(f"tiene {p} pisos y se permiten {num_es(lim_p, 1)}")
            estados.append("cumple" if ok else "no_cumple")
    estado = "no_cumple" if "no_cumple" in estados else ("sin_dato" if "sin_dato" in estados else "cumple")
    frase = _mayus("; ".join(partes)) + "."
    if lim_m is not None:
        return _ch("altura_maxima", PR, t, frase, estado, h, lim_m, "m", zona.fuente)
    return _ch("altura_maxima", PR, t, frase, estado, p, lim_p, "pisos", zona.fuente)


def superficies_densidad(e: Emplazamiento, lote: Lote, nv: Normativa) -> dict[str, Any]:
    """Superficie neta (el lote) y bruta (OGUC art. 1.1.2: el lote más la franja de espacio público
    hasta el eje de la calle, con un ancho máximo de `nv.franja_bruta_max_m`).

        bruta = área_lote + largo_frente × min(ancho_calle_m / 2, tope)
    """
    neta = e.lote.area
    frentes = [r for r in e.requisitos if r.es_frente]
    req = next(r for r in frentes if r.principal)
    frente = req.segmento.length
    if lote.ancho_calle_m is None:
        return {"neta_m2": neta, "bruta_m2": None, "franja_m": None, "frente_m": frente,
                "nota": "el lote no informa el ancho de la calle"}

    def franja_de(anc: float) -> float:
        fr = anc / 2
        return min(fr, nv.franja_bruta_max_m) if nv.franja_bruta_max_m is not None else fr

    franja = franja_de(lote.ancho_calle_m)
    extra = sum(r.segmento.length * franja_de(r.ancho_calle_m or lote.ancho_calle_m) for r in frentes if not r.principal)
    return {"neta_m2": neta, "bruta_m2": neta + frente * franja + extra, "franja_m": franja, "frente_m": frente,
            "otros_frentes_m2": extra or None, "nota": None}


def chequeo_densidad(vit: Vit, lote: Lote, zona: Zona | None, e: Emplazamiento, nv: Normativa) -> Chequeo:
    t = "Densidad"
    if zona is None:
        return _sin_zona("densidad", t, lote)
    hab = nv.habitantes_por_vivienda if nv.habitantes_por_vivienda is not None else vit.habitantes_por_unidad
    fuente = (zona.fuente or Fuente()).unir(nv.fuente_densidad) if (zona.fuente or nv.fuente_densidad) else None
    if vit.unidades is None or hab is None:
        falta = "cuántas viviendas tiene la VIT" if vit.unidades is None else "cuántos habitantes se cuentan por vivienda"
        return _ch("densidad", PR, t, f"No se puede calcular: falta saber {falta}.", "sin_dato", None,
                   zona.densidad_hab_ha, "hab/ha", fuente)
    sup = superficies_densidad(e, lote, nv)
    hab_tot = vit.unidades * hab
    neta = hab_tot / (sup["neta_m2"] / 10_000) if sup["neta_m2"] > 0 else math.inf
    bruta = hab_tot / (sup["bruta_m2"] / 10_000) if sup["bruta_m2"] else None
    usa_bruta = nv.superficie_densidad == "bruta" and bruta is not None
    dens = bruta if usa_bruta else neta
    detalle = {
        "viviendas": vit.unidades, "habitantes_por_vivienda": hab, "habitantes": _r(hab_tot, 2),
        "superficie_neta_m2": _r(sup["neta_m2"], 2), "superficie_bruta_m2": _r(sup["bruta_m2"], 2),
        "franja_calle_m": _r(sup["franja_m"], 2), "frente_m": _r(sup["frente_m"], 2), "tope_franja_m": nv.franja_bruta_max_m,
        "densidad_neta_hab_ha": _r(neta, 2), "densidad_bruta_hab_ha": _r(bruta, 2),
        "superficie_usada": "bruta" if usa_bruta else "neta",
    }
    if usa_bruta:
        otros = (f", y {m2(sup['otros_frentes_m2'])} de la otra calle de la esquina" if sup.get("otros_frentes_m2") else "")
        sup_txt = (f"{m2(sup['bruta_m2'])} de superficie bruta (el lote de {m2(sup['neta_m2'])} más {m(sup['franja_m'])} "
                   f"de calle hasta el eje, a lo largo de los {m(sup['frente_m'])} de frente{otros})")
    else:
        sup_txt = f"{m2(sup['neta_m2'])} del lote"
        if nv.superficie_densidad == "bruta":
            sup_txt += f" ({sup['nota']}: se usa la superficie neta, que es más exigente)"
    base = (f"{vit.unidades} viviendas × {num_es(hab, 1)} habitantes = {num_es(hab_tot, 1)} habitantes en {sup_txt}: "
            f"{num_es(dens, 1)} hab/ha")
    if zona.densidad_hab_ha is None:
        return _ch("densidad", PR, t, f"{base}; el plan regulador no informa la densidad máxima de {_zona_txt(zona)}.",
                   "sin_dato", _r(dens, 2), None, "hab/ha", fuente, detalle=detalle)
    ok = dens <= zona.densidad_hab_ha + 1e-9
    vd, vl = par_es(dens, zona.densidad_hab_ha, 1, "hab/ha")
    if not ok and vd != f"{num_es(dens, 1)} hab/ha":
        base = base.replace(f"{num_es(dens, 1)} hab/ha", vd)
    frase = f"{base}; {'aquí se permiten' if ok else 'pero aquí se permiten solo'} {vl}."
    if not ok:
        caben = math.floor(zona.densidad_hab_ha * ((sup["bruta_m2"] if usa_bruta else sup["neta_m2"]) / 10_000) / hab + 1e-9)
        frase += f" Caben {caben} vivienda{'s' if caben != 1 else ''}."
        detalle["viviendas_que_caben"] = caben
    return _ch("densidad", PR, t, frase, "cumple" if ok else "no_cumple", _r(dens, 2), zona.densidad_hab_ha, "hab/ha",
               fuente, detalle=detalle)


# --------------------------------------------------------------------------- aprobación VIT


def _fuente_vit(vit: Vit, otra: Fuente | None = None) -> Fuente | None:
    if otra and vit.fuente:
        return otra.unir(vit.fuente)
    return otra or vit.fuente


def chequeo_cobertura(vit: Vit, lote: Lote, zona: Zona | None, e: Emplazamiento, nv: Normativa) -> Chequeo:
    t = "Región aprobada"
    regs = vit.aprobacion.cobertura_regiones
    reg = lote.region_codigo
    if not regs:
        return _ch("cobertura_regional", AV, t, "La aprobación de la VIT no informa en qué regiones se puede construir.",
                   "sin_dato", reg, None, None, vit.fuente)
    if reg is None:
        return _ch("cobertura_regional", AV, t, "No sabemos en qué región está el lote.", "sin_dato", None,
                   ", ".join(regs), None, vit.fuente)
    if reg in regs:
        return _ch("cobertura_regional", AV, t, f"La VIT está aprobada para la región {reg}, donde está el lote.",
                   "cumple", reg, ", ".join(regs), None, vit.fuente)
    return _ch("cobertura_regional", AV, t,
               f"El lote está en la región {reg} y la VIT está aprobada solo para {lista_es(regs)}.",
               "no_cumple", reg, ", ".join(regs), None, vit.fuente)


def zona_termica_lote(lote: Lote, nv: Normativa) -> tuple[str | None, str | None]:
    """(zona térmica del lote, motivo si no se pudo resolver)."""
    fila = nv.termicas.get(normalizar(lote.comuna))
    if fila is None:
        return None, f"no tenemos la zona térmica de la comuna {lote.comuna or 'del lote'}"
    if fila.zona is not None:
        return fila.zona, None
    if fila.por_altitud:
        bajo = next(z for z, op, _ in fila.por_altitud if op == "<")
        sobre = next(z for z, op, _ in fila.por_altitud if op == "≥")
        limite = fila.por_altitud[0][2]
        if lote.altitud_m is None:
            return None, (f"la zona térmica de {fila.comuna} depende de la altitud ({bajo} bajo {num_es(limite, 0)} msnm, "
                          f"{sobre} desde ahí) y el lote no informa su altitud")
        return (bajo if lote.altitud_m < limite else sobre), None
    posibles = lista_es(fila.posibles_zonas or [], "o")
    return None, f"la zona térmica de {fila.comuna} puede ser {posibles} («{fila.regla}»); los datos del lote no alcanzan para decidir"


def chequeo_termica(vit: Vit, lote: Lote, zona: Zona | None, e: Emplazamiento, nv: Normativa) -> Chequeo:
    t = "Zona térmica"
    fila = nv.termicas.get(normalizar(lote.comuna))
    ap = vit.aprobacion.zonas_termicas
    fuente = _fuente_vit(vit, (fila.fuente if fila and fila.fuente else nv.fuente_termica))
    zt, motivo = zona_termica_lote(lote, nv)
    if zt is None:
        return _ch("zona_termica", AV, t, _mayus(motivo or "") + ".", "sin_dato", None, ", ".join(ap) if ap else None, None, fuente)
    alt = f" (a {num_es(lote.altitud_m, 0)} msnm)" if fila and fila.zona is None and lote.altitud_m is not None else ""
    if not ap:
        return _ch("zona_termica", AV, t,
                   f"El lote está en zona térmica {zt}{alt}, pero la aprobación de la VIT no dice para qué zonas sirve.",
                   "sin_dato", zt, None, None, fuente)
    if zt in ap:
        return _ch("zona_termica", AV, t, f"El lote está en zona térmica {zt}{alt} y la VIT está aprobada para {lista_es(ap)}.",
                   "cumple", zt, ", ".join(ap), None, fuente)
    return _ch("zona_termica", AV, t,
               f"El lote está en zona térmica {zt}{alt} y la VIT está aprobada solo para {lista_es(ap)}: necesita un paquete térmico.",
               "requiere_complemento", zt, ", ".join(ap), None, fuente, ficha="termico")


def chequeo_sismica(vit: Vit, lote: Lote, zona: Zona | None, e: Emplazamiento, nv: Normativa) -> Chequeo:
    t = "Zona sísmica"
    fila = nv.sismicas.get(normalizar(lote.comuna))
    ap = vit.aprobacion.zona_sismica
    fuente = _fuente_vit(vit, (fila.fuente if fila and fila.fuente else nv.fuente_sismica))
    lim = ap if isinstance(ap, int) else None
    if fila is None:
        return _ch("zona_sismica", AV, t, f"No tenemos la zona sísmica de la comuna {lote.comuna or 'del lote'}.",
                   "sin_dato", None, lim, "zona", fuente)
    zs = fila.zona_sismica
    if zs is None:
        pos = f" (puede ser {lista_es([str(x) for x in fila.posibles_zonas], 'o')})" if fila.posibles_zonas else ""
        return _ch("zona_sismica", AV, t, f"La zona sísmica de {fila.comuna} no está resuelta en la norma{pos}.",
                   "sin_dato", None, lim, "zona", fuente)
    if ap is None:
        return _ch("zona_sismica", AV, t,
                   f"El lote está en zona sísmica {zs}, pero la aprobación de la VIT no dice para qué zona sísmica sirve.",
                   "sin_dato", zs, None, "zona", fuente)
    ok = zs in ap if isinstance(ap, list) else zs <= ap
    ap_txt = (f"para las zonas {lista_es([str(x) for x in ap])}" if isinstance(ap, list)
              else (f"hasta la zona {ap}" if ap > 1 else "solo para la zona 1"))
    if ok:
        return _ch("zona_sismica", AV, t, f"El lote está en zona sísmica {zs} y la VIT está aprobada {ap_txt}.",
                   "cumple", zs, lim, "zona", fuente)
    return _ch("zona_sismica", AV, t,
               f"El lote está en zona sísmica {zs} y la VIT está aprobada {ap_txt}: hay que revisar la fundación.",
               "requiere_complemento", zs, lim, "zona", fuente, ficha="fundacion")


def chequeo_suelo(vit: Vit, lote: Lote, zona: Zona | None, e: Emplazamiento, nv: Normativa) -> Chequeo:
    t = "Tipo de suelo"
    orden = "".join(nv.tipos_suelo) or "ABCDEF"  # de mejor a peor (DS 61)
    s = lote.suelo_tipo
    ap = vit.aprobacion.suelo_tipo
    fict = " (estudio de suelo ficticio)" if lote.suelo_ficticio else ""
    fuente = _fuente_vit(vit, Fuente(f"Ficha del lote: tipo de suelo DS 61{fict}", None))
    lim = ", ".join(ap) if isinstance(ap, list) else ap
    if s is None:
        return _ch("suelo", AV, t, "No tenemos el tipo de suelo del lote (estudio de suelos).", "sin_dato",
                   None, lim, None, fuente)
    if ap is None:
        return _ch("suelo", AV, t, f"El suelo del lote es tipo {s}{fict}, pero la aprobación de la VIT no dice para qué suelo "
                   "sirve: la fundación hay que revisarla igual con el estudio de suelos.", "sin_dato", s, None, None, fuente,
                   ficha="fundacion")
    if isinstance(ap, list):
        ok, ap_txt = s in ap, f"los suelos {lista_es(ap, 'o')}"
    else:
        ok, ap_txt = orden.index(s) <= orden.index(ap), (f"suelos A a {ap}" if ap != "A" else "suelo A")
    if ok:
        return _ch("suelo", AV, t, f"El suelo del lote es tipo {s}{fict} y la fundación de la VIT está aprobada para {ap_txt}.",
                   "cumple", s, lim, None, fuente)
    return _ch("suelo", AV, t,
               f"El suelo del lote es tipo {s}{fict}, más exigente que los {ap_txt} de la aprobación de la VIT: "
               "hay que reforzar o cambiar la fundación.",
               "requiere_complemento", s, lim, None, fuente, ficha="fundacion")


def chequeo_sanitario(vit: Vit, lote: Lote, zona: Zona | None, e: Emplazamiento, nv: Normativa) -> Chequeo:
    t = "Agua y alcantarillado"
    san = lote.sanitario
    fict = " (factibilidad ficticia)" if san.ficticio else ""
    fuente = Fuente(f"Ficha del lote: factibilidad sanitaria{fict}", None)
    notas = ([f"la red más cercana está a {m(san.distancia_red_m, 0)}"] if san.distancia_red_m else []) + \
        (["factibilidad ficticia"] if san.ficticio else [])
    faltan = []
    if san.agua_potable_red is False:
        faltan.append("agua potable")
    if san.alcantarillado_red is False:
        faltan.append("alcantarillado")
    if faltan:
        extra = f" ({'; '.join(notas)})" if notas else ""
        return _ch("sanitario", AV, t,
                   f"El lote no tiene {lista_es(faltan)} de red pública{extra}: necesita una conexión o una solución propia.",
                   "requiere_complemento", ", ".join(faltan), None, None, fuente, ficha="sanitario")
    if san.agua_potable_red is None or san.alcantarillado_red is None:
        return _ch("sanitario", AV, t, "No sabemos si el lote tiene agua potable y alcantarillado de red pública.",
                   "sin_dato", None, None, None, fuente)
    return _ch("sanitario", AV, t, f"El lote tiene agua potable y alcantarillado de red pública{fict}.", "cumple",
               None, None, None, fuente)


def chequeo_pisos(vit: Vit, lote: Lote, zona: Zona | None, e: Emplazamiento, nv: Normativa) -> Chequeo:
    t = "Pisos aprobados"
    tope = vit.aprobacion.pisos_max
    if tope is None:
        return _ch("pisos", AV, t,
                   f"La VIT tiene {vit.pisos if vit.pisos is not None else 'sin dato de'} pisos; su aprobación no fija un tope de pisos en nuestros datos.",
                   "sin_dato", vit.pisos, None, "pisos", vit.fuente)
    if vit.pisos is None:
        return _ch("pisos", AV, t, "La VIT no informa cuántos pisos tiene.", "sin_dato", None, tope, "pisos", vit.fuente)
    ok = vit.pisos <= tope
    return _ch("pisos", AV, t,
               f"La VIT tiene {vit.pisos} pisos y su aprobación permite {'hasta ' if ok else 'solo '}{tope}.",
               "cumple" if ok else "no_cumple", vit.pisos, tope, "pisos", vit.fuente)


CHEQUEOS_PLAN: list[Callable[..., Chequeo]] = [
    chequeo_dentro_lote, chequeo_uso, chequeo_sdpm, chequeo_antejardin, chequeo_distanciamientos, chequeo_rasante,
    chequeo_cos, chequeo_cc, chequeo_altura, chequeo_densidad,
]
CHEQUEOS_VIT: list[Callable[..., Chequeo]] = [
    chequeo_cobertura, chequeo_termica, chequeo_sismica, chequeo_suelo, chequeo_sanitario, chequeo_pisos,
]
CHEQUEOS = CHEQUEOS_PLAN + CHEQUEOS_VIT

# Normas del plan que el art. 6.2.9 deja fuera: clave de oguc.json → (chequeo, título, motivo)
NO_APLICAN_629 = {
    "cos": ("ocupacion_suelo", "Ocupación de suelo (COS)", "El art. 6.2.9 no aplica el COS del plan regulador."),
    "cc": ("constructibilidad", "Constructibilidad (CC)", "El art. 6.2.9 no aplica la constructibilidad del plan regulador."),
    "altura_max": ("altura_maxima_plan", "Altura máxima del plan regulador",
                   "El art. 6.2.9 la reemplaza por su tope de pisos (ver «Altura máxima»)."),
    "densidad": ("densidad", "Densidad", "Hasta 4 viviendas el art. 6.2.9 no aplica la densidad del plan: manda su tabla de "
                 "viviendas por superficie del predio (ver condiciones)."),
    "sdpm": ("subdivision_predial_minima", "Tamaño mínimo del lote (subdivisión predial mínima)",
             "El art. 6.2.9 no aplica las normas del plan que no nombra; fija su propio mínimo de predio (ver condiciones)."),
}
# El artículo dice que no rigen las normas del plan salvo las que nombra: la subdivisión predial
# mínima no la nombra, pero oguc.json no la lista. No se omite en silencio: se informa como
# «por confirmar» con la DOM (ver `sdpm_629`), salvo que el lote cumpla igual el mínimo del plan.
NO_APLICAN_629_SIEMPRE: tuple[str, ...] = ()


def sdpm_629(plan: Chequeo, r) -> Chequeo:
    """Subdivisión predial mínima bajo el art. 6.2.9: el artículo no la nombra entre las normas que rigen."""
    lectura = ("El art. 6.2.9 deja fuera las normas del plan regulador que no nombra, y no nombra la subdivisión "
               "predial mínima; esa lectura hay que confirmarla con la Dirección de Obras Municipales.")
    if plan.estado == "cumple":
        return replace(plan, frase=f"{plan.frase} Da lo mismo cómo se lea el art. 6.2.9: el lote cumple igual.")
    return replace(plan, estado="por_confirmar", frase=f"{lectura} Con la norma del plan: {_minus(plan.frase)}",
                   fuente=r.fuente, detalle={**(plan.detalle or {}), "estado_con_el_plan": plan.estado,
                                            "fuente_plan": plan.fuente.a_dict() if plan.fuente else None},
                   geometria_falla=None, ficha=None)


# --------------------------------------------------------------------------- régimen art. 6.2.9


def patio_libre(e: Emplazamiento, ancho_min: float = 1.4) -> dict[str, float]:
    """Patio que queda en el lote (art. 6.2.9, letra B), medido así: lote − huella − franja de
    antejardín exigida, sin las franjas de menos de `ancho_min` de ancho (apertura morfológica).
    También informa la cifra que suma el antejardín, que el artículo permite contar."""
    libre = e.lote.difference(e.huella)
    sin_ante = libre.difference(e.antejardin) if not e.antejardin.is_empty else libre
    r = ancho_min / 2 - 1e-4  # una franja de 1,4 m justos sí cuenta (sin el margen, el redondeo la pierde)

    def abrir(g):
        if g.is_empty:
            return g
        return g.buffer(-r, join_style="mitre").buffer(r, join_style="mitre").intersection(g)

    return {"patio_m2": abrir(sin_ante).area, "patio_con_antejardin_m2": abrir(libre).area, "libre_m2": libre.area}


def _cond(c, estado: str, frase: str, fuente: Fuente | None, valor=None, limite=None, unidad=None, **extra) -> Chequeo:
    det = {"texto": c.texto, "verificable": c.verificable, **extra}
    return Chequeo(id=c.id, grupo=PR, titulo=c.texto, frase=frase, estado=estado, valor=valor, limite=limite,
                   unidad=unidad, fuente=fuente, detalle=det)


def condiciones_629(vit: Vit, lote: Lote, zona: Zona | None, e: Emplazamiento, nv: Normativa,
                    chequeos: list[Chequeo]) -> list[Chequeo]:
    """Cada condición del art. 6.2.9 de oguc.json: las «motor» se calculan; las otras quedan por confirmar."""
    r = nv.regimen_6_2_9
    assert r is not None
    out = []
    area = e.lote.area
    for c in r.condiciones:
        f = r.fuente
        if c.verificable == "por_confirmar":
            out.append(_cond(c, "por_confirmar", f"{c.texto} No se sabe desde los datos: {POR_CONFIRMAR_DOM}.", f))
        elif c.id == "uso_residencial":
            uso = next((x for x in chequeos if x.id == "uso_suelo"), None)
            est = uso.estado if uso else "sin_dato"
            if uso is not None and est == "cumple":
                out.append(_cond(c, "cumple", f"Sí: {uso.frase}", uso.fuente))
            elif uso is not None and est == "no_cumple":
                out.append(_cond(c, "no_cumple", f"No: {uso.frase}", uso.fuente))
            else:
                frase = (uso.frase if uso else "No encontramos la zona del lote.") + f" {_mayus(POR_CONFIRMAR_DOM)}."
                out.append(_cond(c, "por_confirmar", frase, uso.fuente if uso else f))
        elif c.id == "superficie_min":
            ok = area >= r.superficie_predio_min_m2 - 1e-6
            va, vl = par_es(area, r.superficie_predio_min_m2, 1, "m²")
            out.append(_cond(c, "cumple" if ok else "no_cumple",
                             f"El predio mide {va}; el art. 6.2.9 pide al menos {vl}.",
                             f, _r(area, 2), r.superficie_predio_min_m2, "m2"))
        elif c.id == "unidades_por_superficie":
            u = vit.unidades
            banda = next((b for b in r.unidades_max_por_superficie if b.contiene(area)), None)
            area_txt = m2(area, 2) if any(abs(area - x) < 0.05 for b in r.unidades_max_por_superficie
                                           for x in (b.desde_m2, b.hasta_m2 or -1)) else m2(area)
            if u is None:
                out.append(_cond(c, "por_confirmar", f"La VIT no informa cuántas viviendas tiene. {_mayus(POR_CONFIRMAR_DOM)}.", f))
            elif u > r.unidades_max_total:
                out.append(_cond(c, "no_cumple",
                                 f"La VIT tiene {u} viviendas: el art. 6.2.9 permite hasta {r.unidades_max_total} por predio "
                                 "(incluidas las existentes), y solo en programas de densificación del Minvu.",
                                 f, u, r.unidades_max_total, "viviendas"))
            elif u > 4:
                dn = u / (area / 10_000) if area > 0 else math.inf
                ok = dn <= r.densidad_neta_max_viv_ha + 1e-9
                vd, vl = par_es(dn, r.densidad_neta_max_viv_ha, 1, "viv/ha")
                out.append(_cond(c, "cumple" if ok else "no_cumple",
                                 f"Con {u} viviendas (más de 4) no rige la tabla por superficie: el art. 6.2.9 permite hasta "
                                 f"{r.unidades_max_total} en programas de densificación del Minvu con una densidad neta de "
                                 f"hasta {vl}. {u} viviendas en {area_txt} son {vd}"
                                 + ("." if ok else f": caben {math.floor(r.densidad_neta_max_viv_ha * area / 10_000 + 1e-9)}."),
                                 f, _r(dn, 2), r.densidad_neta_max_viv_ha, "viv/ha", viviendas=u, densidad_neta_viv_ha=_r(dn, 2)))
            elif banda is None:
                out.append(_cond(c, "no_cumple", f"Un predio de {area_txt} no está en la tabla del art. 6.2.9 (parte en "
                                 f"{m2(r.superficie_predio_min_m2)}).", f, u, None, "viviendas"))
            elif banda.unidades_max is None and banda.hasta_m2 is None and u <= r.unidades_max_nuevas:
                # la tabla llega hasta 200 m²; sobre eso no hay tope por superficie y rige el del inciso primero
                out.append(_cond(c, "cumple",
                                 f"La VIT tiene {u} viviendas en un predio de {area_txt}. La tabla del art. 6.2.9 (condominios "
                                 f"de hasta 4 viviendas) llega hasta {m2(banda.desde_m2)}; sobre esa superficie no fija un "
                                 f"máximo menor y rige el tope del inciso primero: hasta {r.unidades_max_nuevas} viviendas "
                                 f"nuevas ({r.unidades_max_nuevas - 1} si se conserva una existente). Criterio adoptado: "
                                 "confirmar con la DOM.", f, u, r.unidades_max_nuevas, "viviendas",
                                 banda={"desde_m2": banda.desde_m2, "hasta_m2": None}, criterio="tope_inciso_primero"))
            elif banda.unidades_max is None:
                nota = banda.nota or "el artículo no da el máximo para esta superficie"
                nota = nota[:1].lower() + nota[1:]
                out.append(_cond(c, "por_confirmar", f"La VIT tiene {u} viviendas en un predio de {area_txt}: {nota}",
                                 f, u, None, "viviendas", banda={"desde_m2": banda.desde_m2, "hasta_m2": banda.hasta_m2}))
            else:
                ok = u <= banda.unidades_max
                rango = f"de {m2(banda.desde_m2)} a {m2(banda.hasta_m2)}" if banda.hasta_m2 else f"sobre {m2(banda.desde_m2)}"
                out.append(_cond(c, "cumple" if ok else "no_cumple",
                                 f"La VIT tiene {u} viviendas; en un predio {rango} (este mide {area_txt}) el art. 6.2.9 "
                                 f"permite {'hasta ' if ok else 'solo '}{banda.unidades_max} (tabla para condominios de hasta "
                                 "4 viviendas).", f, u, banda.unidades_max, "viviendas"))
        elif c.id == "patio_min":
            p = patio_libre(e)
            u = vit.unidades
            lim = r.patio_min_para(u)
            tramo = next(((d, h) for d, h, mm in r.patio_min_m2_por_unidades if u is not None and d <= u <= h), None)
            tramo_txt = (f"para {tramo[0]} a {tramo[1]} viviendas" if tramo and tramo[0] > 1 else
                         f"hasta {tramo[1]} viviendas" if tramo else "")
            valor = p["patio_con_antejardin_m2"]  # letra B: el patio suma el antejardín y las áreas comunes
            ok = valor >= lim - 1e-6
            vv, vl = par_es(valor, lim, 1, "m²")
            frase = (f"Queda un patio de {vv} contando el antejardín, que el artículo suma (letra B), y "
                     f"{m2(p['patio_m2'])} sin él; no se cuentan franjas de menos de 1,4 m. El art. 6.2.9 pide {vl}"
                     f"{' ' + tramo_txt if tramo_txt else ''}. Los estacionamientos, terrazas y circulaciones que el "
                     "proyecto agregue se descuentan.")
            out.append(_cond(c, "cumple" if ok else "no_cumple", frase, f, _r(valor, 2), lim, "m2",
                             patio_con_antejardin_m2=_r(p["patio_con_antejardin_m2"], 2),
                             patio_sin_antejardin_m2=_r(p["patio_m2"], 2),
                             metodo="lote − huella, sin franjas de menos de 1,4 m (antejardín incluido, letra B)"))
        else:
            out.append(_cond(c, "por_confirmar", f"{c.texto} El motor no sabe revisar esta condición: {POR_CONFIRMAR_DOM}.", f))
    if vit.unidades is not None and 4 < vit.unidades <= r.unidades_max_total:
        from .modelos import CondicionRegimen

        cp = CondicionRegimen("programa_minvu", "El proyecto se ejecuta en un programa de densificación predial del Minvu "
                              "(requisito para más de 4 viviendas).", "por_confirmar")
        out.append(_cond(cp, "por_confirmar", f"{cp.texto} No se sabe desde los datos: {POR_CONFIRMAR_DOM}.", r.fuente))
    return out


# --------------------------------------------------------------------------- verificar


_POR_SUPERFICIE = ("ocupacion_suelo", "constructibilidad", "densidad")


def _en_conjunto(c: Chequeo) -> Chequeo:
    """En el sitio de un conjunto, los chequeos que dividen por la superficie lo dicen en la frase."""
    if c.id in _POR_SUPERFICIE and c.estado in ("cumple", "no_cumple"):
        c.frase = (f"{c.frase.rstrip().removesuffix('.')} (una sola vivienda en todo el sitio del conjunto, no el "
                   "conjunto construido).")
    return c


def _verificar_uno(vit: Vit, lote: Lote, zona: Zona | None, normativa: Normativa, emp: Emplazamiento,
                   regimen: str) -> Verificacion:
    obs = []
    chs = [f(vit, lote, zona, emp, normativa) for f in CHEQUEOS]
    conds: list[Chequeo] = []
    no_aplican: list[dict[str, Any]] = []
    if regimen == "art_6_2_9":
        r = normativa.regimen_6_2_9
        assert r is not None
        fuera = list(dict.fromkeys(list(r.no_aplican_del_plan) + list(NO_APLICAN_629_SIEMPRE)))
        saltar = {NO_APLICAN_629[k][0] for k in fuera if k in NO_APLICAN_629}
        chs = [c for c in chs if c.id not in saltar]
        no_aplican = [{"id": NO_APLICAN_629[k][0], "titulo": NO_APLICAN_629[k][1], "motivo": NO_APLICAN_629[k][2],
                       "en_oguc_json": k in r.no_aplican_del_plan}
                      for k in fuera if k in NO_APLICAN_629]
        chs = [sdpm_629(c, r) if c.id == "subdivision_predial_minima" else c for c in chs]
        conds = condiciones_629(vit, lote, zona, emp, normativa, chs)
        obs.append("Régimen de densificación predial (OGUC art. 6.2.9): solo sirve si el proyecto es un condominio de "
                   "densificación predial para beneficiarios de programas del Estado, con financiamiento estatal.")
    if lote.ficticio:
        obs.append(f"Lote ficticio: {(lote.nota_ficticio or 'dibujado para la demo').rstrip('.')}.")
    if es_conjunto(lote):
        n_viv = (lote.crudo.get("caso_real") or {}).get("n_viviendas")
        obs.append(f"Polígono de un proyecto Minvu (geoide): {NOTA_CONJUNTO}"
                   + (f" ({n_viv} viviendas construidas)" if n_viv else "")
                   + ". El motor prueba UNA vivienda tipo en todo el sitio: la ocupación de suelo, la constructibilidad "
                     "y la densidad salen de esa sola casa sobre todo el sitio, no del conjunto que se construyó.")
        chs = [_en_conjunto(c) for c in chs]
    if vit.ficticio:
        obs.append(f"VIT ficticia: {(vit.nota_ficticio or 'datos de prueba').rstrip('.')}.")
    if regimen == "general" and zona is not None and zona.agrupamiento and normalizar(zona.agrupamiento) not in ("aislado", "aislada"):
        obs.append(f"La zona admite agrupamiento «{zona.agrupamiento}»; el motor verifica como edificación aislada "
                   "(adosamiento solo según el art. 2.6.2).")
    if zona is not None:
        obs.extend(zona.observaciones)
    obs.extend(normativa.avisos)
    return Verificacion(vit, lote, zona, emp, chs, obs, regimen, conds, no_aplican)


def verificar(
    vit: Vit, lote: Lote, zona: Zona | None, normativa: Normativa,
    emplazamiento: Emplazamiento | None = None, *, regimen: str = "general", posicion: Posicion | None = None,
    modo_distanciamiento: str = "por_fachada",
) -> Verificacion | VerificacionAmbos:
    """Emplaza (si no viene el emplazamiento) y corre todos los chequeos bajo `regimen`:
    «general» (por defecto), «art_6_2_9» o «ambos» (devuelve `VerificacionAmbos`).

    Si viene un `emplazamiento` hecho bajo otro régimen (o con «ambos»), se usa la misma huella y se
    recalculan las exigencias de cada régimen.
    """
    if regimen == "ambos":
        g, a = (verificar(vit, lote, zona, normativa, emplazamiento, regimen=r, posicion=posicion,
                          modo_distanciamiento=modo_distanciamiento) for r in ("general", "art_6_2_9"))
        return VerificacionAmbos(g, a)  # type: ignore[arg-type]
    validar_regimen(regimen)
    if emplazamiento is None:
        emp = emplazar(vit, lote, zona, normativa, regimen=regimen, posicion=posicion, modo_distanciamiento=modo_distanciamiento)
    elif emplazamiento.regimen != regimen or emplazamiento.modo_distanciamiento != modo_distanciamiento:
        emp = emplazar(vit, lote, zona, normativa, regimen=regimen, modo_distanciamiento=modo_distanciamiento,
                       huella_dada=emplazamiento.huella, con_vano_dado=emplazamiento.con_vano, modo=emplazamiento.modo)
    else:
        emp = emplazamiento
    return _verificar_uno(vit, lote, zona, normativa, emp, regimen)


# --------------------------------------------------------------------------- comparación de regímenes

_CORTO = {
    "beneficiarios": "que las viviendas sean para beneficiarios de programas del Estado",
    "financiamiento": "el financiamiento del Estado",
    "predio_elegible": "que el predio sea elegible",
    "unidades_por_superficie": "cuántas viviendas admite el art. 6.2.9 en un predio de esta superficie",
    "uso_residencial": "el uso residencial",
    "superficie_min": "la superficie mínima del predio",
    "patio_min": "el patio mínimo",
    "rasante": "las rasantes",
    "altura_maxima": "la altura",
    "distanciamientos": "la distancia a los vecinos",
    "antejardin": "el antejardín",
    "densidad": "la densidad",
    "ocupacion_suelo": "la ocupación de suelo",
    "constructibilidad": "la constructibilidad",
    "subdivision_predial_minima": "el tamaño mínimo del lote",
    "uso_suelo": "el uso de suelo",
    "dentro_del_lote": "salir del lote",
    "programa_minvu": "que sea un programa de densificación del Minvu",
    "zona_termica": "la zona térmica",
    "zona_sismica": "la zona sísmica",
    "suelo": "el tipo de suelo",
    "sanitario": "el agua y alcantarillado",
    "pisos": "los pisos aprobados",
    "cobertura_regional": "la región aprobada",
}


def _motivos(v: Verificacion, estado: str, grupo: str | None = None) -> list[str]:
    out = [_CORTO.get(c.id, c.titulo[:1].lower() + c.titulo[1:])
           for c in v.chequeos + v.condiciones if c.estado == estado and (grupo is None or c.grupo == grupo)]
    return list(dict.fromkeys(out))


def _de(items: list[str]) -> str:
    """«de la zona térmica y el uso de suelo» → contrae «de el» en «del»."""
    t = lista_es(items)
    return "del " + t[3:] if t.startswith("el ") else "de " + t


def _faltan(v: Verificacion) -> list[str]:
    out = [_CORTO.get(c.id, c.titulo[:1].lower() + c.titulo[1:]) for c in v.chequeos + v.condiciones if falta_dato(c)]
    return list(dict.fromkeys(out))


def _parte(v: Verificacion) -> str:
    """El veredicto en palabras, con lo que también hace falta (complementos, datos) para no esconderlo."""
    ver = v.veredicto
    comp = [FICHA_TXT.get(x, x) for x in v.tambien["complementos"]]
    faltan = _faltan(v)
    if ver == "no_cabe":
        return f"no cabe por {lista_es(_motivos(v, 'no_cumple'))}"
    if ver == "cabe_sujeto_a_confirmacion":
        base = f"cabe, sujeto a confirmar {lista_es(_motivos(v, 'por_confirmar'))}"
    elif ver == "cabe_con_complementos":
        base = f"cabe con complementos: {lista_es(comp)}"
        comp = []
    elif ver == "faltan_datos":
        return f"faltan datos {_de(faltan[:4])}"
    else:
        return "cabe"
    extra = []
    if comp:
        extra.append(f"necesita {lista_es(comp)}")
    if faltan:
        extra.append(f"faltan datos {_de(faltan[:4])}")
    return base + ("; además " + lista_es(extra) if extra else "")


def frase_comparacion(g: Verificacion, a: Verificacion) -> str:
    """Una frase: «Con la norma general no cabe por X; como densificación predial (art. 6.2.9) cabe, sujeto a confirmar Y»."""
    if g.veredicto == "no_cabe" and a.veredicto == "no_cabe":
        return (f"Con la norma general no cabe por {lista_es(_motivos(g, 'no_cumple'))}, y como densificación predial "
                f"(art. 6.2.9) tampoco, por {lista_es(_motivos(a, 'no_cumple'))}.")
    return f"Con la norma general {_parte(g)}; como densificación predial (art. 6.2.9) {_parte(a)}."
