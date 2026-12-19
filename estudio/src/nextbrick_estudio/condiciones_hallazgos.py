"""Hallazgos y cuadro comparativo de las condiciones comerciales (solo código, sin modelo).

Cuatro hallazgos nuevos, con el mismo formato que los del paso 04 y con su celda o página:
- `exclusion`: el oferente excluye algo que el itemizado del estudio pide.
- `validez_corta`: la oferta vence antes de la adjudicación probable o dura menos de
  `condiciones.validez_minima_dias` (config).
- `anticipo_alto`: pide más anticipo que `condiciones.anticipo_maximo_pct` (config).
- `plazo_mayor`: pide más días que el plazo del estudio (`plazo_dias` de la licitación).

No tocan el precio ajustado ni el ranking (`ajuste_clp` = 0): son para que la persona decida o
consulte. Se suman a los hallazgos de la licitación en `Servicio.hallazgos`, no a `alertas`.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta
from typing import Any

from nextbrick_estudio.config import UmbralesCondiciones
from nextbrick_estudio.modelos import (
    Alerta, Condiciones, Cotizacion, Dato, Exclusion, Fuente, Nota, Resultado, TipoAlerta,
)
from nextbrick_estudio.numeros import delta_pct
from nextbrick_estudio.pipeline import id_alerta
from nextbrick_estudio.textos import fecha, plural, porcentaje

Json = dict[str, Any]
PASO = "04"
LEIDO_POR = {"codigo": "tal como lo escribe el oferente",
             "modelo": "según cómo interpretamos sus notas"}
NOTA = ("Condiciones leídas de las notas de cada cotización: los números (plazo, validez, "
        "porcentajes) se toman tal como los escribió el oferente; el modelo solo ayuda a "
        "entender las frases que no siguen un formato conocido. La validez en días se cuenta "
        "desde la recepción de la cotización.")


def _fecha(iso: str | None) -> date | None:
    try:
        return date.fromisoformat(iso[:10]) if iso else None
    except ValueError:
        return None


def vence_el(cot: Cotizacion) -> date | None:
    """Fecha en que vence la oferta: la que declara, o la recepción más los días de validez."""
    cond = cot.condiciones
    if cond is None:
        return None
    if cond.validez_hasta is not None:
        return _fecha(str(cond.validez_hasta.valor))
    recibida = _fecha(cot.recepcion.recibido_en)
    if cond.validez_dias is None or recibida is None:
        return None
    return recibida + timedelta(days=int(cond.validez_dias.valor))


def _alerta(cot: Cotizacion, tipo: TipoAlerta, dato: Dato | Exclusion, fuente: str,
            **campos: Any) -> Alerta:
    return Alerta(paso=PASO, tipo=tipo, oferente=cot.oferente, origen=dato.origen,
                  fuentes=(Fuente(texto=fuente),), texto_original=dato.texto,
                  **{"codigo": None, "valor": None, "referencia": None, "delta_pct": None,
                     "unidad": None, **campos})


def _exclusiones(cot: Cotizacion, itemizado: dict[str, Any]) -> list[Alerta]:
    alertas: dict[str, Alerta] = {}
    for ex in cot.condiciones.exclusiones if cot.condiciones else ():
        for codigo in (c for c in ex.codigos if c in itemizado and c not in alertas):
            item = itemizado[codigo]
            alertas = {**alertas, codigo: _alerta(
                cot, TipoAlerta.EXCLUSION, ex,
                f"Condiciones de la cotización: excluye «{ex.texto}», "
                f"{LEIDO_POR[ex.interpretado_por]}; el itemizado del estudio pide la partida",
                codigo=codigo, referencia=item.cruda.cantidad, unidad=item.unidad)}
    return list(alertas.values())


def _validez(cot: Cotizacion, adjudicacion: date | None, minimo: int) -> list[Alerta]:
    cond, vence = cot.condiciones, vence_el(cot)
    dato = cond.validez_hasta or cond.validez_dias if cond else None
    recibida = _fecha(cot.recepcion.recibido_en)
    if dato is None or vence is None or recibida is None:
        return []
    dias = (vence - recibida).days
    antes = adjudicacion is not None and vence < adjudicacion
    if not antes and dias >= minimo:
        return []
    motivo = (f"vence el {fecha(vence)}, antes de la adjudicación probable del "
              f"{fecha(adjudicacion)}"
              if antes else f"dura {plural(dias, 'día')}, menos que el mínimo de "
                            f"{plural(minimo, 'día')}")
    referencia = (adjudicacion - recibida).days if antes else minimo
    return [_alerta(cot, TipoAlerta.VALIDEZ_CORTA, dato,
                    f"Validez de la oferta: {motivo}. Los días se cuentan desde que llegó la "
                    "cotización",
                    valor=dias, referencia=referencia, unidad="días")]


def _anticipo(cot: Cotizacion, maximo: float) -> list[Alerta]:
    dato = cot.condiciones.anticipo_pct if cot.condiciones else None
    if dato is None or float(dato.valor) <= maximo:
        return []
    return [_alerta(cot, TipoAlerta.ANTICIPO_ALTO, dato,
                    f"Anticipo pedido sobre el máximo de {porcentaje(maximo)} que acepta la "
                    "empresa",
                    valor=float(dato.valor), referencia=maximo, unidad="%")]


def _plazo(cot: Cotizacion, plazo_estudio: int | None) -> list[Alerta]:
    dato = cot.condiciones.plazo_dias if cot.condiciones else None
    if dato is None or plazo_estudio is None or int(dato.valor) <= plazo_estudio:
        return []
    return [_alerta(cot, TipoAlerta.PLAZO_MAYOR, dato,
                    f"Plazo de ejecución mayor que los {plazo_estudio} días del estudio",
                    valor=int(dato.valor), referencia=plazo_estudio, unidad="días",
                    delta_pct=delta_pct(int(dato.valor), plazo_estudio))]


def alertas_condiciones(r: Resultado, umbrales: UmbralesCondiciones) -> tuple[Alerta, ...]:
    """Los hallazgos de condiciones de cada cotización, con id por contenido."""
    itemizado = {i.codigo: i for i in r.itemizado if i.codigo}
    adjudicacion = _fecha(r.licitacion.adjudicacion_probable)
    alertas = [a for cot in r.cotizaciones for a in (
        *_exclusiones(cot, itemizado),
        *_validez(cot, adjudicacion, umbrales.validez_minima_dias),
        *_anticipo(cot, umbrales.anticipo_maximo_pct),
        *_plazo(cot, r.licitacion.plazo_dias))]
    return tuple(a.model_copy(update={"id": id_alerta(a, r.licitacion.id)}) for a in alertas)


# --- cuadro comparativo ------------------------------------------------------------------

def _dato(d: Dato | None) -> Json | None:
    return None if d is None else {"valor": d.valor, "texto": d.texto,
                                   "fuente": d.origen.model_dump()}


def _nota(n: Nota) -> Json:
    return {"texto": n.texto, "fuente": n.origen.model_dump()}


def _exclusion(e: Exclusion, itemizado: set[str]) -> Json:
    return {"texto": e.texto, "codigos": list(e.codigos),
            "pide_el_itemizado": [c for c in e.codigos if c in itemizado],
            "interpretado_por": e.interpretado_por, "fuente": e.origen.model_dump()}


def _fila(cot: Cotizacion, itemizado: set[str], hallazgos: Sequence[Alerta]) -> Json:
    cond = cot.condiciones or Condiciones()
    vence = vence_el(cot)
    validez = cond.validez_hasta or cond.validez_dias
    return {
        "oferente": cot.oferente, "oferente_corto": cot.recepcion.corto,
        "leidas": cot.condiciones is not None,
        "plazo_dias": _dato(cond.plazo_dias),
        "validez": None if validez is None else {
            "dias": cond.validez_dias.valor if cond.validez_dias else None,
            "vence_el": vence.isoformat() if vence else None,
            "texto": validez.texto, "fuente": validez.origen.model_dump()},
        "forma_pago": _dato(cond.forma_pago), "anticipo_pct": _dato(cond.anticipo_pct),
        "retencion_pct": _dato(cond.retencion_pct), "garantia_pct": _dato(cond.garantia_pct),
        "reajuste": _dato(cond.reajuste), "iva_incluido": _dato(cond.iva_incluido),
        "exclusiones": [_exclusion(e, itemizado) for e in cond.exclusiones],
        "exclusiones_texto": [_nota(n) for n in cond.exclusiones_texto],
        "interpretado_por": cond.interpretado_por,
        "hallazgos": [{"id": a.id, "tipo": a.tipo.value} for a in hallazgos
                      if a.oferente == cot.oferente],
    }


def cuadro(r: Resultado, umbrales: UmbralesCondiciones) -> Json:
    """`GET /licitaciones/{id}/condiciones`: una fila por oferente, toda cifra con su fuente."""
    hallazgos = alertas_condiciones(r, umbrales)
    itemizado = {i.codigo for i in r.itemizado if i.codigo}
    return {
        "licitacion": r.licitacion.id,
        "plazo_estudio_dias": r.licitacion.plazo_dias,
        "adjudicacion_probable": r.licitacion.adjudicacion_probable,
        "umbrales": umbrales.model_dump(),
        "oferentes": [_fila(c, itemizado, hallazgos) for c in r.cotizaciones],
        "nota": NOTA,
    }
