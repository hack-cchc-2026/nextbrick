"""El traductor a AutoLISP (entmake.py) y el dibujo en vivo (vivo.py), sin AutoCAD."""

from __future__ import annotations

import collections
import math

import ezdxf
import pytest
from nextbrick_cad import servicios as S
from nextbrick_cad.datos import cargar_datos
from nextbrick_cad.dxf import CAPAS, CAPAS_APAGADAS, ESCALAS, caja_lamina, exportar_dxf
from nextbrick_cad.motor import Evaluacion

import entmake as E
import vivo as V
from lector_lisp import Par, Simbolo, a_pares, datos, leer, leer_todo

VIT = "baumax-pequeno-condominio-3p"


# --------------------------------------------------------------------------- valores


@pytest.mark.parametrize("s", ['simple', 'con "comillas"', "barra \\ y \\P de MTEXT", "ñandú «cabe» · 3,5 m² 70°",
                               "salto\nde línea", "{\\H1.8x;título}"])
def test_texto_lisp_ida_y_vuelta(s):
    lit = E.texto_lisp(s)
    assert lit.isascii()
    assert leer(lit)[0] == s.replace("\r", " ")


def test_texto_lisp_fuera_del_plano_basico():
    assert E.texto_lisp("casa 🏠") == '"casa ?"'


@pytest.mark.parametrize("x, txt", [(7, "7"), (7.0, "7.0"), (-0.0, "0.0"), (1e-12, "0.0"), (0.35, "0.35"),
                                    (-2.1, "-2.1"), (7.000000000000001, "7.0"), (float("nan"), "0.0"), (True, "1")])
def test_numero_lisp(x, txt):
    assert E.numero_lisp(x) == txt


def test_valor_segun_codigo():
    assert E.par_lisp(40, 1) == "(40 . 1.0)"  # real aunque llegue entero
    assert E.par_lisp(62, 7.0) == "(62 . 7)"  # entero aunque llegue real
    assert E.par_lisp(8, "NB-LOTE") == '(8 . "NB-LOTE")'
    assert E.par_lisp(10, (1, 2.5)) == "(10 1.0 2.5)"
    assert E.par_lisp(290, True) == "(290 . 1)"


def test_alist_lisp():
    s = E.alist_lisp({"vit": "x", "frente": 0, "lineas": ["a", "ñ"], "nada": None, "si": True})
    v = datos(leer(s)[0])
    assert v[0] == Par("vit", "x") and v[1] == Par("frente", 0)
    assert v[2] == ["lineas", "a", "ñ"] and v[3] == ["nada"] and v[4] == Par("si", Simbolo("T"))


# --------------------------------------------------------------------------- etiquetas


def test_unir_puntos_3d_2d_y_tuplas():
    p = E.unir_puntos([(0, "X"), (10, 1.0), (20, 2.0), (30, 3.0), (10, 4.0), (20, 5.0), (42, 0.5), (11, (7, 8, 9))])
    assert p == [(0, "X"), (10, (1.0, 2.0, 3.0)), (10, (4.0, 5.0)), (42, 0.5), (11, (7.0, 8.0, 9.0))]


def test_limpiar_quita_identificadores_reactores_y_xdata():
    p = E.limpiar([(0, "LINE"), (5, "4F"), (102, "{ACAD_REACTORS"), (330, "1A"), (102, "}"), (330, "17"),
                   (100, "AcDbEntity"), (8, "0"), (1001, "APP"), (1000, "x")])
    assert p == [(0, "LINE"), (100, "AcDbEntity"), (8, "0")]


def test_reagrupar_mtext_trozos():
    texto = "ñ" * 450 + "fin"
    pares = [(0, "MTEXT"), (40, 0.4), (3, texto[:250]), (1, texto[250:]), (7, "NB-TEXTO")]
    r = E.reagrupar_mtext(pares)
    trozos = [v for c, v in r if c in (1, 3)]
    assert "".join(trozos) == texto
    assert all(len(t) <= 250 for t in trozos)
    assert [c for c, _ in r if c in (1, 3)][-1] == 1
    assert r[0] == (0, "MTEXT") and r[1] == (40, 0.4) and r[-1] == (7, "NB-TEXTO")


