"""Ingesta por correo con proveedor intercambiable: CloudMailin («JSON Normalized»),
Postmark y formato propio, detección por claves y `?proveedor=` para forzarlo."""

from __future__ import annotations

import base64

import pytest
from conftest import COTIZACIONES, LICITACION
from fastapi import FastAPI
from fastapi.testclient import TestClient

from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.ingesta_bandeja import BandejaMemoria
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.modelos import ValorUF

BASE = "/api/estudio"
WEBHOOK = f"{BASE}/ingesta/correo"
SECRETO = "secreto-de-prueba-no-real"
OFERENTE = "Constructora Nueva Prueba"  # no es oferente ni invitado de la demo
EXCEL = COTIZACIONES / "ppto IS.xlsx"


@pytest.fixture
def cliente(uf: ValorUF, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("INGESTA_SECRETO", SECRETO)
    servicio = crear_servicio_demo(uf=uf)
    bandeja = BandejaMemoria()
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None, bandeja_correo=lambda: bandeja,
                                    limite_ingesta=LimitePorIP(maximo=100)), prefix=BASE)
    return TestClient(app)


def _cloudmailin(asunto: str = f"Cotización [NB:{LICITACION}]",
                 para: str = "abc123@cloudmailin.net") -> dict:
    """Forma documentada en docs.cloudmailin.com/http_post_formats/json_normalized/."""
    return {
        "envelope": {"to": para, "recipients": [para], "from": "ventas@nuevaprueba.cl",
                     "helo_domain": "mail.nuevaprueba.cl", "remote_ip": "192.0.2.10",
                     "spf": {"result": "pass", "domain": "nuevaprueba.cl"}, "tls": True},
        "headers": {"from": f"{OFERENTE} <ventas@nuevaprueba.cl>", "to": para,
                    "subject": asunto, "date": "Sat, 19 Dec 2026 10:00:00 -0300",
                    "message_id": "<cm-1@nuevaprueba.cl>",
                    "received": ["from a by b", "from c by d"]},
        "plain": "Adjunto cotización.", "html": "<p>Adjunto cotización.</p>",
        "reply_plain": None,
        "attachments": [{"content": base64.b64encode(EXCEL.read_bytes()).decode(),
                         "file_name": "ppto IS.xlsx",
                         "content_type": "application/vnd.openxmlformats-officedocument"
                                         ".spreadsheetml.sheet",
                         "size": EXCEL.stat().st_size, "disposition": "attachment"},
                        {"content": base64.b64encode(b"\x89PNG firma").decode(),
                         "file_name": "firma.png", "content_type": "image/png", "size": 10,
                         "disposition": "inline", "content_id": "firma"}],
    }


def _n_cotizaciones(cliente: TestClient) -> int:
    return cliente.get(f"{BASE}/licitaciones/{LICITACION}").json()["n_cotizaciones"]


def test_cloudmailin_con_excel_y_codigo_en_el_asunto_queda_procesado(
        cliente: TestClient) -> None:
    r = cliente.post(WEBHOOK, json=_cloudmailin(), auth=("cloudmailin", SECRETO))
    assert r.status_code == 200, r.text
    correo = r.json()
    assert correo["estado"] == "procesado" and correo["licitacion_id"] == LICITACION
    # el remitente no calza con nadie: el oferente sale de la razón social del Excel
    assert correo["oferente"] == "Instala Sur"
    assert correo["id_mensaje"] == "<cm-1@nuevaprueba.cl>"
    cargado = next(a for a in correo["adjuntos"] if a["nombre"] == "ppto IS.xlsx")
    assert cargado["estado"] == "cargado" and cargado["partidas_leidas"] > 0
    firma = next(a for a in correo["adjuntos"] if a["nombre"] == "firma.png")
    assert firma["estado"] == "omitido"
    assert cargado["reemplazada"] is True  # Instala Sur ya había cotizado: nueva versión


def test_cloudmailin_sin_licitacion_queda_en_la_bandeja(cliente: TestClient) -> None:
    r = cliente.post(WEBHOOK, json=_cloudmailin(asunto="Cotización alcantarillado"),
                     auth=("cloudmailin", SECRETO))
    assert r.status_code == 200 and r.json()["estado"] == "sin_licitacion"
    assert _n_cotizaciones(cliente) == 5


def test_cloudmailin_rutea_por_el_mas_id_de_su_direccion(cliente: TestClient) -> None:
    r = cliente.post(WEBHOOK, auth=("x", SECRETO), json=_cloudmailin(
        asunto="Cotización", para=f"abc123+{LICITACION}@cloudmailin.net"))
    assert r.json()["estado"] == "procesado" and r.json()["licitacion_id"] == LICITACION


