"""Paso 03 · Normaliza: lleva cada línea al código NextBrick (`NB-SISTEMA-MATERIAL-DIMENSION`).

Tres pasadas: diccionario de sinónimos (exacto, gratis), luego el modelo propone un código
del catálogo, y lo que queda bajo la confianza mínima espera a una persona (paso 08).
Nunca se fuerza un código: sin propuesta confiable la línea queda dudosa.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping, Sequence
from difflib import SequenceMatcher
from pathlib import Path

from nextbrick_estudio.modelos import Inmutable, Linea, LineaCruda, Metodo, TipoLinea
from nextbrick_estudio.numeros import normalizar_texto


class PartidaCatalogo(Inmutable):
    codigo: str
    nombre: str
    unidad: str
    pilar: str | None = None


Catalogo = Mapping[str, PartidaCatalogo]
Diccionario = Mapping[str, str]
Propuesta = tuple[str | None, float]
Proponedor = Callable[[LineaCruda, Catalogo], Propuesta | None]

SIMILITUD_MINIMA_LOCAL = 0.6  # parecido mínimo para sugerir un candidato sin modelo
FACTOR_CONFIANZA_LOCAL = 0.6  # la sugerencia local nunca alcanza la confianza mínima
_NUMEROS = re.compile(r"\d+(?:\.\d+)?")


def cargar_catalogo(ruta: Path) -> dict[str, PartidaCatalogo]:
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    return {c["codigo"]: PartidaCatalogo.model_validate(c) for c in datos["codigos"]}


def cargar_diccionario(ruta: Path) -> dict[str, str]:
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    return {normalizar_texto(k): v for k, v in datos["sinonimos"].items()}


def con_sinonimo(diccionario: Diccionario, texto: str, codigo: str) -> dict[str, str]:
    """Paso 09: lo que confirma la persona entra al diccionario. Devuelve uno nuevo."""
    return {**diccionario, normalizar_texto(texto): codigo}


def _sin_codigo(cruda: LineaCruda) -> Linea:
    return Linea(cruda=cruda, codigo=None, unidad=cruda.unidad, confianza=1.0,
                 metodo=Metodo.SIN_CODIGO, dudosa=False)


def _con_codigo(cruda: LineaCruda, codigo: str, catalogo: Catalogo, confianza: float,
                metodo: Metodo) -> Linea:
    unidad = cruda.unidad or catalogo[codigo].unidad
    return Linea(cruda=cruda, codigo=codigo, unidad=unidad, confianza=confianza,
                 metodo=metodo, dudosa=False)


def candidato_local(cruda: LineaCruda, diccionario: Diccionario,
                    catalogo: Catalogo) -> Propuesta | None:
    """Sugerencia sin modelo: el texto conocido más parecido, con las mismas medidas y unidad.

    Solo orienta a la persona: la confianza queda bajo el umbral y la línea sigue dudosa.
    """
    texto = normalizar_texto(cruda.descripcion)
    medidas = set(_NUMEROS.findall(texto))
    conocidos = [*diccionario.items(),
                 *((normalizar_texto(p.nombre), c) for c, p in catalogo.items())]
    mejor: Propuesta | None = None
    for conocido, codigo in conocidos:
        if codigo not in catalogo or medidas != set(_NUMEROS.findall(conocido)):
            continue
        if cruda.unidad and cruda.unidad != catalogo[codigo].unidad:
            continue
        parecido = SequenceMatcher(None, texto, conocido).ratio()
        if parecido >= SIMILITUD_MINIMA_LOCAL and (mejor is None or parecido > mejor[1]):
            mejor = (codigo, parecido)
    return (mejor[0], round(mejor[1] * FACTOR_CONFIANZA_LOCAL, 2)) if mejor else None


def _dudosa(cruda: LineaCruda, propuesta: Propuesta | None, catalogo: Catalogo) -> Linea:
    codigo, confianza = propuesta or (None, 0.0)
    candidato = codigo if codigo in catalogo else None
    return Linea(
        cruda=cruda, codigo=candidato, unidad=cruda.unidad,
        confianza=confianza if candidato else 0.0,
        metodo=Metodo.MODELO if candidato else Metodo.SIN_CODIGO, dudosa=True,
    )


def _proponer_seguro(proponer: Proponedor | None, cruda: LineaCruda,
                     catalogo: Catalogo) -> Propuesta | None:
    """El modelo es opcional: si no está o falla, la línea queda para una persona."""
    if proponer is None:
        return None
    try:
        return proponer(cruda, catalogo)
    except Exception:  # noqa: BLE001 - cualquier falla del modelo deja la línea dudosa
        return None


def normalizar_linea(cruda: LineaCruda, diccionario: Diccionario, catalogo: Catalogo,
                     proponer: Proponedor | None, confianza_minima: float) -> Linea:
    if cruda.tipo in (TipoLinea.SUBTOTAL, TipoLinea.RECARGO):
        return _sin_codigo(cruda)
    if cruda.codigo_declarado in catalogo:
        return _con_codigo(cruda, cruda.codigo_declarado, catalogo, 1.0, Metodo.DICCIONARIO)
    codigo = diccionario.get(normalizar_texto(cruda.descripcion))
    if codigo in catalogo:
        return _con_codigo(cruda, codigo, catalogo, 1.0, Metodo.DICCIONARIO)
    propuesta = _proponer_seguro(proponer, cruda, catalogo)
    if propuesta and propuesta[0] in catalogo and propuesta[1] >= confianza_minima:
        return _con_codigo(cruda, propuesta[0], catalogo, propuesta[1], Metodo.MODELO)
    if not (propuesta and propuesta[0] in catalogo):
        propuesta = candidato_local(cruda, diccionario, catalogo)
    return _dudosa(cruda, propuesta, catalogo)


def normalizar(lineas: Sequence[LineaCruda], diccionario: Diccionario, catalogo: Catalogo,
               proponer: Proponedor | None = None,
               confianza_minima: float = 0.75) -> tuple[Linea, ...]:
    return tuple(
        normalizar_linea(l, diccionario, catalogo, proponer, confianza_minima) for l in lineas
    )
