"""Carga del histórico real de la empresa: cambia hallazgos de precio y fichas; borrar vuelve a la demo."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from openpyxl import Workbook

from nextbrick_estudio import historico_lectura as hl
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.modelos import ValorUF

EJEMPLOS = Path(__file__).resolve().parents[1] / "ejemplos"
PRECIOS = EJEMPLOS / "historico-precios-ejemplo.csv"
PROVEEDORES = EJEMPLOS / "historico-proveedores-ejemplo.csv"
API = "/api/estudio"
ELECTRICAS = f"{API}/licitaciones/alto-maule-electricas"
SANITARIAS = f"{API}/licitaciones/mirador-sanitarias"
OHMNIA_LED = ("precio_fuera_de_rango", "Ohmnia", "NB-LUM-LED-018")
OHMNIA_TABLERO = ("precio_fuera_de_rango", "Ohmnia", "NB-TAB-DIS-000")
OHMNIA_FICHA = ("ficha_proveedor", "Ohmnia", None)


def _vistos(cliente: TestClient, base: str) -> set[tuple[str, str, str | None]]:
    return {(h["tipo"], h["oferente_corto"], h["codigo"])
            for h in cliente.get(f"{base}/hallazgos").json()}


def _subir(cliente: TestClient, ruta: str, archivo: Path | tuple[str, bytes],
           modo: str | None = None):
    nombre, contenido = (archivo.name, archivo.read_bytes()) if isinstance(archivo, Path) \
        else archivo
    url = f"{API}/historico/{ruta}" + (f"?modo={modo}" if modo else "")
    return cliente.post(url, files={"archivo": (nombre, contenido)})


def test_cargar_precios_agrega_un_hallazgo_de_precio_sin_tocar_la_otra_licitacion(
        cliente: TestClient) -> None:
    antes_electricas = _vistos(cliente, ELECTRICAS)
    antes_sanitarias = _vistos(cliente, SANITARIAS)
    assert OHMNIA_LED not in antes_electricas

    r = _subir(cliente, "precios", PRECIOS)

    assert r.status_code == 200
    cuerpo = r.json()
    assert (cuerpo["filas_leidas"], cuerpo["filas_cargadas"], cuerpo["n_filas_dudosas"]) == (
        14, 12, 2)
    assert sorted(d["motivo"].split(":")[0] for d in cuerpo["filas_dudosas"]) == [
        "Sin código", "Sin precio unitario válido (mayor que cero)."]
    assert [(c["codigo"], c["region"]) for c in cuerpo["codigos_nuevos_cubiertos"]] == [
        ("NB-ENC-CEN-000", "13"), ("NB-TAB-DIS-000", "13")]
    assert cuerpo["uf_aproximada"] is True
    despues = _vistos(cliente, ELECTRICAS)
    assert despues == antes_electricas | {OHMNIA_LED}
    assert _vistos(cliente, SANITARIAS) == antes_sanitarias

    nuevo = next(h for h in cliente.get(f"{ELECTRICAS}/hallazgos").json()
                 if (h["tipo"], h["oferente_corto"], h["codigo"]) == OHMNIA_LED)
    assert any("Histórico cargado por la empresa" in f["texto"] for f in nuevo["fuentes"])


def test_cargar_proveedor_cambia_su_ficha(cliente: TestClient) -> None:
    assert OHMNIA_FICHA not in _vistos(cliente, ELECTRICAS)

    r = _subir(cliente, "proveedores", PROVEEDORES)

    assert r.status_code == 200
    cuerpo = r.json()
    assert (cuerpo["filas_leidas"], cuerpo["filas_cargadas"], cuerpo["n_filas_dudosas"]) == (
        5, 4, 1)
    ohmnia = next(p for p in cuerpo["proveedores"] if p["rut"] == "77.707.707-7")
    assert (ohmnia["contratos"], ohmnia["ppc"], ohmnia["nuevo"]) == (3, 64.0, False)
    ficha = next(h for h in cliente.get(f"{ELECTRICAS}/hallazgos").json()
                 if h["tipo"] == "ficha_proveedor" and h["oferente_corto"] == "Ohmnia")
    assert ficha["ppc"] == 64.0
    assert {c["obra"] for c in ficha["contratos"]} >= {"Edificio Lircay", "Torre Linares"}


def test_borrar_lo_cargado_vuelve_al_estado_demo_y_reiniciar_no_lo_borra(
        cliente: TestClient) -> None:
    hallazgos_demo = cliente.get(f"{ELECTRICAS}/hallazgos").json()
    ranking_demo = cliente.get(f"{ELECTRICAS}/ranking?preset=equilibrado").json()
    _subir(cliente, "precios", PRECIOS)
    _subir(cliente, "proveedores", PROVEEDORES)

    assert cliente.post(f"{ELECTRICAS}/reiniciar").json() == {"ok": True}
    assert {OHMNIA_LED, OHMNIA_FICHA} <= _vistos(cliente, ELECTRICAS)

    borrado = cliente.delete(f"{API}/historico/cargado").json()

    assert borrado == {"ok": True, "precios_borrados": 12, "proveedores_borrados": 2}
    assert cliente.get(f"{ELECTRICAS}/hallazgos").json() == hallazgos_demo
    assert cliente.get(f"{ELECTRICAS}/ranking?preset=equilibrado").json() == ranking_demo
    resumen = cliente.get(f"{API}/historico").json()
    assert (resumen["precios"]["cargados"], resumen["proveedores"]["cargados"]) == (0, 0)


def test_resumen_separa_demo_de_cargado(cliente: TestClient) -> None:
    _subir(cliente, "precios", PRECIOS)
    _subir(cliente, "proveedores", PROVEEDORES)

    resumen = cliente.get(f"{API}/historico").json()

    precios = resumen["precios"]
    assert (precios["modo"], precios["demo"], precios["cargados"], precios["vigentes"]) == (
        "sumar", 180, 12, 192)
    led = next(f for f in precios["por_codigo_region"]
               if (f["codigo"], f["region"]) == ("NB-LUM-LED-018", "07"))
    assert (led["demo"], led["cargados"], led["suficiente"]) == (5, 7, True)
    origenes = {p["rut"]: p["origen"] for p in resumen["proveedores"]["lista"]}
    assert origenes["77.707.707-7"] == "demo+cargado"
    assert origenes["76.123.456-0"] == "cargado"
    assert origenes["76.808.808-8"] == "demo"


def test_subir_dos_veces_no_duplica_precios(cliente: TestClient) -> None:
    assert _subir(cliente, "precios", PRECIOS).json()["precios_nuevos"] == 12
    assert _subir(cliente, "precios", PRECIOS).json()["precios_nuevos"] == 0
    assert cliente.get(f"{API}/historico").json()["precios"]["cargados"] == 12


def test_modo_reemplazar_deja_solo_lo_cargado(cliente: TestClient) -> None:
    assert OHMNIA_TABLERO in _vistos(cliente, ELECTRICAS)

    r = _subir(cliente, "precios", PRECIOS, modo="reemplazar")

    assert r.status_code == 200
    vistos = _vistos(cliente, ELECTRICAS)
    assert OHMNIA_LED in vistos
    assert OHMNIA_TABLERO not in vistos  # sin el histórico demo no hay tableros de la región 07
    precios = cliente.get(f"{API}/historico").json()["precios"]
    assert (precios["modo"], precios["demo"], precios["vigentes"]) == ("reemplazar", 0, 12)


def test_acepta_excel(cliente: TestClient) -> None:
    libro = Workbook()
    hoja = libro.active
    hoja.append(["Fecha", "Región", "Código", "Descripción", "Unidad", "Precio unitario UF"])
    for dia in (3, 4, 5):
        hoja.append([f"2025-0{dia}-10", "Valparaíso", None, "Centro de enchufe", "un", 0.35])
    contenido = io.BytesIO()
    libro.save(contenido)

    r = _subir(cliente, "precios", ("historico.xlsx", contenido.getvalue()))

    assert r.status_code == 200
    assert r.json()["filas_cargadas"] == 3
    assert r.json()["uf_aproximada"] is False
    assert r.json()["codigos_nuevos_cubiertos"][0]["region"] == "05"


@pytest.mark.parametrize(("archivo", "estado"), [
    (("historico.pdf", b"%PDF-1.4"), 400),
    (("historico.csv", b""), 400),
    (("historico.csv", b"x" * (hl.MAX_BYTES + 1)), 413),
    (("historico.csv", b"hola;mundo\n1;2\n"), 422),
])
def test_rechaza_archivos_invalidos(cliente: TestClient, archivo: tuple[str, bytes],
                                    estado: int) -> None:
    assert _subir(cliente, "precios", archivo).status_code == estado


def test_rechaza_modo_desconocido_y_falta_de_archivo(cliente: TestClient) -> None:
    assert _subir(cliente, "precios", PRECIOS, modo="mezclar").status_code == 400
    assert cliente.post(f"{API}/historico/precios").status_code == 400


def test_si_ninguna_fila_sirve_no_cambia_nada(cliente: TestClient) -> None:
    malo = ("fecha;region;descripcion;precio\n2025-01-01;99;Centro de enchufe;100\n"
            "2099-01-01;07;Centro de enchufe;100\n").encode()

    r = _subir(cliente, "precios", ("malo.csv", malo))

    assert r.status_code == 422
    motivos = [d["motivo"] for d in r.json()["detail"]["filas_dudosas"]]
    assert motivos[0].startswith("Región no reconocida")
    assert motivos[1].startswith("Fecha fuera de rango")
    assert cliente.get(f"{API}/historico").json()["precios"]["cargados"] == 0


def test_precio_en_moneda_equivocada_queda_dudoso(cliente: TestClient) -> None:
    pesos_como_uf = ("fecha;region;descripcion;precio unitario uf\n"
                     "2025-01-01;07;Centro de enchufe;14950\n").encode()

    r = _subir(cliente, "precios", ("uf.csv", pesos_como_uf))

    assert r.status_code == 422
    assert "pesos y UF" in r.json()["detail"]["filas_dudosas"][0]["motivo"]


def test_limite_de_cargas_por_minuto(uf: ValorUF) -> None:
    servicio = crear_servicio_demo(uf=uf)
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, limite_historico=LimitePorIP(maximo=2)),
                       prefix=API)
    cliente = TestClient(app)

    estados = [_subir(cliente, "proveedores", PROVEEDORES).status_code for _ in range(3)]

    assert estados == [200, 200, 429]


@pytest.mark.parametrize(("valor", "esperado"), [
    ("07", "07"), (7, "07"), ("VII", "07"), ("Región del Maule", "07"), ("RM", "13"),
    ("Metropolitana", "13"), ("Ñuble", "16"), ("17", None), ("Narnia", None),
])
def test_region(valor: object, esperado: str | None) -> None:
    assert hl.a_region(valor) == esperado


@pytest.mark.parametrize(("valor", "esperado"), [
    ("76123456-0", "76.123.456-0"), ("76.123.456-0", "76.123.456-0"),
    ("761234560", "76.123.456-0"), ("abc", None),
])
def test_rut(valor: str, esperado: str | None) -> None:
    assert hl.normalizar_rut(valor) == esperado


def test_digito_verificador() -> None:
    assert hl.rut_valido("76.123.456-0")
    assert not hl.rut_valido("11.111.111-2")


@pytest.mark.parametrize("valor", ["2025-04-15", "15-04-2025", "15/04/2025", 45762])
def test_fecha(valor: object) -> None:
    assert hl.a_fecha(valor).isoformat() == "2025-04-15"


def test_una_licitacion_creada_en_la_web_tambien_usa_lo_cargado(cliente: TestClient) -> None:
    itemizado = EJEMPLOS / "itemizado-ejemplo.csv"
    creada = cliente.post(f"{API}/licitaciones", files={"itemizado": (
        itemizado.name, itemizado.read_bytes(), "text/csv")}, data={
        "nombre": "Sanitarias Biobío", "obra": "Edificio Collao", "region": "8",
        "especialidad": "Instalaciones sanitarias"})
    assert creada.status_code == 201, creada.text
    base = f"{API}/licitaciones/{creada.json()['id']}"
    cotizacion = EJEMPLOS / "cotizacion-ejemplo.csv"
    cliente.post(f"{base}/cotizaciones", data={"oferente": "Montajes Quebrada Verde"},
                 files={"archivo": (cotizacion.name, cotizacion.read_bytes(), "text/csv")})
    excavacion = ("precio_fuera_de_rango", "Montajes Quebrada Verde", "NB-EXC-ZAN-000")
    assert excavacion not in {(h["tipo"], h["oferente"], h["codigo"])
                              for h in cliente.get(f"{base}/hallazgos").json()}
    filas = "".join(f"2025-0{m}-01;Biobío;Excavación de zanjas;m3;8.000\n" for m in (2, 3, 4))

    r = _subir(cliente, "precios", (
        "biobio.csv", f"fecha;region;descripcion;unidad;precio unitario\n{filas}".encode()))

    assert r.status_code == 200
    assert excavacion in {(h["tipo"], h["oferente"], h["codigo"])
                          for h in cliente.get(f"{base}/hallazgos").json()}
