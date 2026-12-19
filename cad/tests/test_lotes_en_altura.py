"""Los 2 sitios de data/lotes/lotes-en-altura.json (zona ZM2 de Nueva Imperial, 14 m), buscados para el edificio
Baumax de 5 pisos (datawarehouse/notes/2026-12-19-lotes-en-altura.md).

Se cargan, están rotulados como lo que son (polígono Minvu de un conjunto completo; sitio mapeado en OSM), el motor
corre en ellos con todas las VIT y los dos regímenes, el edificio queda dentro de la zona declarada, y el de 5 pisos
cabe con el régimen general y no con el art. 6.2.9 (20 viviendas > 12)."""

import json
import re

import pytest
from apoyo import REALES
from shapely.geometry import Polygon

from nextbrick_cad.datos import Datos
from nextbrick_cad.motor import evaluar
from nextbrick_cad.verificar import NOTA_CONJUNTO

ARCHIVO = REALES / "lotes" / "lotes-en-altura.json"
EDIFICIO = "baumax-edificio-5p"
VEREDICTOS = ("cabe", "cabe_con_complementos", "cabe_sujeto_a_confirmacion", "faltan_datos", "no_cabe")


@pytest.fixture(scope="module")
def datos() -> Datos:
    return Datos(REALES)


@pytest.fixture(scope="module")
def crudos() -> dict[str, dict]:
    return {x["id"]: x for x in json.loads(ARCHIVO.read_text(encoding="utf-8"))["lotes"]}


def test_se_cargan_con_su_rotulo(datos, crudos):
    assert set(crudos) == {"nueva-imperial-r06", "nueva-imperial-03"}
    lotes = datos.lotes()
    assert set(crudos) <= set(lotes)
    for lid, x in crudos.items():
        lo = lotes[lid]
        assert lo.ficticio is False and lo.zona == "ZM2" and lo.comuna == "Nueva Imperial"
        assert x["suelo"]["ficticio"] and x["sanitario"]["ficticio"]
        assert x["fuente"]["url"].startswith("https://")
        assert Polygon(x["poligono"]).is_valid and Polygon(x["poligono"]).exterior.is_ccw
    minvu = crudos["nueva-imperial-r06"]
    assert minvu["origen"] == "minvu_geoide" and minvu["escala"] == "conjunto"
    assert minvu["licencia"]["estado"] == "sin_declarar" and minvu["fecha_consulta"] == "2026-12-19"
    assert "geoide.minvu.cl" in minvu["fuente"]["url"] and minvu["validacion"]["iou_vs_geoide"] > 0.999
    osm = crudos["nueva-imperial-03"]
    assert "origen" not in osm and "openstreetmap.org/way/154201671" in osm["fuente"]["url"]
    assert "ODbL" in osm["fuente"]["texto"]


def test_sin_datos_personales():
    txt = ARCHIVO.read_text(encoding="utf-8")
    assert "@" not in txt
    assert not re.search(r"propietari|reclamante|\bdon\b|\bdoña\b|\bsr\.|\bsra\.", txt, re.I)


def test_el_motor_corre_con_todas_las_vit(datos, crudos):
    for lid, x in crudos.items():
        for vid in sorted(datos.vits()):
            ev = evaluar(datos, vid, lid, regimen="ambos")
            for reg in ("general", "art_6_2_9"):
                r = getattr(ev, reg).a_dict()
                assert r["veredicto"] in VEREDICTOS, (lid, vid, reg)
                tipo = r["origen_lote"]["tipo"]
                assert tipo == ("real_minvu" if x.get("origen") == "minvu_geoide" else "real_osm"), (lid, tipo)
                if x.get("escala") == "conjunto":
                    assert any(NOTA_CONJUNTO in o for o in r["observaciones"]), (lid, vid, reg)


def test_el_edificio_de_5_pisos_cabe_con_la_norma_general(datos, crudos):
    for lid, x in crudos.items():
        ev = evaluar(datos, EDIFICIO, lid, regimen="ambos")
        g = ev.general
        assert g.veredicto == "cabe", lid
        assert g.verificacion.emplazamiento.huella.within(Polygon(x["poligono"]).buffer(1e-6)), lid
        por_id = {c["id"]: c for c in g.a_dict()["chequeos"]}
        assert por_id["altura_maxima"]["valor"] == 13.62 and por_id["altura_maxima"]["limite"] == 14.0
        assert por_id["densidad"]["estado"] == "cumple" and por_id["rasante"]["estado"] == "cumple"
        # el art. 6.2.9 admite hasta 12 viviendas por predio: 20 departamentos no caben nunca
        a = ev.art_6_2_9.a_dict()
        assert a["veredicto"] == "no_cabe"
        assert any(c["id"] == "unidades_por_superficie" and c["estado"] == "no_cumple" for c in a["condiciones_regimen"])
