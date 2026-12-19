"""Entorno de OpenStreetMap bajo los dibujos: se carga en metros del lote, es honesto (ubicación ilustrativa
en los lotes ficticios, atribución) y es SOLO visual: el resultado del motor es idéntico con o sin él."""

import json
import math

import pytest
from apoyo import FIXTURES, REALES, VIT_REAL
from shapely.geometry import Polygon

from nextbrick_cad import servicios as S
from nextbrick_cad.contexto import ATRIBUCION, ETIQUETA_ILUSTRATIVA, Contexto
from nextbrick_cad.datos import Datos, ErrorDatos, contexto_desde_dict
from nextbrick_cad.motor import evaluar
from nextbrick_cad.svg import dibujar_svg

LOTES_JSON = sorted((REALES / "lotes").glob("*.json"))


def _lotes_crudos() -> dict:
    return {lo["id"]: lo for ruta in LOTES_JSON for lo in json.loads(ruta.read_text(encoding="utf-8"))["lotes"]}


def _sin_svg(d):
    if isinstance(d, dict):
        return {k: _sin_svg(v) for k, v in d.items() if k not in ("svg", "svg_isometrico", "error_isometrico")}
    return d


# --------------------------------------------------------------------------- cargador


def test_contexto_de_lote_real(reales):
    ctx = reales.contexto_de("lo-barnechea-04")
    assert isinstance(ctx, Contexto)
    assert not ctx.ubicacion_ilustrativa and ctx.etiqueta is None
    assert ctx.rotacion_grados == 0.0 and ctx.norte() == pytest.approx((0.0, 1.0))
    assert ctx.calles and ctx.edificios
    assert any(c.nombre == "Avenida Las Condes" for c in ctx.calles)
    assert ctx.atribucion == ATRIBUCION and "OpenStreetMap" in ctx.fuente["texto"]
    # metros del lote: lo dibujado queda alrededor del polígono, no a kilómetros
    lote = Polygon(reales.lote("lo-barnechea-04").poligono)
    assert all(e.geom.distance(lote) < 200 for e in ctx.edificios)
    # ningún edificio del entorno cae dentro del sitio (el motor lo supone libre)
    assert all(e.geom.intersection(lote).area < 1.0 for e in ctx.edificios)


def test_contexto_real_calza_con_la_calle_de_frente(reales):
    """En un lote real, la calle de OSM del frente pasa a ~medio ancho de calle del deslinde de frente."""
    lo = reales.lote("lo-barnechea-04")
    ctx = reales.contexto_de(lo.id)
    p0, p1 = lo.poligono[lo.frente_arista], lo.poligono[(lo.frente_arista + 1) % len(lo.poligono)]
    medio = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
    from shapely.geometry import Point

    d = min(c.geom.distance(Point(medio)) for c in ctx.calles if c.nombre == "Avenida Las Condes")
    assert d == pytest.approx(lo.ancho_calle_m / 2, abs=2.0)


def test_lotes_ficticios_ubicacion_ilustrativa(reales):
    crudos = _lotes_crudos()
    con, sin = [], []
    for lid, lo in sorted(reales.lotes().items()):
        ctx = reales.contexto_de(lid)
        if ctx is None:
            sin.append(lid)
            continue
        con.append(lid)
        crudo = crudos[lid]
        # el origen del archivo de contexto es el que quedó anotado en el lote
        assert crudo["origen_local"]["lon"] == pytest.approx(ctx.origen["lon"])
        assert crudo["origen_local"]["lat"] == pytest.approx(ctx.origen["lat"])
        assert crudo["origen_local"]["rotacion_grados"] == pytest.approx(ctx.rotacion_grados)
        # un lote ficticio nunca se presenta como real
        assert ctx.ubicacion_ilustrativa == lo.ficticio
        assert bool(crudo.get("ubicacion_ilustrativa")) == lo.ficticio
        if lo.ficticio:
            assert ctx.etiqueta == ETIQUETA_ILUSTRATIVA
            # el frente queda sobre una calle real, a medio ancho de su eje (la calle del motor cae sobre la real)
            p0, p1 = lo.poligono[lo.frente_arista], lo.poligono[(lo.frente_arista + 1) % len(lo.poligono)]
            from shapely.geometry import LineString

            frente = LineString([p0, p1])
            d = min(c.geom.distance(frente) for c in ctx.calles)
            assert d == pytest.approx((lo.ancho_calle_m or 8.0) / 2, abs=0.6), lid
    assert len(con) >= 10, (con, sin)


