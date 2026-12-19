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
    # cada capa con significado tiene su color (NB-NOTA y NB-DETALLE son textos: blanco y gris)
    significado = [n for n in CAPAS if n not in ("NB-NOTA", "NB-DETALLE")]
    assert len({doc.layers.get(n).color for n in significado}) == len(significado)
    assert doc.layers.get("NB-DETALLE").is_off() and doc.layers.get("NB-LOTE").is_on()
    assert doc.layers.get("NB-LOTE").dxf.lineweight > doc.layers.get("NB-COTA").dxf.lineweight
    msp = doc.modelspace()
    cotas = msp.query('DIMENSION[layer=="NB-COTA"]')
    assert len(cotas) >= 8  # 4 lados + 4 retiros (+ alturas en los cortes)
    assert len(msp.query('MTEXT[layer=="NB-DETALLE"]')) == 1
    assert len(msp.query('TEXT[layer=="NB-NOTA"]')) >= 1  # cuadro de rótulos y rótulos de la planta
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


def test_detalle_trae_veredicto_y_chequeos(evals):
    """El detalle (capa NB-DETALLE, apagada) trae todo: veredicto, régimen y cada chequeo con su estado."""
    ev = evals["prueba-02"]
    mt = exportar_dxf(ev).modelspace().query('MTEXT[layer=="NB-DETALLE"]').first
    texto = mt.plain_text()
    assert "No cabe" in texto
    assert "Régimen" in texto
    for c in ev.verificacion.chequeos:
        assert c.titulo in texto
    assert "[no cumple]" in texto


def _textos(doc, capa: str) -> list[str]:
    msp = doc.modelspace()
    return [e.dxf.text for e in msp.query(f'TEXT[layer=="{capa}"]')] + \
        [e.plain_text() for e in msp.query(f'MTEXT[layer=="{capa}"]')]


def test_cuadro_de_rotulos_dice_veredicto_y_solo_lo_que_falla(evals):
    """El cuadro de rótulos: veredicto grande, una línea por lo que no cumple y cuántos cumplen."""
    ev = evals["prueba-02"]
    textos = _textos(exportar_dxf(ev), "NB-NOTA")
    assert "NO CABE" in textos
    malos = [c for c in ev.verificacion.chequeos if c.estado == "no_cumple"]
    buenos = [c for c in ev.verificacion.chequeos if c.estado == "cumple"]
    assert malos and buenos
    unidos = "\n".join(textos)
    assert f"{len(buenos)} chequeos cumplen" in unidos
    # un renglón por lo que no cumple (marca, qué es, lo medido y lo exigido); lo que cumple va al detalle
    renglones = [t[2:] for t in textos if t[:2] in ("× ", "! ", "+ ", "? ")]
    assert len(renglones) == len(malos)
    for c, r in zip(malos, renglones):
        assert r.startswith(c.titulo.split(" (")[0]) and ("mín." in r or "máx." in r)
    assert "PLANTA DE EMPLAZAMIENTO" in textos and "CORTE A-A" in textos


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


# --------------------------------------------------------------------------- (f) huella redibujada: asociar la VIT por forma (auditoría A3)


def _rect(w, h):
    return [(0.0, 0.0), (w, 0.0), (w, h), (0.0, h)]


def _vanos_por_lado(ev) -> dict[str, bool | None]:
    out: dict[str, bool | None] = {}
    for r in ev.emplazamiento.requisitos:
        if not r.es_frente:
            out[r.lado] = r.con_vano
    return out


def _redibujar(doc, puntos):
    """Borra la polilínea de la huella y dibuja otra nueva (como RECTANG/PLINE: sin la marca del motor)."""
    msp = doc.modelspace()
    for e in _polilineas(doc, "NB-HUELLA"):
        msp.delete_entity(e)
    msp.add_lwpolyline(puntos, format="xy", close=True, dxfattribs={"layer": "NB-HUELLA"})


def _caso_auditoria(reales):
    """Lote de 13 × 13,17 m con los datos y la zona de el-quisco-01, art. 6.2.9, VIT en (2,71; 2): el fondo
    queda a 2,0 m y la fachada trasera tiene ventanas (se exigen 2,5 m)."""
    from dataclasses import replace

    from apoyo import VIT_REAL

    from nextbrick_cad.emplazar import Posicion
    from nextbrick_cad.motor import evaluar_objetos

    if "el-quisco-01" not in reales.lotes() or VIT_REAL not in reales.vits():
        pytest.skip("faltan el lote el-quisco-01 o la VIT real")
    base = reales.lote("el-quisco-01")
    lote = replace(base, poligono=_rect(13.0, 13.17), frente_arista=0)
    return evaluar_objetos(reales, reales.vit(VIT_REAL), lote, reales.zona_de_lote(base), regimen="art_6_2_9",
                           posicion=Posicion(2.71, 2.0, 0.0))


