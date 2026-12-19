"""Lectura tolerante de planillas de histórico (CSV o Excel) que sube una constructora.

Lo común a precios y proveedores: validar el archivo, encontrar la fila de encabezado por
palabras clave y convertir fechas, regiones y RUT tal como vienen en planillas chilenas.
Nada aquí decide qué se carga: solo traduce celdas a valores o a `None` (sin dato).
"""

from __future__ import annotations

import csv
import re
import tempfile
from collections.abc import Callable, Mapping
from datetime import date, datetime, timedelta
from pathlib import Path

from nextbrick_estudio.lectura import Grilla, leer_grillas, separador_csv
from nextbrick_estudio.numeros import a_numero, normalizar_texto
from nextbrick_estudio.seguridad_archivos import (MAX_COLUMNAS, ContenidoExcesivo,
                                                  ContenidoInvalido, revisar, tope_filas)

EXTENSIONES = (".csv", ".xlsx")
MAX_BYTES = 4 * 1024 * 1024
MAX_FILAS = 5000
MAX_FILAS_ENCABEZADO = 30
FECHA_MINIMA = date(2000, 1, 1)
_EXCEL_EPOCA = date(1899, 12, 30)
_SEPARADORES = (";", "\t", ",")

Columnas = dict[str, int]
Clasificador = Callable[[str], str | None]


class HistoricoInvalido(ValueError):
    """El archivo no sirve como histórico (400)."""


class HistoricoMuyGrande(HistoricoInvalido):
    """Supera `MAX_BYTES` (413)."""


class HistoricoIlegible(ValueError):
    """Llegó bien pero no trae una tabla reconocible (422)."""


def validar_archivo(nombre: str | None, contenido: bytes) -> str:
    """Devuelve la extensión validada. Lanza `HistoricoInvalido` o `HistoricoMuyGrande`."""
    extension = Path((nombre or "").replace("\\", "/")).suffix.lower()
    if extension not in EXTENSIONES:
        raise HistoricoInvalido(
            f"Formato no admitido ({extension or 'sin extensión'}). Sube un archivo csv o xlsx.")
    if not contenido:
        raise HistoricoInvalido("El archivo viene vacío.")
    if len(contenido) > MAX_BYTES:
        raise HistoricoMuyGrande(
            f"El archivo pesa más de {MAX_BYTES // (1024 * 1024)} MB. Divídelo en partes.")
    try:
        revisar(extension, contenido)
    except ContenidoExcesivo as e:
        raise HistoricoMuyGrande(str(e)) from e
    except ContenidoInvalido as e:
        raise HistoricoInvalido(str(e)) from e
    return extension


def _decodificar(contenido: bytes) -> str:
    """UTF-8 (con o sin BOM); si no, Windows-1252, como exporta Excel en Chile."""
    try:
        return contenido.decode("utf-8-sig")
    except UnicodeDecodeError:
        return contenido.decode("cp1252", errors="replace")


def _separador(lineas: list[str]) -> str:
    """El que da columnas parejas (`lectura.separador_csv`: no se confunde con las comas de
    una descripción en un CSV con «;»); si ninguno convence, el más frecuente en las primeras
    líneas (`;` gana empates: Excel en Chile)."""
    parejo = separador_csv(lineas)
    if parejo is not None:
        return parejo
    muestra = "\n".join(lineas[:MAX_FILAS_ENCABEZADO])
    return max(_SEPARADORES, key=muestra.count)


def grilla_csv(contenido: bytes) -> Grilla:
    lineas = _decodificar(contenido).splitlines()
    filas = csv.reader(lineas, delimiter=_separador(lineas))
    return tuple(tuple(f[:MAX_COLUMNAS]) for f in tope_filas(filas))


def grillas(extension: str, contenido: bytes) -> list[tuple[str | None, Grilla]]:
    """Lee las hojas del archivo (una sola grilla si es CSV). Lanza `HistoricoIlegible` o, si
    trae demasiadas filas u hojas, `HistoricoMuyGrande`."""
    try:
        return _grillas(extension, contenido)
    except ContenidoExcesivo as e:
        raise HistoricoMuyGrande(str(e)) from e


def _grillas(extension: str, contenido: bytes) -> list[tuple[str | None, Grilla]]:
    if extension == ".csv":
        try:
            return [(None, grilla_csv(contenido))]
        except csv.Error as e:
            raise HistoricoIlegible("No se pudo leer el CSV: revisa el separador (; o ,).") from e
    with tempfile.TemporaryDirectory(prefix="nb-historico-") as tmp:
        ruta = Path(tmp) / f"historico{extension}"
        ruta.write_bytes(contenido)
        try:
            return leer_grillas(ruta)
        except ContenidoExcesivo:
            raise
        except Exception as e:  # noqa: BLE001 - xlsx dañado, CSV sin separador, otra codificación
            raise HistoricoIlegible(
                "No se pudo leer el archivo: revisa que sea un Excel o un CSV (UTF-8, separado "
                "por ; o ,) válido.") from e


