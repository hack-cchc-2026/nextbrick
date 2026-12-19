"""Pistas del nombre del oferente que no vienen del remitente (todo código, sin modelo).

- `proveedor_del_adjunto`: la razón social escrita arriba de la tabla de la cotización (Excel o
  CSV): una celda con etiqueta («Proveedor:», «Razón social:», «Empresa:»…) o una que termina en
  forma legal (SpA, Ltda., S.A., EIRL). Los PDF no se miran (leerlos puede necesitar al modelo).
- `dominio_legible`: el dominio del correo escrito como nombre (`tubosdelsur` -> «Tubos del
  Sur») cuando se puede partir en palabras conocidas; si no, con mayúscula inicial.
- `sin_forma_legal`: «Hidro Norte SpA» -> «Hidro Norte», para compararlo con los conocidos.
"""

from __future__ import annotations

import logging
import re
import tempfile
from functools import lru_cache
from pathlib import Path

from nextbrick_estudio.lectura import leer_grillas, mapear_por_heuristica

logger = logging.getLogger("nextbrick.estudio.oferente_adjunto")

MAX_FILAS_CABECERA = 12  # filas arriba de la tabla donde se busca la razón social
MIN_LARGO, MAX_LARGO = 3, 120
EXTENSIONES = frozenset({".xlsx", ".csv"})

_ETIQUETA = re.compile(  # «Contratista» no: en una cotización suele ser el cliente
    r"^\s*(proveedor|empresa|raz[oó]n\s+social|oferente|subcontratista)\b\s*[:.\-]?\s*(.*)$",
    re.IGNORECASE)
_FORMA_LEGAL = re.compile(
    r"[\s,]+(spa|s\.?p\.?a\.?|ltda\.?|limitada|s\.\s?a\.?|sa|e\.?i\.?r\.?l\.?)\s*$",
    re.IGNORECASE)

# Palabras frecuentes en nombres de contratistas, para partir dominios pegados.
_VOCABULARIO = frozenset("""
    de del la las los el y san santa sur norte oriente poniente centro central austral andes
    andino andina pacifico cordillera valle mar sol rio rios lago monte cerro quebrada verde
    azul blanco roja nuevo nueva gran grupo chile chilena chileno tubos tubo tuberias tuberia
    hidro agua aguas montajes montaje construcciones construccion constructora ingenieria
    servicios instalaciones instala sanitarias sanitaria sanitario electricas electrica
    electrico electro redes red aceros acero metal metales metalurgica maderas madera
    ferreteria comercial industrial industriales obras obra proyectos proyecto termo clima gas
    hormigones hormigon aridos pinturas vidrios ventanas techos pisos ceramicas ingenieros
    asociados contratistas contratista soluciones tecnica tecnicas energia solar luz lumen
    voltaje cables fluidos bombas riego minera mineria puerto costa sierra piedra roca
""".split())
_CONECTORES = frozenset({"de", "del", "la", "las", "los", "el", "y"})


def sin_forma_legal(nombre: str) -> str:
    return _FORMA_LEGAL.sub("", " ".join(nombre.split())).strip(" ,.-")


def _limpio(valor: object) -> str:
    return " ".join(str(valor).split()) if valor is not None else ""


def _candidata(texto: str) -> bool:
    return MIN_LARGO <= len(texto) <= MAX_LARGO and any(c.isalpha() for c in texto)


def _de_etiqueta(fila: list[str]) -> str | None:
    """`Proveedor: Tubos del Sur SpA` en una celda, o la etiqueta y el nombre en la siguiente."""
    for i, celda in enumerate(fila):
        encontrado = _ETIQUETA.match(celda)
        if not encontrado:
            continue
        resto = encontrado.group(2).strip()
        if _candidata(resto):
            return resto
        siguiente = next((c for c in fila[i + 1:] if c), "")
        if _candidata(siguiente):
            return siguiente
    return None


def _de_cabecera(filas: list[list[str]]) -> str | None:
    por_etiqueta = next((n for n in (_de_etiqueta(f) for f in filas) if n), None)
    if por_etiqueta:
        return por_etiqueta
    return next((c for f in filas for c in f if _candidata(c) and _FORMA_LEGAL.search(c)), None)


