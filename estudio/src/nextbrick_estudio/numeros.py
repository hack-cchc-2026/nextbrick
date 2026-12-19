"""Conversión de números y textos tal como vienen en cotizaciones chilenas."""

from __future__ import annotations

import re
import statistics
import unicodedata
from collections.abc import Iterable

_NO_NUMERICO = re.compile(r"[^0-9,.\-]")
_MILES_CHILENO = re.compile(r"-?\d{1,3}(\.\d{3})+")
_CIERRE_CHILENO = re.compile(r"(?<=\d)[.\-]+$")  # «$ 1.234.567.-»: el «.-» que cierra el monto
# «1,2 MM» = 1.200.000: solo un monto solo («$ 42,5 MM»), nunca un texto como «PVC 110 MM».
_MILLONES = re.compile(r"\$?\s*\d[\d.,]*\s*MM\.?")


def a_numero(valor: object) -> float | None:
    """'1.234,50', '$ 12.892.890', '$ 1.234.567.-', '1,2 MM', 912 o '' → float o None (sin
    dato, nunca cero)."""
    if valor is None or isinstance(valor, bool):
        return None
    if isinstance(valor, (int, float)):
        return float(valor)
    crudo = str(valor).strip()
    texto = _CIERRE_CHILENO.sub("", _NO_NUMERICO.sub("", crudo))
    if not texto or texto in {"-", ",", "."}:
        return None
    numero = _a_float(texto)
    return numero * 1_000_000 if numero is not None and _MILLONES.fullmatch(crudo) else numero


def _a_float(texto: str) -> float | None:
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    elif _MILES_CHILENO.fullmatch(texto):
        texto = texto.replace(".", "")
    try:
        return float(texto)
    except ValueError:
        return None


def sin_tildes(texto: str) -> str:
    descompuesto = unicodedata.normalize("NFD", texto)
    return "".join(c for c in descompuesto if unicodedata.category(c) != "Mn")


def normalizar_texto(texto: str) -> str:
    """Minúsculas, sin tildes, diámetros y espacios unificados: la llave del diccionario."""
    t = sin_tildes(str(texto).lower())
    t = re.sub(r"[ø∅]\s*", "d=", t)
    t = re.sub(r"\bd\s*=\s*", "d=", t)
    t = re.sub(r"(\d+)\s*mm\b", r"\1", t)
    t = re.sub(r"[^a-z0-9=.]+", " ", t)
    t = re.sub(r"(?<![0-9])\.|\.(?![0-9])", " ", t)
    return re.sub(r"\s+", " ", t).strip()


_UNIDADES = {
    "m": "m", "ml": "m", "mt": "m", "mts": "m", "m.l": "m", "mtl": "m", "metro": "m", "metros": "m",
    "m2": "m2", "m²": "m2", "mt2": "m2", "mts2": "m2",
    "m3": "m3", "m³": "m3", "mt3": "m3", "mts3": "m3",
    "un": "un", "u": "un", "ud": "un", "und": "un", "unid": "un", "c/u": "un", "cu": "un",
    "nro": "un", "unidad": "un", "uni": "un", "unidades": "un", "uds": "un", "nº": "un", "n°": "un",
    "kg": "kg", "kgs": "kg", "kilo": "kg",
    "gl": "gl", "glb": "gl", "global": "gl", "gb": "gl",
}


def normalizar_unidad(unidad: object) -> str | None:
    """Lleva la unidad al vocabulario único {m, m2, m3, un, kg, gl}; None si no se reconoce.
    «ml» es metro lineal (no mililitro). «ton» y «día» quedan sin traducir a propósito: no hay
    unidad canónica equivalente y pasarlas a kg o a global cambiaría la cantidad."""
    if unidad is None:
        return None
    clave = sin_tildes(str(unidad).strip().lower()).rstrip(".")
    return _UNIDADES.get(clave)


def mediana(valores: Iterable[float]) -> float | None:
    lista = [v for v in valores if v is not None]
    return statistics.median(lista) if lista else None


def delta_pct(valor: float, referencia: float) -> float | None:
    if not referencia:
        return None
    return round((valor - referencia) / referencia * 100, 1)
