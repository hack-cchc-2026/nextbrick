"""Verdad 2: lo que la empresa ya pagó, en UF. También arma `precios_uf` para la extensión CAD."""

from __future__ import annotations

import csv
from collections.abc import Iterable, Sequence
from pathlib import Path

from nextbrick_estudio.modelos import Fuente, PrecioUF, RegistroPrecio
from nextbrick_estudio.numeros import mediana
from nextbrick_estudio.textos import fecha


def cargar_historicos(ruta: Path) -> tuple[RegistroPrecio, ...]:
    with ruta.open(encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    return tuple(
        RegistroPrecio(
            codigo=r["codigo"], region=r["region"].zfill(2), fecha=r["fecha"],
            precio_uf=float(r["precio_uf"]), unidad=r["unidad"], obra=r["obra"],
            fuente=r["fuente"], ficticio=r["ficticio"].strip().lower() == "true",
        )
        for r in filas
        if _es_precio(r["precio_uf"])
    )


def _es_precio(texto: str) -> bool:
    """El CSV de históricos es nuestro: punto decimal. Vacío o no numérico = sin dato."""
    try:
        return float(texto) > 0
    except (TypeError, ValueError):
        return False


def registros_de(historicos: Iterable[RegistroPrecio], codigo: str,
                 region: str) -> tuple[RegistroPrecio, ...]:
    return tuple(r for r in historicos if r.codigo == codigo and r.region == region)


def fuente_de(registro: RegistroPrecio) -> Fuente:
    marca = " (dato sintético)" if registro.ficticio else ""
    return Fuente(texto=f"{registro.fuente} · {registro.obra}, {fecha(registro.fecha)}{marca}")


def precio_uf(codigo: str, unidad: str, region: str, historicos: Sequence[RegistroPrecio],
              min_registros: int) -> PrecioUF:
    registros = registros_de(historicos, codigo, region)
    insuficiente = len(registros) < min_registros
    return PrecioUF(
        codigo_nb=codigo, region=region, unidad=unidad,
        uf_por_unidad=None if insuficiente else round(mediana(r.precio_uf for r in registros), 4),
        n_registros=len(registros), historia_insuficiente=insuficiente,
        fuentes=tuple(fuente_de(r) for r in registros),
        fecha=max((r.fecha for r in registros), default=None),
        ficticio=any(r.ficticio for r in registros),
    )


def precios_uf(codigos_unidades: Iterable[tuple[str, str]], region: str,
               historicos: Sequence[RegistroPrecio], min_registros: int) -> tuple[PrecioUF, ...]:
    return tuple(
        precio_uf(c, u, region, historicos, min_registros) for c, u in codigos_unidades
    )


def precios_referencia_clp(historicos: Sequence[RegistroPrecio], region: str,
                           uf_clp: float) -> dict[str, float]:
    """P.U. de referencia por código (mediana histórica de la región, en CLP de hoy).

    Solo orienta la sugerencia de código de una línea dudosa (paso 03); no compara precios.
    """
    codigos = {r.codigo for r in historicos if r.region == region}
    return {
        c: round(mediana(r.precio_uf for r in registros_de(historicos, c, region)) * uf_clp)
        for c in sorted(codigos)
    }
