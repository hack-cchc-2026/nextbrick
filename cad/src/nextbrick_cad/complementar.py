"""Fichas de complementación (fundación, paquete térmico, conexión sanitaria) y su costo.

Lee `complementos/alternativas.json` tal como viene (ver su bloque `convenciones`):

- Una ficha se abre cuando un chequeo queda `requiere_complemento` (o, en fundación, cuando la
  aprobación no informa el suelo: la revisión con el estudio de suelos es obligatoria).
- `aplica_si`: cada clave lista los valores con que la alternativa aplica; varias claves se
  combinan con Y. Si una clave es desconocida o el dato del lote es null, la alternativa se
  muestra con una nota «falta dato»: nunca se descarta ni se da por buena en silencio.
- `partidas_nb[].aplica_zonas` limita la partida a esas zonas térmicas.
- Las alternativas «más verdes» que aplican a cualquier lote (p. ej. hormigón con menos clínker,
  aguas grises) son mejoras opcionales: aparecen dentro de una ficha abierta, marcadas
  `opcional`, y no entran al costo. Con `incluir_verdes=True` se muestran también en las fichas
  que no se abrieron.

Costo = Σ partidas (cantidad × precio UF del traspaso de los pasos 01–06). El archivo de fichas
no trae precios. Si falta la cantidad, el precio, la historia es insuficiente o las unidades no
calzan, el costo queda en `null` y se dice por qué. Nunca se inventa un precio.
"""

from __future__ import annotations

import math

from typing import Any

from .formato import num_es
from .geometria import poligono
from .modelos import Handoff, Precio
from .verificar import Verificacion

UNIDADES = ("m", "m2", "m3", "un", "kg", "gl")

# Claves de `aplica_si` que el motor sabe leer y sus valores posibles (para reconocer las
# alternativas que aplican a cualquier lote).
DOMINIOS: dict[str, list[Any]] = {
    "zona_termica_lote": list("ABCDEFGHI"),
    "suelo_tipo_lote": list("ABCDEF"),
    "alcantarillado_red_lote": [True, False],
    "agua_potable_red_lote": [True, False],
    "pct_ventanas_vit_supera_maximo_zona": [True, False],
}
DESCRIPCION_DATO = {
    "zona_termica_lote": "la zona térmica del lote",
    "suelo_tipo_lote": "el tipo de suelo del lote",
    "alcantarillado_red_lote": "si el lote tiene alcantarillado de red",
    "agua_potable_red_lote": "si el lote tiene agua potable de red",
    "pct_ventanas_vit_supera_maximo_zona": "el porcentaje de ventanas de la VIT por orientación",
}

TITULOS = {"termico": "Paquete térmico", "fundacion": "Fundación", "sanitario": "Conexión sanitaria"}


# --------------------------------------------------------------------------- datos del lote y cantidades


def valores_lote(verif: Verificacion) -> dict[str, Any]:
    """Valor de cada clave de `aplica_si` para este lote (None = sin dato)."""
    lote = verif.lote
    zt = next((c.valor for c in verif.chequeos if c.id == "zona_termica"), None)
    return {
        "zona_termica_lote": zt,
        "suelo_tipo_lote": lote.suelo_tipo,
        "alcantarillado_red_lote": lote.sanitario.alcantarillado_red,
        "agua_potable_red_lote": lote.sanitario.agua_potable_red,
        "pct_ventanas_vit_supera_maximo_zona": None,  # la VIT no informa superficie de ventanas por orientación
    }


_POR_INGENIERIA = "la define el proyecto de ingeniería"
_SIN_VENTANAS = "la VIT no informa la superficie de ventanas"


# Cantidades que la VIT o el lote no informan: estimación de referencia, siempre marcada como supuesto.
PCT_VENTANAS_SUPUESTO = 0.15


