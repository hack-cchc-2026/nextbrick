"""Recorrido guiado «VIT en el lote»: una página HTML autocontenida para presentar el motor paso a paso.

Quien presenta aprieta «Siguiente» (o →, espacio, AvPág) y cada paso anima un resultado del motor: la casa,
el lugar, las reglas una por una, la rasante en 3D, la casa que baja a su lugar con los chequeos, qué pasa
si se corre 4 m, otro lote, el art. 6.2.9, un sitio mapeado en OpenStreetMap, los complementos, la misma casa
en los lotes de la cartera y cómo llevarlo a AutoCAD.

**Todas las cifras salen del motor al generar la página** (`evaluar`), nunca escritas a mano: la página trae
los resultados en un JSON (`#nb-recorrido-datos`) y la geometría animada se arma con la escena del motor
(`escena.construir`): la posición corrida 4 m es una evaluación más, no un dibujo inventado. Los SVG 3D son
los de `isometrico`. Sin red ni CDN: funciona desde `file://`.

    generar_recorrido(datos, salida)       # escribe salida/recorrido.html y devuelve el HTML
    generar_recorrido(datos, modo="api", base_api="/api/cad")   # para GET /api/cad/recorrido

Etiquetas honestas visibles en cada paso: «lote ficticio», «ubicación ilustrativa», «precios ficticios»
(cuando el resultado lo dice), «altura no publicada», y la fuente de cada cifra.
"""

from __future__ import annotations

import base64
import html
import json
import math
import re
from pathlib import Path
from typing import Any

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from .comparar import SEMAFORO
from .datos import Datos
from .emplazar import Posicion
from .escena import construir
from .estilo import CSS as CSS_SVG
from .estilo import Rotulos, ancho_texto
from .formato import lista_es, num_es
from .geometria import colocar, partes
from .motor import Evaluacion, evaluar
from .svg import _contexto_planta, _Plano, _rotular_calles_ctx
from .verificar import es_conjunto, origen_lote

VIT = "baumax-pequeno-condominio-3p"
VIT_5P = "baumax-edificio-5p"
LOTE_INICIO = "el-quisco-01"
LOTE_629 = "puerto-varas-01"  # sitio mapeado en OSM: no cabe por altura con la norma general; sí con el art. 6.2.9
LOTE_REAL = "nueva-imperial-02"
COMPLEMENTOS = (("puerto-varas-02", "general"), ("nueva-imperial-01", "art_6_2_9"))
CORRIMIENTO_M = 4.0  # la casa se corre a la izquierda (mirando desde la calle) para mostrar una falla real
ESC_W, ESC_H = 1000.0, 700.0  # lienzo del escenario (unidades del viewBox)
ACTIVOS = Path(__file__).with_name("activos_recorrido")

VEREDICTO_TXT = {
    "cabe": "Cabe", "cabe_con_complementos": "Cabe con complementos",
    "cabe_sujeto_a_confirmacion": "Cabe, sujeto a confirmar", "faltan_datos": "Faltan datos", "no_cabe": "No cabe",
}
ORDEN_VEREDICTO = ["cabe", "cabe_con_complementos", "cabe_sujeto_a_confirmacion", "faltan_datos", "no_cabe"]
CABE = {"cabe", "cabe_con_complementos", "cabe_sujeto_a_confirmacion"}
ICONO = {"cumple": "✓", "no_cumple": "✗", "requiere_complemento": "+", "sin_dato": "?", "por_confirmar": "!"}
ESTADO_TXT = {"cumple": "cumple", "no_cumple": "no cumple", "requiere_complemento": "requiere complemento",
              "sin_dato": "sin dato", "por_confirmar": "por confirmar"}
TITULO_CONDICION = {
    "uso_residencial": "Uso residencial", "superficie_min": "Tamaño del predio",
    "unidades_por_superficie": "Viviendas según el tamaño", "patio_min": "Patio",
    "beneficiarios": "Beneficiarios", "financiamiento": "Financiamiento", "predio_elegible": "Predio elegible",
}
# cómo se lee el límite de cada chequeo: mínimo que se exige o máximo que se permite
MINIMOS = {"antejardin", "distanciamientos", "subdivision_predial_minima"}
TITULO_CORTO = {
    "dentro_del_lote": "Dentro del lote", "uso_suelo": "Uso de suelo", "subdivision_predial_minima": "Tamaño mínimo del lote",
    "antejardin": "Antejardín", "distanciamientos": "Distancia a los vecinos", "rasante": "Rasante",
    "ocupacion_suelo": "Ocupación de suelo", "constructibilidad": "Constructibilidad", "altura_maxima": "Altura",
    "densidad": "Densidad", "cobertura_regional": "Regiones aprobadas", "zona_termica": "Zona térmica",
    "zona_sismica": "Zona sísmica", "suelo": "Suelo", "sanitario": "Agua y alcantarillado", "pisos": "Pisos",
}


# --------------------------------------------------------------------------- utilidades


def _e(s: object) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def _json_script(obj: Any) -> str:
    s = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return s.replace("</", "<\\/").replace("<!--", "<\\!--")


def _f(x: float) -> str:
    return f"{x:.1f}".rstrip("0").rstrip(".")


def _fuente_corta(c: dict[str, Any]) -> str:
    t = ((c.get("fuente") or {}).get("texto") or "")
    m = re.search(r"OGUC art\. ?([\d.]+)", t)
    if "geoide" in t:
        return "plan regulador (geoide)"
    if m:
        return f"OGUC art. {m.group(1).rstrip('.')}"
    if "NCh433" in t:
        return "NCh433"
    if "Zona Térmica" in t or "zona térmica" in t.lower():
        return "zonas térmicas (Minvu)"
    if "Ficha del lote" in t:
        return "ficha del lote (de ejemplo)"
    if "ficha VIT" in t or "Ficha VIT" in t or "ORD" in t:
        return "aprobación VIT (Minvu)"
    return t.split(" · ")[0][:48] if t else "sin fuente"


def _cifra(x: Any, unidad: str | None) -> str:
    if x is None:
        return "sin dato"
    if isinstance(x, str):
        return x
    if isinstance(x, list):
        return ", ".join(str(v) for v in x)
    u = (unidad or "").strip()
    if u == "coeficiente":
        return num_es(x, 3 if x < 0.1 else 2)
    dec = 1 if u in ("hab/ha", "m2") else 2
    u = {"m2": "m²"}.get(u, u)
    s = num_es(x, dec)
    return f"{s} {u}" if u and u not in ("zona", "pisos") else (f"{s} pisos" if u == "pisos" else s)


def medida(c: dict[str, Any]) -> str:
    """«6,21 m · se exigen 4 m»: el número del lote contra el límite, en palabras cortas."""
    cid, v, lim, u = c.get("id"), c.get("valor"), c.get("limite"), c.get("unidad")
    if cid == "uso_suelo":
        return "vivienda permitida" if c.get("estado") == "cumple" else "vivienda no permitida"
    if cid == "dentro_del_lote":
        return "entera dentro" if c.get("estado") == "cumple" else f"{_cifra(v, 'm2')} fuera"
    if cid == "sanitario":
        return {"cumple": "red pública", "requiere_complemento": "sin red: complemento"}.get(c.get("estado"), "sin dato")
    if cid == "cobertura_regional":
        return "la aprobación no lo informa" if c.get("estado") == "sin_dato" else _cifra(v, u)
    if cid == "zona_termica":
        return f"{v or 'sin dato'} · aprobada {', '.join(lim) if isinstance(lim, list) else lim}"
    if cid in ("zona_sismica", "suelo", "pisos"):
        return f"{_cifra(v, u)} · aprobada hasta {_cifra(lim, u)}"
    if cid == "rasante" and v is not None and lim is not None:
        return f"{_cifra(v, u)} · máx. {_cifra(lim, u)}"
    if lim is None:
        return f"{_cifra(v, u)} · límite sin dato" if v is not None else "sin dato"
    palabra = "se exigen" if cid in MINIMOS else "máx."
    if u in ("hab/ha", "m2") and isinstance(v, (int, float)):  # la unidad una sola vez
        return f"{num_es(v, 1)} · {palabra} {_cifra(lim, u)}"
    return f"{_cifra(v, u)} · {palabra} {_cifra(lim, u)}"


def _sello(veredicto: str) -> str:
    sem = SEMAFORO.get(veredicto, "gris")
    return f'<div class="sello s-{sem}" role="status"><span>{_e(VEREDICTO_TXT[veredicto])}</span></div>'


def _chequeos_html(r: dict[str, Any], *, ids: list[str] | None = None, cols: bool = False, clase: str = "") -> str:
    filas = []
    chs = r.get("chequeos") or []
    if ids is not None:
        chs = [c for i in ids for c in chs if c["id"] == i]
    for c in chs:
        tit = TITULO_CORTO.get(c["id"], c["titulo"])
        f = c.get("fuente") or {}
        filas.append(
            f'<li class="chk rev e-{c["estado"]}" title="{_e(c["frase"] + " · Fuente: " + (f.get("texto") or "sin fuente"))}">'
            f'<span class="ico" aria-label="{_e(ESTADO_TXT[c["estado"]])}">{ICONO[c["estado"]]}</span>'
            f'<span class="tit">{_e(tit)}</span><span class="med">{_e(medida(c))}</span>'
            f'<span class="fte">{_e(_fuente_corta(c))}</span></li>')
    return f'<ul class="chequeos{" dos-col" if cols else ""} {clase}">{"".join(filas)}</ul>'


