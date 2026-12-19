"""Cady: el detalle constructivo de un proyecto y sus alternativas más económicas o más ecológicas."""

from __future__ import annotations

import json
from pathlib import Path

import ezdxf
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from nextbrick_cad import api, servicios
from nextbrick_cad.detalles import cargar_catalogo, detalles_del_proyecto
from nextbrick_cad.dxf3d import exportar_dxf_3d
from nextbrick_cad.proyectos import cargar_proyecto

PROYECTOS = ("mirador-los-aromos", "parque-los-boldos")


def _detalle(pid: str, did: str) -> dict:
    return next(d for d in detalles_del_proyecto(pid)["detalles"] if d["id"] == did)


def _alt(d: dict, aid: str) -> dict:
    return next(a for a in d["alternativas"] if a["id"] == aid)


def test_el_catalogo_no_trae_fuentes_provisionales():
    cat = cargar_catalogo()
    for fid, f in cat["fuentes"].items():
        assert not f.get("provisional"), fid
        assert f["titulo"] and f["url"].startswith("https://") and ".invalid" not in f["url"], fid
    usadas = {m["fuente"] for m in cat["materiales"].values() if m.get("fuente")}
    usadas |= {z["fuente"] for z in cat["zonas"].values()} | {r["fuente"] for r in cat["resistencias_superficiales"].values()}
    assert usadas <= set(cat["fuentes"])
    assert "por confirmar" not in json.dumps(cat, ensure_ascii=False)


@pytest.mark.parametrize("pid", PROYECTOS)
def test_sin_fuente_no_se_muestra(pid):
    r = detalles_del_proyecto(pid)
    assert r["ficticio"] and "ficticio" in r["aviso"] and "Sin fuente, no se muestra" in r["regla"]
    assert [d["codigo"] for d in r["detalles"]] == ["D1", "D2", "D3", "D4"]
    for d in r["detalles"]:
        assert d["actual"]["fuentes"]
        for a in d["alternativas"]:
            assert a["fuentes"] and all(f["url"].startswith("https://") for f in a["fuentes"]), a["id"]
            assert a["gana"] and a["cuesta"] and a["costo"]["orden_es"] == "criterio del equipo, no un precio"
    d1 = _detalle(pid, "muro-canto-losa")
    assert [x["id"] for x in d1["descartadas"]] == ["liviana"]   # la fachada liviana no tiene fuente verificada
    assert "liviana" not in [a["id"] for a in d1["alternativas"]]


def test_el_muro_de_los_aromos_calza_con_la_ficha_oficial():
    # Hormigón 200 mm: el Listado Oficial da 0,77 con 40 mm por dentro (con yeso-cartón) y 0,57 con 60 mm por fuera.
    d = _detalle("mirador-los-aromos", "muro-canto-losa")
    assert d["exigencia"]["zona"] == "D" and d["exigencia"]["valor"] == 0.80
    t = d["actual"]["termica"]
    assert t["u_pano"] == 0.79 and t["u_canto"] == 3.42 and t["u_medio"] == 0.95 and d["actual"]["cumple"] is True
    assert _alt(d, "exterior")["termica"]["u_pano"] == 0.57 == _alt(d, "exterior")["termica"]["u_canto"]
    assert _alt(d, "exterior")["mejora"]["perdida_envolvente_pct"] == 40


def test_el_muro_de_los_boldos_no_cumple_su_zona_y_las_dos_alternativas_si():
    d = _detalle("parque-los-boldos", "muro-canto-losa")
    assert d["exigencia"]["zona"] == "E" and d["exigencia"]["valor"] == 0.60 and "PDA" in d["exigencia"]["nota"]
    assert d["actual"]["termica"]["u_pano"] == 0.81 and d["actual"]["cumple"] is False
    assert d["actual"]["termica"]["perdida_por_canto_pct"] == 22
    for aid in ("exterior", "mas-espesor"):
        assert _alt(d, aid)["cumple"] is True and _alt(d, aid)["termica"]["u_pano"] == 0.58
    assert _alt(d, "mas-espesor")["termica"]["u_canto"] == 3.82   # por dentro, el canto de losa queda igual
    assert d["optimas"] == {"ecologica": "exterior", "economica": "mas-espesor"}
    assert "referencia" in _alt(d, "exterior")["costo"] and "total_uf" not in _alt(d, "exterior")["costo"]


def test_el_yeso_carton_se_dibuja_pero_no_suma():
    capas = _detalle("parque-los-boldos", "muro-canto-losa")["actual"]["termica"]["capas"]
    yeso = next(c for c in capas if c["material"] == "yeso_carton")
    assert yeso["no_cuenta"] and yeso["r"] is None and yeso["lambda"] is None


