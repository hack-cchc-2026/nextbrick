"""Chequeos: cada uno con su caso que cumple y su caso que falla; sin dato; régimen 6.2.9; veredicto."""

from dataclasses import replace

import pytest
from apoyo import rect

from nextbrick_cad.emplazar import Posicion
from nextbrick_cad.modelos import Chequeo, veredicto
from nextbrick_cad.motor import EvaluacionAmbos, evaluar, evaluar_objetos
from nextbrick_cad.verificar import CHEQUEOS


def _estado(ev, id):
    return ev.verificacion.chequeo(id).estado


@pytest.fixture(scope="module")
def base(datos):
    v, lo = datos.vit("vit-prueba"), datos.lote("prueba-01")
    return v, lo, datos.zona_de_lote(lo)


def test_lote_que_cabe_cumple_todo(datos):
    ev = evaluar(datos, "vit-prueba", "prueba-01")
    assert ev.veredicto == "cabe"
    assert {c.estado for c in ev.verificacion.chequeos} == {"cumple"}
    assert [c.id for c in ev.verificacion.chequeos] == [f.__name__.removeprefix("chequeo_") and c.id
                                                        for f, c in zip(CHEQUEOS, ev.verificacion.chequeos)]
    for c in ev.verificacion.chequeos:  # cada chequeo trae frase y fuente
        assert c.frase and c.fuente is not None, c.id


def test_cuentas_a_mano_prueba_01(datos):
    v = evaluar(datos, "vit-prueba", "prueba-01").verificacion
    assert v.chequeo("ocupacion_suelo").valor == pytest.approx(80 / 600, abs=1e-3)
    assert v.chequeo("constructibilidad").valor == pytest.approx(0.4)
    d = v.chequeo("densidad").detalle
    # bruta = 600 + 20 m de frente × 5 m (mitad de la calle de 10 m) = 700 m²; 8,4 hab / 0,07 ha = 120
    assert (d["superficie_neta_m2"], d["superficie_bruta_m2"]) == (600.0, 700.0)
    assert (d["densidad_neta_hab_ha"], d["densidad_bruta_hab_ha"]) == (140.0, 120.0)
    assert v.chequeo("densidad").estado == "cumple"  # con la neta (140 > 130) no cabría


# --------------------------------------------------------------------------- un caso que falla por chequeo


@pytest.mark.parametrize("id, cambio", [
    ("uso_suelo", {"vivienda_permitida": False}),
    ("subdivision_predial_minima", {"sdpm_m2": 1000.0}),
    ("constructibilidad", {"cc": 0.3}),
    ("altura_maxima", {"altura_max_m": 7.0}),
    ("densidad", {"densidad_hab_ha": 100.0}),
    ("ocupacion_suelo", {"cos": 0.1}),
])
def test_falla_por_norma_de_la_zona(datos, base, id, cambio):
    v, lo, z = base
    ev = evaluar_objetos(datos, v, lo, replace(z, **cambio))
    assert _estado(ev, id) == "no_cumple"
    assert ev.veredicto == "no_cabe"


def test_falla_antejardin(datos):
    ev = evaluar(datos, "vit-prueba", "prueba-01", posicion=Posicion(6.0, 1.0))
    assert _estado(ev, "antejardin") == "no_cumple"
    assert ev.verificacion.chequeo("antejardin").geometria_falla is not None


def test_falla_distanciamientos(datos):
    ev = evaluar(datos, "vit-prueba", "prueba-02")
    c = ev.verificacion.chequeo("distanciamientos")
    assert c.estado == "no_cumple" and "le faltan 1 m" in c.frase


def test_falla_rasante(datos):
    ev = evaluar(datos, "vit-prueba", "prueba-01", posicion=Posicion(1.0, 3.0))  # a 1 m del deslinde izquierdo
    assert _estado(ev, "rasante") == "no_cumple"  # 7,5 / tan 70° = 2,73 m