GEOMETRICOS = ["antejardin", "distanciamientos", "rasante", "altura_maxima", "ocupacion_suelo", "constructibilidad",
               "densidad", "dentro_del_lote"]


def _pildoras(r: dict[str, Any], excluir: list[str]) -> str:
    """El resto de los chequeos en una fila compacta: ícono y nombre (el detalle va en el title)."""
    out = []
    for c in r.get("chequeos") or []:
        if c["id"] in excluir:
            continue
        out.append(f'<li class="pil rev e-{c["estado"]}" title="{_e(c["frase"])}"><span class="ico">{ICONO[c["estado"]]}</span>'
                   f'{_e(TITULO_CORTO.get(c["id"], c["titulo"]))}</li>')
    return f'<ul class="pildoras">{"".join(out)}</ul>'


def _condiciones_html(r: dict[str, Any]) -> str:
    filas = []
    for c in r.get("condiciones_regimen") or []:
        tit = TITULO_CONDICION.get(c["id"], c["id"])
        txt = "a confirmar con la DOM" if c["estado"] == "por_confirmar" else ESTADO_TXT[c["estado"]]
        filas.append(f'<li class="pil rev e-{c["estado"]}" title="{_e(c.get("frase") or "")}">'
                     f'<span class="ico">{ICONO[c["estado"]]}</span>{_e(tit)}'
                     + (f' · <b>{_e(txt)}</b>' if c["estado"] != "cumple" else "") + '</li>')
    return f'<ul class="pildoras condiciones">{"".join(filas)}</ul>'


def _frase(r: dict[str, Any], cid: str) -> str:
    return next((c["frase"] for c in r.get("chequeos") or [] if c["id"] == cid), "")


def _chequeo(r: dict[str, Any], cid: str) -> dict[str, Any]:
    return next((c for c in r.get("chequeos") or [] if c["id"] == cid), {})


def _cuenta(valor: float, dec: int, suf: str = "", pre: str = "") -> str:
    """Número que cuenta desde 0 al entrar (el texto final ya está escrito: sin JS o sin animación se lee igual)."""
    return (f'<span class="cuenta" data-a="0" data-b="{valor}" data-dec="{dec}" data-pre="{_e(pre)}" '
            f'data-suf="{_e(suf)}">{_e(pre + num_es(valor, dec) + suf)}</span>')


def _chip(txt: str, tipo: str = "", titulo: str | None = None) -> dict[str, str]:
    return {"txt": txt, "tipo": tipo, "titulo": titulo or ""}


# --------------------------------------------------------------------------- escenas de planta (geometría del motor)


def _ruta_local(pts: list[tuple[float, float]], cerrar: bool = True) -> str:
    return "M" + " L".join(f"{x:.3f},{y:.3f}" for x, y in pts) + (" Z" if cerrar else "")


def _rotulo_en(g, tr: _Plano, evitar=None) -> list[float] | None:
    """Ancla [x, y, ángulo] de un rótulo dentro de la pieza más grande de `g` (sin lo que cubre `evitar`),
    a lo largo de su lado largo: así «4 m a los vecinos» corre por la franja y no la cruza."""
    if g is None or g.is_empty:
        return None
    if evitar is not None and not evitar.is_empty:
        resto = g.difference(evitar)
        if not resto.is_empty and resto.area > 0.25 * g.area:
            g = resto
    pols = sorted((q for q in partes(g) if isinstance(q, Polygon)), key=lambda q: -q.area)
    if not pols:
        return None
    pz = pols[0]
    c = pz.centroid
    if not pz.contains(c):
        c = pz.representative_point()
    rect = list(pz.minimum_rotated_rectangle.exterior.coords)
    a, b = max(zip(rect, rect[1:]), key=lambda s_: math.dist(s_[0], s_[1]))
    x, y = tr.p(c.x, c.y)
    return [round(x, 1), round(y, 1), round(_ang_px(tr, a, b), 1)]


def _ang_px(tr: _Plano, a, b) -> float:
    (ax, ay), (bx, by) = tr.p(*a), tr.p(*b)
    ang = math.degrees(math.atan2(by - ay, bx - ax))
    if ang > 90:
        ang -= 180
    elif ang <= -90:
        ang += 180
    return ang


def _estado(ev: Evaluacion, tr: _Plano) -> dict[str, Any]:
    """Lo que cambia con la posición o el régimen: reglas, casa, cotas, fallas, veredicto."""
    esc = construir(ev, contexto=False)
    v = ev.verificacion
    e = v.emplazamiento
    r = ev.a_dict()
    vit = v.vit
    ox_, oy_ = e.origen  # sin redondear: la casa se dibuja exactamente donde se evaluó
    rot = float(e.rotacion_grados)
    colocada = colocar(list(vit.huella), rot, (ox_, oy_))
    if colocada.symmetric_difference(e.huella).area > 1e-4:  # nunca dibujar una casa en otro lugar que el evaluado
        raise ValueError(f"La huella de {vit.id} en {v.lote.id} no calza con su emplazamiento")
    hpts = [tuple(p) for p in vit.huella]
    ciegos = [_ruta_local([hpts[i], hpts[(i + 1) % len(hpts)]], cerrar=False)
              for i, cv in enumerate(vit.con_vano or []) if cv is False and i < len(hpts)]
    ch_ante, ch_dist = _chequeo(r, "antejardin"), _chequeo(r, "distanciamientos")
    cotas = []
    for c in esc.cotas:
        if c.tipo != "retiro" or c.lado == "fondo":
            continue
        a, b = tr.p(*c.p0), tr.p(*c.p1)
        cotas.append({"lado": c.lado, "a": [round(a[0], 2), round(a[1], 2)], "b": [round(b[0], 2), round(b[1], 2)],
                      "valor": round(math.dist(c.p0, c.p1), 4), "exigido": c.exigido, "ok": c.ok})
    # en lotes irregulares las cotas a deslindes lejanos cruzan todo el lote sin decir nada: se dibujan solo las que
    # están cerca de su mínimo (o no lo cumplen); el texto de la franja se calcula con todas
    todas, cotas = cotas, [c for c in cotas if not (c["ok"] and c["exigido"] and c["valor"] > 3 * c["exigido"])]
    casa = e.huella.buffer(2.5)
    cx_l = sum(p[0] for p in hpts) / len(hpts)
    cy_l = sum(p[1] for p in hpts) / len(hpts)
    return {
        "regimen": ev.regimen, "veredicto": ev.veredicto, "titular": r["titular"],
        "antejardin": tr.ruta(esc.antejardin) if not esc.antejardin.is_empty else "",
        "franja": tr.ruta(esc.franja) if not esc.franja.is_empty else "",
        "edificable": tr.ruta(esc.edificable) if not esc.edificable.is_empty else "",
        "edificable_m2": round(esc.edificable.area, 1),
        "huella": _ruta_local(hpts), "ciegos": ciegos, "centro_local": [cx_l, cy_l],
        "huella_txt": f"{num_es(vit.huella[1][0] - vit.huella[0][0], 2)} × {num_es(vit.huella[2][1] - vit.huella[1][1], 2)} m"
        if len(vit.huella) == 4 else "",
        "pos": {"x": ox_, "y": oy_, "rot": rot},
        "fallas": [{"id": cid, "d": tr.ruta(g), "titulo": next((c["titulo"] for c in esc.chequeos if c["id"] == cid), cid)}
                   for cid, g in esc.fallas],
        "dudas": [{"id": cid, "d": tr.ruta(g)} for cid, g in esc.dudas],
        "adosamientos": [tr.ruta(g) for g in esc.adosamientos],
        "cotas": cotas,
        "rotulos": {"antejardin": _rotulo_en(esc.antejardin, tr), "franja": _rotulo_en(esc.franja, tr, casa),
                    "edificable": _rotulo_en(esc.edificable, tr)},
        "textos": {
            "antejardin": f"antejardín {num_es(ch_ante['limite'], 2)} m" if ch_ante.get("limite") is not None else "antejardín",
            "franja": _texto_franja(todas, ch_dist),
            "edificable": f"aquí se puede construir · {num_es(esc.edificable.area, 0)} m²",
        },
    }


def _texto_franja(cotas: list[dict[str, Any]], ch: dict[str, Any]) -> str:
    """«4 m a los vecinos», o «1,4 a 2,5 m a los vecinos» si cada lado exige otra cosa (art. 6.2.9)."""
    lados = [c for c in cotas if c["lado"] in ("izquierda", "derecha") and c.get("exigido") is not None]
    lados = lados or [c for c in cotas if c["lado"] == "lateral" and c.get("exigido") is not None]
    ex = sorted({round(c["exigido"], 2) for c in lados})
    if len(ex) > 1:
        return f"{num_es(ex[0], 2)} a {num_es(ex[-1], 2)} m a los vecinos"
    lim = ex[0] if ex else ch.get("limite")
    return f"{num_es(lim, 2)} m a los vecinos" if lim is not None else "distancia a los vecinos"


