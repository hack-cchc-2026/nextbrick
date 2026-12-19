"""Regresiones de la auditoría de reglas (datawarehouse/notes/2026-12-18-auditoria-reglas-cad.md).

Cada test reproduce el caso del informe con su mismo ayudante: la VIT real de la demo sobre lotes
inventados (rectángulos), región 13 salvo que se diga otra cosa. Si la VIT real no está, se saltan
(los de datos de prueba no).
"""

from __future__ import annotations

import dataclasses
import xml.etree.ElementTree as ET

import pytest
from shapely.geometry import shape

from nextbrick_cad.datos import Datos, cargar_datos, lote_desde_dict
from nextbrick_cad.emplazar import Posicion
from nextbrick_cad.formato import falta_es, par_es
from nextbrick_cad.modelos import Fuente, Lote, Regla, Sanitario, Zona
from nextbrick_cad.motor import evaluar
from nextbrick_cad.servicios import sugerir_emplazamientos
from nextbrick_cad.svg import dibujar_svg
from nextbrick_cad.verificar import NO_REVISADO, verificar

from apoyo import FIXTURES

VIT_DEMO = "baumax-pequeno-condominio-3p"


@pytest.fixture(scope="module")
def D():
    d = cargar_datos(recargar=True)
    if VIT_DEMO not in set(d.vits()):
        pytest.skip("sin la VIT real de la demo")
    return d


@pytest.fixture(scope="module")
def NV(D):
    return D.normativa()


@pytest.fixture(scope="module")
def V0(D):
    return D.vit(VIT_DEMO)


def lote(poly, region="13", ancho=10.0, **kw) -> Lote:
    return Lote(id="t", nombre="t", poligono=poly, frente_arista=0, comuna="Santiago", region_codigo=region,
                zona="T", ancho_calle_m=ancho, sanitario=Sanitario(True, True), suelo_tipo="C", **kw)


def zona(**kw) -> Zona:
    b = dict(comuna="Santiago", zona="T", region_codigo="13", vivienda_permitida=True, antejardin_m=2.0,
             distanciamiento=Regla("oguc"), rasante=Regla("oguc"), fuente=Fuente("prueba", None))
    b.update(kw)
    return Zona(**b)


def rect(w, d):
    return [(0, 0), (w, 0), (w, d), (0, d)]


def est(v, id_):
    return next(c for c in v.chequeos + v.condiciones if c.id == id_).estado


def ch(v, id_):
    return next(c for c in v.chequeos + v.condiciones if c.id == id_)


# --------------------------------------------------------------------------- A1: dentro del lote


@pytest.mark.parametrize("pos", [Posicion(30, 2, 0), Posicion(-12, 2, 0), Posicion(5, 40, 0)])
def test_a1_casa_entera_fuera_del_lote_no_cabe(V0, NV, pos):
    """Lote de 20 × 30 (como el-quisco-01), casa movida a mano fuera del lote: antes «cabe»."""
    v = verificar(V0, lote(rect(20, 30)), zona(), NV, posicion=pos)
    c = ch(v, "dentro_del_lote")
    assert c.estado == "no_cumple" and v.veredicto == "no_cabe"
    assert c.geometria_falla is not None
    assert shape(c.geometria_falla).area == pytest.approx(V0_AREA(V0), rel=1e-6)
    assert "sale del lote" in c.frase


def V0_AREA(v):
    from shapely.geometry import Polygon
    return Polygon(v.huella).area


@pytest.mark.parametrize("dx", [-1.0, -3.0])
def test_a1_629_casa_dentro_del_vecino(V0, NV, dx):
    """6.2.9 a mano, lote 12 × 20, casa 1 m o 3 m dentro del predio vecino: antes «cabe sujeto»."""
    v = verificar(V0, lote(rect(12, 20)), zona(), NV, regimen="art_6_2_9", posicion=Posicion(dx, 2, 0))
    e = v.emplazamiento
    assert est(v, "dentro_del_lote") == "no_cumple" and v.veredicto == "no_cabe"
    assert e.retiro(3) == pytest.approx(dx, abs=1e-6)  # izquierda: con signo
    assert not e.adosado(3) and not e.adosamientos()  # no cuenta como adosado desde afuera
    assert f"{abs(dx):g} m".replace(".", ",") in ch(v, "dentro_del_lote").frase


