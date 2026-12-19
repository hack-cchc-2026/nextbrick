"""Obra de demo REAL de Lota (3017-14-LE26): un solo correo `[NB:nueva]` con el itemizado y las
6 cotizaciones, después de cargar el historial de adjudicaciones, hace hablar a cada Brickie.

Mínimos que pidió el equipo: los dos que comparan (Compi y Billi) con al menos 2 hallazgos y
los otros (Uni y Archi) con al menos 1. Dell no presenta hallazgos (recomienda): se revisa que
recomiende. El agrupado por Brickie es el del front (`web/js/personajes.js`, `integranteDe`).
"""

from __future__ import annotations

import base64
from collections import Counter
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.ingesta_bandeja import BandejaMemoria
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.modelos import ValorUF
from nextbrick_estudio.repositorio import RepositorioMemoria

BASE = "/api/estudio"
SECRETO = "secreto-de-prueba"
OBRA = Path(__file__).resolve().parents[1] / "ejemplos" / "obra-lota"
CORREO = OBRA / "correo-demo"
ASUNTO = "[NB:nueva] Licitación Materiales proyecto 807 PMU-E · Lota"
TIPOS = {".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
         ".csv": "text/csv"}
COMPI = {"cantidad_baja", "cantidad_alta", "global_sin_desglose", "omision", "exclusion",
         "validez_corta", "anticipo_alto", "plazo_mayor"}
MINIMOS = {"compi": 2, "billi": 2, "uni": 1, "archi": 1}


def brickie(h: dict) -> str:
    """Igual que `integranteDe` del front: por paso y, en el paso 04, por tipo."""
    paso, tipo = h["paso"], h["tipo"]
    if paso in ("02", "03"):
        return "uni"
    if paso == "04":
        return "billi" if tipo == "precio_fuera_de_rango" else "compi"
    return {"05": "archi", "06": "dell"}.get(paso, "?")


def _adjunto(ruta: Path) -> dict:
    contenido = ruta.read_bytes()
    return {"Name": ruta.name, "ContentType": TIPOS[ruta.suffix],
            "Content": base64.b64encode(contenido).decode(), "ContentLength": len(contenido)}


@pytest.fixture
def cargada(uf: ValorUF, monkeypatch: pytest.MonkeyPatch) -> tuple[TestClient, str]:
    monkeypatch.setenv("INGESTA_SECRETO", SECRETO)
    servicio = crear_servicio_demo(uf=uf, repo=RepositorioMemoria())
    bandeja = BandejaMemoria()
    app = FastAPI()
    lim = LimitePorIP(maximo=100)
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None, bandeja_correo=lambda: bandeja,
                                    limite_ingesta=lim, limite_creaciones=lim,
                                    limite_subidas=lim, limite_historico=lim), prefix=BASE)
    c = TestClient(app)
    historico = OBRA / "historico-proveedores.csv"
    r = c.post(f"{BASE}/historico/proveedores", params={"modo": "sumar"},
               files={"archivo": (historico.name, historico.read_bytes(), "text/csv")})
    assert r.status_code == 200, r.text
    adjuntos = [CORREO / "itemizado-lota.xlsx", *sorted(CORREO.glob("cot-*"))]
    correo = {"From": "demo@example.com", "FromName": "Demo", "To": "x@example.com",
              "OriginalRecipient": "x@example.com", "Subject": ASUNTO,
              "MessageID": "<obra-lota@example.com>", "TextBody": "Región del Biobío. Comuna: Lota.",
              "Attachments": [_adjunto(a) for a in adjuntos]}
    r = c.post(f"{BASE}/ingesta/correo", headers={"X-Ingesta-Secreto": SECRETO}, json=correo)
    assert r.status_code == 200, r.text
    assert r.json()["licitacion_creada"] is True
    return c, r.json()["licitacion_id"]


def test_un_correo_crea_la_licitacion_con_las_6_cotizaciones(cargada) -> None:
    c, lid = cargada
    lic = next(l for l in c.get(f"{BASE}/licitaciones").json() if l["id"] == lid)
    assert lic["n_cotizaciones"] == 6
    assert lic["region"] == "08"


def test_cada_brickie_llega_a_su_minimo(cargada) -> None:
    c, lid = cargada
    hallazgos = c.get(f"{BASE}/licitaciones/{lid}/hallazgos").json()
    por = Counter(brickie(h) for h in hallazgos)
    for quien, minimo in MINIMOS.items():
        assert por[quien] >= minimo, (quien, dict(por))
    ranking = c.get(f"{BASE}/licitaciones/{lid}/ranking").json()["oferentes"]
    assert ranking[0]["oferente"].startswith("COMERCIALIZADORA NUEVO D")  # la que adjudicó Lota


def test_archi_cuenta_readjudicaciones_sin_decir_que_cumplio(cargada) -> None:
    c, lid = cargada
    fichas = [h for h in c.get(f"{BASE}/licitaciones/{lid}/hallazgos").json()
              if h["tipo"] == "ficha_proveedor"]
    transportes = next(h for h in fichas if h["oferente"].startswith("TRANSPORTES"))
    assert transportes["readjudicadas"] == 3
    assert len(transportes["adjudicaciones"]) == 13
    assert transportes["contratos"] == []  # sin aumento ni atraso conocidos: no son «cumplidos»
    assert "incumpl" not in transportes["resumen_readjudicaciones"]
    historial = {o["oferente"]: o["historial"]
                 for o in c.get(f"{BASE}/licitaciones/{lid}/ranking").json()["oferentes"]}
    assert all("sin aumentos" not in h for h in historial.values())