def buscar_encabezado(grilla: Grilla, clasificar: Clasificador,
                      requeridas: tuple[frozenset[str], ...]) -> tuple[int, Columnas] | None:
    """Primera fila (de las 30 primeras) cuyas columnas cubren cada grupo de `requeridas`."""
    for n, fila in enumerate(grilla[:MAX_FILAS_ENCABEZADO]):
        columnas: Columnas = {}
        for i, valor in enumerate(fila):
            campo = clasificar(str(valor)) if valor not in (None, "") else None
            if campo and campo not in columnas:
                columnas = {**columnas, campo: i}
        if all(grupo & columnas.keys() for grupo in requeridas):
            return n, columnas
    return None


def celda(fila: tuple[object, ...], columnas: Mapping[str, int], campo: str) -> object:
    i = columnas.get(campo)
    if i is None or i >= len(fila):
        return None
    valor = fila[i]
    if isinstance(valor, str):
        valor = valor.strip()
        return valor or None
    return valor


def texto(valor: object) -> str | None:
    return None if valor is None else " ".join(str(valor).split()) or None


def fila_vacia(fila: tuple[object, ...]) -> bool:
    return all(v is None or str(v).strip() == "" for v in fila)


def numero(valor: object) -> float | None:
    return a_numero(valor)


# --- fechas ---------------------------------------------------------------

_FORMATOS_FECHA = ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d", "%d.%m.%Y", "%Y-%m", "%m-%Y",
                   "%m/%Y")


def a_fecha(valor: object) -> date | None:
    """`2025-04-15`, `15-04-2025`, `15/04/2025`, `2025-04`, una fecha de Excel o su número."""
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        return _EXCEL_EPOCA + timedelta(days=int(valor)) if 20000 < valor < 80000 else None
    crudo = (texto(valor) or "").split(" ")[0]
    for formato in _FORMATOS_FECHA:
        try:
            return datetime.strptime(crudo, formato).date()
        except ValueError:
            continue
    return None


# --- regiones -------------------------------------------------------------

_ROMANOS = {"xv": "15", "i": "01", "ii": "02", "iii": "03", "iv": "04", "v": "05", "vi": "06",
            "vii": "07", "viii": "08", "ix": "09", "x": "10", "xi": "11", "xii": "12",
            "xiii": "13", "rm": "13", "xiv": "14", "xvi": "16"}
_NOMBRES = {
    "tarapaca": "01", "antofagasta": "02", "atacama": "03", "coquimbo": "04",
    "valparaiso": "05", "ohiggins": "06", "o higgins": "06", "libertador general bernardo ohiggins": "06",
    "libertador general bernardo o higgins": "06", "maule": "07", "biobio": "08", "bio bio": "08",
    "araucania": "09", "la araucania": "09", "los lagos": "10", "aysen": "11", "aisen": "11",
    "magallanes": "12", "metropolitana": "13", "metropolitana de santiago": "13",
    "santiago": "13", "los rios": "14", "arica y parinacota": "15", "arica": "15", "nuble": "16",
}
_PREFIJO_REGION = re.compile(r"^(region|reg)( de| del)?( la)? ")


def a_region(valor: object) -> str | None:
    """`7`, `07`, `VII`, `Maule`, `Región del Maule`, `RM` → código de dos dígitos (`07`)."""
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        return f"{int(valor):02d}" if 1 <= int(valor) <= 16 and valor == int(valor) else None
    t = normalizar_texto(texto(valor) or "").replace("'", "")
    t = _PREFIJO_REGION.sub("", t).strip()
    if t.isdigit():
        return f"{int(t):02d}" if 1 <= int(t) <= 16 else None
    return _ROMANOS.get(t) or _NOMBRES.get(t)


# --- RUT de empresa -------------------------------------------------------

_RUT = re.compile(r"^(\d{6,9})-?([\dK])$")


def _dv(cuerpo: int) -> str:
    suma, factor = 0, 2
    for d in reversed(str(cuerpo)):
        suma += int(d) * factor
        factor = 2 if factor == 7 else factor + 1
    resto = 11 - suma % 11
    return "0" if resto == 11 else "K" if resto == 10 else str(resto)


def normalizar_rut(valor: object) -> str | None:
    """`77707707-7`, `77.707.707-7` o `777077077` → `77.707.707-7`; None si no tiene forma de RUT."""
    limpio = re.sub(r"[.\s]", "", (texto(valor) or "").upper())
    m = _RUT.match(limpio)
    if not m:
        return None
    cuerpo = int(m.group(1))
    return f"{cuerpo:,}".replace(",", ".") + f"-{m.group(2)}"


def rut_valido(rut: str) -> bool:
    """Dígito verificador correcto (módulo 11)."""
    cuerpo, dv = rut.replace(".", "").split("-")
    return _dv(int(cuerpo)) == dv
