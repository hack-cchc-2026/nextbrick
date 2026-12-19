"""Comparar lotes (semáforo + puntaje) y búsqueda inversa de zonas, con régimen."""

import pytest
from apoyo import VIT_REAL

from nextbrick_cad.comparar import buscar_zonas, comparar, tabla


def test_orden_por_semaforo_y_puntaje(datos):
    res = comparar(datos, "vit-prueba", ["prueba-01", "prueba-02", "fria-01", "sindato-01"])
    assert [f["lote"] for f in res["filas"]] == ["prueba-01", "fria-01", "sindato-01", "prueba-02"]
    assert [f["semaforo"] for f in res["filas"]] == ["verde", "amarillo", "gris", "rojo"]
    assert res["pesos"]["productividad"] == 40  # del traspaso
    f = res["filas"][0]
    # 40 + 30 + 10 + 10 × (1 − 2 % / 30) + 10 = 99,3 (pendiente del 2 %)
    assert f["puntaje"] == pytest.approx(99.3) and set(f["detalle_puntaje"]) == set(res["pesos"])


def test_pesos_dados_se_reescalan(datos):
    res = comparar(datos, "vit-prueba", ["prueba-01"], pesos={"seguridad": 1, "trabajadores": 1})
    assert res["pesos"] == {"seguridad": 50.0, "trabajadores": 50.0} and res["notas"]


def test_comparar_regimen_ambos(datos):
    res = comparar(datos, "vit-prueba", ["prueba-01", "angosto-629"], regimen="ambos")
    por = {f["lote"]: f for f in res["filas"]}
    assert por["angosto-629"]["mejor_regimen"] == "art_6_2_9"
    assert por["angosto-629"]["veredictos"] == {"general": "no_cabe", "art_6_2_9": "cabe_sujeto_a_confirmacion"}
    assert por["prueba-01"]["mejor_regimen"] == "general" and por["prueba-01"]["semaforo"] == "verde"
    assert "art. 6.2.9" in tabla(res)


def test_regimen_invalido(datos):
    with pytest.raises(ValueError):
        comparar(datos, "vit-prueba", regimen="nuevo")


def test_buscar_zonas(datos):
    res = buscar_zonas(datos, "vit-prueba", frente_m=20, fondo_m=30, ancho_calle_m=10)
    zonas = {(f["comuna"], f["zona"]): f["veredicto"] for f in res["resultados"]}
    assert zonas[("Comuna Prueba", "ZP1")] == "cabe"
    assert zonas[("Comuna Fría", "ZF1")] == "cabe_con_complementos"
    angosto = buscar_zonas(datos, "vit-prueba", frente_m=10.5, fondo_m=19, ancho_calle_m=10)
    assert all(f["veredicto"] != "cabe" for f in angosto["resultados"])
    ambos = buscar_zonas(datos, "vit-prueba", frente_m=10.5, fondo_m=19, ancho_calle_m=10, regimen="ambos")
    assert any(f["mejor_regimen"] == "art_6_2_9" for f in ambos["resultados"])


def test_comparar_lotes_reales(reales):
    res = comparar(reales, VIT_REAL, regimen="ambos")
    assert len(res["filas"]) == len(reales.lotes())