def cantidades(verif: Verificacion) -> dict[str, tuple[float | None, str | None, str | None]]:
    """`cantidad_por` → (cantidad, nota si no se puede medir, supuesto si la cantidad es estimada).

    Lo que se mide de la VIT y el lote va sin supuesto. Lo que define el proyecto (ventanas,
    excavación, hormigón, pilotes…) se estima con una regla simple y explícita, para dar un orden de
    magnitud del costo: cada partida estimada lo dice (`cantidad_estimada`, `supuesto`).
    """
    vit, lote = verif.vit, verif.lote
    h = poligono(vit.huella)
    alt = vit.altura_total_m
    red = lote.sanitario.distancia_red_m
    area, per = h.area, h.length
    fachada = per * alt if alt is not None else None
    ventanas = fachada * PCT_VENTANAS_SUPUESTO if fachada is not None else None
    hormigon = area * 0.20
    u = vit.unidades or 1
    sup_v = f"ventanas = {int(PCT_VENTANAS_SUPUESTO * 100)} % de la fachada (supuesto: {_SIN_VENTANAS})"

    def est(q, supuesto, nota):
        return (q, nota, supuesto) if q is not None else (None, nota, None)

    return {
        "un_lote": (1.0, None, None),
        "m2_cubierta": (area, None, None),  # cubierta plana: la huella
        "m_perimetro_sobrecimiento": (per, None, None),
        "m2_fachada": ((fachada, None, None) if fachada is not None else (None, "la VIT no informa su altura", None)),
        "m_red": ((red, None, None) if red is not None else (None, "el lote no informa la distancia a la red", None)),
        "m2_fachada_opaca": est(fachada - ventanas if fachada is not None else None,
                                f"fachada opaca = fachada − {sup_v}", _SIN_VENTANAS),
        "m2_muro_exterior_interior": est(fachada - ventanas if fachada is not None else None,
                                         f"muro a aislar por dentro = fachada opaca; {sup_v}", _SIN_VENTANAS),
        "m2_ventana": est(ventanas, sup_v, _SIN_VENTANAS),
        "m3_excavacion": est(area * 0.5, "excavación = huella × 0,5 m (supuesto; la define el proyecto de ingeniería)", _POR_INGENIERIA),
        "m3_relleno": est(area * 0.4, "relleno = huella × 0,4 m (supuesto; lo define el proyecto de ingeniería)", _POR_INGENIERIA),
        "un_ensayo": est(float(max(2, math.ceil(area / 50))), "1 ensayo cada 50 m² de huella, mínimo 2 (supuesto)", _POR_INGENIERIA),
        "m3_hormigon": est(hormigon, "hormigón = huella × 0,20 m (losa de 20 cm, supuesto)", _POR_INGENIERIA),
        "kg_acero": est(hormigon * 60, "acero = 60 kg por m³ de hormigón (supuesto)", _POR_INGENIERIA),
        "m_pilote": est(math.ceil(area / 9) * 6.0, "un pilote de 6 m cada 9 m² de huella (supuesto)", _POR_INGENIERIA),
        "m_dren": est(12.0 * u, "12 m de dren por vivienda (supuesto)", _POR_INGENIERIA),
        "un_camara": est(float(max(2, math.ceil((red or 0) / 30) + 1)) if red is not None else None,
                         "1 cámara cada 30 m de red, más la de arranque (supuesto)", _POR_INGENIERIA),
        "m_red_interior": est(per, "red interior = perímetro de la huella (supuesto)", "la define el proyecto sanitario"),
    }


def buscar_precio(handoff: Handoff | None, codigo: str, region: str | None) -> tuple[Precio | None, bool]:
    """(precio para ese código y región, ¿existe el código en otra región?)."""
    if handoff is None:
        return None, False
    del_codigo = [p for p in handoff.precios if p.codigo_nb == codigo]
    en_region = [p for p in del_codigo if p.region == region]
    if not en_region:
        return None, bool(del_codigo)
    en_region.sort(key=lambda p: (p.fecha or "", p.n_registros or 0))
    return en_region[-1], True


