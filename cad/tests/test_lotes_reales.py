"""Los 14 polígonos de proyectos Minvu (geoide) de data/lotes/lotes-reales.json y los casos documentados.

Se cargan, son válidos, el motor corre en todos sin caerse, se rotulan aparte de los sitios de OSM y de los
lotes ficticios, y dicen que son el sitio de un conjunto completo. Los casos documentados guardan veredictos que
el motor vuelve a dar hoy."""

import json
import re

import pytest
from apoyo import REALES
from shapely.geometry import Polygon

from nextbrick_cad.datos import Datos
from nextbrick_cad.motor import evaluar
from nextbrick_cad.verificar import ETIQUETA_MINVU, NOTA_CONJUNTO, es_conjunto, origen_lote

ARCHIVO = REALES / "lotes" / "lotes-reales.json"
CASOS = REALES / "casos" / "casos-documentados.json"
CONDOMINIO = "baumax-pequeno-condominio-3p"
COMPARACIONES = {"misma_regla", "otra_regla", "no_evalua", "sin_edificio_comparable"}


@pytest.fixture(scope="module")
def datos() -> Datos:
    return Datos(REALES)


@pytest.fixture(scope="module")
def crudos() -> list[dict]:
    return json.loads(ARCHIVO.read_text(encoding="utf-8"))["lotes"]


def test_carga_los_14_y_los_12_de_antes_siguen(datos, crudos):
    ids = [x["id"] for x in crudos]
    assert len(ids) == 14 == len(set(ids))
    assert all(re.fullmatch(r"(nueva-imperial|puerto-varas|lo-barnechea|el-quisco)-r0\d", i) for i in ids)
    lotes = datos.lotes()
    assert set(ids) <= set(lotes)
    antes = {"el-quisco-01", "el-quisco-02", "el-quisco-03", "el-quisco-04", "lo-barnechea-01", "lo-barnechea-02",
             "lo-barnechea-03", "lo-barnechea-04", "puerto-varas-01", "puerto-varas-02", "nueva-imperial-01",
             "nueva-imperial-02"}
    assert antes <= set(lotes) and len(lotes) == 28  # + 2 sitios en altura de lotes-en-altura.json


def test_sin_los_predios_del_sit_municipal(crudos):
    """Los 2 predios del SIT de Lo Barnechea no se suben (licencia): ni su id ni su polígono."""
    ids = {x["id"] for x in crudos}
    assert not ids & {"lo-barnechea-r04", "lo-barnechea-r05"}
    txt = ARCHIVO.read_text(encoding="utf-8")
    assert "services6.arcgis.com" not in txt and "3046-009" not in txt and "3505-012" not in txt


@pytest.mark.parametrize("archivo", [ARCHIVO, CASOS])
def test_sin_datos_personales(archivo):
    txt = archivo.read_text(encoding="utf-8")
    assert "@" not in txt  # ni correos
    assert not re.search(r"propietari|reclamante|\bdon\b|\bdoña\b|\bsr\.|\bsra\.", txt, re.I)


def test_poligonos_validos_y_cotejados(crudos):
    for x in crudos:
        pol = Polygon(x["poligono"])
        assert pol.is_valid and pol.exterior.is_ccw, x["id"]
        assert x["poligono"][0] != x["poligono"][-1], x["id"]
        assert 0 <= x["frente_arista"] < len(x["poligono"]), x["id"]
        v = x["validacion"]
        assert v["iou_vs_geoide"] >= 0.999 and v["desvio_max_vs_geoide_m"] < 0.05, x["id"]
        assert v["zona_geoide_en_centro"] == [x["zona"]], x["id"]
        assert x["zonas_que_toca"][0]["zona"] == x["zona"], x["id"]
        lon, lat = x["centro"]["lon"], x["centro"]["lat"]
        assert -76 < lon < -66 and -56 < lat < -17, x["id"]


