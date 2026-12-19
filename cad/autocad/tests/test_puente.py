"""El puente (puente.py): acciones, archivos de intercambio y equivalencia con el motor."""

from __future__ import annotations

import json
import os
import re
import time

import pytest
from shapely.geometry import Polygon
from nextbrick_cad.datos import cargar_datos
from nextbrick_cad.emplazar import Posicion
from nextbrick_cad.geometria import colocar
from nextbrick_cad.motor import Evaluacion, evaluar

import puente as P
from lector_lisp import Par, Simbolo, a_pares, datos, leer, leer_todo

VIT = "baumax-pequeno-condominio-3p"


@pytest.fixture
def puente(tmp_path):
    p = P.Puente(tmp_path / "ipc", cargar_datos(), registro=lambda s: None, colores=False)
    p.preparar()
    return p


def _fin(programa: str) -> dict:
    ult = [ln for ln in programa.splitlines() if ln.startswith("(nb:fin ")][-1]
    return {x.a: x.b for x in datos(leer(ult)[0][1]) if isinstance(x, Par)} | {
        x[0]: x[1:] for x in datos(leer(ult)[0][1]) if isinstance(x, list)}


def _huella_dibujada(programa: str) -> list[tuple[float, float]]:
    for ln in programa.splitlines():
        if ln.startswith("(nb:e "):
            pares = a_pares(datos(leer(ln)[0][1]))
            d = dict(pares)
            if d[0] == "LWPOLYLINE" and d[8] == "NB-HUELLA":
                return [v for c, v in pares if c == 10]
    raise AssertionError("sin huella")


def _nativo(lote: str, regimen: str, x: float, y: float, rot: float) -> Evaluacion:
    ev = evaluar(cargar_datos(), VIT, lote, regimen=regimen, posicion=Posicion(x, y, rot))
    assert isinstance(ev, Evaluacion)
    return ev


def test_dibujar_da_el_veredicto_del_motor(puente):
    r = puente.atender({"id": "a", "accion": "dibujar", "vit": VIT, "lote": "lo-barnechea-02", "regimen": "general"})
    ev = evaluar(cargar_datos(), VIT, "lo-barnechea-02", regimen="general")
    fin = _fin(r.texto)
    assert fin["veredicto"] == ev.veredicto == r.info["veredicto"]
    assert fin["otro_regimen"] == "art_6_2_9"
    assert r.info["no_cumple"] == [c.titulo for c in ev.verificacion.chequeos if c.estado == "no_cumple"]


@pytest.mark.parametrize("lote, regimen, dx, dy, giro", [
    ("el-quisco-01", "general", -4.0, 0.0, 0.0),     # hacia el vecino de la izquierda
    ("el-quisco-01", "general", 0.0, -1.5, 0.0),     # dentro del antejardín
    ("el-quisco-01", "general", 1.0, 6.0, 90.0),     # girada
    ("lo-barnechea-02", "art_6_2_9", 2.5, 0.0, 0.0),
    ("lo-barnechea-01", "general", 3.0, 4.0, 180.0),
])
def test_verificar_lo_dibujado_es_igual_al_motor(puente, lote, regimen, dx, dy, giro):
    """La casa movida a mano en AutoCAD se verifica igual que si el motor la pusiera ahí."""
    d = cargar_datos()
    auto = evaluar(d, VIT, lote, regimen=regimen)
    e = auto.emplazamiento
    x, y, rot = e.origen[0] + dx, e.origen[1] + dy, e.rotacion_grados + giro
    huella = list(colocar(d.vit(VIT).huella, rot, (x, y)).exterior.coords)[:-1]
    # la polilínea que dibujó NextBrick, movida/girada en AutoCAD: conserva su marca (XDATA) y su orden
    pedido = {"id": "v", "accion": "verificar", "vit": VIT, "lote": lote, "regimen": regimen, "frente_arista": 0,
              "lote_poligono": [list(p) for p in d.lote(lote).poligono], "huella": [list(p) for p in huella],
              "huella_marcada": True}
    r = puente.atender(pedido)
    nativo = _nativo(lote, regimen, x, y, rot)
    assert r.info["veredicto"] == nativo.veredicto
    assert r.info["no_cumple"] == [c.titulo for c in nativo.verificacion.chequeos if c.estado == "no_cumple"]
    assert not any("calza de" in ln or "otra esquina" in ln for ln in r.info["lineas"])
    # y la huella se redibuja donde quedó, en el mismo orden
    assert [x for p in _huella_dibujada(r.texto) for x in p] == pytest.approx([x for p in huella for x in p], abs=1e-6)