def costear_partida(p: dict[str, Any], cant: dict[str, tuple[float | None, str | None]], handoff: Handoff | None,
                    region: str | None) -> dict[str, Any]:
    cod = str(p.get("codigo_nb") or "").strip()
    unidad = p.get("unidad")
    por = p.get("cantidad_por")
    out: dict[str, Any] = {"codigo_nb": cod, "unidad": unidad, "cantidad_por": por, "cantidad": None,
                           "uf_por_unidad": None, "costo_uf": None, "nota": None}
    if p.get("aplica_zonas"):
        out["aplica_zonas"] = p["aplica_zonas"]
    if unidad not in UNIDADES:
        out["nota"] = f"unidad «{unidad}» fuera del vocabulario ({', '.join(UNIDADES)})"
        return out
    if por not in cant:
        out["nota"] = f"el motor todavía no sabe medir «{por}»"
        return out
    q, nota, supuesto = (tuple(cant[por]) + (None,))[:3]
    if q is None:
        out["nota"] = f"falta la cantidad ({por}): {nota}"
        return out
    out["cantidad"] = round(q, 3)
    if supuesto:
        out["cantidad_estimada"] = True
        out["supuesto"] = supuesto
    precio, otro = buscar_precio(handoff, cod, region)
    if precio is None:
        out["nota"] = (f"sin precio histórico en la región {region} todavía" if otro else "sin precio histórico todavía")
        return out
    out["n_registros"] = precio.n_registros
    out["fuentes_precio"] = list(precio.fuentes)
    if precio.historia_insuficiente:
        out["nota"] = f"historia de precios insuficiente ({precio.n_registros or 0} registros)"
        return out
    if precio.uf_por_unidad is None:
        out["nota"] = "sin precio histórico todavía"
        return out
    if precio.unidad and precio.unidad != unidad:
        out["nota"] = f"el precio está por {precio.unidad} y la partida se mide en {unidad}"
        return out
    out["uf_por_unidad"] = precio.uf_por_unidad
    out["costo_uf"] = round(q * precio.uf_por_unidad, 2)
    if precio.ficticio or (handoff is not None and handoff.ficticio):
        out["precio_ficticio"] = True
    return out


# --------------------------------------------------------------------------- aplica_si


def evaluar_aplica(cond: Any, valores: dict[str, Any]) -> tuple[str, list[str]]:
    """(«aplica» | «no_aplica» | «falta_dato», notas). Las claves se combinan con Y."""
    if not cond:
        return "aplica", []
    if not isinstance(cond, dict):
        return "falta_dato", [f"condición «aplica_si» con forma desconocida: {cond!r}"]
    falta, no = [], []
    for k, aceptados in cond.items():
        aceptados = aceptados if isinstance(aceptados, list) else [aceptados]
        if k not in DOMINIOS:
            falta.append(f"falta dato: el motor no sabe revisar la condición «{k}»")
            continue
        v = valores.get(k)
        if v is None:
            falta.append(f"falta dato: {DESCRIPCION_DATO[k]}")
            continue
        if v not in aceptados:
            no.append(f"{DESCRIPCION_DATO[k]} es {_txt(v)} y esta alternativa es para {', '.join(_txt(a) for a in aceptados)}")
    if no:
        return "no_aplica", no + falta
    return ("falta_dato", falta) if falta else ("aplica", [])


def _txt(v: Any) -> str:
    return {True: "sí", False: "no"}.get(v, str(v)) if isinstance(v, bool) else str(v)


def es_opcional_verde(a: dict[str, Any]) -> bool:
    """Mejora «más verde» que aplica a cualquier lote: sus `aplica_si` cubren todo el dominio."""
    if not a.get("mas_verde"):
        return False
    cond = a.get("aplica_si") or {}
    for k, vals in cond.items():
        vals = vals if isinstance(vals, list) else [vals]
        if k not in DOMINIOS or not set(DOMINIOS[k]) <= set(vals):
            return False
    return True


# --------------------------------------------------------------------------- fichas


def _partidas(lista: list[dict[str, Any]], cant, handoff, region, zt) -> tuple[list[dict[str, Any]], list[str]]:
    """Partidas que corren para la zona térmica del lote, costeadas; y notas de las que no se sabe si corren."""
    out, notas = [], []
    for p in lista or []:
        zonas = p.get("aplica_zonas")
        if zonas:
            if zt is None:
                notas.append(f"falta dato: la zona térmica del lote, para saber si corre {p.get('codigo_nb')}")
                continue
            if zt not in zonas:
                continue
        out.append(costear_partida(p, cant, handoff, region))
    return out, notas


