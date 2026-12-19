"""RUT chileno con dígito verificador (módulo 11). Los del kit son inventados."""

from __future__ import annotations


def digito_verificador(cuerpo: int) -> str:
    suma, factor = 0, 2
    for d in reversed(str(cuerpo)):
        suma += int(d) * factor
        factor = 2 if factor == 7 else factor + 1
    resto = 11 - suma % 11
    return {11: "0", 10: "K"}.get(resto, str(resto))


def rut(cuerpo: int) -> str:
    """76543210 -> «76.543.210-?» con su dígito verificador."""
    con_puntos = f"{cuerpo:,}".replace(",", ".")
    return f"{con_puntos}-{digito_verificador(cuerpo)}"
