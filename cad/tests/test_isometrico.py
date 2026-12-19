"""Vista 3D (axonométrica): estructura del SVG, colores de falla/por confirmar y rótulos sin choques,
sobre los lotes de prueba y sobre TODAS las VIT × lotes reales (sin ids fijos: se agregan casos)."""

import dataclasses
import re
import xml.etree.ElementTree as ET
from itertools import combinations

import pytest
from apoyo import FIXTURES

from nextbrick_cad import estilo as E
from nextbrick_cad.datos import Datos
from nextbrick_cad.escena import construir
from nextbrick_cad.isometrico import dibujar_isometrico
from nextbrick_cad.motor import EvaluacionAmbos, evaluar, evaluar_objetos

NS = "{http://www.w3.org/2000/svg}"
REGIMENES = ("general", "art_6_2_9")
LOTES_PRUEBA = sorted(Datos(FIXTURES).lotes())


def _clases(raiz: ET.Element) -> set[str]:
    return {c for el in raiz.iter() for c in (el.get("class") or "").split()}


def _cajas(raiz: ET.Element) -> list[tuple[str, object]]:
    out = []
    for tx in raiz.iter(f"{NS}text"):
        s = "".join(tx.itertext())
        m = re.match(r"rotate\(([-\d.]+)", tx.get("transform") or "")
        fam = E.MONO if "JetBrains" in (tx.get("font-family") or "") else E.SANS
        out.append((s, E.caja_texto(float(tx.get("x")), float(tx.get("y")), s, float(tx.get("font-size")),
                                    tx.get("text-anchor", "start"), tx.get("font-weight", "normal"),
                                    float(m.group(1)) if m else 0.0, fam, margen=0)))
    return out


def _problemas(svg: str, ev) -> list[str]:
    """Invariantes de cualquier vista 3D; devuelve la lista de problemas (vacía si está bien)."""
    p = []
    raiz = ET.fromstring(svg)
    if raiz.get("width") or raiz.get("height"):
        p.append("el <svg> raíz lleva width/height")
    vb = [float(x) for x in (raiz.get("viewBox") or "").split()]
    if len(vb) != 4:
        p.append("sin viewBox")
        return p
    if "nb-isometrico" not in (raiz.get("class") or "").split():
        p.append("falta la clase nb-isometrico")
    if raiz.get("data-veredicto") != ev.veredicto or raiz.get("data-regimen") != ev.regimen:
        p.append("data-veredicto/data-regimen no calzan")
    area = vb[2] * vb[3]
    for r in raiz.iter(f"{NS}rect"):
        w, h = float(r.get("width", 0)), float(r.get("height", 0))
        if w * h > 0.25 * area and r.get("fill") not in (None, "none"):
            p.append("hay un rectángulo de fondo")
    clases = _clases(raiz)
    for c in ("nb-iso-vivienda", "nb-iso-techo", "nb-iso-lote", "nb-iso-calle", "nb-iso-norte"):
        if c not in clases:
            p.append(f"falta {c}")
    if ev.emplazamiento.area_edificable is not None and not ev.emplazamiento.area_edificable.is_empty \
            and "nb-iso-envolvente" not in clases:
        p.append("falta el volumen permitido")
    if not ({"nb-fachada-vano", "nb-fachada-ciega"} & clases):
        p.append("ninguna fachada marcada con o sin ventanas")
    if raiz.find(f"{NS}style") is None:
        p.append("falta <style>")
    for el in raiz.iter(f"{NS}g"):
        if "nb-iso-vivienda" in (el.get("class") or "") and el.find(f"{NS}title") is None:
            p.append("grupo de la vivienda sin <title>")
            break
    for (a, ca), (b, cb) in combinations(_cajas(raiz), 2):
        if ca.intersection(cb).area > 0.5:
            p.append(f"rótulos se pisan: «{a}» / «{b}»")
    for s, c in _cajas(raiz):
        x0, y0, x1, y1 = c.bounds
        if x0 < -0.5 or y0 < -0.5 or x1 > vb[2] + 0.5 or y1 > vb[3] + 0.5:
            p.append(f"rótulo fuera del lienzo: «{s}»")
    return p


def _hay_rojo(raiz: ET.Element) -> bool:
    return any("nb-iso-falla" in (g.get("class") or "") for g in raiz.iter(f"{NS}g")) and \
        any(el.get("fill") == E.ROJO for el in raiz.iter(f"{NS}path"))


# --------------------------------------------------------------------------- lotes de prueba


@pytest.mark.parametrize("regimen", REGIMENES)
@pytest.mark.parametrize("lote", LOTES_PRUEBA)
def test_invariantes_lotes_prueba(datos, lote, regimen):
    ev = evaluar(datos, "vit-prueba", lote, regimen=regimen)
    svg = dibujar_isometrico(ev)
    assert _problemas(svg, ev) == []


