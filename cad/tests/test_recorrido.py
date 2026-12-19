"""Recorrido guiado: la página anima resultados del motor, no números escritos a mano."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
from apoyo import REALES

from nextbrick_cad import recorrido as R
from nextbrick_cad.cli import main
from nextbrick_cad.datos import Datos
from nextbrick_cad.emplazar import Posicion
from nextbrick_cad.motor import evaluar
from nextbrick_cad.verificar import origen_lote

CABE = {"cabe", "cabe_con_complementos", "cabe_sujeto_a_confirmacion"}


@pytest.fixture(scope="module")
def datos() -> Datos:
    return Datos(REALES)


@pytest.fixture(scope="module")
def D(datos):
    return R.datos_recorrido(datos)


@pytest.fixture(scope="module")
def pagina(datos) -> str:
    return R.generar_recorrido(datos)


def _visible(D) -> str:
    """Todo el texto que la página muestra (paneles, chips, tarjetas), sin los resultados crudos del motor."""
    partes = [D["cartera"], D["complementos"]]
    for p in D["pasos"]:
        partes += [p["titulo"], p["subtitulo"]] + [c["txt"] for c in p["chips"]] + [f["panel"] for f in p["fases"]]
    return "\n".join(partes)


def test_pasos_y_fases(D):
    assert len(D["pasos"]) == 12
    assert sum(len(p["fases"]) for p in D["pasos"]) == 22
    ids = [p["id"] for p in D["pasos"]]
    assert len(set(ids)) == len(ids)
    assert ids[0] == "casa" and ids[-1] == "cierre"
    corrida = next(p for p in D["pasos"] if p["id"] == "corrida")
    assert len(corrida["fases"]) == 4  # centrada, corrida, en 3D, la mejor posición


def test_resultados_iguales_a_evaluar(datos, D):
    """Cada resultado incrustado es exactamente lo que devuelve `evaluar` (con la misma posición en el caso corrido)."""
    res = D["resultados"]
    assert len(res) >= 8
    for clave, r in res.items():
        vit, lote, reg, *resto = clave.split("__")
        pos = None
        if resto == ["corrida"]:
            e = evaluar(datos, vit, lote, regimen=reg).verificacion.emplazamiento
            dx, dy = e.marco.vector_a_mundo(-R.CORRIMIENTO_M, 0.0)
            pos = Posicion(e.origen[0] + dx, e.origen[1] + dy, e.rotacion_grados)
        else:
            assert not resto, clave
        assert r == evaluar(datos, vit, lote, regimen=reg, posicion=pos).a_dict(), clave


def test_la_historia_que_cuenta_es_la_del_motor(D):
    """Si los datos cambian y el relato deja de ser cierto, esta prueba avisa."""
    res = D["resultados"]
    auto = res[f"{R.VIT}__{R.LOTE_INICIO}__general"]
    corr = res[f"{R.VIT}__{R.LOTE_INICIO}__general__corrida"]
    assert auto["veredicto"] in CABE and corr["veredicto"] == "no_cabe"
    assert {c["id"] for c in corr["chequeos"] if c["estado"] == "no_cumple"} >= {"distanciamientos", "rasante"}
    pv_g, pv_a = res[f"{R.VIT}__{R.LOTE_629}__general"], res[f"{R.VIT}__{R.LOTE_629}__art_6_2_9"]
    assert pv_g["veredicto"] == "no_cabe" and pv_a["veredicto"] in CABE
    # la mejor posición propuesta es donde el motor pone la casa, y todas las propuestas caben
    sug = D["escenas"]["eq"]["sugerencias"]
    assert sug and all(s["veredicto"] in CABE for s in sug)
    e = auto["emplazamiento"]
    assert (sug[0]["emplazamiento"]["x"], sug[0]["emplazamiento"]["y"]) == pytest.approx((e["origen"][0], e["origen"][1]), abs=0.01)


def test_lotes_mapeados_y_ficticios_bien_rotulados(datos, D):
    """Los sitios de OSM no se llaman «lote real» ni «predio inscrito», y ningún lote ficticio se llama real."""
    txt = _visible(D)
    assert "predio inscrito" not in txt and "lote real" not in txt and "sitio real" not in txt
    assert "sitio mapeado en OpenStreetMap" in txt
    tarjetas = re.findall(r'<div class="tarjeta-lote [^"]*"[^>]*data-lote="([^"]*)"[^>]*>(.*?)</div><div class="luces">', D["cartera"])
    cartera = R.lotes_cartera(datos)
    assert len(tarjetas) == len(cartera)
    assert not any(origen_lote(lo)["tipo"] == "real_minvu" for lo in cartera.values())
    for lid, lo in cartera.items():
        ol = origen_lote(lo)
        card = next(c for t, c in tarjetas if t == lid)
        if ol["tipo"] == "ficticio":
            assert "lote ficticio" in card and "OSM" not in card, lid
        else:
            assert "mapeado en OSM" in card, lid


def test_sitios_minvu_fuera_de_la_cartera_y_con_enlace_al_match(datos, D, pagina):
    """Los sitios de conjuntos completos no se comparan con los lotes: el paso 11 lo dice y el cierre enlaza el match."""
    minvu = [lid for lid, lo in datos.lotes().items() if origen_lote(lo)["tipo"] == "real_minvu"]
    assert len(minvu) == 18  # 14 de lotes-reales.json + 4 de lotes-en-altura.json
    assert not any(f'data-lote="{lid}"' in D["cartera"] for lid in minvu)
    paso = next(p for p in D["pasos"] if p["id"] == "donde-mas")
    assert any("18 sitios de proyectos Minvu" in c["txt"] for c in paso["chips"])
    assert '"match":"match.html"' in pagina and "Buscar lote para una casa" in pagina


def test_cartera_ordenada_y_sitios_osm_primero(datos, D):
    orden = R.ORDEN_VEREDICTO
    filas = []
    for lid, x in D["cartera_resumen"].items():
        filas.append((min(orden.index(v) for v in x["veredictos"].values()), orden.index(x["veredictos"]["general"]), x["ficticio"]))
    assert filas == sorted(filas)


def test_boton_autocad_con_datos_validos(datos, D):
    """Cada paso con un lote dice qué abrir en AutoCAD; las tarjetas también. Siempre una VIT, un lote y un régimen que existen."""
    pares = [f["ac"] for p in D["pasos"] for f in p["fases"] if f.get("ac")]
    pares += [json.loads(m.replace("&quot;", '"')) for m in re.findall(r'data-ac="([^"]*)"', D["cartera"])]
    assert len(pares) >= 20
    for ac in pares:
        assert set(ac) == {"vit", "lote", "regimen"}
        datos.vit(ac["vit"]), datos.lote(ac["lote"])
        assert ac["regimen"] in ("general", "art_6_2_9")
    con_lote = [p["id"] for p in D["pasos"] if p["escenario"] in ("plano", "iso", "cierre")]
    for p in D["pasos"]:
        if p["id"] in con_lote:
            assert all(f.get("ac") for f in p["fases"]), p["id"]


def test_pagina_autocontenida(pagina):
    assert len(pagina.encode("utf-8")) < 3_000_000
    assert pagina.startswith("<!DOCTYPE html>")
    # nada se carga de afuera: ni scripts, ni hojas de estilo, ni imágenes, ni fuentes
    assert not re.search(r'<script[^>]+src=', pagina)
    assert not re.search(r'<link[^>]+href="(https?:)?//', pagina)
    assert not re.search(r'<img[^>]+src="(https?:)?//', pagina)
    assert not re.search(r'url\(\s*["\']?(https?:)?//', pagina)
    assert 'id="nb-recorrido-datos"' in pagina
    # el puente a AutoCAD es opcional y solo local
    assert "http://127.0.0.1:8765" in pagina
    assert "Abrir en AutoCAD" in pagina


def test_cli_escribe_el_archivo(tmp_path, capsys):
    assert main(["--datos", str(REALES), "recorrido", "--salida", str(tmp_path)]) == 0
    f = tmp_path / "recorrido.html"
    assert f.exists() and f.stat().st_size > 100_000
    assert "recorrido.html" in capsys.readouterr().out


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


def test_api_recorrido(cliente):
    r = cliente.get("/api/cad/recorrido")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    m = re.search(r'<script[^>]*id="nb-recorrido-datos"[^>]*>(.*?)</script>', r.text, re.S)
    assert m and json.loads(m.group(1))["galeria"] == "/api/cad/demo"  # la galería, en la misma API


def test_recorrido_y_api_no_necesitan_mcp():
    """La app raíz corre en Python 3.12 sin el paquete `mcp`: importar la API y el recorrido no debe pedirlo."""
    src = Path(__file__).resolve().parents[1] / "src"
    codigo = ("import sys; import nextbrick_cad.api, nextbrick_cad.recorrido; "
              "assert not any(m == 'mcp' or m.startswith('mcp.') for m in sys.modules), 'mcp importado'")
    subprocess.run([sys.executable, "-c", codigo], check=True, cwd=src)
