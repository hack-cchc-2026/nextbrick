"""Descripciones repetidas en el itemizado: cada línea de la oferta a su partida.

Si el itemizado trae dos partidas con la misma descripción (códigos distintos), el diccionario de
sinónimos lleva las dos líneas de la oferta al MISMO código: una partida queda con el doble de
cantidad y la otra como omisión falsa en cada oferta completa (real: 11 por oferta en
3017-63-LE25, 1 en 691944-1-LE25).

Regla, solo con código y solo en ese caso (descripción normalizada repetida en el itemizado):
1. Si la línea declara un código del grupo (columna «Código»), ese manda (ya lo hace `normaliza`).
2. Si no, se reparte por orden de aparición: la 1.ª línea de la oferta con esa descripción va a la
   1.ª partida del itemizado con esa descripción, la 2.ª a la 2.ª, etc. Las que sobran quedan
   como estaban. El número de ítem de la oferta («Ítem») no se lee como código.
"""

from __future__ import annotations

from collections.abc import Sequence

from nextbrick_estudio.modelos import Cotizacion, Linea, TipoLinea
from nextbrick_estudio.numeros import normalizar_texto


def grupos_repetidos(itemizado: Sequence[Linea]) -> dict[str, tuple[str, ...]]:
    """Descripción normalizada → códigos del itemizado que la comparten (solo si son 2 o más)."""
    grupos: dict[str, list[str]] = {}
    for item in itemizado:
        if item.codigo:
            codigos = grupos.setdefault(normalizar_texto(item.cruda.descripcion), [])
            if item.codigo not in codigos:
                codigos.append(item.codigo)
    return {t: tuple(cs) for t, cs in grupos.items() if len(cs) > 1}


def _reasignable(l: Linea, grupo: tuple[str, ...]) -> bool:
    # Las emparejadas con el itemizado local (`emparejar_local`) ya se repartieron por orden
    # o por número de ítem, y su evidencia cita la partida elegida: no se mueven.
    return (l.cruda.tipo == TipoLinea.PARTIDA and l.comparable and l.codigo in grupo
            and l.cruda.codigo_declarado not in grupo and l.emparejada is None)


def desambiguar(cot: Cotizacion, grupos: dict[str, tuple[str, ...]]) -> Cotizacion:
    if not grupos:
        return cot
    vistos: dict[str, int] = {}
    lineas: list[Linea] = []
    for l in cot.lineas:
        texto = normalizar_texto(l.cruda.descripcion)
        grupo = grupos.get(texto)
        if grupo is None or not _reasignable(l, grupo):
            lineas.append(l)
            continue
        n = vistos.get(texto, 0)
        vistos = {**vistos, texto: n + 1}
        lineas.append(l.model_copy(update={"codigo": grupo[n]}) if n < len(grupo) else l)
    nuevas = tuple(lineas)
    return cot if nuevas == cot.lineas else cot.model_copy(update={"lineas": nuevas})
