"""Precios públicos MINVU/SERVIU DS27 y SUBDERE como RESPALDO de los hallazgos.

Solo se muestran: no entran al cálculo de alertas ni al ranking.
Fuente y límites en `estudio/datos/publicos/README.md` (vivienda social, costo directo
sin GG ni utilidades, Zona 1).
"""

from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path
from statistics import median
from typing import Any

from nextbrick_estudio.config import DATOS

CSV_PUBLICOS = DATOS / "publicos" / "precios_publicos.csv"
NOTA = "Precio referencial MINVU/SERVIU DS27 de vivienda social, costo directo sin GG ni utilidades"


def _anio(fecha: str) -> int | None:
    return int(fecha[:4]) if fecha[:4].isdigit() else None


def _fuente(fila: dict[str, str]) -> dict[str, Any]:
    return {
        "region": fila["region"],
        "anio": _anio(fila["fecha"]),
        "uf_unidad": float(fila["precio_uf"]),
        "documento": fila["fuente_texto"],
        "url": fila["fuente_url"],
        "pagina": fila["pagina_o_hoja"],
        "proxy": "proxy" in fila["nota"].lower(),
    }


def _resumen(codigo: str, filas: list[dict[str, str]]) -> dict[str, Any]:
    fuentes = [_fuente(f) for f in filas]
    valores = [f["uf_unidad"] for f in fuentes]
    return {
        "codigo": codigo,
        "unidad": filas[0]["unidad"],
        "min_uf": min(valores),
        "mediana_uf": round(median(valores), 4),
        "max_uf": max(valores),
        "n": len(fuentes),
        "incluye_proxy": any(f["proxy"] for f in fuentes),
        "nota": NOTA,
        "fuentes": fuentes,
    }


@lru_cache(maxsize=4)
def cargar(ruta: Path = CSV_PUBLICOS) -> dict[str, dict[str, Any]]:
    """Resumen por código NB. Si el CSV no está, devuelve vacío (es solo respaldo)."""
    if not ruta.exists():
        return {}
    por_codigo: dict[str, list[dict[str, str]]] = {}
    with ruta.open(encoding="utf-8", newline="") as f:
        for fila in csv.DictReader(f):
            por_codigo.setdefault(fila["codigo_nb"], []).append(fila)
    return {c: _resumen(c, filas) for c, filas in sorted(por_codigo.items())}


def referencia(codigo: str | None) -> dict[str, Any] | None:
    return cargar().get(codigo) if codigo else None


def codigos() -> list[str]:
    return list(cargar())
