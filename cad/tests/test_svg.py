"""SVG: XML válido, escalable (solo viewBox), lienzo transparente, norte arriba y calle abajo."""

import re
import xml.etree.ElementTree as ET

import pytest

from nextbrick_cad.motor import evaluar
from nextbrick_cad.svg import dibujar_svg, guardar_svg

NS = {"s": "http://www.w3.org/2000/svg"}


def _raiz(svg: str) -> ET.Element:
    return ET.fromstring(svg)


def _puntos(d: str) -> list[tuple[float, float]]:
    return [(float(x), float(y)) for x, y in re.findall(r"(-?[\d.]+),(-?[\d.]+)", d)]


def _caja(el: ET.Element) -> tuple[float, float, float, float]:
    pts = [p for path in el.iter("{http://www.w3.org/2000/svg}path") for p in _puntos(path.get("d", ""))]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def _grupo(raiz: ET.Element, id: str) -> ET.Element:
    el = raiz.find(f".//s:g[@id='{id}']", NS)
    assert el is not None, id
    return el


@pytest.mark.parametrize("lote", ["prueba-01", "prueba-02", "girado-01", "norte-01", "fria-01", "sindato-01", "angosto-629"])
@pytest.mark.parametrize("regimen", ["general", "art_6_2_9"])
def test_xml_valido_y_escalable(datos, lote, regimen):
    svg = dibujar_svg(evaluar(datos, "vit-prueba", lote, regimen=regimen))
    raiz = _raiz(svg)
    assert raiz.tag == "{http://www.w3.org/2000/svg}svg"
    assert re.fullmatch(r"0 0 \d+ \d+", raiz.get("viewBox"))
    assert raiz.get("width") is None and raiz.get("height") is None
    w, h = map(float, raiz.get("viewBox").split()[2:])
    # sin fondo de página: ningún rectángulo relleno del tamaño del lienzo
    for r in raiz.iter("{http://www.w3.org/2000/svg}rect"):
        grande = float(r.get("width", 0)) >= w * 0.9 and float(r.get("height", 0)) >= h * 0.5
        assert not (grande and r.get("fill") not in (None, "none")), "fondo de página"
    assert raiz.get("data-regimen") == regimen
    assert _grupo(raiz, "regimen") is not None


def test_norte_arriba_y_calle_abajo(datos):
    raiz = _raiz(dibujar_svg(evaluar(datos, "vit-prueba", "prueba-01")))
    flecha = _puntos(_grupo(raiz, "norte").find("s:path", NS).get("d"))
    punta, base = flecha[0], flecha[1]
    assert punta[1] < base[1]  # la punta de la flecha está más arriba (y del SVG crece hacia abajo)
    calle, lote = _caja(_grupo(raiz, "calle")), _caja(_grupo(raiz, "lote"))
    assert calle[1] >= lote[3] - 1  # la calle (al sur del lote) queda abajo en la planta


def test_calle_al_norte_queda_arriba(datos):
    raiz = _raiz(dibujar_svg(evaluar(datos, "vit-prueba", "norte-01")))
    calle, lote = _caja(_grupo(raiz, "calle")), _caja(_grupo(raiz, "lote"))
    assert calle[3] <= lote[1] + 1  # la planta no se gira: norte siempre arriba


def test_rotulos_para_quien_no_usa_cad(datos):
    svg = dibujar_svg(evaluar(datos, "vit-prueba", "prueba-02"))
    assert "antejardín: aquí no se construye" in svg
    assert "distancia a los vecinos" in svg and "calle" in svg
    raiz = _raiz(svg)
    huella = _grupo(raiz, "huella")
    assert "nb-no-ok" in huella.get("class") and "#C4502F" in ET.tostring(huella, encoding="unicode")  # terracota
    assert raiz.find(".//s:g[@class='nb-falla']", NS) is not None
    assert raiz.find(".//s:g[@id='chequeo-distanciamientos']", NS).get("data-estado") == "no_cumple"
    assert raiz.find(".//s:g[@id='corte-longitudinal']", NS) is not None


def test_vivienda_que_cabe_en_azul(datos):
    raiz = _raiz(dibujar_svg(evaluar(datos, "vit-prueba", "prueba-01")))
    assert "#2F6FDE" in ET.tostring(_grupo(raiz, "huella"), encoding="unicode")


