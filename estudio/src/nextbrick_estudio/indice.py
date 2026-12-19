"""Vista por código de lo que cotizó cada oferente (insumo de los pasos 04 y 05)."""

from __future__ import annotations

from collections.abc import Sequence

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
    grupos: dict[str, tuple[Linea, ...]] = {}
    for l in cot.lineas:
        if l.cruda.tipo == tipo and l.comparable:
            grupos = {**grupos, l.codigo: grupos.get(l.codigo, ()) + (l,)}
    return grupos


def partidas(cot: Cotizacion) -> dict[str, PartidaOferente]:
    """Partidas con cantidad (no globales ni dudosas), por código."""
    grupos = _por_codigo(cot, TipoLinea.PARTIDA)
    return {
        c: _sumar(c, ls) for c, ls in grupos.items()
        if all(l.cruda.cantidad is not None for l in ls)
    }


def globales(cot: Cotizacion) -> dict[str, Linea]:
    return {c: ls[0] for c, ls in _por_codigo(cot, TipoLinea.GLOBAL).items()}


def cotizo(cot: Cotizacion, codigo: str) -> bool:
    """Si el oferente incluyó el código, sea como partida, global o línea dudosa con ese candidato."""
    return any(l.codigo == codigo for l in cot.lineas)


def de_los_otros(cotizaciones: Sequence[Cotizacion], oferente: str,
                 codigo: str) -> tuple[tuple[str, PartidaOferente], ...]:
    return tuple(
        (c.oferente, p) for c in cotizaciones if c.oferente != oferente
        for cod, p in partidas(c).items() if cod == codigo
    )


def mediana_cantidad_otros(cotizaciones: Sequence[Cotizacion], oferente: str,
                           codigo: str) -> float | None:
    return mediana(p.cantidad for _, p in de_los_otros(cotizaciones, oferente, codigo))


def mediana_pu_otros(cotizaciones: Sequence[Cotizacion], oferente: str,
                     codigo: str) -> float | None:
    return mediana(p.pu for _, p in de_los_otros(cotizaciones, oferente, codigo) if p.pu)