def test_a1_automatico_lote_mas_angosto_que_la_casa(V0, NV):
    """Modo automático, 6.2.9, lote de 7 m para una casa de 7,58 m: antes «cabe sujeto», con un muro
    adosado «de 0,04 m (0 %)»."""
    v = verificar(V0, lote(rect(7, 30)), zona(), NV, regimen="art_6_2_9")
    e = v.emplazamiento
    assert e.modo == "mejor_esfuerzo" and not e.dentro
    assert v.veredicto == "no_cabe" and est(v, "dentro_del_lote") == "no_cumple"
    assert not e.adosamientos()
    assert any("más angosto que la vivienda" in o for o in e.observaciones)
    assert "no cabe ni pegada a los deslindes" in ch(v, "dentro_del_lote").frase
    assert e.a_dict()["dentro_del_lote"] is False and e.a_dict()["fuera_del_lote_m2"] > 5


def test_a1_sugerir_nunca_devuelve_una_posicion_fuera(D, V0, NV):
    datos = _datos_con_lote(D, lote(rect(7, 30)), zona())
    res = sugerir_emplazamientos(datos, V0.id, "t", regimen="art_6_2_9")
    assert res["sugerencias"] == [] and res["nota"]


def test_a1_svg_dibuja_lo_que_sobresale(V0, NV, D):
    datos = _datos_con_lote(D, lote(rect(12, 20)), zona())
    ev = evaluar(datos, V0.id, "t", regimen="art_6_2_9", posicion=Posicion(-1, 2, 0))
    raiz = ET.fromstring(dibujar_svg(ev))
    g = raiz.find(".//{http://www.w3.org/2000/svg}g[@id='chequeo-dentro_del_lote']")
    assert g is not None and g.get("data-estado") == "no_cumple"


def _datos_con_lote(D, lo: Lote, zo: Zona) -> Datos:
    """Datos reales con un lote «t» y su zona inventados (para los servicios, que piden ids)."""
    d = Datos(D.raiz)
    d._lotes["t"] = lo
    original = d.zona_de_lote
    d.zona_de_lote = lambda l: zo if l.id == "t" else original(l)  # type: ignore[method-assign]
    return d


# --------------------------------------------------------------------------- A2: adosado sin rasante


def test_a2_adosado_general_no_se_reprueba_por_la_rasante(V0, NV):
    """VIT de 1 piso y 3 m, régimen general, lote 9,5 × 30. Antes: adosada a la izquierda (2.6.2) y
    reprobada por la rasante de ese mismo deslinde («queda a 0 m, donde la rasante permite 0 m»).
    (Con los datos de hoy la fachada derecha tiene ventanas; se usa una variante ciega a los dos lados
    para que quepa adosada, que es lo que el informe probó.)"""
    v1 = dataclasses.replace(V0, pisos=1, altura_total_m=3.0, unidades=1, con_vano=[True, False, True, False])
    v = verificar(v1, lote(rect(9.5, 30)), zona(), NV)
    e = v.emplazamiento
    assert e.adosado(3)
    r = ch(v, "rasante")
    assert r.estado == "cumple"
    assert "va adosada" in r.frase and "2.6.2" in r.frase
    assert r.detalle["exentos_por_adosamiento"] == ["izquierda"]
    assert est(v, "distanciamientos") == "cumple" and "no lleva distanciamiento ni rasante" in ch(v, "distanciamientos").frase
    assert v.veredicto != "no_cabe"