def _costo(partidas: list[dict[str, Any]], notas_extra: list[str]) -> tuple[float | None, float | None, str | None]:
    """(costo completo, costo parcial, nota)."""
    conocidos = [p["costo_uf"] for p in partidas if p["costo_uf"] is not None]
    notas = list(dict.fromkeys([p["nota"] for p in partidas if p["costo_uf"] is None and p["nota"]] + notas_extra))
    completo = len(conocidos) == len(partidas) and not notas_extra
    costo = round(sum(conocidos), 2) if completo else None
    parcial = round(sum(conocidos), 2) if conocidos and not completo else None
    if not partidas and not notas_extra:
        return 0.0, None, "no agrega partidas"
    return costo, parcial, ("; ".join(notas) if notas else None)


def _exigencias_termicas(f: dict[str, Any], zt: str | None) -> dict[str, Any] | None:
    """Las dos filas que importan de `exigencias_por_zona` (la de referencia de la VIT y la del lote) y qué cambia."""
    e = f.get("exigencias_por_zona")
    if not isinstance(e, dict):
        return None
    ref = (f.get("base") or {}).get("zona_referencia")
    zonas = e.get("zonas") or {}
    out = {k: e.get(k) for k in ("norma", "zonificacion", "unidades", "como_leer", "ventanas_columnas_u_max", "fuentes") if k in e}
    out["zona_referencia"] = ref
    out["zona_lote"] = zt
    out["filas"] = {z: zonas.get(z) for z in (ref, zt) if z and z in zonas}
    cambios = []
    if ref in zonas and zt in zonas:
        a, b = zonas[ref], zonas[zt]
        for k, va in a.items():
            vb = b.get(k)
            if k in ("ventanas_pct_max", "sin_exigencia") or va == vb:
                continue
            cambios.append({"exigencia": k, ref: va, zt: vb})
    out["cambios"] = cambios
    return out


def _alternativa(a: dict[str, Any], valores, cant, handoff, region, zt, uf_clp) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """(alternativa para mostrar, o descartada con motivo)."""
    fuente = a.get("fuente") or {}
    if not (isinstance(fuente, dict) and fuente.get("url")):
        return None, {"id": a.get("id"), "titulo": a.get("titulo"), "motivo": "sin fuente verificable: no se muestra"}
    estado, notas = evaluar_aplica(a.get("aplica_si"), valores)
    if estado == "no_aplica":
        return None, {"id": a.get("id"), "titulo": a.get("titulo"), "motivo": "no aplica a este lote: " + "; ".join(notas)}
    cuesta = a.get("cuesta") or {}
    partidas, notas_p = _partidas(cuesta.get("partidas_nb") or [], cant, handoff, region, zt)
    costo, parcial, nota = _costo(partidas, notas_p)
    alt = {
        "id": a.get("id"), "titulo": a.get("titulo"), "tipo": a.get("tipo"),
        "mas_verde": bool(a.get("mas_verde")), "mas_verde_eje": a.get("mas_verde_eje"),
        "opcional": es_opcional_verde(a), "aplica": estado, "notas_aplica": notas,
        "que_cambia": a.get("que_cambia"), "gana": a.get("gana"),
        "cuesta": {"texto": cuesta.get("texto"), "especialidades": cuesta.get("especialidades"),
                   "nota_cantidades": cuesta.get("nota_cantidades"), "partidas": partidas},
        "costo_uf": costo, "costo_parcial_uf": parcial,
        "costo_clp": round(costo * uf_clp) if costo is not None and uf_clp else None,
        "nota_costo": nota, "fuente": fuente, "fuentes_adicionales": a.get("fuentes_adicionales"),
    }
    for k in ("aplica_si_nota", "no_aplica_nota", "mas_verde_fuente"):
        if a.get(k):
            alt[k] = a[k]
    return alt, None


