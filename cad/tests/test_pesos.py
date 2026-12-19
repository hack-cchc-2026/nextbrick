"""Pesos del mandante que no aplican a un lote (preset «integral» del estudio).

El estudio tiene cuatro criterios; «integral» da 15 a `condiciones` (las condiciones comerciales de las ofertas),
que no dicen nada de un lote. Esos pesos no se usan: los demás se reescalan a 100 y la respuesta lo dice
(`pesos_usados`, `pesos_no_aplican`, `notas`; en /inicio `pesos.usados`, `pesos.no_aplican`, `pesos.frase`).

Los pesos de cada preset son los que da el estudio de verdad (`Servicio.contexto_cad(…)["pesos_mandante"]`);
la prueba con el estudio de verdad, de punta a punta, está en `test_licitacion_integracion.py`.
"""

from __future__ import annotations

import copy
import math

import pytest
from apoyo import MIRADOR, REALES, VIT_REAL, EstudioFalso, instalar_estudio, leer_produccion

from nextbrick_cad import licitacion as L
from nextbrick_cad.comparar import ORDEN_VEREDICTO

PESOS_PRESET = {
    "precio": {"productividad": 70, "cadena_de_valor": 22, "trabajadores": 3, "seguridad": 2.5, "medio_ambiente": 2.5},
    "equilibrado": {"productividad": 40, "cadena_de_valor": 44, "trabajadores": 6, "seguridad": 5, "medio_ambiente": 5},
    "cumplimiento": {"productividad": 20, "cadena_de_valor": 60, "trabajadores": 10, "seguridad": 5, "medio_ambiente": 5},
    "integral": {"productividad": 35, "cadena_de_valor": 35, "trabajadores": 5, "seguridad": 5, "medio_ambiente": 5,
                 "condiciones": 15},
}
FRASE_INTEGRAL = ("El criterio «integral» da 15 % a las condiciones comerciales de las ofertas: eso no depende del "
                  "lote, así que ordeno los lotes con los otros cinco, reescalados a 100.")
USADOS_INTEGRAL = {"productividad": 41.18, "cadena_de_valor": 41.18, "trabajadores": 5.88, "seguridad": 5.88,
                   "medio_ambiente": 5.88}


class EstudioCuatroPresets(EstudioFalso):
    PRESETS = tuple(PESOS_PRESET)

    def __init__(self):
        super().__init__()
        mirador = leer_produccion(f"contexto-cad-{MIRADOR}-equilibrado.json")
        for preset, pesos in PESOS_PRESET.items():
            self.contextos[(MIRADOR, preset)] = {**copy.deepcopy(mirador), "pesos_mandante": dict(pesos)}


@pytest.fixture(autouse=True)
def cache_limpia():
    L.limpiar_cache()
    yield
    L.limpiar_cache()


@pytest.fixture
def cliente(monkeypatch):
    if not (REALES / "normativa" / "oguc.json").exists():
        pytest.skip("sin datos reales en cad/data")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from nextbrick_cad.api import router

    instalar_estudio(monkeypatch, EstudioCuatroPresets())
    monkeypatch.setenv("NEXTBRICK_CAD_DATA", str(REALES))
    app = FastAPI()
    app.include_router(router, prefix="/api/cad")
    return TestClient(app)


def _orden_explicado(res: dict) -> None:
    """Cada puntaje es la suma de sus aportes (los pesos usados suman 100) y las filas van por semáforo y puntaje."""
    assert math.isclose(sum(res["pesos_usados"].values()), 100, abs_tol=0.05)
    for f in res["filas"]:
        aportes = [d["aporte"] for d in f["detalle_puntaje"].values() if d["aporte"] is not None]
        assert math.isclose(f["puntaje"], sum(aportes), abs_tol=0.15), f["lote"]
        for clave, d in f["detalle_puntaje"].items():
            assert d["peso"] == res["pesos_usados"].get(clave, 0)
            assert d["peso_recibido"] == res["pesos"].get(clave, 0)
    claves = [(ORDEN_VEREDICTO[f["veredicto"]], -(f["puntaje"] or 0)) for f in res["filas"]]
    assert claves == sorted(claves)
    assert [f["posicion"] for f in res["filas"]] == list(range(1, len(res["filas"]) + 1))


