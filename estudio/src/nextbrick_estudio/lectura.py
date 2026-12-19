"""Paso 02 · Lee: separa una cotización (Excel o CSV) en líneas.

El encabezado se detecta solo con código, por palabras clave (sin modelo: es dato crudo). Si no
aparece, el archivo vuelve con un aviso que dice qué columnas se esperan. Toda línea conserva
su origen (archivo, hoja, fila) para que cada
alerta pueda citarlo.
"""

from __future__ import annotations

import csv
import io
import re
from collections.abc import Sequence
from pathlib import Path

from openpyxl import load_workbook

from nextbrick_estudio.lectura_formatos import HTML, XLS, formato_de, grillas_html, grillas_xls
from nextbrick_estudio.modelos import LineaCruda, Origen, TipoLinea
from nextbrick_estudio.numeros import a_numero, normalizar_texto, normalizar_unidad
from nextbrick_estudio.seguridad_archivos import (MAX_COLUMNAS, MAX_HOJAS, ContenidoExcesivo,
                                                  tope_filas)
from nextbrick_estudio.textos import cifra

Grilla = tuple[tuple[object, ...], ...]
Mapeo = dict[str, int]
Encabezado = tuple[int, Mapeo]

MAX_FILAS_ENCABEZADO = 30
_CLAVES_UNIDAD = {"u", "un", "ud", "und", "unid", "unidad", "unidades", "uni", "um", "u m",
                  "unidad de medida", "u medida"}
_CLAVES_PU = {"pu", "p u", "p/u", "precio", "prec"}
_CLAVES_CANTIDAD = ("cubic", "metrado", "qty")
COLUMNAS_ESPERADAS = ("Se esperan columnas de descripción, unidad, cantidad y precio unitario o "
                      "total (p. ej. «Descripción», «Unidad», «Cant.», «P.U.», «Total»).")
REQUERIDOS = frozenset({"descripcion", "cantidad"})
_ALIAS_ITEM = {"item", "items"}
# Encabezados de la columna con el número de ítem («Ítem», «N°»): se guarda aparte (`item`), no
# como código, y solo sirve para emparejar con el itemizado de una licitación sin catálogo.
_ALIAS_NUMERO_ITEM = {"item", "items", "n", "no", "nro", "num", "numero", "item n", "n item",
                      "item no", "item nro"}
MUESTRA_DESCRIPCION = 20  # filas bajo el encabezado con que se juzga si una columna es texto
MIN_PROPORCION_TEXTO = 0.6
MIN_VALORES_TEXTO = 2
_PALABRA = re.compile(r"[^\W\d_]{3,}")
_RECARGO = re.compile(r"gastos generales|\bgg\b|utilidad|imprevist|\biva\b")
_SUBTOTAL = re.compile(r"^(sub ?total|total|neto|suma|costo directo|valor neto)")


def leer_grillas(archivo: Path) -> list[tuple[str | None, Grilla]]:
    """Devuelve (hoja, filas) por cada hoja del Excel, o una sola grilla (hoja None) para CSV.
    El formato del Excel lo dice el contenido: xlsx, xls antiguo o tabla HTML (`lectura_formatos`).

    Lee como mucho `MAX_COLUMNAS` columnas y `MAX_FILAS` filas por hoja (más filas:
    `ContenidoExcesivo`); el Excel se abre en modo solo lectura, sin cargarlo entero."""
    if archivo.suffix.lower() == ".csv":
        texto = texto_csv(archivo.read_bytes())
        filas = csv.reader(texto.splitlines(), dialecto_csv(texto))
        return [(None, tuple(tuple(f[:MAX_COLUMNAS]) for f in tope_filas(filas)))]
    contenido = archivo.read_bytes()
    formato = formato_de(contenido)
    if formato == XLS:
        return grillas_xls(contenido)
    if formato == HTML:
        return grillas_html(contenido)
    libro = load_workbook(io.BytesIO(contenido), data_only=True, read_only=True)
    try:
        if len(libro.worksheets) > MAX_HOJAS:
            raise ContenidoExcesivo(f"El Excel trae {len(libro.worksheets)} hojas (máximo "
                                    f"{MAX_HOJAS}).")
        return [
            (h.title, tuple(tuple(f[:MAX_COLUMNAS]) for f in tope_filas(
                h.iter_rows(values_only=True, max_col=_columnas(h)))))
            for h in libro.worksheets
        ]
    finally:
        libro.close()


SEPARADORES_CSV = ";,\t|"
MUESTRA_SEPARADOR = 30  # filas no vacías con que se elige el separador
MIN_FILAS_CONSISTENTES = 2


