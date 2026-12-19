"""Formato de cifras y normalización de textos (sin dependencias)."""

from __future__ import annotations

import math
import re
import unicodedata
from typing import Any


def num_es(x: float | int | None, dec: int = 2, *, miles: bool = True) -> str:
    """Cifra en formato chileno: coma decimal, punto de miles, sin ceros sobrantes.

    >>> num_es(7.5), num_es(3.0), num_es(1234.567), num_es(0.1333, 3)
    ('7,5', '3', '1.234,57', '0,133')
    """
    if x is None:
        return "sin dato"
    if isinstance(x, float) and (math.isnan(x) or math.isinf(x)):
        return "∞" if x > 0 else "sin dato"
    s = f"{x:,.{dec}f}" if miles else f"{x:.{dec}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    if s in ("-0", ""):
        s = "0"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


def m(x: float | None, dec: int = 2) -> str:
    """Metros con unidad: «7,5 m»."""
    return f"{num_es(x, dec)} m"


def m2(x: float | None, dec: int = 1) -> str:
    return f"{num_es(x, dec)} m²"


def pct(x: float | None, dec: int = 1) -> str:
    return "sin dato" if x is None else f"{num_es(100 * x, dec)} %"


def par_es(valor: float, limite: float, dec: int = 2, unidad: str = "m", max_dec: int = 4) -> tuple[str, str]:
    """Dos cifras que se comparan, con decimales suficientes para que se vea la diferencia.

    Si `valor` ≠ `limite` pero a `dec` decimales se ven iguales, se agregan decimales (hasta
    `max_dec`). Así una frase de «no cumple» nunca dice «4 m contra 4 m».

    >>> par_es(3.9996, 4.0)
    ('3,9996 m', '4 m')
    >>> par_es(99.99, 100, 1, "m²")
    ('99,99 m²', '100 m²')
    """
    u = f" {unidad}" if unidad else ""
    d = dec
    while d < max_dec and valor != limite and num_es(valor, d) == num_es(limite, d):
        d += 1
    return f"{num_es(valor, d)}{u}", f"{num_es(limite, d)}{u}"


def falta_es(x: float, dec: int = 2, unidad: str = "m") -> str:
    """Diferencia positiva en palabras: «0,79 m» o, si es muy chica, «menos de 1 cm»."""
    if unidad == "m" and 0 < x < 0.005:
        return "menos de 1 cm" if x >= 0.0005 else "menos de 1 mm"
    if unidad == "m²" and 0 < x < 0.05:
        return "menos de 0,1 m²"
    return f"{num_es(x, dec)} {unidad}".strip()


def lista_es(items: list[str], conj: str = "y") -> str:
    """«A, B y C»."""
    items = [str(i) for i in items]
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return f"{', '.join(items[:-1])} {conj} {items[-1]}"


def normalizar(s: Any) -> str:
    """Minúsculas, sin tildes, separadores como espacio. Para comparar nombres de comunas o claves."""
    if s is None:
        return ""
    s = unicodedata.normalize("NFKD", str(s))
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.lower().replace("'", "").replace("’", "")
    s = re.sub(r"[-_/.,]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def normalizar_zona(s: Any) -> str:
    """Código de zona comparable: «ZH-1» ≈ «zh 1» ≈ «ZH1»."""
    return re.sub(r"[\s\-_.]+", "", normalizar(s)).upper()


_ROMANOS = {
    "I": "01", "II": "02", "III": "03", "IV": "04", "V": "05", "VI": "06", "VII": "07",
    "VIII": "08", "IX": "09", "X": "10", "XI": "11", "XII": "12", "XIII": "13",
    "XIV": "14", "XV": "15", "XVI": "16", "RM": "13",
}

_NOMBRES_REGION = [
    ("arica", "15"), ("tarapaca", "01"), ("antofagasta", "02"), ("atacama", "03"),
    ("coquimbo", "04"), ("valparaiso", "05"), ("metropolitana", "13"), ("santiago", "13"),
    ("higgins", "06"), ("maule", "07"), ("nuble", "16"), ("biobio", "08"), ("bio bio", "08"),
    ("araucania", "09"), ("los rios", "14"), ("los lagos", "10"), ("aysen", "11"),
    ("magallanes", "12"),
]


NOMBRE_REGION = {
    "01": "Tarapacá", "02": "Antofagasta", "03": "Atacama", "04": "Coquimbo", "05": "Valparaíso",
    "06": "O'Higgins", "07": "Maule", "08": "Biobío", "09": "La Araucanía", "10": "Los Lagos", "11": "Aysén",
    "12": "Magallanes", "13": "Metropolitana", "14": "Los Ríos", "15": "Arica y Parinacota", "16": "Ñuble",
}


def region_txt(codigo: str | None) -> str:
    """«07 (Maule)»; el código solo si no se conoce el nombre; «sin dato» si no hay código."""
    if not codigo:
        return "sin dato"
    nombre = NOMBRE_REGION.get(codigo)
    return f"{codigo} ({nombre})" if nombre else codigo


def normalizar_region(r: Any) -> str | None:
    """Código de región de dos dígitos («05»). Acepta 5, «5», «05», «V», «RM» o el nombre."""
    if r is None or isinstance(r, bool):
        return None
    if isinstance(r, (int, float)):
        n = int(r)
        return f"{n:02d}" if 1 <= n <= 16 else None
    s = str(r).strip()
    if re.fullmatch(r"\d{1,2}", s):
        n = int(s)
        return f"{n:02d}" if 1 <= n <= 16 else None
    u = s.upper().replace("REGION", "").replace("REGIÓN", "").strip()
    if u in _ROMANOS:
        return _ROMANOS[u]
    n = normalizar(s)
    for clave, cod in _NOMBRES_REGION:
        if clave in n:
            return cod
    return None


def a_numero(v: Any) -> float | None:
    """Número o None. Acepta «7,5», «7.5», 7.5 y dicts {"valor"|"metros"|"m"|"grados": x}."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        f = float(v)
        return None if math.isnan(f) else f
    if isinstance(v, dict):
        for k in ("valor", "metros", "m", "grados", "numero", "value"):
            if k in v:
                return a_numero(v[k])
        return None
    if isinstance(v, str):
        s = v.strip().replace(" ", "")
        if not s:
            return None
        if "," in s and "." in s:
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", ".")
        try:
            return float(s)
        except ValueError:
            mt = re.search(r"-?\d+(\.\d+)?", s)
            return float(mt.group()) if mt else None
    return None


def a_bool(v: Any) -> bool | None:
    if v is None:
        return None
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return bool(v)
    s = normalizar(v)
    if s in ("si", "true", "verdadero", "1", "yes", "s"):
        return True
    if s in ("no", "false", "falso", "0", "n"):
        return False
    return None
