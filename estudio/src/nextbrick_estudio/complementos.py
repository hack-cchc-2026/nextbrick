"""Precios en UF para las partidas de complementación de la extensión CAD.

Las fichas de Vicente (`cad/data/complementos/alternativas.json`) piden códigos que no están en
nuestro itemizado (fundación, paquete térmico, conexión sanitaria, movimiento de tierras). Este
módulo los carga desde `datos/precios_complementos.json`: dato público MINVU/SERVIU donde existe
(`ficticio: false`) y un valor sintético para la demo en el resto (`ficticio: true`).
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from nextbrick_estudio.config import leer_json
from nextbrick_estudio.modelos import PrecioUF


class ErrorComplementos(ValueError):
    """El archivo de precios de complementos no tiene la forma esperada."""


def cargar_complementos(ruta: Path) -> tuple[PrecioUF, ...]:
    """Lee el archivo; si no existe, no hay precios de complementos (el contexto CAD sigue sirviendo)."""
    if not ruta.exists():
        return ()
    datos = leer_json(ruta)
    filas = datos.get("precios") if isinstance(datos, dict) else None
    if not isinstance(filas, list):
        raise ErrorComplementos(f"{ruta.name}: falta la lista «precios»")
    try:
        return tuple(PrecioUF.model_validate({**f, "historia_insuficiente": False}) for f in filas)
    except ValueError as e:
        raise ErrorComplementos(f"{ruta.name}: {e}") from e


def con_complementos(propios: Iterable[PrecioUF],
                     complementos: Iterable[PrecioUF]) -> tuple[PrecioUF, ...]:
    """Los precios del itemizado más los de complementos, sin repetir código y región
    (si ya hay precio histórico para un código en esa región, manda el histórico)."""
    propios = tuple(propios)
    vistos = {(p.codigo_nb, p.region) for p in propios}
    return propios + tuple(c for c in complementos if (c.codigo_nb, c.region) not in vistos)