def texto_csv(contenido: bytes) -> str:
    """UTF-8 (con o sin BOM) y, si no lo es, Windows-1252: el CSV que guarda Excel en un
    Windows en español («Guardar como CSV») viene en esa codificación."""
    try:
        return contenido.decode("utf-8-sig")
    except UnicodeDecodeError:
        return contenido.decode("cp1252", errors="replace")


def separador_csv(lineas: Sequence[str]) -> str | None:
    """El separador que parte las primeras filas en un número de columnas parejo (dos o más),
    prefiriendo el que deja ver un encabezado reconocible; None si ninguno convence.

    Contar caracteres o usar `csv.Sniffer` falla cuando las descripciones traen comas en un
    CSV separado por «;» (la coma termina siendo el carácter más repetido)."""
    muestra = [l for l in lineas if l.strip()][:MUESTRA_SEPARADOR]
    puntajes = {s: _puntaje_separador(muestra, s) for s in SEPARADORES_CSV}
    validos = {s: p for s, p in puntajes.items() if p[1] >= MIN_FILAS_CONSISTENTES}
    if not validos:
        return None
    return max(validos, key=lambda s: (validos[s], -SEPARADORES_CSV.index(s)))


def _puntaje_separador(muestra: Sequence[str], separador: str) -> tuple[bool, int]:
    """(¿hay una fila con al menos dos encabezados conocidos?, filas con el ancho más común)."""
    filas = list(csv.reader(muestra, delimiter=separador))
    anchos = [len(f) for f in filas if len(f) >= 2]
    if not anchos:
        return False, 0
    comun = max(set(anchos), key=anchos.count)
    con_encabezado = any(
        len({campo_de(c) for c in f} - {None}) >= 2 for f in filas if len(f) == comun)
    return con_encabezado, anchos.count(comun)


def dialecto_csv(texto: str) -> type[csv.Dialect] | csv.Dialect:
    """El separador de `separador_csv`; si ninguno convence, el que detecta `csv.Sniffer` y,
    si tampoco puede, el que más se repite."""
    separador = separador_csv(texto.splitlines()) or _separador_respaldo(texto)
    if isinstance(separador, str):

        class _Detectado(csv.excel):
            delimiter = separador

        return _Detectado
    return separador


def _separador_respaldo(texto: str) -> str | csv.Dialect | type[csv.Dialect]:
    try:
        return csv.Sniffer().sniff(texto[:2048], delimiters=SEPARADORES_CSV)
    except csv.Error:
        conteo = {s: texto.count(s) for s in SEPARADORES_CSV}
        return max(conteo, key=lambda s: conteo[s]) if any(conteo.values()) else ";"


def _columnas(hoja: object) -> int | None:
    """Columnas a leer: las que declara la hoja, acotadas a `MAX_COLUMNAS` (una dimensión
    falsa como `A1:XFD1` no obliga a rellenar 16.384 columnas por fila)."""
    declaradas = getattr(hoja, "max_column", None)
    return min(declaradas, MAX_COLUMNAS) if declaradas else None


def campo_de(encabezado: str) -> str | None:
    """Qué campo representa un encabezado de columna, o None."""
    h = normalizar_texto(encabezado)
    if not h:
        return None
    if h in {"codigo", "cod", "codigo nb", "codigo nextbrick"}:
        return "codigo"
    if any(c in h for c in ("descrip", "partida", "detalle", "designacion", "glosa", "concepto")):
        return "descripcion"
    if any(h.startswith(c) for c in _CLAVES_CANTIDAD) or "cant" in h:
        return "cantidad"
    if h in _CLAVES_PU or "unit" in h or h.startswith("p u "):
        return "pu"
    if any(c in h for c in ("total", "valor", "monto", "importe")):
        return "total"
    if h in _CLAVES_UNIDAD:
        return "unidad"
    return None


def mapear_por_heuristica(grilla: Grilla, exige_precio: bool = True,
                          requeridos: frozenset[str] = REQUERIDOS) -> Encabezado | None:
    """La fila de encabezado es la primera con `requeridos` (descripción y cantidad) y, si se
    exige, un precio. Sin columna que diga «descripción», la descripción puede ser la columna de
    texto que se llama «Ítem» o, si hay unidad, la de texto junto a ella («OBRAS CIVILES»)."""
    for n, fila in enumerate(grilla[:MAX_FILAS_ENCABEZADO]):
        mapeo: Mapeo = {}
        for i, valor in enumerate(fila):
            campo = campo_de(str(valor)) if valor is not None else None
            if campo and (campo not in mapeo or _mejor_descripcion(campo, fila, mapeo, i)):
                mapeo = {**mapeo, campo: i}
        if "descripcion" not in mapeo and "cantidad" in mapeo:
            mapeo = _con_descripcion_deducida(grilla, n, mapeo)
        con_precio = bool({"pu", "total"} & mapeo.keys()) or not exige_precio
        if requeridos <= mapeo.keys() and con_precio:
            return n, _con_item(fila, mapeo)
    return None