def _minimo(ficha: dict[str, Any]) -> tuple[float | None, list[str], str | None]:
    """Costo mínimo de la ficha: lo que agrega el lote + la alternativa más barata de cada grupo
    excluyente + las complementarias que aplican. Las opcionales no se suman."""
    total, elegidas, faltan, no_incluye_items = 0.0, [], [], []
    for it in ficha["lo_que_agrega_el_lote"]["items"]:
        if it["aplica"] != "aplica":
            if it["aplica"] == "falta_dato":
                no_incluye_items.append(f"no incluye «{it['id']}»: {'; '.join(it['notas_aplica'])}")
            continue
        if it["costo_uf"] is None:
            faltan.append(f"«{it['id']}»: {it['nota_costo']}")
        else:
            total += it["costo_uf"]
    alts = [a for a in ficha["alternativas"] if not a["opcional"]]
    grupos = [list(g) for g in ficha.get("alternativas_excluyentes") or []]
    en_grupo = {i for g in grupos for i in g}
    if not grupos:
        grupos = [[a["id"] for a in alts]]  # se elige al menos una (el ingeniero define cuál)
        en_grupo = {a["id"] for a in alts}
    for g in grupos:
        cand = [a for a in alts if a["id"] in g]
        if not cand:
            continue
        con = [a for a in cand if a["costo_uf"] is not None and a["aplica"] == "aplica"]
        if not con:
            faltan.append(f"ninguna de {', '.join(a['id'] for a in cand)} tiene costo completo")
            continue
        b = min(con, key=lambda a: a["costo_uf"])
        total += b["costo_uf"]
        elegidas.append(b["id"])
    no_incluye = list(no_incluye_items)
    for a in alts:
        if a["id"] in en_grupo:
            continue
        if a["aplica"] == "falta_dato":
            no_incluye.append(f"no incluye «{a['id']}»: {'; '.join(a['notas_aplica'])}")
        elif a["costo_uf"] is None:
            faltan.append(f"«{a['id']}»: {a['nota_costo']}")
        else:
            total += a["costo_uf"]
            elegidas.append(a["id"])
    if faltan:
        return None, elegidas, "Sin costo completo: " + "; ".join(faltan + no_incluye) + "."
    return round(total, 2), elegidas, ("Costo mínimo; " + "; ".join(no_incluye) + ".") if no_incluye else None


def _ficha(f: dict[str, Any] | None, fid: str, gatillo: str, motivos: list[str], verif: Verificacion,
           handoff: Handoff | None, uf_clp: float | None, solo_opcionales: bool = False) -> dict[str, Any]:
    valores = valores_lote(verif)
    cant = cantidades(verif)
    region = verif.lote.region_codigo
    zt = valores["zona_termica_lote"]
    f = f or {}
    ficha: dict[str, Any] = {
        "id": fid, "titulo": f.get("titulo") or TITULOS.get(fid, fid), "gatillo": gatillo, "motivo": motivos,
        "se_gatilla_si": f.get("se_gatilla_si"), "se_gatilla_si_regla": f.get("se_gatilla_si_regla"),
        "fuente_gatillo": f.get("fuente_gatillo"), "base": f.get("base"),
        "nota_alternativas": f.get("nota_alternativas"), "alternativas_excluyentes": f.get("alternativas_excluyentes") or [],
        "advertencias": f.get("advertencias") or [],
        "lo_que_agrega_el_lote": {"descripcion": (f.get("lo_que_agrega_el_lote") or {}).get("descripcion"), "items": []},
        "alternativas": [], "descartadas": [],
        "costo_minimo_uf": None, "combinacion_mas_barata": [], "nota_costo": None,
    }
    if not f:
        ficha["nota"] = "Todavía no hay alternativas cargadas para esta ficha."
    if fid == "termico" or "exigencias_por_zona" in f:
        ficha["exigencias_por_zona"] = _exigencias_termicas(f, zt)
    if not solo_opcionales:
        for it in (f.get("lo_que_agrega_el_lote") or {}).get("items") or []:
            estado, notas = evaluar_aplica(it.get("aplica_si"), valores)
            partidas, notas_p = _partidas(it.get("partidas_nb") or [], cant, handoff, region, zt)
            costo, parcial, nota = _costo(partidas, notas_p)
            ficha["lo_que_agrega_el_lote"]["items"].append({
                "id": it.get("id"), "texto": it.get("texto"), "aplica": estado, "notas_aplica": notas,
                "partidas": partidas, "costo_uf": costo, "costo_parcial_uf": parcial, "nota_costo": nota,
                "fuente": it.get("fuente"),
            })
    for a in f.get("alternativas") or []:
        if solo_opcionales and not es_opcional_verde(a):
            continue
        alt, desc = _alternativa(a, valores, cant, handoff, region, zt, uf_clp)
        if alt:
            ficha["alternativas"].append(alt)
        if desc:
            ficha["descartadas"].append(desc)
    if not solo_opcionales:
        ficha["costo_minimo_uf"], ficha["combinacion_mas_barata"], ficha["nota_costo"] = _minimo(ficha)
    return ficha