@pytest.mark.parametrize("preset", list(PESOS_PRESET))
def test_cuatro_presets_por_inicio_comparar_y_verificar(cliente, preset):
    recibidos = {k: float(v) for k, v in PESOS_PRESET[preset].items()}
    integral = preset == "integral"

    r = cliente.get("/api/cad/inicio", params={"licitacion": MIRADOR, "preset": preset})
    assert r.status_code == 200, r.text
    pesos = r.json()["pesos"]
    assert pesos["valores"] == recibidos  # lo recibido, como antes
    assert pesos["fuente"] == f"pesos del mandante de la licitación, criterio «{preset}» (estudio)"
    if integral:
        assert pesos["usados"] == USADOS_INTEGRAL
        assert pesos["no_aplican"] == [{"criterio": "condiciones", "peso": 15.0,
                                        "motivo": "Las condiciones comerciales de las ofertas: no dependen del lote."}]
        assert pesos["notas"] == [FRASE_INTEGRAL]
        assert pesos["frase"].startswith(FRASE_INTEGRAL + " Quedan así: productividad 41,2 %, cadena de valor 41,2 %")
    else:
        assert pesos["usados"] == recibidos and pesos["no_aplican"] == [] and pesos["notas"] == []
        assert pesos["frase"].startswith("Ordeno los lotes con estos pesos: productividad ")
    candidatos = [c["lote"] for c in r.json()["lotes"]["candidatos"]]

    r = cliente.post("/api/cad/comparar", json={"vit": VIT_REAL, "licitacion": MIRADOR, "preset": preset})
    assert r.status_code == 200, r.text
    res = r.json()
    assert res["pesos"] == recibidos
    assert res["pilares_sin_indicador"] == (["condiciones"] if integral else [])
    assert res["pesos_usados"] == (USADOS_INTEGRAL if integral else recibidos)
    assert [x["criterio"] for x in res["pesos_no_aplican"]] == (["condiciones"] if integral else [])
    assert res["notas"] == ([FRASE_INTEGRAL] if integral else [])
    _orden_explicado(res)
    if integral:
        cond = res["filas"][0]["detalle_puntaje"]["condiciones"]
        assert cond == {"peso": 0, "peso_recibido": 15.0, "indicador": None, "aporte": None,
                        "explicacion": "sin indicador a nivel de lote: no cuenta"}
    en_region = [f["lote"] for f in res["filas"] if not f["fuera_de_region"]]
    assert candidatos == en_region  # /inicio ordena los de la región como /comparar

    r = cliente.post("/api/cad/verificar", json={"vit": VIT_REAL, "lote": candidatos[0], "regimen": "ambos",
                                                 "svg": False, "licitacion": MIRADOR, "preset": preset})
    assert r.status_code == 200, r.text
    assert r.json()["licitacion"]["preset"] == preset


def test_integral_ordena_igual_que_sus_cinco_pilares_reescalados(cliente):
    """Sacar `condiciones` y reescalar es lo mismo que pedir solo los cinco pilares: mismo orden, mismo puntaje."""
    integral = cliente.post("/api/cad/comparar", json={"vit": VIT_REAL, "licitacion": MIRADOR, "preset": "integral"}).json()
    cinco = {k: v for k, v in PESOS_PRESET["integral"].items() if k != "condiciones"}
    a_mano = cliente.post("/api/cad/comparar", json={"vit": VIT_REAL, "licitacion": MIRADOR, "pesos": cinco}).json()
    assert a_mano["notas"] == ["Los pesos suman 85, no 100: se reescalan a 100."]
    assert [(f["lote"], f["puntaje"]) for f in integral["filas"]] == [(f["lote"], f["puntaje"]) for f in a_mano["filas"]]


def test_clave_desconocida_no_se_usa_y_se_dice(cliente):
    r = cliente.post("/api/cad/comparar", json={"vit": VIT_REAL, "pesos": {
        "productividad": 50, "cadena_de_valor": 30, "garantias": 20}})
    assert r.status_code == 200, r.text
    res = r.json()
    assert res["pesos"] == {"productividad": 50, "cadena_de_valor": 30, "garantias": 20}
    assert res["pesos_usados"] == {"productividad": 62.5, "cadena_de_valor": 37.5}
    assert res["pesos_no_aplican"] == [{"criterio": "garantias", "peso": 20.0,
                                        "motivo": "«garantias» no tiene un indicador que se pueda medir en un lote."}]
    assert res["notas"] == ["Los pesos que recibí dan 20 % a «garantias»: eso no se puede medir en un lote, así que "
                            "ordeno los lotes con los otros dos, reescalados a 100."]
    _orden_explicado(res)


def test_ninguna_clave_aplica_usa_pesos_iguales(cliente):
    res = cliente.post("/api/cad/comparar", json={"vit": VIT_REAL, "pesos": {"condiciones": 60, "garantias": 40}}).json()
    assert res["pesos_usados"] == {p: 20.0 for p in ("productividad", "cadena_de_valor", "seguridad", "trabajadores",
                                                       "medio_ambiente")}
    assert res["notas"] == ["Ninguno de los pesos recibidos («condiciones» y «garantias») se puede medir en un lote: "
                            "ordeno los lotes con pesos iguales (20 % cada pilar)."]
    assert all(f["puntaje"] is not None for f in res["filas"])
    _orden_explicado(res)
