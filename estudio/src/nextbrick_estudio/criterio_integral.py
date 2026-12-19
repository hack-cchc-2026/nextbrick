"""Criterio `condiciones` del preset `integral`: condiciones comerciales y presupuesto.

Solo código, sin modelo.

Dos ofertas con el mismo precio ajustado no valen lo mismo si una vence antes de adjudicar,
pide 30 % de anticipo o excluye partidas que el itemizado pide. Aquí cada oferente recibe:

- `condiciones_comerciales` (indicador, 0 a 1): 1 − Σ penalizaciones de sus condiciones leídas
  (`condiciones_hallazgos`) más retención y garantía bajo el mínimo. None si no se leyeron.
- `desvio_presupuesto` (indicador, 0 a 1): baja cuando el precio ajustado queda muy bajo el
  presupuesto (riesgo de baja temeraria). None sin presupuesto.
- `alertas_comerciales`: [{tipo, texto, impacto, puntos}] para explicar el ranking en CUALQUIER
  preset; `puntos` es lo que resta al indicador (0 a 100) cuando el preset lo pondera.

Lo que resta del indicador no es lo que baja el puntaje total: el preset `integral` también
reparte distinto los pesos de los otros criterios, así que una oferta puede perder puntos por
sus condiciones y quedar con el mismo total que en `equilibrado`. `servicio.ranking` informa
`puntos_condiciones`: cuánto más tendría el total con las condiciones sin reparos.

Pesos y umbrales en `config.json` (`criterio_integral`, ver su `nota`). Los hallazgos que la
persona descartó no pesan ni aparecen. No toca el precio ajustado.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from typing import Any

from nextbrick_estudio import presupuesto as presupuestos
from nextbrick_estudio import textos
from nextbrick_estudio.condiciones_hallazgos import alertas_condiciones, vence_el
from nextbrick_estudio.config import Config, ConfigIntegral
from nextbrick_estudio.indice import cotizo, de_los_otros
from nextbrick_estudio.modelos import Alerta, Cotizacion, Inmutable, Resultado, TipoAlerta
from nextbrick_estudio.numeros import mediana

Json = dict[str, Any]
INDICADOR_CONDICIONES = "condiciones_comerciales"
INDICADOR_PRESUPUESTO = "desvio_presupuesto"


class Evaluacion(Inmutable):
    indicadores: dict[str, float | None]
    alertas: tuple[dict[str, Any], ...] = ()


def _cl(valor: float) -> str:
    return f"{round(valor):,}".replace(",", ".")


def _g(valor: float) -> str:
    """Número corto con coma decimal: 17.3 → '17,3'."""
    return f"{valor:g}".replace(".", ",")


def _impacto(penalizacion: float, cfg: ConfigIntegral) -> str:
    if penalizacion >= cfg.impacto_alto:
        return "alto"
    return "medio" if penalizacion >= cfg.impacto_medio else "bajo"


def _alerta(tipo: str, texto: str, penalizacion: float, cfg: ConfigIntegral) -> Json:
    return {"tipo": tipo, "texto": texto, "impacto": _impacto(penalizacion, cfg),
            "puntos": round(100 * penalizacion), "_pen": penalizacion}


def _pu_referencia(r: Resultado, cot: Cotizacion, codigo: str,
                   ppto: presupuestos.Presupuesto) -> tuple[float | None, str]:
    if codigo in ppto:
        return ppto[codigo].pu_clp, "el precio unitario del presupuesto"
    otros = mediana(p.pu for _, p in de_los_otros(r.cotizaciones, cot.oferente, codigo) if p.pu)
    return (otros, "el precio unitario mediano de los otros oferentes") if otros else (None, "")


def _exclusion(a: Alerta, r: Resultado, cot: Cotizacion, ajustado: float,
               ppto: presupuestos.Presupuesto, cfg: ConfigIntegral) -> Json:
    nombre = r.nombres_partidas.get(a.codigo) or f"la partida {a.codigo}"
    base = f"Excluye {textos.a_media_frase(nombre)}, que el itemizado pide"
    if not cotizo(cot, a.codigo):
        return _alerta("exclusion", f"{base}; no la cotizó y ya está sumada en su precio "
                                    "ajustado", 0.0, cfg)
    pu, fuente = _pu_referencia(r, cot, a.codigo, ppto)
    if pu is None or not a.referencia or ajustado <= 0:
        return _alerta("exclusion", f"{base}; no se pudo valorizar", cfg.exclusion_sin_valor, cfg)
    monto = pu * a.referencia
    pen = max(cfg.exclusion_minima, cfg.exclusion_factor * monto / ajustado)
    return _alerta("exclusion", f"{base}: habría que contratarla aparte por unos $ {_cl(monto)}, "
                                f"según {fuente} y la cantidad del estudio", pen, cfg)


def _texto_validez(a: Alerta, r: Resultado, cot: Cotizacion) -> str:
    vence = vence_el(cot)
    adjudicacion = r.licitacion.adjudicacion_probable
    if vence is not None and adjudicacion and vence.isoformat() < adjudicacion[:10]:
        return (f"Su oferta vence el {textos.fecha(vence)}, antes de la adjudicación probable "
                f"del {textos.fecha(adjudicacion[:10])}")
    return (f"Su oferta dura {textos.plural(a.valor or 0, 'día')}, menos que el mínimo de "
            f"{textos.plural(a.referencia or 0, 'día')}")


def _de_hallazgo(a: Alerta, r: Resultado, cot: Cotizacion, ajustado: float,
                 ppto: presupuestos.Presupuesto, cfg: ConfigIntegral) -> Json:
    if a.tipo == TipoAlerta.EXCLUSION:
        return _exclusion(a, r, cot, ajustado, ppto, cfg)
    if a.tipo == TipoAlerta.VALIDEZ_CORTA:
        return _alerta("validez_corta", _texto_validez(a, r, cot), cfg.validez_corta, cfg)
    if a.tipo == TipoAlerta.ANTICIPO_ALTO:
        return _alerta("anticipo_alto", f"Pide {_g(a.valor)} % de anticipo, sobre el "
                                        f"máximo de {_g(a.referencia)} %", cfg.anticipo_alto, cfg)
    exceso = a.delta_pct or 0.0
    pen = min(cfg.plazo_tope, cfg.plazo_por_pct * exceso)
    return _alerta("plazo_mayor", f"Pide {_g(a.valor)} días de plazo, {_g(exceso)} % más que los "
                                  f"{_g(a.referencia)} del estudio", pen, cfg)


def _bajo_minimo(cot: Cotizacion, cfg: ConfigIntegral) -> list[Json]:
    cond = cot.condiciones
    salida = []
    for campo, minimo, pen, que in (
            ("retencion_pct", cfg.retencion_minima_pct, cfg.retencion_baja, "retención"),
            ("garantia_pct", cfg.garantia_minima_pct, cfg.garantia_baja, "boleta de garantía")):
        dato = getattr(cond, campo) if cond else None
        if dato is not None and float(dato.valor) < minimo:
            tipo = campo.replace("_pct", "_baja")
            salida.append(_alerta(tipo, f"Ofrece {_g(float(dato.valor))} % de {que}, bajo el "
                                        f"mínimo de {_g(minimo)} %", pen, cfg))
    return salida


def _presupuesto(ajustado: float, total: float | None, cfg: ConfigIntegral
                 ) -> tuple[float | None, list[Json]]:
    vs = presupuestos.vs(ajustado, total)
    if vs is None or vs["diferencia_pct"] is None:
        return None, []
    pct = vs["diferencia_pct"]
    if pct < -cfg.baja_temeraria_pct:
        pen = min(1.0, cfg.baja_temeraria_por_pct * (-pct - cfg.baja_temeraria_pct))
        return 1 - pen, [_alerta("baja_temeraria", f"Precio ajustado {_g(-pct)} % bajo el "
                                 "presupuesto: riesgo de baja temeraria", pen, cfg)]
    if pct > cfg.sobre_presupuesto_pct:
        return 1.0, [_alerta("sobre_presupuesto", f"Precio ajustado {_g(pct)} % sobre el "
                             "presupuesto", 0.0, cfg)]
    return 1.0, []


def sin_reparos(indicadores: Mapping[str, float | None]) -> dict[str, float | None]:
    """Los mismos indicadores con puntaje máximo: cómo quedaría la oferta sin reparos en sus
    condiciones ni en el presupuesto (los que no tienen dato siguen sin dato)."""
    return {k: (None if v is None else 1.0) for k, v in indicadores.items()}


def _sin_interna(alertas: list[Json]) -> tuple[Json, ...]:
    return tuple({k: v for k, v in a.items() if k != "_pen"} for a in alertas)


def evaluar(r: Resultado, ajustados: Mapping[str, float], ppto: presupuestos.Presupuesto,
            config: Config, descartadas: Collection[str] = ()) -> dict[str, Evaluacion]:
    """Indicadores del criterio `condiciones` y alertas comerciales, por oferente."""
    cfg = config.criterio_integral
    hallazgos = [a for a in alertas_condiciones(r, config.condiciones) if a.id not in descartadas]
    total = presupuestos.total(r, ppto)
    salida: dict[str, Evaluacion] = {}
    for cot in r.cotizaciones:
        ajustado = ajustados.get(cot.oferente, cot.neto_ofertado)
        de_cond = [_de_hallazgo(a, r, cot, ajustado, ppto, cfg)
                   for a in hallazgos if a.oferente == cot.oferente]
        de_cond = [*de_cond, *_bajo_minimo(cot, cfg)]
        puntaje_cond = (None if cot.condiciones is None
                        else round(max(0.0, 1 - sum(a["_pen"] for a in de_cond)), 4))
        puntaje_ppto, de_ppto = _presupuesto(ajustado, total, cfg)
        salida = {**salida, cot.oferente: Evaluacion(
            indicadores={INDICADOR_CONDICIONES: puntaje_cond,
                         INDICADOR_PRESUPUESTO: puntaje_ppto},
            alertas=_sin_interna([*de_cond, *de_ppto]))}
    return salida
