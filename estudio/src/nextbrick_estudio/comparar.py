"""Paso 04 · Compara contra las dos verdades. Solo código: ninguna alerta sin fuente.

Verdad 1, los demás oferentes: cantidad baja/alta, omisión y global sin desglose.
Verdad 2, lo ya pagado: precio fuera de rango contra la mediana histórica en UF.

La comparación vive detrás de `Comparador`: cualquier función con esa firma (por ejemplo
un adaptador sobre `detectar.py` de Gaba) se puede enchufar en `pipeline.procesar`.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from nextbrick_estudio import no_oferta
from nextbrick_estudio.config import Config
from nextbrick_estudio.historicos import fuente_de, registros_de
from nextbrick_estudio.indice import (
    cotizo, de_los_otros, globales, mediana_cantidad_otros, mediana_pu_otros, partidas,
)
from nextbrick_estudio.modelos import (
    Alerta, CantidadOferente, Cotizacion, Fuente, Linea, Origen, RegistroPrecio, TipoAlerta,
    ValorUF, origen_dato,
)
from nextbrick_estudio.numeros import delta_pct, mediana
from nextbrick_estudio.precio_oferentes import alertas_precio_oferentes
from nextbrick_estudio.uf import fuente_legible


class Comparador(Protocol):
    def __call__(self, cotizaciones: Sequence[Cotizacion], itemizado: Sequence[Linea],
                 historicos: Sequence[RegistroPrecio], uf: ValorUF,
                 config: Config) -> tuple[Alerta, ...]: ...


def _comparacion(cotizaciones: Sequence[Cotizacion], codigo: str,
                 omitio: str | None = None) -> tuple[CantidadOferente, ...]:
    """Cantidades de quienes cotizaron el código; `omitio` agrega al que no lo cotizó (0)."""
    return tuple(
        CantidadOferente(oferente=c.oferente, cantidad=partidas(c)[codigo].cantidad)
        if codigo in partidas(c) else CantidadOferente(oferente=c.oferente, cantidad=0.0, omitio=True)
        for c in cotizaciones if codigo in partidas(c) or c.oferente == omitio
    )


def _fuente_oferentes(n_otros: int) -> Fuente:
    return Fuente(texto=f"Cotizaciones de la licitación: mediana de los otros {n_otros} oferentes")


def alertas_cantidad(cotizaciones: Sequence[Cotizacion], config: Config) -> tuple[Alerta, ...]:
    alertas: list[Alerta] = []
    for cot in cotizaciones:
        for codigo, p in partidas(cot).items():
            otros = de_los_otros(cotizaciones, cot.oferente, codigo)
            if len(otros) + 1 < config.min_ofertas_para_comparar:
                continue
            ref = mediana(o.cantidad for _, o in otros)
            delta = delta_pct(p.cantidad, ref)
            if delta is None or abs(delta) <= config.umbral_cantidad_pct:
                continue
            ajuste = round((ref - p.cantidad) * (p.pu or 0.0))
            alertas.append(Alerta(
                paso="04", tipo=TipoAlerta.CANTIDAD_BAJA if delta < 0 else TipoAlerta.CANTIDAD_ALTA,
                codigo=codigo, oferente=cot.oferente, valor=p.cantidad, referencia=ref,
                delta_pct=delta, unidad=p.unidad, origen=p.origen,
                fuentes=(_fuente_oferentes(len(otros)),), pilar="productividad",
                comparacion=_comparacion(cotizaciones, codigo),
                ajuste_clp=ajuste, diferencia_clp=abs(ajuste),
            ))
    return tuple(alertas)


def _omision(cot: Cotizacion, item: Linea, cotizaciones: Sequence[Cotizacion],
             pilares: dict[str, str | None]) -> Alerta:
    ref = mediana_cantidad_otros(cotizaciones, cot.oferente, item.codigo) or item.cruda.cantidad
    pu = mediana_pu_otros(cotizaciones, cot.oferente, item.codigo)
    valorizado = round(ref * pu) if ref is not None and pu is not None else None
    marcador = next((l.cruda for l in cot.no_ofertadas if l.codigo == item.codigo), None)
    return Alerta(
        paso="04", tipo=TipoAlerta.OMISION, codigo=item.codigo, oferente=cot.oferente,
        valor=None, referencia=ref, delta_pct=None, unidad=item.unidad,
        origen=marcador.origen if marcador else Origen(archivo=cot.recepcion.archivo),
        fuentes=(*((Fuente(texto=no_oferta.texto_fuente(marcador)),) if marcador else ()),
                 Fuente(texto=f"Itemizado del estudio, fila {item.cruda.origen.fila}"),
                 _fuente_oferentes(len(de_los_otros(cotizaciones, cot.oferente, item.codigo)))),
        pilar=pilares.get(item.codigo),
        comparacion=_comparacion(cotizaciones, item.codigo, omitio=cot.oferente),
        ajuste_clp=valorizado or 0.0, diferencia_clp=valorizado,
    )


def alertas_omision(cotizaciones: Sequence[Cotizacion], itemizado: Sequence[Linea],
                    pilares: dict[str, str | None]) -> tuple[Alerta, ...]:
    return tuple(
        _omision(cot, item, cotizaciones, pilares)
        for cot in cotizaciones for item in itemizado
        if item.comparable and not cotizo(cot, item.codigo)
    )


def alertas_global(cotizaciones: Sequence[Cotizacion],
                   itemizado: Sequence[Linea]) -> tuple[Alerta, ...]:
    pide = {i.codigo: i for i in itemizado if i.comparable}
    return tuple(
        Alerta(
            paso="04", tipo=TipoAlerta.GLOBAL, codigo=codigo, oferente=cot.oferente,
            valor=linea.cruda.total, referencia=pide[codigo].cruda.cantidad, delta_pct=None,
            unidad=pide[codigo].unidad, origen=linea.cruda.origen,
            fuentes=(Fuente(texto=f"Itemizado del estudio, fila {pide[codigo].cruda.origen.fila}"),),
            pilar="productividad",
        )
        for cot in cotizaciones for codigo, linea in globales(cot).items()
        if codigo in pide and pide[codigo].unidad != "gl"
    )


def alertas_precio(cotizaciones: Sequence[Cotizacion], historicos: Sequence[RegistroPrecio],
                   uf: ValorUF, region: str, config: Config) -> tuple[Alerta, ...]:
    alertas: list[Alerta] = []
    for cot in cotizaciones:
        for codigo, p in partidas(cot).items():
            registros = registros_de(historicos, codigo, region)
            if p.pu is None or len(registros) < config.min_registros_historia:
                continue
            med_uf = mediana(r.precio_uf for r in registros)
            delta = delta_pct(p.pu / uf.valor_clp, med_uf)
            if delta is None or abs(delta) <= config.umbral_precio_pct:
                continue
            ref_clp = round(med_uf * uf.valor_clp)
            alertas.append(Alerta(
                paso="04", tipo=TipoAlerta.PRECIO, codigo=codigo, oferente=cot.oferente,
                valor=p.pu, referencia=ref_clp, delta_pct=delta, unidad=p.unidad, origen=p.origen,
                fuentes=(*(fuente_de(r) for r in registros), fuente_legible(uf)),
                pilar="productividad",
                pu_ofertado=p.pu, pu_historico_mediana=ref_clp,
                contratos_referencia=tuple(dict.fromkeys(r.obra for r in registros)),
                origen_dato=origen_dato(r.ficticio for r in registros),
            ))
    return tuple(alertas)


def comparador_por_region(region: str, pilares: dict[str, str | None]) -> Comparador:
    """El comparador de NextBrick para una región. Devuelve una función con la firma `Comparador`."""

    def comparar(cotizaciones: Sequence[Cotizacion], itemizado: Sequence[Linea],
                 historicos: Sequence[RegistroPrecio], uf: ValorUF,
                 config: Config) -> tuple[Alerta, ...]:
        return (
            *alertas_cantidad(cotizaciones, config),
            *alertas_omision(cotizaciones, itemizado, pilares),
            *alertas_global(cotizaciones, itemizado),
            *alertas_precio(cotizaciones, historicos, uf, region, config),
            *alertas_precio_oferentes(cotizaciones, historicos, region, config),
        )

    return comparar
