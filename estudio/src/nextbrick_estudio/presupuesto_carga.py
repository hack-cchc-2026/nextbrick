"""Lectura del presupuesto del estudio: la columna del itemizado y lo que llega por `PUT`.

Sin modelo (es dato crudo): el encabezado se detecta con la misma heurística de `lectura`
(«precio unitario estimado», «P.U. presupuesto», «P.U.», «Total»...). Si el encabezado del
precio dice «UF», los valores se pasan a pesos con la UF del día.
"""

from __future__ import annotations

import math
import tempfile
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path
from typing import Any

from nextbrick_estudio.lectura import MAX_FILAS_ENCABEZADO, Grilla, campo_de, leer_grillas
from nextbrick_estudio.modelos import LineaCruda, Origen, TipoLinea
from nextbrick_estudio.normaliza import normalizar
from nextbrick_estudio.numeros import a_numero, normalizar_texto, normalizar_unidad

MAX_PARTIDAS = 500
MAX_PU_CLP = 1e12
COLUMNAS = ("Se espera una fila de encabezado con «Código» o «Descripción» y el precio "
            "unitario estimado («P.U. presupuesto», en $ o UF).")

Json = dict[str, Any]


class PresupuestoInvalido(ValueError):
    """El presupuesto llegó pero no se puede usar (422)."""


def es_uf(encabezado: object) -> bool:
    return "uf" in normalizar_texto(str(encabezado or "")).split()


def _mapeo(fila: Sequence[object]) -> dict[str, int]:
    mapeo: dict[str, int] = {}
    for i, valor in enumerate(fila):
        campo = campo_de(str(valor)) if valor is not None else None
        if campo and campo not in mapeo:
            mapeo = {**mapeo, campo: i}
    return mapeo


def _encabezado(grilla: Grilla) -> tuple[int, dict[str, int]] | None:
    for n, fila in enumerate(grilla[:MAX_FILAS_ENCABEZADO]):
        mapeo = _mapeo(fila)
        if {"pu", "total"} & mapeo.keys() and {"codigo", "descripcion"} & mapeo.keys():
            return n, mapeo
    return None


def factor_itemizado(nombre_archivo: str, contenido: bytes, uf_clp: float) -> float:
    """1 si la columna de precio del itemizado viene en pesos; la UF si dice «UF»."""
    with tempfile.TemporaryDirectory(prefix="nb-ppto-") as tmp:
        archivo = Path(tmp) / nombre_archivo
        archivo.write_bytes(contenido)
        try:
            grillas = leer_grillas(archivo)
        except Exception:
            return 1.0
    for _, grilla in grillas:
        enc = _encabezado(grilla)
        if enc is not None:
            fila, mapeo = enc
            col = mapeo.get("pu", mapeo.get("total"))
            return uf_clp if es_uf(grilla[fila][col]) else 1.0
    return 1.0


def _celda(fila: Sequence[object], i: int | None) -> object:
    return fila[i] if i is not None and i < len(fila) else None


def _crudas(archivo: Path) -> tuple[tuple[LineaCruda, ...], bool]:
    for hoja, grilla in leer_grillas(archivo):
        enc = _encabezado(grilla)
        if enc is None:
            continue
        n, mapeo = enc
        col_precio = mapeo.get("pu", mapeo.get("total"))
        uf = es_uf(grilla[n][col_precio])
        crudas = []
        for i, fila in enumerate(grilla[n + 1:], start=n + 2):
            codigo = _celda(fila, mapeo.get("codigo"))
            desc = str(_celda(fila, mapeo.get("descripcion")) or codigo or "").strip()
            pu = a_numero(_celda(fila, mapeo.get("pu")))
            total = a_numero(_celda(fila, mapeo.get("total")))
            cantidad = a_numero(_celda(fila, mapeo.get("cantidad")))
            if pu is None and total is not None and cantidad:
                pu = total / cantidad
            if not desc or pu is None:
                continue
            crudas.append(LineaCruda(
                descripcion=desc, unidad=normalizar_unidad(_celda(fila, mapeo.get("unidad"))),
                cantidad=cantidad, pu=pu, total=None, tipo=TipoLinea.PARTIDA,
                origen=Origen(archivo=archivo.name, hoja=hoja, fila=i),
                codigo_declarado=str(codigo).strip() if codigo else None))
        return tuple(crudas), uf
    return (), False


