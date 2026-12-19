"""Emplazamiento a cualquier ángulo y sugerencias de posiciones (`POST /emplazar/sugerir`)."""

import math

import pytest
from apoyo import FIXTURES

from nextbrick_cad.emplazar import Posicion
from nextbrick_cad.motor import evaluar
from nextbrick_cad.servicios import sugerir_emplazamientos

C30, S30 = math.cos(math.radians(30)), math.sin(math.radians(30))
# Casa de prueba 8 × 10 m, (0,0) en (10, 8) del lote 20 × 30 (frente al sur, y = 0), girada 30° antihoraria.
# Esquinas a mano: (0,0)→(10, 8); (8,0)→(10+8·cos30, 8+8·sin30) = (16,928, 12);
# (8,10)→(10+8·cos30−10·sin30, 8+8·sin30+10·cos30) = (11,928, 20,660); (0,10)→(10−10·sin30, 8+10·cos30) = (5, 16,660)
ESQUINAS_30 = [(10.0, 8.0), (10 + 8 * C30, 8 + 8 * S30), (10 + 8 * C30 - 10 * S30, 8 + 8 * S30 + 10 * C30), (10 - 10 * S30, 8 + 10 * C30)]
# Distancias a los deslindes: izquierda x = 0 → 5; derecha x = 20 → 20 − 16,928 = 3,072; frente y = 0 → 8;
# fondo y = 30 → 30 − 20,660 = 9,340. La OGUC pide 4 m (7,5 m de alto); el art. 6.2.9, 2,5 m con ventanas.
RETIROS_30 = {"frente": 8.0, "fondo": 30 - (8 + 8 * S30 + 10 * C30), "izquierda": 5.0, "derecha": 20 - (10 + 8 * C30)}


def _cerca(a, b, tol=1e-3):
    return abs(a - b) <= tol


def test_huella_girada_30_grados_a_mano(datos):
    ev = evaluar(datos, "vit-prueba", "prueba-01", posicion=Posicion(10, 8, 30))
    e = ev.verificacion.emplazamiento
    pts = list(e.huella.exterior.coords)[:-1]
    for (x, y), (ex, ey) in zip(pts, ESQUINAS_30):
        assert _cerca(x, ex) and _cerca(y, ey), (pts, ESQUINAS_30)
    for lado, v in RETIROS_30.items():
        assert _cerca(e.retiros_m()[lado], v), (lado, e.retiros_m())
    assert e.modo == "manual" and _cerca(e.rotacion_grados, 30)


def test_huella_girada_30_grados_reverifica_por_regimen(datos):
    general = evaluar(datos, "vit-prueba", "prueba-01", posicion=Posicion(10, 8, 30))
    d = general.verificacion.chequeo("distanciamientos")
    assert d.estado == "no_cumple" and _cerca(d.valor, RETIROS_30["derecha"], 1e-2) and d.limite == 4.0
    assert general.veredicto == "no_cabe"
    assert general.verificacion.chequeo("antejardin").estado == "cumple"  # 8 m ≥ 3 m
    assert general.verificacion.chequeo("ocupacion_suelo").valor == pytest.approx(80 / 600, abs=1e-3)  # girar no cambia el COS
    a629 = evaluar(datos, "vit-prueba", "prueba-01", regimen="art_6_2_9", posicion=Posicion(10, 8, 30))
    d = a629.verificacion.chequeo("distanciamientos")
    assert d.estado == "cumple" and d.limite == 2.5  # 3,07 m ≥ 2,5 m
    assert a629.veredicto == "cabe_sujeto_a_confirmacion"


@pytest.mark.parametrize("angulo", [0, 15, 30, 45, 60, 90, 135, 180, 225, 330, -30, 390])
def test_cualquier_angulo_conserva_la_huella(datos, angulo):
    ev = evaluar(datos, "vit-prueba", "prueba-01", posicion=Posicion(10, 10, angulo))
    h = ev.verificacion.emplazamiento.huella
    assert h.area == pytest.approx(80.0) and h.length == pytest.approx(36.0)
    assert ev.verificacion.chequeo("ocupacion_suelo").valor == pytest.approx(80 / 600, abs=1e-3)


# ---------------------------------------------------------------- sugerencias


def test_sugerencias_validas_distintas_y_ordenadas(datos):
    r = sugerir_emplazamientos(datos, "vit-prueba", "prueba-01", n=5)
    sug = r["sugerencias"]
    assert 2 <= len(sug) <= 5 and [s["rango"] for s in sug] == list(range(1, len(sug) + 1))
    claves = {(s["emplazamiento"]["x"], s["emplazamiento"]["y"], s["emplazamiento"]["rotacion_grados"]) for s in sug}
    assert len(claves) == len(sug)
    assert sug[0]["ubicacion"] == "adelante_centrada" and sug[0]["rotacion_respecto_frente_grados"] == 0
    assert {s["rotacion_respecto_frente_grados"] for s in sug} >= {0.0, 90.0}  # hay al menos una girada
    for s in sug:
        ev = evaluar(datos, "vit-prueba", "prueba-01", posicion=Posicion(**s["emplazamiento"]))
        assert ev.veredicto == s["veredicto"] != "no_cabe", s  # pedirla de vuelta da lo mismo
        assert s["descripcion"].endswith(".")


