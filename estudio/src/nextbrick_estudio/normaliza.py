"""Paso 03 · Normaliza: lleva cada línea al código NextBrick (`NB-SISTEMA-MATERIAL-DIMENSION`).

Código primero: código declarado y diccionario de sinónimos (exacto, gratis). Lo que no calza
queda dudoso y espera a una persona (paso 08). Si hay un `Proponedor` (el modelo, solo para
cotizaciones subidas), su código es una sugerencia que la persona confirma: nunca se aplica solo.
Nunca se fuerza un código.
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
    especialidad: str | None = None


Catalogo = Mapping[str, PartidaCatalogo]
Diccionario = Mapping[str, str]
Propuesta = tuple[str | None, float]
Proponedor = Callable[[LineaCruda, Catalogo], Propuesta | None]
PreciosReferencia = Mapping[str, float]  # código → P.U. de referencia en CLP

SIMILITUD_MINIMA_LOCAL = 0.6  # parecido mínimo para sugerir un candidato sin modelo
FACTOR_CONFIANZA_LOCAL = 0.6  # la sugerencia local nunca alcanza la confianza mínima
EMPATE_LOCAL = 0.01  # diferencia de parecido bajo la cual dos candidatos se consideran empatados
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


def _medidas(texto: str) -> frozenset[str]:
    return frozenset(_NUMEROS.findall(texto))


def _sin_medidas(texto: str) -> str:
    return " ".join(_NUMEROS.sub(" ", texto).split())


def _familia(codigo: str) -> str:
    """`NB-ALC-PVC-075` → `NB-ALC-PVC`: mismo sistema y material, cualquier dimensión."""
    return codigo.rsplit("-", 1)[0]


def ambigua_por_medida(cruda: LineaCruda, codigo: str, catalogo: Catalogo) -> bool:
    """La descripción no trae dimensión y el catálogo tiene el mismo material en varias medidas.

    Ej.: «Tubería sanitaria tipo pesado» puede ser PVC 75 o PVC 110: nadie puede decidirlo
    con seguridad leyendo el texto, ni una persona ni el modelo.
    """
    if _medidas(normalizar_texto(cruda.descripcion)) or codigo not in catalogo:
        return False
    hermanos = {c for c in catalogo if _familia(c) == _familia(codigo)}
    return len(hermanos) > 1


def _mas_cercano_en_precio(codigos: Sequence[str], pu: float | None,
                           precios_ref: PreciosReferencia | None) -> str | None:
    """Desempata por el P.U. de referencia más cercano; sin datos para comparar, no elige."""
    if len(codigos) == 1:
        return codigos[0]
    if not pu or not precios_ref:
        return None
    con_precio = [c for c in codigos if precios_ref.get(c)]
    if not con_precio:
        return None
    return min(con_precio, key=lambda c: abs(precios_ref[c] - pu) / precios_ref[c])


def candidato_local(cruda: LineaCruda, diccionario: Diccionario, catalogo: Catalogo,
                    precios_ref: PreciosReferencia | None = None) -> Propuesta | None:
    """Sugerencia sin modelo: el texto conocido más parecido, con las mismas medidas y unidad.

    Si la descripción no trae medidas, compara sin ellas y, entre los igual de parecidos,
    elige el de P.U. de referencia más cercano. Solo orienta a la persona: la confianza
    queda bajo el umbral y la línea sigue dudosa.
    """
    texto = normalizar_texto(cruda.descripcion)
    medidas = _medidas(texto)
    conocidos = [*diccionario.items(),
                 *((normalizar_texto(p.nombre), c) for c, p in catalogo.items())]
    parecidos: dict[str, float] = {}
    for conocido, codigo in conocidos:
        if codigo not in catalogo:
            continue
        if medidas and medidas != _medidas(conocido):
            continue
        if cruda.unidad and cruda.unidad != catalogo[codigo].unidad:
            continue
        comparado = conocido if medidas else _sin_medidas(conocido)
        parecido = SequenceMatcher(None, texto, comparado).ratio()
        if parecido >= SIMILITUD_MINIMA_LOCAL and parecido > parecidos.get(codigo, 0.0):
            parecidos = {**parecidos, codigo: parecido}
    if not parecidos:
        return None
    mejor = max(parecidos.values())
    if medidas:  # la medida ya distingue: gana el texto más parecido
        codigo: str | None = max(parecidos, key=parecidos.__getitem__)
    else:
        empatados = sorted(c for c, p in parecidos.items() if mejor - p < EMPATE_LOCAL)
        codigo = _mas_cercano_en_precio(empatados, cruda.pu, precios_ref)
    return (codigo, round(mejor * FACTOR_CONFIANZA_LOCAL, 2)) if codigo else None


def _acotar_ambigua(cruda: LineaCruda, propuesta: Propuesta, diccionario: Diccionario,
                    catalogo: Catalogo, precios_ref: PreciosReferencia | None,
                    confianza_minima: float) -> tuple[Propuesta, bool]:
    """Sin dimensión en el texto, ninguna propuesta del modelo alcanza la confianza mínima.

    El candidato lo elige la sugerencia local (precio de referencia) si la hay dentro de la
    misma familia; si no, queda el del modelo. Así la línea siempre espera a una persona.
    Devuelve la propuesta y si la medida la eligió la sugerencia local.
    """
    codigo, confianza = propuesta
    if codigo is None or not ambigua_por_medida(cruda, codigo, catalogo):
        return propuesta, False
    local = candidato_local(cruda, diccionario, catalogo, precios_ref)
    usa_local = bool(local and local[0] and _familia(local[0]) == _familia(codigo)
                     and local[0] != codigo)
    if usa_local:
        codigo = local[0]
    return (codigo, min(confianza, round(confianza_minima * FACTOR_CONFIANZA_LOCAL, 2))), usa_local


def _dudosa(cruda: LineaCruda, propuesta: Propuesta | None, catalogo: Catalogo,
            metodo: Metodo) -> Linea:
    """`metodo` dice de dónde salió el candidato: modelo, modelo acotado o sugerencia local."""
    codigo, confianza = propuesta or (None, 0.0)
    candidato = codigo if codigo in catalogo else None
    return Linea(
        cruda=cruda, codigo=candidato, unidad=cruda.unidad,
        confianza=confianza if candidato else 0.0,
        metodo=metodo if candidato else Metodo.SIN_CODIGO, dudosa=True,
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
                     proponer: Proponedor | None, confianza_minima: float,
                     precios_ref: PreciosReferencia | None = None) -> Linea:
    if cruda.tipo in (TipoLinea.SUBTOTAL, TipoLinea.RECARGO):
        return _sin_codigo(cruda)
    if cruda.codigo_declarado in catalogo:
        return _con_codigo(cruda, cruda.codigo_declarado, catalogo, 1.0, Metodo.DICCIONARIO)
    codigo = diccionario.get(normalizar_texto(cruda.descripcion))
    if codigo in catalogo:
        return _con_codigo(cruda, codigo, catalogo, 1.0, Metodo.DICCIONARIO)
    propuesta = _proponer_seguro(proponer, cruda, catalogo)
    metodo = Metodo.MODELO
    if propuesta and propuesta[0] in catalogo:
        propuesta, usa_local = _acotar_ambigua(cruda, propuesta, diccionario, catalogo,
                                               precios_ref, confianza_minima)
        metodo = Metodo.MODELO_ACOTADO if usa_local else Metodo.MODELO
    if not (propuesta and propuesta[0] in catalogo):
        propuesta = candidato_local(cruda, diccionario, catalogo, precios_ref)
        metodo = Metodo.SUGERENCIA_LOCAL
    # Lo que propone el modelo, por seguro que se crea, es sugerencia: la persona lo confirma.
    return _dudosa(cruda, propuesta, catalogo, metodo)


def con_tope(proponer: Proponedor | None, tope: int) -> Proponedor | None:
    """El proponedor responde a lo más `tope` líneas (el resto queda dudoso sin sugerencia)."""
    if proponer is None:
        return None
    usadas = {"n": 0}

    def acotado(linea: LineaCruda, catalogo: Catalogo) -> Propuesta | None:
        if usadas["n"] >= tope:
            return None
        usadas["n"] += 1
        return proponer(linea, catalogo)

    return acotado


def normalizar(lineas: Sequence[LineaCruda], diccionario: Diccionario, catalogo: Catalogo,
               proponer: Proponedor | None = None,
               confianza_minima: float = 0.75,
               precios_ref: PreciosReferencia | None = None) -> tuple[Linea, ...]:
    return tuple(
        normalizar_linea(l, diccionario, catalogo, proponer, confianza_minima, precios_ref)
        for l in lineas
    )
