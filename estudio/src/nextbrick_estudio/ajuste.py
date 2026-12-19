"""Precio ajustado: «¿es más barata de verdad o midió menos?».

- Cantidad baja o alta: la línea se lleva a la cantidad de referencia (mediana de los otros
  oferentes) a su propio precio unitario.
- Omisión: se valoriza con el P.U. mediano de los otros por la cantidad de referencia.
- Global sin desglose: se mantiene tal cual (queda marcado).
Las alertas que la persona descartó no ajustan.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence

from nextbrick_estudio.modelos import Alerta, Cotizacion, TipoAlerta

TIPOS_QUE_AJUSTAN = (TipoAlerta.CANTIDAD_BAJA, TipoAlerta.CANTIDAD_ALTA, TipoAlerta.OMISION)


def ajustado(cot: Cotizacion, alertas: Sequence[Alerta]) -> float:
    return round(cot.neto_ofertado + sum(
        a.ajuste_clp for a in alertas
        if a.oferente == cot.oferente and a.tipo in TIPOS_QUE_AJUSTAN
    ))


def ajustados(cotizaciones: Sequence[Cotizacion], alertas: Sequence[Alerta],
              descartadas: Collection[str] = ()) -> dict[str, float]:
    """Precio ajustado por oferente. `descartadas`: ids de alertas que la persona descartó."""
    vigentes = tuple(a for a in alertas if a.id not in descartadas)
    return {c.oferente: ajustado(c, vigentes) for c in cotizaciones}