def test_rotulos_fuente_licencia_y_lo_inventado(datos, crudos):
    for x in crudos:
        lo = datos.lote(x["id"])
        assert x["origen"] == "minvu_geoide" and x["escala"] == "conjunto" and es_conjunto(lo)
        assert x["licencia"]["estado"] == "sin_declarar" and x["fecha_consulta"] == "2026-12-19"
        assert "geoide.minvu.cl" in x["fuente"]["url"] and x["fuente"]["texto"]
        assert x["suelo"]["ficticio"] is True and x["sanitario"]["ficticio"] is True
        ol = origen_lote(lo)
        assert ol["tipo"] == "real_minvu" and ol["etiqueta"] == ETIQUETA_MINVU
        assert ol["escala"] == "conjunto" and ol["nota_escala"] == NOTA_CONJUNTO
        # el ancho de calle, si viene, se dice cómo se obtuvo
        if x["ancho_calle_m"] is not None:
            assert "ESTIMADO" in x["nota_ficticio"], x["id"]
        else:
            assert "sin dato" in x["nota_ficticio"].lower() or "sin dato" in " ".join(x["observaciones"]).lower(), x["id"]
    # los demás no cambian de rótulo ni ganan la clave «escala» (el polígono Minvu de lotes-en-altura.json se
    # revisa en test_lotes_en_altura.py)
    otros_minvu = {x["id"] for x in json.loads((REALES / "lotes" / "lotes-en-altura.json").read_text(encoding="utf-8"))["lotes"]
                   if x.get("origen") == "minvu_geoide"}
    for lid, lo in datos.lotes().items():
        if lid not in {x["id"] for x in crudos} | otros_minvu:
            ol = origen_lote(lo)
            assert ol["tipo"] in ("ficticio", "real_osm") and "escala" not in ol, lid


def test_el_motor_corre_en_todos_y_avisa_que_es_un_conjunto(datos, crudos):
    for x in crudos:
        for vid in sorted(datos.vits()):
            ev = evaluar(datos, vid, x["id"], regimen="ambos")
            for reg in ("general", "art_6_2_9"):
                r = getattr(ev, reg).a_dict()
                assert r["veredicto"] in ("cabe", "cabe_con_complementos", "cabe_sujeto_a_confirmacion",
                                          "faltan_datos", "no_cabe"), (x["id"], vid, reg)
                assert any(NOTA_CONJUNTO in o for o in r["observaciones"]), (x["id"], vid, reg)
                assert r["origen_lote"]["tipo"] == "real_minvu"
                for c in r["chequeos"]:
                    if c["id"] in ("ocupacion_suelo", "constructibilidad", "densidad") and c["estado"] in ("cumple", "no_cumple"):
                        assert "una sola vivienda en todo el sitio del conjunto" in c["frase"], (x["id"], c["id"])


def test_la_casa_queda_en_la_zona_declarada(datos, crudos):
    """El frente se eligió para que la casa que ubica el motor caiga en la zona que aplica (ver observaciones)."""
    for x in crudos:
        ev = evaluar(datos, CONDOMINIO, x["id"], regimen="general")
        assert ev.verificacion.emplazamiento.huella.within(Polygon(x["poligono"]).buffer(1e-6)) or ev.veredicto == "no_cabe"
        assert x["validacion"]["frente"]["arista"] == x["frente_arista"]


def test_contexto_osm_en_su_lugar_real(datos, crudos):
    for x in crudos:
        ctx = datos.contexto_de(x["id"])
        assert ctx is not None and ctx.ubicacion_ilustrativa is False, x["id"]
        assert ctx.origen["lon"] == pytest.approx(x["origen_local"]["lon"])
        assert ctx.origen["lat"] == pytest.approx(x["origen_local"]["lat"])


def test_casos_documentados_dicen_lo_que_el_motor_dice_hoy(datos):
    doc = json.loads(CASOS.read_text(encoding="utf-8"))
    casos = doc["casos"]
    assert len(casos) == 17
    ids = [c["id"] for c in casos]
    assert len(ids) == len(set(ids))
    for c in casos:
        assert c["comparacion"] in COMPARACIONES, c["id"]
        assert c["resultado_real"]["fuente"]["url"].startswith("https://"), c["id"]
        assert "reproduce" not in c["explicacion"].replace("no reproduce", ""), c["id"]
        if c["lote"] is None:
            assert c["poligono_en_repo"] is False
            continue
        assert datos.lote(c["lote"]) is not None
        for m in c["motor"]:
            ev = evaluar(datos, m["vit"], c["lote"], regimen="ambos")
            for reg in ("general", "art_6_2_9"):
                e = getattr(ev, reg)
                assert e.veredicto == m[reg]["veredicto"], (c["id"], m["vit"], reg)
                nc = [x.id for x in e.verificacion.chequeos + e.verificacion.condiciones if x.estado == "no_cumple"]
                assert nc == m[reg]["no_cumple"], (c["id"], m["vit"], reg)
    c7 = next(c for c in casos if c["id"] == "lo-barnechea-c7-parque-terraza-andino")
    assert c7["comparacion"] == "no_evalua" and "6.1.8" in c7["regla_decisiva"]
    gol = next(c for c in casos if c["lote"] == "puerto-varas-r03")
    assert gol["comparacion"] == "otra_regla" and gol["resultado_real"]["pisos_verificado"] is False
