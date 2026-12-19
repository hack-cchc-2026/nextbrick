"""Paso 02: lectura de los formatos de la demo y números a la chilena."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import COTIZACIONES, LICITACION_DEMO

from nextbrick_estudio.lectura import (
    clasificar, leer_cotizacion, leer_grillas, leer_itemizado, mapear_por_heuristica,
    separador_csv,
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
    # alias de itemizados públicos: «uni», «N°» como unidad, «m.l.» es metro lineal
    ("uni", "un"), ("UNI", "un"), ("unid.", "un"), ("un.", "un"), ("Nº", "un"), ("n°", "un"),
    ("CU", "un"), ("gl.", "gl"), ("mt2", "m2"), ("mts2", "m2"), ("m²", "m2"), ("mL", "m"),
    ("m.l.", "m"), ("Kg", "kg"),
    # sin equivalente canónico: no se inventa una conversión
    ("ton", None), ("día", None),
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


def test_encabezado_sin_cantidad_no_se_adivina_y_dice_que_columnas_espera(tmp_path: Path) -> None:
    """Sin modelo: «Glosa» es descripción pero falta la cantidad; el aviso dice qué se espera."""
    archivo = tmp_path / "raro.csv"
    archivo.write_text("Glosa larga;X;Y;Z;W\nPVC sanitario 110;m;10;1.000;10.000\n", encoding="utf-8")
    lineas, declarado, avisos = leer_cotizacion(archivo)
    assert lineas == () and declarado is None
    assert "cantidad" in avisos[0] and "precio unitario o total" in avisos[0]


def test_itemizado_lee_codigo_opcional_y_cantidades() -> None:
    lineas = leer_itemizado(LICITACION_DEMO / "itemizado-estudio.xlsx")
    assert len(lineas) == 15
    assert sum(1 for l in lineas if l.codigo_declarado is None) == 2
    assert all(l.pu is None and l.cantidad for l in lineas)


_CSV_TILDES = ("Descripción;Unidad;Cantidad;P.U.;Total\n"
               "Cerámica muros baño;m2;10;1.000;10.000\nPuerta acceso Ñandú;un;2;50.000;100.000\n")


def test_csv_guardado_por_excel_en_windows_latin1_se_lee_con_tildes(tmp_path: Path) -> None:
    archivo = tmp_path / "windows.csv"
    archivo.write_bytes(_CSV_TILDES.encode("cp1252"))
    lineas, _, _ = leer_cotizacion(archivo)
    assert [l.descripcion for l in lineas] == ["Cerámica muros baño", "Puerta acceso Ñandú"]


def test_csv_con_membrete_mas_angosto_que_la_tabla_detecta_el_separador(tmp_path: Path) -> None:
    """Sin relleno de columnas (otras herramientas no lo ponen): Sniffer se rinde."""
    archivo = tmp_path / "angosto.csv"
    archivo.write_text("CONSTRUCTORA EJEMPLO SPA\nRUT 76.000.000-0\n\n" + _CSV_TILDES,
                       encoding="utf-8")
    lineas, _, _ = leer_cotizacion(archivo)
    assert [(l.cantidad, l.total) for l in lineas] == [(10.0, 10000.0), (2.0, 100000.0)]


# Modelado en estudio/ejemplos/reales/892-2-LE25 y 1237849-9-LR25: separado por «;» y con
# descripciones largas llenas de comas (más comas que puntos y comas en la muestra).
_DESC_CON_COMAS = ("Reparar puerta de reja, reforzar laterales de cerco, puerta con diagonales, "
                   "malla en marco metálico, pintura anticorrosiva, limpieza, retiro de escombros")
_CSV_PUNTO_Y_COMA_CON_COMAS = (
    "Oferta económica · 892-2-LE25 · Oferente · RUT XX.XXX.XXX-X;;;;;;\n"
    "Ítem;Descripción;Unidad;Cantidad;Precio unitario;Total;Detalle del oferente\n"
    + "".join(f"{n};{n}.1 {_DESC_CON_COMAS};gl;1;{n}00000;{n}00000;Según EETT, visto en terreno\n"
              for n in range(1, 6))
    + ";TOTAL NETO;;;;1500000;\n"
)


def test_csv_con_punto_y_coma_y_comas_en_la_descripcion_elige_punto_y_coma(
        tmp_path: Path) -> None:
    archivo = tmp_path / "cot-comas.csv"
    archivo.write_text(_CSV_PUNTO_Y_COMA_CON_COMAS, encoding="utf-8")
    lineas, declarado, avisos = leer_cotizacion(archivo)
    partidas = [l for l in lineas if l.tipo == TipoLinea.GLOBAL]
    assert len(partidas) == 5 and partidas[0].descripcion.endswith("retiro de escombros")
    assert declarado == 1500000.0 and avisos == ()


@pytest.mark.parametrize("separador", [";", ",", "\t", "|"])
def test_separador_csv_reconoce_cada_candidato(separador: str) -> None:
    filas = [["Descripción", "Unidad", "Cantidad", "Total"],
             ["Hormigón H25, bombeado", "m3", "10", "100"],
             ["Moldaje; muros", "m2", "5", "50"]]
    texto = "\n".join(separador.join(f'"{c}"' for c in f) for f in filas)
    assert separador_csv(texto.splitlines()) == separador


def test_itemizado_con_partidas_valor_neto_no_las_toma_por_subtotal(tmp_path: Path) -> None:
    """Modelado en estudio/ejemplos/reales/2490-109-LR24: cada línea de la licitación se llama
    «VALOR NETO REPARACIÓN VEREDAS LÍNEA n…» y trae unidad y cantidad."""
    archivo = tmp_path / "itemizado.csv"
    archivo.write_text(
        "Itemizado · REPARACIÓN DE VEREDAS · 2490-109-LR24;;;\n"
        "Código;Descripción;Unidad;Cantidad\n"
        "NB-RL-L15-001;VALOR NETO REPARACIÓN VEREDAS LINEA 1: UNIDAD VECINAL N°2;gl;1\n"
        "NB-RL-L15-002;VALOR NETO REPARACIÓN VEREDAS LINEA 2: UNIDAD VECINAL N°5;gl;1\n",
        encoding="utf-8")
    lineas = leer_itemizado(archivo)
    assert len(lineas) == 2
    assert all(l.tipo != TipoLinea.SUBTOTAL for l in lineas)


@pytest.mark.parametrize(("descripcion", "unidad", "cantidad"), [
    ("VALOR NETO", None, None),
    ("Total neto", None, None),
    ("Subtotal obra gruesa", None, None),
    ("Valor neto oferta", "gl", None),
])
def test_fila_de_totales_sin_cantidad_o_unidad_sigue_siendo_subtotal(
        descripcion: str, unidad: str | None, cantidad: float | None) -> None:
    assert clasificar(descripcion, unidad, cantidad, None, 1000.0) == TipoLinea.SUBTOTAL


@pytest.mark.parametrize(("texto", "esperado"), [
    ("$ 1.234.567.-", 1234567.0),
    ("1.234.567.-", 1234567.0),
    ("$ 88.413.-", 88413.0),
    ("1.500-", 1500.0),
    ("-1.500", -1500.0),
    ("1,2 MM", 1200000.0),
    ("$ 42,5 MM", 42500000.0),
    ("3 MM", 3000000.0),
])
def test_montos_escritos_a_la_chilena(texto: str, esperado: float) -> None:
    assert a_numero(texto) == esperado