def test_629_dibuja_muro_adosado_y_condiciones(datos):
    raiz = _raiz(dibujar_svg(evaluar(datos, "vit-prueba", "angosto-629", regimen="art_6_2_9")))
    assert raiz.find(".//s:g[@class='nb-adosamiento']", NS) is not None
    assert raiz.find(".//s:g[@id='chequeo-condicion-beneficiarios']", NS).get("data-estado") == "por_confirmar"
    assert raiz.find(".//s:g[@class='nb-por-confirmar']", NS) is None  # la rasante rige: ya no va «por confirmar»
    assert raiz.get("data-veredicto") == "cabe_sujeto_a_confirmacion"


def test_ambos_se_dibuja_por_regimen(datos):
    ev = evaluar(datos, "vit-prueba", "prueba-01", regimen="ambos")
    with pytest.raises(TypeError):
        dibujar_svg(ev)
    assert dibujar_svg(ev.general) != dibujar_svg(ev.art_6_2_9)


def test_guardar(datos, tmp_path):
    ruta = guardar_svg(evaluar(datos, "vit-prueba", "prueba-01"), tmp_path / "x" / "plano.svg")
    _raiz(ruta.read_text(encoding="utf-8"))


def test_lotes_reales(reales):
    from apoyo import VIT_REAL

    for lid in reales.lotes():
        ev = evaluar(reales, VIT_REAL, lid, regimen="ambos")
        _raiz(dibujar_svg(ev.general))
        _raiz(dibujar_svg(ev.art_6_2_9))


# ---------------------------------------------------------------- rótulos sin montarse y colores para fondo claro u oscuro


def _todas_las_combinaciones(d):
    for vid in sorted(d.vits()):
        for lid in sorted(d.lotes()):
            yield vid, lid


@pytest.mark.parametrize("regimen", ["general", "art_6_2_9"])
def test_rotulos_de_la_planta_no_se_montan_fixtures(datos, regimen):
    from apoyo import choques_texto

    for vid, lid in _todas_las_combinaciones(datos):
        svg = dibujar_svg(evaluar(datos, vid, lid, regimen=regimen))
        for panel in ("planta", "corte-longitudinal", "corte-transversal"):
            assert not choques_texto(svg, panel), (vid, lid, regimen, panel, choques_texto(svg, panel))


@pytest.mark.parametrize("regimen", ["general", "art_6_2_9"])
def test_rotulos_de_la_planta_no_se_montan_reales(reales, regimen):
    """Para cada VIT real × lote real (los que haya en cad/data): ningún par de textos de la planta se cruza."""
    from apoyo import choques_texto

    for vid, lid in _todas_las_combinaciones(reales):
        svg = dibujar_svg(evaluar(reales, vid, lid, regimen=regimen))
        for panel in ("planta", "corte-longitudinal", "corte-transversal"):
            assert not choques_texto(svg, panel), (vid, lid, regimen, panel, choques_texto(svg, panel))


def test_el_antejardin_siempre_tiene_rotulo(datos, reales):
    for d in (datos, reales):
        for vid, lid in _todas_las_combinaciones(d):
            for reg in ("general", "art_6_2_9"):
                ev = evaluar(d, vid, lid, regimen=reg)
                svg = dibujar_svg(ev)
                if 'id="antejardin"' in svg:
                    assert "antejardín: aquí no se construye" in svg, (vid, lid, reg)


def test_colores_de_tinta_heredan_del_anfitrion(datos):
    svg = dibujar_svg(evaluar(datos, "vit-prueba", "prueba-02"))
    raiz = _raiz(svg)
    assert "nb-svg" in raiz.get("class")
    estilo = raiz.find("s:style", NS)
    assert estilo is not None and "currentColor" in estilo.text and "--nb-tinta" in estilo.text and "--nb-halo" in estilo.text
    textos = list(raiz.iter("{http://www.w3.org/2000/svg}text"))
    # todo texto o hereda la tinta del anfitrión (nb-tx/nb-tx2 → currentColor) o lleva un color de marca explícito
    # (blanco sobre los íconos y la vivienda, rojo de falla, etc.); nunca el negro por omisión del navegador
    for tx in textos:
        assert "nb-tx" in (tx.get("class") or "") or tx.get("fill"), ET.tostring(tx, encoding="unicode")
    tinta = [tx for tx in textos if not tx.get("fill")]
    assert len(tinta) >= 0.6 * len(textos)
    # halos con variable CSS, no blanco fijo
    assert 'stroke="#FFFFFF" stroke-width="3.5"' not in svg
