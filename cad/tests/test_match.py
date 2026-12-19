"""Página de match casa ↔ lote: lo que muestra sale del motor, sirve sin conexión y habla con el puente de AutoCAD."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
from apoyo import REALES

from nextbrick_cad import match as MT
from nextbrick_cad.cli import main
from nextbrick_cad.datos import Datos
from nextbrick_cad.motor import evaluar
from nextbrick_cad.verificar import origen_lote

JS = (Path(MT.__file__).with_name("activos_match") / "match.js").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def datos() -> Datos:
    return Datos(REALES)


@pytest.fixture(scope="module")
def pagina(datos) -> str:
    return MT.generar_match(datos)


def _D(html: str) -> dict:
    m = re.search(r'<script type="application/json" id="nb-match-datos">(.*?)</script>', html, re.S)
    assert m, "faltan los datos embebidos"
    return json.loads(m.group(1))


@pytest.fixture(scope="module")
def D(pagina) -> dict:
    return _D(pagina)


# ---------------------------------------------------------------- la página


def test_autocontenida_y_liviana(pagina):
    assert len(pagina.encode("utf-8")) < 3_000_000
    assert not re.search(r'<script[^>]+src=|<link[^>]+href="https?:', pagina), "sin CDN ni archivos externos"
    assert pagina.count("</script>") == 2  # los datos y el JS: nada del JSON cierra la etiqueta antes de tiempo


def test_casa_destacada_y_lotes_en_orden(D, datos):
    assert D["destacada"] == "baumax-pequeno-condominio-3p" == D["orden_vits"][0]
    assert set(D["vits"]) == set(datos.vits())
    tipos = [D["lotes"][lid]["origen"]["tipo"] for lid in D["orden_lotes"]]
    assert tipos == sorted(tipos, key=["real_minvu", "real_osm", "real", "ficticio"].index), "reales primero"
    assert tipos.count("real_minvu") == 18 and tipos.count("real_osm") == 5  # + lotes-en-altura.json
    assert set(D["orden_lotes"]) == set(datos.lotes())
    for lid in D["orden_lotes"]:
        L, ol = D["lotes"][lid], origen_lote(datos.lote(lid))
        assert L["origen"]["tipo"] == ol["tipo"] and L["ficticio"] == (ol["tipo"] == "ficticio")
        assert L["conjunto"] == (ol["tipo"] == "real_minvu")


def test_resultados_embebidos_iguales_al_motor(D, datos):
    """Cada VIT × lote × régimen: el veredicto, el estado y la frase de cada chequeo son los de `evaluar`."""
    assert len(D["res"]) == len(datos.vits()) * len(datos.lotes())
    for clave, r in D["res"].items():
        vid, lid = clave.split("|")
        d = evaluar(datos, vid, lid, regimen="ambos").a_dict()
        assert r["c"] == d["comparacion"]
        for reg, k in (("general", "g"), ("art_6_2_9", "a")):
            esp, got = d[reg], r[k]
            assert got["v"] == esp["veredicto"] and got["t"] == esp["titular"], clave
            assert [(c[0], c[4], c[3]) for c in got["ch"]] == [(c["id"], c["estado"], c["frase"]) for c in esp["chequeos"]]
            assert [(c[0], c[4]) for c in got["cd"]] == [(c["id"], c["estado"]) for c in esp.get("condiciones_regimen") or []]
            assert got["e"]["r"] == pytest.approx(esp["emplazamiento"]["rotacion_grados"], abs=1e-3)
            assert got["pf"] == esp["precios_ficticios"]
            for c in got["ch"]:  # cada cifra con su fuente
                assert c[8] is not None and D["F"][c[8]]["texto"], (clave, c[0])


def test_sin_dato_no_es_cero(D, datos):
    """Un valor o un límite que el motor no tiene llega como null (la página escribe «sin dato»), nunca como 0."""
    n = 0
    for clave in ("baumax-pequeno-condominio-3p|lo-barnechea-r01", "promet-1-piso|puerto-varas-01"):
        vid, lid = clave.split("|")
        d = evaluar(datos, vid, lid, regimen="ambos").a_dict()
        for reg, k in (("general", "g"), ("art_6_2_9", "a")):
            for got, esp in zip(D["res"][clave][k]["ch"], d[reg]["chequeos"], strict=True):
                assert (got[5] is None) == (esp["valor"] is None) and (got[6] is None) == (esp["limite"] is None)
                n += esp["limite"] is None
    assert n, "estos casos tienen límites sin dato"
    assert "'sin dato'" in JS and "límite sin dato" in JS


def test_etiquetas_de_origen(pagina, D):
    assert "Polígonos de proyectos Minvu (geoide)" in JS and "Sitio de un conjunto completo, no un lote individual" in JS
    assert "Lotes ficticios (casos de enseñanza)" in JS
    minvu = [D["lotes"][lid] for lid in D["orden_lotes"] if D["lotes"][lid]["conjunto"]]
    assert all(L["caso"] and L["caso"].get("n_viviendas") for L in minvu)
    # sin los predios del SIT municipal ni datos personales
    for x in ("3046-009", "3505-012", "lo-barnechea-r04", "lo-barnechea-r05"):
        assert x not in pagina


def test_complementos_con_etiqueta_de_precios(D):
    con = [r[k] for r in D["res"].values() for k in ("g", "a") if r[k]["fi"]]
    assert con and all(isinstance(x["pf"], bool) and x["ep"] for x in con)
    assert "precios de ejemplo (ficticios)" in JS


# ---------------------------------------------------------------- enlaces, movimiento y AutoCAD


def test_enlaces_directos(D):
    for p in ("'vit'", "'lote'", "'regimen'", "'licitacion'", "'preset'", "'puente'"):
        assert f"Q.get({p})" in JS
    assert "history.replaceState" in JS
    # ?puente= solo a este computador
    assert r"/^http:\/\/(127\.0\.0\.1|localhost)(:\d{2,5})?$/" in JS
    assert D["puente"] == MT.PUENTE == "http://127.0.0.1:8765"


def test_mover_usa_la_api_y_avisa_sin_conexion(D):
    assert D["modo"] == "estatico"
    for ruta in ("'/verificar'", "'/emplazar/sugerir'"):
        assert f"api({ruta}" in JS
    assert "Sin conexión: se ve la casa donde la ubica el motor" in JS


def test_puente_de_autocad(D):
    for ruta in ("/autocad/estado", "/autocad/dibujar", "/autocad/mover", "/autocad/pendiente/", "/autocad/abrir"):
        assert ruta in JS
    for txt in ("Abrir en AutoCAD", "Copiar enlace", "puente apagado", "AutoCAD muestra ahora",
                "Traer lo que está en AutoCAD"):
        assert txt in JS
    assert "status !== 404" in JS and "err.status === 404" in JS  # puente antiguo: sin abrir ni mover, sin ruido


def test_dxf_sin_conexion_con_los_nombres_de_la_galeria():
    from nextbrick_cad.servicios import nombre_archivo

    assert nombre_archivo("v", "l", "general", "dxf") == "v__l__general.dxf"
    assert "`dxf/${S.vit}__${S.lote}__${reg}.dxf`" in JS


def test_cli_escribe_la_pagina(tmp_path, capsys, monkeypatch):
    llamadas = []
    monkeypatch.setattr(MT, "escribir_dxf", lambda datos, carpeta: llamadas.append(carpeta) or 0)
    assert main(["--datos", str(REALES), "match", "--salida", str(tmp_path)]) == 0
    f = tmp_path / "match.html"
    assert f.exists() and f.stat().st_size > 500_000
    assert llamadas == [tmp_path / "dxf"]
    assert "match.html" in capsys.readouterr().out
    D = _D(f.read_text(encoding="utf-8"))
    assert (D["galeria"], D["recorrido"]) == ("index.html", "recorrido.html")


def test_galeria_y_recorrido_enlazan_al_match(datos):
    from nextbrick_cad.galeria import generar_demo

    assert 'href="match.html"' in generar_demo(datos)
    assert 'href="/api/cad/match"' in generar_demo(datos, modo="api", base_api="/api/cad")


# ---------------------------------------------------------------- la API


@pytest.fixture
def cliente(monkeypatch):
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from nextbrick_cad.api import router

    monkeypatch.setenv("NEXTBRICK_CAD_DATA", str(REALES))
    app = FastAPI()
    app.include_router(router, prefix="/api/cad")
    return TestClient(app)


def test_api_match(cliente):
    r = cliente.get("/api/cad/match?vit=promet-1-piso&lote=el-quisco-01&regimen=art_6_2_9")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    D = _D(r.text)
    assert (D["modo"], D["base_api"], D["galeria"], D["recorrido"]) == ("api", "/api/cad", "/api/cad/demo", "/api/cad/recorrido")


def test_api_lo_que_lee_la_pagina_al_mover(cliente, datos):
    """La forma de /verificar y /emplazar/sugerir que lee `desdeApi` en el JS; y el veredicto, el del motor."""
    s = cliente.post("/api/cad/emplazar/sugerir", json={"vit": "baumax-pequeno-condominio-3p", "lote": "el-quisco-01",
                                                         "regimen": "general", "n": 1}).json()
    pos = s["sugerencias"][0]["emplazamiento"]
    assert set(pos) >= {"x", "y", "rotacion_grados"}
    pos = {"x": pos["x"], "y": pos["y"] - 5, "rotacion_grados": pos["rotacion_grados"]}  # 5 m hacia la calle
    r = cliente.post("/api/cad/verificar", json={"vit": "baumax-pequeno-condominio-3p", "lote": "el-quisco-01",
                                                 "regimen": "ambos", "svg": False, "emplazamiento": pos}).json()
    for reg in ("general", "art_6_2_9"):
        g = r[reg]
        assert {"veredicto", "titular", "chequeos", "emplazamiento", "fichas", "no_revisado", "observaciones"} <= set(g)
        assert {"origen", "rotacion_grados", "huella", "area_edificable"} <= set(g["emplazamiento"])
        assert all("geometria_falla" in c for c in g["chequeos"])
    from nextbrick_cad.emplazar import Posicion

    ev = evaluar(datos, "baumax-pequeno-condominio-3p", "el-quisco-01", regimen="ambos", posicion=Posicion(**pos))
    assert r["general"]["veredicto"] == ev.general.veredicto == "no_cabe"
    assert r["art_6_2_9"]["veredicto"] == ev.art_6_2_9.veredicto


def test_match_y_api_no_necesitan_mcp():
    """La app raíz corre en Python 3.12 sin el paquete `mcp`: importar la API y el match no debe pedirlo."""
    src = Path(__file__).resolve().parents[1] / "src"
    codigo = ("import sys; import nextbrick_cad.api, nextbrick_cad.match; "
              "assert not any(m == 'mcp' or m.startswith('mcp.') for m in sys.modules), 'mcp importado'")
    subprocess.run([sys.executable, "-c", codigo], check=True, cwd=src)
