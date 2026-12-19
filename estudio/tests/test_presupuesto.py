"""Ofertas contra el presupuesto del estudio: demo ficticia, carga, alertas, Excel y PDF."""

from __future__ import annotations

from io import BytesIO

import pdfplumber
import pytest
from conftest import LICITACION
from fastapi import FastAPI
from fastapi.testclient import TestClient
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.historicos import registros_de
from nextbrick_estudio.modelos import ValorUF
from nextbrick_estudio.numeros import mediana
from nextbrick_estudio.pipeline import Recursos
from nextbrick_estudio.repositorio import RepositorioMemoria
from openpyxl import Workbook, load_workbook

BASE = "/api/estudio"
ELECTRICAS = "alto-maule-electricas"
CAMPOS = {"nombre": "Sanitarias Lircay", "obra": "Edificio Lircay", "region": "5"}
CLAVES_LICITACION = {"id", "nombre", "obra", "n_cotizaciones", "pasos", "region", "comuna",
                     "ficticio", "uf_del_dia", "cotizaciones", "adjudicacion"}
CLAVES_RANKING_OFERENTE = {"oferente", "oferente_corto", "ofertado", "ajustado", "puntaje",
                           "posicion_por_precio", "posicion_ajustado", "posicion", "historial",
                           "sin_historia", "por_criterio", "por_pilar"}


@pytest.fixture
def repo() -> RepositorioMemoria:
    return RepositorioMemoria()


@pytest.fixture
def cliente(uf: ValorUF, repo: RepositorioMemoria) -> TestClient:
    servicio = crear_servicio_demo(uf=uf, repo=repo)
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None), prefix=BASE)
    return TestClient(app)


def _ppto(cliente: TestClient, lic: str = LICITACION) -> dict:
    r = cliente.get(f"{BASE}/licitaciones/{lic}/presupuesto")
    assert r.status_code == 200, r.text
    return r.json()


def _cargar(cliente: TestClient, filas: list[dict], lic: str = LICITACION, **headers: str):
    return cliente.put(f"{BASE}/licitaciones/{lic}/presupuesto", json=filas, headers=headers)


@pytest.mark.parametrize("lic", [LICITACION, ELECTRICAS])
def test_demo_trae_presupuesto_ficticio_con_la_regla_de_la_mediana(
        cliente: TestClient, recursos: Recursos, uf: ValorUF, lic: str) -> None:
    lic_json = cliente.get(f"{BASE}/licitaciones/{lic}").json()
    d = _ppto(cliente, lic)
    assert lic_json["presupuesto"] == {"total": d["total"], "origen": "demo_ficticio",
                                       "ficticio": True}
    region = lic_json["region"]
    esperado = 0.0
    for p in d["partidas"]:
        med = mediana(r.precio_uf for r in registros_de(recursos.historicos, p["codigo"], region))
        assert p["pu_estimado_clp"] == round(med * uf.valor_clp)
        esperado += p["pu_estimado_clp"] * p["cantidad"]
    assert d["total"] == round(esperado)
    for o in d["oferentes"]:
        assert o["vs_presupuesto"]["diferencia_clp"] == o["ofertado"] - d["total"]
        assert o["vs_presupuesto"]["diferencia_pct"] == round(
            (o["ofertado"] - d["total"]) / d["total"] * 100, 1)
        assert o["vs_presupuesto_ajustado"]["diferencia_clp"] == o["ajustado"] - d["total"]


def test_ranking_trae_vs_presupuesto_sin_tocar_las_claves_existentes(cliente: TestClient) -> None:
    rk = cliente.get(f"{BASE}/licitaciones/{LICITACION}/ranking").json()
    total = _ppto(cliente)["total"]
    for o in rk["oferentes"]:
        assert CLAVES_RANKING_OFERENTE <= o.keys()
        assert o["vs_presupuesto"]["diferencia_clp"] == o["ofertado"] - total
        assert o["vs_presupuesto"]["diferencia_ajustado_clp"] == o["ajustado"] - total
    lic = cliente.get(f"{BASE}/licitaciones/{LICITACION}").json()
    assert CLAVES_LICITACION <= lic.keys()


def test_desviacion_por_partida_contra_el_pu_estimado(cliente: TestClient) -> None:
    fila = next(p for p in _ppto(cliente)["partidas"] if p["codigo"] == "NB-EXC-ZAN-000")
    for o in fila["oferentes"]:
        if o["estado"] == "partida":
            assert o["desviacion_pct"] == round(
                (o["pu_clp"] - fila["pu_estimado_clp"]) / fila["pu_estimado_clp"] * 100, 1)


