"""DXF: capas y entidades, ida y vuelta en memoria, re-verificación y lo que hace la arquitecta en CAD."""

from __future__ import annotations

import io
from pathlib import Path

import ezdxf
import pytest

from nextbrick_cad.datos import Datos
from nextbrick_cad.dxf import CAPAS, dxf_bytes, exportar_dxf, guardar_dxf, leer_dxf, verificar_dxf
from nextbrick_cad.motor import evaluar

VIT = "vit-prueba"
LOTES = ["prueba-01", "prueba-02", "girado-01", "norte-01"]


@pytest.fixture(scope="module")
def datos() -> Datos:
    return Datos(Path(__file__).parent / "fixtures" / "data")


@pytest.fixture(scope="module")
def evals(datos):
    return {lote: evaluar(datos, VIT, lote) for lote in LOTES}


def _bytes(doc) -> bytes:
    s = io.StringIO()
    doc.write(s)
    return s.getvalue().encode("utf-8")


def _estados(ev) -> list[tuple[str, str]]:
    return [(c.id, c.estado) for c in ev.verificacion.chequeos]


def _cerca(a, b, tol=1e-6) -> bool:
    return len(a) == len(b) and all(abs(p[0] - q[0]) <= tol and abs(p[1] - q[1]) <= tol for p, q in zip(a, b))


def _polilineas(doc, capa: str):
    return list(doc.modelspace().query(f'LWPOLYLINE[layer=="{capa}"]'))


# --------------------------------------------------------------------------- (a) capas y entidades


def test_capas_entidades_y_unidades(evals):
    doc = exportar_dxf(evals["prueba-02"])  # no cabe: trae fallas
    assert doc.dxfversion == "AC1024"  # R2010
    assert doc.header["$INSUNITS"] == 6
    assert doc.header["$MEASUREMENT"] == 1
    nombres = {capa.dxf.name for capa in doc.layers}
    assert set(CAPAS) <= nombres
    assert len({doc.layers.get(n).color for n in CAPAS}) == len(CAPAS)  # colores distintos
    msp = doc.modelspace()
    cotas = msp.query('DIMENSION[layer=="NB-COTA"]')
    assert len(cotas) >= 8  # 4 lados + 4 retiros (+ alturas en los cortes)
    assert len(msp.query('MTEXT[layer=="NB-NOTA"]')) >= 1
    assert len(msp.query('HATCH[layer=="NB-FALLA"]')) >= 1
    assert len(msp.query('HATCH[layer=="NB-ANTEJARDIN"]')) >= 1
    # en NB-LOTE y NB-HUELLA hay UNA polilínea cerrada cada una (los cortes no ensucian esas capas)
    for capa in ("NB-LOTE", "NB-HUELLA"):
        pls = _polilineas(doc, capa)
        assert len(pls) == 1 and pls[0].closed
    cv = doc.header.custom_vars
    assert cv.get("NB_VIT") == VIT and cv.get("NB_LOTE") == "prueba-02"
    assert cv.get("NB_FRENTE_ARISTA") == "0" and cv.get("NB_REGIMEN") == "general"
    assert float(cv.get("NB_ANCHO_CALLE")) == 10.0
    assert not doc.audit().has_errors


def test_notas_traen_veredicto_y_chequeos(evals):
    ev = evals["prueba-02"]
    mt = exportar_dxf(ev).modelspace().query('MTEXT[layer=="NB-NOTA"]').first
    texto = mt.plain_text()
    assert "No cabe" in texto
    assert "Régimen" in texto
    for c in ev.verificacion.chequeos:
        assert c.titulo in texto
    assert "[no cumple]" in texto


# --------------------------------------------------------------------------- (b) ida y vuelta


@pytest.mark.parametrize("lote_id", LOTES)
def test_ida_y_vuelta_en_memoria(evals, lote_id):
    ev = evals[lote_id]
    leido = leer_dxf(dxf_bytes(ev))
    assert _cerca(leido["lote_poligono"], ev.verificacion.lote.poligono)
    assert _cerca(leido["huella"], list(ev.emplazamiento.huella.exterior.coords)[:-1])
    assert leido["frente_arista"] == ev.verificacion.lote.frente_arista
    assert (leido["vit"], leido["lote"], leido["regimen"]) == (VIT, lote_id, "general")
    assert leido["ancho_calle_m"] == ev.verificacion.lote.ancho_calle_m
    assert leido["avisos"] == []


# --------------------------------------------------------------------------- (c) re-verificar


@pytest.mark.parametrize("lote_id", LOTES)
def test_verificar_dxf_da_lo_mismo(datos, evals, lote_id):
    ev = evals[lote_id]
    ev2 = verificar_dxf(datos, dxf_bytes(ev))
    assert ev2.veredicto == ev.veredicto
    assert _estados(ev2) == _estados(ev)
    assert ev2.emplazamiento.modo == "dxf"
    assert ev2.emplazamiento.retiros_m() == pytest.approx(ev.emplazamiento.retiros_m())


# --------------------------------------------------------------------------- (d) la arquitecta la movió


