"""Paso 09: la misma VIT en varios lotes, con semáforo y orden según los pesos del mandante.
Y la búsqueda inversa: ¿en qué zonas cabe esta VIT? («¿a dónde más lo llevo?»).

Puntaje (explicable a propósito):
    puntaje = 100 × Σ (peso_pilar × indicador_pilar) / Σ peso_pilar
con un indicador entre 0 y 1 por pilar, calculado solo con datos del lote (ver INDICADORES).
Pilares sin indicador a nivel de lote no cuentan (se informan en `pilares_sin_indicador`).
El semáforo manda: primero los que caben, luego los que caben con complementos, luego los que caben
sujetos a confirmación (art. 6.2.9), luego los que tienen datos faltantes y al final los que no caben;
el puntaje ordena dentro de cada color.

`regimen`: "general" (plan regulador + OGUC), "art_6_2_9" (densificación predial) o "ambos": con
«ambos» cada lote se evalúa con los dos y la fila usa el mejor, con una frase que los compara.
"""

from __future__ import annotations

import math
from typing import Any, Callable

from .datos import Datos
from .formato import normalizar, num_es
from .modelos import APROBACION_DEPENDE_DEL_LOTE, Lote, Zona, veredicto
from .motor import Evaluacion, EvaluacionAmbos, evaluar, evaluar_objetos

ORDEN_VEREDICTO = {"cabe": 0, "cabe_con_complementos": 1, "cabe_sujeto_a_confirmacion": 2, "faltan_datos": 3, "no_cabe": 4}
SEMAFORO = {"cabe": "verde", "cabe_con_complementos": "amarillo", "cabe_sujeto_a_confirmacion": "azul",
            "faltan_datos": "gris", "no_cabe": "rojo"}
REGIMENES_COMPARAR = ("general", "art_6_2_9", "ambos")
PILARES = ("productividad", "cadena_de_valor", "seguridad", "trabajadores", "medio_ambiente")


def _estado(ev: Evaluacion, id: str) -> str | None:
    c = next((c for c in ev.verificacion.chequeos if c.id == id), None)
    return c.estado if c else None


def _fichas(ev: Evaluacion) -> list[dict[str, Any]]:
    """Fichas que el lote obliga (las opcionales «más verdes» no cuentan)."""
    return [f for f in ev.complementos["fichas"] if f.get("gatillo") != "opcional"]


def _ind_productividad(ev: Evaluacion, ctx: dict) -> tuple[float, str]:
    n = len(_fichas(ev))
    return max(0.0, 1 - n / 3), f"{n} ficha(s) de complemento: cada una es diseño, permiso y obra extra (1 − n/3)"


def _ind_cadena(ev: Evaluacion, ctx: dict) -> tuple[float, str]:
    costo = ev.complementos["costo_complementos_uf"]
    if not _fichas(ev):
        return 1.0, "la VIT se construye tal como fue aprobada: sin complementos"
    if costo is None:
        return 0.5, "costo de complementos sin precio histórico: valor neutro 0,5"
    mx = ctx["costo_max"]
    if not mx:
        return 1.0, f"costo de complementos {num_es(costo, 1)} UF"
    return 1 - costo / mx, f"costo {num_es(costo, 1)} UF frente al mayor de la comparación ({num_es(mx, 1)} UF): 1 − costo/máximo"


def _ind_seguridad(ev: Evaluacion, ctx: dict) -> tuple[float, str]:
    if _estado(ev, "zona_sismica") == "cumple" and _estado(ev, "suelo") == "cumple":
        return 1.0, "la fundación tipo sirve para el suelo y la zona sísmica"
    return 0.5, "la fundación requiere revisión o no hay datos de suelo / zona sísmica"


def _ind_trabajadores(ev: Evaluacion, ctx: dict) -> tuple[float, str]:
    p = ev.verificacion.lote.pendiente_pct
    if p is None:
        return 0.5, "pendiente del terreno sin dato: valor neutro 0,5"
    return 1 - min(abs(p), 30) / 30, f"pendiente del terreno {num_es(p, 1)} %: obra en pendiente es más difícil y riesgosa (1 − pendiente/30)"


def _ind_ambiente(ev: Evaluacion, ctx: dict) -> tuple[float, str]:
    t = 1.0 if _estado(ev, "zona_termica") == "cumple" else 0.5
    s = 1.0 if _estado(ev, "sanitario") == "cumple" else 0.5
    return (t + s) / 2, "promedio de: envolvente aprobada sirve para la zona térmica (1 o 0,5) y hay red sanitaria pública (1 o 0,5)"


