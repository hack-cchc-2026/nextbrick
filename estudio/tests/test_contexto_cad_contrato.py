"""contexto-cad para Vicente: especialidad, origen de cada precio y criterio de la adjudicación."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import LICITACION
from fastapi.testclient import TestClient
from nextbrick_estudio.repositorio import Adjudicacion

BASE = "/api/estudio"
ITEMIZADO = Path(__file__).resolve().parents[1] / "ejemplos" / "itemizado-ejemplo.csv"
ESPECIALIDAD_DEMO = {"mirador-sanitarias": "Instalaciones sanitarias",
                     "alto-maule-electricas": "Instalaciones eléctricas"}


def _contexto(cliente: TestClient, lic: str = LICITACION, **params: str) -> dict:
    r = cliente.get(f"{BASE}/licitaciones/{lic}/contexto-cad", params=params)
    assert r.status_code == 200, r.text
    return r.json()


def _primer_oferente(cliente: TestClient) -> str:
    return cliente.get(f"{BASE}/licitaciones/{LICITACION}/ranking").json()[
        "oferentes"][0]["oferente"]


# --- 1. especialidad --------------------------------------------------------------------


@pytest.mark.parametrize("lic", sorted(ESPECIALIDAD_DEMO))
def test_las_demo_informan_su_especialidad(cliente: TestClient, lic: str) -> None:
    assert _contexto(cliente, lic)["licitacion"]["especialidad"] == ESPECIALIDAD_DEMO[lic]
    fila = next(f for f in cliente.get(f"{BASE}/licitaciones").json() if f["id"] == lic)
    assert fila["especialidad"] == ESPECIALIDAD_DEMO[lic]


def test_una_creada_lleva_a_contexto_cad_la_especialidad_que_se_escribio(
        cliente: TestClient) -> None:
    creada = cliente.post(f"{BASE}/licitaciones",
                          data={"nombre": "Sanitarias Lircay", "obra": "Lircay", "region": "8",
                                "especialidad": "Instalaciones sanitarias"},
                          files={"itemizado": ("it.csv", ITEMIZADO.read_bytes(), "text/csv")})
    assert creada.status_code == 201, creada.text
    lic = creada.json()["id"]
    assert _contexto(cliente, lic)["licitacion"]["especialidad"] == "Instalaciones sanitarias"


def test_la_licitacion_conserva_los_campos_de_antes(cliente: TestClient) -> None:
    assert {"id", "nombre", "region", "comuna"} <= set(_contexto(cliente)["licitacion"])


# --- 2. origen de cada precio -----------------------------------------------------------


def test_cada_precio_dice_si_es_de_la_licitacion_o_de_complementos(
        cliente: TestClient) -> None:
    precios = _contexto(cliente)["precios_uf"]
    assert {p["origen"] for p in precios} == {"licitacion", "complemento"}
    # las partidas de la licitación son las de su región; los complementos traen otras regiones
    assert all(p["region"] == "05" for p in precios if p["origen"] == "licitacion")
    assert any(p["region"] != "05" for p in precios if p["origen"] == "complemento")


def test_un_codigo_de_la_licitacion_no_se_repite_como_complemento(cliente: TestClient) -> None:
    precios = _contexto(cliente)["precios_uf"]
    claves = [(p["codigo_nb"], p["region"]) for p in precios]
    assert len(claves) == len(set(claves))
    acero = next(p for p in precios if p["codigo_nb"] == "NB-RSE-ACE-100"
                 and p["region"] == "05")
    assert acero["origen"] == "licitacion" and acero["n_registros"] == 5


# --- 3. criterio de la adjudicación ------------------------------------------------------


def test_adjudicar_con_criterio_lo_guarda_y_no_depende_del_query(cliente: TestClient) -> None:
    oferente = _primer_oferente(cliente)
    r = cliente.post(f"{BASE}/licitaciones/{LICITACION}/adjudicacion",
                     json={"oferente": oferente, "criterio": "precio"})
    assert r.status_code == 200 and r.json()["criterio"] == "precio"
    adj = _contexto(cliente, preset="cumplimiento")["adjudicacion"]
    assert adj["criterio"] == "precio"
    assert adj["preset"] == "cumplimiento"  # se mantiene: repite el query (compatibilidad)


def test_preset_en_el_body_vale_como_criterio(cliente: TestClient) -> None:
    cliente.post(f"{BASE}/licitaciones/{LICITACION}/adjudicacion",
                 json={"oferente": _primer_oferente(cliente), "preset": "cumplimiento"})
    assert _contexto(cliente)["adjudicacion"]["criterio"] == "cumplimiento"


def test_sin_criterio_se_guarda_el_del_ranking_por_defecto(cliente: TestClient) -> None:
    cliente.post(f"{BASE}/licitaciones/{LICITACION}/adjudicacion",
                 json={"oferente": _primer_oferente(cliente)})
    por_defecto = cliente.get(f"{BASE}/licitaciones/{LICITACION}/ranking").json()["preset"]
    assert _contexto(cliente, preset="precio")["adjudicacion"]["criterio"] == por_defecto


def test_criterio_desconocido_da_422_y_no_adjudica(cliente: TestClient) -> None:
    r = cliente.post(f"{BASE}/licitaciones/{LICITACION}/adjudicacion",
                     json={"oferente": _primer_oferente(cliente), "criterio": "inventado"})
    assert r.status_code == 422
    assert _contexto(cliente)["adjudicacion"] is None


def test_adjudicacion_vieja_sin_criterio_da_null(uf) -> None:
    from fastapi import FastAPI
    from nextbrick_estudio.api import crear_router, crear_servicio_demo
    from nextbrick_estudio.repositorio import RepositorioMemoria

    repo = RepositorioMemoria()
    servicio = crear_servicio_demo(uf=uf, repo=repo)
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio), prefix=BASE)
    cliente = TestClient(app)
    repo.guardar_adjudicacion(Adjudicacion(licitacion=LICITACION,
                                           oferente=_primer_oferente(cliente),
                                           registrada_en="2026-12-18T10:00:00-03:00"))
    adj = _contexto(cliente, preset="precio")["adjudicacion"]
    assert adj["criterio"] is None and adj["preset"] == "precio"