def desde_archivo(nombre_archivo: str, contenido: bytes, recursos: Any,
                  sinonimos: Mapping[str, str], codigos: Collection[str],
                  uf_clp: float) -> tuple[dict[str, float], list[Json]]:
    """P.U. estimado (CLP) por código y las filas que no se usaron (con el porqué)."""
    with tempfile.TemporaryDirectory(prefix="nb-ppto-") as tmp:
        archivo = Path(tmp) / nombre_archivo
        archivo.write_bytes(contenido)
        try:
            crudas, en_uf = _crudas(archivo)
        except Exception as e:
            raise PresupuestoInvalido(f"No se pudo leer {nombre_archivo}: revisa que sea un "
                                      "Excel o un CSV válido.") from e
    if not crudas:
        raise PresupuestoInvalido(f"No se encontró un presupuesto en {nombre_archivo}. {COLUMNAS}")
    if len(crudas) > MAX_PARTIDAS:
        raise PresupuestoInvalido(f"El presupuesto trae {len(crudas)} filas (máximo {MAX_PARTIDAS}).")
    lineas = normalizar(crudas, {**recursos.diccionario, **sinonimos}, recursos.catalogo,
                        None, recursos.config.confianza_minima_codigo)
    factor = uf_clp if en_uf else 1.0
    pus: dict[str, float] = {}
    ignoradas: list[Json] = []
    for l in lineas:
        fila = {"fila": l.cruda.origen.fila, "texto": l.cruda.descripcion}
        if not l.comparable:
            ignoradas.append({**fila, "motivo": "sin código NextBrick confiable"})
        elif l.codigo not in codigos:
            ignoradas.append({**fila, "codigo": l.codigo, "motivo": "no está en el itemizado"})
        elif not l.cruda.pu or l.cruda.pu <= 0:
            ignoradas.append({**fila, "codigo": l.codigo, "motivo": "precio no positivo"})
        else:
            pus = {**pus, l.codigo: round(l.cruda.pu * factor, 2)}
    if not pus:
        raise PresupuestoInvalido(f"{nombre_archivo} no trae precios para partidas del "
                                  "itemizado de esta licitación.")
    return pus, ignoradas


def desde_json(cuerpo: Any, codigos: Collection[str]) -> dict[str, float]:
    """`[{codigo, pu_estimado_clp}]`. Estricto: cualquier fila inválida rechaza todo.
    Una lista vacía vale: borra lo cargado (vuelve al presupuesto de base)."""
    if not isinstance(cuerpo, list):
        raise PresupuestoInvalido("Se espera una lista [{codigo, pu_estimado_clp}].")
    if len(cuerpo) > MAX_PARTIDAS:
        raise PresupuestoInvalido(f"Máximo {MAX_PARTIDAS} partidas.")
    pus: dict[str, float] = {}
    errores: list[str] = []
    for i, fila in enumerate(cuerpo):
        codigo = fila.get("codigo") if isinstance(fila, dict) else None
        pu = fila.get("pu_estimado_clp") if isinstance(fila, dict) else None
        if not isinstance(codigo, str) or codigo.strip() not in codigos:
            errores.append(f"fila {i}: código {codigo!r} no está en el itemizado")
        elif (isinstance(pu, bool) or not isinstance(pu, (int, float)) or not math.isfinite(pu)
              or not 0 < pu < MAX_PU_CLP):
            errores.append(f"fila {i}: pu_estimado_clp debe ser un número mayor que 0")
        else:
            pus = {**pus, codigo.strip(): float(pu)}
    if errores:
        raise PresupuestoInvalido("; ".join(errores[:10]))
    return pus
