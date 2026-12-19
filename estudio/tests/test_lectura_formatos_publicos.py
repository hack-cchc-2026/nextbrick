"""Formatos que publican los organismos públicos: .xls (BIFF, xlsx o HTML renombrado), encabezado
«Ítem» u «OBRAS CIVILES» como descripción, formularios en blanco y libros con una sección por
hoja. Fixtures sintéticos, modelados en la estructura de los formularios reales."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
import xlwt
from conftest import LICITACION
from fastapi import FastAPI
from fastapi.testclient import TestClient
from nextbrick_estudio import licitaciones_creadas
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.itemizado_lectura import leer_itemizado
from nextbrick_estudio.lectura import leer_cotizacion, leer_grillas, mapear_por_heuristica
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.modelos import ValorUF
from nextbrick_estudio.seguridad_archivos import MAGIA_OLE, ContenidoInvalido, revisar
from openpyxl import Workbook

BASE = "/api/estudio"
CAMPOS = {"nombre": "Conservación escuela", "obra": "Escuela", "region": "13"}
EJEMPLO_CSV = Path(__file__).resolve().parents[1] / "ejemplos" / "cotizacion-ejemplo.csv"

Filas = list[list[object]]

MEMBRETE: Filas = [[None, "MUNICIPALIDAD FICTICIA"], [None, "FORMULARIO N° 2"], []]
FORMULARIO: Filas = [
    ["Nº", "PARTIDA", "UNID.", "CANT.", "P.U.", "PRECIO TOTAL"],
    ["1.0", "OBRAS PRELIMINARES"],
    ["1.1", "Excavación de zanjas", "m3", 820.0],
    ["1.2", "Relleno compactado de zanjas", "m3", 760.0],
    ["1.3", "Retiro de residuos a botadero autorizado", "m3", 140.0],
]


def _xls(hojas: dict[str, Filas]) -> bytes:
    libro = xlwt.Workbook()
    for nombre, filas in hojas.items():
        hoja = libro.add_sheet(nombre)
        for r, fila in enumerate(filas):
            for c, valor in enumerate(fila):
                if valor is not None:
                    hoja.write(r, c, valor)
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def _xlsx(hojas: dict[str, Filas]) -> bytes:
    libro = Workbook()
    libro.remove(libro.active)
    for nombre, filas in hojas.items():
        hoja = libro.create_sheet(nombre)
        for fila in filas:
            hoja.append(fila)
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def _html(filas: Filas) -> bytes:
    cuerpo = "".join("<tr>" + "".join(f"<td>{'' if v is None else v}</td>" for v in f) + "</tr>"
                     for f in filas)
    return f"<html><body><table>{cuerpo}</table></body></html>".encode("cp1252")


def _archivo(tmp_path: Path, nombre: str, contenido: bytes) -> Path:
    ruta = tmp_path / nombre
    ruta.write_bytes(contenido)
    return ruta


@pytest.fixture
def cliente(uf: ValorUF) -> TestClient:
    servicio = crear_servicio_demo(uf=uf)
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None,
                                    limite_subidas=LimitePorIP(maximo=100),
                                    limite_creaciones=LimitePorIP(maximo=100)), prefix=BASE)
    return TestClient(app)


def _crear(cliente: TestClient, nombre: str, contenido: bytes):
    return cliente.post(f"{BASE}/licitaciones", data=CAMPOS,
                        files={"itemizado": (nombre, contenido, "application/vnd.ms-excel")})


# --- 1. .xls ----------------------------------------------------------------------------------


@pytest.mark.parametrize("contenido", [
    _xls({"PRESUPUESTO": MEMBRETE + FORMULARIO}),
    _xlsx({"PRESUPUESTO": MEMBRETE + FORMULARIO}),  # xlsx renombrado a .xls
    _html(MEMBRETE + FORMULARIO),  # tabla HTML que el portal exporta «como Excel»
], ids=["biff", "xlsx-renombrado", "html"])
def test_crear_licitacion_con_itemizado_xls(cliente: TestClient, contenido: bytes) -> None:
    r = _crear(cliente, "FORMULARIO-N°-2.xls", contenido)
    assert r.status_code == 201, r.text
    lic = r.json()
    textos = {p["texto"] for p in lic["itemizado"]} | {d["texto"] for d in lic["dudosas"]}
    assert textos == {"Excavación de zanjas", "Relleno compactado de zanjas",
                      "Retiro de residuos a botadero autorizado"}
    assert lic["avisos_itemizado"] == []


def test_subir_cotizacion_xls(cliente: TestClient) -> None:
    filas = [[c for c in fila.split(";")] for fila in EJEMPLO_CSV.read_text().splitlines()]
    numeros = [[_numero(v) for v in fila] for fila in filas]
    r = cliente.post(f"{BASE}/licitaciones/{LICITACION}/cotizaciones",
                     data={"oferente": "Montajes Quebrada Verde"},
                     files={"archivo": ("cotizacion.xls", _xls({"Oferta": numeros}),
                                        "application/vnd.ms-excel")})
    assert r.status_code == 200, r.text
    assert r.json()["partidas_leidas"] == 15


def _numero(valor: str) -> object:
    try:
        return float(valor.replace(".", "").replace(",", "."))
    except ValueError:
        return valor or None


def test_xls_falso_o_cifrado_da_400() -> None:
    with pytest.raises(ContenidoInvalido, match="xls"):
        revisar(".xls", b"no soy un excel")
    cifrado = MAGIA_OLE + b"\x00" * 64 + "EncryptedPackage".encode("utf-16-le")
    with pytest.raises(ContenidoInvalido, match="contraseña"):
        revisar(".xls", cifrado)
    revisar(".xls", _xls({"Hoja1": FORMULARIO}))  # un .xls de verdad pasa


def test_xls_por_la_api_rechaza_contenido_falso(cliente: TestClient) -> None:
    r = _crear(cliente, "itemizado.xls", b"%PDF-1.4 esto es un pdf")
    assert r.status_code == 400 and ".xls" in r.json()["detail"]


def test_leer_grillas_xls_deja_vacias_en_none(tmp_path: Path) -> None:
    ruta = _archivo(tmp_path, "a.xls", _xls({"Hoja1": FORMULARIO}))
    [(hoja, grilla)] = leer_grillas(ruta)
    assert hoja == "Hoja1"
    assert grilla[1][:3] == ("1.0", "OBRAS PRELIMINARES", None)
    assert grilla[2][3] == 820.0


# --- 2 y 4. descripción sin la palabra «descripción» -------------------------------------------


def test_item_como_descripcion_cuando_trae_texto() -> None:
    grilla = (("N°", "ITEM", "UNIDAD", "CANTIDAD"), ("1.", "OBRAS PREVIAS", None, None),
              ("1.1", "Letrero de obras", "UNIDAD", 1), ("1.2", "Instalación de faenas", "gl", 1))
    assert mapear_por_heuristica(grilla, exige_precio=False) == (
        0, {"unidad": 2, "cantidad": 3, "descripcion": 1, "item": 0})


@pytest.mark.parametrize("encabezado", ["ITEM", "Ítem", "Itém"])
def test_item_sin_unidad_tambien_vale_si_es_texto(encabezado: str) -> None:
    grilla = ((encabezado, "CANT."), ("Excavación de zanjas", 820), ("Relleno de zanjas", 760))
    assert mapear_por_heuristica(grilla, exige_precio=False) == (
        0, {"cantidad": 1, "descripcion": 0})


def test_item_con_codigos_no_es_la_descripcion() -> None:
    con_partida = (("ITEM", "PARTIDAS", "UND.", "CANT."), ("1.1", "Instalación de faenas", "gl", 1),
                   ("1.2", "Letrero de obra", "gl", 1))
    assert mapear_por_heuristica(con_partida, exige_precio=False)[1]["descripcion"] == 1
    solo_codigos = (("ITEM", "UND.", "CANT."), ("1.1", "gl", 1), ("1.2.3", "m2", 4))
    assert mapear_por_heuristica(solo_codigos, exige_precio=False) is None


def test_obras_civiles_entre_numero_y_unidad_es_la_descripcion(cliente: TestClient) -> None:
    filas = MEMBRETE + [["Nº", "OBRAS CIVILES", "UNID", "CANT", None, "P TOTAL"],
                        ["1.0", "OBRAS PRELIMINARES"],
                        ["1.1", "Excavación de zanjas", "M3", 820.0, None, 0.0],
                        ["1.2", "Relleno compactado de zanjas", "M3", 760.0, None, 0.0]]
    r = _crear(cliente, "itemizado.xls", _xls({"ALT 3": filas}))
    assert r.status_code == 201, r.text
    assert r.json()["partidas"] + r.json()["partidas_dudosas"] == 2


# --- 3. formulario en blanco -------------------------------------------------------------------


def test_formulario_en_blanco_crea_la_licitacion_con_aviso(cliente: TestClient) -> None:
    filas = [["Nº", "PARTIDA", "UNID.", "CANT.", "P.U.", "TOTAL"],
             ["1", "OBRAS PRELIMINARES"],
             ["1.1", "Excavación de zanjas", "m3", None],
             ["1.2", "Relleno compactado de zanjas", "m3", "según planos"],
             ["1.3", "Instalación de faenas", "gl", None],
             [None, "TOTAL NETO", "$", None]]
    r = _crear(cliente, "blanco.xlsx", _xlsx({"ppto": filas}))
    assert r.status_code == 201, r.text
    lic = r.json()
    lineas = lic["itemizado"] + lic["dudosas"]
    assert len(lineas) == 3 and all(l["cantidad"] is None for l in lineas)
    assert "3 partida(s)" in lic["avisos_itemizado"][0]


def test_cotizacion_sin_cantidades_ni_precios_sigue_rechazada(tmp_path: Path) -> None:
    filas = [["Descripción", "Unidad", "Cantidad", "P.U."], ["Excavación de zanjas", "m3", None,
                                                             None]]
    lineas, _, avisos = leer_cotizacion(_archivo(tmp_path, "c.xlsx", _xlsx({"c": filas})))
    assert lineas == () and "No se encontró una tabla de precios" in avisos[0]


# --- 5. varias hojas con el mismo encabezado ---------------------------------------------------


def _seccion(letra: str, n: int) -> Filas:
    return [[f"SECCIÓN {letra}"], ["ITEM", "PARTIDA", "UNIDAD", "CANTIDAD", "P.U.", "TOTAL"],
            *[[f"{letra}.{i}", f"Partida {letra} número {i}", "m2", float(i)]
              for i in range(1, n + 1)]]


def test_libro_con_una_seccion_por_hoja_lee_todas(tmp_path: Path) -> None:
    hojas = {"Resumen": [["RESUMEN"], ["Sección", "Total"], ["A", 100]],
             "SECCIÓN A": _seccion("A", 3), "SECCIÓN B": _seccion("B", 4),
             "Otra": [["Descripción", "Unidad", "Cantidad"], ["Partida ajena", "m", 1]]}
    lineas = leer_itemizado(_archivo(tmp_path, "ds49.xlsx", _xlsx(hojas)))
    assert [l.origen.hoja for l in lineas] == ["SECCIÓN A"] * 3 + ["SECCIÓN B"] * 4


def test_tope_de_partidas_explica_las_hojas(cliente: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(licitaciones_creadas, "MAX_PARTIDAS", 5)
    r = _crear(cliente, "ds49.xlsx", _xlsx({"A": _seccion("A", 3), "B": _seccion("B", 3)}))
    assert r.status_code == 422
    assert "6 partidas, sumando 2 hojas" in r.json()["detail"]