def _con_item(fila: Sequence[object], mapeo: Mapeo) -> Mapeo:
    """Suma la columna del número de ítem (`item`) si hay una libre con ese encabezado."""
    libres = (i for i, valor in enumerate(fila)
              if i not in mapeo.values() and valor is not None
              and normalizar_texto(str(valor)) in _ALIAS_NUMERO_ITEM)
    columna = next(libres, None)
    return mapeo if columna is None else {**mapeo, "item": columna}


def numero_item(valor: object) -> str | None:
    """El número de ítem de la celda («1.2», 3, «A-1»), o None si es texto largo o vacío."""
    if valor is None or isinstance(valor, bool):
        return None
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    texto = str(valor).strip()
    return texto if texto and len(texto) <= 20 and not _PALABRA.search(texto) else None


def _mejor_descripcion(campo: str, fila: Sequence[object], mapeo: Mapeo, i: int) -> bool:
    """«DESCRIPCIÓN» le gana a otra columna de descripción que no lo diga («PARTIDAS» con el
    número de capítulo, junto a «ITEM» y «DESCRIPCIÓN»)."""
    if campo != "descripcion":
        return False
    return _dice_descripcion(fila[i]) and not _dice_descripcion(fila[mapeo[campo]])


def _dice_descripcion(valor: object) -> bool:
    return "descrip" in normalizar_texto(str(valor))


def _con_descripcion_deducida(grilla: Grilla, n: int, mapeo: Mapeo) -> Mapeo:
    """Elige como descripción la columna con encabezado cuyo contenido es mayormente texto (no
    números ni códigos como «1.2.3»): la llamada «Ítem», o cualquiera si hay columna de unidad.
    La columna sin encabezado justo al lado de la unidad también vale (el formulario dejó en
    blanco el título de la descripción). En empate gana la más cercana a la unidad. Sin
    candidata, el mapeo tal cual."""
    fila, debajo = grilla[n], grilla[n + 1:n + 1 + MUESTRA_DESCRIPCION]
    usadas = set(mapeo.values())
    ancla = mapeo.get("unidad", mapeo["cantidad"])
    candidatas = [
        (_proporcion_texto(debajo, i), -abs(ancla - i), i)
        for i, valor in enumerate(fila)
        if i not in usadas and _candidata_descripcion(valor, i, mapeo)
    ]
    validas = [c for c in candidatas if c[0] >= MIN_PROPORCION_TEXTO]
    return {**mapeo, "descripcion": max(validas)[2]} if validas else mapeo


def _candidata_descripcion(valor: object, i: int, mapeo: Mapeo) -> bool:
    con_titulo = valor is not None and bool(str(valor).strip())
    if "unidad" not in mapeo:
        return con_titulo and normalizar_texto(str(valor)) in _ALIAS_ITEM
    return con_titulo or abs(mapeo["unidad"] - i) == 1


def _proporcion_texto(filas: Grilla, i: int) -> float:
    valores = [v for f in filas if (v := _celda(f, i)) is not None and str(v).strip()]
    if len(valores) < MIN_VALORES_TEXTO:
        return 0.0
    return sum(1 for v in valores if es_texto(v)) / len(valores)


def es_texto(valor: object) -> bool:
    """Texto de verdad: no un número ni un código («1.2.3», «A.1»); trae una palabra."""
    return not isinstance(valor, (int, float)) and bool(_PALABRA.search(str(valor)))


def clasificar(descripcion: str, unidad: str | None, cantidad: float | None,
               pu: float | None, total: float | None = None) -> TipoLinea:
    """Un global que trae solo el total sigue siendo global (cuenta en el neto); subtotal es
    la fila que se llama así sin cantidad o sin unidad, o la que trae solo un total sin marca
    de global. «VALOR NETO REPARACIÓN …» con unidad y cantidad es una partida de verdad."""
    d = normalizar_texto(descripcion)
    if _RECARGO.search(d):
        return TipoLinea.RECARGO
    if _SUBTOTAL.match(d) and (cantidad is None or unidad is None):
        return TipoLinea.SUBTOTAL
    if unidad == "gl" or d.startswith("global"):
        return TipoLinea.GLOBAL
    if cantidad is None and pu is None:
        con_marca = total is not None and "global" in d.split()
        return TipoLinea.GLOBAL if con_marca else TipoLinea.SUBTOTAL
    return TipoLinea.PARTIDA


def _celda(fila: Sequence[object], i: int | None) -> object:
    return fila[i] if i is not None and i < len(fila) else None


