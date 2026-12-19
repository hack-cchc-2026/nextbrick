"""nextbrick.lsp en AutoCAD de verdad (AcCoreConsole, sin ventana) con el puente corriendo.

Cada sesión carga el LISP, ejecuta comandos NB* como los escribiría el usuario y guarda el dibujo
(DXFOUT) después de cada paso; ezdxf lo lee y se compara con el motor. Tarda ~1 min en total.
Para conservar los DXF y lo que imprimió AutoCAD: NEXTBRICK_ACCORE_SALIDA=/una/carpeta.
"""

from __future__ import annotations

import collections
import hashlib
import json
import os
import re
import subprocess
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import ezdxf
import pytest
from nextbrick_cad.datos import cargar_datos
from nextbrick_cad.dxf import exportar_dxf
from nextbrick_cad.emplazar import Posicion
from nextbrick_cad.escena import construir
from nextbrick_cad.motor import Evaluacion, evaluar
from shapely.geometry import Polygon

import accore
import mcp_autocad as M
from puente import Puente

pytestmark = pytest.mark.skipif(not accore.disponible(), reason="AutoCAD 2027 para Mac no está instalado")

LSP = Path(M.__file__).resolve().with_name("nextbrick.lsp")
VERSION_LSP = re.search(r'\(setq nb:\*version\* "([^"]+)"\)', LSP.read_text(encoding="utf-8")).group(1)
CARGADO = f"NextBrick {VERSION_LSP} cargado"
VIT = "baumax-pequeno-condominio-3p"
PERFIL_USUARIO = Path.home() / "Library/Application Support/Autodesk/AutoCAD 2027/R26.0/local/HKCU_V1.plist"
MARCA = re.compile(r"<<<PASO (\S+)>>>")


# --------------------------------------------------------------------------- sesiones


@dataclass
class Sesion:
    carpeta: Path
    salida: str
    pasos: dict[str, str]
    registro: list[str]
    dxf: dict[str, Path] = field(default_factory=dict)

    def doc(self, paso: str) -> ezdxf.document.Drawing:
        return ezdxf.readfile(self.dxf[paso])


def correr_sesion(carpeta: Path, pasos: list[tuple[str, list[str]]], *, antes=None) -> Sesion:
    """Puente en un hilo + AcCoreConsole con el guion; un DXFOUT después de cada paso."""
    ipc = carpeta / "ipc"
    ipc.mkdir(parents=True, exist_ok=True)
    if antes:
        antes(ipc)
    registro: list[str] = []
    p = Puente(ipc, cargar_datos(), registro=registro.append, colores=False)
    parar = threading.Event()
    hilo = threading.Thread(target=p.bucle, kwargs={"intervalo": 0.05, "parar": parar}, daemon=True)
    hilo.start()
    time.sleep(0.3)
    lineas = [f'(setvar "TRUSTEDPATHS" {accore.lisp_ruta(LSP.parent)})',  # solo en el perfil aislado
              f"(setq nb:*carpeta* {accore.lisp_ruta(ipc)})",
              f"(load {accore.lisp_ruta(LSP)})"]
    dxf = {}
    for nombre, cuerpo in pasos:
        lineas.append(f'(princ (strcat "\\n<<<" "PASO {nombre}>>>"))')  # el eco no calza con la marca
        lineas += cuerpo
        dxf[nombre] = carpeta / f"{nombre}.dxf"
        lineas.append(accore.dxfout(dxf[nombre]))
    try:
        salida = accore.correr(lineas, carpeta, timeout=300)
    finally:
        time.sleep(0.5)  # el último hecho-*.txt
        p.revisar_hechos()
        parar.set()
        hilo.join(3)
    partes = MARCA.split(salida)
    trozos = {partes[i]: partes[i + 1] for i in range(1, len(partes) - 1, 2)}
    (carpeta / "registro-puente.txt").write_text("\n".join(registro) + "\n", encoding="utf-8")
    return Sesion(carpeta, salida, trozos, registro, dxf)


