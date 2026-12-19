"""Aplica al `Resultado` las cifras que el oferente corrigió en su respuesta a una consulta.

La corrección cambia la línea de su cotización (cantidad y/o P.U., o agrega la partida que
había omitido), ajusta su neto ofertado y vuelve a correr los pasos 03–05 (`pipeline.armar`):
así el hallazgo, el precio ajustado y el ranking salen del valor corregido. El archivo original
no se toca: el valor anterior queda en el historial de la consulta y la línea conserva su origen.
Las alertas de esa partida y oferente citan la respuesta como fuente.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence

from nextbrick_estudio.modelos import (
    Alerta, Cotizacion, Fuente, Inmutable, Linea, LineaCruda, Metodo, Origen, Resultado,
    TipoLinea,
)
from nextbrick_estudio.pipeline import Recursos, armar

logger = logging.getLogger("nextbrick.estudio.correccion_oferente")

ARCHIVO_RESPUESTA = "respuesta del oferente"
POR_CODIGO = ("cantidad_baja", "cantidad_alta", "precio_fuera_de_rango")


class Correccion(Inmutable):
    """La última cifra corregida por el oferente para un hallazgo."""

    hallazgo_id: str
    tipo: str
    oferente: str
    codigo: str | None
    origen: Origen
    cantidad: float | None = None
    precio: float | None = None
    fuente: str  # «respuesta del oferente, AAAA-MM-DD»


def _con(linea: Linea, cantidad: float | None, precio: float | None,
         tipo: TipoLinea | None = None) -> Linea:
    """La línea con la cantidad y/o P.U. nuevos; el total se recalcula si hay ambos."""
    c = linea.cruda
    nueva_cant = cantidad if cantidad is not None else c.cantidad
    nuevo_pu = precio if precio is not None else c.pu
    if nuevo_pu is None and nueva_cant and c.total is not None:
        nuevo_pu = c.total / nueva_cant  # global que se desglosa: mismo monto, ahora por unidad
    total = nueva_cant * nuevo_pu if None not in (nueva_cant, nuevo_pu) else c.total
    cruda = c.model_copy(update={"cantidad": nueva_cant, "pu": nuevo_pu, "total": total,
                                 "tipo": tipo or c.tipo})
    return linea.model_copy(update={"cruda": cruda})


def _indices(cot: Cotizacion, corr: Correccion) -> list[int]:
    if corr.tipo in POR_CODIGO and corr.codigo:
        return [i for i, l in enumerate(cot.lineas) if l.codigo == corr.codigo
                and l.comparable and l.cruda.tipo == TipoLinea.PARTIDA]
    return [i for i, l in enumerate(cot.lineas) if l.cruda.origen == corr.origen]


def _nuevas_lineas(cot: Cotizacion, corr: Correccion,
                   itemizado: Sequence[Linea]) -> tuple[Linea, ...] | None:
    if corr.tipo == "omision":
        item = next((i for i in itemizado if i.codigo == corr.codigo), None)
        if item is None or corr.cantidad is None or corr.precio is None:
            return None
        cruda = LineaCruda(descripcion=item.cruda.descripcion, unidad=item.unidad,
                           cantidad=corr.cantidad, pu=corr.precio,
                           total=corr.cantidad * corr.precio, tipo=TipoLinea.PARTIDA,
                           origen=Origen(archivo=ARCHIVO_RESPUESTA))
        nueva = Linea(cruda=cruda, codigo=corr.codigo, unidad=item.unidad, confianza=1.0,
                      metodo=Metodo.PERSONA, dudosa=False)
        return (*cot.lineas, nueva)
    indices = _indices(cot, corr)
    if not indices:
        return None
    lineas = list(cot.lineas)
    if corr.tipo == "global_sin_desglose":
        lineas[indices[0]] = _con(lineas[indices[0]], corr.cantidad, corr.precio,
                                  TipoLinea.PARTIDA)
        return tuple(lineas)
    primera, *resto = indices
    otras = sum(lineas[i].cruda.cantidad or 0.0 for i in resto)
    cantidad = corr.cantidad - otras if corr.cantidad is not None else None  # total de la partida
    lineas[primera] = _con(lineas[primera], cantidad, corr.precio)
    if corr.precio is not None:
        for i in resto:
            lineas[i] = _con(lineas[i], None, corr.precio)
    return tuple(lineas)


def _aplicar(cot: Cotizacion, corr: Correccion, itemizado: Sequence[Linea]) -> Cotizacion:
    nuevas = _nuevas_lineas(cot, corr, itemizado)
    if nuevas is None:
        logger.warning("La corrección de %s no encontró su línea; se ignora", corr.hallazgo_id)
        return cot
    antes = sum(l.cruda.total or 0.0 for l in cot.lineas)
    despues = sum(l.cruda.total or 0.0 for l in nuevas)
    return cot.model_copy(update={"lineas": nuevas,
                                  "neto_ofertado": round(cot.neto_ofertado + despues - antes)})


def _cita(a: Alerta, correcciones: Sequence[Correccion]) -> Alerta:
    textos = tuple(
        Fuente(texto=f"Cifra corregida según {c.fuente}") for c in correcciones
        if c.oferente == a.oferente and ((c.codigo and c.codigo == a.codigo)
                                         or c.origen == a.origen)
    )
    return a.model_copy(update={"fuentes": (*a.fuentes, *textos)}) if textos else a


def con_correcciones(r: Resultado, correcciones: Sequence[Correccion],
                     recursos: Recursos) -> Resultado:
    """El resultado con las cifras corregidas por los oferentes (sin correcciones, igual)."""
    if not correcciones:
        return r
    cots = r.cotizaciones
    for corr in correcciones:
        cots = tuple(_aplicar(c, corr, r.itemizado) if c.oferente == corr.oferente else c
                     for c in cots)
    nuevo = armar(r.licitacion, cots, r.itemizado, recursos, r.uf)
    return nuevo.model_copy(update={
        "alertas": tuple(_cita(a, correcciones) for a in nuevo.alertas)})