@pytest.mark.parametrize("id, cambio", [
    ("cobertura_regional", {"aprobacion": "cobertura_regiones"}),
    ("pisos", {"pisos": 4}),
])
def test_falla_por_aprobacion_de_la_vit(datos, base, id, cambio):
    v, lo, z = base
    if "aprobacion" in cambio:
        v = replace(v, aprobacion=replace(v.aprobacion, cobertura_regiones=["13"]))
    else:
        v = replace(v, **cambio)
    assert _estado(evaluar_objetos(datos, v, lo, z), id) == "no_cumple"


def test_lote_frio_requiere_complementos(datos):
    ev = evaluar(datos, "vit-prueba", "fria-01")
    for id in ("zona_termica", "zona_sismica", "suelo", "sanitario"):
        assert _estado(ev, id) == "requiere_complemento", id
    assert ev.veredicto == "cabe_con_complementos"


def test_distanciamiento_del_plan_menor_que_la_oguc_manda_la_oguc(datos):
    """ZF1 fija 3 m; la OGUC a 7,5 m pide 4 m: se exige el mayor."""
    d = evaluar(datos, "vit-prueba", "fria-01").verificacion.chequeo("distanciamientos").detalle
    lado = next(iter(d.values()))
    assert (lado["plan_m"], lado["oguc_m"], lado["exigido_m"]) == (3.0, 4.0, 4.0)


def test_zona_sin_valor_propio_aplica_la_oguc_y_lo_dice(datos):
    c = evaluar(datos, "vit-prueba", "prueba-01").verificacion.chequeo("distanciamientos")
    assert all(x["origen"] == "oguc" for x in c.detalle.values())
    assert "OGUC" in c.frase


def test_zona_termica_por_altitud(datos):
    assert _estado(evaluar(datos, "vit-prueba", "alta-01"), "zona_termica") == "requiere_complemento"  # H
    c = evaluar(datos, "vit-prueba", "alta-02").verificacion.chequeo("zona_termica")
    assert c.estado == "sin_dato" and "altitud" in c.frase


def test_zona_sismica_sin_resolver_es_sin_dato(datos):
    assert _estado(evaluar(datos, "vit-prueba", "alta-01"), "zona_sismica") == "sin_dato"


def test_suelo_sin_aprobacion_es_sin_dato_con_ficha(datos):
    ev = evaluar(datos, "baumax-ejemplo", "quisco-ejemplo")
    assert _estado(ev, "suelo") == "sin_dato"
    assert [f["gatillo"] for f in ev.complementos["fichas"] if f["id"] == "fundacion"] == ["revision_obligatoria"]


def test_zona_sin_datos_da_faltan_datos(datos):
    ev = evaluar(datos, "vit-prueba", "sindato-01")
    assert ev.veredicto == "faltan_datos"
    sin = {c.id for c in ev.verificacion.chequeos if c.estado == "sin_dato"}
    assert {"uso_suelo", "antejardin", "ocupacion_suelo", "altura_maxima", "densidad"} <= sin
    assert _estado(ev, "rasante") == "cumple"  # rasante nula → OGUC supletoria


# --------------------------------------------------------------------------- régimen art. 6.2.9


def test_629_angosto(datos):
    ev = evaluar(datos, "vit-prueba", "angosto-629", regimen="art_6_2_9")
    v = ev.verificacion
    assert ev.veredicto == "cabe_sujeto_a_confirmacion"
    assert v.chequeo("rasante").estado == "por_confirmar"
    assert v.chequeo("distanciamientos").estado == "cumple"
    assert v.condicion("unidades_por_superficie").estado == "cumple"  # 199,5 m² → hasta 4; la VIT tiene 3
    assert v.condicion("patio_min").estado == "cumple"
    assert v.condicion("beneficiarios").estado == "por_confirmar"
    assert {"ocupacion_suelo", "constructibilidad", "densidad"} <= {n["id"] for n in v.no_aplican}
    assert all(c.id not in ("ocupacion_suelo", "constructibilidad", "densidad") for c in v.chequeos)
    d = ev.a_dict()
    assert d["regimen"] == "art_6_2_9" and len(d["condiciones_regimen"]) == 5


