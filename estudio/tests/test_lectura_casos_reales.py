"""Huecos de lectura encontrados al pasar itemizados públicos reales: formularios sin unidades,
hojas que declaran un millón de filas, .xls que xlrd no abre y la columna de descripción mal
elegida. Fixtures sintéticos, modelados en la estructura de los archivos reales."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
import xlrd
import xlwt
from nextbrick_estudio import seguridad_archivos
from nextbrick_estudio.itemizado_lectura import avisos_itemizado, leer_itemizado
from nextbrick_estudio.lectura import leer_grillas, mapear_por_heuristica
from nextbrick_estudio.seguridad_archivos import ContenidoExcesivo, tope_filas
from openpyxl import Workbook
from openpyxl.styles import Font

Filas = list[list[object]]


def _xlsx(filas: Filas, fila_con_formato: int | None = None) -> bytes:
    libro = Workbook()
    hoja = libro.active
    hoja.title = "PRESUPUESTO"
    for fila in filas:
        hoja.append(fila)
    if fila_con_formato is not None:  # celda vacía con formato: la hoja declara hasta ahí
        hoja.cell(row=fila_con_formato, column=1).font = Font(bold=True)
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def _xls(filas: Filas) -> bytes:
    libro = xlwt.Workbook()
    hoja = libro.add_sheet("PRESUP.")
    for r, fila in enumerate(filas):
        for c, valor in enumerate(fila):
            if valor is not None:
                hoja.write(r, c, valor)
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def _archivo(tmp_path: Path, nombre: str, contenido: bytes) -> Path:
    ruta = tmp_path / nombre
    ruta.write_bytes(contenido)
    return ruta


# --- 1. formulario sin unidades ---------------------------------------------------------------


def test_formulario_sin_unidades_lee_las_partidas_con_aviso(tmp_path: Path) -> None:
    filas = [[None, "ANEXO 8"], [None, "ITEMIZADO"],
             ["ITEM", "DESCRIPCIÓN", "UNIDAD", "CANTIDAD", "P. UNITARIO ($)", "TOTAL ($)"],
             ["1.", "Instalación de faenas"],
             ["2.", "Sellado de imprimación bituminosa"],
             [2.1, "Nivelación y compactación del suelo"],
             [2.2, "Sellado de suelo existente"],
             [3, "Aseo de las obras"],
             [None, "TOTAL"],
             [None, None, "Costo Directo  $", None, "$"],
             [None, "UTILIDADES", "%", None, None, 0],
             [None, "FIRMA REPRESENTANTE LEGAL"]]
    lineas = leer_itemizado(_archivo(tmp_path, "anexo_8.xlsx", _xlsx(filas)))
    assert [l.descripcion for l in lineas] == [
        "Instalación de faenas", "Nivelación y compactación del suelo",
        "Sellado de suelo existente", "Aseo de las obras"]
    assert all(l.unidad is None and l.cantidad is None for l in lineas)
    assert "4 partida(s) del itemizado no traen unidad" in avisos_itemizado(lineas)[0]


def test_con_unidades_los_titulos_sin_unidad_siguen_fuera(tmp_path: Path) -> None:
    filas = [["ITEM", "DESCRIPCIÓN", "UNIDAD", "CANTIDAD"],
             ["1", "OBRAS PRELIMINARES"], ["1.1", "Letrero de obra", "un", None],
             ["1.2", "Aseo de la obra", "m2", None], ["2", "Retiro de escombros", None, None]]
    lineas = leer_itemizado(_archivo(tmp_path, "i.xlsx", _xlsx(filas)))
    assert [l.descripcion for l in lineas] == ["Letrero de obra", "Aseo de la obra"]


# --- 2. hoja que declara un millón de filas ---------------------------------------------------


def test_hoja_con_filas_vacias_declaradas_no_choca_con_el_tope(tmp_path: Path) -> None:
    filas = [["Nº ITEM", "DETALLE ITEM", "UNID.", "CANT."],
             *[[f"1.{i}", f"Partida número {i}", "m2", float(i)] for i in range(1, 48)]]
    contenido = _xlsx(filas, fila_con_formato=seguridad_archivos.MAX_FILAS * 2)
    [(_, grilla)] = leer_grillas(_archivo(tmp_path, "itemizado.xlsx", contenido))
    assert len(grilla) == 48
    assert len(leer_itemizado(_archivo(tmp_path, "itemizado.xlsx", contenido))) == 47


def test_el_tope_cuenta_filas_con_datos_y_sigue_protegiendo() -> None:
    vacias = [(None, " ")] * 3
    assert list(tope_filas([("a",), *vacias, ("b",), *vacias], maximo=2)) == [
        ("a",), *vacias, ("b",)]
    with pytest.raises(ContenidoExcesivo):
        list(tope_filas([("x",)] * 3, maximo=2))
    salteadas = ((("x",) if n % 5 == 0 else (None,)) for n in range(1_000))
    with pytest.raises(ContenidoExcesivo):  # pocas con datos, pero demasiado recorrido
        list(tope_filas(salteadas, maximo=50))


# --- 3. .xls que xlrd no abre -----------------------------------------------------------------


def test_xls_que_xlrd_no_abre_se_lee_con_calamine(tmp_path: Path,
                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    def falla(*_: object, **__: object) -> None:
        raise AssertionError  # lo que lanza xlrd con la tabla de textos mal contada

    filas = [["ANEXO N°13A: PRESUPUESTO GENERAL"], [],
             ["ÍTEM", "PARTIDAS", "UN", "CANT.", "P.U", "TOTAL"],
             ["1.1", "Demolición muro y vereda", "GL", 1.0],
             ["1.2", "Malla acma", "M2", 19.23]]
    ruta = _archivo(tmp_path, "ANEXO.xls", _xls(filas))
    monkeypatch.setattr(xlrd, "open_workbook", falla)
    [(hoja, grilla)] = leer_grillas(ruta)
    assert hoja == "PRESUP." and not any(grilla[1])
    assert grilla[4][:4] == ("1.2", "Malla acma", "M2", 19.23)
    assert [l.descripcion for l in leer_itemizado(ruta)] == ["Demolición muro y vereda",
                                                            "Malla acma"]


# --- 4. qué columna es la descripción ---------------------------------------------------------


def test_descripcion_le_gana_a_partidas() -> None:
    grilla = ((None, "PARTIDAS", "ITEM", "DESCRIPCION", "UNIDAD", "CANTIDAD"),
              (None, "1.- INSTALACION DE FAENAS", "1.1 CONSTRUCCIONES PROVISORIAS"),
              (None, None, "1.1.1", "Oficina de la empresa constructora", "unidad", 1))
    assert mapear_por_heuristica(grilla, exige_precio=False)[1]["descripcion"] == 3


def test_descripcion_sin_titulo_junto_a_la_unidad() -> None:
    grilla = ((None, "ITEM", " ", "UN", "CANTIDAD", "P. UNITARIO", "TOTAL"),
              (None, "1.0", "OBRAS"),
              (None, "1.1", "Retiro de pilares existentes", "UN", 4, None, 0),
              (None, "2.1", "Demolición y excavaciones", "M3", 1.5, None, 0))
    assert mapear_por_heuristica(grilla)[1]["descripcion"] == 2
