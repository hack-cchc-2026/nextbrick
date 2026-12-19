"""NBDEMO y NBESCUCHA en AutoCAD de verdad (AcCoreConsole, sin ventana), comparados con el motor.

- NBDEMO: el guion recorre las 9 escenas con Enter (y en «Hazlo tú» mueve la casa 3 m con NBMUEVE: I, Enter,
  Enter, y A para seguir); S sale de la demo desde cualquier escena, también desde «Hazlo tú»; cada escena (y cada paso de «Hazlo tú») queda guardada en un DXF (nb:*demo-dxf*) y se lee con
  ezdxf: veredicto, franja, miniaturas.
- NBESCUCHA: AutoCAD escucha mientras este proceso hace dos pedidos por HTTP (como la app web) y una
  verificación; los tres se dibujan solos, sin NBRUN.

Cada sesión usa su propia carpeta de intercambio y un puerto libre: nunca ~/nextbrick-cad ni el 8765.
Con NEXTBRICK_ACCORE_SALIDA=<carpeta> los DXF quedan ahí (para mirarlos o renderizarlos).
"""

from __future__ import annotations

import collections
import json
import re
import threading
import time
import urllib.request

import ezdxf
import pytest
from ezdxf import bbox
from nextbrick_cad import servicios as S
from nextbrick_cad.datos import cargar_datos
from nextbrick_cad.emplazar import Posicion

import accore
import demo as D
import puente as P
import servidor_local as SL
from test_accoreconsole import (CARGADO, LSP, VIT, _carpeta, conteo, correr_sesion, esperado, estado, igual, nativo,
                                poligono, sin_errores_lisp)

pytestmark = pytest.mark.skipif(not accore.disponible(), reason="AutoCAD 2027 para Mac no está instalado")

TOTAL = len(D.ESCENAS)
FASES = [(n, f) for n, e in enumerate(D.ESCENAS, 1) for f in range(1, D.FASES.get(e.tipo, 1) + 1)]


def _en_demo(doc) -> list:
    return [e for e in doc.modelspace() if e.dxf.layer == D.CAPA_DEMO]


def _textos(doc) -> str:
    return "\n".join(e.dxf.text if e.dxftype() == "TEXT" else e.text for e in _en_demo(doc)
                     if e.dxftype() in ("TEXT", "MTEXT"))


# --------------------------------------------------------------------------- NBDEMO


@pytest.fixture(scope="module")
def guiada(tmp_path_factory):
    carpeta = _carpeta(tmp_path_factory, "guiada")
    escenas = carpeta / "escenas"
    escenas.mkdir(exist_ok=True)
    for f in escenas.glob("*.dxf"):
        f.unlink()
    enters = [""] * 3 + ["I", "", "", "A"] + [""] * 7  # 1→2→3→4 · «Hazlo tú»: 3 pasos a la izquierda · 4b→5→…→9→fin
    pasos = [
        ("antes", ["NBDIBUJA", VIT, "el-quisco-01", "General"]),
        ("demo", [f"(setq nb:*demo-dxf* {accore.lisp_ruta(escenas)})", "NBDEMO", "", *enters,
                  "(setq nb:*demo-dxf* nil)"]),
        ("salto", ["NBDEMO", "5", "S"]),  # otra vez, directo a la escena 5, y salir
        ("retorno", ["_.UNDO", "_B"]),  # DESHACER Retorno: vuelve a antes de esa última demo
        ("sale_en_4", ["NBDEMO", "4", "I", "S"]),  # en «Hazlo tú», un paso y S: sale de la demo
    ]
    s = correr_sesion(carpeta, pasos)
    s.escenas = {(n, f): escenas / f"escena-{n}-{f}.dxf" for n, f in FASES}
    return s


def test_demo_sin_errores(guiada):
    sin_errores_lisp(guiada.salida)
    assert CARGADO in guiada.salida
    t = guiada.pasos["demo"]
    for n, f in FASES:
        assert f"[{n}/{TOTAL}]" in t
    assert "fin de la demo" in t and "algo falló" not in t