def test_huella_redibujada_a_mano_se_reconoce_por_su_forma(puente):
    """Sin la marca (polilínea nueva, dibujada con PLINE desde otra esquina), el motor reconoce la VIT por su
    forma y lo dice; un rectángulo calza de 2 maneras y se avisa."""
    d = cargar_datos()
    auto = evaluar(d, VIT, "el-quisco-01")
    h = [list(p) for p in list(auto.emplazamiento.huella.exterior.coords)[:-1]]
    h = h[2:] + h[:2]
    r = puente.atender({"id": "s", "accion": "verificar", "vit": VIT, "lote": "el-quisco-01", "regimen": "general",
                        "frente_arista": 0, "lote_poligono": [list(p) for p in d.lote("el-quisco-01").poligono],
                        "huella": h, "huella_marcada": False})
    assert any("calza de 2 maneras" in ln for ln in r.info["lineas"])


def test_no_cabe_aqui_pero_si_en_otra_posicion(puente):
    d = cargar_datos()
    auto = evaluar(d, VIT, "el-quisco-01")
    h = [[x - 4.0, y] for x, y in list(auto.emplazamiento.huella.exterior.coords)[:-1]]
    r = puente.atender({"id": "o", "accion": "verificar", "vit": VIT, "lote": "el-quisco-01", "regimen": "general",
                        "frente_arista": 0, "lote_poligono": [list(p) for p in d.lote("el-quisco-01").poligono],
                        "huella": h, "huella_marcada": True})
    assert r.info["veredicto"] == "no_cabe"
    assert any("NBMEJOR mueve la casa ahí" in ln for ln in r.info["lineas"])


def test_verificar_deduce_vit_y_lote_del_dibujo(puente):
    d = cargar_datos()
    auto = evaluar(d, VIT, "el-quisco-01")
    huella = [list(p) for p in list(auto.emplazamiento.huella.exterior.coords)[:-1]]
    r = puente.atender({"id": "d", "accion": "verificar", "vit": None, "lote": None, "regimen": "general",
                        "lote_poligono": [list(p) for p in d.lote("el-quisco-01").poligono], "huella": huella})
    assert r.info["lote"] == "el-quisco-01" and r.info["vit"] == VIT
    assert r.info["veredicto"] == auto.veredicto


def test_verificar_huella_con_otra_cantidad_de_vertices_avisa(puente):
    d = cargar_datos()
    auto = evaluar(d, VIT, "el-quisco-01")
    h = [list(p) for p in list(auto.emplazamiento.huella.exterior.coords)[:-1]]
    h.insert(1, [(h[0][0] + h[1][0]) / 2, h[0][1]])  # un vértice más en el medio de la primera arista
    r = puente.atender({"id": "n", "accion": "verificar", "vit": VIT, "lote": "el-quisco-01", "regimen": "general",
                        "frente_arista": 0, "lote_poligono": [list(p) for p in d.lote("el-quisco-01").poligono],
                        "huella": h, "avisos_cad": ["aviso desde AutoCAD"]})
    texto = "\n".join(r.info["lineas"])
    assert "5 vértices" in texto and "aviso desde AutoCAD" in texto


def test_mejor_informa_cuanto_se_movio(puente):
    d = cargar_datos()
    auto = evaluar(d, VIT, "el-quisco-01")
    h = [[x - 4.0, y] for x, y in list(auto.emplazamiento.huella.exterior.coords)[:-1]]
    r = puente.atender({"id": "m", "accion": "mejor", "vit": VIT, "lote": "el-quisco-01", "regimen": "general",
                        "huella": h})
    assert any("se movió 4 m" in ln for ln in r.info["lineas"])
    r2 = puente.atender({"id": "m2", "accion": "mejor", "vit": VIT, "lote": "el-quisco-01", "regimen": "general",
                         "huella": [list(p) for p in list(auto.emplazamiento.huella.exterior.coords)[:-1]]})
    assert any("ya estaba en la mejor posición" in ln for ln in r2.info["lineas"])


def test_leer_no_dibuja(puente):
    r = puente.atender({"id": "l", "accion": "leer", "huella": [[0, 0], [4, 0], [4, 3], [0, 3]],
                        "lote_poligono": [[0, 0], [10, 0], [10, 10], [0, 10]]})
    formas = leer_todo(r.texto)
    assert [f[0] for f in formas] == [Simbolo("NB:MENSAJE")]
    assert r.info["area_m2"] == 12.0 and r.info["centro"] == [2.0, 1.5]


