"""Revisión de archivos de terceros antes de leerlos (cotizaciones, itemizados, histórico).

Lo que llega por multipart (o por correo) se revisa con código barato antes de abrirlo con
openpyxl, csv o pdfplumber:
  - el contenido calza con la extensión (magic bytes: xlsx = zip `PK`, pdf = `%PDF`; un CSV no
    puede ser binario; un .xls es OLE, o un xlsx o una tabla HTML con la extensión cambiada);
  - un xlsx no es una bomba zip: tope de entradas y de tamaño descomprimido declarado (zipfile
    nunca descomprime más de lo declarado, así que el tope es real);
  - un CSV no trae líneas absurdamente largas;
  - un PDF no trae más páginas de las que tiene sentido mandarle al modelo.
Los lectores además cortan filas y columnas mientras leen (`tope_filas`, `MAX_COLUMNAS`).

`ContenidoInvalido` es un 400 (el archivo no es lo que dice ser); `ContenidoExcesivo` es un 413
(es demasiado grande una vez abierto). El nombre del archivo nunca se usa aquí.
"""

from __future__ import annotations

import io
import logging
import zipfile
from collections.abc import Iterable, Iterator

logger = logging.getLogger("nextbrick.estudio.seguridad_archivos")

MAGIA_ZIP = b"PK\x03\x04"
MAGIA_PDF = b"%PDF-"
# Un .xlsx con contraseña no es un zip: es un contenedor OLE con el libro cifrado adentro, en
# un flujo que se llama «EncryptedPackage» (el nombre va en UTF-16 en el directorio del OLE).
MAGIA_OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
MARCA_CIFRADO = "EncryptedPackage".encode("utf-16-le")
VENTANA_MAGIA_PDF = 1024  # la especificación tolera basura antes del encabezado
MAX_ENTRADAS_ZIP = 2000
MAX_DESCOMPRIMIDO = 80 * 1024 * 1024  # un xlsx de 5 MB legítimo descomprime a mucho menos
MAX_HOJAS = 50
MAX_FILAS = 20_000  # filas con datos por hoja
# Una hoja puede declarar 1.048.576 filas (formato aplicado a la columna entera) y traer 47 con
# datos: tras tantas filas vacías seguidas se deja de leer. Y, para que alternar una fila con
# datos y muchas vacías no sirva para colar una hoja enorme, se recorre a lo más
# `FACTOR_RECORRIDO` veces el tope de filas con datos.
MAX_VACIAS_SEGUIDAS = 2_000
FACTOR_RECORRIDO = 10
MAX_COLUMNAS = 200
MAX_LARGO_LINEA_CSV = 64 * 1024
MAX_PAGINAS_PDF = 40
ENTRADA_LIBRO = "xl/workbook.xml"


class ContenidoInvalido(ValueError):
    """El contenido no calza con la extensión o está dañado (400)."""


class ContenidoExcesivo(ContenidoInvalido):
    """Abierto, el archivo es demasiado grande: bomba zip, filas, páginas (413)."""


def revisar(extension: str, contenido: bytes) -> None:
    """Revisa el contenido según la extensión ya validada (`.xlsx`, `.xls`, `.csv` o `.pdf`)."""
    revisores = {".xlsx": revisar_xlsx, ".xls": revisar_xls, ".csv": revisar_csv,
                 ".pdf": revisar_pdf}
    revisor = revisores.get(extension.lower())
    if revisor is None:
        raise ContenidoInvalido(f"Formato no admitido ({extension or 'sin extensión'}).")
    revisor(contenido)


def revisar_xlsx(contenido: bytes) -> None:
    if contenido.startswith(MAGIA_OLE) and MARCA_CIFRADO in contenido:
        raise ContenidoInvalido(
            "El Excel está protegido con contraseña y no se puede leer. Quítale la contraseña "
            "(Archivo › Información › Proteger libro) y vuelve a subirlo.")
    if not contenido.startswith(MAGIA_ZIP):
        raise ContenidoInvalido(
            "El archivo dice ser Excel (.xlsx) pero su contenido no lo es. Si es un .xls antiguo "
            "o un CSV renombrado, guárdalo como .xlsx o súbelo con su extensión real.")
    try:
        with zipfile.ZipFile(io.BytesIO(contenido)) as libro:
            entradas = libro.infolist()
    except (zipfile.BadZipFile, ValueError, OSError) as e:
        raise ContenidoInvalido("El Excel está dañado: no se pudo abrir.") from e
    if len(entradas) > MAX_ENTRADAS_ZIP:
        raise ContenidoExcesivo(f"El Excel trae demasiadas piezas internas ({len(entradas)}).")
    descomprimido = sum(e.file_size for e in entradas)
    if descomprimido > MAX_DESCOMPRIMIDO:
        logger.warning("xlsx rechazado: %d bytes descomprimidos", descomprimido)
        raise ContenidoExcesivo(
            f"El Excel ocupa más de {MAX_DESCOMPRIMIDO // (1024 * 1024)} MB al abrirlo. "
            "Divídelo o quita hojas que no sean la tabla de precios.")
    if not any(e.filename == ENTRADA_LIBRO for e in entradas):
        raise ContenidoInvalido("El archivo es un zip pero no un Excel (.xlsx) válido.")