def test_estructura_basica(datos):
    ev = evaluar(datos, "vit-prueba", "prueba-01")
    svg = dibujar_isometrico(ev)
    raiz = ET.fromstring(svg)
    assert raiz.tag == f"{NS}svg"
    assert raiz.get("width") is None and raiz.get("height") is None
    clases = _clases(raiz)
    assert {"nb-iso-vivienda", "nb-iso-rasante", "nb-iso-envolvente", "nb-iso-tope"} <= clases
    assert {"nb-fachada-vano", "nb-fachada-ciega"} <= clases  # vit-prueba: 3 fachadas con vano y una ciega
    textos = {s for s, _ in _cajas(raiz)}
    assert "altura máxima 10,5 m" in textos
    assert "7,5 m de alto" in textos
    assert "calle" in textos
    assert "Cabe" in textos
    assert any("Norma general" in t for t in textos)
    assert {"N"} <= textos
    assert not _hay_rojo(raiz)


def test_determinista(datos):
    ev = evaluar(datos, "vit-prueba", "girado-01")
    assert dibujar_isometrico(ev) == dibujar_isometrico(evaluar(datos, "vit-prueba", "girado-01"))


def test_falla_en_rojo_prueba_02(datos):
    """prueba-02 no cumple distanciamientos: el volumen que invade va en rojo, sobre la vivienda."""
    ev = evaluar(datos, "vit-prueba", "prueba-02")
    assert ev.veredicto == "no_cabe"
    raiz = ET.fromstring(dibujar_isometrico(ev))
    assert _hay_rojo(raiz)
    marcas = raiz.find(f".//{NS}g[@id='iso-marcas']")
    assert marcas is not None and any("nb-iso-falla" in (g.get("class") or "") for g in marcas.iter(f"{NS}g"))
    assert "no cumple" in {s for s, _ in _cajas(raiz)}  # en la leyenda


def test_sobre_altura_en_rojo(datos):
    """Con una altura máxima menor que la VIT, la losa que sobra va en rojo y se rotula cuánto sobra."""
    vit, lote = datos.vit("vit-prueba"), datos.lote("prueba-01")
    zona = dataclasses.replace(datos.zona_de_lote(lote), altura_max_m=6.0)
    ev = evaluar_objetos(datos, vit, lote, zona)
    assert ev.verificacion.chequeo("altura_maxima").estado == "no_cumple"
    svg = dibujar_isometrico(ev)
    raiz = ET.fromstring(svg)
    assert _problemas(svg, ev) == []
    assert any("nb-iso-sobre-altura" in (g.get("class") or "") for g in raiz.iter(f"{NS}g"))
    textos = {s for s, _ in _cajas(raiz)}
    assert "altura máxima 6 m" in textos
    assert "sobran 1,5 m de alto" in textos


def test_sin_limite_de_altura(datos):
    """Si el plan no informa altura máxima, el volumen se dibuja más alto que la vivienda y se dice que no hay límite."""
    vit, lote = datos.vit("vit-prueba"), datos.lote("prueba-01")
    zona = dataclasses.replace(datos.zona_de_lote(lote), altura_max_m=None, altura_max_pisos=None)
    ev = evaluar_objetos(datos, vit, lote, zona)
    svg = dibujar_isometrico(ev)
    assert _problemas(svg, ev) == []
    assert "sin límite de altura informado" in {s for s, _ in _cajas(ET.fromstring(svg))}


def test_sin_zona(datos):
    vit, lote = datos.vit("vit-prueba"), datos.lote("prueba-01")
    ev = evaluar_objetos(datos, vit, lote, None)
    svg = dibujar_isometrico(ev)
    assert _problemas(svg, ev) == []
    assert "altura máxima sin dato (no se conoce la zona)" in {s for s, _ in _cajas(ET.fromstring(svg))}


def test_altura_maxima_en_pisos(datos):
    """Un plan que limita en pisos (2) contra una VIT de 3: el tercer piso va en rojo."""
    vit, lote = datos.vit("vit-prueba"), datos.lote("prueba-01")
    zona = dataclasses.replace(datos.zona_de_lote(lote), altura_max_m=None, altura_max_pisos=2)
    ev = evaluar_objetos(datos, vit, lote, zona)
    assert ev.verificacion.chequeo("altura_maxima").estado == "no_cumple"
    svg = dibujar_isometrico(ev)
    raiz = ET.fromstring(svg)
    assert _problemas(svg, ev) == []
    assert "altura máxima 2 pisos (≈ 5 m)" in {s for s, _ in _cajas(raiz)}
    assert any("nb-iso-sobre-altura" in (g.get("class") or "") for g in raiz.iter(f"{NS}g"))