def test_a2_629_muro_adosado_no_se_pinta_rojo(V0, NV):
    """6.2.9, lote 9,5 × 20, casa adosada a la izquierda: la rasante de ese deslinde no se mide y su
    falla (si la hay, por el lado con ventanas) no toca el muro adosado."""
    v = verificar(V0, lote(rect(9.5, 20)), zona(), NV, regimen="art_6_2_9", posicion=Posicion(0, 2, 0))
    r = ch(v, "rasante")
    assert "izquierda" in r.detalle["exentos_por_adosamiento"]
    assert "Desde el deslinde de la izquierda" not in r.frase
    if r.geometria_falla is not None:
        assert shape(r.geometria_falla).bounds[0] > 1.0  # lejos del deslinde izquierdo (x = 0)


# --------------------------------------------------------------------------- A4 / C3: plan vs OGUC


def test_a4_rasante_del_plan_menos_exigente_no_manda(V0, NV):
    """Región 10 (OGUC 60°), plan 80°, lote 16 m: antes «cumple, pide 1,45 m». Ahora manda la OGUC: 4,74 m."""
    v = verificar(V0, lote(rect(16, 32), region="10"), zona(region_codigo="10", rasante=Regla("valor", grados=80)), NV)
    r = ch(v, "rasante")
    assert r.estado == "no_cumple" and v.veredicto == "no_cabe"
    assert "60°" in r.frase and "menos exigente" in r.frase and "2.6.3" in r.frase
    assert {q.rasante_origen for q in v.emplazamiento.requisitos} == {"oguc_sobre_plan"}


def test_a4_rasante_del_plan_mas_exigente_si_manda(V0, NV):
    v = verificar(V0, lote(rect(30, 32), region="13"), zona(rasante=Regla("valor", grados=60)), NV)
    assert {q.rasante_grados for q in v.emplazamiento.requisitos} == {60}
    assert {q.rasante_origen for q in v.emplazamiento.requisitos} == {"plan_regulador"}


def test_a4_regiones_de_excepcion_usan_el_plan(V0, NV):
    """En las regiones 15, 01, 02, 11 y 12 el plan puede pedir menos (art. 2.6.3)."""
    assert set(NV.regiones_plan_menos_exigente) == {"15", "01", "02", "11", "12"}
    v = verificar(V0, lote(rect(16, 32), region="12"), zona(region_codigo="12", rasante=Regla("valor", grados=80)), NV)
    r = ch(v, "rasante")
    assert r.estado == "cumple" and "80°" in r.frase and "región 12" in r.frase


def test_c3_distanciamiento_del_plan_en_region_12(V0, NV):
    """Región 12, plan de 3 m, lote 14,5 m: antes se exigían los 4 m de la OGUC y daba no_cabe."""
    v = verificar(V0, lote(rect(14.5, 32), region="12"), zona(region_codigo="12", distanciamiento=Regla("valor", metros=3)), NV)
    d = ch(v, "distanciamientos")
    assert d.estado == "cumple" and d.limite == 3
    assert all(q.exigido_m == 3 for q in v.emplazamiento.requisitos if not q.es_frente)


def test_c3_fuera_de_las_regiones_el_plan_no_baja_la_oguc(V0, NV):
    v = verificar(V0, lote(rect(14.5, 32)), zona(distanciamiento=Regla("valor", metros=3)), NV)
    assert all(q.exigido_m == 4 for q in v.emplazamiento.requisitos if not q.es_frente)


# --------------------------------------------------------------------------- A5: 6.2.9 con más de 4 viviendas


def test_a5_mas_de_12_viviendas_no_cabe(V0, NV):
    v = verificar(dataclasses.replace(V0, unidades=13), lote(rect(30, 30)), zona(), NV, regimen="art_6_2_9")
    c = ch(v, "unidades_por_superficie")
    assert c.estado == "no_cumple" and c.limite == 12 and v.veredicto == "no_cabe"


@pytest.mark.parametrize("u,m2", [(4, 36), (5, 60), (8, 60), (9, 90), (12, 90)])
def test_a5_patio_por_cantidad_de_viviendas(V0, NV, u, m2):
    v = verificar(dataclasses.replace(V0, unidades=u), lote(rect(30, 30)), zona(), NV, regimen="art_6_2_9")
    assert ch(v, "patio_min").limite == m2