INDICADORES: dict[str, Callable[[Evaluacion, dict], tuple[float, str]]] = {
    "productividad": _ind_productividad,
    "cadena_de_valor": _ind_cadena,
    "seguridad": _ind_seguridad,
    "trabajadores": _ind_trabajadores,
    "medio_ambiente": _ind_ambiente,
}
_ALIAS = {
    "productividad": ("productiv", "plazo"),
    "cadena_de_valor": ("cadena", "valor", "costo", "precio"),
    "seguridad": ("segur",),
    "trabajadores": ("trabaj", "persona", "laboral"),
    "medio_ambiente": ("ambient", "sustent", "verde", "carbono"),
}


def _pilar(clave: str) -> str | None:
    n = normalizar(clave).replace(" ", "_")
    if n in INDICADORES:
        return n
    for p, alias in _ALIAS.items():
        if any(a in n for a in alias):
            return p
    return None


def pesos_efectivos(datos: Datos, pesos: dict[str, float] | None) -> tuple[dict[str, float], list[str]]:
    """Pesos a usar: los dados, o los del handoff, o iguales. Se reescalan para sumar 100."""
    notas = []
    if pesos is None:
        h = datos.handoff()
        pesos = h.pesos_mandante if h and h.pesos_mandante else None
        if pesos is None:
            pesos = {p: 20.0 for p in PILARES}
            notas.append("Sin pesos del mandante: se usan pesos iguales (20 cada pilar).")
    total = sum(pesos.values())
    if total > 0 and abs(total - 100) > 1e-6:
        notas.append(f"Los pesos suman {num_es(total, 1)}, no 100: se reescalan a 100.")
        pesos = {k: v * 100 / total for k, v in pesos.items()}
    return dict(pesos), notas


def puntuar(evs: list[Evaluacion], pesos: dict[str, float]) -> list[dict[str, Any]]:
    costos = [e.complementos["costo_complementos_uf"] for e in evs if e.complementos["costo_complementos_uf"] is not None]
    ctx = {"costo_max": max(costos) if costos else None}
    out = []
    for ev in evs:
        det, num, den = {}, 0.0, 0.0
        for clave, w in pesos.items():
            p = _pilar(clave)
            if p is None:
                det[clave] = {"peso": w, "indicador": None, "aporte": None, "explicacion": "sin indicador a nivel de lote: no cuenta"}
                continue
            s, txt = INDICADORES[p](ev, ctx)
            det[clave] = {"peso": round(w, 2), "indicador": round(s, 3), "aporte": round(w * s, 2), "explicacion": txt}
            num += w * s
            den += w
        out.append({"puntaje": round(100 * num / den, 1) if den else None, "detalle_puntaje": det})
    return out


def _estados(ev: Evaluacion) -> dict[str, list[str]]:
    v = ev.verificacion
    todos = v.chequeos + v.condiciones

    def por(est: str) -> list[str]:
        return [c.id for c in todos if c.estado == est]

    return {
        "no_cumple": por("no_cumple"), "requiere_complemento": por("requiere_complemento"),
        "por_confirmar": por("por_confirmar"),
        "sin_dato": [c.id for c in v.chequeos if c.estado == "sin_dato" and c.grupo == "plan_regulador"],
        "fallas": [c.frase for c in todos if c.estado == "no_cumple"],
    }


def _fila(ev: Evaluacion) -> dict[str, Any]:
    v = ev.verificacion
    return {
        "lote": v.lote.id, "nombre": v.lote.nombre, "comuna": v.lote.comuna,
        "zona": v.zona.zona if v.zona else v.lote.zona, "ficticio": v.lote.ficticio,
        "regimen": ev.regimen, "veredicto": ev.veredicto, "semaforo": SEMAFORO[ev.veredicto], **_estados(ev),
        "titular": v.titular, "tambien": v.tambien,
        "fichas": [f["id"] for f in _fichas(ev)],
        "costo_complementos_uf": ev.complementos["costo_complementos_uf"],
        "retiros_m": ev.emplazamiento.retiros_m(),
    }


def _clave(f: dict[str, Any]) -> tuple:
    return (ORDEN_VEREDICTO[f["veredicto"]], -(f["puntaje"] or 0),
            math.inf if f["costo_complementos_uf"] is None else f["costo_complementos_uf"], f["lote"])


def _validar(regimen: str) -> None:
    if regimen not in REGIMENES_COMPARAR:
        raise ValueError(f"Régimen desconocido «{regimen}»: use uno de {', '.join(REGIMENES_COMPARAR)}.")


