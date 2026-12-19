"""Vista por código de lo que cotizó cada oferente (insumo de los pasos 04 y 05)."""

from __future__ import annotations

import threading
from collections.abc import Mapping, Sequence
from types import MappingProxyType

from nextbrick_estudio.modelos import Cotizacion, Inmutable, Linea, Origen, TipoLinea
from nextbrick_estudio.numeros import mediana


class PartidaOferente(Inmutable):
    """Las líneas de un oferente con el mismo código, sumadas. P.U. = total / cantidad."""

    codigo: str
    cantidad: float
    pu: float | None
    total: float
    unidad: str | None
    origen: Origen
    descripcion: str


def _sumar(codigo: str, lineas: Sequence[Linea]) -> PartidaOferente:
    cantidad = sum(l.cruda.cantidad or 0.0 for l in lineas)
    total = sum(l.cruda.total or 0.0 for l in lineas)
    pu = lineas[0].cruda.pu if len(lineas) == 1 else (total / cantidad if cantidad else None)
    return PartidaOferente(
        codigo=codigo, cantidad=cantidad, pu=pu, total=total, unidad=lineas[0].unidad,
        origen=lineas[0].cruda.origen, descripcion=lineas[0].cruda.descripcion,
    )


def _por_codigo(cot: Cotizacion, tipo: TipoLinea) -> dict[str, tuple[Linea, ...]]:
    """Líneas por código. El dict se arma local (antes se copiaba entero por cada línea: con
    1.000 líneas eran 1.000 copias)."""
    grupos: dict[str, list[Linea]] = {}
    for l in cot.lineas:
        if l.cruda.tipo == tipo and l.comparable:
            grupos.setdefault(l.codigo, []).append(l)
    return {c: tuple(ls) for c, ls in grupos.items()}


# `partidas` se pide por cada (oferente, código) desde `de_los_otros`: sin memoria, una
# licitación de 200 partidas y 15 oferentes rearmaba ~45.000 veces lo mismo por subida (60 s).
# Las cotizaciones son inmutables: se recuerda el resultado por identidad (se guarda la
# cotización junto al resultado, así su `id` no se reusa mientras esté en la memoria).
_MAX_MEMORIA = 256
_memoria: dict[int, tuple[Cotizacion, Mapping[str, PartidaOferente]]] = {}
_candado = threading.Lock()


def partidas(cot: Cotizacion) -> Mapping[str, PartidaOferente]:
    """Partidas con cantidad (no globales ni dudosas), por código (solo lectura)."""
    guardado = _memoria.get(id(cot))
    if guardado is not None and guardado[0] is cot:
        return guardado[1]
    grupos = _por_codigo(cot, TipoLinea.PARTIDA)
    resultado = MappingProxyType({
        c: _sumar(c, ls) for c, ls in grupos.items()
        if all(l.cruda.cantidad is not None for l in ls)
    })
    with _candado:
        if len(_memoria) >= _MAX_MEMORIA:
            _memoria.clear()
        _memoria[id(cot)] = (cot, resultado)
    return resultado


def globales(cot: Cotizacion) -> dict[str, Linea]:
    return {c: ls[0] for c, ls in _por_codigo(cot, TipoLinea.GLOBAL).items()}


def cotizo(cot: Cotizacion, codigo: str) -> bool:
    """Si el oferente incluyó el código, sea como partida, global o línea dudosa con ese candidato."""
    return any(l.codigo == codigo for l in cot.lineas)


def de_los_otros(cotizaciones: Sequence[Cotizacion], oferente: str,
                 codigo: str) -> tuple[tuple[str, PartidaOferente], ...]:
    return tuple(
        (c.oferente, p) for c in cotizaciones if c.oferente != oferente
        for p in (partidas(c).get(codigo),) if p is not None
    )


def mediana_cantidad_otros(cotizaciones: Sequence[Cotizacion], oferente: str,
                           codigo: str) -> float | None:
    return mediana(p.cantidad for _, p in de_los_otros(cotizaciones, oferente, codigo))


def mediana_pu_otros(cotizaciones: Sequence[Cotizacion], oferente: str,
                     codigo: str) -> float | None:
    return mediana(p.pu for _, p in de_los_otros(cotizaciones, oferente, codigo) if p.pu)
