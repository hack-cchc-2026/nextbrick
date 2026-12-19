"""Obras base: «Limpiar demo» deja 3 obras reales y el respaldo de Lota con todas sus
cotizaciones (nunca las borra), y Lota del correo sigue quedando sin licitación."""

from __future__ import annotations

from collections import Counter

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.ingesta_bandeja import BandejaMemoria
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.modelos import ValorUF
from nextbrick_estudio.repositorio import RepositorioMemoria

from scripts import generar_respaldos_lota as gen

BASE = "/api/estudio"
SECRETO = "secreto-de-prueba"
LOTA_CORREO = gen.ID_PRODUCCION
RESPALDO_LOTA = "lota-807-respaldo"
OBRAS_BASE = {"base-aeropuerto-el-tepual": 5, "base-materiales-cet-copiapo": 5,
              "base-cubiertas-rancagua": 5, RESPALDO_LOTA: 6}  # id -> cotizaciones


@pytest.fixture
def cliente(uf: ValorUF, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("INGESTA_SECRETO", SECRETO)
    servicio = crear_servicio_demo(uf=uf, repo=RepositorioMemoria())
    bandeja = BandejaMemoria()
    lim = LimitePorIP(maximo=1000)
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None, bandeja_correo=lambda: bandeja,
                                    limite_ingesta=lim, limite_creaciones=lim,
                                    limite_subidas=lim, limite_historico=lim), prefix=BASE)
    return TestClient(app)


def _limpiar(c: TestClient) -> dict:
    r = c.post(f"{BASE}/demo/reiniciar")
    assert r.status_code == 200, r.text
    return r.json()


def _lista(c: TestClient) -> dict[str, dict]:
    return {l["id"]: l for l in c.get(f"{BASE}/licitaciones").json()}


def test_la_vista_previa_reinicia_las_4_obras_base_y_deja_lota_sin_licitacion(cliente) -> None:
    plan = cliente.get(f"{BASE}/demo/reiniciar").json()
    reiniciadas = {o["id"]: o for o in plan["reiniciadas"]}
    for lid in OBRAS_BASE:
        assert reiniciadas[lid]["punto"] == "inicial" and reiniciadas[lid]["base"] is True
    assert reiniciadas[LOTA_CORREO]["punto"] == "sin_licitacion"
    assert not {b["id"] for b in plan["borradas"]} & set(OBRAS_BASE)


def test_limpiar_demo_crea_las_obras_base_con_sus_cotizaciones(cliente) -> None:
    correo = cliente.post(f"{BASE}/ingesta/correo", headers={"X-Ingesta-Secreto": SECRETO},
                          json=gen.correo_nueva("<lota-vivo@example.com>"))
    assert correo.json()["licitacion_id"] == LOTA_CORREO

    _limpiar(cliente)

    lista = _lista(cliente)
    assert LOTA_CORREO not in lista  # el del correo se borra entero, para mandarlo otra vez
    for lid, n in OBRAS_BASE.items():
        assert lista[lid]["n_cotizaciones"] == n, lid
    assert lista[RESPALDO_LOTA]["nombre"] == "Materiales proyecto 807 PMU-E · Lota (respaldo)"


def test_limpiar_demo_devuelve_la_obra_base_a_su_estado_inicial(cliente) -> None:
    _limpiar(cliente)
    lid = "base-cubiertas-rancagua"
    h = cliente.get(f"{BASE}/licitaciones/{lid}/hallazgos").json()[0]
    assert cliente.post(f"{BASE}/hallazgos/{h['id']}/decision",
                        json={"decision": "descartar"}).status_code == 200
    assert cliente.post(f"{BASE}/licitaciones/{lid}/adjudicacion",
                        json={"oferente": "MT SERVICIOS SPA"}).status_code == 200

    segunda = _limpiar(cliente)

    assert lid not in {b["id"] for b in segunda["borradas"]}
    secciones = cliente.get(f"{BASE}/licitaciones/{lid}/respaldo").json()["secciones"]
    assert secciones["adjudicacion"] is None and secciones["decisiones"] == {}
    assert len(secciones["cotizaciones_subidas"]) == OBRAS_BASE[lid]


def test_el_respaldo_de_lota_trae_los_mismos_brickies_que_el_correo(cliente) -> None:
    _limpiar(cliente)
    hallazgos = cliente.get(f"{BASE}/licitaciones/{RESPALDO_LOTA}/hallazgos").json()
    pasos = Counter(h["paso"] for h in hallazgos)
    assert pasos["05"] >= 1  # Archi: el historial de proveedores de Lota quedó cargado
    assert sum(1 for h in hallazgos if h["tipo"] == "precio_fuera_de_rango") >= 2


def test_post_obras_base_crea_las_que_faltan_y_se_puede_repetir(cliente) -> None:
    primera = cliente.post(f"{BASE}/demo/obras-base").json()["obras"]
    assert {o["id"]: o["accion"] for o in primera} == dict.fromkeys(OBRAS_BASE, "creada")
    segunda = cliente.post(f"{BASE}/demo/obras-base").json()["obras"]
    assert {o["accion"] for o in segunda} == {"ya_estaba"}
    estado = cliente.get(f"{BASE}/demo/obras-base").json()["obras"]
    assert all(o["existe"] for o in estado) and len(estado) == len(OBRAS_BASE)


def test_en_produccion_limpiar_demo_deja_solo_las_4_obras_base(uf: ValorUF) -> None:
    """Producción no procesa las demo ficticias (`LICITACIONES_PRODUCCION`) y el botón borra el
    kit, Coigües y todo lo creado: quedan solo las obras base."""
    from nextbrick_estudio.config import LICITACIONES_PRODUCCION

    servicio = crear_servicio_demo(uf=uf, repo=RepositorioMemoria(),
                                   carpetas=LICITACIONES_PRODUCCION)
    lim = LimitePorIP(maximo=1000)
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None, bandeja_correo=BandejaMemoria,
                                    limite_creaciones=lim, limite_subidas=lim), prefix=BASE)
    c = TestClient(app)
    itemizado = gen.CARPETA.parent / "obra-coigues" / "itemizado.csv"
    for nombre, origen in (("Sanitarias Los Boldos (kit)", "web"), ("Ficticia", "ejemplo")):
        r = c.post(f"{BASE}/licitaciones", data={"nombre": nombre, "obra": "O", "region": "13",
                                                  "origen": origen},
                   files={"itemizado": (itemizado.name, itemizado.read_bytes(), "text/csv")})
        assert r.status_code == 201, r.text

    _limpiar(c)

    assert set(_lista(c)) == set(OBRAS_BASE)