def comparar(
    datos: Datos, vit_id: str, lote_ids: list[str] | None = None, *, regimen: str = "general",
    pesos: dict[str, float] | None = None, modo_distanciamiento: str = "por_fachada",
) -> dict[str, Any]:
    """La VIT `vit_id` en cada lote de `lote_ids` (todos si es None), ordenados por semáforo y puntaje.

    `regimen="ambos"`: cada fila trae `regimenes` = {general, art_6_2_9} y `comparacion` (una frase);
    su veredicto, semáforo y puntaje de primer nivel son los del régimen más favorable (`mejor_regimen`).
    """
    _validar(regimen)
    ids = lote_ids or sorted(datos.lotes())
    pesos_u, notas = pesos_efectivos(datos, pesos)
    regs = ("general", "art_6_2_9") if regimen == "ambos" else (regimen,)
    evs = {i: evaluar(datos, vit_id, i, regimen=regimen, modo_distanciamiento=modo_distanciamiento) for i in ids}
    por_reg: dict[str, dict[str, dict[str, Any]]] = {}
    for r in regs:
        lista = [getattr(evs[i], r) if regimen == "ambos" else evs[i] for i in ids]
        por_reg[r] = {i: dict(_fila(ev), **p) for i, ev, p in zip(ids, lista, puntuar(lista, pesos_u))}
    if regimen == "ambos":
        filas = []
        for i in ids:
            g, a = por_reg["general"][i], por_reg["art_6_2_9"][i]
            mejor = min((g, a), key=_clave)
            filas.append({**mejor, "mejor_regimen": mejor["regimen"], "regimen": "ambos",
                          "veredictos": evs[i].veredictos, "comparacion": evs[i].comparacion,
                          "regimenes": {"general": g, "art_6_2_9": a}})
    else:
        filas = list(por_reg[regimen].values())
    filas.sort(key=_clave)
    for i, f in enumerate(filas, 1):
        f["posicion"] = i
    return {
        "vit": vit_id, "regimen": regimen, "pesos": {k: round(v, 2) for k, v in pesos_u.items()},
        "formula": "puntaje = 100 × Σ(peso × indicador) / Σ peso; el semáforo ordena primero y el puntaje dentro de cada color",
        "pilares_sin_indicador": [k for k in pesos_u if _pilar(k) is None], "notas": notas, "filas": filas,
    }


def tabla(res: dict[str, Any]) -> str:
    """Tabla de texto para la terminal."""
    ambos = res.get("regimen") == "ambos"
    cab = (f"{'#':>2}  {'lote':<20} {'semáforo':<9} {'puntaje':>7} {'complem. UF':>11}  "
           + ("general / art. 6.2.9" if ambos else "fallas / complementos / por confirmar"))
    lineas = [f"VIT {res['vit']} · régimen {res.get('regimen', 'general')} · pesos {res['pesos']}", cab, "-" * len(cab)]
    for f in res["filas"]:
        costo = "—" if f["costo_complementos_uf"] is None else num_es(f["costo_complementos_uf"], 1)
        if ambos:
            detalle = f"{f['veredictos']['general']} / {f['veredictos']['art_6_2_9']}"
        else:
            detalle = (", ".join(f["no_cumple"]) or ", ".join(f["fichas"])
                       or ("por confirmar: " + ", ".join(f["por_confirmar"]) if f["por_confirmar"] else "")
                       or ("sin dato: " + ", ".join(f["sin_dato"]) if f["sin_dato"] else ""))
        lineas.append(f"{f['posicion']:>2}  {f['lote']:<20} {f['semaforo']:<9} {num_es(f['puntaje'], 1):>7} {costo:>11}  {detalle}")
        if ambos:
            lineas.append(f"    {f['comparacion']}")
        elif f.get("titular") and f["veredicto"] == "cabe_sujeto_a_confirmacion" and (
                f["tambien"]["complementos"] or f["tambien"]["faltan_datos"]):
            lineas.append(f"    {f['titular']}")  # bajo el 6.2.9 el «por confirmar» tapa complementos y datos
    for n in res["notas"]:
        lineas.append(f"nota: {n}")
    return "\n".join(lineas)


# --------------------------------------------------------------------------- búsqueda inversa


def lote_sintetico(zona: Zona, frente_m: float, fondo_m: float, ancho_calle_m: float | None) -> Lote:
    return Lote(
        id=f"sintetico-{normalizar(zona.comuna).replace(' ', '-')}-{zona.zona}",
        nombre=f"Lote rectangular de {num_es(frente_m, 1)} × {num_es(fondo_m, 1)} m en {zona.zona}",
        poligono=[(0.0, 0.0), (frente_m, 0.0), (frente_m, fondo_m), (0.0, fondo_m)], frente_arista=0,
        comuna=zona.comuna, region_codigo=zona.region_codigo, zona=zona.zona, ancho_calle_m=ancho_calle_m,
        ficticio=True, nota_ficticio="Lote rectangular supuesto para la búsqueda inversa.",
    )