def test_629_predio_chico_no_admite_tres_viviendas(datos, base):
    v, lo, z = base
    chico = replace(lo, id="chico", poligono=rect(10.5, 13.0))  # 136,5 m² → hasta 2 viviendas
    ev = evaluar_objetos(datos, v, chico, z, regimen="art_6_2_9")
    assert ev.verificacion.condicion("unidades_por_superficie").estado == "no_cumple"
    assert ev.veredicto == "no_cabe"


def test_629_patio_cuenta_franjas_de_1_4_m(datos, base):
    """VIT ciega salvo el frente, 2 viviendas, lote 10,8 × 13,4: 1,4 m a cada lado y al fondo.
    Las franjas de 1,4 m sí cuentan: patio = 144,72 − 80 − 21,6 (antejardín) = 43,12 m² ≥ 36."""
    v, lo, z = base
    ciega = replace(v, con_vano=[True, False, False, False], unidades=2)
    lote = replace(lo, id="justo", poligono=rect(10.8, 13.4))
    ev = evaluar_objetos(datos, ciega, lote, z, regimen="art_6_2_9")
    assert ev.emplazamiento.cabe
    c = ev.verificacion.condicion("patio_min")
    assert c.estado == "cumple" and c.valor == pytest.approx(43.12, abs=0.01)
    assert "1,4 m" in c.detalle["metodo"]


def test_629_patio_chico(datos, base):
    """Lote 10,5 × 13 con la vivienda a 1,25 m de cada lado y 1 m del fondo: lo libre son franjas
    de menos de 1,4 m, que no sirven de patio → 0 m² < 36."""
    v, lo, z = base
    ciega = replace(v, con_vano=[True, False, False, False], unidades=2)
    lote = replace(lo, id="apretado", poligono=rect(10.5, 13.0))
    ev = evaluar_objetos(datos, ciega, lote, z, regimen="art_6_2_9", posicion=Posicion(1.25, 2.0))
    c = ev.verificacion.condicion("patio_min")
    assert c.estado == "no_cumple" and c.valor == pytest.approx(0.0, abs=0.01)
    assert ev.veredicto == "no_cabe"


def test_629_predio_bajo_el_minimo(datos, base):
    v, lo, z = base
    mini = replace(lo, id="mini", poligono=rect(9.0, 10.0))
    ev = evaluar_objetos(datos, v, mini, z, regimen="art_6_2_9")
    assert ev.verificacion.condicion("superficie_min").estado == "no_cumple"


def test_ambos_compara_en_una_frase(datos):
    ev = evaluar(datos, "vit-prueba", "angosto-629", regimen="ambos")
    assert isinstance(ev, EvaluacionAmbos)
    assert ev.veredictos == {"general": "no_cabe", "art_6_2_9": "cabe_sujeto_a_confirmacion"}
    assert ev.comparacion.startswith("Con la norma general no cabe")
    assert "art. 6.2.9" in ev.comparacion
    d = ev.a_dict()
    assert set(d) >= {"general", "art_6_2_9", "comparacion", "veredictos"}


# --------------------------------------------------------------------------- veredicto


def _c(estado, grupo="plan_regulador"):
    return Chequeo(id="x", grupo=grupo, titulo="x", frase="x", estado=estado)


@pytest.mark.parametrize("estados, esperado", [
    (["cumple"], "cabe"),
    (["cumple", "requiere_complemento"], "cabe_con_complementos"),
    (["por_confirmar", "requiere_complemento"], "cabe_sujeto_a_confirmacion"),
    (["sin_dato", "por_confirmar"], "cabe_sujeto_a_confirmacion"),
    (["sin_dato"], "faltan_datos"),
    (["no_cumple", "sin_dato", "por_confirmar"], "no_cabe"),
])
def test_orden_del_veredicto(estados, esperado):
    assert veredicto([_c(e) for e in estados]) == esperado


def test_sin_dato_de_la_vit_no_cambia_el_veredicto():
    assert veredicto([_c("cumple"), _c("sin_dato", "aprobacion_vit")]) == "cabe"
