"""Ofertas contra el presupuesto del estudio: «¿cuánto se pasa cada uno de lo presupuestado?».

Solo código, sin modelo. El presupuesto es un precio unitario estimado (CLP) por código del
itemizado; sale de una de tres fuentes, en este orden de prioridad por partida:

1. `cargado`: lo que la persona subió con `PUT /licitaciones/{id}/presupuesto` (repositorio,
   tabla `estudio_presupuestos`). `reiniciar` lo borra.
2. `itemizado`: la columna «precio unitario estimado» / «P.U. presupuesto» del itemizado con
   que se creó la licitación (`POST /licitaciones`).
3. `demo_ficticio`: solo en las licitaciones demo, un presupuesto FICTICIO para que el caso se
   vea sin cargar nada (ver `ficticio_demo`).

Con eso se calcula: el total del presupuesto (Σ cantidad del estudio × P.U. estimado), por
oferente la diferencia del monto ofertado y del ajustado contra ese total ($ y %), por partida
la desviación de cada oferente, y `alertas_presupuesto`: partidas donde TODOS los oferentes que
la cotizaron quedan sobre el umbral. Eso apunta a un presupuesto bajo, no a un oferente caro.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from nextbrick_estudio.historicos import registros_de
from nextbrick_estudio.indice import globales, partidas
from nextbrick_estudio.modelos import Inmutable, Linea, RegistroPrecio, Resultado
from nextbrick_estudio.numeros import delta_pct, mediana

Json = dict[str, Any]

ORIGEN_CARGADO = "cargado"
ORIGEN_ITEMIZADO = "itemizado"
ORIGEN_DEMO = "demo_ficticio"
ORIGEN_MIXTO = "mixto"
MIN_OFERENTES_ALERTA = 2  # con un solo oferente no se puede decir que «todos» se pasan
NOTA_DEMO = ("Presupuesto FICTICIO de la demo: P.U. = mediana del histórico demo de la región "
             "(en UF, a la UF del día) × cantidad del estudio.")
NOTA_COBERTURA = ("El presupuesto cubre {n} de {total} partidas del itemizado: la diferencia "
                  "total compara montos que no cubren lo mismo.")
NOTA_RECARGOS = ("El presupuesto suma partidas (costo directo); el monto ofertado incluye los "
                 "recargos que declare el oferente (gastos generales, utilidades).")


class PartidaPresupuesto(Inmutable):
    codigo: str
    pu_clp: float
    origen: str
    ficticio: bool


Presupuesto = Mapping[str, PartidaPresupuesto]


# --- de dónde sale ---------------------------------------------------------------------------

def ficticio_demo(r: Resultado, historicos: Sequence[RegistroPrecio]) -> dict[str, PartidaPresupuesto]:
    """Regla del presupuesto FICTICIO de las demo (rotulado `ficticio`, como el resto de la demo):

    P.U. estimado = mediana de los precios del histórico DEMO (en UF) para ese código en la
    región de la licitación × el valor de la UF con que se procesó la licitación. El total de la
    partida es ese P.U. × la cantidad del estudio. Un código sin registros queda sin presupuesto
    (nunca cero). Es lo que un estudio haría a mano con su base de precios: deja ver la
    comparación sin cargar nada y no toca los datos de la demo."""
    uf = r.uf.valor_clp
    salida: dict[str, PartidaPresupuesto] = {}
    for linea in r.itemizado:
        if not linea.codigo or linea.codigo in salida:
            continue
        med = mediana(x.precio_uf for x in registros_de(historicos, linea.codigo,
                                                         r.licitacion.region))
        if med:
            salida = {**salida, linea.codigo: PartidaPresupuesto(
                codigo=linea.codigo, pu_clp=round(med * uf), origen=ORIGEN_DEMO, ficticio=True)}
    return salida


def de_mapa(pus: Mapping[str, float], origen: str) -> dict[str, PartidaPresupuesto]:
    return {c: PartidaPresupuesto(codigo=c, pu_clp=float(pu), origen=origen, ficticio=False)
            for c, pu in pus.items() if pu and pu > 0}


def pus_de_itemizado(lineas: Sequence[Linea], factor_clp: float) -> dict[str, float]:
    """P.U. estimado por código desde el itemizado leído: el P.U. de la columna o, si solo trae
    total, total / cantidad. Un código repetido queda con Σ total / Σ cantidad. `factor_clp` es
    1 si la columna venía en pesos o el valor de la UF si venía en UF."""
    sumas: dict[str, tuple[float, float]] = {}
    for l in lineas:
        cantidad = l.cruda.cantidad
        if not l.comparable or not cantidad:
            continue
        total = l.cruda.total if l.cruda.pu is None else l.cruda.pu * cantidad
        if not total or total <= 0:
            continue
        previo = sumas.get(l.codigo, (0.0, 0.0))
        sumas = {**sumas, l.codigo: (previo[0] + total, previo[1] + cantidad)}
    return {c: round(t / q * factor_clp, 2) for c, (t, q) in sumas.items() if q}


def combinar(base: Presupuesto, cargado: Presupuesto) -> dict[str, PartidaPresupuesto]:
    """Lo cargado manda partida por partida; lo demás queda como venía."""
    return {**base, **cargado}


# --- cálculo ---------------------------------------------------------------------------------

def vs(monto: float | None, total: float | None) -> Json | None:
    """Diferencia de un monto contra el presupuesto: positiva = sobre el presupuesto."""
    if monto is None or not total:
        return None
    return {"diferencia_clp": round(monto - total), "diferencia_pct": delta_pct(monto, total)}


def _cantidades(r: Resultado) -> dict[str, float]:
    cantidades: dict[str, float] = {}
    for l in r.itemizado:
        if l.codigo and l.cruda.cantidad is not None:
            cantidades = {**cantidades, l.codigo: cantidades.get(l.codigo, 0.0) + l.cruda.cantidad}
    return cantidades


def total(r: Resultado, ppto: Presupuesto) -> float | None:
    cantidades = _cantidades(r)
    con = [ppto[c].pu_clp * q for c, q in cantidades.items() if c in ppto]
    return round(sum(con)) if con else None


def origen(ppto: Presupuesto) -> str | None:
    origenes = {p.origen for p in ppto.values()}
    if not origenes:
        return None
    return origenes.pop() if len(origenes) == 1 else ORIGEN_MIXTO


def resumen(r: Resultado, ppto: Presupuesto) -> Json | None:
    """`presupuesto` de `GET /licitaciones/{id}`: {total, origen, ficticio}, o None sin datos."""
    t = total(r, ppto)
    if t is None:
        return None
    return {"total": t, "origen": origen(ppto), "ficticio": any(p.ficticio for p in ppto.values())}


def _oferta_en(cot: Any, codigo: str, cantidad: float, pu_est: float) -> Json:
    """Lo que cotizó un oferente en esa partida y su desviación contra el P.U. estimado."""
    base = {"oferente": cot.oferente, "oferente_corto": cot.recepcion.corto}
    p = partidas(cot).get(codigo)
    if p is not None:
        return {**base, "estado": "partida", "pu_clp": _n(p.pu), "total_clp": _n(p.total),
                "desviacion_pct": delta_pct(p.pu, pu_est) if p.pu else None}
    g = globales(cot).get(codigo)
    if g is not None:
        t = g.cruda.total
        return {**base, "estado": "global", "pu_clp": None, "total_clp": _n(t),
                "desviacion_pct": delta_pct(t, pu_est * cantidad) if t and cantidad else None}
    dudosa = any(l.codigo == codigo for l in cot.lineas)
    return {**base, "estado": "dudosa" if dudosa else "no_cotizo", "pu_clp": None,
            "total_clp": None, "desviacion_pct": None}


def _n(valor: float | None) -> float | int | None:
    if valor is None:
        return None
    return int(valor) if float(valor).is_integer() else round(valor, 2)


def _partida(r: Resultado, codigo: str, cantidad: float, unidad: str | None,
             p: PartidaPresupuesto | None, umbral: float) -> Json:
    fila: Json = {"codigo": codigo, "partida": r.nombres_partidas.get(codigo),
                  "unidad": unidad, "cantidad": _n(cantidad),
                  "pu_estimado_clp": _n(p.pu_clp) if p else None,
                  "total_estimado_clp": round(p.pu_clp * cantidad) if p else None,
                  "origen": p.origen if p else None, "ficticio": p.ficticio if p else False}
    if p is None:
        return {**fila, "oferentes": [], "todos_sobre_umbral": False}
    ofertas = [_oferta_en(c, codigo, cantidad, p.pu_clp) for c in r.cotizaciones]
    desv = [o["desviacion_pct"] for o in ofertas if o["desviacion_pct"] is not None]
    todos = len(desv) >= MIN_OFERENTES_ALERTA and all(d > umbral for d in desv)
    return {**fila, "oferentes": ofertas, "todos_sobre_umbral": todos}


def _alerta(fila: Json, umbral: float) -> Json:
    desv = [o["desviacion_pct"] for o in fila["oferentes"] if o["desviacion_pct"] is not None]
    minima = min(desv)
    return {"codigo": fila["codigo"], "partida": fila["partida"],
            "pu_estimado_clp": fila["pu_estimado_clp"], "n_oferentes": len(desv),
            "desviacion_min_pct": minima, "desviacion_mediana_pct": round(mediana(desv), 1),
            "umbral_pct": umbral,
            "mensaje": (f"Los {len(desv)} oferentes que cotizan {fila['codigo']} quedan sobre "
                        f"el presupuesto (el más cercano, +{minima}%): el P.U. estimado puede "
                        "estar bajo.")}


def detalle(r: Resultado, ppto: Presupuesto, ajustados: Mapping[str, float],
            umbral: float, cargado: Mapping[str, Any] | None = None) -> Json:
    """`GET /licitaciones/{id}/presupuesto`: total, por oferente y por partida, y alertas."""
    cantidades = _cantidades(r)
    unidades = {l.codigo: l.unidad for l in r.itemizado if l.codigo}
    filas = [_partida(r, c, q, unidades.get(c), ppto.get(c), umbral)
             for c, q in cantidades.items()]
    t = total(r, ppto)
    con = sum(1 for c in cantidades if c in ppto)
    notas = [NOTA_DEMO] if any(p.ficticio for p in ppto.values()) else []
    if t is not None and con < len(cantidades):
        notas = [*notas, NOTA_COBERTURA.format(n=con, total=len(cantidades))]
    if t is not None:
        notas = [*notas, NOTA_RECARGOS]
    return {
        "licitacion": r.licitacion.id, "total": t, "origen": origen(ppto),
        "ficticio": any(p.ficticio for p in ppto.values()), "umbral_alerta_pct": umbral,
        "partidas_con_presupuesto": con, "partidas_itemizado": len(cantidades),
        "cargado": dict(cargado) if cargado else None, "notas": notas,
        "oferentes": [{
            "oferente": c.oferente, "oferente_corto": c.recepcion.corto,
            "ofertado": _n(c.neto_ofertado), "ajustado": _n(ajustados.get(c.oferente)),
            "vs_presupuesto": vs(c.neto_ofertado, t),
            "vs_presupuesto_ajustado": vs(ajustados.get(c.oferente), t),
        } for c in r.cotizaciones],
        "partidas": filas,
        "alertas_presupuesto": [_alerta(f, umbral) for f in filas if f["todos_sobre_umbral"]],
    }


def vs_ranking(ofertado: float | None, ajustado: float | None, t: float | None) -> Json | None:
    """`vs_presupuesto` de cada oferente en `GET /ranking`."""
    a, b = vs(ofertado, t), vs(ajustado, t)
    if a is None:
        return None
    return {**a, "diferencia_ajustado_clp": b["diferencia_clp"] if b else None,
            "diferencia_ajustado_pct": b["diferencia_pct"] if b else None}
