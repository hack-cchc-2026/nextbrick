"""POST /demo/reiniciar: un botón deja toda la demo «sin nada» (Coigües y Lota sin licitación,
las demo de la carpeta y el kit en su estado inicial, lo creado en la demo borrado) y se puede
repetir."""

from __future__ import annotations

import base64
from pathlib import Path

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
LOTA = gen.ID_PRODUCCION
COIGUES = "climatizacion-y-envolvente-termica-conjunto-los-2518f1"
COI = Path(__file__).resolve().parents[1] / "ejemplos" / "obra-coigues"
MIRADOR = "mirador-sanitarias"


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


def _ingesta(c: TestClient, correo: dict) -> dict:
    r = c.post(f"{BASE}/ingesta/correo", headers={"X-Ingesta-Secreto": SECRETO}, json=correo)
    assert r.status_code == 200, r.text
    return r.json()


def _crear(c: TestClient, nombre: str, origen: str) -> str:
    itemizado = COI / "itemizado.csv"
    r = c.post(f"{BASE}/licitaciones", data={"nombre": nombre, "obra": "Obra", "region": "13",
                                             "origen": origen},
               files={"itemizado": (itemizado.name, itemizado.read_bytes(), "text/csv")})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _ids(c: TestClient) -> set[str]:
    return {l["id"] for l in c.get(f"{BASE}/licitaciones").json()}


def _desordenar(c: TestClient) -> dict[str, str]:
    """Lo que deja una demo: Lota por correo, una copia por otro correo, una creada en la app,
    una del kit con cotización y una decisión en Mirador."""
    assert _ingesta(c, gen.correo_nueva("<lota-1@gmail.example>"))["licitacion_id"] == LOTA
    otro = COI / "itemizado.csv"
    copia = _ingesta(c, {**gen.correo_nueva("<copia@gmail.example>", cotizaciones=False),
                         "Attachments": [{"Name": otro.name, "ContentType": "text/csv",
                                          "Content": base64.b64encode(otro.read_bytes()).decode()
                                          }]})["licitacion_id"]
    web = _crear(c, "Creada en vivo en la app", "web")
    kit = _crear(c, "Instalaciones sanitarias y gas · Condominio Parque Los Boldos (kit)",
                 "ejemplo")
    r = c.post(f"{BASE}/licitaciones/{kit}/cotizaciones", data={"oferente": "Climatérmica"},
               files={"archivo": ("cot.xlsx", (COI / "cot-a-climatermica-cautin.xlsx")
                                  .read_bytes(), "application/octet-stream")})
    assert r.status_code == 200, r.text
    h = c.get(f"{BASE}/licitaciones/{MIRADOR}/hallazgos").json()[0]
    c.post(f"{BASE}/hallazgos/{h['id']}/decision", json={"decision": "descartar"})
    return {"copia": copia, "web": web, "kit": kit}


def test_vista_previa_no_cambia_nada(cliente: TestClient) -> None:
    ids = _desordenar(cliente)
    antes = _ids(cliente)
    d = cliente.get(f"{BASE}/demo/reiniciar").json()
    assert {b["id"] for b in d["borradas"]} == {ids["copia"], ids["web"]}
    puntos = {r["id"]: r["punto"] for r in d["reiniciadas"]}
    assert puntos[LOTA] == puntos[COIGUES] == "sin_licitacion"
    assert puntos[MIRADOR] == "inicial" and puntos[ids["kit"]] == "inicial"
    assert {c["licitacion_id"] for c in d["correos_archivados"]} == {LOTA, ids["copia"]}
    assert _ids(cliente) == antes


def test_reinicia_borra_archiva_y_se_puede_repetir(cliente: TestClient) -> None:
    ids = _desordenar(cliente)
    r = cliente.post(f"{BASE}/demo/reiniciar")
    assert r.status_code == 200, r.text
    quedan = _ids(cliente)
    assert LOTA not in quedan and COIGUES not in quedan
    assert ids["copia"] not in quedan and ids["web"] not in quedan
    assert ids["kit"] in quedan  # origen ejemplo: nunca se borra
    assert cliente.get(f"{BASE}/licitaciones/{ids['kit']}").json()["cotizaciones"] == []
    assert all(h["estado"] == "pendiente"
               for h in cliente.get(f"{BASE}/licitaciones/{MIRADOR}/hallazgos").json())
    assert cliente.get(f"{BASE}/ingesta/bandeja").json() == []  # archivados: no se muestran
    # idempotente
    otra = cliente.post(f"{BASE}/demo/reiniciar").json()
    assert otra["borradas"] == [] and otra["correos_archivados"] == []
    assert _ids(cliente) == quedan
    # y la demo de Lota por correo se puede volver a hacer, con el mismo id
    d = _ingesta(cliente, gen.correo_nueva("<lota-2@gmail.example>"))
    assert d["licitacion_id"] == LOTA and d["licitacion_creada"], d
    assert len(cliente.get(f"{BASE}/ingesta/bandeja").json()) == 1


def test_kit_con_origen_web_se_reinicia_no_se_borra(cliente: TestClient) -> None:
    """En producción el kit de Parque Los Boldos quedó con `origen: web`: igual se reinicia."""
    kit = _crear(cliente, "Sanitarias Los Boldos (kit)", "web")
    assert kit.startswith("sanitarias-los-boldos-kit")
    r = cliente.post(f"{BASE}/licitaciones/{kit}/cotizaciones", data={"oferente": "Climatérmica"},
                     files={"archivo": ("cot.xlsx", (COI / "cot-a-climatermica-cautin.xlsx")
                                        .read_bytes(), "application/octet-stream")})
    assert r.status_code == 200, r.text
    vista = cliente.get(f"{BASE}/demo/reiniciar").json()
    assert kit not in {b["id"] for b in vista["borradas"]}
    assert {x["id"]: x["punto"] for x in vista["reiniciadas"]}[kit] == "inicial"
    assert cliente.post(f"{BASE}/demo/reiniciar").status_code == 200
    assert kit in _ids(cliente)
    assert cliente.get(f"{BASE}/licitaciones/{kit}").json()["cotizaciones"] == []
