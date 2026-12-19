"""Excel antiguo (.xls, BIFF) y planillas HTML que se publican con extensión .xls.

Muchos organismos públicos siguen publicando el itemizado o el formulario de oferta en `.xls`.
A veces el archivo es un `.xls` de verdad (contenedor OLE con un libro BIFF, se lee con `xlrd`),
otras es un `.xlsx` renombrado (zip) y otras una tabla HTML que el portal exporta «como Excel».
Lo que manda es el contenido, no la extensión: `formato_de` mira los primeros bytes.

Igual que en `lectura`, se leen como mucho `MAX_COLUMNAS` columnas y `MAX_FILAS` filas por hoja.
"""

from __future__ import annotations

import io
from collections.abc import Iterator
from html.parser import HTMLParser

from nextbrick_estudio.seguridad_archivos import (MAGIA_OLE, MAGIA_ZIP, MAX_COLUMNAS, MAX_HOJAS,
                                                  ContenidoExcesivo, tope_filas)

Fila = tuple[object, ...]
Grillas = list[tuple[str | None, tuple[Fila, ...]]]

VENTANA_HTML = 2048  # bytes donde se busca la marca de HTML
_MARCAS_HTML = (b"<html", b"<table", b"<!doctype html")
XLSX, XLS, HTML, OTRO = "xlsx", "xls", "html", "otro"


def formato_de(contenido: bytes) -> str:
    """`xlsx` (zip), `xls` (OLE), `html` (`<html`/`<table` al inicio) u `otro`."""
    if contenido.startswith(MAGIA_ZIP):
        return XLSX
    if contenido.startswith(MAGIA_OLE):
        return XLS
    inicio = contenido[:VENTANA_HTML].lower()
    if any(m in inicio for m in _MARCAS_HTML):
        return HTML
    return OTRO


def grillas_xls(contenido: bytes) -> Grillas:
    """(hoja, filas) de cada hoja de un libro BIFF; celdas vacías y errores quedan en None.
    Si xlrd no puede con el libro (algunos .xls que guardan otros programas traen la tabla de
    textos mal contada y xlrd falla con un `AssertionError`), se reintenta con calamine."""
    try:
        return _grillas_xlrd(contenido)
    except ContenidoExcesivo:
        raise
    except Exception as error:  # noqa: BLE001 - xlrd lanza varios tipos según el daño
        try:
            return _grillas_calamine(contenido)
        except ContenidoExcesivo:
            raise
        except Exception:  # noqa: BLE001 - si calamine tampoco puede, manda el error de xlrd
            raise error from None


def _grillas_xlrd(contenido: bytes) -> Grillas:
    import xlrd  # aquí: solo lo paga quien sube un .xls

    libro = xlrd.open_workbook(file_contents=contenido, on_demand=True)
    try:
        if libro.nsheets > MAX_HOJAS:
            raise ContenidoExcesivo(f"El Excel trae {libro.nsheets} hojas (máximo {MAX_HOJAS}).")
        return [(hoja.name, _filas_xls(hoja)) for hoja in libro.sheets()]
    finally:
        libro.release_resources()


def _filas_xls(hoja: object) -> tuple[Fila, ...]:
    import xlrd

    vacias = (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK, xlrd.XL_CELL_ERROR)
    columnas = min(hoja.ncols, MAX_COLUMNAS)
    filas = (
        tuple(None if c.ctype in vacias or c.value == "" else c.value
              for c in hoja.row_slice(n, 0, columnas))
        for n in range(hoja.nrows)
    )
    return tuple(tope_filas(filas))


def _grillas_calamine(contenido: bytes) -> Grillas:
    from python_calamine import CalamineWorkbook

    libro = CalamineWorkbook.from_filelike(io.BytesIO(contenido))
    try:
        if len(libro.sheet_names) > MAX_HOJAS:
            raise ContenidoExcesivo(f"El Excel trae {len(libro.sheet_names)} hojas (máximo "
                                    f"{MAX_HOJAS}).")
        return [(nombre, tuple(tope_filas(_filas_calamine(libro.get_sheet_by_name(nombre)))))
                for nombre in libro.sheet_names]
    finally:
        libro.close()


def _filas_calamine(hoja: object) -> Iterator[Fila]:
    """Filas desde A1, como las de xlrd: calamine parte en la primera celda con datos
    (`hoja.start`), así que se rellenan las filas y columnas que se salta."""
    fila0, columna0 = hoja.start or (0, 0)
    yield from ((),) * fila0
    for fila in hoja.iter_rows():
        celdas = (None,) * columna0 + tuple(None if v == "" else v for v in fila)
        yield celdas[:MAX_COLUMNAS]


def es_xls_cifrado(contenido: bytes) -> bool:
    """¿El libro BIFF está protegido con contraseña? (xlrd lo dice al abrirlo). Otros daños
    los decide la lectura."""
    import xlrd

    try:
        xlrd.open_workbook(file_contents=contenido, on_demand=True).release_resources()
    except xlrd.XLRDError as e:
        return "encrypt" in str(e).lower()
    except Exception:  # noqa: BLE001 - xlrd lanza varios tipos según el daño
        return False
    return False


def texto_html(contenido: bytes) -> str:
    try:
        return contenido.decode("utf-8-sig")
    except UnicodeDecodeError:
        return contenido.decode("cp1252", errors="replace")


def grillas_html(contenido: bytes) -> Grillas:
    """Una grilla por cada `<table>` del documento (hoja «Tabla N»)."""
    lector = _LectorTablas()
    lector.feed(texto_html(contenido))
    lector.close()
    if len(lector.tablas) > MAX_HOJAS:
        raise ContenidoExcesivo(f"El archivo trae {len(lector.tablas)} tablas (máximo "
                                f"{MAX_HOJAS}).")
    return [(f"Tabla {n}", tuple(tope_filas(t))) for n, t in enumerate(lector.tablas, start=1)]


class _LectorTablas(HTMLParser):
    """Junta el texto de cada celda (`td`/`th`) por fila y tabla; ignora el resto."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tablas: list[list[Fila]] = []
        self._fila: list[object] | None = None
        self._celda: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table":
            self.tablas.append([])
        elif tag == "tr" and self.tablas:
            self._cerrar_fila()
            self._fila = []
        elif tag in ("td", "th") and self._fila is not None:
            self._cerrar_celda()
            self._celda = []

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th"):
            self._cerrar_celda()
        elif tag in ("tr", "table"):
            self._cerrar_fila()

    def handle_data(self, data: str) -> None:
        if self._celda is not None:
            self._celda.append(data)

    def _cerrar_celda(self) -> None:
        if self._celda is not None and self._fila is not None:
            texto = " ".join("".join(self._celda).split())
            if len(self._fila) < MAX_COLUMNAS:
                self._fila.append(texto or None)
        self._celda = None

    def _cerrar_fila(self) -> None:
        self._cerrar_celda()
        if self._fila is not None and self.tablas:
            self.tablas[-1].append(tuple(self._fila))
        self._fila = None