@pytest.mark.parametrize("inicio", [1, 2, 3])
def test_auditoria_a3_huella_redibujada_desde_otra_esquina(reales, inicio):
    """Antes: redibujar el rectángulo desde el vértice 1 pasaba ventanas a otras fachadas y el veredicto
    cambiaba de «no cabe» a «cabe sujeto a confirmación»; además avisaba que la huella «no tiene las
    medidas de la VIT», lo que era falso."""
    ev = _caso_auditoria(reales)
    doc = exportar_dxf(ev)
    pts = list(ev.emplazamiento.huella.exterior.coords)[:-1]
    _redibujar(doc, pts[inicio:] + pts[:inicio])
    ev2 = verificar_dxf(reales, _bytes(doc))
    assert ev2.veredicto == ev.veredicto
    assert _estados(ev2) == _estados(ev)
    assert ev2.verificacion.chequeo("distanciamientos").estado == ev.verificacion.chequeo("distanciamientos").estado
    # la fachada trasera sigue con ventanas; ningún lado queda menos exigente que en la verificación directa
    v1, v2 = _vanos_por_lado(ev), _vanos_por_lado(ev2)
    assert v2["fondo"] == v1["fondo"]
    for lado, vano in v1.items():
        if vano is not False:
            assert v2[lado] is not False, (lado, v1, v2)
    obs = " ".join(ev2.emplazamiento.observaciones)
    assert "no tiene las medidas de la VIT" not in obs
    # la ubicación informada sigue la correspondencia: el (0,0) de la VIT en (2,71; 2) sin giro
    assert ev2.emplazamiento.origen == pytest.approx((2.71, 2.0), abs=1e-6)
    assert abs(((ev2.emplazamiento.rotacion_grados + 180) % 360) - 180) < 1e-6


@pytest.mark.parametrize("inicio", [1, 2, 3])
def test_auditoria_a3_misma_regla_con_datos_de_prueba(datos, inicio):
    """Mismo mecanismo con datos de prueba: lote 12 × 13,4, art. 6.2.9, la fachada trasera con ventanas
    decide (fondo a 2,0 m; con ventanas se exigen 2,5 m, sin ventanas 1,4 m)."""
    from dataclasses import replace

    from nextbrick_cad.emplazar import Posicion
    from nextbrick_cad.motor import evaluar_objetos

    base = datos.lote("prueba-01")
    lote = replace(base, poligono=_rect(13.0, 14.0), frente_arista=0)
    vit = datos.vit(VIT)
    ev = evaluar_objetos(datos, vit, lote, datos.zona_de_lote(base), regimen="art_6_2_9", posicion=Posicion(2.5, 2.0, 0.0))
    assert ev.verificacion.chequeo("distanciamientos").estado == "no_cumple"  # fondo 2 m < 2,5 m
    doc = exportar_dxf(ev)
    pts = list(ev.emplazamiento.huella.exterior.coords)[:-1]
    _redibujar(doc, pts[inicio:] + pts[:inicio])  # con inicio = 3, antes la fachada trasera quedaba «sin ventanas»
    ev2 = verificar_dxf(datos, _bytes(doc))
    assert ev2.veredicto == ev.veredicto and _estados(ev2) == _estados(ev)
    assert _vanos_por_lado(ev2)["fondo"] is True


def test_polilinea_invertida_no_es_espejo(datos, evals):
    """Invertir el sentido de la polilínea (PEDIT/REVERSE) no cambia la forma: mismo veredicto, mismas
    ventanas por lado, sin aviso de espejo."""
    for lote_id in ("prueba-01", "girado-01"):
        ev = evals[lote_id]
        doc = exportar_dxf(ev)
        pl = _polilineas(doc, "NB-HUELLA")[0]
        pl.set_points(list(reversed(pl.get_points("xy"))), format="xy")
        ev2 = verificar_dxf(datos, _bytes(doc))
        assert ev2.veredicto == ev.veredicto and _estados(ev2) == _estados(ev)
        assert _vanos_por_lado(ev2) == _vanos_por_lado(ev)
        obs = " ".join(ev2.emplazamiento.observaciones)
        assert "reflejo (espejo)" not in obs and "no tiene las medidas" not in obs and "simétrica" not in obs
        assert ev2.emplazamiento.origen == pytest.approx(ev.emplazamiento.origen, abs=1e-6)