def _carpeta(tmp_path_factory, nombre: str) -> Path:
    base = os.environ.get("NEXTBRICK_ACCORE_SALIDA")
    if base:
        c = Path(base) / nombre
        c.mkdir(parents=True, exist_ok=True)
        for f in c.glob("*.dxf"):
            f.unlink()
        return c
    return tmp_path_factory.mktemp(nombre)


def _huella_sel() -> str:
    return "(ssget \"_X\" '((0 . \"LWPOLYLINE\") (8 . \"NB-HUELLA\")))"


# --------------------------------------------------------------------------- lectura del DXF


def estado(doc) -> dict[str, str]:
    xr = doc.rootdict.get("NEXTBRICK")
    assert xr is not None, "el dibujo no guardó el estado NEXTBRICK"
    return dict(t.value.split("=", 1) for t in xr.tags if t.code == 1)


FRANJAS = ("NB-MUEVE", "NB-ESCUCHA")  # las franjas de NBMUEVE y NBESCUCHA: avisos, no son parte de la lámina


def conteo(doc) -> collections.Counter:
    return collections.Counter((e.dxftype(), e.dxf.layer) for e in doc.modelspace()
                               if e.dxf.layer.startswith("NB-") and e.dxf.layer not in FRANJAS)


OTRO = {"general": "art_6_2_9", "art_6_2_9": "general"}


def en_el_otro_regimen(ev: Evaluacion) -> Evaluacion:
    """La misma casa, en el mismo lugar, con el otro régimen (lo que el puente nombra en el cuadro)."""
    e, v = ev.emplazamiento, ev.verificacion
    return nativo(v.lote.id, OTRO[ev.regimen], Posicion(e.origen[0], e.origen[1], e.rotacion_grados), vit=v.vit.id)


def lamina(ev: Evaluacion):
    return exportar_dxf(ev, otro=en_el_otro_regimen(ev), en_vivo=True)


def esperado(ev: Evaluacion) -> collections.Counter:
    """Las entidades de la lámina del motor, por tipo y capa: en AutoCAD tiene que quedar exactamente eso."""
    return collections.Counter((e.dxftype(), e.dxf.layer) for e in lamina(ev).modelspace())


def poligono(doc, capa: str):
    pls = [e for e in doc.modelspace().query("LWPOLYLINE") if e.dxf.layer == capa and e.closed]
    assert len(pls) == 1, f"{len(pls)} polilíneas cerradas en {capa}"
    return pls[0], [(x, y) for x, y, *_ in pls[0].get_points()]


def igual(a, b, tol=1e-4) -> bool:
    return Polygon(a).symmetric_difference(Polygon(b)).area < tol


def medidas(doc) -> list[float]:
    return sorted(round(float(e.dxf.actual_measurement), 2) for e in doc.modelspace().query("DIMENSION"))


def medidas_motor(ev: Evaluacion) -> list[float]:
    return sorted(round(float(e.get_measurement()), 2) for e in lamina(ev).modelspace().query("DIMENSION"))


def nativo(lote, regimen, pos: Posicion | None = None, vit=VIT) -> Evaluacion:
    ev = evaluar(cargar_datos(), vit, lote, regimen=regimen, posicion=pos)
    assert isinstance(ev, Evaluacion)
    return ev


def detalle_guardado(doc) -> list[str]:
    xr = doc.rootdict.get("NEXTBRICK_DETALLE")
    assert xr is not None, "el dibujo no guardó el detalle (NEXTBRICK_DETALLE)"
    out: list[str] = []
    for t in xr.tags:
        if t.code == 1:
            out.append(t.value)
        elif t.code == 3 and out:
            out[-1] += t.value
    return out