def _escena(clave: str, evs: dict[str, Evaluacion]) -> dict[str, Any]:
    """Una escena de planta: lo fijo del lote (entorno, calle, lote) y sus estados (posición o régimen)."""
    escs = [construir(ev) for ev in evs.values()]
    e0 = escs[0]
    todo = unary_union([g for es in escs for g in (es.lote, es.calle, *es.calles_extra)])
    minx, miny, maxx, maxy = todo.bounds
    size = max(maxx - minx, maxy - miny)
    m = 5.0 if e0.contexto is not None else 0.12 * size + 3.0  # el lote manda; el entorno llena el resto del ancho
    tr = _Plano((minx - m, miny - m, maxx + m, maxy + m), 20, 30, ESC_W - 40, ESC_H - 80)
    ocupado: list = []

    def caja(x: float, y: float, ang: float, txt: str, size: float):
        from shapely import affinity

        w, h = ancho_texto(txt, size) + 8, size + 6
        return affinity.rotate(box(x - w / 2, y - h / 2, x + w / 2, y + h / 2), ang, origin=(x, y))

    estados = {k: _estado(ev, tr) for k, ev in evs.items()}
    for st in estados.values():
        for regla in ("antejardin", "franja"):
            ro = st["rotulos"].get(regla)
            if ro:
                ocupado.append(caja(ro[0], ro[1], ro[2], st["textos"][regla], 16))

    # la calle del motor: su rótulo, centrado frente al lote
    calle_txt = (f"calle · {num_es(e0.ancho_calle, 1)} m" if e0.ancho_calle else "calle · ancho sin dato")
    eje = e0.eje_calle
    f0, f1 = e0.frente
    medio = Point((f0[0] + f1[0]) / 2, (f0[1] + f1[1]) / 2)
    pc = eje.interpolate(eje.project(medio))
    cx, cy = tr.p(pc.x, pc.y)
    ang_c = _ang_px(tr, f0, f1)
    ocupado.append(caja(cx, cy, ang_c, calle_txt, 17))
    # cotas de los lados del lote, por fuera, sin pisar la calle ni entre ellas
    lados = []
    pts = list(e0.lote.exterior.coords)[:-1]
    for a, b in zip(pts, pts[1:] + pts[:1]):
        (ax, ay), (bx, by) = tr.p(*a), tr.p(*b)
        lg = math.hypot(bx - ax, by - ay)
        if lg < 60:
            continue
        nx, ny = -(by - ay) / lg, (bx - ax) / lg  # normal exterior en pantalla (lote antihorario, y invertida)
        txt = f"{num_es(math.dist(a, b), 2)} m"
        ang = _ang_px(tr, a, b)
        for t in (0.5, 0.3, 0.7):
            for d in (14, 30):
                x, y = ax + (bx - ax) * t + nx * d, ay + (by - ay) * t + ny * d
                cj = caja(x, y, ang, txt, 15)
                if not any(cj.intersects(o) for o in ocupado):
                    ocupado.append(cj)
                    lados.append([round(x, 1), round(y, 1), round(ang, 1), txt])
                    break
            else:
                continue
            break
    base = []
    nombres = []
    if e0.contexto is not None:
        ctx_svg, calles = _contexto_planta(e0, tr, 0, 0, ESC_W, ESC_H)
        base.append('<g class="capa capa-ctx">' + "".join(ctx_svg) + "</g>")
        rot = Rotulos(limite=box(6, 6, ESC_W - 6, ESC_H - 6))
        for ob in (box(0, 0, 420, 70), box(ESC_W - 90, 0, ESC_W, 110), box(0, ESC_H - 60, 260, ESC_H),
                   box(ESC_W - 330, ESC_H - 26, ESC_W, ESC_H), *ocupado):
            rot.ocupar(ob)  # insignias, norte, escala, atribución, calle y lados
        rot.ocupar(tr.g(unary_union([es.lote for es in escs])).buffer(12))
        nombres = _rotular_calles_ctx(calles, tr, e0, rot)
    calle = [f'<path class="calle" d="{tr.ruta(e0.calle)}"/>',
             f'<path class="eje" d="{tr.ruta(e0.eje_calle)}"/>']
    calle += [f'<path class="calle" d="{tr.ruta(c)}"/>' for c in e0.calles_extra]
    base.append('<g class="capa capa-calle">' + "".join(calle) + "</g>")
    base.append(f'<g class="capa capa-lote"><path class="lote" d="{tr.ruta(e0.lote)}"/></g>')
    if nombres:
        base.append('<g class="capa capa-ctx capa-ctx-nombres">' + "".join(nombres) + "</g>")
    lado_px = tr.g(e0.lote).length
    largo_esc = next((L for L in (1, 2, 5, 10, 20, 50, 100) if L * tr.k >= 90), 100)
    ctx = e0.contexto
    return {
        "clave": clave, "base": "".join(base), "borde": tr.ruta(e0.lote), "borde_largo": round(lado_px, 1),
        "k": tr.k, "ox": tr.ox, "oy": tr.oy,
        "lados": lados, "calle_txt": [round(cx, 1), round(cy, 1), round(ang_c, 1), calle_txt],
        "norte": round(ctx.rotacion_grados, 2) if ctx is not None else 0.0,
        "escala": {"m": largo_esc, "px": round(largo_esc * tr.k, 1)},
        "ilustrativa": bool(ctx is not None and ctx.ubicacion_ilustrativa),
        "atribucion": ctx.atribucion if ctx is not None else None,
        "estados": estados,
    }


def _evaluar_en(datos: Datos, vit: str, lote: str, regimen: str, pos: dict[str, float] | None = None) -> Evaluacion:
    p = Posicion(pos["x"], pos["y"], pos.get("rot", 0.0)) if pos else None
    ev = evaluar(datos, vit, lote, regimen=regimen, posicion=p)
    assert isinstance(ev, Evaluacion)
    return ev


# --------------------------------------------------------------------------- piezas de cada paso


