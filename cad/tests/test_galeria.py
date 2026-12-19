"""Galería HTML: autocontenida (sin red), determinista, con una casilla por VIT × lote, glosario y etiquetas de ficticio."""

import json
import re
from html.parser import HTMLParser

import pytest

from nextbrick_cad.galeria import GLOSARIO, generar_demo, glosar, glosario, motivo


class _Parser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.celdas, self.scripts_src, self.links, self.templates, self.ids = [], [], [], [], []
        self.datos = None
        self._en_datos = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "button" and "celda" in (a.get("class") or "").split():
            self.celdas.append(a)
        if tag == "script" and a.get("src"):
            self.scripts_src.append(a["src"])
        if tag == "link":
            self.links.append(a)
        if tag == "template":
            self.templates.append(a.get("id"))
        if a.get("id"):
            self.ids.append(a["id"])
        self._en_datos = tag == "script" and a.get("id") == "nb-datos"

    def handle_data(self, data):
        if self._en_datos:
            self.datos = (self.datos or "") + data

    def handle_endtag(self, tag):
        if tag == "script":
            self._en_datos = False


def _parse(html: str) -> _Parser:
    p = _Parser()
    p.feed(html)
    p.close()
    return p


@pytest.fixture(scope="module")
def estatico(datos, tmp_path_factory):
    salida = tmp_path_factory.mktemp("demo")
    return generar_demo(datos, salida), salida


def test_una_casilla_por_vit_y_lote(datos, estatico):
    html, salida = estatico
    assert (salida / "index.html").read_text(encoding="utf-8") == html
    p = _parse(html)
    esperadas = {f"{v}__{l}" for v in datos.vits() for l in datos.lotes()}
    assert {c["data-clave"] for c in p.celdas} == esperadas
    for c in p.celdas:  # accesible: botón con etiqueta que dice los dos veredictos
        assert "Norma general" in c["aria-label"] and "Art. 6.2.9" in c["aria-label"]
    d = json.loads(p.datos)
    assert set(d["celdas"]) == esperadas and d["modo"] == "estatico"
    c = d["celdas"]["vit-prueba__angosto-629"]
    assert c["veredictos"] == {"general": "no_cabe", "art_6_2_9": "cabe_sujeto_a_confirmacion"}
    assert c["comparacion"] and c["general"]["chequeos"] and c["art_6_2_9"]["condiciones_regimen"]
    # una planta por casilla y régimen, en <template>
    assert "svg__vit-prueba__angosto-629__art_6_2_9__planta" in p.templates


def test_dxf_al_lado_del_html(datos, estatico):
    html, salida = estatico
    d = json.loads(_parse(html).datos)
    for c in d["celdas"].values():
        for reg in ("general", "art_6_2_9"):
            ruta = salida / c["dxf"][reg]
            assert ruta.exists() and ruta.read_bytes().startswith(b"  0\nSECTION"), ruta
    assert len(list((salida / "dxf").glob("*.dxf"))) == 2 * len(datos.vits()) * len(datos.lotes())


def test_sin_red(estatico):
    html, _ = estatico
    p = _parse(html)
    assert p.scripts_src == []
    assert all(link.get("href", "").startswith("data:") for link in p.links)  # solo el favicon vacío en línea
    assert "@import" not in html
    assert not re.search(r"url\(\s*['\"]?(https?:)?//", html)
    assert "<iframe" not in html


def test_determinista(datos, estatico, tmp_path):
    html, _ = estatico
    assert generar_demo(datos, tmp_path) == html
    assert generar_demo(datos) == html


def test_glosario_y_etiquetas_de_ficticio(datos, estatico):
    html, _ = estatico
    for _, nombre, _, _ in GLOSARIO:
        assert nombre in html, nombre
    assert 'id="glos-zona_termica"' in html and "(definición nuestra)" in html
    assert 'class="nb-termino"' in html  # el texto de la página ya trae términos con su definición
    assert "Qué estoy viendo" in html
    assert "precios de ejemplo (ficticios)" in html  # el traspaso de prueba existe y no dice que sea real
    assert ">ficticio<" in html


def test_glosar():
    g = [{"clave": "rasante", "nombre": "Rasante", "formas": ["rasantes", "rasante"], "definicion": "línea <inclinada>",
          "nuestra": False}]
    out = glosar("La rasante y las Rasantes; no «rasantería» <b>", g)
    assert out.count('class="nb-termino"') == 2 and "rasantería" in out
    assert "&lt;b&gt;" in out and 'data-def="línea &lt;inclinada&gt;"' in out


def test_glosario_usa_oguc_y_marca_lo_nuestro(datos):
    g = {x["clave"]: x for x in glosario(datos)}
    assert g["antejardin"]["definicion"] == datos.normativa().definiciones["antejardin"]
    assert g["zona_termica"]["nuestra"] and g["zona_termica"]["definicion"].endswith("(definición nuestra)")


def test_motivo():
    r = {"chequeos": [{"titulo": "Altura máxima", "estado": "no_cumple", "grupo": "plan_regulador"},
                      {"titulo": "Zona térmica", "estado": "requiere_complemento", "grupo": "aprobacion_vit"}]}
    assert motivo(r) == "no cumple: altura máxima"
    assert motivo({"chequeos": [], "condiciones_regimen": [{"id": "beneficiarios", "estado": "por_confirmar"}]}) == \
        "por confirmar: beneficiarios"


def test_modo_api(datos):
    html = generar_demo(datos, modo="api", base_api="/api/cad/")
    p = _parse(html)
    d = json.loads(p.datos)
    assert d["modo"] == "api" and d["base_api"] == "/api/cad"
    assert "fetch(D.base_api + '/verificar'" in html and "regimen:'ambos'" in html
    assert p.templates == []  # el detalle se pide a la API
    c = d["celdas"]["vit-prueba__prueba-01"]
    assert set(c) == {"vit", "lote", "veredictos", "motivos", "tambien"}
    with pytest.raises(ValueError):
        generar_demo(datos, modo="otro")


def test_datos_reales(reales, tmp_path):
    html = generar_demo(reales, tmp_path)
    d = json.loads(_parse(html).datos)
    assert len(d["celdas"]) == len(reales.vits()) * len(reales.lotes())
    errores = {k: c["error"] for k, c in d["celdas"].items() if "error" in c}
    assert errores == {}


def test_casilla_marca_complementos_bajo_6_2_9(datos):
    """Auditoría B1: bajo el 6.2.9 el «por confirmar» tapa los complementos; la casilla los marca."""
    from nextbrick_cad.galeria import marca_tambien
    from nextbrick_cad.motor import evaluar
    from nextbrick_cad.servicios import resultado

    r = resultado(evaluar(datos, "vit-prueba", "fria-01", regimen="art_6_2_9"), con_svg=False)
    assert r["veredicto"] == "cabe_sujeto_a_confirmacion"
    assert marca_tambien(r) == "+ térmico, fundación, sanitario"
    g = resultado(evaluar(datos, "vit-prueba", "fria-01"), con_svg=False)
    assert g["veredicto"] == "cabe_con_complementos" and marca_tambien(g) == ""  # ya lo dice el veredicto