def test_contexto_sin_archivo_o_id_raro(reales, datos):
    assert datos.contexto_de("prueba-01") is None  # los fixtures no traen entorno
    assert reales.contexto_de("../lotes/lotes-ejemplo") is None
    assert reales.contexto_de("") is None


def test_contexto_mal_formado_es_error_claro():
    with pytest.raises(ErrorDatos):
        contexto_desde_dict({"type": "FeatureCollection", "lote": "x", "origen": {"lon": 0, "lat": 0},
                             "features": [{"type": "Feature", "properties": {"tipo": "ovni"},
                                           "geometry": {"type": "Point", "coordinates": [0, 0]}}]}, "x", "x")
    with pytest.raises(ErrorDatos):
        contexto_desde_dict({"type": "FeatureCollection", "lote": "otro", "origen": {"lon": 0, "lat": 0},
                             "features": []}, "x", "x")


def test_contexto_roto_no_tumba_el_veredicto(tmp_path):
    import shutil

    raiz = tmp_path / "data"
    shutil.copytree(FIXTURES, raiz)
    (raiz / "contexto").mkdir()
    (raiz / "contexto" / "prueba-01.json").write_text("{no es json", encoding="utf-8")
    d = Datos(raiz)
    ev = evaluar(d, "vit-prueba", "prueba-01")
    assert ev.contexto is None and ev.veredicto
    assert any("Contexto del lote prueba-01" in a for a in d.avisos)


# --------------------------------------------------------------------------- solo visual


@pytest.mark.parametrize("lid", ["el-quisco-01", "lo-barnechea-02", "lo-barnechea-04", "puerto-varas-02",
                                 "nueva-imperial-02"])
def test_el_contexto_no_cambia_el_resultado(reales, lid):
    ev = evaluar(reales, VIT_REAL, lid, regimen="ambos")
    assert ev.general.contexto is not None
    con = S.resultado(ev, con_svg=True, contexto=True)
    sin = S.resultado(ev, con_svg=True, contexto=False)
    assert _sin_svg(con) == _sin_svg(sin)
    assert con["general"]["svg"] != sin["general"]["svg"]  # el dibujo sí cambia
    # y es el mismo resultado que con unos datos sin ningún contexto
    vacio = Datos(REALES)
    vacio._contextos.update({x: None for x in vacio.lotes()})
    ev0 = evaluar(vacio, VIT_REAL, lid, regimen="ambos")
    assert ev0.general.contexto is None
    assert ev0.a_dict() == ev.a_dict()


def test_planta_con_y_sin_contexto(reales):
    ev = evaluar(reales, VIT_REAL, "el-quisco-01")
    con, sin = dibujar_svg(ev), dibujar_svg(ev, contexto=False)
    assert 'id="contexto"' in con and 'id="contexto"' not in sin
    assert ATRIBUCION in con and ATRIBUCION not in sin
    assert ETIQUETA_ILUSTRATIVA in con and ETIQUETA_ILUSTRATIVA not in sin
    assert "Atolón" in con  # la calle real, con su nombre
    # el norte gira con la ubicación ilustrativa; sin contexto queda arriba
    assert 'id="norte"' in con and "rotate(" in con.split('id="norte"')[1].split("</g>")[0]
    assert "rotate(" not in sin.split('id="norte"')[1].split("</g>")[0]
    real = dibujar_svg(evaluar(reales, VIT_REAL, "lo-barnechea-04"))
    assert ETIQUETA_ILUSTRATIVA not in real and ATRIBUCION in real


