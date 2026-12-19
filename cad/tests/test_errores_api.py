"""Los errores de /api/cad en español: `detail` es siempre una frase (texto, nunca una lista de Python ni de FastAPI)."""

from __future__ import annotations

import pytest
from apoyo import REALES, VIT_REAL

from nextbrick_cad.api import MAX_LISTA, frase_404


@pytest.fixture
def c(monkeypatch):
    if not (REALES / "normativa" / "oguc.json").exists():
        pytest.skip("sin datos reales en cad/data")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from nextbrick_cad.api import router

    monkeypatch.setenv("NEXTBRICK_CAD_DATA", str(REALES))
    app = FastAPI()
    app.include_router(router, prefix="/api/cad")
    return TestClient(app)


def _detalle(r, status: int) -> str:
    assert r.status_code == status, r.text
    d = r.json()["detail"]
    assert isinstance(d, str) and "[" not in d and "Disponibles" not in d, d
    return d


def test_vit_desconocida_404_dice_cuales_hay(c):
    vits = [v["id"] for v in c.get("/api/cad/vit").json()]
    esperado = f"No existe la vivienda tipo «no-existe». Las que hay: {', '.join(vits[:-1])} y {vits[-1]}."
    for r in (c.post("/api/cad/verificar", json={"vit": "no-existe", "lote": "el-quisco-01", "svg": False}),
              c.post("/api/cad/comparar", json={"vit": "no-existe"}),
              c.post("/api/cad/emplazar/sugerir", json={"vit": "no-existe", "lote": "el-quisco-01"}),
              c.get("/api/cad/svg", params={"vit": "no-existe", "lote": "el-quisco-01"}),
              c.get("/api/cad/dxf", params={"vit": "no-existe", "lote": "el-quisco-01"}),
              c.get("/api/cad/zonas/buscar", params={"vit": "no-existe", "superficie_m2": 300})):
        assert _detalle(r, 404) == esperado


def test_lote_desconocido_404_con_la_lista_cortada(c):
    lotes = [x["id"] for x in c.get("/api/cad/lotes").json()]
    assert len(lotes) > MAX_LISTA
    esperado = (f"No existe el lote «no-existe». Los que hay: {', '.join(lotes[:MAX_LISTA])} y "
                f"{len(lotes) - MAX_LISTA} más.")
    for r in (c.get("/api/cad/lotes/no-existe"),
              c.post("/api/cad/verificar", json={"vit": VIT_REAL, "lote": "no-existe", "svg": False}),
              c.post("/api/cad/comparar", json={"vit": VIT_REAL, "lotes": ["no-existe"]})):
        assert _detalle(r, 404) == esperado


def test_frase_404_otras_formas():
    assert frase_404(KeyError("No existe el lote 'x'. Disponibles: ['a']")) == "No existe el lote «x». Los que hay: a."
    assert frase_404(KeyError("No existe la VIT 'x'. Disponibles: []")) == (
        "No existe la vivienda tipo «x». No hay viviendas tipo cargadas.")
    assert frase_404(KeyError("zona-9")) == "No encontré «zona-9»."
    msg = "No existe la licitación «x» en el estudio (pasos 01–06)."
    assert frase_404(KeyError(msg)) == msg


@pytest.mark.parametrize("pedido, esperado", [
    (("post", "/api/cad/verificar", {"lote": "el-quisco-01"}), "vit: es obligatorio"),
    (("post", "/api/cad/emplazar/sugerir", {"vit": VIT_REAL, "lote": "el-quisco-01", "n": 50}),
     "n: debe ser menor o igual que 20"),
    (("post", "/api/cad/verificar", {"vit": VIT_REAL, "lote": "el-quisco-01", "emplazamiento": {"x": "uno"}}),
     "emplazamiento.x: debe ser un número; emplazamiento.y: es obligatorio"),
    (("post", "/api/cad/comparar", {"vit": VIT_REAL, "pesos": {"productividad": "mucho"}}),
     "pesos.productividad: debe ser un número"),
    (("get", "/api/cad/zonas/buscar", {"vit": VIT_REAL, "superficie_m2": "mucho"}), "superficie_m2: debe ser un número"),
    (("get", "/api/cad/svg", {"lote": "el-quisco-01"}), "vit: es obligatorio"),
])
def test_validacion_422_en_espanol_con_errores(c, pedido, esperado):
    metodo, ruta, datos = pedido
    r = c.post(ruta, json=datos) if metodo == "post" else c.get(ruta, params=datos)
    assert _detalle(r, 422) == esperado
    errores = r.json()["errores"]
    assert isinstance(errores, list) and errores and all("loc" in e and "type" in e for e in errores)


def test_json_mal_formado_422(c):
    r = c.post("/api/cad/verificar", content=b"{no es json", headers={"content-type": "application/json"})
    assert _detalle(r, 422) == "cuerpo: no es un JSON válido"


def test_pedido_invalido_422_y_falta_licitacion(c):
    r = c.post("/api/cad/verificar", json={"vit": VIT_REAL, "lote": "el-quisco-01", "regimen": "x", "svg": False})
    assert _detalle(r, 422) == "Régimen desconocido «x»: use uno de general, art_6_2_9, ambos."
    assert "errores" not in r.json()
    r = c.get("/api/cad/inicio")
    assert _detalle(r, 422).startswith("Falta el parámetro licitacion")
    r = c.get("/api/cad/zonas/buscar", params={"vit": VIT_REAL})
    assert _detalle(r, 422) == "Indique superficie_m2, o frente_m y fondo_m."


def test_casos_sin_archivo_404_en_espanol(monkeypatch, tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from nextbrick_cad import api

    def falta(*_a, **_k):
        raise FileNotFoundError(2, "No such file or directory", "casos/casos-reales.json")

    monkeypatch.setattr("nextbrick_cad.casos.correr_casos", falta)
    app = FastAPI()
    app.include_router(api.router, prefix="/api/cad")
    r = TestClient(app).get("/api/cad/casos")
    assert _detalle(r, 404) == "No encuentro el archivo de casos reales (casos/casos-reales.json)."