def test_a5_densidad_neta_220(V0, NV):
    """5 viviendas en 186 m²: 268,8 viv/ha > 220. Antes la frase citaba la tabla de hasta 4 viviendas."""
    v = verificar(dataclasses.replace(V0, unidades=5), lote(rect(12, 15.5)), zona(), NV, regimen="art_6_2_9")
    c = ch(v, "unidades_por_superficie")
    assert c.estado == "no_cumple" and c.limite == 220
    assert "220" in c.frase and "permite solo 4" not in c.frase
    ok = verificar(dataclasses.replace(V0, unidades=6), lote(rect(30, 30)), zona(), NV, regimen="art_6_2_9")
    assert est(ok, "unidades_por_superficie") == "cumple"
    assert est(ok, "programa_minvu") == "por_confirmar"


def test_a5_cinco_pisos_mas_mansarda(V0, NV):
    """8 viviendas y 6 pisos: antes la altura quedaba «por confirmar»."""
    v = verificar(dataclasses.replace(V0, unidades=8, pisos=6), lote(rect(30, 30)), zona(), NV, regimen="art_6_2_9")
    a = ch(v, "altura_maxima")
    assert a.estado == "no_cumple" and a.limite == 5
    v5 = verificar(dataclasses.replace(V0, unidades=8), lote(rect(30, 30)), zona(), NV, regimen="art_6_2_9")
    assert est(v5, "altura_maxima") == "cumple"


def test_a5_valores_desde_oguc_json(NV):
    r = NV.regimen_6_2_9
    assert r.unidades_max_total == 12 and r.densidad_neta_max_viv_ha == 220
    assert r.pisos_max_hasta_12_unidades == 5 and r.adosamiento_distancia_max_m == 0.5
    assert [m for _, _, m in r.patio_min_m2_por_unidades] == [36, 60, 90]
    assert r.origen_valores  # dice de dónde salió cada número


# --------------------------------------------------------------------------- A6: lotes esquina


def test_a6_esquina_antejardin_en_los_dos_frentes(V0, NV):
    """Lote esquina 20 × 30, calle también a la derecha, plan con 5 m de antejardín. Antes la segunda
    calle era un vecino: se pedían 4 m de distanciamiento en vez de 5 m de antejardín."""
    lo = lote(rect(20, 30), frentes_aristas=(0, 1), anchos_calle={0: 10.0, 1: 12.0})
    z5 = zona(antejardin_m=5.0)
    v = verificar(V0, lo, z5, NV, posicion=Posicion(8.42, 6, 0))  # a 4 m de la calle de la derecha
    a = ch(v, "antejardin")
    assert a.estado == "no_cumple" and "en la esquina" in a.frase
    assert v.veredicto == "no_cabe"
    d = ch(v, "distanciamientos")
    assert "derecha" not in d.frase  # la calle no es un vecino
    auto = verificar(V0, lo, z5, NV)
    assert auto.emplazamiento.retiros_m()["derecha"] >= 5 - 1e-6 and est(auto, "antejardin") == "cumple"
    der = next(q for q in auto.emplazamiento.requisitos if q.arista == 1)
    assert der.es_frente and not der.principal and der.rasante_desfase_m == 6.0


def test_a6_esquina_629_dos_metros_por_ambos_frentes(V0, NV):
    lo = lote(rect(20, 30), frentes_aristas=(0, 1))
    v = verificar(V0, lo, zona(antejardin_m=5.0), NV, regimen="art_6_2_9", posicion=Posicion(11, 6, 0))
    assert ch(v, "antejardin").estado == "no_cumple"  # 1,42 m < 2 m hacia la segunda calle
    v2 = verificar(V0, lo, zona(antejardin_m=5.0), NV, regimen="art_6_2_9", posicion=Posicion(10.42, 6, 0))
    assert ch(v2, "antejardin").estado == "cumple"