def test_cargar_presupuesto_cambia_las_diferencias_y_reiniciar_lo_borra(
        cliente: TestClient) -> None:
    antes = _ppto(cliente)
    fila = next(p for p in antes["partidas"] if p["codigo"] == "NB-EXC-ZAN-000")
    nuevo_pu = fila["pu_estimado_clp"] * 2
    r = _cargar(cliente, [{"codigo": "NB-EXC-ZAN-000", "pu_estimado_clp": nuevo_pu}],
                **{"X-Autor": "NV"})
    assert r.status_code == 200, r.text
    despues = r.json()
    assert despues["total"] == antes["total"] + round(fila["pu_estimado_clp"] * fila["cantidad"])
    assert despues["origen"] == "mixto" and despues["cargado"]["autor"] == "NV"
    assert despues == {**_ppto(cliente), "partidas_cargadas": 1, "ignoradas": []}
    rk = cliente.get(f"{BASE}/licitaciones/{LICITACION}/ranking").json()["oferentes"][0]
    assert rk["vs_presupuesto"]["diferencia_clp"] == rk["ofertado"] - despues["total"]

    eventos = cliente.get(f"{BASE}/licitaciones/{LICITACION}/auditoria").json()
    lista = eventos["eventos"] if isinstance(eventos, dict) else eventos
    evento = next(e for e in lista if e["accion"] == "cargar_presupuesto")
    assert evento["autor"] == "NV" and evento["despues"]["total"] == despues["total"]

    assert cliente.post(f"{BASE}/licitaciones/{LICITACION}/reiniciar").status_code == 200
    assert _ppto(cliente)["total"] == antes["total"]


def test_partida_con_todos_sobre_el_umbral_genera_alerta(cliente: TestClient) -> None:
    assert _ppto(cliente)["alertas_presupuesto"] == []
    r = _cargar(cliente, [{"codigo": "NB-EXC-ZAN-000", "pu_estimado_clp": 10_000}])
    alertas = r.json()["alertas_presupuesto"]
    assert [a["codigo"] for a in alertas] == ["NB-EXC-ZAN-000"]
    assert alertas[0]["desviacion_min_pct"] > r.json()["umbral_alerta_pct"]


def test_carga_invalida_se_rechaza(cliente: TestClient) -> None:
    assert _cargar(cliente, [{"codigo": "NB-NO-EXISTE", "pu_estimado_clp": 1}]).status_code == 422
    assert _cargar(cliente, [{"codigo": "NB-EXC-ZAN-000", "pu_estimado_clp": -5}]).status_code == 422
    assert cliente.put(f"{BASE}/licitaciones/no-existe/presupuesto", json=[]).status_code == 404
    assert cliente.get(f"{BASE}/licitaciones/no-existe/presupuesto").status_code == 404


def test_cargar_presupuesto_desde_excel_en_uf(cliente: TestClient, uf: ValorUF) -> None:
    libro = Workbook()
    libro.active.append(["Código", "Descripción", "P.U. presupuesto UF"])
    libro.active.append(["NB-EXC-ZAN-000", "Excavación de zanjas", 0.5])
    libro.active.append(["NB-XXX", "Partida que no existe", 3])
    salida = BytesIO()
    libro.save(salida)
    r = cliente.put(f"{BASE}/licitaciones/{LICITACION}/presupuesto",
                    files={"archivo": ("ppto.xlsx", salida.getvalue())}, data={"autor": "NV"})
    assert r.status_code == 200, r.text
    fila = next(p for p in r.json()["partidas"] if p["codigo"] == "NB-EXC-ZAN-000")
    assert fila["pu_estimado_clp"] == round(0.5 * uf.valor_clp, 2)
    assert fila["origen"] == "cargado"
    assert r.json()["partidas_cargadas"] == 1 and len(r.json()["ignoradas"]) == 1


def test_licitacion_creada_lee_el_pu_estimado_del_itemizado(cliente: TestClient) -> None:
    csv = ("Código;Descripción;Unidad;Cantidad;Precio unitario estimado\n"
           "NB-EXC-ZAN-000;Excavación de zanjas;m3;100;15000\n"
           "NB-REL-ZAN-000;Relleno compactado de zanjas;m3;50;\n").encode()
    creada = cliente.post(f"{BASE}/licitaciones", data=CAMPOS,
                          files={"itemizado": ("itemizado.csv", csv, "text/csv")})
    assert creada.status_code == 201, creada.text
    lic = creada.json()["id"]
    assert cliente.get(f"{BASE}/licitaciones/{lic}").json()["presupuesto"] == {
        "total": 1_500_000, "origen": "itemizado", "ficticio": False}
    d = _ppto(cliente, lic)
    assert d["partidas_con_presupuesto"] == 1 and d["partidas_itemizado"] == 2


