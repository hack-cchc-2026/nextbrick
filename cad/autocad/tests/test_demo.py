"""NBDEMO (demo.py): cada escena sale del motor, con su franja, y ningún texto llama real a un lote ficticio."""

from __future__ import annotations

import re

import ezdxf
import pytest
from ezdxf import bbox
from nextbrick_cad import servicios as S
from nextbrick_cad.datos import cargar_datos
from nextbrick_cad.dxf import caja_lamina, exportar_dxf
from nextbrick_cad.emplazar import Posicion
from nextbrick_cad.motor import Evaluacion, evaluar
from nextbrick_cad.verificar import NO_REVISADO

import demo as D
import entmake as E
import puente as P
from lector_lisp import Par, Simbolo, datos, leer

SI = Simbolo("T")

VIT = "baumax-pequeno-condominio-3p"


@pytest.fixture(scope="module")
def puente(tmp_path_factory):
    p = P.Puente(tmp_path_factory.mktemp("ipc"), cargar_datos(), registro=lambda s: None, colores=False)
    p.preparar()
    return p


def _fin(programa: str) -> dict:
    ult = [ln for ln in programa.splitlines() if ln.startswith("(nb:fin ")][-1]
    return {x.a: x.b for x in datos(leer(ult)[0][1]) if isinstance(x, Par)} | {
        x[0]: x[1:] for x in datos(leer(ult)[0][1]) if isinstance(x, list)}


def _texto(s: str) -> str:
    return re.sub(r"\\U\+([0-9A-F]{4})", lambda m: chr(int(m.group(1), 16)), s)


def _nativo(vit: str, lote: str, regimen: str = "general", pos: Posicion | None = None) -> Evaluacion:
    ev = evaluar(cargar_datos(), vit, lote, regimen=regimen, posicion=pos)
    assert isinstance(ev, Evaluacion)
    return ev


def _correr(puente, mover: tuple[float, float] = (0.0, 0.0)) -> dict[tuple[int, int], tuple]:
    """Toda la demo como la recorre nextbrick.lsp: cada pedido lleva lo que quedó dibujado."""
    estado: dict = {}
    out = {}
    for n, esc in enumerate(D.ESCENAS, 1):
        for fase in range(1, D.FASES.get(esc.tipo, 1) + 1):
            r = puente.atender({"id": f"d{n}{fase}", "accion": "demo", "escena": n, "fase": fase, **estado})
            assert all(ln.startswith(";;;") or ln.split(" ", 1)[0][1:] in E.PERMITIDAS for ln in r.texto.splitlines())
            fin = _fin(r.texto)
            out[(n, fase)] = (r, fin)
            if r.info.get("vit"):
                huella = r.info["huella"]
                if esc.tipo == "hazlo" and fase == 1:  # el presentador la mueve con el mouse
                    huella = [[x + mover[0], y + mover[1]] for x, y in huella]
                estado = {"vit": r.info["vit"], "lote": r.info["lote"], "regimen": r.info["regimen"],
                          "huella": huella, "lote_poligono": r.info["lote_poligono"], "huella_marcada": True,
                          "frente_arista": cargar_datos().lote(r.info["lote"]).frente_arista,
                          "zona": "(" + " ".join(str(v) for v in fin["zona"]) + ")"}
    return out


@pytest.fixture(scope="module")
def demo(puente):
    return _correr(puente, mover=(-3.0, 0.0))