def test_cada_escena_con_el_veredicto_del_motor(guiada):
    auto = nativo("el-quisco-01", "general").emplazamiento
    lb = nativo("lo-barnechea-02", "general").emplazamiento
    motor = {
        (1, 1): nativo("el-quisco-01", "general"),
        (2, 1): nativo("el-quisco-01", "general", Posicion(auto.origen[0] - 4, auto.origen[1], auto.rotacion_grados)),
        (3, 1): nativo("el-quisco-01", "general"),
        (4, 2): nativo("el-quisco-01", "general", Posicion(auto.origen[0] - 3, auto.origen[1], auto.rotacion_grados)),
        (5, 1): nativo("lo-barnechea-02", "general"),
        (6, 1): nativo("lo-barnechea-02", "art_6_2_9", Posicion(*lb.origen, lb.rotacion_grados)),
        (7, 2): nativo("nueva-imperial-02", "general"),
        (8, 1): nativo("lo-barnechea-04", "general", vit="baumax-edificio-5p"),
    }
    assert [motor[k].veredicto for k in ((1, 1), (2, 1), (3, 1), (5, 1), (6, 1))] == [
        "cabe", "no_cabe", "cabe", "no_cabe", "cabe_sujeto_a_confirmacion"]
    for clave, ev in motor.items():
        doc = ezdxf.readfile(guiada.escenas[clave])
        e = estado(doc)
        v = ev.verificacion
        assert (e["vit"], e["lote"], e["regimen"], e["veredicto"]) == (v.vit.id, v.lote.id, ev.regimen,
                                                                      ev.veredicto), clave
        if clave in ((1, 1), (3, 1), (5, 1), (7, 2)):  # dibujadas por el motor: la lámina entera, igual
            assert collections.Counter({k: n for k, n in conteo(doc).items() if k[1] != D.CAPA_DEMO}) == esperado(ev)
        _, huella = poligono(doc, "NB-HUELLA")
        assert igual(huella, list(ev.emplazamiento.huella.exterior.coords)), clave


def test_hazlo_tu_con_nbmueve(guiada):
    """«Hazlo tú»: cada paso (I, Enter, Enter) se verifica en el momento y la franja de la escena se queda."""
    auto = nativo("el-quisco-01", "general").emplazamiento
    t = guiada.pasos["demo"]
    assert ("Mover la vivienda (A sigue la demo, S sale): [Izquierda/Derecha/Fondo/Calle/Girar/Paso/Mejor/cLic/"
            "Avanzar/Salir] <Avanzar>: I") in t
    for k, veredicto in ((1, "cabe"), (2, "cabe"), (3, "no_cabe")):
        doc = ezdxf.readfile(guiada.carpeta / "escenas" / f"mover-{k}.dxf")
        ev = nativo("el-quisco-01", "general", Posicion(auto.origen[0] - k, auto.origen[1], auto.rotacion_grados))
        assert estado(doc)["veredicto"] == ev.veredicto == veredicto, k
        _, huella = poligono(doc, "NB-HUELLA")
        assert igual(huella, list(ev.emplazamiento.huella.exterior.coords)), k
        assert f"ESCENA 4 DE {TOTAL}" in _textos(doc), k  # la franja de «Hazlo tú» sigue arriba
    assert "NO CABE · distancia a los vecinos: a 3,21 m; mín. 4 m" in t


def test_cada_escena_con_su_franja_sobre_la_lamina(guiada):
    for n, f in FASES:
        doc = ezdxf.readfile(guiada.escenas[(n, f)])
        textos = _textos(doc)
        assert f"ESCENA {n} DE {TOTAL}" in textos, (n, f)
        if (n, f) == (7, 1):
            continue  # la hoja de miniaturas va al lado de la lámina
        marco = [e for e in _en_demo(doc) if e.dxftype() in ("LWPOLYLINE", "HATCH")]
        lamina = [e for e in doc.modelspace() if e.dxf.layer.startswith("NB-")
                  and e.dxf.layer not in (D.CAPA_DEMO, "NB-DETALLE")]
        bm, bl = bbox.extents(marco, fast=True), bbox.extents(lamina, fast=True)
        assert bm.extmin.y > bl.extmax.y, (n, f)  # arriba, sin pisar la lámina
        assert bm.extmin.x >= bl.extmin.x - 1 and bm.extmax.x <= bl.extmax.x + 1, (n, f)


def test_textos_de_las_escenas(guiada):
    def t(clave):
        return re.sub(r"\s+", " ", _textos(ezdxf.readfile(guiada.escenas[clave])))

    assert "a 2,21 m; mín. 4 m" in t((2, 1)) and "NO CABE" in t((2, 1))
    assert "lote de ejemplo, ficticio" in t((1, 1)) and "lote real" not in t((1, 1))
    assert "sitio mapeado en OpenStreetMap" in t((8, 1)) and "predio" not in t((8, 1))
    assert "SUJETO A CONFIRMAR" in t((6, 1))
    for x in D.NO_REVISADO:
        assert x["corto"] in t((9, 1))


