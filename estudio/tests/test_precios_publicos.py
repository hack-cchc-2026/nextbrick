"""Precios públicos MINVU/SERVIU: respaldo visible en hallazgos, sin tocar la historia de la demo."""

from __future__ import annotations

from conftest import LICITACION
from fastapi.testclient import TestClient

BASE = "/api/estudio"


def test_precio_publico_pvc_110(cliente: TestClient) -> None:
    r = cliente.get(f"{BASE}/precios-publicos/NB-ALC-PVC-110")
    assert r.status_code == 200
    d = r.json()
    assert d["n"] == 10 and d["unidad"] == "m"
    assert d["min_uf"] <= d["mediana_uf"] <= d["max_uf"]
    assert all(f["url"].startswith("http") for f in d["fuentes"])
    assert "NB-ALC-PVC-110" in cliente.get(f"{BASE}/precios-publicos").json()["codigos"]


def test_codigo_sin_datos_da_404(cliente: TestClient) -> None:
    assert cliente.get(f"{BASE}/precios-publicos/NB-NO-EXISTE").status_code == 404


def test_proxy_queda_marcado(cliente: TestClient) -> None:
    d = cliente.get(f"{BASE}/precios-publicos/NB-ART-INS-000").json()
    assert d["incluye_proxy"] and all(f["proxy"] for f in d["fuentes"])


def test_hallazgos_traen_referencia_sin_cambiar_la_historia(cliente: TestClient) -> None:
    datos = cliente.get(f"{BASE}/licitaciones/{LICITACION}/hallazgos").json()
    assert all("referencia_publica" in h for h in datos)
    pvc = next(h for h in datos if h["codigo"] == "NB-ALC-PVC-110")
    assert pvc["referencia_publica"]["n"] == 10
    sin_codigo = [h for h in datos if not h.get("codigo")]
    assert all(h["referencia_publica"] is None for h in sin_codigo)