def test_a6_esquina_densidad_suma_la_otra_calle(V0, NV):
    lo = lote(rect(20, 30), frentes_aristas=(0, 1), anchos_calle={1: 12.0})
    v = verificar(V0, lo, zona(densidad_hab_ha=500.0), NV)
    d = ch(v, "densidad")
    assert "otra calle de la esquina" in d.frase
    assert d.detalle["superficie_bruta_m2"] == pytest.approx(600 + 20 * 5 + 30 * 6, abs=0.1)


def test_a6_lectura_de_frentes_aristas():
    base = {"id": "esq", "nombre": "e", "poligono": rect(20, 30), "frente_arista": 0,
            "comuna": "Santiago", "region_codigo": "13", "zona": "T"}
    l3 = lote_desde_dict({**base, "frentes_aristas": [0, {"arista": 1, "ancho_calle_m": 12}]})
    assert l3.frentes_aristas == (0, 1) and l3.anchos_calle == {1: 12.0}
    l2 = lote_desde_dict({**base, "esquina": True})
    assert l2.esquina and any("Lote esquina sin «frentes_aristas»" in o for o in l2.observaciones)


# --------------------------------------------------------------------------- B: frases y números


def test_b1_629_no_esconde_complementos(datos_fx):
    """fria-01 necesita paquete térmico, fundación y sanitario: bajo el 6.2.9 el veredicto sigue
    «sujeto a confirmación», pero `tambien` y el titular los nombran."""
    ev = evaluar(datos_fx, "vit-prueba", "fria-01", regimen="ambos")
    a = ev.art_6_2_9
    assert a.veredicto == "cabe_sujeto_a_confirmacion"
    t = a.verificacion.tambien
    assert set(t["complementos"]) == {"termico", "fundacion", "sanitario"}
    assert "paquete térmico" in a.verificacion.titular and "además necesita" in a.verificacion.titular
    assert "paquete térmico" in ev.comparacion
    d = a.a_dict()
    assert d["tambien"]["complementos"] and d["titular"]


def test_b1_629_nombra_los_datos_que_faltan(datos_fx):
    ev = evaluar(datos_fx, "vit-prueba", "alta-02", regimen="art_6_2_9")
    assert "zona_termica" in ev.verificacion.tambien["faltan_datos"]
    assert "faltan datos de la zona térmica" in ev.verificacion.titular


def test_b2_zona_termica_sin_dato_no_es_cabe(datos_fx):
    """Sin altitud en una comuna con zona por altitud, la zona térmica queda sin dato: antes «cabe»."""
    ev = evaluar(datos_fx, "vit-prueba", "alta-02")
    assert ev.verificacion.chequeo("zona_termica").estado == "sin_dato"
    assert ev.veredicto == "faltan_datos"


def test_b2_cobertura_regional_sin_dato_sigue_siendo_nota(datos_fx):
    v = datos_fx.vit("vit-prueba")
    sin_reg = dataclasses.replace(v, aprobacion=dataclasses.replace(v.aprobacion, cobertura_regiones=None))
    from nextbrick_cad.motor import evaluar_objetos
    lo = datos_fx.lote("prueba-01")
    ev = evaluar_objetos(datos_fx, sin_reg, lo, datos_fx.zona_de_lote(lo))
    assert ev.verificacion.chequeo("cobertura_regional").estado == "sin_dato"
    assert ev.veredicto == "cabe"


def test_b3_le_faltan_menos_de_1_mm(V0, NV):
    """Lote de 15,579 m: antes «queda a 4 m y se exigen 4 m: le faltan 0 m»."""
    v = verificar(V0, lote(rect(15.579, 30)), zona(), NV)
    d = ch(v, "distanciamientos")
    assert d.estado == "no_cumple"
    assert "le faltan 0 m" not in d.frase and "menos de 1 mm" in d.frase
    assert "3,9995 m" in d.frase