def test_huella_movida_en_cad(datos, evals):
    ev = evals["prueba-01"]
    doc = exportar_dxf(ev)
    _polilineas(doc, "NB-HUELLA")[0].translate(2.0, 0, 0)
    ev2 = verificar_dxf(datos, _bytes(doc))
    r0, r1 = ev.emplazamiento.retiros_m(), ev2.emplazamiento.retiros_m()
    assert r1["izquierda"] == pytest.approx(r0["izquierda"] + 2.0)
    assert r1["derecha"] == pytest.approx(r0["derecha"] - 2.0)
    assert r1["frente"] == pytest.approx(r0["frente"]) and r1["fondo"] == pytest.approx(r0["fondo"])
    assert ev2.emplazamiento.modo == "dxf"


def test_huella_movida_demasiado_no_cumple(datos, evals):
    ev = evals["prueba-01"]
    doc = exportar_dxf(ev)
    _polilineas(doc, "NB-HUELLA")[0].translate(5.0, 0, 0)  # queda a 1 m del deslinde derecho
    ev2 = verificar_dxf(datos, _bytes(doc))
    assert ev2.verificacion.chequeo("distanciamientos").estado == "no_cumple"
    assert ev2.veredicto == "no_cabe"


# --------------------------------------------------------------------------- (e) reflejado en CAD


@pytest.mark.parametrize("lote_id", ["prueba-01", "norte-01"])
def test_lote_reflejado_se_normaliza(datos, evals, lote_id):
    """Espejo x → 20 − x de lote y huella (ambos quedan horarios): se invierten y se verifica igual."""
    ev = evals[lote_id]
    doc = exportar_dxf(ev)
    for capa in ("NB-LOTE", "NB-HUELLA"):
        pl = _polilineas(doc, capa)[0]
        pl.set_points([(20.0 - x, y) for x, y in pl.get_points("xy")], format="xy")
    leido = leer_dxf(_bytes(doc))
    assert leido["lote_invertido"] and leido["huella_invertida"]
    assert any("sentido horario" in a for a in leido["avisos"])
    pts = leido["lote_poligono"]
    area = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1])) / 2
    assert area > 0
    # la arista de frente sigue siendo la misma línea del mundo (el lote es simétrico)
    lote = ev.verificacion.lote
    f = lote.frente_arista
    orig = {tuple(lote.poligono[f]), tuple(lote.poligono[(f + 1) % len(lote.poligono)])}
    i = leido["frente_arista"]
    nuevo = {tuple(pts[i]), tuple(pts[(i + 1) % len(pts)])}
    assert {(round(x, 6), round(y, 6)) for x, y in nuevo} == {(round(x, 6), round(y, 6)) for x, y in orig}
    ev2 = verificar_dxf(datos, _bytes(doc))
    assert ev2.veredicto == ev.veredicto
    assert _estados(ev2) == _estados(ev)


# --------------------------------------------------------------------------- régimen


def test_regimen_art_6_2_9_viaja_en_el_dxf(datos):
    ev = evaluar(datos, VIT, "prueba-02", regimen="art_6_2_9")
    b = dxf_bytes(ev)
    assert leer_dxf(b)["regimen"] == "art_6_2_9"
    ev2 = verificar_dxf(datos, b)
    assert ev2.regimen == "art_6_2_9"
    assert ev2.veredicto == ev.veredicto and _estados(ev2) == _estados(ev)
    assert verificar_dxf(datos, b, regimen="general").regimen == "general"  # el argumento manda
    with pytest.raises(ValueError):
        exportar_dxf(evaluar(datos, VIT, "prueba-02", regimen="ambos"))


# --------------------------------------------------------------------------- sin metadatos


def test_sin_metadatos_frente_desde_antejardin(datos, evals):
    ev = evals["norte-01"]
    doc = exportar_dxf(ev)
    doc.header.custom_vars.clear()
    b = _bytes(doc)
    leido = leer_dxf(b)
    assert leido["frente_arista"] == 2
    assert leido["vit"] is None and leido["lote"] is None
    with pytest.raises(ValueError, match="VIT"):
        verificar_dxf(datos, b)
    ev2 = verificar_dxf(datos, b, vit_id=VIT, lote_id="norte-01")
    assert ev2.veredicto == ev.veredicto
    assert _estados(ev2) == _estados(ev)


def test_falta_la_huella(evals):
    doc = exportar_dxf(evals["prueba-01"])
    for e in _polilineas(doc, "NB-HUELLA"):
        doc.modelspace().delete_entity(e)
    with pytest.raises(ValueError, match="NB-HUELLA"):
        leer_dxf(_bytes(doc))


# --------------------------------------------------------------------------- (f) archivo


def test_guardar_dxf_escribe_un_archivo_legible(evals, tmp_path):
    ev = evals["girado-01"]
    ruta = guardar_dxf(ev, tmp_path / "salida" / "girado.dxf")
    assert ruta.exists() and ruta.stat().st_size > 0
    doc = ezdxf.readfile(ruta)
    assert doc.header["$INSUNITS"] == 6
    for fuente in (ruta, str(ruta)):
        leido = leer_dxf(fuente)
        assert _cerca(leido["lote_poligono"], ev.verificacion.lote.poligono)
        assert leido["frente_arista"] == 0
