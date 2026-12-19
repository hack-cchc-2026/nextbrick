"""Textos para personas: plurales, cifras, porcentajes y fechas en español de Chile.

Solo para lo que se lee en pantalla (resúmenes, avisos, motivos). Los campos estructurados
(números, fechas ISO, tipos) no pasan por aquí.
"""

from __future__ import annotations

import re
from datetime import date, datetime

FRASE_CIFRAS = "Todas las cifras vienen de las cotizaciones y los datos cargados."

TIPO_HALLAZGO = {
    "iva_o_moneda": "IVA o moneda", "codigo_dudoso": "código dudoso",
    "cantidad_baja": "cantidad baja", "cantidad_alta": "cantidad alta",
    "omision": "partida omitida", "global_sin_desglose": "global sin desglose",
    "precio_fuera_de_rango": "precio fuera de rango", "exclusion": "exclusión",
    "validez_corta": "validez corta", "anticipo_alto": "anticipo alto",
    "plazo_mayor": "plazo mayor", "ficha_proveedor": "ficha del proveedor",
}


def plural(n: int | float, singular: str, plural_: str | None = None,
           ninguno: str | None = None) -> str:
    """«1 alerta», «3 alertas»; con `ninguno`, el cero se dice en palabras («ninguna alerta»).

    El plural por omisión agrega «s» (o «es» si termina en consonante)."""
    if n == 0 and ninguno is not None:
        return ninguno
    if n == 1:
        return f"1 {singular}"
    forma = plural_ or (singular + ("s" if singular[-1] in "aeiouáéó" else "es"))
    return f"{cifra(n)} {forma}"


def cifra(valor: int | float, decimales: int = 0) -> str:
    """Punto de miles y coma decimal: 198226800 → «198.226.800»; 1.5 (1 decimal) → «1,5»."""
    texto = f"{valor:,.{decimales}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def porcentaje(valor: float) -> str:
    """Magnitud con coma decimal y espacio: -1.5 → «1,5 %» (el signo lo dice la frase)."""
    magnitud = abs(valor)
    return f"{cifra(magnitud, 0 if float(magnitud).is_integer() else 1)} %"


def variacion(valor: float, sube: str = "subió", baja: str = "bajó",
              igual: str = "se mantuvo") -> str:
    """-1.5 → «bajó 1,5 %»; 2 → «subió 2 %»; 0 → «se mantuvo»."""
    if valor == 0:
        return igual
    return f"{sube if valor > 0 else baja} {porcentaje(valor)}"


def fecha(valor: str | date | None) -> str | None:
    """Fecha legible única para textos: «2026-12-22» → «22-12-2026».

    Con hora: «22-12-2026 a las 18:00 h».

    None (o un texto que no es fecha) se devuelve tal cual, para no perder lo que vino."""
    if valor is None or isinstance(valor, date):
        return None if valor is None else _dia(valor)
    texto = str(valor).strip()
    try:
        if len(texto) <= 10:
            return _dia(date.fromisoformat(texto))
        f = datetime.fromisoformat(texto)
    except ValueError:
        return texto
    return f"{_dia(f)} a las {f.hour:02d}:{f.minute:02d} h"


def _dia(d: date) -> str:
    return f"{d.day:02d}-{d.month:02d}-{d.year}"


def tipo_hallazgo(tipo: str) -> str:
    return TIPO_HALLAZGO.get(tipo, tipo.replace("_", " "))


# Resúmenes guardados por versiones anteriores de la cuadrilla: se leen con el texto de hoy.
_RESUMEN_VIEJO = (
    (re.compile(r"Todas las cifras salen de las herramientas\."), FRASE_CIFRAS),
    (re.compile(r"\b(\d+) alertas del paso 04\b"), r"\1 alertas al comparar oferentes"),
    (re.compile(r"\b0 alertas\b"), "ninguna alerta"),
    (re.compile(r"\b1 alertas\b"), "1 alerta"),
    (re.compile(r"\b0 líneas dudosas pendientes"), "ninguna línea dudosa pendiente"),
    (re.compile(r"\b0 líneas dudosas"), "ninguna línea dudosa"),
    (re.compile(r"\b1 líneas dudosas pendientes"), "1 línea dudosa pendiente"),
    (re.compile(r"\b1 líneas dudosas"), "1 línea dudosa"),
)


def resumen_vigente(texto: str | None) -> str | None:
    """Corrige frases y plurales de resúmenes guardados antes de este formato."""
    if not texto:
        return texto
    for patron, cambio in _RESUMEN_VIEJO:
        texto = patron.sub(cambio, texto)
    return texto