def medidas_lote(superficie_m2: float | None, frente_m: float | None, fondo_m: float | None) -> tuple[float, float]:
    if frente_m and fondo_m:
        return frente_m, fondo_m
    if not superficie_m2:
        raise ValueError("Indique superficie_m2, o frente_m y fondo_m.")
    if frente_m:
        return frente_m, superficie_m2 / frente_m
    if fondo_m:
        return superficie_m2 / fondo_m, fondo_m
    f = math.sqrt(superficie_m2 / 2)
    return f, superficie_m2 / f


def _fila_zona(ev: Evaluacion) -> dict[str, Any]:
    """Fila de la búsqueda por zonas. El lote es supuesto: los datos del sitio (zona térmica y sísmica, suelo,
    sanitario) no se conocen, así que no cambian el veredicto; quedan en `datos_del_sitio_pendientes`."""
    ch = ev.verificacion.chequeos
    pendientes = [c.id for c in ch if c.estado == "sin_dato" and c.id in APROBACION_DEPENDE_DEL_LOTE]
    ver = veredicto([c for c in ch if c.id not in pendientes], ev.verificacion.condiciones)
    return {
        "regimen": ev.regimen, "veredicto": ver, "semaforo": SEMAFORO[ver],
        "datos_del_sitio_pendientes": pendientes,
        "verificados": [c.id for c in ch if c.grupo == "plan_regulador" and c.estado in ("cumple", "no_cumple")],
        "cumple": [c.id for c in ch if c.estado == "cumple"], **_estados(ev),
        "fichas": [f["id"] for f in _fichas(ev)],
        "costo_complementos_uf": ev.complementos["costo_complementos_uf"],
    }


def buscar_zonas(
    datos: Datos, vit_id: str, *, regimen: str = "general", superficie_m2: float | None = None,
    frente_m: float | None = None, fondo_m: float | None = None, ancho_calle_m: float | None = None,
    incluir_no_cabe: bool = False, comuna: str | None = None,
) -> dict[str, Any]:
    """Zonas de `zonas/indice.json` donde la VIT cabría en un lote rectangular de ese tamaño.

    Tamaño: `frente_m` × `fondo_m`; o solo `superficie_m2` con proporción 1:2 (frente = √(sup/2)).
    Sin ancho de calle, la rasante del frente se mide desde la línea oficial (más exigente).
    Suelo y factibilidad sanitaria no se conocen: esos chequeos quedan sin dato (no cambian el veredicto).
    Con `regimen="ambos"` una zona aparece si cabe con alguno de los dos; la fila trae los dos veredictos.
    """
    _validar(regimen)
    vit = datos.vit(vit_id)
    frente_m, fondo_m = medidas_lote(superficie_m2, frente_m, fondo_m)
    zonas = [z for z in datos.zonas() if not comuna or normalizar(z.comuna) == normalizar(comuna)]
    filas = []
    for z in zonas:
        ev = evaluar_objetos(datos, vit, lote_sintetico(z, frente_m, fondo_m, ancho_calle_m), z, regimen=regimen)
        base = {"comuna": z.comuna, "region_codigo": z.region_codigo, "zona": z.zona, "nombre": z.nombre,
                "fuente": z.fuente.a_dict() if z.fuente else None}
        if isinstance(ev, EvaluacionAmbos):
            g, a = _fila_zona(ev.general), _fila_zona(ev.art_6_2_9)
            mejor = min((g, a), key=lambda f: ORDEN_VEREDICTO[f["veredicto"]])
            fila = {**base, **mejor, "mejor_regimen": mejor["regimen"], "regimen": "ambos",
                    "veredictos": ev.veredictos, "comparacion": ev.comparacion, "regimenes": {"general": g, "art_6_2_9": a}}
        else:
            fila = {**base, **_fila_zona(ev)}
        if fila["veredicto"] == "no_cabe" and not incluir_no_cabe:
            continue
        filas.append(fila)
    filas.sort(key=lambda f: (ORDEN_VEREDICTO[f["veredicto"]], len(f["sin_dato"]), f["comuna"] or "", f["zona"] or ""))
    return {
        "vit": vit_id, "regimen": regimen,
        "lote_supuesto": {"frente_m": round(frente_m, 2), "fondo_m": round(fondo_m, 2),
                          "superficie_m2": round(frente_m * fondo_m, 1), "ancho_calle_m": ancho_calle_m},
        "zonas_revisadas": len(zonas), "resultados": filas,
    }
