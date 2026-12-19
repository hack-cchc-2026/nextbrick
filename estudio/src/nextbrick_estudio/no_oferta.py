"""P.U. simbólico ($1 o $0) = «no oferto esta línea».

En Mercado Público es habitual que el oferente complete con $1 (o $0) las líneas que no oferta,
a veces con «No postulo» o «se adjunta PDF». Si se leen como precio, la oferta queda barata y gana
el ranking sin hallazgos (real: 926853-3-LP25, $1 en 11 de 13 líneas).

Regla (explícita y solo con código): una partida con P.U. neto en CLP ≤ `MAX_PU_NO_OFERTA` ($1)
no es precio. Se saca de las líneas comparables (no suma al neto ofertado) y queda en
`Cotizacion.no_ofertadas`: el paso 04 la ve como omisión, valorizada con los demás, y cita la fila.
Se aplica después de llevar la oferta a CLP neto, así 1 UF nunca cuenta como marcador.
Un P.U. de $2 o más es un precio (raro, pero precio): lo mira la comparación entre oferentes.
"""

from __future__ import annotations

from collections.abc import Sequence

from nextbrick_estudio.modelos import LineaCruda, TipoLinea

MAX_PU_NO_OFERTA = 1.0


def es_marcador(linea: LineaCruda) -> bool:
    return (linea.tipo == TipoLinea.PARTIDA and linea.pu is not None
            and 0 <= linea.pu <= MAX_PU_NO_OFERTA)


def separar(lineas: Sequence[LineaCruda]) -> tuple[tuple[LineaCruda, ...], tuple[LineaCruda, ...]]:
    """(líneas que siguen, líneas con P.U. simbólico)."""
    return (tuple(l for l in lineas if not es_marcador(l)),
            tuple(l for l in lineas if es_marcador(l)))


def pesos(valor: float) -> str:
    return f"${valor:,.0f}".replace(",", ".")


def texto_fuente(linea: LineaCruda) -> str:
    fila = f", fila {linea.origen.fila}" if linea.origen.fila else ""
    return (f"{linea.origen.archivo}{fila}: P.U. {pesos(linea.pu or 0)} en «"
            f"{linea.descripcion.strip()[:80]}» = no oferta esta línea (P.U. ≤ "
            f"{pesos(MAX_PU_NO_OFERTA)}); se toma como omisión")


def aviso(marcadas: Sequence[LineaCruda]) -> str:
    filas = ", ".join(str(l.origen.fila) for l in marcadas[:10] if l.origen.fila)
    mas = "…" if len(marcadas) > 10 else ""
    return (f"{len(marcadas)} líneas con P.U. de {pesos(MAX_PU_NO_OFERTA)} o menos (filas "
            f"{filas}{mas}): se toman como «no oferta esta línea» y no suman al total.")