def comprobar_dibujo(doc, ev: Evaluacion, lote: str) -> None:
    """Lo que AutoCAD guardó es lo que dibuja el motor: capas, colores, entidades, lote, casa, cotas."""
    from nextbrick_cad.dxf import CAPAS, CAPAS_APAGADAS, lineas_detalle

    for capa, (color, grosor, _) in CAPAS.items():
        lay = doc.layers.get(capa)
        assert lay.color == color and lay.dxf.lineweight == grosor, capa
        assert lay.is_off() == (capa in CAPAS_APAGADAS), capa
    assert conteo(doc) == esperado(ev)
    # los estilos de cota y tipos de línea de la lámina llegaron (no cayeron en los de AutoCAD por omisión)
    cotas = list(doc.modelspace().query("DIMENSION"))
    assert cotas and all(c.dxf.dimstyle.startswith("NB-METROS-") for c in cotas)
    ds = doc.dimstyles.get(cotas[0].dxf.dimstyle)
    assert ds.dxf.dimtsz > 0 and ds.dxf.dimdsep == ord(",")  # trazo oblicuo y coma decimal
    assert {"NB-TRAZOS", "NB-EJE"} <= {lt.dxf.name for lt in doc.linetypes}
    assert any(e.dxf.get("linetype") == "NB-TRAZOS" for e in doc.modelspace())
    otro = en_el_otro_regimen(ev)
    assert detalle_guardado(doc) == [t for t, _ in lineas_detalle(construir(ev), otro, ev)]
    _, lote_pts = poligono(doc, "NB-LOTE")
    assert igual(lote_pts, [tuple(p) for p in cargar_datos().lote(lote).poligono])
    pl, huella = poligono(doc, "NB-HUELLA")
    assert igual(huella, list(ev.emplazamiento.huella.exterior.coords))
    assert pl.has_xdata("NEXTBRICK")  # la marca de orden sobrevivió a entmake
    assert medidas(doc) == medidas_motor(ev)
    grupo = doc.groups.get("NB_VIVIENDA")
    assert grupo is not None and len(list(grupo)) == sum(n for (t, c), n in conteo(doc).items() if c == "NB-HUELLA")
    assert doc.header["$INSUNITS"] == 6
    e = estado(doc)
    assert e["veredicto"] == ev.veredicto and e["lote"] == lote


def sin_errores_lisp(texto: str) -> None:
    # antes de cargar nextbrick.lsp, AutoCAD intenta su propio acad2027.LSP y el perfil aislado (sin
    # carpetas de confianza) lo cancela con «; error: Carga de archivos cancelada»: eso no es nuestro
    assert CARGADO in texto, "nextbrick.lsp no se cargó"
    texto = texto[texto.index(CARGADO):]
    for malo in ("; error", "algo falló", "Backtrace", "función errónea", "no hay definición de función"):
        assert malo not in texto, f"«{malo}» en la salida de AutoCAD"
    assert "\\U+" not in texto, "un escape \\U+XXXX llegó sin convertir a la línea de comandos"


# --------------------------------------------------------------------------- sesión 1: la demo


@pytest.fixture(scope="module")
def demo(tmp_path_factory) -> Sesion:
    auto = nativo("el-quisco-01", "general")
    e = auto.emplazamiento
    cx, cy = Polygon(e.huella).centroid.coords[0]
    pasos = [
        ("dibujado", ["NBDIBUJA", VIT, "el-quisco-01", "General"]),
        ("movida", ['(setvar "OSMODE" 0)',
                    "(command \"_.MOVE\" (ssget \"_X\" '((8 . \"NB-HUELLA\"))) \"\" '(0 0 0) '(-4 0 0))",
                    "NBVERIFICA"]),
        # U justo después de NBVERIFICA (en un guion, cada línea LISP es también un paso de deshacer):
        # se vuelve la casa a su lugar, se verifica (CABE) y U debe dejarlo todo como en «movida»
        ("deshecho", ["(command \"_.MOVE\" (ssget \"_X\" '((8 . \"NB-HUELLA\"))) \"\" '(0 0 0) '(4 0 0))",
                      "NBVERIFICA", "_.U"]),
        ("mejor", ["(command \"_.MOVE\" (ssget \"_X\" '((8 . \"NB-HUELLA\"))) \"\" '(0 0 0) '(-4 0 0))",
                   "NBMEJOR"]),
        ("regimen", ["NBREGIMEN"]),
        ("girada", [f"(command \"_.ROTATE\" (ssget \"_X\" '((8 . \"NB-HUELLA\"))) \"\" '({cx} {cy} 0) 180)",
                    "NBVERIFICA"]),
        ("ayuda", ["NBAYUDA"]),
        ("detalle", ["NBDETALLE"]),
        ("sin_detalle", ["NBDETALLE"]),
    ]
    return correr_sesion(_carpeta(tmp_path_factory, "demo"), pasos)