def test_isometrica_con_y_sin_contexto(reales):
    ev = evaluar(reales, VIT_REAL, "lo-barnechea-04")
    con, sin = dibujar_svg(ev, "isometrica"), dibujar_svg(ev, "isometrica", contexto=False)
    assert 'id="iso-contexto"' in con and 'id="iso-vecinos"' in con and "nb-iso-vecino" in con
    assert 'id="iso-contexto"' not in sin and "nb-iso-vecino" not in sin
    assert "OpenStreetMap" in con and "1 piso supuesto" in con  # hay vecinos sin altura en OSM
    ilus = dibujar_svg(evaluar(reales, VIT_REAL, "el-quisco-01"), "isometrica")
    assert ETIQUETA_ILUSTRATIVA in ilus


@pytest.mark.parametrize("lid", ["el-quisco-01", "lo-barnechea-04", "puerto-varas-01", "nueva-imperial-02"])
def test_rotulos_del_entorno_no_se_montan(reales, lid):
    from apoyo import choques_texto

    for reg in ("general", "art_6_2_9"):
        svg = dibujar_svg(evaluar(reales, VIT_REAL, lid, regimen=reg))
        assert not choques_texto(svg, "planta"), (lid, reg, choques_texto(svg, "planta"))


# --------------------------------------------------------------------------- puertas: API y CLI


@pytest.fixture
def cliente_real(monkeypatch):
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from nextbrick_cad.api import router

    monkeypatch.setenv("NEXTBRICK_CAD_DATA", str(REALES))
    app = FastAPI()
    app.include_router(router, prefix="/api/cad")
    return TestClient(app)


def test_api_contexto(cliente_real):
    q = f"/api/cad/svg?vit={VIT_REAL}&lote=lo-barnechea-04"
    con, sin = cliente_real.get(q), cliente_real.get(q + "&contexto=false")
    assert con.status_code == sin.status_code == 200
    assert 'id="contexto"' in con.text and 'id="contexto"' not in sin.text
    iso = cliente_real.get(q + "&vista=isometrica&contexto=false")
    assert iso.status_code == 200 and "iso-contexto" not in iso.text
    a = cliente_real.post("/api/cad/verificar", json={"vit": VIT_REAL, "lote": "el-quisco-01", "contexto": False}).json()
    b = cliente_real.post("/api/cad/verificar", json={"vit": VIT_REAL, "lote": "el-quisco-01"}).json()
    assert 'id="contexto"' not in a["svg"] and 'id="contexto"' in b["svg"]
    assert _sin_svg(a) == _sin_svg(b)


def test_cli_contexto(tmp_path):
    from nextbrick_cad.cli import main

    for v, carpeta in (("true", "con"), ("false", "sin")):
        assert main(["--datos", str(REALES), "verificar", "--vit", VIT_REAL, "--lote", "puerto-varas-02",
                     "--salida", str(tmp_path / carpeta), "--contexto", v]) == 0
    assert 'id="contexto"' in (tmp_path / "con" / "plano.svg").read_text(encoding="utf-8")
    assert 'id="contexto"' not in (tmp_path / "sin" / "plano.svg").read_text(encoding="utf-8")
    assert json.loads((tmp_path / "con" / "resultado.json").read_text(encoding="utf-8")) == \
        json.loads((tmp_path / "sin" / "resultado.json").read_text(encoding="utf-8"))


def test_resumen_del_contexto(reales):
    r = reales.contexto_de("puerto-varas-01").resumen()
    assert r["atribucion"] == ATRIBUCION and r["n_edificios"] > 0 and not r["ubicacion_ilustrativa"]
    assert math.isfinite(r["origen"]["lon"])