def gatillos(verif: Verificacion) -> dict[str, tuple[str, list[str]]]:
    """ficha → (gatillo, frases de los chequeos que la abren)."""
    out: dict[str, tuple[str, list[str]]] = {}
    for c in verif.chequeos:
        if c.ficha and c.estado == "requiere_complemento":
            g, frases = out.get(c.ficha, ("requiere_complemento", []))
            out[c.ficha] = ("requiere_complemento", frases + [c.frase])
        elif c.ficha and c.estado == "sin_dato" and c.ficha not in out:
            out[c.ficha] = ("revision_obligatoria", [c.frase])
    return out


def complementar(verif: Verificacion, fichas: list[dict[str, Any]], handoff: Handoff | None, *,
                 incluir_verdes: bool = False) -> dict[str, Any]:
    """Fichas abiertas por los chequeos, con las alternativas que aplican al lote y su costo."""
    por_id = {f.get("id"): f for f in fichas}
    uf_clp = (handoff.uf_del_dia or {}).get("valor_clp") if handoff else None
    salida = []
    abiertas = gatillos(verif)
    for fid, (gatillo, motivos) in abiertas.items():
        salida.append(_ficha(por_id.get(fid), fid, gatillo, motivos, verif, handoff, uf_clp))
    if incluir_verdes:
        for fid, f in por_id.items():
            if fid in abiertas:
                continue
            ficha = _ficha(f, fid, "opcional", ["Mejora opcional, más verde: la ficha no se abrió para este lote."],
                           verif, handoff, uf_clp, solo_opcionales=True)
            if ficha["alternativas"]:
                salida.append(ficha)
    cuentan = [f for f in salida if f["gatillo"] != "opcional"]
    if not cuentan:
        total: float | None = 0.0
    elif all(f["costo_minimo_uf"] is not None for f in cuentan):
        total = round(sum(f["costo_minimo_uf"] for f in cuentan), 2)
    else:
        total = None
    if total is None:
        faltan = [f["titulo"] for f in cuentan if f["costo_minimo_uf"] is None]
        nota = "Sin costo total: falta costo completo para " + ", ".join(faltan) + "."
    elif cuentan:
        nota = f"Suma de la combinación más barata de cada ficha: {num_es(total, 1)} UF."
    else:
        nota = None
    usadas = [p for f in salida for p in _todas_partidas(f) if p.get("costo_uf") is not None]
    ficticios = bool(handoff and handoff.ficticio) or any(p.get("precio_ficticio") for p in usadas)
    estimadas = sorted({p["cantidad_por"] for p in usadas if p.get("cantidad_estimada")})
    etiquetas = []
    if ficticios and usadas:
        etiquetas.append(ETIQUETA_FICTICIOS)
    if estimadas:
        etiquetas.append("incluye cantidades estimadas (" + ", ".join(estimadas) + ")")
    if nota and etiquetas:
        nota = f"{nota} {_mayus(' · '.join(etiquetas))}."
    return {
        "fichas": salida,
        "costo_complementos_uf": total,
        "costo_complementos_clp": round(total * uf_clp) if total is not None and uf_clp else None,
        "nota_costo": nota,
        "precios_ficticios": ficticios,
        "etiqueta_precios": ETIQUETA_FICTICIOS if ficticios else None,
        "cantidades_estimadas": estimadas,
        "fuente_precios": ({"origen": handoff.origen, "ruta": handoff.ruta,
                            "codigos_de_respaldo": list(handoff.codigos_de_respaldo)} if handoff else None),
    }


ETIQUETA_FICTICIOS = "precios de ejemplo (ficticios)"


def _mayus(s: str) -> str:
    return s[:1].upper() + s[1:]


def _todas_partidas(f: dict[str, Any]) -> list[dict[str, Any]]:
    out = [p for it in f["lo_que_agrega_el_lote"]["items"] for p in it["partidas"]]
    return out + [p for a in f["alternativas"] for p in a["cuesta"]["partidas"]]