def test_demo_dibuja_lo_del_motor(demo):
    sin_errores_lisp(demo.salida)
    assert CARGADO in demo.salida
    ev = nativo("el-quisco-01", "general")
    comprobar_dibujo(demo.doc("dibujado"), ev, "el-quisco-01")
    t = demo.pasos["dibujado"]
    assert "consultando el motor" in t and "NextBrick [general]" in t and "CABE" in t
    assert any("AutoCAD dibujó" in r for r in demo.registro)


def test_demo_mover_la_casa_y_verificar(demo):
    auto = nativo("el-quisco-01", "general").emplazamiento
    ev = nativo("el-quisco-01", "general", Posicion(auto.origen[0] - 4, auto.origen[1], auto.rotacion_grados))
    doc = demo.doc("movida")
    assert estado(doc)["veredicto"] == ev.veredicto == "no_cabe"
    _, h = poligono(doc, "NB-HUELLA")
    assert igual(h, list(ev.emplazamiento.huella.exterior.coords))
    assert conteo(doc)[("HATCH", "NB-FALLA")] > 0  # la falla en rojo
    t = demo.pasos["movida"]
    assert "NO CABE" in t and "le faltan" in t and "NBMEJOR mueve la casa" in t
    assert "calza de" not in t  # la marca del motor sobrevivió al MOVE


def test_demo_u_deshace_la_verificacion_entera(demo):
    """Un solo U deshace todo lo que dibujó NBVERIFICA (fallas, cotas, panel, estado)."""
    t = demo.pasos["deshecho"]
    assert "CABE" in t.split("_.U")[0]  # la verificación sí corrió y dio CABE…
    doc, antes = demo.doc("deshecho"), demo.doc("movida")
    assert estado(doc) == estado(antes)  # …y U volvió al estado de «movida» (NO CABE)
    assert estado(doc)["veredicto"] == "no_cabe"
    otras = lambda d: collections.Counter({k: v for k, v in conteo(d).items() if k[1] != "NB-HUELLA"})  # noqa: E731
    assert otras(doc) == otras(antes) and conteo(doc)[("HATCH", "NB-FALLA")] > 0
    auto = nativo("el-quisco-01", "general").emplazamiento
    _, h = poligono(doc, "NB-HUELLA")  # el MOVE de vuelta es otro comando: no se deshizo
    assert igual(h, list(auto.huella.exterior.coords))


def test_demo_nbmejor_la_devuelve(demo):
    ev = nativo("el-quisco-01", "general")
    comprobar_dibujo(demo.doc("mejor"), ev, "el-quisco-01")
    assert "se movió 4 m" in demo.pasos["mejor"]


def test_demo_nbregimen(demo):
    auto = nativo("el-quisco-01", "general").emplazamiento
    ev = nativo("el-quisco-01", "art_6_2_9", Posicion(*auto.origen, auto.rotacion_grados))
    e = estado(demo.doc("regimen"))
    assert e["regimen"] == "art_6_2_9" and e["veredicto"] == ev.veredicto
    assert "OGUC art. 6.2.9" in demo.pasos["regimen"]


def test_demo_girar_180_conserva_las_fachadas(demo):
    auto = nativo("el-quisco-01", "general").emplazamiento
    cx, cy = Polygon(auto.huella).centroid.coords[0]
    pos = Posicion(2 * cx - auto.origen[0], 2 * cy - auto.origen[1], auto.rotacion_grados + 180)
    ev = nativo("el-quisco-01", "art_6_2_9", pos)
    doc = demo.doc("girada")
    assert estado(doc)["veredicto"] == ev.veredicto
    _, h = poligono(doc, "NB-HUELLA")
    assert igual(h, list(ev.emplazamiento.huella.exterior.coords))
    assert "calza de" not in demo.pasos["girada"]


def test_demo_ayuda(demo):
    t = demo.pasos["ayuda"]
    for c in ("NBDIBUJA", "NBVERIFICA", "NBREGIMEN", "NBLOTE", "NBVIT", "NBMEJOR", "NBRUN", "NBDETALLE"):
        assert c in t