def test_basic_auth_con_secreto_malo_da_401(cliente: TestClient) -> None:
    r = cliente.post(WEBHOOK, json=_cloudmailin(), auth=("cloudmailin", "otro"))
    assert r.status_code == 401
    assert cliente.get(f"{BASE}/ingesta/bandeja").json() == []


def test_proveedor_en_la_url_fuerza_el_adaptador(cliente: TestClient) -> None:
    # un JSON con `From` suelto se detecta como Postmark; `?proveedor=` manda
    ambiguo = {**_cloudmailin(), "From": "ventas@nuevaprueba.cl"}
    detectado = cliente.post(WEBHOOK, json=ambiguo, auth=("x", SECRETO))
    assert detectado.json()["estado"] == "sin_adjunto"  # Postmark: no ve `attachments`
    forzado = cliente.post(f"{WEBHOOK}?proveedor=cloudmailin", json=ambiguo,
                           auth=("x", SECRETO))
    assert forzado.status_code == 200 and forzado.json()["estado"] == "procesado"
    # forzar CloudMailin con un JSON de Postmark: no trae `envelope` ni `headers`
    postmark = {"From": "ventas@nuevaprueba.cl", "Subject": "x", "Attachments": []}
    mal = cliente.post(f"{WEBHOOK}?proveedor=cloudmailin", json=postmark,
                       auth=("x", SECRETO))
    assert mal.status_code == 422 and "envelope" in mal.json()["detail"]
    desconocido = cliente.post(f"{WEBHOOK}?proveedor=mailgun", json=_cloudmailin(),
                               auth=("x", SECRETO))
    assert desconocido.status_code == 400 and "cloudmailin" in desconocido.json()["detail"]


def test_postmark_y_propio_siguen_pasando(cliente: TestClient) -> None:
    contenido = base64.b64encode(EXCEL.read_bytes()).decode()
    postmark = {"From": "ventas@nuevaprueba.cl", "FromName": OFERENTE,
                "To": "cotizaciones@nextbrick.cl", "Subject": f"[NB:{LICITACION}] cot",
                "MessageID": "pm-1", "Attachments": [
                    {"Name": "ppto IS.xlsx", "ContentType": "application/octet-stream",
                     "Content": contenido}]}
    propio = {"de": "Otra Empresa <ventas@otraempresa.cl>", "asunto": f"[NB:{LICITACION}]",
              "id_mensaje": "propio-1",
              "adjuntos": [{"nombre": "ppto IS.xlsx", "contenido_base64": contenido}]}
    for datos, proveedor in ((postmark, ""), (propio, ""), (postmark, "?proveedor=postmark"),
                             (propio, "?proveedor=propio")):
        r = cliente.post(f"{WEBHOOK}{proveedor}", json=datos, auth=("x", SECRETO))
        assert r.status_code == 200 and r.json()["estado"] == "procesado", r.text


def test_cloudmailin_con_adjunto_que_no_es_objeto_da_422(cliente: TestClient) -> None:
    datos = {**_cloudmailin(), "attachments": ["no-es-un-objeto"]}
    assert cliente.post(WEBHOOK, json=datos, auth=("x", SECRETO)).status_code == 422


def test_secreto_por_cabecera_propia_o_bearer(cliente: TestClient) -> None:
    """CloudMailin solo deja configurar `Authorization` (Basic, Bearer u otro valor)."""
    cabecera = cliente.post(WEBHOOK, json=_cloudmailin(asunto="sin codigo"),
                            headers={"X-Ingesta-Secreto": SECRETO})
    assert cabecera.status_code == 200
    bearer = cliente.post(WEBHOOK, json=_cloudmailin(asunto="sin codigo"),
                          headers={"Authorization": f"Bearer {SECRETO}"})
    assert bearer.status_code == 200
    malo = cliente.post(WEBHOOK, json=_cloudmailin(),
                        headers={"Authorization": "Bearer otro"})
    assert malo.status_code == 401


def test_secreto_en_la_url(cliente: TestClient) -> None:
    ok = cliente.post(f"{WEBHOOK}?proveedor=cloudmailin&secreto={SECRETO}", json=_cloudmailin())
    assert ok.status_code == 200 and ok.json()["estado"] == "procesado"
    malo = cliente.post(f"{WEBHOOK}?proveedor=cloudmailin&secreto=otro", json=_cloudmailin())
    assert malo.status_code == 401 and "otro" not in malo.text
