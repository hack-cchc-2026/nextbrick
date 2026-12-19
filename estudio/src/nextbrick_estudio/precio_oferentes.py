"""Paso 04 · Precio fuera de rango entre los oferentes de la misma licitación.

Sin histórico de una partida no había contra qué comparar su P.U., aunque fuera 100 veces el de
los demás (reales: clavos a $300 contra $2–5 en 2446-835-LE24; tarugos por caja 113× en
434-52-LE25). Regla, solo con código:

- La partida la cotizan al menos `config.min_ofertas_para_comparar` oferentes (3) con P.U.
- El P.U. está a `FACTOR_EXTREMO` (3×) o más sobre, o a 1/3 o menos bajo, la mediana de los otros.
- Y también respecto de la mediana de todas las ofertas: con 3 ofertas, la mediana de «los otros
  dos» de una oferta normal incluye al extremo y la haría parecer extrema a ella.
- Si la partida tiene histórico suficiente (`config.min_registros_historia`), manda el hallazgo
  contra lo pagado (`comparar.alertas_precio`) y este no se levanta: no se duplica.

Usa el tipo `precio_fuera_de_rango` (el front ya lo muestra). Va con `pu_mediana_oferentes` (campo
aditivo) y sin `pu_historico_mediana`: la referencia son los oferentes, no lo pagado.
"""

from __future__ import annotations

from collections.abc import Sequence

from nextbrick_estudio.config import Config
from nextbrick_estudio.historicos import registros_de
from nextbrick_estudio.indice import PartidaOferente, de_los_otros, partidas
from nextbrick_estudio.modelos import Alerta, Cotizacion, Fuente, RegistroPrecio, TipoAlerta
from nextbrick_estudio.numeros import delta_pct, mediana

FACTOR_EXTREMO = 3.0


def _veces(razon: float) -> str:
    texto = f"{razon:.0f}" if razon >= 10 else f"{razon:.2f}".rstrip("0").rstrip(".")
    return texto.replace(".", ",")


def _extremo(pu: float, ref: float) -> bool:
    return ref > 0 and (pu >= FACTOR_EXTREMO * ref or pu * FACTOR_EXTREMO <= ref)


def _alerta(cot: Cotizacion, codigo: str, p: PartidaOferente, ref: float, n_otros: int) -> Alerta:
    return Alerta(
        paso="04", tipo=TipoAlerta.PRECIO, codigo=codigo, oferente=cot.oferente,
        valor=p.pu, referencia=ref, delta_pct=delta_pct(p.pu, ref), unidad=p.unidad,
        origen=p.origen, pilar="productividad", pu_ofertado=p.pu, pu_mediana_oferentes=ref,
        fuentes=(Fuente(texto=f"Cotizaciones de la licitación: su P.U. es {_veces(p.pu / ref)} "
                              f"veces la mediana de los otros {n_otros} oferentes en esta "
                              "partida (sin precios pagados con que comparar)"),),
    )


def alertas_precio_oferentes(cotizaciones: Sequence[Cotizacion],
                             historicos: Sequence[RegistroPrecio], region: str,
                             config: Config) -> tuple[Alerta, ...]:
    alertas: list[Alerta] = []
    con_historia: dict[str, bool] = {}
    for cot in cotizaciones:
        for codigo, p in partidas(cot).items():
            if not p.pu or p.pu <= 0:
                continue
            otros = [o.pu for _, o in de_los_otros(cotizaciones, cot.oferente, codigo)
                     if o.pu and o.pu > 0]
            if len(otros) + 1 < config.min_ofertas_para_comparar:
                continue
            if codigo not in con_historia:
                con_historia[codigo] = (len(registros_de(historicos, codigo, region))
                                        >= config.min_registros_historia)
            ref = mediana(otros)
            todas = mediana([*otros, p.pu])
            if (con_historia[codigo] or ref is None or todas is None
                    or not (_extremo(p.pu, ref) and _extremo(p.pu, todas))):
                continue
            alertas.append(_alerta(cot, codigo, p, round(ref, 2), len(otros)))
    return tuple(alertas)
