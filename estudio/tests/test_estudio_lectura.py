"""Paso 02: lectura de los formatos de la demo y números a la chilena."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import COTIZACIONES, LICITACION_DEMO

from nextbrick_estudio.lectura import (
    leer_cotizacion, leer_grillas, leer_itemizado, mapear_por_heuristica,
)
from nextbrick_estudio.modelos import TipoLinea
from nextbrick_estudio.numeros import a_numero, normalizar_unidad


@pytest.mark.parametrize(("texto", "esperado"), [
    ("1.234,50", 1234.5),
    ("$ 12.892.890", 12892890.0),
    ("2.409", 2409.0),
    ("135.200,00", 135200.0),
    ("0,75", 0.75),
    (912, 912.0),
    ("", None),
    (None, None),
    ("s/i", None),
])
def test_numeros_chilenos(texto: object, esperado: float | None) -> None:
    assert a_numero(texto) == esperado


@pytest.mark.parametrize(("unidad", "esperada"), [
    ("ML", "m"), ("mts", "m"), ("m³", "m3"), ("c/u", "un"), ("Ud", "un"), ("GLB", "gl"),
    ("cajas", None),
])
def test_unidades_al_vocabulario_unico(unidad: str, esperada: str | None) -> None:
    assert normalizar_unidad(unidad) == esperada


@pytest.mark.parametrize(("archivo", "hoja", "fila_encabezado"), [
    ("COT-SC-2026-118.xlsx", "Cotización", 0),   # limpio
    ("COT-RDP-0412.xlsx", "COT 0412", 4),        # filas de título y otros nombres de columna
    ("HN-2291.csv", None, 1),                    # CSV con ; y números chilenos
    ("ppto IS.xlsx", "Presupuesto", 3),          # con GG, utilidades e IVA
    ("AM_presup_v2.xlsx", "Detalle", 0),         # hoja de resumen + detalle por secciones
])
def test_detecta_el_encabezado_en_cada_formato(archivo: str, hoja: str | None,
                                               fila_encabezado: int) -> None:
    grillas = dict(leer_grillas(COTIZACIONES / archivo))
    encontrado = mapear_por_heuristica(grillas[hoja])
    assert encontrado is not None
    fila, mapeo = encontrado
    assert fila == fila_encabezado
    assert {"descripcion", "unidad", "cantidad", "pu", "total"} <= mapeo.keys()


@pytest.mark.parametrize("archivo", [p.name for p in sorted(COTIZACIONES.iterdir())])
def test_cada_cotizacion_cuadra_sin_avisos(archivo: str) -> None:
    lineas, declarado, avisos = leer_cotizacion(COTIZACIONES / archivo)
    partidas = [l for l in lineas if l.tipo in (TipoLinea.PARTIDA, TipoLinea.GLOBAL)]
    assert declarado is not None
    assert avisos == ()
    assert 14 <= len(partidas) <= 15


def test_recargos_e_iva_se_clasifican_y_el_neto_no_lleva_iva() -> None:
    lineas, declarado, _ = leer_cotizacion(COTIZACIONES / "ppto IS.xlsx")
    tipos = {l.descripcion: l.tipo for l in lineas}
    assert tipos["Gastos generales 8%"] == TipoLinea.RECARGO
    assert tipos["Utilidades 7%"] == TipoLinea.RECARGO
    assert tipos["IVA 19%"] == TipoLinea.RECARGO
    assert tipos["Costo directo"] == TipoLinea.SUBTOTAL
    assert tipos["Suministro e instalación de artefactos sanitarios"] == TipoLinea.GLOBAL
    neto = next(l.total for l in lineas if l.descripcion == "Total neto")
    assert declarado == neto


def test_avisa_cuando_cantidad_por_pu_no_da_el_total(tmp_path: Path) -> None:
    archivo = tmp_path / "mala.csv"
    archivo.write_text("Descripcion;Unid;Cantidad;P.U.;Total\nPVC sanitario 110;m;10;1.000;12.000\n",
                       encoding="utf-8")
    _, _, avisos = leer_cotizacion(archivo)
    assert any("cantidad × P.U." in a for a in avisos)


def test_sin_tabla_no_inventa_lineas(tmp_path: Path) -> None:
    archivo = tmp_path / "carta.csv"
    archivo.write_text("Estimados;adjuntamos;nuestra oferta\n", encoding="utf-8")
    lineas, declarado, avisos = leer_cotizacion(archivo)
    assert lineas == () and declarado is None
    assert "No se encontró una tabla" in avisos[0]


def test_mapeador_del_modelo_se_usa_solo_si_falla_la_heuristica(tmp_path: Path) -> None:
    archivo = tmp_path / "raro.csv"
    archivo.write_text("Glosa larga;X;Y;Z;W\nPVC sanitario 110;m;10;1.000;10.000\n", encoding="utf-8")
    llamadas: list[int] = []

    def mapeador(grilla: tuple) -> tuple[int, dict[str, int]]:
        llamadas.append(len(grilla))
        return 0, {"descripcion": 0, "unidad": 1, "cantidad": 2, "pu": 3, "total": 4}

    lineas, _, _ = leer_cotizacion(archivo, mapeador=mapeador)
    assert llamadas  # «Glosa» es descripción pero no hay cantidad: la heurística no basta
    assert lineas[0].cantidad == 10 and lineas[0].pu == 1000


def test_itemizado_lee_codigo_opcional_y_cantidades() -> None:
    lineas = leer_itemizado(LICITACION_DEMO / "itemizado-estudio.xlsx")
    assert len(lineas) == 15
    assert sum(1 for l in lineas if l.codigo_declarado is None) == 2
    assert all(l.pu is None and l.cantidad for l in lineas)