def test_licitacion_creada_sin_columna_no_tiene_presupuesto(cliente: TestClient) -> None:
    csv = "Código;Descripción;Unidad;Cantidad\nNB-EXC-ZAN-000;Excavación;m3;100\n".encode()
    lic = cliente.post(f"{BASE}/licitaciones", data=CAMPOS,
                       files={"itemizado": ("i.csv", csv, "text/csv")}).json()["id"]
    assert cliente.get(f"{BASE}/licitaciones/{lic}").json()["presupuesto"] is None
    assert _ppto(cliente, lic)["total"] is None


def test_excel_incluye_el_presupuesto(cliente: TestClient) -> None:
    d = _ppto(cliente)
    r = cliente.get(f"{BASE}/licitaciones/{LICITACION}/cuadro.xlsx")
    libro = load_workbook(BytesIO(r.content))
    resumen = list(libro["Resumen"].iter_rows(values_only=True))
    enc = next(f for f in resumen if f[0] == "Lugar")
    assert "Dif. vs presupuesto $" in enc and "Lugar" == enc[0] and enc[1] == "Oferente"
    assert any(f[0] == "Presupuesto del estudio" and f[1] == d["total"] for f in resumen)
    partidas = list(libro["Partidas"].iter_rows(values_only=True))
    assert "P.U. presupuesto" in partidas[0]
    col = partidas[0].index("P.U. presupuesto")
    fila = next(f for f in partidas if f[0] == "NB-EXC-ZAN-000")
    esperado = next(p for p in d["partidas"] if p["codigo"] == "NB-EXC-ZAN-000")
    assert fila[col] == esperado["pu_estimado_clp"]


def test_pdf_incluye_una_linea_por_oferente_y_la_alerta(cliente: TestClient) -> None:
    _cargar(cliente, [{"codigo": "NB-EXC-ZAN-000", "pu_estimado_clp": 10_000}])
    r = cliente.get(f"{BASE}/licitaciones/{LICITACION}/informe.pdf")
    with pdfplumber.open(BytesIO(r.content)) as pdf:
        texto = "\n".join(p.extract_text() or "" for p in pdf.pages).replace("\u00a0", " ")
    assert "Contra el presupuesto del estudio" in texto
    assert "Sanitaria Cordillera: ofertado" in texto
    assert "Alerta:" in texto and "NB-EXC-ZAN-000" in texto


def test_herramienta_del_agente_cita_la_diferencia(cliente: TestClient, uf: ValorUF) -> None:
    from nextbrick_estudio.agente_herramientas import Herramientas, resumir
    servicio = crear_servicio_demo(uf=uf, repo=RepositorioMemoria())
    res = Herramientas(servicio).ejecutar("presupuesto", {"licitacion_id": LICITACION,
                                                          "motivo": "ver"})
    cordillera = next(o for o in res["oferentes"] if o["corto"] == "Cordillera")
    assert cordillera["vs_presupuesto"]["diferencia_pct"] == 1.5
    assert "Cordillera 1,5 % sobre" in resumir("presupuesto", res)


def test_quitar_el_presupuesto_con_lista_vacia_lo_deja_sin_cargar(cliente: TestClient) -> None:
    antes = _ppto(cliente)
    assert antes["cargado"] is None
    fila = next(p for p in antes["partidas"] if p["codigo"] == "NB-EXC-ZAN-000")
    _cargar(cliente, [{"codigo": "NB-EXC-ZAN-000", "pu_estimado_clp": fila["pu_estimado_clp"] * 2}],
            **{"X-Autor": "NV"})
    assert _ppto(cliente)["cargado"]["autor"] == "NV"
    quitado = _cargar(cliente, [], **{"X-Autor": "NV"})
    assert quitado.status_code == 200, quitado.text
    assert quitado.json()["cargado"] is None and quitado.json()["partidas_cargadas"] == 0
    despues = _ppto(cliente)
    assert despues["cargado"] is None
    assert (despues["total"], despues["origen"]) == (antes["total"], antes["origen"])