def test_escena_de_miniaturas(guiada):
    doc = ezdxf.readfile(guiada.escenas[(7, 1)])
    res = S.comparar_lotes(cargar_datos(), VIT, regimen="general")
    cabeceras = [e.dxf.text for e in _en_demo(doc) if e.dxftype() == "TEXT" and re.match(r"^\d+\. ", e.dxf.text)]
    assert len(cabeceras) == len(res["filas"]) == len(cargar_datos().lotes())
    assert [int(c.split(".")[0]) for c in cabeceras] == sorted(f["posicion"] for f in res["filas"])
    assert "Enter: la abre" in _textos(doc)
    # la lámina de la escena anterior sigue ahí, con su estado
    assert estado(doc)["lote"] == "lo-barnechea-02" and estado(doc)["regimen"] == "art_6_2_9"


def test_escena_del_detalle(guiada):
    doc = ezdxf.readfile(guiada.escenas[(9, 1)])
    assert doc.layers.get("NB-DETALLE").is_on()


def test_al_terminar_no_queda_la_franja(guiada):
    doc = guiada.doc("demo")
    assert not _en_demo(doc)
    e = estado(doc)
    assert (e["vit"], e["lote"]) == ("baumax-edificio-5p", "lo-barnechea-04")


def test_nbdemo_salta_a_una_escena_y_sale(guiada):
    t = guiada.pasos["salto"]
    assert f"[5/{TOTAL}]" in t and f"[6/{TOTAL}]" not in t and f"[1/{TOTAL}]" not in t
    doc = guiada.doc("salto")
    assert not _en_demo(doc) and estado(doc)["lote"] == "lo-barnechea-02"


def test_cada_linea_de_la_demo_dice_como_salir(guiada):
    t = guiada.pasos["demo"]
    lineas = [ln for ln in t.splitlines() if re.match(rf"^\[\d+/{TOTAL}\] ", ln)]
    assert len(lineas) >= TOTAL + 2  # 9 escenas, más la 4 y la 7 en dos tiempos
    for ln in lineas:
        assert "S sale" in ln or "Enter (o S) termina" in ln, ln
    assert sum("un número va a esa escena" in ln for ln in lineas) == 1
    assert all("(A sigue la demo, S sale)" in ln for ln in t.splitlines() if ln.startswith("Mover la vivienda"))


def test_s_en_hazlo_tu_sale_de_la_demo(guiada):
    t = guiada.pasos["sale_en_4"]
    assert f"[4/{TOTAL}] Hazlo tú" in t and f"[5/{TOTAL}]" not in t and "Donde la dejó" not in t
    assert "fin de la demo" in t
    doc = guiada.doc("sale_en_4")
    assert not _en_demo(doc)  # la franja se fue
    auto = nativo("el-quisco-01", "general").emplazamiento
    ev = nativo("el-quisco-01", "general", Posicion(auto.origen[0] - 1, auto.origen[1], auto.rotacion_grados))
    assert igual(poligono(doc, "NB-HUELLA")[1], list(ev.emplazamiento.huella.exterior.coords))  # queda donde la dejó


def test_deshacer_retorno_vuelve_a_antes_de_la_demo(guiada):
    e = estado(guiada.doc("retorno"))
    assert (e["vit"], e["lote"]) == ("baumax-edificio-5p", "lo-barnechea-04")  # como quedó la primera demo


# --------------------------------------------------------------------------- NBESCUCHA + HTTP