def test_rasante_que_no_cumple_va_en_rojo(datos):
    """Una rasante muy tendida (30°) corta la vivienda: la cuña sobre el plano va en rojo."""
    vit, lote = datos.vit("vit-prueba"), datos.lote("prueba-01")
    zona = datos.zona_de_lote(lote)
    nv = datos.normativa()
    ev = evaluar_objetos(datos, vit, lote, zona)
    reqs = [dataclasses.replace(r, rasante_grados=30.0) if not r.es_frente else r for r in ev.emplazamiento.requisitos]
    emp = dataclasses.replace(ev.emplazamiento, requisitos=reqs)
    ev2 = evaluar_objetos(datos, vit, lote, zona, emplazamiento=emp)
    assert nv is not None
    if ev2.verificacion.chequeo("rasante").estado != "no_cumple":
        pytest.skip("la verificación no recalcula la rasante con requisitos editados")
    raiz = ET.fromstring(dibujar_isometrico(ev2))
    assert any("nb-iso-sobre-rasante" in (g.get("class") or "") for g in raiz.iter(f"{NS}g"))


def test_art_629_angosto(datos):
    """angosto-629 bajo el art. 6.2.9: muro adosado resaltado; las rasantes rigen (no van en ámbar)."""
    ev = evaluar(datos, "vit-prueba", "angosto-629", regimen="art_6_2_9")
    assert ev.emplazamiento.adosamientos()
    svg = dibujar_isometrico(ev)
    assert _problemas(svg, ev) == []
    raiz = ET.fromstring(svg)
    assert raiz.get("data-regimen") == "art_6_2_9"
    ados = [g for g in raiz.iter(f"{NS}g") if "nb-adosamiento" in (g.get("class") or "")]
    assert ados and all(g.find(f"{NS}title") is not None for g in ados)
    ras = [g for g in raiz.iter(f"{NS}g") if "nb-iso-rasante" in (g.get("class") or "")]
    assert ras and not any("nb-por-confirmar" in g.get("class") for g in ras)
    assert all(g.get("data-lado") != "izquierdo" for g in ras if g.get("data-lado"))  # el lado adosado no tiene rasante
    assert not _hay_rojo(raiz)
    textos = {s for s, _ in _cajas(raiz)}
    assert "muro adosado" in textos
    assert "rasante 70°" in textos and "rasante 70° (por confirmar)" not in textos
    assert "tope art. 6.2.9: 3 pisos (9 m)" in textos
    assert any("6.2.9" in t and "Densificación" in t for t in textos)
    # con la normativa a mano, el mismo tope
    con_nv = dibujar_isometrico(ev, normativa=datos.normativa())
    assert "tope art. 6.2.9: 3 pisos (9 m)" in {s for s, _ in _cajas(ET.fromstring(con_nv))}


def test_angosto_general_sin_adosamiento(datos):
    ev = evaluar(datos, "vit-prueba", "angosto-629", regimen="general")
    raiz = ET.fromstring(dibujar_isometrico(ev))
    assert not any("nb-adosamiento" in (g.get("class") or "") for g in raiz.iter(f"{NS}g"))
    assert not any("nb-por-confirmar" in (g.get("class") or "") for g in raiz.iter(f"{NS}g"))


def test_ambos_es_error(datos):
    ev = evaluar(datos, "vit-prueba", "prueba-01", regimen="ambos")
    assert isinstance(ev, EvaluacionAmbos)
    with pytest.raises(TypeError):
        dibujar_isometrico(ev)


def test_desde_escena(datos):
    """También dibuja desde una Escena ya construida (sin la VIT: fachadas sin dato de ventanas)."""
    for lote, regimen in (("prueba-02", "general"), ("angosto-629", "art_6_2_9")):
        ev = evaluar(datos, "vit-prueba", lote, regimen=regimen)
        svg = dibujar_isometrico(construir(ev))
        assert _problemas(svg, ev) == []


# --------------------------------------------------------------------------- casos reales


def test_todos_los_casos_reales(reales):
    """Cada VIT real × cada lote real × ambos regímenes: el SVG es válido, sin choques de rótulos, y lo que
    no cumple (altura o rasante) aparece en rojo."""
    vits, lotes = sorted(reales.vits()), sorted(reales.lotes())
    assert vits and lotes
    problemas, regimenes = [], set()
    for vid in vits:
        for lid in lotes:
            for reg in REGIMENES:
                ev = evaluar(reales, vid, lid, regimen=reg)
                svg = dibujar_isometrico(ev)
                regimenes.add(ev.regimen)
                problemas += [f"{vid} × {lid} ({reg}): {p}" for p in _problemas(svg, ev)]
                raiz = ET.fromstring(svg)
                fallas = {c.id for c in ev.verificacion.chequeos if c.estado == "no_cumple"}
                geom = {c.id for c in ev.verificacion.chequeos if c.estado == "no_cumple" and c.geometria_falla is not None}
                if (geom | ({"altura_maxima"} & fallas)) and reg == "general" and not _hay_rojo(raiz):
                    problemas.append(f"{vid} × {lid} ({reg}): no cumple {sorted(fallas)} pero no hay rojo")
                if reg == "art_6_2_9" and ev.emplazamiento.adosamientos() and \
                        not any("nb-adosamiento" in (g.get("class") or "") for g in raiz.iter(f"{NS}g")):
                    problemas.append(f"{vid} × {lid} ({reg}): adosado sin muro resaltado")
    assert regimenes == set(REGIMENES)
    assert problemas == []