def test_b3_rasante_no_dice_permite_lo_mismo_que_mide(V0, NV):
    v = verificar(V0, lote(rect(17.059, 32), region="10"), zona(region_codigo="10"), NV)
    r = ch(v, "rasante")
    assert r.estado == "no_cumple"
    assert "faltan 0 m" not in r.frase and "permite solo 8,21 m" not in r.frase


def test_b3_superficie_99_99(V0, NV):
    v = verificar(V0, lote(rect(9.999, 10)), zona(), NV, regimen="art_6_2_9")
    c = ch(v, "superficie_min")
    assert c.estado == "no_cumple" and "99,99 m²" in c.frase


def test_b3_predio_200_01(V0, NV):
    v = verificar(V0, lote(rect(10.0005, 20)), zona(), NV, regimen="art_6_2_9")
    assert "200,01 m²" in ch(v, "unidades_por_superficie").frase


def test_b3_ayudantes_de_formato():
    assert par_es(3.9996, 4.0) == ("3,9996 m", "4 m")
    assert par_es(4.5, 4.0) == ("4,5 m", "4 m")
    assert falta_es(0.0004) == "menos de 1 mm" and falta_es(0.003) == "menos de 1 cm" and falta_es(0.79) == "0,79 m"


def test_b4_largo_real_del_muro_adosado(V0, NV):
    """El muro ciego de la VIT mide 9,17 m; antes se informaban 9,19 m (sumaba los arranques)."""
    v = verificar(V0, lote(rect(12, 20)), zona(), NV, regimen="art_6_2_9", posicion=Posicion(0, 2, 0))
    (req, muro), = v.emplazamiento.adosamientos()
    assert muro.length == pytest.approx(9.17, abs=1e-6)
    assert "9,17 m" in ch(v, "distanciamientos").frase and "9,19" not in ch(v, "distanciamientos").frase


def test_b6_no_revisado_en_todo_resultado(datos_fx):
    d = evaluar(datos_fx, "vit-prueba", "prueba-01").a_dict()
    ids = {x["id"] for x in d["no_revisado"]}
    assert {"estacionamientos", "cierros_ochavos", "envolvente_adosamiento", "accesibilidad",
            "proyectos_especialidad"} <= ids
    assert ids == {x["id"] for x in NO_REVISADO}


def test_b6_no_revisado_por_la_api(monkeypatch):
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from nextbrick_cad.api import router
    monkeypatch.setenv("NEXTBRICK_CAD_DATA", str(FIXTURES))
    app = FastAPI()
    app.include_router(router, prefix="/api/cad")
    r = TestClient(app).post("/api/cad/verificar", json={"vit": "vit-prueba", "lote": "prueba-01", "con_svg": False})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["no_revisado"] and "titular" in j and "tambien" in j


def test_b7_adosamiento_general_cita_el_2_6_2(V0, NV):
    v1 = dataclasses.replace(V0, pisos=1, altura_total_m=3.0, unidades=1, con_vano=[True, False, True, False])
    d = ch(verificar(v1, lote(rect(9.5, 30)), zona(), NV), "distanciamientos")
    assert "2.6.2" in (d.fuente.texto if d.fuente else "")


# --------------------------------------------------------------------------- C1: 0,5 m bajo el 6.2.9


@pytest.mark.parametrize("x", [0.005, 0.02, 0.3, 0.5])
def test_c1_muro_a_medio_metro_cuenta_como_adosado(V0, NV, x):
    """Lote 12 × 20, 6.2.9: antes 0,3 m daba no_cabe («se exigen 1,4 m») y 0,005 m daba cabe."""
    v = verificar(V0, lote(rect(12, 20)), zona(), NV, regimen="art_6_2_9", posicion=Posicion(x, 2, 0))
    assert v.emplazamiento.adosado(3)
    assert est(v, "distanciamientos") == "cumple"
    if x > 0.01:
        assert "0,5 m del deslinde" in ch(v, "distanciamientos").frase