def proveedor_en_grillas(grillas: list[tuple[str | None, tuple]]) -> str | None:
    """La razón social en las filas de arriba de la tabla (o de cada hoja, si no hay tabla)."""
    for _, grilla in grillas:
        encabezado = mapear_por_heuristica(grilla)
        hasta = encabezado[0] if encabezado else MAX_FILAS_CABECERA
        filas = [[_limpio(c) for c in fila] for fila in grilla[:min(hasta, MAX_FILAS_CABECERA)]]
        nombre = _de_cabecera(filas)
        if nombre:
            return nombre
    return None


def proveedor_del_adjunto(nombre_archivo: str, contenido: bytes) -> str | None:
    """La razón social escrita en la cotización, o None (PDF, ilegible o no aparece).
    `contenido` ya pasó por `subida.validar_contenido`."""
    sufijo = Path(nombre_archivo).suffix.lower()
    if sufijo not in EXTENSIONES:
        return None
    try:
        with tempfile.TemporaryDirectory(prefix="nb-oferente-") as tmp:
            archivo = Path(tmp) / f"adjunto{sufijo}"
            archivo.write_bytes(contenido)
            return proveedor_en_grillas(leer_grillas(archivo))
    except Exception:  # noqa: BLE001 - es solo una pista: si no se puede leer, no hay pista
        logger.info("No se pudo buscar el proveedor en %s", nombre_archivo, exc_info=True)
        return None


_RUT_CABECERA = re.compile(r"\bRUT\b\s*[:.]?\s*(\d{1,2}\.?\d{3}\.?\d{3}-?[\dkK])\b",
                           re.IGNORECASE)


def rut_en_grillas(grillas: list[tuple[str | None, tuple]]) -> str | None:
    """El RUT escrito arriba de la tabla («RUT 76.722.635-7»), con dígito verificador válido."""
    from nextbrick_estudio.historico_lectura import normalizar_rut, rut_valido

    for _, grilla in grillas:
        encabezado = mapear_por_heuristica(grilla)
        hasta = encabezado[0] if encabezado else MAX_FILAS_CABECERA
        for fila in grilla[:min(hasta, MAX_FILAS_CABECERA)]:
            for celda in fila:
                m = _RUT_CABECERA.search(_limpio(celda))
                rut = normalizar_rut(m.group(1)) if m else None
                if rut and rut_valido(rut):
                    return rut
    return None


def rut_del_adjunto(nombre_archivo: str, contenido: bytes) -> str | None:
    """El RUT del oferente escrito en la cotización (xlsx o csv), o None. Sirve cuando la
    cotización llega por correo a una licitación sin invitados: con el RUT se encuentra su
    historial (Archi)."""
    sufijo = Path(nombre_archivo).suffix.lower()
    if sufijo not in EXTENSIONES:
        return None
    try:
        with tempfile.TemporaryDirectory(prefix="nb-rut-") as tmp:
            archivo = Path(tmp) / f"adjunto{sufijo}"
            archivo.write_bytes(contenido)
            return rut_en_grillas(leer_grillas(archivo))
    except Exception:  # noqa: BLE001 - es solo una pista
        logger.info("No se pudo buscar el RUT en %s", nombre_archivo, exc_info=True)
        return None


@lru_cache(maxsize=512)
def _partir(texto: str) -> tuple[str, ...] | None:
    """`tubosdelsur` -> ('tubos', 'del', 'sur'); None si no se puede partir entero."""
    if not texto:
        return ()
    for largo in range(len(texto), 1, -1):  # primero la palabra más larga
        palabra = texto[:largo]
        if palabra in _VOCABULARIO:
            resto = _partir(texto[largo:])
            if resto is not None:
                return (palabra, *resto)
    return None


def _parte_legible(parte: str) -> str:
    palabras = _partir(parte) if parte.isalpha() else None
    if not palabras:
        return parte.capitalize()
    return " ".join(p if p in _CONECTORES and i else p.capitalize()
                    for i, p in enumerate(palabras))


def dominio_legible(raiz: str) -> str:
    """`tubosdelsur` -> «Tubos del Sur»; `aguas-claras` -> «Aguas Claras»; `xyzcorp` ->
    «Xyzcorp» (si no se puede partir, queda entero con mayúscula inicial)."""
    return " ".join(_parte_legible(p) for p in raiz.lower().split("-") if p)