@pytest.mark.parametrize("pedido, frase", [
    ({"accion": "dibujar", "vit": VIT, "lote": "no-existe"}, "No existe el lote"),
    ({"accion": "volar"}, "Acción desconocida"),
    ({"accion": "dibujar", "vit": VIT, "lote": "el-quisco-01", "regimen": "otro"}, "Régimen desconocido"),
    ({"accion": "verificar", "vit": VIT, "lote": "el-quisco-01", "huella": [[0, 0]], "lote_poligono": [[0, 0], [1, 0], [1, 1]]}, "vértices"),
])
def test_errores_en_castellano(puente, pedido, frase):
    ruta = puente.ruta("req-e1.json")
    ruta.write_text(json.dumps(pedido), encoding="utf-8")
    assert puente.procesar_pendientes() == 1
    res = puente.ruta("res-e1.lsp").read_text(encoding="utf-8")
    formas = leer_todo(res)
    assert formas[0][0] == Simbolo("NB:ERROR") and frase in formas[0][1]
    assert json.loads(puente.ruta("ultimo.json").read_text(encoding="utf-8"))["error"]


def test_archivos_de_intercambio(puente):
    pedido = {"accion": "dibujar", "vit": VIT, "lote": "el-quisco-01", "regimen": "general", "pendiente": "p-1"}
    puente.ruta("req-x1.json.tmp").write_text("{a medias", encoding="utf-8")  # LISP aún escribiendo: no se toca
    puente.ruta("req-x1.json").write_text(json.dumps(pedido), encoding="utf-8")
    assert puente.procesar_pendientes() == 1
    assert puente.ruta("res-x1.lsp").exists() and not puente.ruta("req-x1.json").exists()
    assert not list(puente.carpeta.glob("*.en-curso"))
    assert puente.ruta("req-x1.json.tmp").exists()
    u = json.loads(puente.ruta("ultimo.json").read_text(encoding="utf-8"))
    assert u["pendiente"] == "p-1" and u["dibujado"] is False
    # AutoCAD avisa que terminó
    puente.ruta("hecho-x1.txt").write_text("ok 80 0 0 0", encoding="utf-8")
    puente.revisar_hechos()
    u = json.loads(puente.ruta("ultimo.json").read_text(encoding="utf-8"))
    assert u["dibujado"] is True and u["entidades_dibujadas"] == 80
    assert not puente.ruta("hecho-x1.txt").exists()


def test_pedido_viejo_se_descarta(puente):
    r = puente.ruta("req-viejo.json")
    r.write_text(json.dumps({"accion": "dibujar", "vit": VIT, "lote": "el-quisco-01"}), encoding="utf-8")
    antes = time.time() - P.CADUCA_PEDIDO_S - 5
    os.utime(r, (antes, antes))
    puente.procesar_pendientes()
    assert not r.exists() and not puente.ruta("res-viejo.lsp").exists()


def test_pedido_ilegible(puente):
    puente.ruta("req-mal.json").write_text("{esto no es json", encoding="utf-8")
    puente.procesar_pendientes()
    assert leer_todo(puente.ruta("res-mal.lsp").read_text(encoding="utf-8"))[0][0] == Simbolo("NB:ERROR")


def test_dos_puentes_no_atienden_el_mismo_pedido(puente):
    otro = P.Puente(puente.carpeta, cargar_datos(), registro=lambda s: None, colores=False)
    puente.ruta("req-d1.json").write_text(json.dumps({"accion": "leer"}), encoding="utf-8")
    assert puente.procesar_pendientes() + otro.procesar_pendientes() == 1


def test_catalogo_y_latido(puente):
    cat = leer_todo(puente.ruta("catalogo.lsp").read_text(encoding="utf-8"))
    d = cargar_datos()
    assert {c[1] for c in cat if c[0] == "vit"} == set(d.vits())
    assert {c[1] for c in cat if c[0] == "lote"} == set(d.lotes())
    assert re.fullmatch(r"\d{8}\.\d{6}", puente.ruta("puente.txt").read_text().splitlines()[0])


# --------------------------------------------------------------------------- lotes de esquina (varias calles)