def test_veredicto_legible_con_la_lamina_en_pantalla(demo):
    """Con la lámina encuadrada (lo que hace el comando), el veredicto se lee de lejos y los renglones
    del cuadro también: letra ≥ 1/30 del alto visible el veredicto, ≥ 1/100 lo que hay que mirar."""
    from nextbrick_cad.dxf import COLOR_VEREDICTO

    doc = demo.doc("dibujado")
    x0, y0, x1, y1 = (float(v) for v in estado(doc)["zona"].strip("()").split())
    alto_visible = max(y1 - y0, (x1 - x0) * 9 / 16)  # pantalla 16:9
    textos = [t for t in doc.modelspace().query("TEXT") if t.dxf.layer == "NB-NOTA"]
    veredicto = [t for t in textos if t.dxf.text == "CABE"][0]
    assert veredicto.dxf.height / alto_visible >= 1 / 30
    assert veredicto.dxf.color == COLOR_VEREDICTO["cabe"]  # el veredicto en su color
    renglones = [t for t in textos if t.dxf.text[:2] in ("× ", "! ", "+ ", "? ")]
    assert renglones and all(t.dxf.height / alto_visible >= 1 / 100 for t in renglones)


def test_nbdetalle_muestra_y_oculta_el_detalle(demo):
    """NBDETALLE enciende la capa NB-DETALLE e imprime cada chequeo con su fuente; otra vez, la apaga."""
    assert demo.doc("detalle").layers.get("NB-DETALLE").is_on()
    assert demo.doc("sin_detalle").layers.get("NB-DETALLE").is_off()
    t = demo.pasos["detalle"]
    assert "Fuente:" in t and "[cumple]" in t and "Antejardín" in t and "detalle a la vista" in t
    assert "detalle oculto" in demo.pasos["sin_detalle"]
    assert conteo(demo.doc("detalle")) == conteo(demo.doc("sin_detalle"))  # no dibuja ni borra nada


# --------------------------------------------------------------------------- sesión 2: lotes, VIT y régimen


@pytest.fixture(scope="module")
def lotes(tmp_path_factory) -> Sesion:
    pasos = [
        ("general", ["NBDIBUJA", VIT, "lo-barnechea-02", "General"]),
        ("art629", ["NBREGIMEN"]),
        ("otro_lote", ["NBLOTE", "puerto-varas-02"]),
        ("otra_vit", ["NBVIT", "promet-1-piso"]),
    ]
    return correr_sesion(_carpeta(tmp_path_factory, "lotes"), pasos)


def test_lote_que_no_cabe(lotes):
    sin_errores_lisp(lotes.salida)
    ev = nativo("lo-barnechea-02", "general")
    comprobar_dibujo(lotes.doc("general"), ev, "lo-barnechea-02")
    assert ev.veredicto == "no_cabe" and conteo(lotes.doc("general"))[("HATCH", "NB-FALLA")] > 0
    assert "NO CABE" in lotes.pasos["general"]


def test_regimen_art_629_en_el_mismo_lugar(lotes):
    g = nativo("lo-barnechea-02", "general").emplazamiento
    ev = nativo("lo-barnechea-02", "art_6_2_9", Posicion(*g.origen, g.rotacion_grados))
    e = estado(lotes.doc("art629"))
    assert e["regimen"] == "art_6_2_9" and e["veredicto"] == ev.veredicto


def test_nblote_lote_girado(lotes):
    ev = nativo("puerto-varas-02", "art_6_2_9")
    comprobar_dibujo(lotes.doc("otro_lote"), ev, "puerto-varas-02")


def test_nbvit_otra_vivienda(lotes):
    ev = nativo("puerto-varas-02", "art_6_2_9", vit="promet-1-piso")
    comprobar_dibujo(lotes.doc("otra_vit"), ev, "puerto-varas-02")
    assert estado(lotes.doc("otra_vit"))["vit"] == "promet-1-piso"


# --------------------------------------------------------------------------- sesión 3: errores del usuario


