"""Filas de cada cotización: precios alrededor del P.U. de la organización, con semilla fija.

Solo arma datos (no escribe archivos). Una `Fila` es una línea de precios o una fila de cierre
(costo directo, gastos generales, utilidades, neto, IVA, total).
"""

from __future__ import annotations

import random
from dataclasses import dataclass, replace

from kit_pruebas.modelo import Licitacion, Oferta
from kit_pruebas.partidas import Partida

SEMILLA = 20261219
UF_KIT = 41574.08  # UF de respaldo de `estudio/datos/config.json` (dic-2026): pesos del kit
IVA = 0.19
VARIACION = (0.96, 1.04)  # dispersión normal de cada P.U. alrededor del de la organización

CAPITULOS = {
    "6.1": "Interior de departamentos", "6.3": "Interior de departamentos",
    "6.2": "Servicios comunes y empalme", "6.4": "Servicios comunes y empalme",
    **{i: "Tabiques y cielos" for i in ("4.1", "4.2", "4.3")},
    **{i: "Pavimentos y revestimientos" for i in ("4.4", "4.5", "4.6", "4.7")},
    **{i: "Pinturas" for i in ("4.8", "4.9")},
    **{i: "Puertas y ventanas" for i in ("4.10", "4.11", "4.12")},
    **{i: "Muebles y artefactos" for i in ("4.13", "4.14", "4.15")},
    **{i: "Impermeabilización y otros" for i in ("4.16", "4.17", "4.18", "4.20")},
}


@dataclass(frozen=True)
class Fila:
    texto: str
    total: float
    item: str = ""
    codigo: str = ""
    unidad: str | None = None
    cantidad: float | None = None
    pu: float | None = None
    capitulo: str = ""
    es_linea: bool = True


def _redondear(valor: float, moneda: str, decimales_uf: int = 3) -> float:
    return float(round(valor)) if moneda == "CLP" else round(valor, decimales_uf)


def _pu(pu_uf: float, factor: float, of: Oferta) -> float:
    valor = pu_uf * factor * (UF_KIT if of.moneda == "CLP" else 1.0)
    return _redondear(valor * (1 + IVA) if of.iva != "neto" else valor, of.moneda)


def _texto(p: Partida, of: Oferta) -> str:
    return of.textos.get(p.codigo) or (p.sinonimo if of.estilo == "sinonimo" else p.nombre)


def _linea(p: Partida, of: Oferta, factor: float) -> Fila:
    pu = _pu(p.pu_uf, factor, of)
    cantidad = of.cantidad.get(p.codigo, p.cantidad)
    total = _redondear(cantidad * pu, of.moneda, 2)
    capitulo = CAPITULOS.get(p.item, "")
    if p.codigo in of.globales:  # todo en una línea «gl 1», sin desglose
        return Fila(_texto(p, of), total, p.item, p.codigo, "gl", 1, total, capitulo)
    unidad = of.unidades.get(p.unidad, p.unidad)
    return Fila(_texto(p, of), total, p.item, p.codigo, unidad, cantidad, pu, capitulo)


def lineas(lic: Licitacion, of: Oferta) -> tuple[Fila, ...]:
    """Las líneas de precio tal como las escribe el oferente (con su moneda e IVA)."""
    rng = random.Random(f"{SEMILLA}-{lic.clave}-{of.clave}")
    filas: list[Fila] = []
    for p in lic.partidas:
        factor = (rng.uniform(*VARIACION) * of.nivel * lic.precio_comun.get(p.codigo, 1.0)
                  * of.precio.get(p.codigo, 1.0))
        if p.codigo not in of.omite:
            filas.append(_linea(p, of, factor))
    for n, (texto, unidad, cantidad, pu_uf) in enumerate(of.extra, start=1):
        pu = _pu(pu_uf, 1.0, of)
        filas.append(Fila(texto, _redondear(cantidad * pu, of.moneda, 2), f"A.{n}", "",
                          unidad, cantidad, pu, "Adicionales"))
    if of.error_suma:  # la tercera línea no da cantidad × P.U. (total mal digitado)
        mala = filas[2]
        filas[2] = replace(mala, total=_redondear(mala.total * 1.5, of.moneda, 2))
    return tuple(filas)


def suma_correcta(filas: tuple[Fila, ...], of: Oferta) -> float:
    """Lo que debería sumar el oferente (sin el error de la línea mal multiplicada)."""
    return sum(_redondear((f.cantidad or 0) * (f.pu or 0), of.moneda, 2) for f in filas)


def cierre(filas: tuple[Fila, ...], of: Oferta) -> tuple[Fila, ...]:
    """Filas de cierre: recargos (si hay), neto, IVA y total según cómo declara el IVA."""
    m = of.moneda
    directo = suma_correcta(filas, of)
    salida: list[Fila] = []
    neto = directo
    if of.recargos:
        gg, util = (_redondear(directo * r, m, 2) for r in of.recargos)
        salida += [Fila("Costo directo", directo, es_linea=False),
                   Fila(f"Gastos generales {of.recargos[0]:.0%}", gg, es_linea=False),
                   Fila(f"Utilidades {of.recargos[1]:.0%}", util, es_linea=False)]
        neto = directo + gg + util
    if of.iva == "no_declarado":
        return (*salida, Fila("Total", neto, es_linea=False))
    if of.iva == "incluido":
        sin_iva = _redondear(neto / (1 + IVA), m, 2)
        return (*salida, Fila("Total neto", sin_iva, es_linea=False),
                Fila("IVA 19%", _redondear(neto - sin_iva, m, 2), es_linea=False),
                Fila("Total", neto, es_linea=False))
    iva = _redondear(neto * IVA, m, 2)
    return (*salida, Fila("Total neto", neto, es_linea=False),
            Fila("IVA 19%", iva, es_linea=False), Fila("Total", neto + iva, es_linea=False))


def neto_esperado_clp(filas: tuple[Fila, ...], of: Oferta) -> float:
    """El neto en pesos que debería calcular el backend: líneas escritas + recargos, en CLP y
    sin IVA si el archivo lo declara incluido (si no lo declara, se compara tal como viene)."""
    escrito = sum(f.total for f in filas)
    if of.recargos:
        directo = suma_correcta(filas, of)
        escrito += sum(_redondear(directo * r, of.moneda, 2) for r in of.recargos)
    en_clp = escrito * (UF_KIT if of.moneda == "UF" else 1.0)
    return round(en_clp / (1 + IVA) if of.iva == "incluido" else en_clp)