def test_escenas_con_el_veredicto_del_motor(demo):
    auto = _nativo(VIT, "el-quisco-01").emplazamiento
    corrida = _nativo(VIT, "el-quisco-01", pos=Posicion(auto.origen[0] - 4, auto.origen[1], auto.rotacion_grados))
    movida = _nativo(VIT, "el-quisco-01", pos=Posicion(auto.origen[0] - 3, auto.origen[1], auto.rotacion_grados))
    lb = _nativo(VIT, "lo-barnechea-02").emplazamiento
    esperado = {
        (1, 1): ("el-quisco-01", "general", "cabe"),
        (2, 1): ("el-quisco-01", "general", corrida.veredicto),
        (3, 1): ("el-quisco-01", "general", "cabe"),
        (4, 1): ("el-quisco-01", "general", "cabe"),
        (4, 2): ("el-quisco-01", "general", movida.veredicto),
        (5, 1): ("lo-barnechea-02", "general", "no_cabe"),
        (6, 1): ("lo-barnechea-02", "art_6_2_9",
                 _nativo(VIT, "lo-barnechea-02", "art_6_2_9", Posicion(*lb.origen, lb.rotacion_grados)).veredicto),
        (7, 2): ("quilpue-r01", "general", _nativo(VIT, "quilpue-r01").veredicto),
        (8, 1): ("lo-barnechea-04", "general", _nativo("baumax-edificio-5p", "lo-barnechea-04").veredicto),
        (9, 1): ("lo-barnechea-04", "general", _nativo("baumax-edificio-5p", "lo-barnechea-04").veredicto),
    }
    assert corrida.veredicto == "no_cabe" and esperado[(6, 1)][2] == "cabe_sujeto_a_confirmacion"
    for clave, (lote, regimen, veredicto) in esperado.items():
        r, fin = demo[clave]
        assert (r.info["lote"], r.info["regimen"], r.info["veredicto"]) == (lote, regimen, veredicto), clave
        assert fin["demo_n"] == clave[0] and fin["demo_total"] == len(D.ESCENAS) and fin["demo_fase"] == clave[1]
        assert f"[{clave[0]}/{len(D.ESCENAS)}]" in fin["demo_linea"]
        assert "lineas" not in fin or not fin["lineas"]  # la línea de comandos solo muestra demo_linea


def test_textos_con_las_cifras_del_motor(demo):
    _, fin = demo[(2, 1)]
    assert "a 2,21 m; mín. 4 m" in fin["demo_franja"] and "4 m a la izquierda" in fin["demo_franja"]
    assert "NO CABE" in fin["demo_linea"]
    assert "movió 4 m" in demo[(3, 1)][1]["demo_franja"]
    assert demo[(4, 1)][1]["demo_pausa"] == "mover" and demo[(4, 2)][1]["demo_pausa"] == "enter"
    assert "a 3,21 m" in demo[(4, 2)][1]["demo_franja"]  # la movió 3 m: queda a 3,21 m del vecino
    assert "SUJETO A CONFIRMAR" in demo[(6, 1)][1]["demo_franja"]


def test_cada_escena_dice_como_salir(demo):
    """El presentador tiene que ver en la misma línea cómo salir: «S sale» (en la última, «Enter (o S)
    termina»). Los números de escena se mencionan solo en la primera."""
    ultima = (len(D.ESCENAS), 1)
    assert set(demo) >= {(1, 1), (4, 1), (7, 1), ultima}
    for k, (_, f) in demo.items():
        linea = f["demo_linea"]
        if k == ultima:
            assert linea.endswith(" Enter (o S) termina: "), k
        elif f.get("demo_pausa") == "enter":
            assert linea.endswith(" Enter sigue · un número va a esa escena · S sale: " if k == (1, 1)
                                  else " Enter sigue · S sale: "), k
        else:  # «Hazlo tú»: el bucle de NBMUEVE, que además lo dice en su prompt
            assert f["demo_pausa"] == "mover" and "S sale." in linea and "A (o Enter sin moverla) sigue" in linea, k
        assert ("un número" in linea) == (k == (1, 1)), k
    assert demo[(4, 1)][1]["demo_franja"].endswith("A sigue · S sale")


def test_ningun_lote_ficticio_se_llama_real(demo):
    d = cargar_datos()
    for (n, fase), (r, fin) in demo.items():
        franja = fin["demo_franja"].lower()
        lote = r.info.get("lote")
        if lote and d.lote(lote).ficticio:
            assert "lote real" not in franja and "sitio real" not in franja, (n, fase)
            if D.ESCENAS[n - 1].franja.count("{origen}") and fase == 1:
                assert "ficticio" in franja
        if lote and not d.lote(lote).ficticio and "{origen}" in (D.ESCENAS[n - 1].franja2 if fase == 2
                                                               else D.ESCENAS[n - 1].franja):
            assert D.origen(d.lote(lote)).lower() in franja and "lote real" not in franja
        assert "predio" not in franja


