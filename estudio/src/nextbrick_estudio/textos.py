"""Textos para personas: plurales, cifras, porcentajes y fechas en español de Chile.

Solo para lo que se lee en pantalla (resúmenes, avisos, motivos). Los campos estructurados
(números, fechas ISO, tipos) no pasan por aquí.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

ZONA_CHILE = "America/Santiago"
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre")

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


def porcentaje_dato(valor: float) -> str:
    """Un dato que puede ser negativo (un «aumento» de obra que en realidad bajó): conserva el
    signo menos: -10.83 → «-10,8 %»; 4.5 → «4,5 %»."""
    return f"{'-' if valor < 0 else ''}{porcentaje(valor)}"


def variacion(valor: float, sube: str = "subió", baja: str = "bajó",
              igual: str = "se mantuvo") -> str:
    """-1.5 → «bajó 1,5 %»; 2 → «subió 2 %»; 0 → «se mantuvo»."""
    if valor == 0:
        return igual
    return f"{sube if valor > 0 else baja} {porcentaje(valor)}"


def frente_al_presupuesto(valor: float | None) -> str:
    """3.2 → «3,2 % sobre»; -1 → «1 % bajo»; 0 → «en el presupuesto»."""
    if not valor:
        return "en el presupuesto"
    return f"{porcentaje(valor)} {'sobre' if valor > 0 else 'bajo'}"


def fecha(valor: str | date | None, hoy: date | None = None) -> str | None:
    """Fecha legible única para textos, como el resto de la app: «2026-12-22» → «22 de diciembre».

    El año va solo si no es el año en curso en Chile («15 de marzo de 2024»). Con hora:
    «22 de diciembre a las 18:00» (una hora con zona se lee en la hora de Chile). `hoy` es para
    las pruebas.

    None (o un texto que no es fecha) se devuelve tal cual, para no perder lo que vino."""
    if valor is None:
        return None
    hoy = hoy or hoy_en_chile()
    if isinstance(valor, datetime):
        return _con_hora(valor, hoy)
    if isinstance(valor, date):
        return _dia(valor, hoy)
    texto = str(valor).strip()
    try:
        if len(texto) <= 10:
            return _dia(date.fromisoformat(texto), hoy)
        return _con_hora(datetime.fromisoformat(texto), hoy)
    except ValueError:
        return texto


def hoy_en_chile() -> date:
    return datetime.now(_zona_chile()).date()


def _zona_chile() -> tzinfo:
    try:
        return ZoneInfo(ZONA_CHILE)
    except ZoneInfoNotFoundError:  # sin base de zonas horarias: la hora de Chile en verano
        return timezone(timedelta(hours=-3))


def _con_hora(f: datetime, hoy: date) -> str:
    if f.tzinfo is not None:
        f = f.astimezone(_zona_chile())
    return f"{_dia(f.date(), hoy)} a las {f.hour:02d}:{f.minute:02d}"


def _dia(d: date, hoy: date) -> str:
    anio = "" if d.year == hoy.year else f" de {d.year}"
    return f"{d.day} de {MESES[d.month - 1]}{anio}"


def a_media_frase(nombre: str) -> str:
    """El nombre de una partida dentro de una frase va con minúscula inicial: «Retiro de residuos»
    → «retiro de residuos». Siglas, códigos y nombres con mayúsculas internas quedan igual
    («PVC sanitario», «F30-1», «AutoCAD»)."""
    primera = nombre.split(" ", 1)[0]
    if not primera or not primera[0].isupper() or _es_sigla_o_codigo(primera):
        return nombre
    return nombre[0].lower() + nombre[1:]


def _es_sigla_o_codigo(palabra: str) -> bool:
    letras = [c for c in palabra if c.isalpha()]
    return (any(c.isdigit() for c in palabra) or len(letras) > 1 and palabra.isupper()
            or any(c.isupper() for c in palabra[1:]))


def tipo_hallazgo(tipo: str) -> str:
    return TIPO_HALLAZGO.get(tipo, tipo.replace("_", " "))


# Resúmenes y pasos guardados por versiones anteriores de la cuadrilla: se leen con el texto de hoy.
_NUM = r"([+-]?\d+(?:\.\d+)?)"


def _presupuesto_viejo(m: re.Match[str]) -> str:
    partes = re.sub(rf" {_NUM}%",
                    lambda x: f" {frente_al_presupuesto(float(x.group(1)))}", m.group(2))
    return f"Frente al presupuesto{m.group(1)}: {partes};"


_RESUMEN_VIEJO = (
    (re.compile(r"Todas las cifras salen de las herramientas\."), FRASE_CIFRAS),
    (re.compile(r"\b(\d+) alertas del paso 04\b"), r"\1 alertas al comparar oferentes"),
    (re.compile(r"\b0 alertas\b"), "ninguna alerta"),
    (re.compile(r"\b1 alertas\b"), "1 alerta"),
    (re.compile(r"\b0 líneas dudosas pendientes"), "ninguna línea dudosa pendiente"),
    (re.compile(r"\b0 líneas dudosas"), "ninguna línea dudosa"),
    (re.compile(r"\b1 líneas dudosas pendientes"), "1 línea dudosa pendiente"),
    (re.compile(r"\b1 líneas dudosas"), "1 línea dudosa"),
    # «+1.5%» y compañía: subió/bajó con coma decimal.
    (re.compile(rf"el total cambió {_NUM}%"),
     lambda m: f"el total {variacion(float(m.group(1)))}"),
    (re.compile(rf" \({_NUM}% vs su versión anterior\)"),
     lambda m: f", que {variacion(float(m.group(1)), 'sube', 'baja', 'no cambia')} "
               "frente a su versión anterior"),
    (re.compile(rf"la más baja es ([^(]+?) \({_NUM}%\)"),
     lambda m: f"la más baja es {m.group(1)}, que queda "
               f"{frente_al_presupuesto(float(m.group(2)))}"),
    (re.compile(rf"partidas cambiaron, total (?:{_NUM}|None)%"),
     lambda m: "partidas cambiaron" + (f" y el total {variacion(float(m.group(1)))}"
                                       if m.group(1) else "")),
    (re.compile(r"Vs presupuesto( \(ficticio\))?: ([^;]*);"), _presupuesto_viejo),
    (re.compile(rf"{_NUM}%(?= de aumento| y \d+ días de atraso)"),
     lambda m: porcentaje_dato(float(m.group(1)))),
)


def resumen_vigente(texto: str | None) -> str | None:
    """Corrige frases, plurales y porcentajes de resúmenes guardados antes de este formato."""
    if not texto:
        return texto
    for patron, cambio in _RESUMEN_VIEJO:
        texto = patron.sub(cambio, texto)
    return texto


def pasos_vigentes(pasos: list[dict] | None) -> list[dict] | None:
    """Los pasos de una corrida guardada, con `resultado_resumido` en el texto de hoy."""
    if not pasos:
        return pasos
    return [{**p, "resultado_resumido": resumen_vigente(p.get("resultado_resumido"))}
            if isinstance(p, dict) else p for p in pasos]


# Unidades del catálogo NextBrick (ya normalizadas por `numeros`) dichas para personas.
_POR_UNIDAD = {"m": "por metro", "m2": "por metro cuadrado", "m3": "por metro cúbico",
               "un": "por unidad", "kg": "por kilo", "gl": "por global"}


def por_unidad(unidad: str | None) -> str:
    """'m' → «por metro»; una unidad desconocida va tal cual («por saco»)."""
    clave = (unidad or "").strip().lower()
    return _POR_UNIDAD.get(clave, f"por {unidad}" if clave else "")


def precio_por_unidad(clp: float, unidad: str | None, uf: float | None = None) -> str:
    """Un precio unitario para personas: en pesos y, si se nombra la UF, junto al peso.

    (52014, 'm', 1.251) → «$52.014 por metro (1,251 UF)»."""
    texto = f"${cifra(clp)} {por_unidad(unidad)}".rstrip()
    return f"{texto} ({cifra(uf, 3)} UF)" if uf is not None else texto
