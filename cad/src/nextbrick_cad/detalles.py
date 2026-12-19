"""Cady y el detalle constructivo: el detalle que trae el proyecto y sus alternativas más económicas o más ecológicas.

El proyecto (uno de `cad/data/proyectos/`) ya dice cómo se construye: la ficha de especificaciones («EPS 40 mm por
el interior de muros perimetrales»), los planos (espesores, metros de fachada) y el presupuesto (partidas, UF).
`cad/data/detalles/catalogo.json` trae, para cada detalle típico de un edificio de hormigón armado, lo que el
proyecto especifica hoy y tres o cuatro salidas, cada una con lo que gana, lo que cuesta, lo que arrastra hacia
especialidades, presupuesto y obra, y la fuente que la respalda.

Reglas (son las del pitch «Un detalle, tres salidas más verdes»):
  - Cady no decide: pone el detalle actual y sus alternativas en la misma hoja y elige quien firma el proyecto.
  - Sin fuente, no se muestra: una alternativa cuyas fuentes no están en el catálogo con título y dirección se
    descarta (queda en `descartadas`, con el motivo), y una cifra sin fuente no se calcula.
  - Los números del proyecto (m², m³, UF) salen de su presupuesto y de sus planos, tal cual; el proyecto es
    FICTICIO (paquete de la Hack) y se dice.
  - Lo que se calcula aquí es simple y se dice cómo: transmitancia por capas (R = e/λ, método de NCh853) y un
    promedio por área entre el paño de muro y la franja del canto de losa. No es un cálculo de puentes térmicos
    (ψ lineal) ni una calificación energética.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from .datos import directorio_datos
from .proyectos import Proyecto, cargar_proyecto

ENFOQUES = ("ecologica", "economica")
ENFOQUE_TXT = {"ecologica": "más ecológica", "economica": "más económica"}
ORDEN_COSTO = {"menor": 0, "igual": 1, "bajo": 2, "medio": 3, "alto": 4}
ORDEN_COSTO_TXT = {"menor": "cuesta menos que lo actual", "igual": "cuesta parecido a lo actual",
                   "bajo": "sobrecosto bajo", "medio": "sobrecosto medio", "alto": "sobrecosto alto"}


class ErrorDetalle(ValueError):
    """Un pedido que no sirve (detalle o alternativa que no existe): el mensaje va tal cual a la persona."""


@lru_cache(maxsize=4)
def _catalogo(ruta: str) -> dict[str, Any]:
    return json.loads(Path(ruta).read_text(encoding="utf-8"))


def cargar_catalogo(raiz: str | Path | None = None) -> dict[str, Any]:
    return _catalogo(str(directorio_datos(raiz) / "detalles" / "catalogo.json"))


# --------------------------------------------------------------------------- lo que el proyecto dice de sí mismo

def _param(p: Proyecto, clave: str) -> float | None:
    v = p.parametros.get(clave)
    return None if v is None else float(v["valor"])


def _partida(p: Proyecto, item: str | None) -> dict[str, Any] | None:
    """La partida del presupuesto con ese ítem («4.20»), con lo que importa: descripción, cantidad, PU y total."""
    if not item:
        return None
    for x in p.partidas:
        if x.get("item") == item:
            return {"item": item, "descripcion": x["descripcion"], "unidad": x["unidad"],
                    "cantidad": round(float(x["cantidad"]), 2), "pu_uf": round(float(x["pu_uf"]), 3),
                    "total_uf": round(float(x["total_uf"]), 1)}
    return None


_CAT_ZONAS: dict[str, Any] = {}   # las zonas del catálogo en uso (las fija detalles_de)


def _espesor_mm(capa: dict[str, Any], p: Proyecto) -> float:
    """El espesor de una capa: un número en mm o el nombre de un parámetro del proyecto en metros («e_ext»)."""
    mm = capa["mm"]
    if isinstance(mm, dict):   # un espesor por zona térmica: {"D": 95, "E": 110}
        zona = (_CAT_ZONAS.get(p.id) or {}).get("zona")
        if zona not in mm:
            raise ErrorDetalle(f"La capa no trae espesor para la zona térmica «{zona}» de {p.id}.")
        return float(mm[zona])
    if isinstance(mm, str):
        v = _param(p, mm)
        if v is None:
            raise ErrorDetalle(f"El proyecto no trae el parámetro «{mm}».")
        return round(v * 1000, 1)
    return float(mm)


# --------------------------------------------------------------------------- transmitancia por capas

def _fuente_ok(cat: dict[str, Any], fid: str | None) -> bool:
    f = cat["fuentes"].get(fid or "")
    return bool(f and f.get("titulo") and f.get("url"))


def _capas(cat: dict[str, Any], capas: list[dict[str, Any]], p: Proyecto) -> tuple[list[dict[str, Any]], float | None, list[str]]:
    """Las capas con su espesor, λ y R; la suma de R (None si a alguna capa le falta λ con fuente) y sus fuentes."""
    fuera, r_total, fuentes = [], 0.0, []
    for c in capas:
        m = cat["materiales"][c["material"]]
        mm = _espesor_mm(c, p)
        lam = m.get("lambda") if _fuente_ok(cat, m.get("fuente")) else None
        if m.get("no_cuenta"):   # sin λ con fuente (yeso-cartón, membrana): se dibuja, no suma resistencia
            fuera.append({"material": c["material"], "nombre": m["nombre"], "mm": mm, "lado": c.get("lado", "muro"),
                          "lambda": None, "r": None, "color": m.get("color"), "trama": m.get("trama"),
                          "nuevo": bool(c.get("nuevo")), "no_cuenta": True})
            continue
        if m.get("camara"):   # una cámara de aire: R fija, no e/λ
            r = m.get("r") if _fuente_ok(cat, m.get("fuente")) else None
        else:
            r = None if lam is None else (mm / 1000) / lam
        if r is None:
            r_total = None
        elif r_total is not None:
            r_total += r
        if m.get("fuente") and m["fuente"] not in fuentes and _fuente_ok(cat, m["fuente"]):
            fuentes.append(m["fuente"])
        fuera.append({"material": c["material"], "nombre": m["nombre"], "mm": mm, "lado": c.get("lado", "muro"),
                      "lambda": lam, "r": None if r is None else round(r, 3), "color": m.get("color"),
                      "trama": m.get("trama"), "nuevo": bool(c.get("nuevo"))})
    return fuera, r_total, fuentes


def _u(cat: dict[str, Any], r_capas: float | None, elemento: str) -> float | None:
    rs = cat["resistencias_superficiales"].get(elemento)
    if r_capas is None or not rs or not _fuente_ok(cat, rs.get("fuente")):
        return None
    return 1 / (rs["rsi"] + r_capas + rs["rse"])


def _termica_muro(cat: dict[str, Any], op: dict[str, Any], p: Proyecto) -> dict[str, Any] | None:
    """Muro perimetral con canto de losa: U del paño, U de la franja del canto y su promedio por área.

    La franja del canto de losa mide lo que el espesor de la losa, por cada piso. Con la aislación por dentro, la
    losa la interrumpe: en la franja queda solo el hormigón (más lo que la opción ponga por fuera). El promedio por
    área es una simplificación (flujo en paralelo), no un cálculo de puente térmico."""
    capas, _, fuentes = _capas(cat, op["capas"], p)
    _, r, _ = _capas(cat, [c for c in op["capas"] if c.get("lado") != "canto"], p)  # la banda va solo en el canto
    u_pano = _u(cat, r, "muro")
    h, e_losa = _param(p, "h_piso"), _param(p, "e_losa")
    franja = [c for c in op["capas"] if c.get("lado") != "interior"]  # la losa corta lo que va por dentro
    _, r_f, _ = _capas(cat, franja, p)
    u_franja = _u(cat, r_f, "muro")
    if u_pano is None or u_franja is None or not h or not e_losa:
        return None
    parte = e_losa / h
    u_medio = u_pano * (1 - parte) + u_franja * parte
    return {"capas": capas, "u_pano": round(u_pano, 2), "u_canto": round(u_franja, 2), "u_medio": round(u_medio, 2),
            "parte_canto_pct": round(parte * 100, 1), "fuentes": fuentes,
            "perdida_por_canto_pct": round(u_franja * parte / u_medio * 100)}


def _termica_simple(cat: dict[str, Any], op: dict[str, Any], p: Proyecto, elemento: str) -> dict[str, Any] | None:
    capas, r, fuentes = _capas(cat, op["capas"], p)
    u = _u(cat, r, elemento)
    return None if u is None else {"capas": capas, "u_medio": round(u, 2), "fuentes": fuentes}


def _termica(cat: dict[str, Any], det: dict[str, Any], op: dict[str, Any], p: Proyecto) -> dict[str, Any] | None:
    if op.get("u_declarado") is not None:   # una ventana: su U no sale de capas, viene de una ficha o listado
        if not _fuente_ok(cat, op.get("u_fuente")):
            return None
        return {"capas": [], "u_medio": float(op["u_declarado"]), "fuentes": [op["u_fuente"]], "declarado": True}
    if not op.get("capas"):
        return None
    if det["calculo"] == "muro_canto":
        return _termica_muro(cat, op, p)
    if det["calculo"] in ("techo", "muro"):
        return _termica_simple(cat, op, p, det["calculo"])
    if det["calculo"] == "r_aislante":
        # La resistencia del aislante solo (R100 = R × 100, como se rotula según NCh2251): es la vía de cumplimiento
        # de la Tabla 2 del art. 4.1.10. No se calcula U: las resistencias superficiales de techo no tienen fuente aquí.
        capas, _, fuentes = _capas(cat, op["capas"], p)
        r = sum(c["r"] for c in capas if c.get("trama") == "aislacion" and c["r"] is not None)
        return {"capas": capas, "r100": round(r * 100), "fuentes": fuentes}
    return None


# --------------------------------------------------------------------------- carbono incorporado

def _carbono(cat: dict[str, Any], op: dict[str, Any], cantidad: float | None) -> dict[str, Any] | None:
    """kg de CO2e por unidad de la partida (m³ de hormigón), si la opción lo declara con fuente."""
    c = op.get("carbono")
    if not c or not _fuente_ok(cat, c.get("fuente")):
        return None
    r = {"kg_por_unidad": c["kg_por_unidad"], "unidad": c["unidad"], "fuente": c["fuente"], "nota": c.get("nota")}
    if cantidad is not None:
        r["total_t"] = round(c["kg_por_unidad"] * cantidad / 1000, 1)
    return r


# --------------------------------------------------------------------------- el detalle y sus alternativas

def _costo(cat: dict[str, Any], op: dict[str, Any], base: dict[str, Any] | None, cantidad: float | None) -> dict[str, Any]:
    """Lo que cuesta: la partida del presupuesto que cambia y, solo si hay un precio público con fuente, la cifra.
    `orden` es el criterio del equipo (menor, igual, bajo, medio, alto), no un precio: se rotula así."""
    c = op.get("costo") or {}
    r: dict[str, Any] = {"orden": c.get("orden"), "orden_txt": ORDEN_COSTO_TXT.get(c.get("orden")),
                         "orden_es": "criterio del equipo, no un precio", "texto": c.get("texto")}
    ref = c.get("referencia")
    if ref and _fuente_ok(cat, ref.get("fuente")):   # un precio público de referencia, citado tal cual
        f = cat["fuentes"][ref["fuente"]]
        r["referencia"] = {"texto": ref["texto"], "fuente": {"id": ref["fuente"], "titulo": f["titulo"], "url": f["url"]}}
    if c.get("uf_por_unidad") is not None and _fuente_ok(cat, c.get("fuente")):
        r.update(uf_por_unidad=c["uf_por_unidad"], unidad=c.get("unidad"), fuente=c["fuente"], nota=c.get("nota"))
        if cantidad is not None:
            r["total_uf"] = round(c["uf_por_unidad"] * cantidad, 1)
            if base is not None and c.get("reemplaza_partida", True):
                r["diferencia_uf"] = round(r["total_uf"] - base["total_uf"], 1)
    return r


def _opcion(cat: dict[str, Any], det: dict[str, Any], op: dict[str, Any], p: Proyecto, *, actual: bool,
            base: dict[str, Any] | None, cantidad: float | None) -> dict[str, Any]:
    fuentes = [f for f in op.get("fuentes", []) if _fuente_ok(cat, f)]
    termica = _termica(cat, det, op, p)
    carbono = _carbono(cat, op, cantidad)
    for extra in (termica or {}).get("fuentes", []) + ([carbono["fuente"]] if carbono else []):
        if extra not in fuentes:
            fuentes.append(extra)
    r: dict[str, Any] = {
        "id": op["id"], "letra": op.get("letra"), "nombre": op["nombre"], "titulo": op.get("titulo"),
        "actual": actual, "descripcion": op["descripcion"], "enfoques": [] if actual else list(op.get("enfoques", [])),
        "gana": op.get("gana"), "gana_en": op.get("gana_en", []), "cuesta": op.get("cuesta"),
        "arrastra": op.get("arrastra", {}), "termica": termica, "carbono": carbono,
        "costo": _costo(cat, op, base, cantidad), "canto": op.get("canto"),
        "fuentes": [{"id": f, **{k: cat["fuentes"][f].get(k) for k in ("titulo", "organismo", "url", "anio", "cita")}}
                    for f in fuentes],
    }
    return r


def _mejora(actual: dict[str, Any], op: dict[str, Any]) -> dict[str, Any]:
    """Cuánto mejora respecto de lo actual, en lo que se pudo calcular con fuente."""
    m: dict[str, Any] = {}
    ta, to = actual.get("termica"), op.get("termica")
    if ta and to and (ta.get("u_medio") or 0) > 0 and to.get("u_medio") is not None:
        m["perdida_envolvente_pct"] = round((1 - to["u_medio"] / ta["u_medio"]) * 100)
    ca, co = actual.get("carbono"), op.get("carbono")
    if ca and co and ca["kg_por_unidad"] > 0:
        m["carbono_pct"] = round((1 - co["kg_por_unidad"] / ca["kg_por_unidad"]) * 100)
        if "total_t" in ca and "total_t" in co:
            m["carbono_t"] = round(ca["total_t"] - co["total_t"], 1)
    return m


def _puntaje_verde(op: dict[str, Any]) -> float:
    m = op.get("mejora", {})
    return max(m.get("perdida_envolvente_pct", 0), m.get("carbono_pct", 0))


def _optimas(alternativas: list[dict[str, Any]]) -> dict[str, str | None]:
    """La mejor de cada enfoque. Ecológica: la que más mejora (lo calculado con fuente). Económica: entre las que
    mejoran algo, la de menor orden de costo; a igual costo, la que más mejora."""
    verdes = [a for a in alternativas if "ecologica" in a["enfoques"]]
    baratas = [a for a in alternativas if "economica" in a["enfoques"]]
    eco = max(verdes, key=_puntaje_verde, default=None)
    uf = min(baratas, key=lambda a: (ORDEN_COSTO.get(a["costo"].get("orden"), 9), -_puntaje_verde(a)), default=None)
    return {"ecologica": eco["id"] if eco else None, "economica": uf["id"] if uf else None}


def _cumple(t: dict[str, Any] | None, ex: dict[str, Any]) -> bool | None:
    """¿La opción cumple la exigencia de su zona térmica? El U exigido es el del muro (sin el canto de losa, como en
    las fichas del Listado Oficial); en la cubierta, el R100 mínimo del aislante. None: no se pudo calcular."""
    if not t:
        return None
    if ex["tipo"] == "r100_min":
        return None if not t.get("r100") else t["r100"] >= ex["valor"]   # sin aislante rotulado: no se puede afirmar
    u = t.get("u_pano", t.get("u_medio"))
    return None if u is None else round(u, 2) <= ex["valor"]


def _aplica(det: dict[str, Any], p: Proyecto) -> bool:
    solo = det.get("solo_proyectos")
    return not solo or p.id in solo


def detalle_de(proyecto: Proyecto, det: dict[str, Any], cat: dict[str, Any]) -> dict[str, Any]:
    p = proyecto
    base = _partida(p, det.get("partida"))
    cantidad = base["cantidad"] if base else None
    actual = _opcion(cat, det, {**det["actual"], "id": "actual"}, p, actual=True, base=base, cantidad=cantidad)
    alternativas, descartadas = [], []
    for op in det["alternativas"]:
        if not op.get("fuentes") or not all(_fuente_ok(cat, f) for f in op["fuentes"]):
            descartadas.append({"id": op["id"], "nombre": op["nombre"],
                                "motivo": "Sin fuente pública verificada: no se muestra."})
            continue
        o = _opcion(cat, det, op, p, actual=False, base=base, cantidad=cantidad)
        o["mejora"] = _mejora(actual, o)
        alternativas.append(o)
    optimas = _optimas(alternativas)
    for a in alternativas:
        a["optima_de"] = [e for e in ENFOQUES if optimas[e] == a["id"]]
    exigencia = None
    z = (cat.get("zonas") or {}).get(p.id)
    if z and det.get("exigencia") and z.get(det["exigencia"]) is not None and _fuente_ok(cat, z.get("fuente")):
        f = cat["fuentes"][z["fuente"]]
        tipo = "r100_min" if det["exigencia"].startswith("r100") else "u_max"
        exigencia = {"zona": z["zona"], "tipo": tipo, "valor": z[det["exigencia"]],
                     "u_max": z[det["exigencia"]] if tipo == "u_max" else None,
                     "fuente": {"id": z["fuente"], "titulo": f["titulo"], "url": f["url"]},
                     "vigencia": z.get("vigencia"), "nota": z.get("nota")}
        for o in [actual] + alternativas:
            o["cumple"] = _cumple(o.get("termica"), exigencia)
            if exigencia["fuente"]["id"] not in [x["id"] for x in o["fuentes"]]:
                o["fuentes"].append({"id": z["fuente"], **{k: f.get(k) for k in ("titulo", "organismo", "url", "anio", "cita")}})
    return {
        "id": det["id"], "codigo": det["codigo"], "nombre": det["nombre"], "donde": det["donde"],
        "por_que": det["por_que"], "calculo": det["calculo"], "dibujo": det.get("dibujo"),
        "en_el_proyecto": det["actual"].get("en_el_proyecto"), "partida": base, "exigencia": exigencia,
        "actual": actual, "alternativas": alternativas, "optimas": optimas, "descartadas": descartadas,
        "metodo": det.get("metodo"),
    }


def detalles_de(proyecto: Proyecto, raiz: str | Path | None = None) -> dict[str, Any]:
    """Todos los detalles del proyecto con sus alternativas, y el resumen de las mejores de cada enfoque."""
    cat = cargar_catalogo(raiz)
    _CAT_ZONAS.clear()
    _CAT_ZONAS.update(cat.get("zonas") or {})
    detalles = [detalle_de(proyecto, d, cat) for d in cat["detalles"] if _aplica(d, proyecto)]
    resumen = {e: [] for e in ENFOQUES}
    for d in detalles:
        for e in ENFOQUES:
            a = next((x for x in d["alternativas"] if x["id"] == d["optimas"][e]), None)
            if a is not None:
                resumen[e].append({"detalle": d["id"], "codigo": d["codigo"], "detalle_nombre": d["nombre"],
                                   "alternativa": a["id"], "letra": a["letra"], "nombre": a["nombre"],
                                   "gana": a["gana"], "cuesta": a["cuesta"], "mejora": a["mejora"],
                                   "costo_orden_txt": a["costo"].get("orden_txt"),
                                   "linea": linea_optima(d, a)})
    return {
        "proyecto": proyecto.ficha(), "ficticio": bool(proyecto.datos.get("ficticio")),
        "aviso": "El proyecto es ficticio (paquete «Documentación tipo» de la Hack CChC 2026). Las alternativas son "
                 "ilustrativas: orientan la decisión de quien firma el proyecto, no reemplazan su cálculo.",
        "regla": "Cady no decide: muestra el detalle actual y sus alternativas, cada una con lo que gana, lo que "
                 "cuesta y su fuente. Sin fuente, no se muestra.",
        "detalles": detalles, "optimas": resumen, "enfoques": ENFOQUE_TXT,
    }


def texto_exigencia(d: dict[str, Any], op: dict[str, Any]) -> tuple[str, str] | None:
    """(frase, «ok» | «mal» | «duda») de la opción frente a la exigencia de su zona térmica; None si no hay exigencia."""
    ex = d.get("exigencia")
    if not ex:
        return None
    t = op.get("termica") or {}
    if ex["tipo"] == "r100_min":
        limite = f"R100 del aislante ≥ {ex['valor']} en zona térmica {ex['zona']}"
        if not t.get("r100"):
            return (f"Sin aislación rotulada: no se puede verificar la exigencia ({limite}).", "duda")
        return (f"R100 del aislante {t['r100']}: {'cumple' if op.get('cumple') else 'no cumple'} ({limite}).", "ok" if op.get("cumple") else "mal")
    limite = f"U ≤ {ex['valor']:.2f} W/m²K en zona térmica {ex['zona']}".replace(".", ",")
    if op.get("cumple") is None:
        return None
    return (f"{'Cumple' if op['cumple'] else 'No cumple'} la exigencia del muro ({limite}).", "ok" if op["cumple"] else "mal")


def linea_optima(d: dict[str, Any], a: dict[str, Any]) -> str:
    """Una línea para la línea de comandos de AutoCAD y para el rótulo del dibujo."""
    m = a.get("mejora") or {}
    cifra = (f"{m['perdida_envolvente_pct']} % menos pérdida por la envolvente" if m.get("perdida_envolvente_pct")
             else f"{m['carbono_pct']} % menos carbono incorporado" if m.get("carbono_pct") else a.get("gana") or "")
    ex = d.get("exigencia")
    if ex and a.get("cumple") and d["actual"].get("cumple") is False:
        cifra += f"; pasa a cumplir la exigencia de la zona térmica {ex['zona']}"
    elif ex and a.get("cumple") and ex["tipo"] == "r100_min":
        cifra += f"; cumple la exigencia de la zona térmica {ex['zona']}"
    return f"{d['codigo']} {d['nombre']}: {a['letra']} · {a['nombre']} ({cifra}; {a['costo'].get('orden_txt') or 'costo sin estimar'})"


def detalles_del_proyecto(proyecto_id: str, raiz: str | Path | None = None) -> dict[str, Any]:
    return detalles_de(cargar_proyecto(proyecto_id, raiz), raiz)