@pytest.mark.parametrize("lote, vit, regimen, dx, dy", [
    ("puerto-varas-02", VIT, "general", 0.0, 0.0),
    ("puerto-varas-02", VIT, "art_6_2_9", 1.5, -1.0),
    ("puerto-varas-01", VIT, "general", 1.5, -1.0),
    ("puerto-varas-01", "tecnopanel-vit-urbana-2p", "general", 0.0, 0.0),
    ("nueva-imperial-02", VIT, "general", 1.5, -1.0),
    ("nueva-imperial-02", "baumax-edificio-5p", "art_6_2_9", 0.0, 0.0),
])
def test_lote_de_esquina_se_verifica_con_todas_sus_calles(puente, lote, vit, regimen, dx, dy):
    """En un lote con varias calles, la casa dibujada se verifica igual que en el motor: el puente conserva
    los frentes del catálogo (por número de arista) mientras el lote tenga sus vértices en el mismo orden."""
    d = cargar_datos()
    lo = d.lote(lote)
    assert len(lo.frentes_aristas) > 1
    e = evaluar(d, vit, lote, regimen=regimen).emplazamiento
    x, y, rot = e.origen[0] + dx, e.origen[1] + dy, e.rotacion_grados
    huella = list(colocar(d.vit(vit).huella, rot, (x, y)).exterior.coords)[:-1]
    r = puente.atender({"id": "q", "accion": "verificar", "vit": vit, "lote": lote, "regimen": regimen,
                        "frente_arista": lo.frente_arista, "lote_poligono": [list(p) for p in lo.poligono],
                        "huella": [list(p) for p in huella], "huella_marcada": True})
    nativo = evaluar(d, vit, lote, regimen=regimen, posicion=Posicion(x, y, rot))
    assert r.info["veredicto"] == nativo.veredicto
    assert r.info["no_cumple"] == [c.titulo for c in nativo.verificacion.chequeos if c.estado == "no_cumple"]
    assert not any("es de esquina" in ln for ln in r.info["lineas"])


def test_lote_de_esquina_con_otros_vertices_avisa(puente):
    d = cargar_datos()
    lo = d.lote("puerto-varas-01")
    e = evaluar(d, VIT, "puerto-varas-01").emplazamiento
    huella = list(e.huella.exterior.coords)[:-1]
    a, b = lo.poligono[0], lo.poligono[1]
    con_uno_mas = [list(a), [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], *[list(p) for p in lo.poligono[1:]]]
    r = puente.atender({"id": "q", "accion": "verificar", "vit": VIT, "lote": "puerto-varas-01", "regimen": "general",
                        "frente_arista": lo.frente_arista, "lote_poligono": con_uno_mas,
                        "huella": [list(p) for p in huella], "huella_marcada": True})
    assert any("es de esquina y quedó con 8 vértices" in ln for ln in r.info["lineas"])


# --------------------------------------------------------------------------- dibujar en una posición (app web)


def test_dibujar_en_una_posicion(puente):
    d = cargar_datos()
    e = evaluar(d, VIT, "el-quisco-01").emplazamiento
    x, y = e.origen[0] - 4, e.origen[1]
    for pos in ({"x": x, "y": y, "rotacion_grados": e.rotacion_grados}, [str(x), str(y), str(e.rotacion_grados)]):
        r = puente.atender({"id": "p", "accion": "dibujar", "vit": VIT, "lote": "el-quisco-01", "regimen": "general",
                            "posicion": pos})
        nativo = _nativo("el-quisco-01", "general", x, y, e.rotacion_grados)
        assert r.info["veredicto"] == nativo.veredicto == "no_cabe"
        assert r.info["origen"] == pytest.approx([x, y])


@pytest.mark.parametrize("pos", [{"x": "a", "y": 1}, {"y": 1}, ["nan", 0, 0], [1e9, 0, 0], "1,2"])
def test_posicion_invalida(puente, pos):
    with pytest.raises(P.ErrorPedido):
        puente.atender({"id": "p", "accion": "dibujar", "vit": VIT, "lote": "el-quisco-01", "posicion": pos})


def test_dejar_pendiente(tmp_path):
    id_ = P.dejar_pendiente(tmp_path / "x", "dibujar", VIT, "el-quisco-01", "general", "1.5000", "2.0000", "0.0000")
    linea = (tmp_path / "x" / "pendiente.lsp").read_text(encoding="utf-8")
    assert leer(linea)[0] == ["dibujar", id_, VIT, "el-quisco-01", "general", "1.5000", "2.0000", "0.0000"]
    assert re.fullmatch(r"\d{8}-\d{6}-[0-9a-f]{6}", id_)
