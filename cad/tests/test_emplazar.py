"""Emplazamiento: cuentas a mano sobre lotes rectangulares (ver tests/fixtures/generar_fixtures.py)."""

import pytest

from nextbrick_cad.emplazar import Posicion, distancia_oguc, emplazar
from nextbrick_cad.motor import evaluar

R = {"frente": 3.0, "fondo": 17.0, "izquierda": 6.0, "derecha": 6.0}


def test_distanciamiento_oguc_por_tramos(datos):
    nv = datos.normativa()
    assert [distancia_oguc(nv, h, True) for h in (3.0, 3.5, 5.0, 7.0, 7.5)] == [3.0, 3.0, 3.0, 3.0, 4.0]
    assert [distancia_oguc(nv, h, False) for h in (3.0, 3.5, 5.0, 7.0, 7.5)] == [1.4, 1.4, 2.5, 2.5, 4.0]


def test_lote_20x30_centrado_contra_el_antejardin(datos):
    e = evaluar(datos, "vit-prueba", "prueba-01").emplazamiento
    assert e.cabe and e.modo == "automatico" and e.rotacion_grados == 0
    assert e.retiros_m() == R


@pytest.mark.parametrize("lote", ["norte-01", "girado-01"])
def test_lote_girado_o_con_calle_al_norte_da_los_mismos_retiros(datos, lote):
    assert evaluar(datos, "vit-prueba", lote).emplazamiento.retiros_m() == R


def test_lote_angosto_no_cabe_y_muestra_mejor_esfuerzo(datos):
    e = evaluar(datos, "vit-prueba", "prueba-02").emplazamiento
    assert not e.cabe and e.modo == "mejor_esfuerzo"
    assert e.retiros_m()["izquierda"] == e.retiros_m()["derecha"] == 3.0  # (14 − 8) / 2


def test_por_fachada_cabe_y_conservador_no(datos):
    """vit-baja (5 m): 3 m hacia el lado con ventanas, 2,5 m hacia el ciego → 13,5 m ≤ 13,8; conservador 14 m."""
    assert evaluar(datos, "vit-baja", "prueba-03").emplazamiento.cabe
    assert not evaluar(datos, "vit-baja", "prueba-03", modo_distanciamiento="conservador").emplazamiento.cabe


def test_posicion_manual_y_vuelta(datos):
    auto = evaluar(datos, "vit-prueba", "norte-01").emplazamiento.a_dict()
    x, y = auto["origen"]
    man = evaluar(datos, "vit-prueba", "norte-01", posicion=Posicion(x, y, auto["rotacion_grados"])).emplazamiento
    assert man.modo == "manual" and man.retiros_m() == R


def test_posicion_manual_movida(datos):
    e = evaluar(datos, "vit-prueba", "prueba-01", posicion=Posicion(8.0, 3.0)).emplazamiento
    assert e.retiros_m()["izquierda"] == 8.0 and e.retiros_m()["derecha"] == 4.0


def test_629_adosa_el_muro_ciego(datos):
    """angosto-629 (11 m): 0 m al lado ciego (adosado, sin rasante) + 8 m + 3 m al lado con ventanas,
    que pide 2,5 m de distanciamiento y 2,73 m de rasante (7,5 m a 70°)."""
    e = evaluar(datos, "vit-prueba", "angosto-629", regimen="art_6_2_9").emplazamiento
    assert e.cabe
    assert e.retiros_m()["izquierda"] == 0.0 and e.retiros_m()["derecha"] == 3.0
    (req, muro), = e.adosamientos()
    assert req.lado == "izquierda" and not req.con_vano and muro.length == pytest.approx(10.0, abs=0.05)
    assert e.retiros_m()["frente"] == 2.0  # antejardín: mín(plan 3 m, 2 m del art. 6.2.9)


def test_general_no_adosa_una_vivienda_alta(datos):
    e = evaluar(datos, "vit-prueba", "angosto-629").emplazamiento
    assert not e.cabe and e.adosamientos() == []


def test_regimen_invalido(datos):
    v, lo = datos.vit("vit-prueba"), datos.lote("prueba-01")
    with pytest.raises(ValueError):
        emplazar(v, lo, datos.zona_de_lote(lo), datos.normativa(), regimen="otro")