def _casa_svg(vit) -> str:
    """Escenario del paso 1: la huella acotada y la fachada con sus pisos (medidas de la ficha de la VIT)."""
    xs, ys = [p[0] for p in vit.huella], [p[1] for p in vit.huella]
    w, d = max(xs) - min(xs), max(ys) - min(ys)
    h = vit.altura_total_m or (vit.pisos or 1) * (vit.altura_piso_m or 2.6)
    hp = vit.altura_piso_m or h / (vit.pisos or 1)
    k = min(330 / max(w, d), 470 / max(h, 1), 330 / max(w, 1))
    # planta (izquierda)
    px0, py0 = 110.0, 560.0
    pw, pd = w * k, d * k
    out = ['<svg class="casa-svg" viewBox="0 0 1000 700" role="img" aria-label="La vivienda: planta y fachada">',
           '<defs><pattern id="rc-ventana" width="1" height="1"><rect width="1" height="1" fill="#EAF1FD"/></pattern></defs>',
           f'<text class="cap" x="{px0}" y="90">PLANTA (huella)</text>',
           f'<rect class="huella-casa dibuja" x="{px0}" y="{py0 - pd:.1f}" width="{pw:.1f}" height="{pd:.1f}" pathLength="1"/>']
    ciego = [i for i, cv in enumerate(vit.con_vano or []) if cv is False]
    pts = [(px0 + (x - min(xs)) * k, py0 - (y - min(ys)) * k) for x, y in vit.huella]
    for i in ciego:
        (ax, ay), (bx, by) = pts[i], pts[(i + 1) % len(pts)]
        out.append(f'<line class="muro-ciego rev-svg" x1="{ax:.1f}" y1="{ay:.1f}" x2="{bx:.1f}" y2="{by:.1f}"/>')
        out.append(f'<text class="nota rev-svg" x="{(ax + bx) / 2 - 12:.1f}" y="{(ay + by) / 2:.1f}" '
                   f'transform="rotate(-90 {(ax + bx) / 2 - 12:.1f} {(ay + by) / 2:.1f})" text-anchor="middle">fachada sin ventanas</text>')
    out.append(f'<g class="cota rev-svg"><line x1="{px0}" y1="{py0 + 28}" x2="{px0 + pw:.1f}" y2="{py0 + 28}"/>'
               f'<text x="{px0 + pw / 2:.1f}" y="{py0 + 56}">{num_es(w, 2)} m</text></g>')
    out.append(f'<g class="cota rev-svg"><line x1="{px0 + pw + 28:.1f}" y1="{py0}" x2="{px0 + pw + 28:.1f}" y2="{py0 - pd:.1f}"/>'
               f'<text x="{px0 + pw + 40:.1f}" y="{py0 - pd / 2 + 8:.1f}" style="text-anchor:start">{num_es(d, 2)} m</text></g>')
    out.append(f'<text class="area rev-svg" x="{px0 + pw / 2:.1f}" y="{py0 - pd / 2 + 8:.1f}">{num_es(w * d, 2)} m²</text>')
    out.append(f'<text class="nota rev-svg" x="{px0 + pw / 2:.1f}" y="{py0 + 90}">frente (hacia la calle)</text>')
    # fachada (derecha)
    fx0, fy0 = 650.0, 560.0
    fw = w * k
    out.append(f'<text class="cap" x="{fx0}" y="90">FACHADA ({vit.pisos} pisos)</text>')
    out.append(f'<line class="suelo" x1="{fx0 - 40}" y1="{fy0}" x2="{fx0 + fw + 40:.1f}" y2="{fy0}"/>')
    pisos = int(vit.pisos or 1)
    for i in range(pisos):
        y1 = fy0 - (i + 1) * hp * k
        alto = hp * k if i < pisos - 1 else (h - (pisos - 1) * hp) * k
        y1 = fy0 - i * hp * k - alto
        out.append(f'<g class="piso" style="--i:{i}"><rect x="{fx0}" y="{y1:.1f}" width="{fw:.1f}" height="{alto:.1f}"/>')
        n_v = max(1, int(w // 2.6))
        for j in range(n_v):
            vx = fx0 + (j + 0.5) * fw / n_v - 0.6 * k
            out.append(f'<rect class="ventana" x="{vx:.1f}" y="{y1 + 0.35 * hp * k:.1f}" width="{1.2 * k:.1f}" height="{1.2 * k:.1f}"/>')
        out.append("</g>")
    out.append(f'<g class="cota rev-svg"><line x1="{fx0 - 28}" y1="{fy0}" x2="{fx0 - 28}" y2="{fy0 - h * k:.1f}"/>'
               f'<text x="{fx0 - 40}" y="{fy0 - h * k / 2 + 8:.1f}" style="text-anchor:end">'
               + (f"{num_es(h, 2)} m" if vit.altura_total_m else "altura no publicada") + "</text></g>")
    out.append("</svg>")
    return "".join(out)


def _mini_lote(datos: Datos, lote_id: str, ev: Evaluacion) -> str:
    lo = datos.lote(lote_id)
    pol = Polygon(lo.poligono)
    x0, y0, x1, y1 = pol.bounds
    s = max(x1 - x0, y1 - y0) * 1.12
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2

    def p(x, y):
        return (x - cx) / s * 100 + 50, 50 - (y - cy) / s * 100

    d = "M" + " L".join(f"{a:.1f},{b:.1f}" for a, b in (p(*q) for q in lo.poligono)) + " Z"
    hu = ev.verificacion.emplazamiento.huella
    dh = "M" + " L".join(f"{a:.1f},{b:.1f}" for a, b in (p(*q) for q in list(hu.exterior.coords)[:-1])) + " Z"
    f0, f1 = lo.poligono[lo.frente_arista], lo.poligono[(lo.frente_arista + 1) % len(lo.poligono)]
    (ax, ay), (bx, by) = p(*f0), p(*f1)
    sem = SEMAFORO.get(ev.veredicto, "gris")
    return (f'<svg viewBox="0 0 100 100" class="mini" aria-hidden="true"><path class="m-lote" d="{d}"/>'
            f'<line class="m-frente" x1="{ax:.1f}" y1="{ay:.1f}" x2="{bx:.1f}" y2="{by:.1f}"/>'
            f'<path class="m-casa s-{sem}" d="{dh}"/></svg>')


def lotes_cartera(datos: Datos) -> dict[str, Any]:
    """Los lotes del paso «¿dónde más cabe?»: todos menos los sitios de conjuntos completos."""
    return {lid: lo for lid, lo in datos.lotes().items() if not es_conjunto(lo)}


def _tipo_tag(ol: dict[str, Any]) -> tuple[str, str]:
    """(texto corto de la etiqueta, texto del title) según el origen del lote."""
    if ol["tipo"] == "ficticio":
        return "lote ficticio", "lote ficticio (caso de enseñanza)"
    if ol["tipo"] == "real_minvu":
        return "proyecto Minvu", f'{ol["etiqueta"]}: {ol.get("nota_escala") or ""}'.rstrip(": ")
    return "mapeado en OSM", "sitio mapeado en OpenStreetMap"


def _cartera(datos: Datos) -> tuple[str, dict[str, Any], dict[str, Any]]:
    """Paso «¿dónde más cabe esta casa?»: una tarjeta por lote, ordenadas de mejor a peor veredicto (los sitios
    primero a igual veredicto), con mini planta, dos semáforos y un botón para abrir ese lote en AutoCAD.

    Deja fuera los sitios de conjuntos completos (polígonos de proyectos Minvu): no son lotes comparables con los
    demás; se ven en la página de match (`match.html`)."""
    from .galeria import motivo

    vit = datos.vit(VIT)
    filas = []
    for lid, lo in lotes_cartera(datos).items():
        ev = evaluar(datos, VIT, lid, regimen="ambos")
        ver = ev.veredictos
        rango = min(ORDEN_VEREDICTO.index(ver[r]) for r in ver)
        filas.append((rango, ORDEN_VEREDICTO.index(ver["general"]), lo.ficticio, lid, lo, ev))
    filas.sort(key=lambda x: x[:4])
    tarjetas, resumen = [], {}
    cuenta: dict[str, dict[str, int]] = {"general": {}, "art_6_2_9": {}}
    for i, (_, _, _, lid, lo, ev) in enumerate(filas):
        ver = ev.veredictos
        res = {reg: getattr(ev, reg).a_dict() for reg in ("general", "art_6_2_9")}
        cabe = {reg: ver[reg] in CABE for reg in ver}
        resumen[lid] = {"veredictos": ver, "motivos": {reg: motivo(res[reg]) for reg in res}, "cabe": cabe,
                        "ficticio": lo.ficticio}
        for reg in ver:
            cuenta[reg][ver[reg]] = cuenta[reg].get(ver[reg], 0) + 1
        ol = origen_lote(lo)
        luces = "".join(
            f'<span class="luz s-{SEMAFORO[ver[reg]]}" style="--j:{2 * i + k}" title="{_e(motivo(res[reg]))}">'
            f'<b>{"General" if reg == "general" else "Art. 6.2.9"}</b><span class="lz"><i></i><em>{_e(VEREDICTO_TXT[ver[reg]])}</em></span></span>'
            for k, reg in enumerate(("general", "art_6_2_9")))
        area = Polygon(lo.poligono).area
        reg_ac = "general" if cabe["general"] or not cabe["art_6_2_9"] else "art_6_2_9"
        ac = _e(json.dumps({"vit": VIT, "lote": lid, "regimen": reg_ac}))
        tarjetas.append(
            f'<div class="tarjeta-lote {"cabe-g" if cabe["general"] else "cabe-a" if cabe["art_6_2_9"] else "no-cabe"}" '
            f'style="--i:{i}" data-lote="{_e(lid)}" title="{_e(lo.comuna)} · zona {_e(lo.zona)} · '
            f'{_e(_tipo_tag(ol)[1])}">'
            f'{_mini_lote(datos, lid, ev.general)}'
            f'<div class="tl-txt"><strong>{_e(lo.comuna)}</strong>'
            f'<span class="tl-sub">zona {_e(lo.zona)}</span><span class="tl-sub">{num_es(area, 0)} m²</span>'
            f'<span class="tag {"t-ficticio" if ol["tipo"] == "ficticio" else "t-real"}">'
            f'{_e(_tipo_tag(ol)[0])}</span>'
            f'<button type="button" class="ac-mini" data-ac="{ac}" title="Dibujar esta casa en este lote en AutoCAD">AutoCAD</button>'
            f'</div><div class="luces">{luces}</div></div>')
    html_ = (f'<div class="cartera" aria-label="La {_e(vit.nombre)} en los {len(tarjetas)} lotes">'
             + "".join(tarjetas) + "</div>")
    return html_, resumen, cuenta


def _tarjetas_complementos(datos: Datos) -> tuple[str, list[dict[str, Any]], dict[str, Any]]:
    cards, usados, resultados = [], [], {}
    orden = [("puerto-varas-02", "general", "termico"), ("puerto-varas-02", "general", "fundacion"),
             ("nueva-imperial-01", "art_6_2_9", "sanitario")]
    evs: dict[tuple[str, str], dict[str, Any]] = {}
    for lid, reg, _ in orden:
        if (lid, reg) not in evs:
            evs[(lid, reg)] = _evaluar_en(datos, VIT, lid, reg).a_dict()
            resultados[f"{VIT}__{lid}__{reg}"] = evs[(lid, reg)]
    ficticios = False
    etiqueta = None
    for i, (lid, reg, fid) in enumerate(orden):
        r = evs[(lid, reg)]
        f = next((x for x in r.get("fichas") or [] if x["id"] == fid), None)
        if f is None:
            continue
        lo = datos.lote(lid)
        ficticios = ficticios or bool(r.get("precios_ficticios"))
        etiqueta = etiqueta or r.get("etiqueta_precios")
        barata = set(f.get("combinacion_mas_barata") or [])
        alts = []
        for a in f.get("alternativas") or []:
            if a.get("costo_uf") is not None:
                costo = f"{num_es(a['costo_uf'], 1)} UF"
            else:
                costo = "sin precio"
            alts.append(f'<li class="{"barata" if a["id"] in barata else ""}" title="{_e(a.get("nota_costo") or "")}">'
                        f'<span class="a-tit">{_e(a["titulo"])}{" <em class=verde>más verde</em>" if a.get("mas_verde") else ""}'
                        f'{" <em class=falta>falta dato</em>" if a.get("aplica") == "falta_dato" else ""}</span>'
                        f'<span class="a-uf">{_e(costo)}</span></li>')
        motivo_ = " ".join(f.get("motivo") or [])
        ol = origen_lote(lo)
        cards.append(
            f'<article class="tarjeta-comp" style="--i:{i}"><header><span class="c-ico c-{fid}" aria-hidden="true"></span>'
            f'<div><h3>{_e(f["titulo"])}</h3><p class="c-lote">{_e(lo.comuna)} · {_e(lo.zona)} · '
            f'<span class="tag {"t-ficticio" if ol["tipo"] == "ficticio" else "t-real"}">{_e("sitio mapeado en OpenStreetMap" if ol["tipo"] == "real_osm" else ol["etiqueta"])}</span></p></div></header>'
            f'<p class="c-motivo">{_e(motivo_)}</p><ul class="alts">{"".join(alts)}</ul>'
            + (f'<p class="c-min">desde {_cuenta(f["costo_minimo_uf"], 1, " UF")}</p>' if f.get("costo_minimo_uf") is not None else "")
            + "</article>")
        usados.append({"lote": lid, "regimen": reg, "ficha": fid})
    html_ = f'<div class="complementos">{"".join(cards)}</div>'
    if ficticios and etiqueta:
        html_ += f'<p class="etiqueta-precios rev">{_e(etiqueta.upper())}</p>'
    return html_, usados, {"resultados": resultados, "precios_ficticios": ficticios, "etiqueta": etiqueta}


def _iso(ev: Evaluacion) -> str:
    from .isometrico import dibujar_isometrico

    return dibujar_isometrico(ev, ev.normativa)


def _dxf(ev: Evaluacion) -> dict[str, Any]:
    """El DXF del cierre (en base64) y sus capas NB-…, leídas del mismo archivo: nombre, color y si viene apagada."""
    import io

    import ezdxf
    from ezdxf import colors

    from .dxf import dxf_bytes

    b = dxf_bytes(ev)
    doc = ezdxf.read(io.StringIO(b.decode("utf-8", "replace")))
    capas = []
    for capa in doc.layers:
        nombre = capa.dxf.name
        if not nombre.upper().startswith("NB-"):
            continue
        aci = abs(int(capa.dxf.color or 7))
        r, g, b_ = (30, 34, 39) if aci in (7, 0) else colors.aci2rgb(aci)
        capas.append({"nombre": nombre, "color": f"#{r:02X}{g:02X}{b_:02X}", "apagada": capa.is_off()})
    return {"b64": base64.b64encode(b).decode("ascii"), "capas": capas}


# --------------------------------------------------------------------------- datos del recorrido


def _sugerencias(datos: Datos, escena: dict[str, Any], lote_id: str) -> dict[str, Any]:
    """Las posiciones donde la casa sí cabe, que el motor busca y verifica una por una (lo mismo que NBMEJOR)."""
    from .servicios import sugerir_emplazamientos

    s = sugerir_emplazamientos(datos, VIT, lote_id, n=5)
    k, ox, oy = escena["k"], escena["ox"], escena["oy"]
    out = []
    for sg in s["sugerencias"]:
        pts = [(ox + k * x, oy - k * y) for x, y in sg["huella"]]
        cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        while any(math.dist((cx, cy), o["centro"]) < 22 for o in out):  # números de posiciones que caen juntas
            cy += 24
        out.append({"rango": sg["rango"], "d": "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + " Z",
                    "centro": [round(cx, 1), round(cy, 1)], "descripcion": sg["descripcion"],
                    "veredicto": sg["veredicto"], "emplazamiento": sg["emplazamiento"]})
    return {"revisadas": s["revisadas"], "lista": out}


def datos_recorrido(datos: Datos) -> dict[str, Any]:
    """Todo lo que la página necesita, calculado por el motor ahora. Sin texto con cifras escritas a mano."""
    vit = datos.vit(VIT)
    resultados: dict[str, Any] = {}

    def guardar(ev: Evaluacion, clave: str) -> dict[str, Any]:
        r = ev.a_dict()
        resultados[clave] = r
        return r

    # El Quisco (caso de enseñanza): la casa donde la pone el motor, y la misma corrida 4 m a la izquierda
    eq_auto = _evaluar_en(datos, VIT, LOTE_INICIO, "general")
    r_auto = guardar(eq_auto, f"{VIT}__{LOTE_INICIO}__general")
    e_auto = eq_auto.verificacion.emplazamiento
    dx, dy = e_auto.marco.vector_a_mundo(-CORRIMIENTO_M, 0.0)
    pos_corrida = {"x": e_auto.origen[0] + dx, "y": e_auto.origen[1] + dy, "rot": e_auto.rotacion_grados}
    eq_corr = _evaluar_en(datos, VIT, LOTE_INICIO, "general", pos_corrida)
    r_corr = guardar(eq_corr, f"{VIT}__{LOTE_INICIO}__general__corrida")
    # Puerto Varas 01 (sitio mapeado en OSM): la norma general y el art. 6.2.9
    pv_g = _evaluar_en(datos, VIT, LOTE_629, "general")
    pv_a = _evaluar_en(datos, VIT, LOTE_629, "art_6_2_9")
    r_pvg, r_pva = guardar(pv_g, f"{VIT}__{LOTE_629}__general"), guardar(pv_a, f"{VIT}__{LOTE_629}__art_6_2_9")
    # Nueva Imperial 02 (sitio mapeado en OSM): otra vivienda tipo
    ni_5 = _evaluar_en(datos, VIT_5P, LOTE_REAL, "general")
    ni_3 = _evaluar_en(datos, VIT, LOTE_REAL, "general")
    r_ni5, r_ni3 = guardar(ni_5, f"{VIT_5P}__{LOTE_REAL}__general"), guardar(ni_3, f"{VIT}__{LOTE_REAL}__general")

    escenas = {
        "eq": _escena("eq", {"auto": eq_auto, "corrida": eq_corr}),
        "pv": _escena("pv", {"general": pv_g, "art_6_2_9": pv_a}),
        "ni": _escena("ni", {"5p": ni_5}),
    }
    sug = _sugerencias(datos, escenas["eq"], LOTE_INICIO)
    escenas["eq"]["sugerencias"] = sug["lista"]
    isos = {"eq": _iso(eq_auto), "eq_corr": _iso(eq_corr), "pv_g": _iso(pv_g), "pv_a": _iso(pv_a), "ni5": _iso(ni_5)}
    tarjetas, comp_usados, comp = _tarjetas_complementos(datos)
    resultados.update(comp["resultados"])
    cartera_html, cartera, cuenta = _cartera(datos)
    pasos = _pasos(datos, vit, {"auto": r_auto, "corr": r_corr, "pvg": r_pvg, "pva": r_pva, "ni5": r_ni5, "ni3": r_ni3},
                   escenas, sug, comp, cartera, cuenta)
    lo_eq = datos.lote(LOTE_INICIO)
    meta = {"eq": "eq", "eq_corr": "eq", "pv_g": "pv", "pv_a": "pv", "ni5": "ni"}
    return {
        "vit": VIT, "pasos": pasos, "escenas": escenas, "isos": isos, "casa": _casa_svg(vit),
        "complementos": tarjetas, "complementos_usados": comp_usados, "cartera": cartera_html,
        "cartera_resumen": cartera, "cartera_cuenta": cuenta,
        "dxf": {"nombre": f"{VIT}__{LOTE_INICIO}__general.dxf", **_dxf(eq_auto)},
        "isos_meta": {k: {"ilustrativa": escenas[e]["ilustrativa"], "atribucion": escenas[e]["atribucion"]}
                      for k, e in meta.items()},
        "resultados": resultados,
        "lote_inicio": {"id": LOTE_INICIO, "nombre": lo_eq.nombre},
    }


def _pasos(datos: Datos, vit, R: dict[str, dict[str, Any]], escenas, sug, comp, cartera, cuenta) -> list[dict]:
    """Los pasos: título, texto del panel por fase (con cifras del motor) y qué anima el escenario."""
    r_auto, r_corr, r_pvg, r_pva, r_ni5, r_ni3 = (R[k] for k in ("auto", "corr", "pvg", "pva", "ni5", "ni3"))
    zona = datos.zona_de_lote(datos.lote(LOTE_INICIO))
    lo_eq, lo_pv, lo_ni = datos.lote(LOTE_INICIO), datos.lote(LOTE_629), datos.lote(LOTE_REAL)
    ctx_eq, ctx_pv, ctx_ni = (datos.contexto_de(x) for x in (LOTE_INICIO, LOTE_629, LOTE_REAL))
    osm = _chip("© colaboradores de OpenStreetMap (ODbL)", "fuente")
    v5 = datos.vit(VIT_5P)

    def ac(lote: str, regimen: str = "general", vit_id: str = VIT) -> dict[str, str]:
        return {"vit": vit_id, "lote": lote, "regimen": regimen}

    def chips_lote(lo, ctx) -> list[dict]:
        ol = origen_lote(lo)
        etq = "sitio mapeado en OpenStreetMap" if ol["tipo"] == "real_osm" else ol["etiqueta"]
        out = [_chip(etq, "ficticio" if ol["tipo"] == "ficticio" else "real", ol.get("fuente") or ol.get("nota"))]
        if lo.ficticio:
            out.append(_chip("caso de enseñanza", "ficticio", lo.nota_ficticio))
        if ctx is not None and ctx.ubicacion_ilustrativa:
            out.append(_chip("ubicación ilustrativa", "ficticio", "El lote no existe: se dibuja en un lugar real de su zona para dar contexto."))
        if lo.suelo_ficticio or lo.sanitario.ficticio:
            out.append(_chip("suelo y agua de ejemplo", "ficticio", "Suelo y factibilidad sanitaria inventados para la demo."))
        if ctx is not None:
            out.append(osm)
        return out

    vit_chips = [_chip("VIT aprobada (Minvu)", "real", (vit.crudo.get("aprobacion_detalle") or {}).get("documento"))]
    if vit.altura_total_m is None:
        vit_chips.append(_chip("altura no publicada", "ficticio"))
    det = (vit.crudo.get("aprobacion_detalle") or {}) if isinstance(vit.crudo, dict) else {}
    ap = vit.aprobacion
    xs, ys = [p[0] for p in vit.huella], [p[1] for p in vit.huella]
    w, d = max(xs) - min(xs), max(ys) - min(ys)

    # paso 1: la casa
    p1 = (f'<p class="lead rev">El «{_e(vit.nombre)}» de {_e(vit.fabricante)} es una <strong>Vivienda Industrializada Tipo</strong>: '
          f'un proyecto que el Minvu ya revisó y aprobó para repetirse en distintos terrenos.</p>'
          f'<div class="cifras">'
          f'<div class="cifra rev"><b>{_cuenta(vit.pisos, 0)}</b><span>pisos</span></div>'
          f'<div class="cifra rev"><b>{_cuenta(vit.unidades, 0)}</b><span>viviendas</span></div>'
          f'<div class="cifra rev"><b>{_cuenta(vit.altura_total_m, 2, " m")}</b><span>de alto</span></div>'
          f'<div class="cifra rev"><b>{_cuenta(w * d, 2, " m²")}</b><span>de huella ({num_es(w, 2)} × {num_es(d, 2)} m)</span></div>'
          f'<div class="cifra rev"><b>{_cuenta(vit.sup_edificada_total_m2, 2, " m²")}</b><span>construidos</span></div>'
          f'</div>'
          f'<p class="aprob rev"><strong>Aprobada para</strong> zonas térmicas {_e(", ".join(ap.zonas_termicas or []))} · '
          f'zona sísmica hasta {_e(ap.zona_sismica)} · suelos hasta {_e(ap.suelo_tipo)}.</p>'
          f'<p class="fuente rev">Fuente: {_e(det.get("documento") or "")}; {_e((det.get("fuente") or {}).get("texto") or "")}.</p>'
          f'<p class="pregunta rev">¿Cabe en un terreno dado? El motor lo revisa regla por regla.</p>')

    # paso 2: el lugar (caso de enseñanza)
    lote_area = Polygon(lo_eq.poligono).area
    lx = max(p[0] for p in lo_eq.poligono) - min(p[0] for p in lo_eq.poligono)
    ly = max(p[1] for p in lo_eq.poligono) - min(p[1] for p in lo_eq.poligono)
    zfu = zona.fuente.texto if zona and zona.fuente else ""
    calle_osm = (lo_eq.crudo.get("origen_local") or {}).get("calle") if isinstance(lo_eq.crudo, dict) else None
    p2 = (f'<p class="lead rev">Un lote de {num_es(lx, 2)} × {num_es(ly, 2)} m en la zona <strong>{_e(lo_eq.zona)}</strong> '
          f'del plan regulador de {_e(lo_eq.comuna)}.</p>'
          f'<div class="cifras"><div class="cifra rev"><b>{_cuenta(lote_area, 0, " m²")}</b><span>de terreno</span></div>'
          f'<div class="cifra rev"><b>{_cuenta(lo_eq.ancho_calle_m or 0, 0, " m")}</b><span>de ancho de calle'
          f'{" (supuesto)" if "calle es supuesto" in (lo_eq.nota_ficticio or "") else ""}</span></div></div>'
          f'<p class="rev">Lo que pide la zona {_e(lo_eq.zona)}: antejardín {num_es(zona.antejardin_m, 2)} m · altura hasta '
          f'{num_es(zona.altura_max_m, 2)} m · ocupación hasta {num_es(zona.cos * 100, 0)} % · constructibilidad {num_es(zona.cc, 2)} · '
          f'densidad {num_es(zona.densidad_hab_ha, 0)} hab/ha.</p>'
          f'<p class="nota-honesta rev"><strong>Caso de enseñanza:</strong> el lote es inventado (un rectángulo simple para '
          f'seguir las cuentas a mano). La zona y sus normas son reales; el mapa de fondo también: el lote se dibuja en una '
          f'<strong>ubicación ilustrativa</strong> dentro de su zona'
          + (f', frente a la calle {_e(calle_osm)}' if calle_osm else "") + '. Más adelante, sitios mapeados en OpenStreetMap.</p>'
          f'<p class="fuente rev">Fuente: {_e(zfu)}.</p>')

    # paso 3: reglas
    ch_ante, ch_dist = _chequeo(r_auto, "antejardin"), _chequeo(r_auto, "distanciamientos")
    ed_m2 = escenas["eq"]["estados"]["auto"]["edificable_m2"]
    reglas = [
        (f'<li class="regla rev"><span class="sw sw-ante"></span><div><strong>Antejardín: {num_es(ch_ante.get("limite"), 2)} m</strong>'
         f'<span>Desde la reja hacia adentro no se construye. Fuente: {_e(_fuente_corta(ch_ante))}.</span></div></li>'),
        (f'<li class="regla rev"><span class="sw sw-franja"></span><div><strong>Distancia a los vecinos: {num_es(ch_dist.get("limite"), 2)} m</strong>'
         f'<span>La casa mide {num_es(vit.altura_total_m, 2)} m, más de 7 m: la OGUC (art. 2.6.3) pide {num_es(ch_dist.get("limite"), 2)} m por lado.</span></div></li>'),
        (f'<li class="regla rev"><span class="sw sw-edif"></span><div><strong>Donde sí se puede: {_cuenta(ed_m2, 0, " m²")}</strong>'
         f'<span>Lo que queda del lote después de las franjas.</span></div></li>'),
    ]
    p3 = ['<p class="lead rev">El plan regulador y la OGUC dibujan franjas donde no se puede construir.</p>'
          f'<ul class="reglas">{"".join(reglas[:i + 1])}</ul>' for i in range(3)]

    # paso 4: rasante
    ras = next((a for a in r_auto["emplazamiento"]["retiros_por_arista"] if a.get("rasante_grados")), {})
    ch_ras, ch_alt = _chequeo(r_auto, "rasante"), _chequeo(r_auto, "altura_maxima")
    p4 = (f'<p class="lead rev">Desde cada deslinde nace un plano inclinado: la <strong>rasante</strong>. '
          f'La casa tiene que quedar por debajo.</p>'
          f'<div class="cifras"><div class="cifra rev"><b>{_cuenta(ras.get("rasante_grados") or 0, 0, "°")}</b>'
          f'<span>en la región de Valparaíso (OGUC art. 2.6.3)</span></div>'
          f'<div class="cifra rev"><b>{_cuenta(ras.get("rasante_m") or 0, 2, " m")}</b><span>mínimo al deslinde con {num_es(vit.altura_total_m, 2)} m de alto</span></div>'
          f'<div class="cifra rev"><b>{_cuenta(ch_alt.get("limite") or 0, 1, " m")}</b><span>altura máxima de la zona</span></div></div>'
          f'<p class="rev">La caja azul transparente es el volumen donde se puede construir.</p>'
          f'<p class="fuente rev">Fuente: {_e((ch_ras.get("fuente") or {}).get("texto") or "")[:140]}.</p>')

    # paso 5: la casa baja a su lugar
    p5 = (_chequeos_html(r_auto, ids=GEOMETRICOS) + _pildoras(r_auto, GEOMETRICOS) + _sello(r_auto["veredicto"]))

    # paso 6: centrada, corrida, en 3D, la mejor posición (lo mismo que NBVERIFICA y NBMEJOR en AutoCAD)
    ret = r_auto["emplazamiento"]["retiros_m"]
    ret_c = r_corr["emplazamiento"]["retiros_m"]
    ids6 = ["distanciamientos", "rasante", "antejardin", "altura_maxima"]
    lista_sug = "".join(
        f'<li class="rev{" mejor" if s_["rango"] == 1 else ""}"><b>{s_["rango"]}</b>{_e(s_["descripcion"])}</li>'
        for s_ in sug["lista"])
    p6 = [(f'<p class="lead rev">En planta: pegada al antejardín y centrada. Le quedan <strong>{num_es(ret["izquierda"], 2)} m</strong> '
           f'al vecino de la izquierda y {num_es(ret["derecha"], 2)} m al de la derecha; se exigen '
           f'{num_es(ch_dist.get("limite"), 2)} m.</p>'
           + _chequeos_html(r_auto, ids=ids6) + _sello(r_auto["veredicto"])
           + '<p class="rev">Las cotas verdes son las distancias que mide el motor.</p>'),
          (f'<p class="lead rev">¿Y si la corremos {num_es(CORRIMIENTO_M, 0)} m hacia el vecino de la izquierda? '
           f'Queda a {num_es(ret_c["izquierda"], 2)} m.</p>'
           + _chequeos_html(r_corr, ids=ids6) + _sello(r_corr["veredicto"])
           + f'<p class="falla rev">«{_e(_frase(r_corr, "distanciamientos"))}»</p>'),
          (f'<p class="lead rev">En 3D se ve la segunda falla: la <strong>rasante</strong> de ese lado corta la casa.</p>'
           + _chequeos_html(r_corr, ids=["rasante", "distanciamientos"]) + _sello(r_corr["veredicto"])
           + f'<p class="falla rev">«{_e(_frase(r_corr, "rasante"))}»</p>'),
          (f'<p class="lead rev">El motor prueba <strong>{sug["revisadas"]} posiciones</strong>, las verifica una por una '
           f'y propone las que caben. La mejor:</p>'
           f'<ol class="sugerencias">{lista_sug}</ol>' + _sello(r_auto["veredicto"])
           + '<p class="rev">En AutoCAD es <code>NBVERIFICA</code> (revisar donde quedó) y <code>NBMEJOR</code> '
             '(volver a la mejor posición): el mismo motor, los mismos números.</p>')]

    # paso 7: un sitio mapeado en OSM (Puerto Varas), norma general
    pv_area = Polygon(lo_pv.poligono).area
    pv_nc = [c["id"] for c in r_pvg["chequeos"] if c["estado"] == "no_cumple"]
    n_edif = len(ctx_pv.edificios) if ctx_pv is not None else 0
    p7 = [(f'<p class="lead rev">Ahora un <strong>sitio mapeado en OpenStreetMap</strong>: {num_es(pv_area, 0)} m² en '
           f'{_e(lo_pv.comuna)}, zona {_e(lo_pv.zona)}.</p>'
           + ('<p class="rev">Las calles y los edificios del fondo son los que están mapeados en OpenStreetMap '
              'alrededor: este sí es el lugar.</p>' if n_edif else "")
           + f'<p class="rev">El motor la ubica igual que antes: pegada al antejardín.</p>'
           f'<p class="fuente rev">Fuente del sitio: {_e((lo_pv.crudo.get("fuente") or {}).get("texto") or "")}</p>'),
          (f'<p class="lead rev">Con la norma general, lo rojo sobra: la zona {_e(lo_pv.zona)} permite '
           f'{num_es(_chequeo(r_pvg, "altura_maxima").get("limite"), 2)} m de alto.</p>'
           + _chequeos_html(r_pvg, ids=pv_nc + ["distanciamientos", "antejardin"]) + _sello(r_pvg["veredicto"])
           + f'<p class="falla rev">«{_e(_frase(r_pvg, pv_nc[0]) if pv_nc else r_pvg["titular"])}»</p>')]

    # paso 8: art. 6.2.9 en el mismo sitio
    p8 = [(f'<p class="lead rev">Mismo sitio, otra regla: la <strong>densificación predial</strong> (OGUC art. 6.2.9), '
           f'para viviendas de programas del Estado. Las franjas se redibujan y la casa se acerca a la calle.</p>'
           + _chequeos_html(r_pva, ids=["antejardin", "distanciamientos", "rasante"])),
          (f'<p class="lead rev">Y la altura se mide en pisos: el artículo permite hasta '
           f'{_e(_cifra(_chequeo(r_pva, "altura_maxima").get("limite"), _chequeo(r_pva, "altura_maxima").get("unidad")))}.</p>'
           + _chequeos_html(r_pva, ids=["altura_maxima", "zona_termica"]) + _sello(r_pva["veredicto"])
           + '<p class="sub rev">Condiciones del artículo</p>' + _condiciones_html(r_pva)
           + f'<p class="titular rev">{_e(r_pva["titular"])}</p>')]

    # paso 9: otra vivienda tipo en otro sitio mapeado
    ni_area = Polygon(lo_ni.poligono).area
    ni_nc = [c["id"] for c in r_ni5["chequeos"] if c["estado"] == "no_cumple"]
    p9 = [(f'<p class="lead rev">Otra vivienda tipo: el «{_e(v5.nombre)}» de {_e(v5.fabricante)}, {v5.pisos} pisos y '
           f'{v5.unidades} departamentos, en otro <strong>sitio mapeado en OpenStreetMap</strong>: {num_es(ni_area, 0)} m² en '
           f'{_e(lo_ni.comuna)}, zona {_e(lo_ni.zona)}.</p>'
           f'<p class="fuente rev">Fuente del sitio: {_e((lo_ni.crudo.get("fuente") or {}).get("texto") or "")}</p>'),
          (f'<p class="lead rev">En 3D se ve lo que sobra: lo rojo pasa la altura de la zona.</p>'
           + _chequeos_html(r_ni5, ids=ni_nc + ["ocupacion_suelo", "distanciamientos"]) + _sello(r_ni5["veredicto"])
           + f'<p class="nota-honesta rev">La casa de {vit.pisos} pisos sí cabe aquí: «{_e(r_ni3["titular"])}»</p>')]

    # paso 10: complementos
    p10 = ('<p class="lead rev">Cuando el lote pide más de lo que la VIT tiene aprobado, no es un «no cabe»: es un '
           '<strong>complemento</strong>, con alternativas y su costo.</p>'
           '<p class="rev">Puerto Varas es zona térmica G y su suelo (de ejemplo) es tipo E; en Nueva Imperial no hay '
           'alcantarillado (dato de ejemplo).</p>'
           + (f'<p class="etiqueta-precios rev">{_e((comp.get("etiqueta") or "").upper())}</p>' if comp.get("precios_ficticios") else "")
           + '<p class="fuente rev">Cada alternativa trae su fuente técnica en el detalle (galería y API).</p>')

    # paso 11: ¿dónde más cabe?
    def resumen_reg(reg: str) -> str:
        return "".join(f'<li class="rev"><span class="dot s-{SEMAFORO[v]}"></span>{_e(VEREDICTO_TXT[v])}: '
                       f'<b>{_cuenta(cuenta[reg][v], 0)}</b></li>' for v in ORDEN_VEREDICTO if cuenta[reg].get(v))

    en_general = [lid for lid, x in cartera.items() if x["cabe"]["general"]]
    solo_629 = [lid for lid, x in cartera.items() if not x["cabe"]["general"] and x["cabe"]["art_6_2_9"]]
    reales_cabe = [lid for lid in en_general + solo_629 if not cartera[lid]["ficticio"]]
    nombres_reales = lista_es([f"{datos.lote(x).comuna} ({datos.lote(x).zona})" for x in reales_cabe])
    p11 = [(f'<p class="lead rev">La misma casa en los {len(cartera)} lotes, con las dos reglas, de mejor a peor.</p>'
            f'<div class="dos"><div><p class="sub rev">Norma general</p><ul class="resumen">{resumen_reg("general")}</ul></div>'
            f'<div><p class="sub rev">Art. 6.2.9</p><ul class="resumen">{resumen_reg("art_6_2_9")}</ul></div></div>'
            '<p class="rev">«Cabe» no es «cumple todo»: dice lo que se pudo revisar.</p>'),
           (f'<p class="lead rev">¿Dónde más cabe? Con la norma general, en <strong>{len(en_general)}</strong> lotes; '
            f'con el art. 6.2.9, en <strong>{len(solo_629)}</strong> más, sujeto a confirmar.</p>'
            '<p class="dos-tonos rev"><span class="g">cabe con la norma general</span>'
            '<span class="a">cabe con el art. 6.2.9</span></p>'
            + (f'<p class="rev">Entre los sitios mapeados en OpenStreetMap: {_e(nombres_reales)}.</p>' if reales_cabe else "")
            + '<p class="rev">Así se usa en la oficina: se mira aquí dónde conviene y se abre ese lote en AutoCAD con la '
              'misma casa, para seguir el proyecto.</p>'
            + '<p class="ac-pista rev">Con el puente de AutoCAD encendido, cada tarjeta trae el botón «AutoCAD».</p>'),
           ('<p class="lead rev">Lo que el motor <strong>no</strong> revisa (queda para el proyecto y la DOM):</p>'
            '<ul class="no-revisa">' + "".join(f'<li class="rev">{_e(x.get("corto") or x["id"])}</li>'
                                                for x in r_auto.get("no_revisado") or []) + "</ul>")]

    # paso 12: cierre
    p12 = ('<p class="lead rev">Todo esto también sale como <strong>DXF</strong> en capas, para quien trabaja en CAD.</p>'
           '<ol class="comandos">'
           '<li class="rev"><code>NBDIBUJA</code> elige la VIT, el lote y la regla, y dibuja todo.</li>'
           '<li class="rev"><code>NBVERIFICA</code> mueve la casa en AutoCAD y vuelve a revisar donde quedó.</li>'
           '<li class="rev"><code>NBREGIMEN</code> cambia entre la norma general y el art. 6.2.9.</li>'
           '<li class="rev"><code>NBMEJOR</code> busca la mejor posición válida.</li></ol>'
           '<div class="acciones rev" id="acciones"></div>'
           '<p class="nota-honesta rev">El veredicto es una ayuda para decidir, no un permiso: la Dirección de Obras '
           'Municipales tiene la última palabra.</p>')

    n_fic = sum(1 for lo in lotes_cartera(datos).values() if lo.ficticio)
    n_minvu = sum(1 for lo in datos.lotes().values() if es_conjunto(lo))
    vit5_chips = [_chip("VIT aprobada (Minvu)", "real")] + ([_chip("altura no publicada", "ficticio")] if v5.altura_total_m is None else [])
    precios = [_chip("precios ficticios", "ficticio", comp.get("etiqueta"))] if comp.get("precios_ficticios") else []
    todo = ["ctx", "calle", "lote", "antejardin", "franja", "casa", "cotas", "fallas"]
    eq_g, pv_gen, pv_629 = ac(LOTE_INICIO), ac(LOTE_629), ac(LOTE_629, "art_6_2_9")
    P = [
        {"id": "casa", "titulo": "La casa", "subtitulo": f"{vit.nombre} · {vit.fabricante}", "escenario": "casa",
         "fases": [{"panel": p1}], "chips": vit_chips},
        {"id": "lugar", "titulo": "El lugar", "subtitulo": f"{lo_eq.comuna} · zona {lo_eq.zona} · caso de enseñanza",
         "escenario": "plano",
         "fases": [{"panel": p2, "escena": "eq", "estado": "auto", "capas": ["ctx", "calle", "lote"], "ac": eq_g}],
         "chips": chips_lote(lo_eq, ctx_eq)},
        {"id": "reglas", "titulo": "Las reglas, una por una", "subtitulo": f"{lo_eq.comuna} · zona {lo_eq.zona}",
         "escenario": "plano",
         "fases": [{"panel": p3[0], "escena": "eq", "estado": "auto", "capas": ["ctx", "calle", "lote", "antejardin"], "ac": eq_g},
                   {"panel": p3[1], "escena": "eq", "estado": "auto", "capas": ["ctx", "calle", "lote", "antejardin", "franja"], "ac": eq_g},
                   {"panel": p3[2], "escena": "eq", "estado": "auto",
                    "capas": ["ctx", "calle", "lote", "antejardin", "franja", "edificable"], "ac": eq_g}],
         "chips": chips_lote(lo_eq, ctx_eq)},
        {"id": "rasante", "titulo": "La rasante, en 3D", "subtitulo": f"{lo_eq.comuna} · zona {lo_eq.zona}",
         "escenario": "iso", "fases": [{"panel": p4, "iso": "eq", "modo": "rasante", "ac": eq_g}], "chips": chips_lote(lo_eq, ctx_eq)},
        {"id": "cabe", "titulo": "La casa baja a su lugar", "subtitulo": "cada regla con su número y su fuente",
         "escenario": "iso", "fases": [{"panel": p5, "iso": "eq", "modo": "casa", "ac": eq_g}], "chips": chips_lote(lo_eq, ctx_eq)},
        {"id": "corrida", "titulo": f"¿Y si la corro {num_es(CORRIMIENTO_M, 0)} m?",
         "subtitulo": "centrada cabe, corrida no: el motor mide donde quedó", "escenario": "plano",
         "fases": [{"panel": p6[0], "escena": "eq", "estado": "auto", "capas": todo, "ac": eq_g},
                   {"panel": p6[1], "escena": "eq", "desde": "auto", "estado": "corrida", "capas": todo, "ac": eq_g},
                   {"panel": p6[2], "escenario": "iso", "iso": "eq_corr", "modo": "completo", "ac": eq_g},
                   {"panel": p6[3], "escena": "eq", "desde": "corrida", "estado": "auto", "capas": todo,
                    "fantasmas": True, "ac": eq_g}],
         "chips": chips_lote(lo_eq, ctx_eq)},
        {"id": "sitio-mapeado", "titulo": "Un sitio mapeado, otra respuesta",
         "subtitulo": f"{lo_pv.comuna} · zona {lo_pv.zona} · OpenStreetMap", "escenario": "plano",
         "fases": [{"panel": p7[0], "escena": "pv", "estado": "general", "capas": ["ctx", "calle", "lote", "antejardin", "franja", "casa"],
                    "ac": pv_gen},
                   {"panel": p7[1], "escenario": "iso", "iso": "pv_g", "modo": "completo", "ac": pv_gen}],
         "chips": chips_lote(lo_pv, ctx_pv)},
        {"id": "art-629", "titulo": "Densificación predial (art. 6.2.9)",
         "subtitulo": f"{lo_pv.comuna} · zona {lo_pv.zona} · el mismo sitio, otra regla", "escenario": "plano",
         "fases": [{"panel": p8[0], "escena": "pv", "desde": "general", "estado": "art_6_2_9", "capas": todo, "ac": pv_629},
                   {"panel": p8[1], "escenario": "iso", "iso": "pv_a", "modo": "completo", "ac": pv_629}],
         "chips": chips_lote(lo_pv, ctx_pv)},
        {"id": "otra-vivienda", "titulo": "Otra vivienda, otro sitio mapeado",
         "subtitulo": f"{v5.nombre} · {lo_ni.comuna} · zona {lo_ni.zona}", "escenario": "plano",
         "fases": [{"panel": p9[0], "escena": "ni", "estado": "5p", "capas": ["ctx", "calle", "lote", "antejardin", "franja", "casa"],
                    "ac": ac(LOTE_REAL, vit_id=VIT_5P)},
                   {"panel": p9[1], "escenario": "iso", "iso": "ni5", "modo": "completo", "ac": ac(LOTE_REAL, vit_id=VIT_5P)}],
         "chips": chips_lote(lo_ni, ctx_ni) + vit5_chips},
        {"id": "complementos", "titulo": "Lo que el lote le agrega a la casa", "subtitulo": "complementos, alternativas y costo",
         "escenario": "complementos", "fases": [{"panel": p10}],
         "chips": [_chip("lotes con suelo y agua de ejemplo", "ficticio")] + precios},
        {"id": "donde-mas", "titulo": "¿Dónde más cabe esta casa?",
         "subtitulo": f"la misma casa en los {len(cartera)} lotes · norma general y art. 6.2.9", "escenario": "cartera",
         "fases": [{"panel": p11[0]}, {"panel": p11[1], "donde": True}, {"panel": p11[2], "atenuar": True}],
         "chips": [_chip(f"{n_fic} lotes ficticios (casos de enseñanza), {len(cartera) - n_fic} sitios mapeados en OSM", "ficticio"), osm]
                  + ([_chip(f"{n_minvu} sitios de proyectos Minvu en la página de match", "real",
                            "Polígonos de proyectos Minvu (geoide): sitios de conjuntos completos, no lotes individuales; "
                            "no se comparan aquí con los lotes.")] if n_minvu else [])},
        {"id": "cierre", "titulo": "Llévelo a AutoCAD", "subtitulo": "DXF en capas y comandos NB…", "escenario": "cierre",
         "fases": [{"panel": p12, "ac": eq_g}], "chips": [_chip("DXF del lote de El Quisco", "real")]},
    ]
    return P


# --------------------------------------------------------------------------- HTML


def _logo() -> str:
    """El lockup «Brickies by NextBrick»: el ícono de ladrillos del logo (sin su palabra) y el nombre en texto."""
    ruta = ACTIVOS / "nextbrick-logo.svg"  # copia de docs/marca/nextbrick-logo.svg
    nombre = '<span class="logo-txt">Brickies</span><small class="logo-por">by NextBrick</small>'
    try:
        s = ruta.read_text(encoding="utf-8")
        iso = re.search(r"<g\b.*?</g>", s, re.S)
        if not iso:
            raise OSError("sin ícono")
        icono = f'<svg class="logo" viewBox="-4 -6 94 82" aria-hidden="true">{iso.group(0)}</svg>'
    except OSError:
        icono = ""
    return f'<span class="marca" role="img" aria-label="Brickies by NextBrick">{icono}{nombre}</span>'


def generar_recorrido(datos: Datos, salida: str | Path | None = None, *, modo: str = "estatico",
                      base_api: str = "") -> str:
    """HTML del recorrido. Con `salida`, escribe `salida/recorrido.html`. `modo="api"` enlaza la galería y la
    API de `base_api` (p. ej. «/api/cad»); en `"estatico"` enlaza `index.html` (la galería de `demo`)."""
    if modo not in ("estatico", "api"):
        raise ValueError("modo debe ser «estatico» o «api»")
    D = datos_recorrido(datos)
    D["galeria"] = f"{base_api}/demo" if modo == "api" else "index.html"
    D["match"] = f"{base_api}/match" if modo == "api" else "match.html"
    D["modo"] = modo
    css = (ACTIVOS / "recorrido.css").read_text(encoding="utf-8")
    js = (ACTIVOS / "recorrido.js").read_text(encoding="utf-8")
    templates = "".join(f'<template id="iso-{k}">{v}</template>' for k, v in D.pop("isos").items())
    pasos_nav = "".join(f'<li><button type="button" data-ir="{i}" title="{_e(p["titulo"])}">{i + 1}</button></li>'
                        for i, p in enumerate(D["pasos"]))
    doc = f"""<!DOCTYPE html>
<html lang="es-CL">
<head>
<meta charset="utf-8">
<link rel="icon" href="data:,">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>VIT en el lote · recorrido guiado · Brickies by NextBrick</title>
<style>{CSS_SVG}</style>
<style>{css}</style>
</head>
<body>
<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false"><defs>
<pattern id="rc-rayado" patternUnits="userSpaceOnUse" width="9" height="9" patternTransform="rotate(45)">
<rect width="9" height="9" fill="#D62828" fill-opacity=".22"/><line x1="0" y1="0" x2="0" y2="9" stroke="#D62828" stroke-width="3.2"/></pattern>
</defs></svg>
<div class="diapo" id="diapo">
<header class="cabeza">
{_logo()}
<div class="cab-txt"><p class="kicker">VIT en el lote · recorrido guiado</p><h1 id="titulo"></h1><p id="subtitulo" class="subt"></p></div>
<p class="puente" id="puente" hidden></p>
<p class="contador" aria-live="polite"><span id="n-paso">1</span><span class="de">/ {len(D["pasos"])}</span></p>
</header>
<main class="cuerpo">
<section class="escenario" id="escenario" aria-label="Dibujo"><div class="ac-caja" id="ac-caja">
<button type="button" class="btn-autocad" id="ac-abrir" hidden>Abrir en AutoCAD</button><span class="ac-msg" id="ac-msg" role="status"></span></div></section>
<aside class="panel" id="panel" aria-live="polite"></aside>
</main>
<footer class="pie">
<div class="chips" id="chips"></div>
<nav class="nav" aria-label="Navegación del recorrido">
<button type="button" id="anterior" class="boton" aria-label="Anterior (flecha izquierda)">← Anterior</button>
<ol class="puntos">{pasos_nav}</ol>
<button type="button" id="siguiente" class="boton primario" aria-label="Siguiente (flecha derecha o espacio)">Siguiente →</button>
</nav>
<div class="progreso" aria-hidden="true"><i id="barra"></i></div>
</footer>
</div>
{templates}
<script type="application/json" id="nb-recorrido-datos">{_json_script(D)}</script>
<script>{js}</script>
</body>
</html>
"""
    if salida is not None:
        s = Path(salida)
        s.mkdir(parents=True, exist_ok=True)
        (s / "recorrido.html").write_text(doc, encoding="utf-8")
    return doc
