"""Nombre corto de un oferente a partir de su razón social (lo que muestran el ranking y las fichas).

«TRANSPORTES LOGISTICOS CONCEPCION LIMITADA» → «Transportes Logísticos Concepción»;
«COMERCIALIZADORA NUEVO DÍA SPA» → «Nuevo Día»; «Térmica Llaima Ltda.» → «Térmica Llaima».
Se quita la forma societaria (SpA, Limitada, Ltda., S.A., EIRL) y el giro genérico del comienzo
(«Comercializadora», «Comercial e»). Solo una razón social escrita toda en mayúsculas pasa a tipo título (con
las tildes de las palabras comunes); la que ya trae mayúsculas y minúsculas queda como viene.
"""

from __future__ import annotations

import re

_SOCIETARIA = re.compile(
    r"[\s,]+(?:s\.?\s?p\.?\s?a\.?|limitada|ltda\.?|s\.\s?a\.?|sa|e\.?\s?i\.?\s?r\.?\s?l\.?"
    r"|y\s+c[ií]a\.?)\s*$", re.IGNORECASE)
_GIRO_INICIAL = re.compile(
    r"^(?:comercializadora|comercializacion|comercialización|comercial)(?:\s+[ey])?\s+",
    re.IGNORECASE)
_MINUSCULAS = frozenset({"de", "del", "la", "las", "los", "y", "e", "el", "en"})
_TILDES = {"logisticos": "logísticos", "logistica": "logística", "concepcion": "concepción",
           "dia": "día", "construccion": "construcción",
           "ingenieria": "ingeniería", "electrica": "eléctrica", "electricos": "eléctricos",
           "comercializacion": "comercialización", "maritima": "marítima", "metalurgica":
           "metalúrgica", "tecnica": "técnica", "termica": "térmica", "quimica": "química",
           "inversion": "inversión", "distribucion": "distribución", "via": "vía"}
_VOCALES = set("aeiouáéíóúü")
# Siglas con vocales que se leen como sigla y no como palabra: quedan en mayúsculas. Las de 4
# letras o menos («OSAN», «EGC») se tratan como sigla cuando son todo el nombre que queda.
_SIGLAS = frozenset({"PROAC", "EGC", "OSAN"})
MAX_SIGLA = 4


def _palabra(token: str, primera: bool) -> str:
    bajo = token.lower()
    if not primera and bajo in _MINUSCULAS:
        return bajo
    if not _VOCALES & set(bajo) or token.upper() in _SIGLAS:  # siglas: «MT», «N&N», «PROAC»
        return token.upper()
    bajo = _TILDES.get(bajo, bajo)
    # mayúscula tras cada separador: «c.vigal» → «C.Vigal»
    return re.sub(r"(^|[.\-&'])(\w)", lambda m: m.group(1) + m.group(2).upper(), bajo)


def _titulo(texto: str) -> str:
    tokens = texto.split()
    if len(tokens) == 1 and len(tokens[0]) <= MAX_SIGLA:  # «OSAN SPA» → «OSAN»
        return tokens[0]
    return " ".join(_palabra(t, i == 0) for i, t in enumerate(tokens))


def nombre_corto(razon_social: str) -> str:
    """Nombre corto para mostrar; si al limpiar no queda nada, la razón social tal cual."""
    original = " ".join(razon_social.split())
    texto = original
    for _ in range(2):  # «… SPA LIMITADA»
        texto = _SOCIETARIA.sub("", texto).strip(" ,.")
    sin_giro = _GIRO_INICIAL.sub("", texto)
    texto = sin_giro if sin_giro.strip() else texto
    if not texto:
        return original
    return _titulo(texto) if texto == texto.upper() else texto