@pytest.fixture(scope="module")
def bordes(tmp_path_factory) -> Sesion:
    carpeta = _carpeta(tmp_path_factory, "bordes")
    vacia = carpeta / "sin-puente"
    vacia.mkdir(exist_ok=True)
    sel = _huella_sel()
    cinco = ("(progn (setq nbt (ssname " + sel + " 0) nbp (mapcar 'cdr (vl-remove-if-not '(lambda (x) (= 10 (car x)))"
             " (entget nbt)))) (entdel nbt) (entmake (append (list '(0 . \"LWPOLYLINE\") '(100 . \"AcDbEntity\")"
             " '(8 . \"NB-HUELLA\") '(100 . \"AcDbPolyline\") (cons 90 (1+ (length nbp))) '(70 . 1)) (list (cons 10"
             " (car nbp)) (cons 10 (mapcar '(lambda (a b) (/ (+ a b) 2.0)) (car nbp) (cadr nbp)))) (mapcar '(lambda"
             " (p) (cons 10 p)) (cdr nbp)))))")
    pasos = [
        ("vacio", ["NBVERIFICA"]),
        ("dibujado", ["NBDIBUJA", VIT, "el-quisco-01", "General"]),
        # COPY de la casa (con el grupo, copia polilínea, achurado y textos); luego se borra lo copiado
        ("copiada", ["(setq nbm (entlast))", f"(command \"_.COPY\" {sel} \"\" '(0 0 0) '(40 0 0))",
                     "NBVERIFICA"]),
        ("abierta", ["(progn (setq e nbm) (while (setq e (entnext e)) (entdel e)) (princ))",
                     f"(progn (setq nbt (ssname {sel} 0) nbd (entget nbt)) "
                     "(entmod (subst '(70 . 0) (assoc 70 nbd) nbd)))",
                     "NBVERIFICA"]),
        ("cinco", ["(progn (setq nbd (entget nbt)) (entmod (subst '(70 . 1) (assoc 70 nbd) nbd)))", cinco,
                   "NBVERIFICA"]),
        ("lineas", [f"(command \"_.EXPLODE\" (ssname {sel} 0))", "NBVERIFICA"]),
        ("sin_casa", ["(command \"_.ERASE\" (ssget \"_X\" '((8 . \"NB-HUELLA\"))) \"\")", "NBVERIFICA"]),
        ("mejor_sin_casa", ["NBMEJOR"]),
        ("sin_puente", [f"(setq nb:*carpeta* {accore.lisp_ruta(vacia)} nb:*espera-sin-puente-s* 2)", "NBVERIFICA"]),
        ("nbrun_vacio", [f"(setq nb:*carpeta* {accore.lisp_ruta(carpeta / 'ipc')})", "NBRUN"]),
    ]
    return correr_sesion(carpeta, pasos)


def test_bordes_sin_errores_de_lisp(bordes):
    sin_errores_lisp(bordes.salida)


def test_verificar_sin_dibujo(bordes):
    assert "no encuentro la vivienda" in bordes.pasos["vacio"] and "NBDIBUJA" in bordes.pasos["vacio"]


def test_casa_copiada(bordes):
    assert "hay 2 polilíneas cerradas en NB-HUELLA" in bordes.pasos["copiada"]
    assert "consultando el motor" not in bordes.pasos["copiada"]


def test_casa_abierta(bordes):
    assert "está abierta" in bordes.pasos["abierta"] and "PEDIT" in bordes.pasos["abierta"]


def test_casa_con_otro_numero_de_vertices(bordes):
    t = bordes.pasos["cinco"]
    assert "NextBrick [general]" in t and "5 vértices" in t


def test_casa_en_lineas_sueltas(bordes):
    assert "líneas o polilíneas antiguas" in bordes.pasos["lineas"]


def test_casa_borrada_y_nbmejor(bordes):
    assert "no encuentro la vivienda" in bordes.pasos["sin_casa"] and "NBMEJOR" in bordes.pasos["sin_casa"]
    comprobar_dibujo(bordes.doc("mejor_sin_casa"), nativo("el-quisco-01", "general"), "el-quisco-01")