@pytest.mark.parametrize("pid, zona, minimo, mm", [("mirador-los-aromos", "D", 263, 95), ("parque-los-boldos", "E", 303, 110)])
def test_la_cubierta_se_compara_por_el_r100_del_aislante(pid, zona, minimo, mm):
    d = _detalle(pid, "cubierta")
    assert d["exigencia"] == {**d["exigencia"], "zona": zona, "tipo": "r100_min", "valor": minimo}
    assert d["actual"]["cumple"] is None and d["actual"]["termica"]["r100"] == 0   # sin aislación rotulada: no se afirma
    a = _alt(d, "sobre-losa")
    eps = next(c for c in a["termica"]["capas"] if c["material"] == "eps_30")
    assert eps["mm"] == mm and a["termica"]["r100"] >= minimo and a["cumple"] is True


def test_el_hormigon_y_las_ventanas():
    d = _detalle("mirador-los-aromos", "hormigon-mezcla")
    assert d["actual"]["carbono"]["kg_por_unidad"] == 206 and _alt(d, "adiciones")["mejora"]["carbono_pct"] == 10
    assert _alt(d, "adiciones")["mejora"]["carbono_t"] > 20 and "cálculo propio" in d["metodo"]
    v = _detalle("mirador-los-aromos", "ventanas")
    assert v["actual"]["termica"] == {**v["actual"]["termica"], "u_medio": 2.9, "declarado": True}
    assert _alt(v, "lowe")["mejora"]["perdida_envolvente_pct"] == 14 and "vidrio solo" in v["metodo"]


def test_las_optimas_traen_una_linea_por_detalle():
    r = detalles_del_proyecto("parque-los-boldos")
    assert [f["codigo"] for f in r["optimas"]["ecologica"]] == ["D1", "D2", "D3", "D4"]
    eco, uf = r["optimas"]["ecologica"][0], r["optimas"]["economica"][0]
    assert eco["linea"].startswith("D1 Muro perimetral y canto de losa: A · Aislación continua por el exterior (41 % menos")
    assert "pasa a cumplir la exigencia de la zona térmica E" in eco["linea"] and uf["alternativa"] == "mas-espesor"


@pytest.mark.parametrize("pid", PROYECTOS)
def test_el_dxf_trae_la_hoja_las_mejoras_y_las_vistas(pid, tmp_path):
    doc = ezdxf.readfile(exportar_dxf_3d(cargar_proyecto(pid), tmp_path / "p.dxf", vista="2d"))
    assert not doc.audit().errors
    capas = {c.dxf.name: c for c in doc.layers}
    assert {"NBDET-ACTUAL", "NBDET-NUEVO", "NBOPT-ECO-2D", "NBOPT-ECO-3D", "NBOPT-ECO-TXT", "NBOPT-UF-2D", "NBOPT-UF-TXT",
            "NB2D-RELLENO"} <= set(capas)
    assert all(c.is_off() for n, c in capas.items() if n.startswith(("NBOPT-", "NB2D-", "NB3D-", "NBCTX-", "E-", "S-", "EL-")))
    assert all(not c.is_off() for n, c in capas.items() if n.startswith(("NBDET-", "A-")))
    assert {"NB-2D", "NB-PLANTA", "NB-DETALLES", "NB-D1", "NB-D2", "NB-D3", "NB-D4"} <= {v.dxf.name for v in doc.views}
    msp = doc.modelspace()
    txt = [e.dxf.text for e in msp.query('TEXT[layer=="NBOPT-ECO-TXT"]')]
    assert txt[0] == "MEJORAS ÓPTIMAS · MÁS ECOLÓGICA" and any(t.startswith("D1 Muro perimetral") for t in txt)
    assert len(msp.query('POLYFACE[layer=="NBOPT-ECO-3D"]')) + len(msp.query('POLYLINE[layer=="NBOPT-ECO-3D"]')) >= 1
    en3d = ezdxf.readfile(exportar_dxf_3d(cargar_proyecto(pid), tmp_path / "q.dxf", vista="3d"))
    assert all(c.is_off() for c in en3d.layers if c.dxf.name.startswith(("NBDET-", "NBOPT-")))


def test_la_api_y_la_pagina():
    app = FastAPI()
    app.include_router(api.router, prefix="/api/cad")
    c = TestClient(app)
    r = c.get("/api/cad/proyectos/parque-los-boldos/detalles")
    assert r.status_code == 200 and r.json()["detalles"][0]["actual"]["cumple"] is False
    assert c.get("/api/cad/proyectos/no-existe/detalles").status_code == 404
    h = c.get("/api/cad/detalles", params={"proyecto": "parque-los-boldos", "volver": "/#/obra/1"})
    assert h.status_code == 200 and "@@" not in h.text
    for trozo in ("Condominio Parque Los Boldos", "No cumple la exigencia del muro", "Abrir en AutoCAD", "NBOPTIMAL", "NBAESTHETIC",
                  "/api/cad/proyectos/parque-los-boldos/dxf3d?vista=2d", '"proyecto": "parque-los-boldos"', 'href="/#/obra/1"',
                  "Sin fuente pública verificada", "ficticio"):
        assert trozo in h.text, trozo
    assert c.get("/api/cad/detalles").status_code == 200   # sin proyecto: el primero
    assert c.get("/api/cad/detalles", params={"volver": "https://otro.sitio"}).status_code == 422
    assert "Edificio Mirador Los Aromos" in servicios.pagina_detalles("mirador-los-aromos")