def test_angulos_en_radianes():
    doc = ezdxf.new()
    t = doc.modelspace().add_text("x", rotation=90.0)
    assert dict(E.pares_entidad(t))[50] == pytest.approx(math.pi / 2)
    h = doc.modelspace().add_hatch()
    h.set_pattern_fill("ANSI31", angle=90.0, scale=0.5)
    h.paths.add_polyline_path([(0, 0), (1, 0), (1, 1)], is_closed=True)
    pares = E.pares_entidad(h)
    assert dict(pares)[52] == pytest.approx(math.pi / 2)
    assert all(v < 2 * math.pi + 1e-9 for c, v in pares if c == 53)


def test_datos_extendidos_solo_los_pedidos():
    doc = ezdxf.new()
    doc.appids.add("NEXTBRICK")
    doc.appids.add("OTRA")
    pl = doc.modelspace().add_lwpolyline([(0, 0), (1, 0), (1, 1)], close=True)
    pl.set_xdata("NEXTBRICK", [(1000, "marca")])
    pl.set_xdata("OTRA", [(1000, "no")])
    pares = E.pares_entidad(pl, xdata_de=("NEXTBRICK",))
    assert pares[-1] == (-3, [("NEXTBRICK", [(1000, "marca")])])
    assert E.par_lisp(*pares[-1]) == '(-3 ("NEXTBRICK" (1000 . "marca")))'
    assert not any(c == -3 for c, _ in E.pares_entidad(pl))


def test_lwpolyline_y_cota():
    doc = ezdxf.new()
    msp = doc.modelspace()
    pl = msp.add_lwpolyline([(0, 0), (4, 0), (4, 3)], close=True, dxfattribs={"layer": "NB-HUELLA"})
    pares = E.pares_entidad(pl)
    assert dict(pares)[90] == 3 and [v for c, v in pares if c == 10] == [(0, 0), (4, 0), (4, 3)]
    assert not any(c in (5, 330) for c, _ in pares)
    d = msp.add_aligned_dim(p1=(0, 0), p2=(0, 5), distance=1.0, dxfattribs={"layer": "NB-COTA"})
    d.render()
    cota = d.dimension
    pc = E.pares_entidad(cota)
    assert not any(c == 2 for c, _ in pc)  # el bloque lo regenera AutoCAD
    alt = E.alternativa_cota(cota)
    assert alt and all(dict(a)[8] == "NB-COTA" for a in alt)


# --------------------------------------------------------------------------- dibujo en vivo


def _evaluacion(lote: str, regimen: str = "general") -> Evaluacion:
    ev = S.evaluar_ids(cargar_datos(), VIT, lote, regimen=regimen)
    assert isinstance(ev, Evaluacion)
    return ev


def _formas(programa: str) -> list[list]:
    lineas = [ln for ln in programa.splitlines() if ln.strip() and not ln.startswith(";")]
    formas = []
    for ln in lineas:
        f, fin = leer(ln)
        assert fin == len(ln), f"una línea, una forma: {ln[:80]}"
        formas.append(f)
    return formas


def _entidades(formas: list[list]) -> list[tuple[list[tuple[int, object]], object]]:
    """[(pares, etiqueta)] de cada (nb:e '(...) etiqueta alternativa)."""
    return [(a_pares(datos(f[1])), f[2]) for f in formas if f[0] == Simbolo("NB:E")]


LOTES = sorted(cargar_datos().lotes())


