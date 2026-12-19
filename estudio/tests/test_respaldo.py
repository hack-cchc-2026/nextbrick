"""GET /licitaciones/{id}/respaldo y POST /licitaciones/respaldo: respaldar y restaurar completo."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import LICITACION, sin_uf_historica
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
    app.include_router(crear_router_cierre(lambda: servicio, uf_en=sin_uf_historica),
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


# --- ciclo e invitados ---------------------------------------------------------------------

def _ciclo(cliente: TestClient, lic: str) -> tuple:
    detalle = cliente.get(f"{BASE}/licitaciones/{lic}").json()
    invitados = cliente.get(f"{BASE}/licitaciones/{lic}/invitados").json()["invitados"]
    return (detalle["estado"], detalle["fecha_cierre"],
            sorted((i["id"], i["nombre"], i["contacto"], i["estado"],
                    (i["declino"] or {}).get("motivo")) for i in invitados))


def test_respaldo_lleva_ciclo_e_invitados_y_los_restaura(cliente: TestClient) -> None:
    lic = cliente.post(f"{BASE}/licitaciones", data=CAMPOS, files={"itemizado": (
        "itemizado.csv", (EJEMPLOS / "itemizado-ejemplo.csv").read_bytes(), "text/csv")}
    ).json()["id"]
    url = f"{BASE}/licitaciones/{lic}"
    cliente.patch(url, json={"fecha_cierre": "2027-01-10T18:00:00-03:00", "estado": "cerrada"})
    cliente.post(f"{url}/invitados", json=[{"nombre": "Hidro Norte",
                                            "contacto": "ventas@hidronorte.example"},
                                           {"nombre": "Lumen Andes"}])
    cliente.post(f"{url}/invitados/lumen-andes/declino", json={"motivo": "Sin cupo"})
    antes = _ciclo(cliente, lic)
    assert antes[0] == "cerrada" and len(antes[2]) == 2

    respaldo = cliente.get(f"{url}/respaldo").json()
    seccion = respaldo["secciones"]["ciclo_e_invitados"]
    assert seccion["ciclo"]["estado"] == "cerrada" and len(seccion["invitados"]) == 2

    r = cliente.post(f"{BASE}/licitaciones/respaldo", json=respaldo)
    assert r.status_code == 201, r.text
    assert r.json()["secciones"]["ciclo_e_invitados"] == 3
    assert _ciclo(cliente, r.json()["id"]) == antes

    cliente.patch(url, json={"estado": "abierta"})
    cliente.delete(f"{url}/invitados/hidro-norte")
    r = cliente.post(f"{BASE}/licitaciones/respaldo?reemplazar=1", json=respaldo)
    assert r.status_code == 201, r.text
    assert _ciclo(cliente, lic) == antes


def test_respaldo_viejo_sin_ciclo_e_invitados_se_restaura(cliente: TestClient) -> None:
    lic = _creada_con_estado(cliente)
    cliente.post(f"{BASE}/licitaciones/{lic}/invitados", json=[{"nombre": "Lumen Andes"}])
    respaldo = cliente.get(f"{BASE}/licitaciones/{lic}/respaldo").json()
    viejo = {**respaldo, "secciones": {k: v for k, v in respaldo["secciones"].items()
                                       if k != "ciclo_e_invitados"}}
    r = cliente.post(f"{BASE}/licitaciones/respaldo", json=viejo)
    assert r.status_code == 201, r.text
    nueva = r.json()["id"]
    assert "ciclo_e_invitados" not in r.json()["secciones"]
    assert _vista(cliente, nueva)["ranking"] == _vista(cliente, lic)["ranking"]
    detalle = cliente.get(f"{BASE}/licitaciones/{nueva}").json()
    assert detalle["estado"] == "adjudicada" and detalle["fecha_cierre"] is None
    assert cliente.get(f"{BASE}/licitaciones/{nueva}/invitados").json()["invitados"] == []

    sobre_demo = cliente.get(f"{BASE}/licitaciones/{LICITACION}/respaldo").json()
    sobre_demo = {**sobre_demo, "secciones": {
        k: v for k, v in sobre_demo["secciones"].items() if k != "ciclo_e_invitados"}}
    r = cliente.post(f"{BASE}/licitaciones/respaldo?sobre_demo=1", json=sobre_demo)
    assert r.status_code == 201, r.text
    demo = cliente.get(f"{BASE}/licitaciones/{LICITACION}/invitados").json()
    assert demo["resumen"]["total"] == 6  # vuelve a su precarga


def test_ciclo_e_invitados_roto_da_422(cliente: TestClient) -> None:
    respaldo = cliente.get(f"{BASE}/licitaciones/{LICITACION}/respaldo").json()
    roto = {**respaldo, "secciones": {**respaldo["secciones"], "ciclo_e_invitados": {
        "ciclo": {"estado": "adjudicada"}, "invitados": []}}}
    r = cliente.post(f"{BASE}/licitaciones/respaldo?sobre_demo=1", json=roto)
    assert r.status_code == 422 and "estado" in r.json()["detail"]


def test_respaldo_trae_la_correccion_de_moneda_e_iva(cliente: TestClient) -> None:
    lic = "alto-maule-electricas"
    cliente.post(f"{BASE}/licitaciones/{lic}/cotizaciones/Voltamar/normalizacion",
                 json={"iva": "incluido"})
    respaldo = cliente.get(f"{BASE}/licitaciones/{lic}/respaldo").json()
    assert respaldo["secciones"]["normalizaciones"] == {
        "voltamar instalaciones": {"moneda": None, "iva": "incluido"}}
    cliente.post(f"{BASE}/licitaciones/{lic}/reiniciar")
    r = cliente.post(f"{BASE}/licitaciones/respaldo?sobre_demo=1", json=respaldo)
    assert r.status_code == 201, r.text
    voltamar = next(c for c in cliente.get(f"{BASE}/licitaciones/{lic}").json()["cotizaciones"]
                    if c["oferente_corto"] == "Voltamar")
    assert (voltamar["iva_original"], voltamar["normalizacion_manual"]) == ("incluido", True)


def test_reemplazar_respeta_el_tope_de_licitaciones_creadas(
        cliente: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from nextbrick_estudio import licitaciones_creadas
    lic = _creada_con_estado(cliente)
    respaldo = cliente.get(f"{BASE}/licitaciones/{lic}/respaldo").json()
    monkeypatch.setattr(licitaciones_creadas, "MAX_LICITACIONES", 1)
    # pisar la que ya existe no suma ninguna: entra aunque se esté en el tope
    r = cliente.post(f"{BASE}/licitaciones/respaldo?reemplazar=1", json=respaldo)
    assert r.status_code == 201, r.text
    # con el id libre, reemplazar crea una más: igual que crear, 409 en el tope
    otro = {**respaldo, "licitacion": {**respaldo["licitacion"], "id": "otra-licitacion-libre"}}
    r = cliente.post(f"{BASE}/licitaciones/respaldo?reemplazar=1", json=otro)
    assert r.status_code == 409 and "licitaciones creadas" in r.json()["detail"]
    assert cliente.get(f"{BASE}/licitaciones/otra-licitacion-libre").status_code == 404