def test_sin_puente_mensaje_claro(bordes):
    t = bordes.pasos["sin_puente"]
    assert "el motor no respondió en 2 s" in t and "uv run python autocad/puente.py" in t
    assert not list((bordes.carpeta / "sin-puente").glob("req-*.json"))  # no deja el pedido colgando


def test_nbrun_sin_pedidos(bordes):
    assert "no hay pedidos pendientes" in bordes.pasos["nbrun_vacio"]


# --------------------------------------------------------------------------- sesión 4: el agente (MCP)


@pytest.fixture(scope="module")
def agente(tmp_path_factory) -> Sesion:
    def pedido_del_agente(ipc: Path):  # lo que hace autocad_dibujar del MCP antes de que AutoCAD abra
        os.environ["NEXTBRICK_AUTOCAD_DIR"] = str(ipc)
        try:
            M.dejar_pendiente("dibujar", VIT, "lo-barnechea-01", "general")
        finally:
            del os.environ["NEXTBRICK_AUTOCAD_DIR"]

    escribir = ('(progn (setq f (open (nb:ruta "pendiente.lsp") "w")) (write-line "(\\"{}\\" \\"{}\\")" f) '
                "(close f))")
    pasos = [
        ("dibujar", ["NBRUN"]),
        ("verificar", [escribir.format("verificar", "p-verificar"), "NBRUN"]),
        ("leer", [escribir.format("leer", "p-leer"), "NBRUN"]),
    ]
    return correr_sesion(_carpeta(tmp_path_factory, "agente"), pasos, antes=pedido_del_agente)


def test_agente_nbrun_ejecuta_el_pedido(agente):
    sin_errores_lisp(agente.salida)
    assert "pedido pendiente (app web o agente): dibujar" in agente.pasos["dibujar"]
    comprobar_dibujo(agente.doc("dibujar"), nativo("lo-barnechea-01", "general"), "lo-barnechea-01")
    assert "pedido pendiente (app web o agente): verificar" in agente.pasos["verificar"]
    assert not (agente.carpeta / "ipc" / "pendiente.lsp").exists()


def test_agente_recibe_la_huella(agente):
    u = json.loads((agente.carpeta / "ipc" / "ultimo.json").read_text(encoding="utf-8"))
    assert u["pendiente"] == "p-leer" and u["accion"] == "leer"
    ev = nativo("lo-barnechea-01", "general")
    assert u["area_m2"] == pytest.approx(ev.emplazamiento.huella.area, abs=1e-3)
    assert igual([tuple(p) for p in u["huella"]], list(ev.emplazamiento.huella.exterior.coords))
    acciones = [ln.split()[1] for ln in agente.registro  # «hh:mm:ss  acción …»
                if len(ln.split()) > 1 and ln.split()[1] in ("dibujar", "verificar", "leer")]
    assert acciones == ["dibujar", "verificar", "leer"], agente.registro


# --------------------------------------------------------------------------- el perfil del usuario


def _sha(p: Path) -> str | None:
    return hashlib.sha1(p.read_bytes()).hexdigest() if p.exists() else None


@pytest.fixture(scope="module", autouse=True)
def perfil_antes() -> str | None:
    return _sha(PERFIL_USUARIO)  # autouse: se toma antes de abrir cualquier sesión


def test_no_toca_el_perfil_de_autocad_del_usuario(perfil_antes, demo, lotes, bordes, agente):
    """Las sesiones usan /isolate: lo que cambian queda en su carpeta, no en el AutoCAD del usuario."""
    for s in (demo, lotes, bordes, agente):
        assert any((s.carpeta / "perfil-aislado").rglob("*")), "AcCoreConsole no usó el perfil aislado"
    if _sha(PERFIL_USUARIO) != perfil_antes:
        abierto = subprocess.run(["pgrep", "-f", "AutoCAD 2027.app/Contents/MacOS"], capture_output=True).returncode == 0
        if abierto:  # AutoCAD con ventana escribe su propio perfil: no se puede atribuir el cambio
            pytest.skip("el perfil cambió, pero AutoCAD (con ventana) está abierto y también lo escribe")
        pytest.fail("el perfil de AutoCAD del usuario cambió durante las pruebas")
