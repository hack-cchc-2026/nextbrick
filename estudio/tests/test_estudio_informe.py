"""El informe de adjudicación se descarga en PDF con el adjudicado (o «Borrador») y el ranking."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pdfplumber
from conftest import LICITACION
from fastapi import FastAPI
from fastapi.testclient import TestClient
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.modelos import ValorUF
from nextbrick_estudio.repositorio import RepositorioMemoria

BASE = "/api/estudio"
ITEMIZADO = Path(__file__).resolve().parents[1] / "ejemplos" / "itemizado-ejemplo.csv"
CAMPOS_NUEVA = {"nombre": "Sanitarias Edificio Lircay", "obra": "Edificio Lircay",
                "region": "8", "especialidad": "Instalaciones sanitarias"}


def _texto(contenido: bytes) -> str:
    with pdfplumber.open(BytesIO(contenido)) as pdf:
        texto = "\n".join(p.extract_text() or "" for p in pdf.pages)
    return texto.replace("\u00a0", " ")


def _descargar(cliente: TestClient, **params: str) -> bytes:
    r = cliente.get(f"{BASE}/licitaciones/{LICITACION}/informe.pdf", params=params)
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    criterio = params.get("criterio", "equilibrado")
    assert r.headers["content-disposition"] == (
        f'attachment; filename="informe-{LICITACION}-{criterio}.pdf"')
    assert r.content.startswith(b"%PDF")
    return r.content


def test_informe_sin_adjudicar_es_borrador_con_ranking_y_firma(cliente: TestClient) -> None:
    texto = _texto(_descargar(cliente, criterio="equilibrado"))
    assert "Borrador: sin adjudicar" in texto
    assert "Sanitaria Cordillera" in texto
    assert "$ 172.815.290" in texto  # monto con punto de miles
    assert "Redes del Pacífico" in texto  # tildes intactas
    assert "más barata en papel" in texto  # Redes es la más barata y no queda primera
    assert "no adjudica" in texto
    assert "Jefe/a de Estudios" in texto
    assert "Datos de demo ficticios" in texto


def test_informe_con_adjudicacion_muestra_al_adjudicado(cliente: TestClient) -> None:
    r = cliente.post(f"{BASE}/licitaciones/{LICITACION}/adjudicacion",
                     json={"oferente": "Aqua Montaje"})
    assert r.status_code == 200
    texto = _texto(_descargar(cliente))
    assert "Adjudicado a: Aqua Montaje" in texto
    assert "Borrador" not in texto


def test_informe_de_licitacion_inexistente_o_criterio_invalido(cliente: TestClient) -> None:
    assert cliente.get(f"{BASE}/licitaciones/no-existe/informe.pdf").status_code == 404
    assert cliente.get(f"{BASE}/licitaciones/{LICITACION}/informe.pdf",
                       params={"criterio": "barato"}).status_code == 422


def test_informe_de_licitacion_recien_creada_sin_cotizaciones(uf: ValorUF) -> None:
    servicio = crear_servicio_demo(uf=uf, repo=RepositorioMemoria())
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None), prefix=BASE)
    cliente = TestClient(app)
    creada = cliente.post(f"{BASE}/licitaciones", data=CAMPOS_NUEVA,
                          files={"itemizado": ("itemizado.csv", ITEMIZADO.read_bytes(),
                                               "text/csv")})
    assert creada.status_code == 201, creada.text
    r = cliente.get(f"{BASE}/licitaciones/{creada.json()['id']}/informe.pdf")
    assert r.status_code == 200
    texto = _texto(r.content)
    assert "Borrador: sin adjudicar" in texto
    assert "Jefe/a de Estudios" in texto