def test_miniaturas_ordenadas_como_comparar(demo):
    r, fin = demo[(7, 1)]
    res = S.comparar_lotes(cargar_datos(), VIT, regimen="general")
    assert fin["demo_miniaturas"] == len(res["filas"]) == len(cargar_datos().lotes())
    vistos = {e.lote for e in D.ESCENAS[:6] if e.lote}
    mejor = next(f["lote"] for f in res["filas"] if f["veredicto"] in D.CABEN and f["lote"] not in vistos)
    assert fin["demo_mejor"] == mejor == "quilpue-r01"
    assert r.texto.splitlines()[1].startswith("(nb:superponer ")  # la lámina de la escena 6 se queda
    assert not r.info  # no cambia lo que AutoCAD «muestra» para la app
    for f in res["filas"]:  # cada lote con su número y su nombre corto en la hoja
        lote = cargar_datos().lote(f["lote"])
        assert E.texto_lisp(f"{f['posicion']}. {D.lugar_corto(lote)}") in r.texto


def test_escena_del_detalle(demo):
    _, fin = demo[(9, 1)]
    assert fin["demo_detalle"] == SI and len(fin["encuadre_detalle"]) == 4
    for x in NO_REVISADO:
        assert x["corto"] in fin["demo_franja"]


def test_escena_que_falta_se_salta(puente, monkeypatch):
    malas = [D.Escena("x", "dibujar", "Lote que no existe", "{veredicto}", "{veredicto}", VIT, "no-existe")]
    monkeypatch.setattr(D, "ESCENAS", malas + D.ESCENAS[1:])
    r = puente.atender({"id": "s", "accion": "demo", "escena": 1, "fase": 1})
    fin = _fin(r.texto)
    assert fin["demo_saltar"] == SI and "se salta" in _texto(r.texto)
    with pytest.raises(P.ErrorPedido):
        puente.atender({"id": "s", "accion": "demo", "escena": 99})


def test_la_franja_va_sobre_la_lamina_sin_pisarla():
    ev = _nativo(VIT, "el-quisco-01")
    doc = exportar_dxf(ev, otro=_nativo(VIT, "el-quisco-01", "art_6_2_9"), en_vivo=True)
    caja = caja_lamina(doc)
    segs = D.segmentos("Una franja {veredicto} · " + "muy larga " * 30, {"veredicto": "CABE"}, 92)
    f = D.franja(3, 9, segs, 92)(doc, caja)
    assert f[1] > caja[3] and f[0] == pytest.approx(caja[0]) and f[2] == pytest.approx(caja[2])
    demo = [e for e in doc.modelspace() if e.dxf.layer == D.CAPA_DEMO]
    b = bbox.extents([e for e in demo if e.dxftype() != "MTEXT"], fast=True)
    assert b.extmin.y > caja[3] and b.extmin.x >= caja[0] - 1e-6 and b.extmax.x <= caja[2] + 1e-6
    mt = next(e for e in demo if e.dxftype() == "MTEXT")
    assert "{\\C92;CABE}" in mt.text


def test_lugar_y_origen():
    d = cargar_datos()
    assert D.origen(d.lote("el-quisco-01")) == "lote de ejemplo, ficticio"
    assert D.origen(d.lote("lo-barnechea-04")) == "sitio mapeado en OpenStreetMap"
    assert "(" not in D.lugar(d.lote("el-quisco-01"))
    assert D.es_esquina(d.lote("nueva-imperial-02")) and not D.es_esquina(d.lote("el-quisco-01"))


def test_escenas_no_usan_lotes_de_esquina_salvo_dibujados_por_el_motor():
    """Las escenas que verifican lo dibujado (hazlo, régimen, detalle) no usan lotes de esquina."""
    d = cargar_datos()
    for e in D.ESCENAS:
        if e.tipo in ("hazlo", "regimen", "detalle") and e.lote:
            assert not D.es_esquina(d.lote(e.lote)), e.id


def test_hoja_de_miniaturas_es_un_dxf_valido(tmp_path, puente):
    res, evs, mejor = D.alternativas(puente, VIT, "general", set())
    doc = D.hoja_alternativas(res, evs, mejor, None, (0.0, 0.0), 0.5)
    doc.saveas(tmp_path / "hoja.dxf")
    assert ezdxf.readfile(tmp_path / "hoja.dxf").modelspace().query(f'*[layer=="{D.CAPA_DEMO}"]')