@pytest.mark.parametrize("lote", LOTES)
@pytest.mark.parametrize("regimen", ["general", "art_6_2_9"])
def test_dibujo_vivo_es_el_dxf_del_motor(lote, regimen):
    ev = _evaluacion(lote, regimen)
    dib = V.dibujo_vivo(ev, id_="prueba", accion="dibujar")
    assert dib.programa.isascii()
    formas = _formas(dib.programa)
    permitidas = {Simbolo(n.upper()) for n in E.PERMITIDAS}
    assert all(f[0] in permitidas for f in formas)
    assert formas[0][:2] == [Simbolo("NB:INICIO"), "prueba"] and formas[-1][0] == Simbolo("NB:FIN")
    # la zona que AutoCAD encuadra antes de dibujar contiene la lámina entera del motor
    zx0, zy0, zx1, zy1 = datos(formas[0][2])
    doc = exportar_dxf(ev, en_vivo=True)
    x0, y0, x1, y1 = caja_lamina(doc)
    assert zx0 <= x0 and zy0 <= y0 and zx1 >= x1 and zy1 >= y1
    assert dib.info["zona"] == [zx0, zy0, zx1, zy1]
    dx0, dy0, dx1, dy1 = dib.info["zona_detalle"]  # y la del detalle, además, el texto de NB-DETALLE
    assert dx0 <= zx0 and dy0 <= zy0 and dx1 > zx1 and dy1 >= zy1

    # capas con los colores y grosores del DXF del motor; NB-DETALLE se crea apagada (color negativo)
    capas = {f[1]: (f[2], f[3]) for f in formas if f[0] == Simbolo("NB:CAPA")}
    assert capas == {k: (-c if k in CAPAS_APAGADAS else c, g) for k, (c, g, _) in CAPAS.items()}

    # exactamente las entidades del DXF del motor, por tipo y capa: la lámina en AutoCAD es la de la web
    esperado = collections.Counter((e.dxftype(), e.dxf.layer) for e in doc.modelspace())
    ents = _entidades(formas)
    hecho = collections.Counter((dict(p)[0], dict(p)[8]) for p, _ in ents)
    assert hecho == esperado

    # una sola huella, etiquetada para el grupo, con los vértices de la VIT emplazada
    huellas = [p for p, _ in ents if dict(p)[0] == "LWPOLYLINE" and dict(p)[8] == "NB-HUELLA"]
    assert len(huellas) == 1
    pts = [x for c, v in huellas[0] if c == 10 for x in v]
    assert pts == pytest.approx([x for c in list(ev.emplazamiento.huella.exterior.coords)[:-1] for x in c], abs=1e-6)
    assert all(et == "vivienda" for p, et in ents if dict(p)[8] == "NB-HUELLA")
    # con la marca del motor (XDATA) para reconocer su vértice 0 aunque se mueva o gire en AutoCAD
    assert dict(huellas[0])[-3] == (["NEXTBRICK", Par(1000, "huella_en_orden_de_la_vit")],)
    assert all(et is None for p, et in ents if dict(p)[8] != "NB-HUELLA")

    # el lote, tal cual sus datos
    lotes = [p for p, _ in ents if dict(p)[0] == "LWPOLYLINE" and dict(p)[8] == "NB-LOTE"]
    assert len(lotes) == 1
    assert [x for c, v in lotes[0] if c == 10 for x in v] == pytest.approx(
        [float(x) for p in ev.verificacion.lote.poligono for x in p])

    # rojo (NB-FALLA) solo si algo no cumple, y siempre que la falla tenga geometría en la planta
    # (la altura y las rasantes se marcan en los cortes)
    rojo = hecho[("HATCH", "NB-FALLA")] > 0
    assert not rojo or any(c.estado == "no_cumple" for c in ev.verificacion.chequeos)
    if any(c.estado == "no_cumple" and c.geometria_falla for c in ev.verificacion.chequeos):
        assert rojo

    # textos de MTEXT en trozos que AutoCAD acepta
    for p, _ in ents:
        if dict(p)[0] == "MTEXT":
            assert all(len(v) <= 250 for c, v in p if c in (1, 3))

    # el veredicto que se guarda en el dibujo es el del motor
    fin = {x.a: x.b for x in datos(formas[-1][1]) if isinstance(x, Par)}
    assert fin["veredicto"] == ev.veredicto and fin["regimen"] == regimen and fin["lote"] == lote
    assert fin["frente"] == ev.verificacion.lote.frente_arista and fin["nv"] == len(ev.verificacion.vit.huella)


def test_cuadro_de_rotulos_y_detalle_en_vivo():
    """El cuadro de rótulos dice el veredicto y solo lo que falla; el detalle (NBDETALLE) trae cada chequeo."""
    ev = _evaluacion("lo-barnechea-02", "general")
    dib = V.dibujo_vivo(ev, id_="p", accion="dibujar", otro=_evaluacion("lo-barnechea-02", "art_6_2_9"))
    formas = _formas(dib.programa)
    ents = _entidades(formas)
    textos = [dict(p)[1] for p, _ in ents if dict(p)[0] == "TEXT" and dict(p)[8] == "NB-NOTA"]
    assert "NO CABE" in textos
    malos = [c for c in ev.verificacion.chequeos if c.estado == "no_cumple"]
    for c in malos:
        assert any(t.startswith("× " + c.titulo.split(" (")[0]) for t in textos), c.id
    buenos = sum(1 for c in ev.verificacion.chequeos if c.estado == "cumple")
    assert f"{buenos} chequeos cumplen · detalle: NBDETALLE" in textos
    assert any("NBREGIMEN" in t for t in textos)  # dice cómo ver el otro régimen
    # el detalle: renglones nb:detalle (los imprime NBDETALLE) y el MTEXT de NB-DETALLE (apagado)
    detalle = [f[1] for f in formas if f[0] == Simbolo("NB:DETALLE")]
    assert detalle == dib.detalle
    unido = "\n".join(detalle)
    for c in ev.verificacion.chequeos:
        assert c.titulo in unido and c.frase in unido, c.id
    assert "[no cumple]" in unido and "[cumple]" in unido and "Fuente:" in unido
    assert any(dict(p)[0] == "MTEXT" and dict(p)[8] == "NB-DETALLE" for p, _ in ents)
    # lo ficticio se dice en la lámina, no solo en el detalle
    assert any("ficticio" in t.lower() for t in textos)


