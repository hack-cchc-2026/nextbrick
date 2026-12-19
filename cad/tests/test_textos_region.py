"""Los textos para personas nombran la región por su nombre oficial («Región de Valparaíso»), nunca por el código.

El código («05») queda solo en los campos para máquinas (`region`, `region_codigo`, y `valor`/`limite` de la fila
`cobertura_regional`, que además trae `valor_texto` y `limite_texto`). Los textos del motor dicen «la región 05»:
la capa de presentación (`servicios.para_personas`) los cambia sin tocar el motor.
"""

from __future__ import annotations

import re

import pytest
from apoyo import MAULE, MIRADOR, REALES, VIT_REAL, EstudioFalso, instalar_estudio

from nextbrick_cad import licitacion as L
from nextbrick_cad.formato import NOMBRE_REGION, REGION_OFICIAL, nombrar_regiones, region_oficial

MAQUINA = {"region", "region_codigo", "valor", "limite", "svg", "svg_isometrico"}
SUELTO = re.compile(r"(?i)regi[oó]n(?:es)?\s+(?:de\s+)?\d|\b\d{2} \((?:" + "|".join(map(re.escape, NOMBRE_REGION.values()))
                    + r")\)|solo para \d")


def _textos(o, ruta="$"):
    if isinstance(o, dict):
        for k, v in o.items():
            if k not in MAQUINA:
                yield from _textos(v, f"{ruta}.{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from _textos(v, f"{ruta}[{i}]")
    elif isinstance(o, str):
        yield ruta, o


def test_las_dieciseis_regiones_con_su_articulo():
    assert len(REGION_OFICIAL) == 16
    assert [region_oficial(c) for c in ("05", "13", "07", "10", "08", "09", "06", "11", "12", "16")] == [
        "Región de Valparaíso", "Región Metropolitana de Santiago", "Región del Maule", "Región de Los Lagos",
        "Región del Biobío", "Región de La Araucanía", "Región del Libertador General Bernardo O'Higgins",
        "Región de Aysén del General Carlos Ibáñez del Campo", "Región de Magallanes y de la Antártica Chilena",
        "Región de Ñuble"]
    assert region_oficial(5) == region_oficial("V") == region_oficial("Valparaíso") == "Región de Valparaíso"
    assert region_oficial(None) == region_oficial("99") == "región sin dato"


def test_los_textos_del_motor_se_nombran():
    assert nombrar_regiones("(OGUC, 70° en la región 05)") == "(OGUC, 70° en la Región de Valparaíso)"
    assert nombrar_regiones("El lote está en la región 10 y la VIT está aprobada solo para 05, 13 y 08.") == (
        "El lote está en la Región de Los Lagos y la VIT está aprobada solo para la Región de Valparaíso, la Región "
        "Metropolitana de Santiago y la Región del Biobío.")
    assert nombrar_regiones("La región sin dato.") == "La región sin dato."
    assert nombrar_regiones("U = 4,32 (100 mm), 31-05-2024") == "U = 4,32 (100 mm), 31-05-2024"


@pytest.fixture
def cliente(monkeypatch):
    if not (REALES / "normativa" / "oguc.json").exists():
        pytest.skip("sin datos reales en cad/data")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from nextbrick_cad.api import router

    L.limpiar_cache()
    instalar_estudio(monkeypatch, EstudioFalso())
    monkeypatch.setenv("NEXTBRICK_CAD_DATA", str(REALES))
    app = FastAPI()
    app.include_router(router, prefix="/api/cad")
    yield TestClient(app)
    L.limpiar_cache()


def test_ningun_texto_de_inicio_verificar_ni_comparar_trae_un_codigo_suelto(cliente):
    lotes = [x["id"] for x in cliente.get("/api/cad/lotes").json()]
    respuestas = []
    for lic in (MIRADOR, MAULE, None):
        if lic:
            respuestas.append(cliente.get("/api/cad/inicio", params={"licitacion": lic}))
        respuestas.append(cliente.post("/api/cad/comparar", json={"vit": VIT_REAL, "licitacion": lic, "regimen": "ambos"}))
        for lote in lotes:
            respuestas.append(cliente.post("/api/cad/verificar", json={
                "vit": VIT_REAL, "lote": lote, "regimen": "ambos", "svg": False, "licitacion": lic}))
    malos, con_nombre = [], 0
    for r in respuestas:
        assert r.status_code == 200, r.text
        for ruta, t in _textos(r.json()):
            malos += [f"{ruta}: {t[:160]}"] if SUELTO.search(t) else []
            con_nombre += any(n in t for n in REGION_OFICIAL.values())
    assert not malos, "\n".join(malos[:10])
    assert con_nombre > 50  # la prueba mira textos que sí hablan de regiones (rasantes, avisos, mensajes)

    ini = cliente.get("/api/cad/inicio", params={"licitacion": MIRADOR}).json()
    assert ini["licitacion"]["region"] == "05" and ini["lotes"]["region"] == "05"  # el código, en los campos de máquina
    assert ini["lotes"]["mensaje"].startswith("Hay 9 lotes cargados en la Región de Valparaíso, en El Quisco y Quilpué.")
    v = cliente.post("/api/cad/verificar", json={"vit": VIT_REAL, "lote": "puerto-varas-01", "svg": False,
                                                 "licitacion": MAULE}).json()
    assert v["licitacion"]["aviso_region"] == (
        "El lote está en la Región de Los Lagos y la licitación en la Región del Maule: los precios de los "
        "complementos son los de la Región de Los Lagos, no los de la licitación.")
    cob = next(c for c in v["chequeos"] if c["id"] == "cobertura_regional")
    assert cob["valor"] == "10" and cob["valor_texto"] == "Región de Los Lagos"
    assert cob["limite_texto"] is None or "Región" in cob["limite_texto"]
