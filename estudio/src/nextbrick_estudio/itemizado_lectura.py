"""Lectura del itemizado con que se crea una licitación desde la web (no la de la demo).

Más permisiva que la de una cotización, porque lo que llega suele ser el formulario oficial
publicado por el mandante:
  - Formulario en blanco: una fila con descripción y unidad pero sin cantidad (o con texto en
    la columna cantidad) es una partida igual, con cantidad nula y un aviso (`avisos_itemizado`).
    Las cotizaciones siguen exigiendo cantidad o precio (`lectura.linea_de_fila`).
  - Formulario sin unidades: si así no sale ninguna partida y la columna unidad viene casi
    vacía (la traen menos de `MIN_PROPORCION_UNIDAD` de las filas con descripción), toda fila
    con descripción que no sea total, recargo, pie del formulario ni título de sección (código
    con hijos: «3.» antes de «3.1») es una partida sin unidad ni cantidad, con su propio aviso.
  - Libro con varias hojas del mismo formato (presupuesto por secciones, un colegio por hoja):
    se leen todas las hojas cuyo encabezado es igual al de la primera reconocida. Las hojas
    con otro formato (resumen, portada) se ignoran.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from itertools import pairwise
from pathlib import Path

from nextbrick_estudio.lectura import (Encabezado, Grilla, campo_de, clasificar, leer_grillas,
                                       linea_de_fila, mapear_por_heuristica, numero_item)
from nextbrick_estudio.modelos import LineaCruda, Origen, TipoLinea
from nextbrick_estudio.numeros import a_numero, normalizar_texto, normalizar_unidad

_TOTAL = re.compile(r"^(sub ?total|total|neto|suma|costo directo|valor neto)\b")
_PIE_DE_FORMULARIO = re.compile(r"^(firma|nombre|fecha|rut|timbre)\b")
SIN_DESCRIPCION_NI_CODIGO = frozenset({"descripcion", "unidad"})
MIN_PROPORCION_UNIDAD = 0.2
_ENCABEZADOS_CODIGO = frozenset({"item", "items", "codigo", "cod", "n", "no", "nro", "n item",
                                 "no item", "nro item"})
AVISO_SIN_UNIDAD = ("{n} partida(s) del itemizado no traen unidad (la columna unidad viene en "
                    "blanco): quedan sin unidad ni cantidad de referencia.")
AVISO_SIN_CANTIDAD = ("{n} partida(s) del itemizado no traen cantidad (formulario en blanco o "
                      "con texto en la columna cantidad): quedan sin cantidad de referencia.")


def encabezado_itemizado(grilla: Grilla) -> Encabezado | None:
    """Como el motor (descripción y cantidad); si el archivo solo trae código, el código hace
    de descripción y se resuelve contra el catálogo; si no hay columna cantidad, basta con
    descripción y unidad (formulario en blanco)."""
    encabezado = mapear_por_heuristica(grilla, exige_precio=False)
    if encabezado is not None:
        return encabezado
    sin_descripcion = mapear_por_heuristica(
        tuple(tuple("descripcion" if _es_codigo(v) else v for v in fila) for fila in grilla),
        exige_precio=False)
    if sin_descripcion is not None:
        fila, mapeo = sin_descripcion
        return fila, {**mapeo, "codigo": mapeo["descripcion"]}
    return mapear_por_heuristica(grilla, exige_precio=False,
                                 requeridos=SIN_DESCRIPCION_NI_CODIGO)


def _es_codigo(valor: object) -> bool:
    return valor is not None and campo_de(str(valor)) == "codigo"


def _firma(grilla: Grilla, encabezado: Encabezado) -> tuple[tuple[str, int, str], ...]:
    """Lo que tienen que compartir dos hojas para ser del mismo itemizado: los campos, sus
    columnas y el texto de cada encabezado."""
    fila, mapeo = encabezado
    celdas = grilla[fila]
    return tuple(sorted((campo, i, normalizar_texto(str(celdas[i])) if i < len(celdas) else "")
                        for campo, i in mapeo.items() if campo != "item"))


def leer_itemizado(archivo: Path) -> tuple[LineaCruda, ...]:
    """Partidas de la primera hoja con un itemizado reconocible y de las demás hojas con el
    mismo encabezado."""
    lineas: tuple[LineaCruda, ...] = ()
    firma = None
    for hoja, grilla in leer_grillas(archivo):
        encabezado = encabezado_itemizado(grilla)
        if encabezado is None or (firma is not None and _firma(grilla, encabezado) != firma):
            continue
        firma = firma or _firma(grilla, encabezado)
        lineas = lineas + lineas_de_hoja(archivo, hoja, grilla, encabezado)
    return lineas


def lineas_de_hoja(archivo: Path, hoja: str | None, grilla: Grilla,
                   encabezado: Encabezado) -> tuple[LineaCruda, ...]:
    """Partidas con unidad (con o sin cantidad); si no sale ninguna y la columna unidad viene
    casi vacía, las del formulario sin unidades (`_lineas_sin_unidad`)."""
    fila_encabezado, mapeo = encabezado
    cuerpo = grilla[fila_encabezado + 1:]
    lineas = []
    for n, fila in enumerate(cuerpo, start=fila_encabezado + 2):
        origen = Origen(archivo=archivo.name, hoja=hoja, fila=n)
        linea = linea_de_fila(fila, mapeo, origen) if "cantidad" in mapeo else None
        if linea is None or linea.cantidad is None:
            linea = _linea_sin_cantidad(fila, mapeo, origen)
        if linea is not None:
            lineas.append(linea)
    if lineas or not _unidad_casi_vacia(cuerpo, mapeo):
        return tuple(lineas)
    return _lineas_sin_unidad(archivo, hoja, grilla, encabezado)


def _lineas_sin_unidad(archivo: Path, hoja: str | None, grilla: Grilla,
                       encabezado: Encabezado) -> tuple[LineaCruda, ...]:
    fila_encabezado, mapeo = encabezado
    cuerpo = grilla[fila_encabezado + 1:]
    titulos = _titulos_de_seccion(cuerpo, _columna_codigo(grilla[fila_encabezado], mapeo))
    lineas = (
        _linea_sin_unidad(fila, mapeo, Origen(archivo=archivo.name, hoja=hoja,
                                              fila=k + fila_encabezado + 2))
        for k, fila in enumerate(cuerpo) if k not in titulos
    )
    return tuple(l for l in lineas if l is not None)


def _unidad_casi_vacia(cuerpo: Grilla, mapeo: dict[str, int]) -> bool:
    """¿Menos de `MIN_PROPORCION_UNIDAD` de las filas con descripción traen unidad?"""
    con_descripcion = [f for f in cuerpo if _texto(_celda(f, mapeo["descripcion"]))]
    if not con_descripcion:
        return False
    con_unidad = sum(1 for f in con_descripcion if _texto(_celda(f, mapeo.get("unidad"))))
    return con_unidad < MIN_PROPORCION_UNIDAD * len(con_descripcion)


def _columna_codigo(encabezado: Sequence[object], mapeo: dict[str, int]) -> int | None:
    """La columna de código: la del mapeo o la que se titula «Ítem», «N°», «Código»."""
    if "codigo" in mapeo:
        return mapeo["codigo"]
    return next((i for i, v in enumerate(encabezado)
                 if v is not None and normalizar_texto(str(v)) in _ENCABEZADOS_CODIGO), None)


def _titulos_de_seccion(cuerpo: Grilla, columna: int | None) -> frozenset[int]:
    """Índices (en `cuerpo`) de las filas cuyo código tiene hijos: «3.» o «3» seguido de
    «3.1», «A.» seguido de «A.1»."""
    if columna is None:
        return frozenset()
    codigos = [(k, c) for k, f in enumerate(cuerpo) if (c := _codigo(_celda(f, columna)))]
    return frozenset(k for (k, c), (_, siguiente) in pairwise(codigos)
                     if siguiente.startswith(c + "."))


def _codigo(valor: object) -> str:
    """El código sin el punto ni el «.0» del final («3.», «3.0» y 3.0 quedan en «3»)."""
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    texto = str(valor).strip() if valor is not None else ""
    return re.sub(r"(\.0)?\.?$", "", texto)


def _texto(valor: object) -> bool:
    return valor is not None and bool(str(valor).strip())


def _linea_sin_unidad(fila: Sequence[object], mapeo: dict[str, int],
                      origen: Origen) -> LineaCruda | None:
    """Fila de un formulario sin unidades: basta la descripción, si no es total, recargo ni
    pie del formulario («FIRMA REPRESENTANTE LEGAL»)."""
    descripcion = str(_celda(fila, mapeo["descripcion"]) or "").strip()
    if (not descripcion or _es_total(descripcion)
            or _PIE_DE_FORMULARIO.match(normalizar_texto(descripcion))):
        return None
    pu = a_numero(_celda(fila, mapeo.get("pu")))
    tipo = clasificar(descripcion, None, 1.0, pu, None)
    if tipo in (TipoLinea.SUBTOTAL, TipoLinea.RECARGO):
        return None
    codigo = _celda(fila, mapeo.get("codigo"))
    return LineaCruda(descripcion=descripcion, unidad=None, cantidad=None, pu=pu, total=None,
                      tipo=tipo, origen=origen,
                      codigo_declarado=str(codigo).strip() if codigo else None,
                      item=numero_item(_celda(fila, mapeo.get("item"))))


def _celda(fila: Sequence[object], i: int | None) -> object:
    return fila[i] if i is not None and i < len(fila) else None


def _linea_sin_cantidad(fila: Sequence[object], mapeo: dict[str, int],
                        origen: Origen) -> LineaCruda | None:
    """Fila de formulario en blanco: descripción y unidad, sin cantidad numérica. Los títulos
    de sección (sin unidad) y las filas de total no son partidas."""
    descripcion = str(_celda(fila, mapeo["descripcion"]) or "").strip()
    unidad_cruda = str(_celda(fila, mapeo.get("unidad")) or "").strip()
    if not descripcion or not unidad_cruda:
        return None
    unidad = normalizar_unidad(unidad_cruda)
    pu = a_numero(_celda(fila, mapeo.get("pu")))
    tipo = clasificar(descripcion, unidad, 1.0, pu, None)
    if tipo in (TipoLinea.SUBTOTAL, TipoLinea.RECARGO) or _es_total(descripcion):
        return None
    codigo = _celda(fila, mapeo.get("codigo"))
    return LineaCruda(descripcion=descripcion, unidad=unidad, cantidad=None, pu=pu, total=None,
                      tipo=tipo, origen=origen,
                      codigo_declarado=str(codigo).strip() if codigo else None,
                      item=numero_item(_celda(fila, mapeo.get("item"))))


def _es_total(descripcion: str) -> bool:
    return bool(_TOTAL.match(normalizar_texto(descripcion)))


def avisos_itemizado(lineas: Sequence[LineaCruda]) -> tuple[str, ...]:
    sin_cantidad = sum(1 for l in lineas if l.cantidad is None)
    sin_unidad = sum(1 for l in lineas if l.unidad is None and l.cantidad is None)
    return tuple(aviso.format(n=n) for aviso, n in ((AVISO_SIN_UNIDAD, sin_unidad),
                                                   (AVISO_SIN_CANTIDAD, sin_cantidad)) if n)
