"""Cada caso documentado dice qué regla lo decidió (con su fuente) y si el motor coincide con lo que pasó.

Los textos legales citados están en datawarehouse/notes/2026-12-19-reglas-casos-reales.md. Un desacuerdo
documentado con su razón es un resultado válido: el test no exige que el motor coincida, exige que lo diga."""

import json

import pytest
from apoyo import REALES

CASOS = REALES / "casos" / "casos-documentados.json"
VALORES_COINCIDE = (True, False, "no_comparable")


@pytest.fixture(scope="module")
def casos() -> list[dict]:
    return json.loads(CASOS.read_text(encoding="utf-8"))["casos"]


def _es_valor_coincide(v) -> bool:
    # True == 1 en Python: se exige un bool de verdad o la cadena exacta.
    return isinstance(v, bool) or v == "no_comparable"


def test_cada_caso_tiene_regla_coincide_y_por_que(casos):
    assert len(casos) == 17
    for c in casos:
        assert {"regla_que_decidio", "coincide", "por_que"} <= set(c), c["id"]
        assert _es_valor_coincide(c["coincide"]) and c["coincide"] in VALORES_COINCIDE, c["id"]
        assert isinstance(c["por_que"], str) and c["por_que"].strip(), c["id"]
        assert "\n" not in c["por_que"], c["id"]
        regla = c["regla_que_decidio"]
        if regla is None:
            assert isinstance(c.get("por_que_sin_regla"), str) and c["por_que_sin_regla"].strip(), c["id"]
            continue
        assert isinstance(regla["articulo"], str) and regla["articulo"].strip(), c["id"]
        assert regla["url"].startswith("https://"), c["id"]
        assert regla.get("url_caso", "https://").startswith("https://"), c["id"]
        assert isinstance(regla["verificado"], bool), c["id"]
        assert isinstance(regla["nota"], str) and regla["nota"].strip(), c["id"]


def test_coincide_no_dice_mas_que_la_comparacion(casos):
    for c in casos:
        if c["coincide"] is True:
            assert c["comparacion"] == "misma_regla" and c["motor"], c["id"]
        if c["comparacion"] == "sin_edificio_comparable" or c["motor"] is None:
            assert c["coincide"] == "no_comparable", c["id"]
        assert "reproduce" not in c["por_que"].replace("no reproduce", ""), c["id"]


def test_las_reglas_de_los_casos_que_el_motor_no_reproduce(casos):
    por_id = {c["id"]: c for c in casos}
    c7 = por_id["lo-barnechea-c7-parque-terraza-andino"]
    assert "6.1.8" in c7["regla_que_decidio"]["articulo"] and c7["regla_que_decidio"]["verificado"] is True
    tsunami = por_id["el-quisco-c1-tsunami"]
    assert "2.1.17" in tsunami["regla_que_decidio"]["articulo"] and tsunami["coincide"] is False
    golondrinas = por_id["puerto-varas-r03-en_ejecucion"]
    assert "art. 55" in golondrinas["regla_que_decidio"]["articulo"]
    assert golondrinas["regla_que_decidio"]["verificado"] is False
