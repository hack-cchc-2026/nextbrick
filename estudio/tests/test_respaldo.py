"""GET /licitaciones/{id}/respaldo y POST /licitaciones/respaldo: respaldar y restaurar completo."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import LICITACION
from fastapi import FastAPI
from fastapi.testclient import TestClient
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.cierre_api import crear_router_cierre
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.modelos import ValorUF
from nextbrick_estudio.repositorio import RepositorioMemoria

BASE = "/api/estudio"
EJEMPLOS = Path(__file__).resolve().parents[1] / "ejemplos"
CAMPOS = {"nombre": "Sanitarias Edificio Lircay", "obra": "Edificio Lircay", "region": "8"}
COTIZACIONES = Path(__file__).resolve().parents[1] / "demo" / "mirador-sanitarias" / "cotizaciones"


def _cliente(servicio) -> TestClient:
    app = FastAPI()  # el cierre primero: UF histórica sin red
    app.include_router(crear_router_cierre(lambda: servicio, uf_historica=lambda _f: None),
                       prefix=BASE)
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None,
                                    limite_subidas=LimitePorIP(maximo=100),
                                    limite_creaciones=LimitePorIP(maximo=100)), prefix=BASE)
    return TestClient(app)


@pytest.fixture
def cliente(uf: ValorUF) -> TestClient:
    return _cliente(crear_servicio_demo(uf=uf, repo=RepositorioMemoria()))


def _creada_con_estado(cliente: TestClient) -> str:
    """Licitación creada con dos cotizaciones, decisiones, corrida del agente y adjudicación."""
    lic = cliente.post(f"{BASE}/licitaciones", data=CAMPOS, files={"itemizado": (
        "itemizado.csv", (EJEMPLOS / "itemizado-ejemplo.csv").read_bytes(), "text/csv")}
    ).json()["id"]
    archivos = {"Montajes Quebrada Verde": EJEMPLOS / "cotizacion-ejemplo.csv",
                "Hidro Norte": COTIZACIONES / "HN-2291.csv",
                "Sanitaria Cordillera": COTIZACIONES / "COT-SC-2026-118.xlsx"}
    for oferente, archivo in archivos.items():
        r = cliente.post(f"{BASE}/licitaciones/{lic}/cotizaciones", data={"oferente": oferente},
                         files={"archivo": (archivo.name, archivo.read_bytes(), "text/csv")})
        assert r.status_code == 200, r.text
    codigo = cliente.get(f"{BASE}/licitaciones/{lic}/hallazgos").json()[0]["codigo"]
    r = cliente.put(f"{BASE}/licitaciones/{lic}/presupuesto",
                    json=[{"codigo": codigo, "pu_estimado_clp": 12345}])
    assert r.status_code == 200, r.text
    hallazgos = cliente.get(f"{BASE}/licitaciones/{lic}/hallazgos").json()
    assert len(hallazgos) >= 2
    for h, decision in zip(hallazgos, ("descartar", "confirmar")):
        cliente.post(f"{BASE}/hallazgos/{h['id']}/decision", json={"decision": decision})
    cliente.post(f"{BASE}/licitaciones/{lic}/adjudicacion", json={"oferente": "Hidro Norte"})
    r = cliente.post(f"{BASE}/licitaciones/{lic}/cierre", json={
        "monto_final_clp": 1_000_000, "fecha_termino": "2026-11-30", "atraso_dias": 5, "ppc": 80})
    assert r.status_code == 200, r.text
    return lic


def _sin_prefijo(lic: str, valor: str) -> str:
    return valor.removeprefix(f"{lic}-")


def _vista(cliente: TestClient, lic: str) -> dict:
    hallazgos = cliente.get(f"{BASE}/licitaciones/{lic}/hallazgos").json()
    return {
        "hallazgos": sorted((_sin_prefijo(lic, h["id"]), h["estado"], h["tipo"]) for h in hallazgos),
        "ranking": cliente.get(f"{BASE}/licitaciones/{lic}/ranking").json(),
        "adjudicado": cliente.get(f"{BASE}/licitaciones/{lic}").json().get("adjudicacion"),
        "presupuesto": cliente.get(f"{BASE}/licitaciones/{lic}/presupuesto").json(),
    }


def _sin_fecha(adj: dict | None) -> dict | None:
    return {k: v for k, v in adj.items() if k != "licitacion"} if adj else adj


def test_respaldo_y_restaurar_como_nueva_deja_todo_igual(cliente: TestClient) -> None:
    lic = _creada_con_estado(cliente)
    respaldo = cliente.get(f"{BASE}/licitaciones/{lic}/respaldo").json()
    assert (respaldo["formato"], respaldo["version"]) == ("nextbrick-respaldo", 1)
    assert respaldo["licitacion"]["demo"] is False and respaldo["licitacion"]["definicion"]
    assert len(respaldo["secciones"]["cotizaciones_subidas"]) == 3
    assert respaldo["secciones"]["corrida_agente"] is not None
    assert respaldo["secciones"]["presupuesto"]["partidas"]
    assert respaldo["secciones"]["cierre"] is not None

    r = cliente.post(f"{BASE}/licitaciones/respaldo", json=respaldo,
                     headers={"X-Autor": "NdV"})
    assert r.status_code == 201, r.text
    nueva = r.json()["id"]
    assert nueva != lic and r.json()["modo"] == "nueva"

    antes, despues = _vista(cliente, lic), _vista(cliente, nueva)
    assert despues["hallazgos"] == antes["hallazgos"]
    assert despues["ranking"] == antes["ranking"]
    assert _sin_fecha(despues["adjudicado"]) == _sin_fecha(antes["adjudicado"])
    assert despues["adjudicado"] is not None
    assert cliente.get(f"{BASE}/licitaciones/{nueva}/agente").status_code == 200
    cierre_antes = cliente.get(f"{BASE}/licitaciones/{lic}/cierre").json()["cierre"]
    cierre_despues = cliente.get(f"{BASE}/licitaciones/{nueva}/cierre").json()["cierre"]
    assert (cierre_despues["licitacion_id"], cierre_despues["origen"]) == (nueva, f"cierre:{nueva}")
    propio = {"licitacion_id", "origen"}
    assert ({k: v for k, v in cierre_despues.items() if k not in propio}
            == {k: v for k, v in cierre_antes.items() if k not in propio})
    acciones = [e["accion"] for e in cliente.get(f"{BASE}/licitaciones/{nueva}/auditoria").json()]
    assert "decidir_hallazgo" in acciones and acciones[-1] == "restaurar_respaldo"
    assert cliente.get(f"{BASE}/licitaciones/{lic}/respaldo").status_code == 200  # original intacta


def test_reemplazar_usa_el_mismo_id_y_vuelve_al_estado_respaldado(cliente: TestClient) -> None:
    lic = _creada_con_estado(cliente)
    respaldo = cliente.get(f"{BASE}/licitaciones/{lic}/respaldo").json()
    antes = _vista(cliente, lic)
    cliente.post(f"{BASE}/licitaciones/{lic}/reiniciar")
    assert _vista(cliente, lic) != antes
    r = cliente.post(f"{BASE}/licitaciones/respaldo?reemplazar=1", json=respaldo)
    assert r.status_code == 201, r.text
    assert (r.json()["id"], r.json()["modo"]) == (lic, "reemplazar")
    assert _vista(cliente, lic) == antes


def test_restaurar_sobre_demo_exige_el_flag(cliente: TestClient) -> None:
    hallazgos = cliente.get(f"{BASE}/licitaciones/{LICITACION}/hallazgos").json()
    cliente.post(f"{BASE}/hallazgos/{hallazgos[0]['id']}/decision", json={"decision": "descartar"})
    respaldo = cliente.get(f"{BASE}/licitaciones/{LICITACION}/respaldo").json()
    assert respaldo["licitacion"] == {"id": LICITACION, "nombre": respaldo["licitacion"]["nombre"],
                                      "demo": True, "definicion": None}
    antes = _vista(cliente, LICITACION)
    cliente.post(f"{BASE}/licitaciones/{LICITACION}/reiniciar")

    sin_flag = cliente.post(f"{BASE}/licitaciones/respaldo", json=respaldo)
    assert sin_flag.status_code == 409 and "sobre_demo" in sin_flag.json()["detail"]
    assert cliente.post(f"{BASE}/licitaciones/respaldo?reemplazar=1",
                        json=respaldo).status_code == 409

    r = cliente.post(f"{BASE}/licitaciones/respaldo?sobre_demo=1", json=respaldo)
    assert r.status_code == 201, r.text
    assert (r.json()["id"], r.json()["modo"]) == (LICITACION, "sobre_demo")
    assert _vista(cliente, LICITACION) == antes


def test_version_desconocida_da_422(cliente: TestClient) -> None:
    respaldo = cliente.get(f"{BASE}/licitaciones/{LICITACION}/respaldo").json()
    r = cliente.post(f"{BASE}/licitaciones/respaldo?sobre_demo=1", json={**respaldo, "version": 99})
    assert r.status_code == 422 and "99" in r.json()["detail"]


def test_lo_que_no_es_un_respaldo_da_400_y_datos_rotos_422(cliente: TestClient) -> None:
    assert cliente.post(f"{BASE}/licitaciones/respaldo", content=b"no json").status_code == 400
    assert cliente.post(f"{BASE}/licitaciones/respaldo",
                        json={"formato": "otro", "version": 1}).status_code == 400
    respaldo = cliente.get(f"{BASE}/licitaciones/{LICITACION}/respaldo").json()
    roto = {**respaldo, "secciones": {**respaldo["secciones"], "decisiones": {"x": "quizas"}}}
    r = cliente.post(f"{BASE}/licitaciones/respaldo?sobre_demo=1", json=roto)
    assert r.status_code == 422 and "quizas" in r.json()["detail"]


def test_respaldo_de_licitacion_inexistente_da_404(cliente: TestClient) -> None:
    assert cliente.get(f"{BASE}/licitaciones/no-existe/respaldo").status_code == 404


def test_respaldo_demo_mitad_de_camino_se_carga(cliente: TestClient) -> None:
    """El estado de demo guardado en `estudio/ejemplos/` sigue siendo cargable."""
    archivo = EJEMPLOS / "respaldo-demo-mitad.json"
    respaldo = json.loads(archivo.read_text(encoding="utf-8"))
    r = cliente.post(f"{BASE}/licitaciones/respaldo?sobre_demo=1", json=respaldo)
    assert r.status_code == 201, r.text
    estados = [h["estado"] for h in cliente.get(f"{BASE}/licitaciones/{LICITACION}/hallazgos").json()]
    assert "pendiente" in estados and any(e != "pendiente" for e in estados)
    assert cliente.get(f"{BASE}/licitaciones/{LICITACION}/agente").status_code == 200