@pytest.fixture(scope="module")
def escucha(tmp_path_factory):
    carpeta = _carpeta(tmp_path_factory, "escucha")
    ipc = carpeta / "ipc"
    ipc.mkdir(parents=True, exist_ok=True)
    for f in ipc.glob("*"):
        f.unlink()
    registro: list[str] = []
    pu = P.Puente(ipc, cargar_datos(), registro=registro.append, colores=False)
    parar = threading.Event()
    hilo = threading.Thread(target=pu.bucle, kwargs={"intervalo": 0.05, "parar": parar}, daemon=True)
    hilo.start()
    srv = SL.iniciar(pu, 0)  # un puerto libre, nunca el 8765
    base = f"http://127.0.0.1:{srv.server_address[1]}"

    def http(metodo, ruta, cuerpo=None):
        r = urllib.request.Request(base + ruta, method=metodo,
                                   data=None if cuerpo is None else json.dumps(cuerpo).encode(),
                                   headers={"Content-Type": "application/json", "Origin": "null"})
        with urllib.request.urlopen(r, timeout=5) as f:
            return json.loads(f.read())

    log: dict = {"pedidos": []}

    def app():
        t0 = time.time()
        while not pu.escuchando():
            if time.time() - t0 > 90:
                log["error"] = "AutoCAD no empezó a escuchar"
                return
            time.sleep(0.1)
        log["estado_inicial"] = http("GET", "/autocad/estado")
        for ruta, cuerpo in (("/autocad/dibujar", {"vit": VIT, "lote": "el-quisco-01"}),
                             ("/autocad/dibujar", {"vit": VIT, "lote": "lo-barnechea-02", "regimen": "art_6_2_9"}),
                             ("/autocad/verificar", {})):
            r = http("POST", ruta, cuerpo)
            t1 = time.time()
            while True:
                e = http("GET", f"/autocad/pendiente/{r['pendiente_id']}")
                if e["estado"] != "pendiente" or time.time() - t1 > 30:
                    break
                time.sleep(0.1)
            log["pedidos"].append((r, e, round(time.time() - t1, 2)))
        log["estado_final"] = http("GET", "/autocad/estado")
        P.dejar_pendiente(ipc, "fin-escucha")

    conductor = threading.Thread(target=app, daemon=True)
    conductor.start()
    pu_v = nativo("puerto-varas-02", "general").emplazamiento
    lineas = [f'(setvar "TRUSTEDPATHS" {accore.lisp_ruta(LSP.parent)})', f"(setq nb:*carpeta* {accore.lisp_ruta(ipc)})",
              f"(load {accore.lisp_ruta(LSP)})", "(setq nb:*escucha-max-s* 120)", "NBESCUCHA",
              accore.dxfout(carpeta / "escucha.dxf"),
              # un lote de esquina (dos calles), movido a mano y verificado
              "NBDIBUJA", VIT, "puerto-varas-02", "General", '(setvar "OSMODE" 0)',
              "(command \"_.MOVE\" (ssget \"_X\" '((8 . \"NB-HUELLA\"))) \"\" '(0 0 0) '(1.5 -1 0))",
              "NBVERIFICA", accore.dxfout(carpeta / "esquina.dxf")]
    try:
        salida = accore.correr(lineas, carpeta, timeout=300)
    finally:
        conductor.join(5)
        time.sleep(0.3)
        pu.revisar_hechos()
        parar.set()
        hilo.join(3)
        srv.shutdown()
        srv.server_close()
    (carpeta / "registro-puente.txt").write_text("\n".join(registro) + "\n", encoding="utf-8")
    return {"salida": salida, "log": log, "registro": registro, "carpeta": carpeta, "ipc": ipc,
            "esquina": nativo("puerto-varas-02", "general",
                              Posicion(pu_v.origen[0] + 1.5, pu_v.origen[1] - 1, pu_v.rotacion_grados))}


def test_nbescucha_dibuja_lo_que_pide_la_app(escucha):
    sin_errores_lisp(escucha["salida"])
    log = escucha["log"]
    assert "error" not in log, log
    assert log["estado_inicial"]["escuchando"] is True and log["estado_inicial"]["autocad_cargado"] is True
    estados = [e["estado"] for _, e, _ in log["pedidos"]]
    assert estados == ["dibujado", "dibujado", "dibujado"], log["pedidos"]
    assert all("NBESCUCHA" in r["instruccion"] for r, _, _ in log["pedidos"])
    assert all(dt < 10 for _, _, dt in log["pedidos"])
    (_, a, _), (_, b, _), (_, c, _) = log["pedidos"]
    assert (a["resultado"]["lote"], a["resultado"]["veredicto"]) == ("el-quisco-01", "cabe")
    assert (b["resultado"]["lote"], b["resultado"]["veredicto"]) == ("lo-barnechea-02", "cabe_sujeto_a_confirmacion")
    assert c["accion"] == "verificar" and c["resultado"]["lote"] == "lo-barnechea-02"
    u = log["estado_final"]["ultimo"]
    assert (u["lote"], u["regimen"], u["veredicto"], u["dibujado"]) == (
        "lo-barnechea-02", "art_6_2_9", "cabe_sujeto_a_confirmacion", True)
    assert "dejé de escuchar a la app (3 pedido(s) atendidos)" in escucha["salida"]
    assert not (escucha["ipc"] / "escucha.txt").exists()  # al salir se borra el latido
    e = estado(ezdxf.readfile(escucha["carpeta"] / "escucha.dxf"))
    assert (e["lote"], e["regimen"]) == ("lo-barnechea-02", "art_6_2_9")


def test_lote_de_esquina_verificado_en_autocad(escucha):
    ev = escucha["esquina"]
    e = estado(ezdxf.readfile(escucha["carpeta"] / "esquina.dxf"))
    assert (e["lote"], e["veredicto"]) == ("puerto-varas-02", ev.veredicto)
    assert "es de esquina" not in escucha["salida"]
