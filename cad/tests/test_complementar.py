"""Complementos: catálogo con `aplica_si`, precios solo del traspaso (handoff), «falta dato» visible."""

from dataclasses import replace

import pytest
from apoyo import VIT_REAL

from nextbrick_cad.complementar import evaluar_aplica
from nextbrick_cad.motor import evaluar, evaluar_objetos


@pytest.fixture(scope="module")
def fria(datos):
    ev = evaluar(datos, "vit-prueba", "fria-01")
    return ev, {f["id"]: f for f in ev.complementos["fichas"]}


def _alt(ficha, id):
    return next(a for a in ficha["alternativas"] if a["id"] == id)


def test_costos_a_mano(fria):
    """térmico 80 m² × 0,8 + 270 m² × 1,2 = 388; fundación 25 + 80 × 2 = 185; sanitario fosa 60 → 633 UF."""
    ev, f = fria
    assert f["termico"]["costo_minimo_uf"] == 388.0 and f["termico"]["combinacion_mas_barata"] == ["eifs_exterior"]
    assert f["fundacion"]["costo_minimo_uf"] == 185.0 and f["fundacion"]["combinacion_mas_barata"] == ["losa_fundacion"]
    assert f["sanitario"]["costo_minimo_uf"] == 60.0
    assert ev.complementos["costo_complementos_uf"] == 633.0
    assert ev.complementos["costo_complementos_clp"] == 25_320_000


def test_historia_insuficiente_deja_costo_nulo_y_lo_dice(fria):
    a = _alt(fria[1]["termico"], "aislacion_interior")
    assert a["costo_uf"] is None and "historia de precios insuficiente" in a["nota_costo"]


def test_dato_del_lote_que_falta_se_muestra_con_nota(fria):
    a = _alt(fria[1]["termico"], "ventanas_menor_u")
    assert a["aplica"] == "falta_dato" and any("falta dato" in n for n in a["notas_aplica"])
    assert "ventanas_menor_u" in fria[1]["termico"]["nota_costo"]  # el costo mínimo avisa que no la incluye


def test_aplica_zonas_elige_la_partida_de_la_zona(fria):
    a = _alt(fria[1]["termico"], "eifs_exterior")
    assert [p["codigo_nb"] for p in a["cuesta"]["partidas"]] == ["NB-TER-EIFS-090"]  # la de zona F, no la de E


def test_pasan_los_campos_del_catalogo(fria):
    t = fria[1]["termico"]
    for k in ("se_gatilla_si_regla", "lo_que_agrega_el_lote", "advertencias", "alternativas_excluyentes", "exigencias_por_zona"):
        assert k in t, k
    assert t["exigencias_por_zona"]["zona_lote"] == "F"
    assert {c["exigencia"] for c in t["exigencias_por_zona"]["cambios"]} == {"muro_u_max", "techumbre_u_max"}
    item = {i["id"]: i for i in t["lo_que_agrega_el_lote"]["items"]}
    assert item["techumbre"]["aplica"] == "aplica" and item["permeabilidad"]["aplica"] == "no_aplica"


def test_alternativa_sin_fuente_se_descarta_con_motivo(fria):
    d = fria[1]["termico"]["descartadas"]
    assert [x["id"] for x in d] == ["sin_fuente"] and d[0]["motivo"]


def test_verdes_opcionales_dentro_de_una_ficha_gatillada(fria):
    f = fria[1]
    assert _alt(f["fundacion"], "hormigon_menos_clinker")["opcional"] is True
    assert _alt(f["sanitario"], "aguas_grises")["opcional"] is True
    assert "hormigon_menos_clinker" not in f["fundacion"]["combinacion_mas_barata"]


def test_verdes_solo_con_la_bandera_si_nada_gatilla(datos):
    assert evaluar(datos, "vit-prueba", "prueba-01").complementos["fichas"] == []
    ev = evaluar(datos, "vit-prueba", "prueba-01", incluir_verdes=True)
    assert {f["id"]: f["gatillo"] for f in ev.complementos["fichas"]} == {"fundacion": "opcional", "sanitario": "opcional"}
    assert ev.veredicto == "cabe" and ev.complementos["costo_complementos_uf"] == 0


def test_sin_traspaso_no_hay_costos(datos, tmp_path):
    import shutil

    from apoyo import FIXTURES

    from nextbrick_cad.datos import Datos

    shutil.copytree(FIXTURES, tmp_path / "d")
    (tmp_path / "d" / "handoff" / "ejemplo-pasos-01-06.json").unlink()
    ev = evaluar(Datos(tmp_path / "d"), "vit-prueba", "fria-01")
    assert ev.complementos["costo_complementos_uf"] is None
    assert all(f["costo_minimo_uf"] is None for f in ev.complementos["fichas"])


@pytest.mark.parametrize("cond, valores, esperado", [
    ({"zona_termica_lote": ["F"]}, {"zona_termica_lote": "F"}, "aplica"),
    ({"zona_termica_lote": ["G"]}, {"zona_termica_lote": "F"}, "no_aplica"),
    ({"zona_termica_lote": ["F"]}, {"zona_termica_lote": None}, "falta_dato"),
    ({"clave_nueva": [1]}, {}, "falta_dato"),
    ({"zona_termica_lote": ["F"], "suelo_tipo_lote": ["E"]}, {"zona_termica_lote": "F", "suelo_tipo_lote": "C"}, "no_aplica"),
])
def test_aplica_si(cond, valores, esperado):
    assert evaluar_aplica(cond, valores)[0] == esperado


# --------------------------------------------------------------------------- catálogo real


def test_catalogo_real_en_los_lotes_reales(reales):
    for lid in reales.lotes():
        ev = evaluar(reales, VIT_REAL, lid)
        for f in ev.complementos["fichas"]:
            for a in f["alternativas"]:
                assert a["aplica"] in ("aplica", "falta_dato"), (lid, a["id"])
                assert a["fuente"] and a["fuente"].get("texto"), (lid, a["id"])


def test_catalogo_real_fundacion_con_suelo_e(reales):
    lo = reales.lote("el-quisco-01")
    blando = replace(lo, suelo_tipo="E")
    ev = evaluar_objetos(reales, reales.vit(VIT_REAL), blando, reales.zona_de_lote(lo))
    assert ev.verificacion.chequeo("suelo").estado == "requiere_complemento"
    f = next(f for f in ev.complementos["fichas"] if f["id"] == "fundacion")
    assert f["gatillo"] == "requiere_complemento"
    assert any(a["aplica"] == "aplica" and not a["opcional"] for a in f["alternativas"])


def test_catalogo_real_zona_termica_fria(reales):
    ev = evaluar(reales, VIT_REAL, "puerto-varas-01")
    t = next(f for f in ev.complementos["fichas"] if f["id"] == "termico")
    assert t["exigencias_por_zona"]["zona_lote"] == ev.verificacion.chequeo("zona_termica").valor
