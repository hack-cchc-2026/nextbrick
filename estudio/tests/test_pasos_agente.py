"""Pasos del flujo con estado real y el agente (guion) usando los datos nuevos."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import LICITACION, sin_uf_historica
from fastapi import FastAPI
from fastapi.testclient import TestClient
from nextbrick_estudio import agente, pasos_flujo
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.cierre_api import crear_router_cierre
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.modelos import ValorUF
from nextbrick_estudio.repositorio import RepositorioMemoria
from nextbrick_estudio.servicio import Servicio

BASE = "/api/estudio"
LIC = f"{BASE}/licitaciones/{LICITACION}"
EJEMPLOS = Path(__file__).resolve().parents[1] / "ejemplos"
OFERENTE = "Sanitaria Cordillera"


@pytest.fixture
def servicio(uf: ValorUF) -> Servicio:
    return crear_servicio_demo(uf=uf, repo=RepositorioMemoria())


@pytest.fixture
def cliente(servicio: Servicio) -> TestClient:
    app = FastAPI()
    app.include_router(crear_router_cierre(lambda: servicio, uf_en=sin_uf_historica),
                       prefix=BASE)
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None, llm_respuestas=lambda: None,
                                    limite_subidas=LimitePorIP(maximo=100),
                                    limite_creaciones=LimitePorIP(maximo=100)), prefix=BASE)
    return TestClient(app)


def _pasos(cliente: TestClient, lic: str = LIC) -> dict:
    return cliente.get(lic).json()["pasos_detalle"]


def _estados(cliente: TestClient) -> dict[str, str]:
    return {p: d["estado"] for p, d in _pasos(cliente).items()}


# --- pasos ----------------------------------------------------------------------------------


def test_sin_cotizaciones_los_pasos_quedan_pendientes() -> None:
    flujo = pasos_flujo.calcular(0, (), (), {"estado": "abierta", "dias_para_cierre": 3},
                                 ("Hidro Norte",), None, None)
    assert set(flujo["pasos"]) == {f"{n:02d}" for n in range(2, 12)}
    assert set(flujo["pasos"].values()) == {"pendiente"}
    assert "cierra en 3 días" in flujo["pasos_detalle"]["02"]["motivo"]
    assert flujo["pasos_detalle"]["11"]["estado"] == "pendiente"


def test_los_pasos_cambian_de_estado_al_avanzar_el_ciclo(cliente: TestClient,
                                                         servicio: Servicio) -> None:
    pasos = _pasos(cliente)
    assert cliente.get(LIC).json()["pasos"] == {p: pasos[p]["estado"] for p in pasos_flujo.PASOS}
    assert pasos["02"]["estado"] == "en_curso"
    assert "Montajes Quebrada Verde" in pasos["02"]["motivo"]
    assert "cierra en" in pasos["02"]["motivo"]
    assert {pasos[p]["estado"] for p in ("03", "04", "05", "06")} == {"en_curso"}
    assert "sin decidir" in pasos["06"]["motivo"]
    assert {pasos[p]["estado"] for p in ("07", "08", "09", "10", "11")} == {"pendiente"}

    for h in servicio.hallazgos(LICITACION):  # la persona decide todos los hallazgos
        assert cliente.post(f"{BASE}/hallazgos/{h['id']}/decision",
                            json={"decision": "descartar"}).status_code == 200
    estados = _estados(cliente)
    assert (estados["03"], estados["04"], estados["05"]) == ("listo", "listo", "listo")
    assert estados["06"] == "en_curso" and "falta adjudicar" in _pasos(cliente)["06"]["motivo"]

    assert cliente.post(f"{LIC}/adjudicacion", json={"oferente": OFERENTE}).status_code == 200
    pasos = _pasos(cliente)
    assert pasos["06"]["estado"] == "listo" and OFERENTE in pasos["06"]["motivo"]
    assert pasos["02"]["estado"] == "listo"  # adjudicada: ya no recibe más
    assert {pasos[p]["estado"] for p in ("07", "08", "09", "10")} == {"listo"}  # Cady
    assert pasos["11"]["estado"] == "pendiente"

    neto = next(c for c in servicio.resultado(LICITACION).cotizaciones
                if c.oferente == OFERENTE).neto_ofertado
    r = cliente.post(f"{LIC}/cierre", json={"monto_final_clp": round(neto * 1.1),
                                            "fecha_termino": "2026-11-30", "atraso_dias": 12,
                                            "autor": "NV", "aumentos": [{
                                                "descripcion": "Más cañería",
                                                "monto_clp": round(neto * 0.1),
                                                "motivo": "Cambio de proyecto"}]})
    assert r.status_code in (200, 201), r.text
    assert _pasos(cliente)["11"]["estado"] == "listo"


def test_consulta_sin_responder_frena_la_decision() -> None:
    hallazgos = [{"paso": "04", "estado": "confirmado"}]
    flujo = pasos_flujo.calcular(2, hallazgos, [{"estado": "enviada"}], {"estado": "cerrada"},
                                 (), None, None)
    assert flujo["pasos"]["04"] == "listo"
    assert flujo["pasos_detalle"]["06"]["motivo"] == "Antes de adjudicar: 1 consulta sin responder"


# --- agente en guion ------------------------------------------------------------------------


def test_guion_menciona_presupuesto_condiciones_e_invitados(servicio: Servicio) -> None:
    c = agente.correr(servicio, LICITACION, fabrica=lambda *_: None)
    assert c["modo"] == "guion" and len(c["pasos"]) <= agente.agente_guion.MAX_PASOS_GUION
    herramientas = [p["herramienta"] for p in c["pasos"]]
    assert {"presupuesto", "condiciones_comerciales", "listar_cotizaciones"} <= set(herramientas)
    assert herramientas.index("condiciones_comerciales") < herramientas.index("presupuesto") \
        < herramientas.index("ranking") < herramientas.index("terminar")
    assert not any("error" in p["resultado"] for p in c["pasos"])
    bitacora = {p["herramienta"]: p["resultado_resumido"] for p in c["pasos"]}
    assert "falta Montajes Quebrada Verde" in bitacora["listar_cotizaciones"]
    assert "validez corta" in bitacora["condiciones_comerciales"]
    assert "Frente al presupuesto" in bitacora["presupuesto"]
    resumen = c["resumen"]
    assert "Montajes Quebrada Verde" in resumen and "cierra en" in resumen
    assert "presupuesto" in resumen and "Condiciones comerciales" in resumen
    assert "invitados que faltan" in c["recomendacion"]


def test_resumen_cuenta_solo_las_lineas_dudosas_pendientes(cliente: TestClient,
                                                           servicio: Servicio) -> None:
    assert "1 línea dudosa pendiente" in agente.correr(servicio, LICITACION)["resumen"]
    dudosa = next(h for h in servicio.hallazgos(LICITACION) if h["tipo"] == "codigo_dudoso")
    cliente.post(f"{BASE}/hallazgos/{dudosa['id']}/decision", json={"decision": "confirmar"})
    c = agente.correr(servicio, LICITACION)
    assert "ninguna línea dudosa pendiente" in c["resumen"]
    assert "redactar_consulta" not in {p["herramienta"] for p in c["pasos"]}


def test_guion_pregunta_por_las_dudosas_del_itemizado(cliente: TestClient,
                                                      servicio: Servicio) -> None:
    itemizado = (EJEMPLOS / "itemizado-ejemplo.csv").read_bytes()
    lic = cliente.post(f"{BASE}/licitaciones", data={
        "nombre": "Sanitarias Lircay", "obra": "Edificio Lircay", "region": "8"},
        files={"itemizado": ("itemizado.csv", itemizado, "text/csv")}).json()["id"]
    c = agente.correr(servicio, lic)
    preguntas = [p for p in c["pasos"] if p["herramienta"] == "preguntar_a_la_persona"]
    assert preguntas and "itemizado" in preguntas[0]["argumentos"]["pregunta"]
    assert c["preguntas"][0]["hallazgo_id"].startswith(f"{lic}-codigo_dudoso-")
    assert "1 del itemizado" in c["resumen"]
    assert c["pasos"][-1]["herramienta"] == "terminar"


def test_guion_respeta_el_tope_de_pasos(servicio: Servicio,
                                        monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(agente.agente_guion, "MAX_PASOS_GUION", 6)
    c = agente.correr(servicio, LICITACION)
    assert len(c["pasos"]) == 6 and c["pasos"][-1]["herramienta"] == "terminar"


def test_ficha_trae_los_cierres_reales_y_el_guion_los_dice(cliente: TestClient,
                                                         servicio: Servicio) -> None:
    assert cliente.post(f"{LIC}/adjudicacion", json={"oferente": OFERENTE}).status_code == 200
    neto = next(c for c in servicio.resultado(LICITACION).cotizaciones
                if c.oferente == OFERENTE).neto_ofertado
    cliente.post(f"{LIC}/cierre", json={"monto_final_clp": round(neto * 1.1),
                                        "fecha_termino": "2026-11-30", "atraso_dias": 12,
                                        "autor": "NV", "aumentos": [{
                                            "descripcion": "Más cañería",
                                            "monto_clp": round(neto * 0.1),
                                            "motivo": "Cambio de proyecto"}]})
    c = agente.correr(servicio, LICITACION)
    ficha = next(p for p in c["pasos"] if p["herramienta"] == "ficha_proveedor"
                 and p["argumentos"]["oferente"] == OFERENTE)
    assert ficha["resultado"]["cierres_reales"][0]["licitacion_id"] == LICITACION
    assert "último cierre real" in ficha["resultado_resumido"]
    assert "Cierres reales" in c["resumen"]


def test_foco_suma_condiciones_y_lo_que_cambio_de_su_version(cliente: TestClient,
                                                             servicio: Servicio) -> None:
    oferente = "Montajes Quebrada Verde"
    ejemplo = (EJEMPLOS / "cotizacion-ejemplo.csv").read_bytes()
    v2 = ejemplo.decode("utf-8").replace(
        "Excavacion zanja;m3;840;15.900,00;13.356.000",
        "Excavacion zanja;m3;840;15.000,00;12.600.000").encode("utf-8")
    for contenido in (ejemplo, v2):
        assert cliente.post(f"{LIC}/cotizaciones", data={"oferente": oferente},
                            files={"archivo": ("c.csv", contenido, "text/csv")}).status_code == 200
    c = agente.correr(servicio, LICITACION, fabrica=lambda *_: None, foco=oferente)
    herramientas = [p["herramienta"] for p in c["pasos"]]
    assert herramientas[:3] == ["leer_cotizacion", "comparar_con_oferentes", "ficha_proveedor"]
    assert {"condiciones_comerciales", "versiones_cotizacion"} <= set(herramientas)
    assert len(c["pasos"]) <= 8
    cond = next(p for p in c["pasos"] if p["herramienta"] == "condiciones_comerciales")
    assert [o["oferente"] for o in cond["resultado"]["oferentes"]] == [oferente]
    assert "Es la v2" in c["resumen"]
