"""La memoria del producto (histórico, fichas, cierres, respaldo) queda consistente.

- Borrar una licitación creada borra su cierre y lo que aportó.
- `GET /historico` cuenta los precios y fichas que suma un cierre.
- Readjudicar a otro oferente borra el cierre del anterior.
- El cierre usa la UF por fecha compartida (`uf_historica`).
- El respaldo lleva versiones de cotización y rondas; uno viejo sin ellas se sigue restaurando.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest
from conftest import LICITACION, sin_uf_historica
from fastapi import FastAPI
from fastapi.testclient import TestClient
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.cierre_api import crear_router_cierre
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.modelos import ValorUF
from nextbrick_estudio.proveedores import clave_proveedor
from nextbrick_estudio.repositorio import RepositorioMemoria
from nextbrick_estudio.servicio import Servicio
from nextbrick_estudio.uf_historica import UFEnFecha

BASE = "/api/estudio"
LIC = f"{BASE}/licitaciones/{LICITACION}"
OFERENTE = "Sanitaria Cordillera"
RUT = "76.111.111-1"
OTRO = "Hidro Norte"
EJEMPLOS = Path(__file__).resolve().parents[1] / "ejemplos"
COTIZACIONES = Path(__file__).resolve().parents[1] / "demo" / LICITACION / "cotizaciones"
CAMPOS = {"nombre": "Sanitarias Edificio Lircay", "obra": "Edificio Lircay", "region": "8"}
MANANA = (date.today() + timedelta(days=2)).isoformat()


@pytest.fixture
def servicio(uf: ValorUF) -> Servicio:
    return crear_servicio_demo(uf=uf, repo=RepositorioMemoria())


def _cliente(servicio: Servicio, uf_en: Any = sin_uf_historica) -> TestClient:
    app = FastAPI()
    app.include_router(crear_router_cierre(lambda: servicio, uf_en=uf_en), prefix=BASE)
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None, llm_respuestas=lambda: None,
                                    limite_subidas=LimitePorIP(maximo=100),
                                    limite_creaciones=LimitePorIP(maximo=100)), prefix=BASE)
    return TestClient(app)


@pytest.fixture
def cliente(servicio: Servicio) -> TestClient:
    return _cliente(servicio)


def _cerrar(cliente: TestClient, lic_url: str = LIC, **extra: Any) -> dict[str, Any]:
    r = cliente.post(f"{lic_url}/cierre", json={
        "monto_final_clp": 1_000_000, "fecha_termino": "2026-11-30", "atraso_dias": 30,
        "ppc": 40, **extra})
    assert r.status_code == 200, r.text
    return r.json()


def _adjudicar(cliente: TestClient, oferente: str, lic_url: str = LIC) -> dict[str, Any]:
    r = cliente.post(f"{lic_url}/adjudicacion", json={"oferente": oferente})
    assert r.status_code == 200, r.text
    return r.json()


def _creada_cerrada(cliente: TestClient) -> tuple[str, str]:
    """(id de la licitación creada y cerrada, clave de la ficha del adjudicado)."""
    lic = cliente.post(f"{BASE}/licitaciones", data=CAMPOS, files={"itemizado": (
        "itemizado.csv", (EJEMPLOS / "itemizado-ejemplo.csv").read_bytes(), "text/csv")}
    ).json()["id"]
    for oferente, archivo in {OTRO: COTIZACIONES / "HN-2291.csv",
                              OFERENTE: COTIZACIONES / "COT-SC-2026-118.xlsx"}.items():
        r = cliente.post(f"{BASE}/licitaciones/{lic}/cotizaciones", data={"oferente": oferente},
                         files={"archivo": (archivo.name, archivo.read_bytes(), "text/csv")})
        assert r.status_code == 200, r.text
    _adjudicar(cliente, OFERENTE, f"{BASE}/licitaciones/{lic}")
    cierre = _cerrar(cliente, f"{BASE}/licitaciones/{lic}")
    return lic, clave_proveedor(cierre["cierre"]["rut"], OFERENTE)


def _contratos(servicio: Servicio, rut: str = RUT) -> list[dict[str, Any]]:
    return (servicio.recursos.proveedores.get(rut) or {}).get("contratos", [])


# --- 1. borrar una creada ----------------------------------------------------------------

def test_borrar_creada_borra_su_cierre_y_lo_que_aporto(cliente: TestClient,
                                                       servicio: Servicio) -> None:
    precios_antes = len(servicio.recursos.historicos)
    fichas_antes = dict(servicio.recursos.proveedores)
    lic, rut = _creada_cerrada(cliente)
    contratos_antes = len((fichas_antes.get(rut) or {}).get("contratos", []))
    assert cliente.get(f"{BASE}/historico").json()["cierres"]["n"] == 1
    assert len(_contratos(servicio, rut)) == contratos_antes + 1

    r = cliente.delete(f"{BASE}/licitaciones/{lic}")

    assert r.status_code == 200 and r.json()["borro_cierre"] is True
    historico = cliente.get(f"{BASE}/historico").json()
    assert historico["cierres"]["n"] == 0
    assert historico["precios"]["vigentes"] == precios_antes
    assert len(servicio.recursos.historicos) == precios_antes
    assert len(_contratos(servicio, rut)) == contratos_antes
    assert cliente.get(f"{BASE}/licitaciones/{lic}/cierre").status_code == 404
    evento = next(e for e in reversed(cliente.get(f"{BASE}/auditoria").json())
                  if e["accion"] == "borrar_licitacion" and e["licitacion_id"] == lic)
    assert evento["despues"] == {"borro_cierre": True}


def test_borrar_creada_sin_cierre_lo_dice(cliente: TestClient) -> None:
    lic = cliente.post(f"{BASE}/licitaciones", data=CAMPOS, files={"itemizado": (
        "itemizado.csv", (EJEMPLOS / "itemizado-ejemplo.csv").read_bytes(), "text/csv")}
    ).json()["id"]
    assert cliente.delete(f"{BASE}/licitaciones/{lic}").json()["borro_cierre"] is False


# --- 2. el resumen del histórico cuenta los cierres --------------------------------------

def test_historico_cuenta_los_precios_y_la_ficha_de_un_cierre(cliente: TestClient) -> None:
    antes = cliente.get(f"{BASE}/historico").json()
    _adjudicar(cliente, OFERENTE)
    cierre = _cerrar(cliente)
    sumados = len(cierre["precios_agregados"])

    despues = cliente.get(f"{BASE}/historico").json()

    precios = despues["precios"]
    assert precios["vigentes"] == antes["precios"]["vigentes"] + sumados
    assert precios["de_cierres"] == sumados and precios["cargados"] == 0
    filas = {(f["codigo"], f["region"]): f for f in precios["por_codigo_region"]}
    assert sum(f["total"] for f in filas.values()) == precios["vigentes"]
    assert sum(f["de_cierres"] for f in filas.values()) == sumados
    p = cierre["precios_agregados"][0]
    fila = filas[(p["codigo"], cierre["cierre"]["region"])]
    previa = next((f for f in antes["precios"]["por_codigo_region"]
                   if (f["codigo"], f["region"]) == (p["codigo"], cierre["cierre"]["region"])),
                  {"total": 0, "demo": 0})
    assert fila["total"] == previa["total"] + 1
    assert fila["cargados"] == fila["de_cierres"] == 1
    assert fila["origen_dato"] == ("mixto" if previa["demo"] else "cargado")
    ficha = next(f for f in despues["proveedores"]["lista"] if f["rut"] == RUT)
    assert (ficha["origen_dato"], ficha["origen"]) == ("mixto", "demo+cargado")


def test_historico_sin_cierres_ni_cargas_es_demo(cliente: TestClient) -> None:
    resumen = cliente.get(f"{BASE}/historico").json()
    assert resumen["precios"]["de_cierres"] == 0
    assert {f["origen_dato"] for f in resumen["precios"]["por_codigo_region"]} == {"demo"}
    assert {(f["origen"], f["origen_dato"]) for f in resumen["proveedores"]["lista"]} == {
        ("demo", "demo")}


# --- 3. readjudicar después del cierre ----------------------------------------------------

def test_readjudicar_a_otro_borra_el_cierre_previo(cliente: TestClient,
                                                   servicio: Servicio) -> None:
    contratos_antes = len(_contratos(servicio))
    _adjudicar(cliente, OFERENTE)
    _cerrar(cliente)

    r = _adjudicar(cliente, OTRO)

    assert r["borro_cierre"] is True and r["oferente"] == OTRO
    assert cliente.get(f"{LIC}/cierre").status_code == 404
    assert cliente.get(f"{BASE}/historico").json()["cierres"]["n"] == 0
    assert len(_contratos(servicio)) == contratos_antes
    evento = next(e for e in reversed(cliente.get(f"{LIC}/auditoria").json())
                  if e["accion"] == "adjudicar")
    assert evento["despues"]["borro_cierre"] is True


def test_readjudicar_al_mismo_conserva_el_cierre(cliente: TestClient) -> None:
    assert _adjudicar(cliente, OFERENTE)["borro_cierre"] is False
    _cerrar(cliente)

    assert _adjudicar(cliente, OFERENTE)["borro_cierre"] is False
    assert cliente.get(f"{LIC}/cierre").status_code == 200


# --- 4. UF del cierre ------------------------------------------------------------------------

def test_cierre_usa_la_uf_por_fecha_compartida(servicio: Servicio, uf: ValorUF) -> None:
    pedidas: list[date] = []
    historica = ValorUF(fecha="2026-11-30", valor_clp=uf.valor_clp * 2, fuente=uf.fuente,
                        ficticio=False)

    def uf_en(dia: date) -> UFEnFecha:
        pedidas.append(dia)
        return UFEnFecha(historica, False)

    cliente = _cliente(servicio, uf_en)
    _adjudicar(cliente, OFERENTE)

    cuerpo = _cerrar(cliente)

    assert pedidas == [date(2026, 11, 30)]
    assert cuerpo["cierre"]["uf"] == {"valor_clp": uf.valor_clp * 2, "fecha": "2026-11-30",
                                      "aproximada": False}


def test_cierre_sin_uf_de_esa_fecha_queda_aproximado(cliente: TestClient,
                                                     servicio: Servicio) -> None:
    _adjudicar(cliente, OFERENTE)

    cuerpo = _cerrar(cliente)

    assert cuerpo["cierre"]["uf"] == {"valor_clp": servicio.uf.valor_clp,
                                      "fecha": servicio.uf.fecha, "aproximada": True}
    assert all(p["uf_aproximada"] for p in cuerpo["precios_agregados"])


# --- 5. respaldo con versiones y rondas ------------------------------------------------------

def _con_versiones_y_ronda(cliente: TestClient) -> None:
    archivo = EJEMPLOS / "cotizacion-ejemplo.csv"
    for _ in range(2):
        r = cliente.post(f"{LIC}/cotizaciones", data={"oferente": "Montajes Quebrada Verde"},
                         files={"archivo": ("c.csv", archivo.read_bytes(), "text/csv")})
        assert r.status_code == 200, r.text
    r = cliente.post(f"{LIC}/cotizaciones/Montajes Quebrada Verde/versiones/1/vigente")
    assert r.status_code == 200, r.text
    assert cliente.post(f"{LIC}/rondas", json={"fecha_limite": MANANA}).status_code == 200


def _versiones(cliente: TestClient) -> list[tuple[int, bool]]:
    lista = cliente.get(f"{LIC}/cotizaciones/Montajes Quebrada Verde/versiones").json()
    return [(v["numero"], v["vigente"]) for v in lista["versiones"]]


def test_respaldo_lleva_versiones_y_rondas(cliente: TestClient) -> None:
    _con_versiones_y_ronda(cliente)
    versiones, rondas = _versiones(cliente), cliente.get(f"{LIC}/rondas").json()
    respaldo = cliente.get(f"{LIC}/respaldo").json()
    seccion = respaldo["secciones"]["versiones_y_rondas"]
    assert len(seccion["versiones"]) == 2 and len(seccion["rondas"]) == 1

    cliente.post(f"{LIC}/reiniciar")
    assert cliente.get(f"{LIC}/rondas").json() == []
    r = cliente.post(f"{BASE}/licitaciones/respaldo?sobre_demo=1", json=respaldo)

    assert r.status_code == 201, r.text
    assert r.json()["secciones"]["versiones_y_rondas"] == 3
    assert _versiones(cliente) == versiones == [(1, True), (2, False)]
    assert [x["numero"] for x in cliente.get(f"{LIC}/rondas").json()] == \
        [x["numero"] for x in rondas]


def test_respaldo_viejo_sin_versiones_se_restaura(cliente: TestClient) -> None:
    _con_versiones_y_ronda(cliente)
    respaldo = cliente.get(f"{LIC}/respaldo").json()
    viejo = {**respaldo, "secciones": {k: v for k, v in respaldo["secciones"].items()
                                       if k != "versiones_y_rondas"}}

    r = cliente.post(f"{BASE}/licitaciones/respaldo?sobre_demo=1", json=viejo)

    assert r.status_code == 201, r.text
    assert "versiones_y_rondas" not in r.json()["secciones"]
    assert cliente.get(f"{LIC}/rondas").json() == []


def test_respaldo_con_versiones_rotas_es_422(cliente: TestClient) -> None:
    respaldo = cliente.get(f"{LIC}/respaldo").json()
    respaldo["secciones"]["versiones_y_rondas"] = {"versiones": [{"numero": "uno"}]}

    r = cliente.post(f"{BASE}/licitaciones/respaldo?sobre_demo=1", json=respaldo)

    assert r.status_code == 422


def test_copiar_no_lleva_versiones_ni_rondas(cliente: TestClient) -> None:
    _con_versiones_y_ronda(cliente)

    r = cliente.post(f"{LIC}/copiar", json={"nombre": "Copia con historia"})

    assert r.status_code in (200, 201), r.text
    copia = f"{BASE}/licitaciones/{r.json()['id']}"
    assert cliente.get(f"{copia}/rondas").json() == []
    assert cliente.get(f"{copia}/cotizaciones/Montajes Quebrada Verde/versiones").status_code \
        == 404