def test_polilinea_invertida_en_629_conserva_muro_adosado(datos):
    """En el lote angosto (art. 6.2.9) la casa cabe solo adosando el muro sin ventanas: invertir la
    polilínea en CAD no puede cambiar eso."""
    ev = evaluar(datos, VIT, "angosto-629", regimen="art_6_2_9")
    doc = exportar_dxf(ev)
    pl = _polilineas(doc, "NB-HUELLA")[0]
    pl.set_points(list(reversed(pl.get_points("xy"))), format="xy")
    ev2 = verificar_dxf(datos, _bytes(doc))
    assert ev2.veredicto == ev.veredicto and _estados(ev2) == _estados(ev)
    assert _vanos_por_lado(ev2) == _vanos_por_lado(ev)


# asociación por forma, sin pasar por DXF: una L (sin simetrías) con ventanas en una sola fachada
L_VIT = [(0.0, 0.0), (10.0, 0.0), (10.0, 4.0), (4.0, 4.0), (4.0, 8.0), (0.0, 8.0)]
L_VANOS = [True, False, False, False, False, False]


def _mover(pts, giro, dx, dy):
    import math

    c, s = math.cos(math.radians(giro)), math.sin(math.radians(giro))
    return [(c * x - s * y + dx, s * x + c * y + dy) for x, y in pts]


@pytest.mark.parametrize("inicio", range(6))
@pytest.mark.parametrize("giro", [0, 30, 90, 217])
def test_asociar_fachadas_forma_sin_simetria(inicio, giro):
    from nextbrick_cad.dxf import asociar_fachadas

    dib = _mover(L_VIT, giro, 5.0, -3.0)
    dib = dib[inicio:] + dib[:inicio]
    a = asociar_fachadas(L_VIT, L_VANOS, dib)
    assert a["calzan"] == 1 and not a["reflejo"] and a["avisos"] in ([], [a["avisos"][0]])
    # la huella devuelta empieza en el vértice 0 de la VIT y las ventanas quedan en la arista 0
    assert a["huella"][0] == pytest.approx(_mover(L_VIT, giro, 5.0, -3.0)[0])
    assert a["con_vano"] == L_VANOS
    assert not any("medidas" in x or "reflejo" in x for x in a["avisos"])


def test_asociar_fachadas_espejo_avisa():
    """La L reflejada (x → −x) no calza girando: solo como espejo, y se avisa."""
    from nextbrick_cad.dxf import asociar_fachadas

    espejo = [(-x, y) for x, y in L_VIT][::-1]  # reflejada y vuelta a antihoraria
    a = asociar_fachadas(L_VIT, L_VANOS, _mover(espejo, 45, 2.0, 2.0))
    assert a["reflejo"] and any("reflejo" in x for x in a["avisos"])
    assert not any("no tiene las medidas" in x for x in a["avisos"])
    # la fachada con ventanas (la arista larga de abajo, 10 m) sigue siendo la de 10 m en el dibujo
    h, cv = a["huella"], a["con_vano"]
    import math

    largos = [math.dist(h[i], h[(i + 1) % 6]) for i in range(6)]
    assert [largos[i] for i in range(6) if cv[i]] == [pytest.approx(10.0)]


def test_asociar_fachadas_otra_forma_avisa_la_diferencia_real():
    from nextbrick_cad.dxf import asociar_fachadas

    a = asociar_fachadas(_rect(8, 10), [True, True, True, False], _rect(8, 10.3))
    (aviso,) = [x for x in a["avisos"] if "no tiene las medidas" in x]
    assert "0,3" in aviso  # la diferencia real de la mejor correspondencia, no la de un vértice mal emparejado


def test_rectangulo_simetrico_redibujado_es_prudente():
    """Un rectángulo redibujado calza de dos maneras (girado 180°): una fachada tiene ventanas si en alguna
    de las dos las tiene."""
    from nextbrick_cad.dxf import asociar_fachadas

    a = asociar_fachadas(_rect(8, 10), [True, True, True, False], _rect(8, 10))
    assert a["calzan"] == 2 and a["con_vano"] == [True, True, True, True]
    assert any("simétrica" in x for x in a["avisos"])
    # con la marca del motor (orden de vértices conservado), se respeta el orden
    b = asociar_fachadas(_rect(8, 10), [True, True, True, False], _rect(8, 10), inicio_dibujo=0)
    assert b["con_vano"] == [True, True, True, False] and b["avisos"] == []
