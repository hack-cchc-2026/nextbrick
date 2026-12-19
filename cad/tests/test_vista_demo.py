"""Vista de demo: solo los cruces vivienda–lote con todos sus datos («cabe» o «no cabe»)."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from nextbrick_cad import servicios as S
from nextbrick_cad.api import router
from nextbrick_cad.datos import cargar_datos


@pytest.fixture(scope="module")
def datos():
    return cargar_datos()


@pytest.fixture(scope="module")
def vista(datos):
    return S.vista_demo(datos)


def test_solo_veredictos_definitivos_y_con_todos_los_datos(datos, vista):
    assert vista["viviendas"], "la vista no puede quedar vacía con los datos cargados"
    for v in vista["viviendas"]:
        filas = {f["lote"]: f for f in S.comparar_lotes(datos, v["id"], regimen="general")["filas"]}
        assert v["lotes"] and v["caben"] + v["no_caben"] == len(v["lotes"])
        for x in v["lotes"]:
            f = filas[x["lote"]]
            assert x["veredicto"] == f["veredicto"] in S.DEFINITIVOS  # el mismo veredicto del motor, sin tocar
            assert not f["sin_dato"] and not f["por_confirmar"]
            assert x["cabe"] == (x["veredicto"] != "no_cabe")
            assert x["titular"] and x["origen"]


def test_cada_cruce_esta_en_la_vista_o_excluido_con_motivo(datos, vista):
    dentro = {(v["id"], x["lote"]) for v in vista["viviendas"] for x in v["lotes"]}
    fuera = {(e["vit"], e["lote"]) for e in vista["excluidos"]["detalle"]}
    assert not dentro & fuera
    assert dentro | fuera == {(v, l) for v in datos.vits() for l in datos.lotes()}
    assert all(e["motivo"] for e in vista["excluidos"]["detalle"])
    assert sum(vista["excluidos"]["por_motivo"].values()) == vista["excluidos"]["total"] == len(fuera)


def test_el_edificio_de_5_pisos_cabe_y_no_cabe_en_la_vista(vista):
    v = next(v for v in vista["viviendas"] if v["id"] == "baumax-edificio-5p")
    assert v["caben"] >= 1 and v["no_caben"] >= 1
    assert v["lotes"][0]["cabe"] and not v["lotes"][-1]["cabe"]  # primero los que caben


def test_solo_reales_y_sin_complementos(datos):
    r = S.vista_demo(datos, solo_reales=True, con_complementos=False)
    for v in r["viviendas"]:
        for x in v["lotes"]:
            assert not x["ficticio"] and x["veredicto"] in ("cabe", "no_cabe")
    assert "lote de ejemplo, ficticio" in r["excluidos"]["por_motivo"]


def test_ningun_texto_trae_un_codigo_de_region_suelto(vista):
    import json
    import re
    for v in vista["viviendas"]:
        for x in v["lotes"]:
            assert x["region"].startswith("Región ")
            assert not re.search(r"la región \d\d", json.dumps(x, ensure_ascii=False))


def test_ruta_y_errores_en_espanol():
    app = FastAPI()
    app.include_router(router)
    c = TestClient(app)
    r = c.get("/vista-demo")
    assert r.status_code == 200 and r.json()["regimen"] == "general" and r.json()["criterio"].startswith("Solo los cruces")
    assert c.get("/vista-demo", params={"solo_reales": "true"}).json()["solo_reales"] is True
    mal = c.get("/vista-demo", params={"regimen": "ambos"})
    assert mal.status_code in (400, 422) and isinstance(mal.json()["detail"], str)


def test_la_pagina_de_cruce_trae_los_mismos_cruces(datos, vista):
    from nextbrick_cad.match import datos_match
    en_pagina = {(v, l) for v, ls in datos_match(datos)["demo"].items() for l in ls}
    assert en_pagina == {(v["id"], x["lote"]) for v in vista["viviendas"] for x in v["lotes"]}