def test_c1_solo_hasta_4_viviendas(V0, NV):
    v = verificar(dataclasses.replace(V0, unidades=5), lote(rect(30, 30)), zona(), NV, regimen="art_6_2_9",
                  posicion=Posicion(0.3, 2, 0))
    assert not v.emplazamiento.adosado(3)


def test_c1_regimen_general_sigue_en_1_cm(V0, NV):
    v1 = dataclasses.replace(V0, pisos=1, altura_total_m=3.0, unidades=1, con_vano=[True, False, True, False])
    v = verificar(v1, lote(rect(9.5, 30)), zona(), NV, posicion=Posicion(0.3, 2, 0))
    assert not v.emplazamiento.adosado(3)


# --------------------------------------------------------------------------- notas de criterio


def test_nota_losa_de_cubierta(V0, NV):
    cub = (V0.crudo.get("alturas_m") or {}).get("nivel_cubierta")
    if cub is None:
        pytest.skip("la VIT no informa el nivel de cubierta")
    v = verificar(V0, lote(rect(20, 30)), zona(altura_max_m=8.0), NV)
    a = ch(v, "altura_maxima")
    assert a.estado == "no_cumple" and "losa de cubierta" in a.frase


def test_nota_superficie_5_1_11(V0, NV):
    v = verificar(V0, lote(rect(20, 30)), zona(cc=2.0), NV)
    assert "5.1.11" in ch(v, "constructibilidad").frase


@pytest.fixture(scope="module")
def datos_fx():
    return Datos(FIXTURES)


def test_a1_ninguna_ubicacion_automatica_real_sale_del_lote():
    """Para cada VIT real × lote real × régimen: si el motor dice que encontró lugar, la casa está
    dentro del lote. (Una astilla numérica de la suma de Minkowski ubicaba baumax-edificio-5p fuera de
    puerto-varas-01 «en automático».)"""
    d = cargar_datos(recargar=True)
    for vid in d.vits():
        for lid in d.lotes():
            for reg in ("general", "art_6_2_9"):
                e = evaluar(d, vid, lid, regimen=reg).emplazamiento
                if e.modo != "mejor_esfuerzo":
                    assert e.dentro, (vid, lid, reg)


def test_a1_traslaciones_sin_astillas():
    """Región no convexa (lote en L) y figura en cruz: toda traslación devuelta deja la figura dentro."""
    from shapely import affinity
    from shapely.geometry import Polygon

    from nextbrick_cad.geometria import partes, traslaciones_factibles
    region = Polygon([(0, 0), (60, 0), (60, 25), (35, 25), (35, 34), (0, 34)])
    cruz = Polygon([(1.6, 0), (21.71, 0), (21.71, 3.38), (23.31, 3.38), (23.31, 9.32), (21.71, 9.32), (21.71, 12.7),
                    (1.6, 12.7), (1.6, 9.32), (0, 9.32), (0, 3.38), (1.6, 3.38)])
    t = traslaciones_factibles(cruz, region)
    assert not t.is_empty
    holgada = region.buffer(1e-3, join_style="mitre")
    for g in partes(t):
        for x, y in list(getattr(g, "exterior", g).coords):
            assert holgada.contains(affinity.translate(cruz, x, y))


# --------------------------------------------------------------------------- VIT sin altura publicada y marcas


def test_sin_altura_lo_que_depende_de_ella_queda_sin_dato(V0, NV):
    """Sin altura: distanciamiento por tramo de la OGUC, rasante y altura en metros → sin dato. Lo que no
    depende de la altura (6.2.9: 2,5/1,4 m en toda la altura; tope en pisos) sí se responde."""
    sin_h = dataclasses.replace(V0, altura_total_m=None)
    g = verificar(sin_h, lote(rect(20, 30)), zona(altura_max_m=10.5), NV)
    assert {est(g, x) for x in ("distanciamientos", "rasante", "altura_maxima")} == {"sin_dato"}
    assert "altura" in ch(g, "distanciamientos").frase
    a = verificar(sin_h, lote(rect(20, 30)), zona(), NV, regimen="art_6_2_9")
    assert est(a, "distanciamientos") == "cumple" and est(a, "altura_maxima") == "cumple"
    assert est(a, "rasante") == "sin_dato"