def revisar_xls(contenido: bytes) -> None:
    """Un .xls puede ser un libro BIFF (OLE), un .xlsx renombrado (zip) o una tabla HTML que el
    portal exportó «como Excel»: se revisa según lo que de verdad es."""
    from nextbrick_estudio.lectura_formatos import HTML, XLS, XLSX, es_xls_cifrado, formato_de

    formato = formato_de(contenido)
    if formato == XLSX:
        return revisar_xlsx(contenido)
    if formato == HTML:
        if b"\x00" in contenido:
            raise ContenidoInvalido("El archivo dice ser una tabla HTML pero es binario.")
        return None
    if formato != XLS:
        raise ContenidoInvalido(
            "El archivo dice ser Excel (.xls) pero su contenido no lo es. Súbelo con su "
            "extensión real (xlsx, csv o pdf).")
    if MARCA_CIFRADO in contenido or es_xls_cifrado(contenido):
        raise ContenidoInvalido(
            "El Excel está protegido con contraseña y no se puede leer. Quítale la contraseña "
            "(Archivo › Información › Proteger libro) y vuelve a subirlo.")
    return None


def revisar_csv(contenido: bytes) -> None:
    if contenido.startswith(MAGIA_ZIP) or MAGIA_PDF in contenido[:VENTANA_MAGIA_PDF]:
        raise ContenidoInvalido(
            "El archivo dice ser CSV pero es un Excel o un PDF. Súbelo con su extensión real.")
    if b"\x00" in contenido:
        raise ContenidoInvalido("El archivo dice ser CSV pero tiene contenido binario.")
    largo = max((len(l) for l in contenido.splitlines()), default=0)
    if largo > MAX_LARGO_LINEA_CSV:
        raise ContenidoExcesivo(
            f"El CSV trae una línea de más de {MAX_LARGO_LINEA_CSV // 1024} KB: revisa que "
            "tenga saltos de línea entre filas.")


def revisar_pdf(contenido: bytes) -> None:
    if MAGIA_PDF not in contenido[:VENTANA_MAGIA_PDF]:
        raise ContenidoInvalido("El archivo dice ser PDF pero su contenido no lo es.")
    paginas = contar_paginas_pdf(contenido)
    if paginas is not None and paginas > MAX_PAGINAS_PDF:
        raise ContenidoExcesivo(
            f"El PDF trae {paginas} páginas (máximo {MAX_PAGINAS_PDF}). Sube solo la "
            "cotización o mándala en Excel o CSV.")


def contar_paginas_pdf(contenido: bytes) -> int | None:
    """Páginas según el árbol del PDF (`/Count`), sin recorrerlas; None si no se puede leer
    (PDF dañado o cifrado: lo decide la lectura, que ya sabe responder a eso)."""
    try:
        from pdfminer.pdfdocument import PDFDocument
        from pdfminer.pdfparser import PDFParser
        from pdfminer.pdftypes import resolve1

        documento = PDFDocument(PDFParser(io.BytesIO(contenido)))
        paginas = resolve1(resolve1(documento.catalog["Pages"])["Count"])
        return int(paginas)
    except Exception:  # noqa: BLE001 - pdfminer lanza varios tipos según el daño
        logger.info("No se pudo contar las páginas del PDF", exc_info=True)
        return None


def tope_filas[T](filas: Iterable[T], maximo: int = MAX_FILAS) -> Iterator[T]:
    """Deja pasar hasta `maximo` filas con datos (las vacías intermedias pasan y no cuentan);
    con una más, lanza `ContenidoExcesivo`. Tras `MAX_VACIAS_SEGUIDAS` filas vacías seguidas
    deja de leer (las vacías del final no se devuelven), y si recorre más de
    `FACTOR_RECORRIDO × maximo` filas también lanza `ContenidoExcesivo`."""
    con_datos, pendientes = 0, []
    for n, fila in enumerate(filas, start=1):
        if n > maximo * FACTOR_RECORRIDO:
            raise _excesivo(maximo)
        if _fila_vacia(fila):
            pendientes.append(fila)
            if len(pendientes) >= MAX_VACIAS_SEGUIDAS:
                return
            continue
        con_datos += 1
        if con_datos > maximo:
            raise _excesivo(maximo)
        yield from pendientes
        pendientes = []
        yield fila


def _excesivo(maximo: int) -> ContenidoExcesivo:
    return ContenidoExcesivo(
        f"El archivo trae más de {maximo:,} filas".replace(",", ".") + ". Divídelo en partes.")


def _fila_vacia(fila: object) -> bool:
    """Sin ningún valor: todas las celdas None o texto en blanco (una línea vacía de CSV)."""
    if isinstance(fila, str):
        return not fila.strip()
    if isinstance(fila, (tuple, list)):
        return all(v is None or (isinstance(v, str) and not v.strip()) for v in fila)
    return False