def linea_de_fila(fila: Sequence[object], mapeo: Mapeo, origen: Origen) -> LineaCruda | None:
    descripcion = str(_celda(fila, mapeo["descripcion"]) or "").strip()
    cantidad = a_numero(_celda(fila, mapeo.get("cantidad")))
    pu = a_numero(_celda(fila, mapeo.get("pu")))
    total = a_numero(_celda(fila, mapeo.get("total")))
    if not descripcion or (cantidad is None and pu is None and total is None):
        return None
    unidad = normalizar_unidad(_celda(fila, mapeo.get("unidad")))
    if total is None and cantidad is not None and pu is not None:
        total = round(cantidad * pu, 2)
    codigo = _celda(fila, mapeo.get("codigo"))
    return LineaCruda(
        descripcion=descripcion, unidad=unidad, cantidad=cantidad, pu=pu, total=total,
        tipo=clasificar(descripcion, unidad, cantidad, pu, total), origen=origen,
        codigo_declarado=str(codigo).strip() if codigo else None,
        item=numero_item(_celda(fila, mapeo.get("item"))),
    )


def extraer_lineas(archivo: Path, hoja: str | None, grilla: Grilla,
                   encabezado: Encabezado) -> tuple[LineaCruda, ...]:
    fila_encabezado, mapeo = encabezado
    lineas = (
        linea_de_fila(fila, mapeo, Origen(archivo=archivo.name, hoja=hoja, fila=n))
        for n, fila in enumerate(grilla[fila_encabezado + 1:], start=fila_encabezado + 2)
    )
    return tuple(l for l in lineas if l is not None)


def es_iva(linea: LineaCruda) -> bool:
    return "iva" in normalizar_texto(linea.descripcion).split()


def total_declarado(lineas: Sequence[LineaCruda]) -> float | None:
    """El neto que declara el oferente: la fila «neto», o el último subtotal sin IVA."""
    subtotales = [l for l in lineas if l.tipo == TipoLinea.SUBTOTAL and l.total is not None]
    netos = [l for l in subtotales if "neto" in normalizar_texto(l.descripcion)]
    elegida = netos[0] if netos else (subtotales[-1] if subtotales else None)
    return elegida.total if elegida else None


def neto_ofertado(lineas: Sequence[LineaCruda]) -> float:
    """Partidas + globales + recargos (GG, utilidades), sin IVA: lo que se compara."""
    cuenta = (TipoLinea.PARTIDA, TipoLinea.GLOBAL, TipoLinea.RECARGO)
    return sum(l.total or 0.0 for l in lineas if l.tipo in cuenta and not es_iva(l))


def validar(lineas: Sequence[LineaCruda], declarado: float | None,
            tolerancia_pct: float) -> tuple[str, ...]:
    """Cantidad × PU contra el total de cada línea, y la suma contra el neto declarado."""
    tol = tolerancia_pct / 100
    avisos = [
        f"{l.origen.archivo}, fila {l.origen.fila}: cantidad × P.U. no da el total de la línea"
        for l in lineas
        if l.tipo == TipoLinea.PARTIDA and None not in (l.cantidad, l.pu, l.total)
        and abs(l.cantidad * l.pu - l.total) > max(1.0, tol * abs(l.cantidad * l.pu))
    ]
    suma = neto_ofertado(lineas)
    if declarado and abs(suma - declarado) > tol * declarado:
        avisos.append(f"La suma de las líneas ({cifra(suma)}) no da el neto declarado "
                      f"({cifra(declarado)})")
    return tuple(avisos)


def leer_cotizacion(
    archivo: Path, tolerancia_pct: float = 1.0
) -> tuple[tuple[LineaCruda, ...], float | None, tuple[str, ...]]:
    """Lee todas las hojas con tabla de precios. Devuelve líneas, neto declarado y avisos."""
    lineas: tuple[LineaCruda, ...] = ()
    for hoja, grilla in leer_grillas(archivo):
        encabezado = mapear_por_heuristica(grilla)
        if encabezado is not None:
            lineas = lineas + extraer_lineas(archivo, hoja, grilla, encabezado)
    if not lineas:
        return (), None, (f"No se encontró una tabla de precios en {archivo.name}: no se "
                          f"reconoció el encabezado. {COLUMNAS_ESPERADAS}",)
    declarado = total_declarado(lineas)
    return lineas, declarado, validar(lineas, declarado, tolerancia_pct)


def leer_itemizado(archivo: Path) -> tuple[LineaCruda, ...]:
    """El itemizado del estudio: partidas con cantidad de referencia, sin precios."""
    for hoja, grilla in leer_grillas(archivo):
        encabezado = mapear_por_heuristica(grilla, exige_precio=False)
        if encabezado is not None:
            lineas = extraer_lineas(archivo, hoja, grilla, encabezado)
            return tuple(l for l in lineas if l.cantidad is not None)
    return ()
