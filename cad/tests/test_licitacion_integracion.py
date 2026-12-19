"""Integración: la app de la raíz (`api/index.py`) con los dos routers, el estudio de verdad en el mismo proceso.

Necesita las dependencias del estudio (openpyxl, pdfplumber, anthropic…): en el entorno de `cad/` no están y el
test se salta. Para correrlo, desde la raíz del repo:

    PYTHONPATH=cad/src uv run pytest cad/tests/test_licitacion_integracion.py

Nada sale a la red: la UF es la de respaldo del estudio y cualquier `urlopen` falla. La adjudicación se hace en
el repositorio en memoria de este proceso (sin DATABASE_URL) y se deshace al final.
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest
from apoyo import MAULE, MIRADOR, VIT_REAL

RAIZ = Path(__file__).resolve().parents[2]
MSG_MAULE = ("No hay lotes cargados para la región 07 (Maule): se muestran lotes de otras regiones como referencia, "
             "y los precios de los complementos no corresponden a la región.")


@pytest.fixture
def app(monkeypatch):
    for ruta in (RAIZ / "estudio" / "src", RAIZ / "cad" / "src", RAIZ):
        monkeypatch.syspath_prepend(str(ruta))
    try:
        est = importlib.import_module("nextbrick_estudio.api")
        from nextbrick_estudio.pipeline import cargar_recursos
        from nextbrick_estudio.uf import uf_respaldo
        index = importlib.import_module("api.index")
        from fastapi.testclient import TestClient
    except ImportError as e:
        pytest.skip(f"sin las dependencias de la app raíz o del estudio ({e}); ver el docstring")
    for nombre in ("DATABASE_URL", "POSTGRES_URL", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "LLM_PROVIDER",
                   "NEXTBRICK_CAD_HANDOFF_URL", "NEXTBRICK_CAD_HANDOFF", "NEXTBRICK_CAD_DATA"):
        monkeypatch.delenv(nombre, raising=False)
    monkeypatch.setenv("NEXTBRICK_CAD_HANDOFF_ESTUDIO", "1")

    def sin_red(*_a, **_k):
        raise AssertionError("este test no sale a la red")

    monkeypatch.setattr("urllib.request.urlopen", sin_red)
    monkeypatch.setattr(est, "obtener_uf", lambda config, *a, **k: uf_respaldo(cargar_recursos().config.uf))
    from nextbrick_cad import licitacion as L

    def limpiar():
        est.servicio_por_defecto.cache_clear()
        est.repositorio_por_defecto.cache_clear()
        est.historico_por_defecto.cache_clear()
        L.limpiar_cache()

    limpiar()
    cliente = TestClient(index.crear_app())  # igual que en Vercel: los dos routers, montados por api/index.py
    salud = cliente.get("/api/salud").json()
    if not salud["modulos"].get("estudio") or not salud["modulos"].get("cad"):
        limpiar()
        pytest.skip(f"la app raíz no cargó los dos módulos: {salud['modulos']}")
    yield cliente
    limpiar()


def test_cady_lee_la_licitacion_del_estudio_en_el_mismo_proceso(app):
    r = app.get("/api/cad/inicio", params={"licitacion": MAULE})
    assert r.status_code == 200, r.text
    ini = r.json()
    li = ini["licitacion"]
    assert li["fuente"] == "estudio" and li["encontrada"] is True
    assert (li["nombre"], li["region"], li["comuna"]) == ("Eléctricas", "07", "Talca")
    assert li["adjudicada"] is False and li["adjudicacion_fuente"] == "contexto-cad del estudio"
    assert ini["lotes"]["mensaje"] == MSG_MAULE
    # los mismos pesos y la misma UF que da el estudio por su propia ruta
    ctx = app.get(f"/api/estudio/licitaciones/{MAULE}/contexto-cad", params={"preset": "equilibrado"}).json()
    assert ini["pesos"]["valores"] == {k: float(v) for k, v in ctx["pesos_mandante"].items()}
    assert ini["uf_del_dia"]["valor_clp"] == ctx["uf_del_dia"]["valor_clp"]
    assert ini["uf_del_dia"]["ficticio"] is True  # este test usa la UF de respaldo del estudio
    assert "adjudicacion" in ctx  # main ya la manda: Cady la lee de ahí

    # la persona adjudica en el paso 06 (en memoria, en este proceso) y Cady lo sabe al abrir
    oferente = app.get(f"/api/estudio/licitaciones/{MAULE}").json()["cotizaciones"][0]["oferente"]
    try:
        r = app.post(f"/api/estudio/licitaciones/{MAULE}/adjudicacion", json={"oferente": oferente})
        assert r.status_code == 200, r.text
        li = app.get("/api/cad/inicio", params={"licitacion": MAULE}).json()["licitacion"]
        assert li["adjudicada"] is True and li["adjudicatario"] == oferente and li["adjudicatario_corto"]
        r = app.post("/api/cad/verificar", json={"vit": VIT_REAL, "lote": "el-quisco-01", "regimen": "ambos",
                                                 "svg": False, "licitacion": MAULE})
        assert r.status_code == 200, r.text
        bloque = r.json()["licitacion"]
        assert bloque["adjudicatario"] == oferente and bloque["lote_fuera_de_region"] is True
        assert r.json()["general"]["fuente_precios"]["origen"] == "estudio"
    finally:
        app.post(f"/api/estudio/licitaciones/{MAULE}/reiniciar")

    r = app.post("/api/cad/verificar", json={"vit": VIT_REAL, "lote": "el-quisco-01", "svg": False,
                                             "licitacion": MIRADOR, "preset": "precio"})
    assert r.json()["licitacion"]["lote_fuera_de_region"] is False and r.json()["licitacion"]["preset"] == "precio"
    r = app.get("/api/cad/inicio", params={"licitacion": "no-existe"})
    assert r.status_code == 404 and r.json() == {"detail": "No existe la licitación «no-existe» en el estudio (pasos 01–06)."}
    r = app.post("/api/cad/verificar", json={"vit": VIT_REAL, "lote": "el-quisco-01", "svg": False})
    assert r.status_code == 200 and "licitacion" not in r.json()
    assert "nextbrick_estudio" in sys.modules


@pytest.mark.parametrize("preset", ["precio", "equilibrado", "cumplimiento", "integral"])
def test_los_cuatro_presets_del_estudio_de_verdad(app, preset):
    """Los cuatro criterios del estudio por /inicio, /comparar y /verificar. «integral» trae `condiciones`, que no
    depende del lote: no se usa, los otros cinco se reescalan a 100 y la respuesta lo dice."""
    ctx = app.get(f"/api/estudio/licitaciones/{MIRADOR}/contexto-cad", params={"preset": preset}).json()
    recibidos = {k: float(v) for k, v in ctx["pesos_mandante"].items()}
    r = app.get("/api/cad/inicio", params={"licitacion": MIRADOR, "preset": preset})
    assert r.status_code == 200, r.text
    pesos = r.json()["pesos"]
    assert pesos["valores"] == recibidos
    assert abs(sum(pesos["usados"].values()) - 100) < 0.05
    cmp = app.post("/api/cad/comparar", json={"vit": VIT_REAL, "licitacion": MIRADOR, "preset": preset}).json()
    assert cmp["pesos"] == recibidos and cmp["pesos_usados"] == pesos["usados"]
    if "condiciones" in recibidos:
        assert preset == "integral"
        assert [x["criterio"] for x in pesos["no_aplican"]] == ["condiciones"] == cmp["pilares_sin_indicador"]
        assert pesos["notas"] == cmp["notas"] == [
            f"El criterio «integral» da {recibidos['condiciones']:g} % a las condiciones comerciales de las ofertas: "
            "eso no depende del lote, así que ordeno los lotes con los otros cinco, reescalados a 100."]
        assert "condiciones" not in pesos["usados"]
    else:
        assert pesos["usados"] == recibidos and pesos["no_aplican"] == [] and pesos["notas"] == []
    for f in cmp["filas"]:
        aportes = sum(d["aporte"] for d in f["detalle_puntaje"].values() if d["aporte"] is not None)
        assert abs(f["puntaje"] - aportes) < 0.15
    lote = r.json()["lotes"]["lote_inicial"]
    v = app.post("/api/cad/verificar", json={"vit": VIT_REAL, "lote": lote, "svg": False, "licitacion": MIRADOR,
                                             "preset": preset})
    assert v.status_code == 200 and v.json()["licitacion"]["preset"] == preset