def test_sin_lugar_devuelve_lista_vacia_con_motivo(datos):
    r = sugerir_emplazamientos(datos, "vit-prueba", "prueba-02")
    assert r["sugerencias"] == [] and "distancia a los vecinos" in r["nota"]
    r = sugerir_emplazamientos(datos, "vit-prueba", "prueba-02", regimen="art_6_2_9")
    assert r["sugerencias"] and all(s["veredicto"] == "cabe_sujeto_a_confirmacion" for s in r["sugerencias"])


def test_sugerir_ambos(datos):
    r = sugerir_emplazamientos(datos, "vit-prueba", "angosto-629", regimen="ambos", n=3)
    assert r["general"]["sugerencias"] == [] and len(r["art_6_2_9"]["sugerencias"]) >= 1
    assert any(s["adosada"] for s in r["art_6_2_9"]["sugerencias"])  # en 10,5 m solo cabe adosada


def test_sugerir_lote_girado(datos):
    r = sugerir_emplazamientos(datos, "vit-prueba", "girado-01", n=4)
    assert r["sugerencias"]
    for s in r["sugerencias"]:
        ev = evaluar(datos, "vit-prueba", "girado-01", posicion=Posicion(**s["emplazamiento"]))
        assert ev.veredicto == "cabe"


def test_sugerir_valida_n(datos):
    with pytest.raises(ValueError):
        sugerir_emplazamientos(datos, "vit-prueba", "prueba-01", n=0)


def test_sugerir_reales(reales):
    """Para cada VIT real × lote real: toda sugerencia se puede volver a pedir y no da «no cabe»."""
    for vid in sorted(reales.vits()):
        for lid in sorted(reales.lotes()):
            for reg in ("general", "art_6_2_9"):
                r = sugerir_emplazamientos(reales, vid, lid, regimen=reg, n=3)
                for s in r["sugerencias"]:
                    ev = evaluar(reales, vid, lid, regimen=reg, posicion=Posicion(**s["emplazamiento"]))
                    assert ev.veredicto == s["veredicto"] != "no_cabe", (vid, lid, reg, s)
                if r["veredicto_automatico"] != "no_cabe":
                    assert r["sugerencias"], (vid, lid, reg)


# ---------------------------------------------------------------- por la API


@pytest.fixture
def cliente(monkeypatch):
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from nextbrick_cad.api import router

    monkeypatch.setenv("NEXTBRICK_CAD_DATA", str(FIXTURES))
    app = FastAPI()
    app.include_router(router, prefix="/api/cad")
    return TestClient(app)


def test_api_verificar_a_30_grados(cliente):
    cuerpo = {"vit": "vit-prueba", "lote": "prueba-01", "emplazamiento": {"x": 10, "y": 8, "rotacion_grados": 30},
              "regimen": "ambos", "isometrico": False}
    r = cliente.post("/api/cad/verificar", json=cuerpo).json()
    assert r["veredictos"] == {"general": "no_cabe", "art_6_2_9": "cabe_sujeto_a_confirmacion"}
    e = r["general"]["emplazamiento"]
    assert e["modo"] == "manual" and e["origen"] == [10.0, 8.0] and e["rotacion_grados"] == pytest.approx(30)
    for (x, y), (ex, ey) in zip(e["huella"], ESQUINAS_30):
        assert _cerca(x, ex) and _cerca(y, ey)
    assert e["retiros_m"]["derecha"] == pytest.approx(RETIROS_30["derecha"], abs=1e-3)
    assert "<svg" in r["general"]["svg"] and "svg_isometrico" not in r["general"]


def test_api_sugerir(cliente):
    r = cliente.post("/api/cad/emplazar/sugerir", json={"vit": "vit-prueba", "lote": "prueba-01", "n": 3})
    assert r.status_code == 200
    sug = r.json()["sugerencias"]
    assert 1 <= len(sug) <= 3
    # la primera sugerencia, pedida a /verificar, da el mismo veredicto
    v = cliente.post("/api/cad/verificar", json={"vit": "vit-prueba", "lote": "prueba-01",
                                                  "emplazamiento": sug[0]["emplazamiento"], "svg": False}).json()
    assert v["veredicto"] == sug[0]["veredicto"]
    assert cliente.post("/api/cad/emplazar/sugerir", json={"vit": "vit-prueba", "lote": "prueba-01", "n": 0}).status_code == 422
    assert cliente.post("/api/cad/emplazar/sugerir", json={"vit": "no-existe", "lote": "prueba-01"}).status_code == 404