def test_escala_de_lamina_segun_el_lote():
    """La lámina elige su escala (1:300, 1:400…) por el tamaño del lote; letras y trazos van en mm de papel."""
    chico = V.dibujo_vivo(_evaluacion("el-quisco-01"), id_="a", accion="dibujar").info["escala"]
    grande = V.dibujo_vivo(_evaluacion("lo-barnechea-02"), id_="b", accion="dibujar").info["escala"]
    assert chico in ESCALAS and grande in ESCALAS and chico < grande


def test_lineas_del_veredicto():
    ev = _evaluacion("lo-barnechea-02", "general")
    lineas = V.lineas_veredicto(ev, _evaluacion("lo-barnechea-02", "art_6_2_9"), ["algo raro"])
    assert lineas[0].startswith("NextBrick [general]") and "NO CABE" in lineas[0] and "falla:" in lineas[0]
    assert any(ln.startswith("  [no cumple]") for ln in lineas)
    assert any("art. 6.2.9" in ln for ln in lineas) and "  aviso: algo raro" in lineas
    assert "NBDETALLE" in lineas[-1]


def test_nextbrick_lsp_bien_formado():
    from pathlib import Path

    fuente = (Path(E.__file__).with_name("nextbrick.lsp")).read_text(encoding="utf-8")
    formas = leer_todo(fuente)
    defs = {f[1].nombre for f in formas if isinstance(f, list) and f and f[0] == Simbolo("DEFUN")}
    comandos = {"C:NBDIBUJA", "C:NBVERIFICA", "C:NBREGIMEN", "C:NBLOTE", "C:NBVIT", "C:NBMEJOR", "C:NBAYUDA", "C:NBRUN",
                "C:NBDETALLE", "C:NBDEMO", "C:NBESCUCHA", "C:NBMUEVE", "C:NBMOVER", "C:MOVEBUILDING",
                "C:NB2DMODE", "C:NB3DMODE", "C:NB2D", "C:NB3D", "C:NBRAYOSX",
                "C:NBAESTHETIC", "C:NBAESTHETHIC", "C:NBESTETICA", "C:NBOPTIMAL", "C:NBOPTIMO", "C:NBREDES",
                "C:NBHOJA", "C:NBPLANTA", "C:NBD1", "C:NBD2", "C:NBD3", "C:NBD4"}
    assert comandos <= defs
    assert {n.upper() for n in E.PERMITIDAS} <= defs  # todo lo que puede traer una respuesta existe
    assert not any(n.startswith("C:") and n not in comandos for n in defs)  # sin comandos de más
    def simbolos(x):
        if isinstance(x, Simbolo):
            yield x.nombre
        elif isinstance(x, list):
            for y in x:
                yield from simbolos(y)
        elif isinstance(x, Par):
            yield from simbolos(x.a)
            yield from simbolos(x.b)

    # un princ, una línea: AcCoreConsole muestra solo la última línea de un princ con varias
    def textos(x):
        if isinstance(x, str):
            yield x
        elif isinstance(x, list):
            for y in x:
                yield from textos(y)

    def princs(x):
        if isinstance(x, list) and x:
            if x[0] == Simbolo("PRINC") and len(x) > 1:
                yield x[1]
            for y in x:
                yield from princs(y)

    for arg in princs(formas):
        ts = list(textos(arg))
        assert sum(t.count("\n") for t in ts) <= 1 and all(t.find("\n") <= 0 for t in ts), ts

    usados = set(simbolos(formas))
    assert not {n for n in usados if n.startswith(("VLA-", "VLAX-", "VLR-"))}  # nada de ActiveX (no existe en Mac)