def test_sin_altura_el_plan_no_basta_si_la_oguc_podria_pedir_mas(V0, NV):
    """Plan de 3 m, casa a 3,5 m del vecino, sin altura: la OGUC pide hasta 4 m según el tramo → sin dato
    (no se supone el tramo bajo). A 4,5 m cumple con cualquier altura."""
    sin_h = dataclasses.replace(V0, altura_total_m=None)
    z3 = zona(distanciamiento=Regla("valor", metros=3))
    v = verificar(sin_h, lote(rect(14.58, 30)), z3, NV)
    d = ch(v, "distanciamientos")
    assert d.estado == "sin_dato" and "no informa su altura" in d.frase
    v2 = verificar(sin_h, lote(rect(16.58, 30)), z3, NV)
    assert est(v2, "distanciamientos") == "cumple"


def test_marcas_de_vit_y_origen_de_lote(V0, NV):
    from nextbrick_cad.verificar import avisos_vit, origen_lote
    inferida = dataclasses.replace(V0, altura_total_m=None, crudo={**V0.crudo, "dimensiones_inferidas": True})
    assert [a["texto"] for a in avisos_vit(inferida)] == ["dimensiones inferidas", "altura no publicada"]
    assert avisos_vit(V0) == []
    real = dataclasses.replace(lote(rect(20, 30)), ficticio=False,
                               crudo={"fuente": {"texto": "Polígono de OpenStreetMap", "url": "https://www.openstreetmap.org/way/1"}})
    assert origen_lote(real)["etiqueta"] == "lote real (OpenStreetMap)" and origen_lote(real)["url"]
    assert origen_lote(dataclasses.replace(real, ficticio=True))["etiqueta"] == "lote ficticio"
    d = verificar(inferida, real, zona(), NV).a_dict()
    assert d["avisos_vit"] and d["origen_lote"]["tipo"] == "real_osm"


def test_marcas_en_la_galeria():
    """Cada VIT con dimensiones inferidas o sin altura lleva su marca en la galería, y cada lote su origen."""
    from nextbrick_cad.galeria import generar_demo
    from nextbrick_cad.verificar import avisos_vit, origen_lote
    d = cargar_datos(recargar=True)
    html = generar_demo(d)
    html = html if isinstance(html, str) else html[0] if isinstance(html, tuple) else str(html)
    for v in d.vits().values():
        for a in avisos_vit(v):
            assert a["texto"] in html
    for lo in d.lotes().values():
        assert origen_lote(lo)["etiqueta"] in html


def test_corte_no_dibuja_rasantes_fuera_del_panel():
    """Lotes esquina reales: la rasante que nace en el eje de una calle lateral queda recortada al panel."""
    import re

    from nextbrick_cad.svg import dibujar_svg
    d = cargar_datos(recargar=True)
    for vid in d.vits():
        for lid, lo in d.lotes().items():
            if len(lo.frentes_aristas) < 2:
                continue
            svg = dibujar_svg(evaluar(d, vid, lid))
            for panel in re.findall(r'<g id="corte-[^"]+" class="nb-corte">.*?</g>\n?(?=<g id="corte-|<g id="chequeos|$)', svg, re.S):
                x0, y0, w, h = map(float, re.search(r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"', panel).groups())
                for m in re.finditer(r'<g class="nb-rasante">.*?<line x1="([-\d.]+)" y1="([-\d.]+)" x2="([-\d.]+)" y2="([-\d.]+)"', panel):
                    x1, y1, x2, y2 = map(float, m.groups())
                    for x, y in ((x1, y1), (x2, y2)):
                        assert x0 - 1 <= x <= x0 + w + 1 and y0 - 1 <= y <= y0 + h + 1, (vid, lid)
