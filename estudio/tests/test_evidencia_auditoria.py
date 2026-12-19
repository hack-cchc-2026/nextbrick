"""«De dónde lo saqué» de moneda/IVA y campos de la auditoría que pidió el front (Felipe).

Evidencia: una cita por celda, la corrección de la persona manda sobre la lectura original y en
PDF no se repite «página». Auditoría: lo que ya existía no cambia de forma; solo se suma.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import LICITACION
from fastapi import FastAPI
from fastapi.testclient import TestClient
from fpdf import FPDF

from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.modelos import ValorUF
from nextbrick_estudio.moneda_iva import detectar
from nextbrick_estudio.repositorio import RepositorioMemoria

BASE = "/api/estudio"
ELECTRICAS = f"{BASE}/licitaciones/alto-maule-electricas"
LIC = f"{BASE}/licitaciones/{LICITACION}"
AMPERE = "Ampere Lontué"
CELDA_AMPERE = "ampere_lontue_ppto.xlsx, hoja Resumen, fila 1"
EJEMPLOS = Path(__file__).resolve().parents[1] / "ejemplos"
ITEMIZADO = EJEMPLOS / "itemizado-ejemplo.csv"
PVC = f"{LICITACION}-cantidad_baja-redes-del-pacifico-nb-alc-pvc-110"
FALTANTE_ID = "montajes-quebrada-verde"


@pytest.fixture
def cliente(uf: ValorUF) -> TestClient:
    servicio = crear_servicio_demo(uf=uf, repo=RepositorioMemoria())
    limite = LimitePorIP(maximo=100)
    app = FastAPI()
    app.include_router(crear_router(
        lambda: servicio, redactor=lambda: None, interprete=lambda: None,
        llm_respuestas=lambda: None, limite_subidas=limite, limite_agente=limite,
        limite_catalogo=limite, limite_creaciones=limite, limite_respuestas=limite,
        limite_invitados=limite), prefix=BASE)
    return TestClient(app)


def _fuentes_ampere(cliente: TestClient) -> list[str]:
    [h] = [h for h in cliente.get(f"{ELECTRICAS}/hallazgos").json()
           if h["tipo"] == "iva_o_moneda" and h["oferente"] == AMPERE]
    return [f["texto"] for f in h["fuentes"]]


def _enviar_consulta(cliente: TestClient, hid: str) -> None:
    assert cliente.post(f"{LIC}/hallazgos/{hid}/consulta").status_code == 200
    assert cliente.post(f"{LIC}/hallazgos/{hid}/consulta/enviada", json={}).status_code == 200


def _auditoria(cliente: TestClient, url: str = LIC) -> list[dict]:
    r = cliente.get(f"{url}/auditoria")
    assert r.status_code == 200, r.text
    return r.json()


# --- 1. Evidencia: una cita por celda ----------------------------------------------------------

def test_la_misma_celda_sale_una_sola_vez_con_ambas_lecturas(cliente: TestClient) -> None:
    fuentes = _fuentes_ampere(cliente)
    de_la_celda = [f for f in fuentes if f.startswith(CELDA_AMPERE)]
    assert de_la_celda == [f"{CELDA_AMPERE}: «Valores netos expresados en UF» "
                           "(valores en UF; IVA neto)"]
    assert len(fuentes) == len(set(fuentes))


# --- 2. Evidencia tras la corrección de la persona ---------------------------------------------

def test_corregida_a_mano_dice_lo_que_quedo_y_la_lectura_original_como_antes(
        cliente: TestClient) -> None:
    r = cliente.post(f"{ELECTRICAS}/cotizaciones/Ampere%20Lont%C3%BAe/normalizacion",
                     json={"iva": "incluido", "autor": "NV"})
    assert r.status_code == 200, r.text
    fuentes = _fuentes_ampere(cliente)
    assert fuentes[0] == "Moneda e IVA corregidos por una persona: quedó en UF, con IVA incluido"
    originales = [f for f in fuentes if f.startswith("ampere_lontue_ppto.xlsx")]
    assert originales and all(f.endswith("(antes se leía así; lo corrigió una persona)")
                              for f in originales)
    # la cotización expone la misma evidencia vigente
    evidencias = [e["texto"] for e in r.json()["evidencias_normalizacion"]]
    assert evidencias[0] == fuentes[0] and "antes se leía" in evidencias[1]


def test_sin_correccion_la_evidencia_no_habla_de_antes(cliente: TestClient) -> None:
    assert not any("antes se leía" in f or "corregidos" in f for f in _fuentes_ampere(cliente))


# --- 3. PDF: «página N» sin repetir ------------------------------------------------------------

def test_pdf_cita_la_pagina_una_vez(tmp_path: Path) -> None:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    pdf.cell(text="Valores netos expresados en UF")
    archivo = tmp_path / "cotizacion.pdf"
    pdf.output(str(archivo))
    [fuente] = detectar(archivo, (), 1.0).evidencias
    assert fuente.texto.startswith("cotizacion.pdf, página 1: «Valores netos expresados en UF»")
    assert "página página" not in fuente.texto and "hoja página" not in fuente.texto


# --- 4. Invitados: los eventos traen lo que el front usa para su frase -------------------------

def test_eventos_de_invitados_traen_sus_datos_para_la_frase(cliente: TestClient) -> None:
    cliente.patch(LIC, json={"fecha_cierre": "2026-12-30T18:00:00-03:00", "autor": "NV"})
    cliente.post(f"{LIC}/invitados", json={"invitados": [{"nombre": "Nuevo Oferente SpA"}],
                                           "autor": "NV"})
    cliente.post(f"{LIC}/invitados/{FALTANTE_ID}/recordatorio", json={"autor": "NV"})
    cliente.post(f"{LIC}/invitados/{FALTANTE_ID}/declino",
                 json={"motivo": "Sin capacidad", "autor": "NV"})
    cliente.delete(f"{LIC}/invitados/nuevo-oferente-spa", headers={"X-Autor": "NV"})
    por_accion = {e["accion"]: e for e in _auditoria(cliente)}
    ciclo = por_accion["cambiar_ciclo_licitacion"]
    assert {"estado", "fecha_cierre"} <= ciclo["antes"].keys() <= ciclo["despues"].keys()
    assert por_accion["invitar_oferente"]["objetivo"] == "Nuevo Oferente SpA"
    assert por_accion["registrar_recordatorio"]["despues"]["recordatorios"] == 1
    assert por_accion["declinar_invitacion"]["despues"]["motivo"] == "Sin capacidad"
    assert por_accion["quitar_invitado"]["objetivo"] == "Nuevo Oferente SpA"
    assert all(por_accion[a]["autor"] == "NV" for a in (
        "cambiar_ciclo_licitacion", "invitar_oferente", "registrar_recordatorio",
        "declinar_invitacion", "quitar_invitado"))


# --- 5. Licitación borrada y catálogo en GET /auditoria ----------------------------------------

def test_borrar_licitacion_lleva_su_id_y_sale_en_la_auditoria_global(cliente: TestClient) -> None:
    creada = cliente.post(f"{BASE}/licitaciones", data={
        "nombre": "Sanitarias Lircay", "obra": "Edificio Lircay", "region": "8",
        "especialidad": "Instalaciones sanitarias"},
        files={"itemizado": ("itemizado.csv", ITEMIZADO.read_bytes(), "text/csv")})
    assert creada.status_code == 201, creada.text
    lic = creada.json()["id"]
    assert cliente.delete(f"{BASE}/licitaciones/{lic}").status_code == 200
    [evento] = [e for e in cliente.get(f"{BASE}/auditoria").json()
                if e["accion"] == "borrar_licitacion"]
    assert evento["licitacion_id"] == lic == evento["objetivo"]


def test_eventos_de_catalogo_son_globales_y_salen_en_la_auditoria(cliente: TestClient) -> None:
    r = cliente.post(f"{BASE}/catalogo", json={
        "nombre": "Porcelanato 60x60 piso", "unidad": "m2", "especialidad": "Terminaciones",
        "sinonimos": ["Porcelanato rectificado 60x60"], "autor": "NV"})
    assert r.status_code == 201, r.text
    globales = [e for e in cliente.get(f"{BASE}/auditoria").json()
                if e["accion"] in ("agregar_partida", "agregar_sinonimo")]
    assert {e["accion"] for e in globales} >= {"agregar_partida"}
    assert all(e["licitacion_id"] is None for e in globales)


# --- 6. Decidir un hallazgo trae el oferente ---------------------------------------------------

def test_decidir_hallazgo_suma_el_oferente_sin_cambiar_lo_demas(cliente: TestClient) -> None:
    h = next(x for x in cliente.get(f"{LIC}/hallazgos").json() if x.get("oferente"))
    cliente.post(f"{BASE}/hallazgos/{h['id']}/decision", json={"decision": "confirmar"})
    [e] = [e for e in _auditoria(cliente) if e["accion"] == "decidir_hallazgo"]
    assert e["objetivo"] == h["id"] and e["antes"] == {"estado": "pendiente"}
    dudosa = {"codigo": h["codigo"], "codigo_sugerido": h["codigo_sugerido"]} \
        if h["tipo"] == "codigo_dudoso" else {}  # aditivo: el código que sugirió Uni
    assert e["despues"] == {"estado": "confirmada", "oferente": h["oferente"], **dudosa}


# --- 7. Respuesta del oferente que le cambia el id al hallazgo ---------------------------------

def test_respuesta_con_id_nuevo_lo_deja_en_el_evento_y_conserva_el_viejo(
        cliente: TestClient) -> None:
    _enviar_consulta(cliente, PVC)
    r = cliente.post(f"{LIC}/hallazgos/{PVC}/consulta/respuesta",
                     json={"texto": "Son 30.000 ML", "cantidad_corregida": 30000})
    assert r.status_code == 200, r.text
    nuevo = PVC.replace("cantidad_baja", "cantidad_alta")
    assert r.json()["id_nuevo"] == nuevo
    [e] = [e for e in _auditoria(cliente) if e["accion"] == "registrar_respuesta"]
    assert e["objetivo"] == PVC and e["despues"]["id_nuevo"] == nuevo
    assert e["despues"]["cantidad_corregida"] == 30000
    assert e["despues"]["oferente"] == "Redes del Pacífico"


def test_respuesta_sin_cambio_de_id_deja_id_nuevo_nulo(cliente: TestClient) -> None:
    _enviar_consulta(cliente, PVC)
    cliente.post(f"{LIC}/hallazgos/{PVC}/consulta/respuesta",
                 json={"texto": "Son 3.000 ML", "cantidad_corregida": 3000})
    [e] = [e for e in _auditoria(cliente) if e["accion"] == "registrar_respuesta"]
    assert e["objetivo"] == PVC and e["despues"]["id_nuevo"] is None
