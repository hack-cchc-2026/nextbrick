"""NBMUEVE en AutoCAD de verdad (AcCoreConsole, sin ventana), comparado con el motor.

- La casa por pasos en El Quisco: 4 pasos a la izquierda (Enter repite), U vuelve un paso, Mejor, Girar, Paso
  (0,5 y 1.5), los alias MOVEBUILDING y NBMOVER, un clic, el zoom del usuario y DESHACER Retorno.
- Los errores: sin dibujo, sin casa, casa copiada, puente apagado o mudo.
- Lotes girados y de esquina (las direcciones siguen el frente) y POST /autocad/mover con AutoCAD en NBESCUCHA.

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
from pathlib import Path

import ezdxf
import pytest
from nextbrick_cad.datos import cargar_datos
from nextbrick_cad.emplazar import Posicion
from shapely import affinity
from shapely.geometry import Point, Polygon

import accore
import mover as MV
import puente as P
import servidor_local as SL
from test_accoreconsole import (LSP, VIT, _carpeta, comprobar_dibujo, conteo, correr_sesion, estado, igual, nativo,
                                poligono, sin_errores_lisp)

pytestmark = pytest.mark.skipif(not accore.disponible(), reason="AutoCAD 2027 para Mac no está instalado")

PROMPT = "Mover la vivienda (S sale): [Izquierda/Derecha/Fondo/Calle/Girar/Paso/Mejor/cLic/Salir] <"
SEL = "(ssget \"_X\" '((0 . \"LWPOLYLINE\") (8 . \"NB-HUELLA\")))"


def corrida(lote: str, dx: float = 0.0, dy: float = 0.0, regimen: str = "general"):
    """El motor con la casa donde la pone él, corrida (dx, dy) metros en el dibujo."""
    e = nativo(lote, regimen).emplazamiento
    return nativo(lote, regimen, Posicion(e.origen[0] + dx, e.origen[1] + dy, e.rotacion_grados))


def centro(doc) -> tuple[float, float]:
    _, h = poligono(doc, "NB-HUELLA")
    c = Polygon(h).centroid
    return (c.x, c.y)


def vista(doc) -> tuple[float, float, float]:
    vp = doc.viewports.get("*Active")[0]
    return (round(vp.dxf.center.x, 3), round(vp.dxf.center.y, 3), round(vp.dxf.height, 3))


def lineas_veredicto(texto: str) -> list[str]:
    """Las líneas que imprime cada paso (lo que sigue al prompt). AcCoreConsole a veces agrega un «.» suyo (un
    latido, también al arrancar) al final de una línea: se quita."""
    return [ln.rstrip(".") for ln in texto.splitlines() if re.match(r"^(NO CABE|CABE|FALTAN DATOS)", ln)]


# --------------------------------------------------------------------------- sesión 1: la casa por pasos


@pytest.fixture(scope="module")
def mueve(tmp_path_factory):
    pasos = [
        ("dibujado", ["NBDIBUJA", VIT, "el-quisco-01", "General"]),
        ("izq4", ["NBMUEVE", "I", "", "", "", "S"]),  # Enter repite la última dirección
        # U justo después (en un guion, cada línea LISP también es un paso de deshacer): vuelve UN paso
        ("u_uno", ["NBMUEVE", "D", "D", "S", "_.U"]),  # -4 → -3 → -2, U → -3
        ("u_dos", ["NBMUEVE", "D", "D", "S", "_.U", "_.U"]),  # -3 → -2 → -1, U, U → -3
        ("mejor", ["NBMUEVE", "M", "S"]),
        ("girar", ["NBMUEVE", "G", "S"]),
        ("paso", ["NBMUEVE", "G", "G", "G", "P", "0,5", "F", "P", "1.5", "F", "", "S"]),  # +0,5 +1,5 +1,5 al fondo
        ("alias", ["MOVEBUILDING", "P", "1", "C", "S", "NBMOVER", "C", "S"]),  # 2 × 1 m hacia la calle
        ("clic", ["NBMUEVE", "L", "12,10", "S"]),  # el centro de la casa va al punto (12, 10)
        # el zoom del usuario: con la casa a la vista no cambia; si la casa se sale, se encuadra la lámina
        ("zoom_usuario", ["(command \"_.ZOOM\" \"_W\" '(0 0) '(20 32))", "NBMUEVE", "M", "F", "S"]),
        ("fuera", ["NBMUEVE", "P", "30", "I", "S"]),  # sale del lote y de la vista
        ("retorno", ["NBMUEVE", "P", "1", "M", "I", "I", "S", "_.UNDO", "_B"]),  # DESHACER Retorno: todo NBMUEVE
    ]
    return correr_sesion(_carpeta(tmp_path_factory, "mueve"), pasos)


def test_mueve_sin_errores(mueve):
    sin_errores_lisp(mueve.salida)
    assert "algo falló" not in mueve.salida and "cancelado" not in mueve.salida


def test_cuatro_pasos_a_la_izquierda_con_enter(mueve):
    ev = corrida("el-quisco-01", -4)
    doc = mueve.doc("izq4")
    comprobar_dibujo(doc, ev, "el-quisco-01")  # casa, lote, cotas, fallas, grupo, marca XDATA, estado: lo del motor
    assert ev.veredicto == "no_cabe" and conteo(doc)[("HATCH", "NB-FALLA")] > 0
    t = mueve.pasos["izq4"]
    assert t.count(PROMPT + "Izquierda>: ") == 5
    assert lineas_veredicto(t) == [
        "CABE · a 5,21 m del vecino más cercano (mín. 4 m)",
        "CABE · a 4,21 m del vecino más cercano (mín. 4 m)",
        "NO CABE · distancia a los vecinos: a 3,21 m; mín. 4 m · quedó a 3 m a la izquierda de la mejor posición",
        "NO CABE · distancia a los vecinos: a 2,21 m; mín. 4 m; también rasantes · quedó a 4 m a la izquierda de la "
        "mejor posición"]
    assert "consultando el motor" not in t and "[no cumple]" not in t  # una sola línea por paso
    assert "U deshace el último paso" in t
    assert sum(" mover " in r and "1 m a la izquierda en el-quisco-01" in r for r in mueve.registro) >= 4


def test_nbmueve_dice_como_parte_y_que_cambio(mueve):
    """Al entrar: el veredicto de partida y si cabe en alguna posición. En cada paso: qué cambió (lo recalcula el
    motor) y la franja NB-MUEVE en la lámina, que no se cuenta como parte de la lámina."""
    t = mueve.pasos["izq4"]
    assert "NextBrick: Así está ahora: CABE · a 6,21 m del vecino más cercano (mín. 4 m)." in t
    assert "NextBrick: Cabe donde está; en cada paso el motor la vuelve a verificar." in t
    assert "antes → ahora: distancia a los vecinos 4,21 m → 3,21 m (mín. 4 m) · ya no cumple" in t
    assert t.count("antes → ahora: ") == 4
    franja = [e.dxf.text for e in mueve.doc("izq4").modelspace().query("TEXT") if e.dxf.layer == "NB-MUEVE"]
    assert franja == ["NBMUEVE · 1 m a la izquierda · NO CABE · rasantes: permite 8,82 m → 6,07 m (la casa: 8,21 m) · "
                      "ya no cumple; distancia a los vecinos 3,21 m → 2,21 m (mín. 4 m) · no cumple"]


def test_mover_no_cambia_el_zoom(mueve):
    assert vista(mueve.doc("izq4")) == vista(mueve.doc("dibujado"))


def test_u_vuelve_un_paso(mueve):
    for paso in ("u_uno", "u_dos"):
        ev = corrida("el-quisco-01", -3)
        doc = mueve.doc(paso)
        _, h = poligono(doc, "NB-HUELLA")
        assert igual(h, list(ev.emplazamiento.huella.exterior.coords)), paso
        assert estado(doc)["veredicto"] == ev.veredicto == "no_cabe", paso
        assert doc.groups.get("NB_VIVIENDA") is not None and poligono(doc, "NB-HUELLA")[0].has_xdata("NEXTBRICK")


def test_mejor_la_devuelve(mueve):
    comprobar_dibujo(mueve.doc("mejor"), nativo("el-quisco-01", "general"), "el-quisco-01")
    assert lineas_veredicto(mueve.pasos["mejor"]) == [
        "CABE · a 6,21 m del vecino más cercano (mín. 4 m) · el motor la movió 3 m hasta la mejor posición"]


def test_girar_en_torno_al_centro(mueve):
    auto = nativo("el-quisco-01", "general").emplazamiento
    o = affinity.rotate(Point(auto.origen), 90, origin=auto.huella.centroid)
    ev = nativo("el-quisco-01", "general", Posicion(o.x, o.y, auto.rotacion_grados + 90))
    doc = mueve.doc("girar")
    _, h = poligono(doc, "NB-HUELLA")
    assert igual(h, list(ev.emplazamiento.huella.exterior.coords))
    assert estado(doc)["veredicto"] == ev.veredicto
    assert PROMPT + "Girar>: S" in mueve.pasos["girar"]  # Enter repetiría el giro


def test_cambiar_el_paso_con_coma_o_punto(mueve):
    doc = mueve.doc("paso")
    ev = corrida("el-quisco-01", 0, 3.5)
    _, h = poligono(doc, "NB-HUELLA")
    assert igual(h, list(ev.emplazamiento.huella.exterior.coords))
    assert estado(doc)["veredicto"] == ev.veredicto
    t = mueve.pasos["paso"]
    assert "cada paso mueve la casa 0,5 m." in t and "cada paso mueve la casa 1,5 m." in t


def test_alias(mueve):
    ev = corrida("el-quisco-01", 0, 1.5)
    _, h = poligono(mueve.doc("alias"), "NB-HUELLA")
    assert igual(h, list(ev.emplazamiento.huella.exterior.coords))
    assert mueve.pasos["alias"].count("cada paso mueve la casa") >= 2


def test_clic_lleva_el_centro_ahi(mueve):
    assert centro(mueve.doc("clic")) == pytest.approx((12, 10), abs=1e-3)
    assert "Haga clic donde quiere el centro de la casa" in mueve.pasos["clic"]


def test_zoom_del_usuario_y_casa_fuera_de_la_vista(mueve):
    z = mueve.doc("zoom_usuario")
    assert vista(z) == pytest.approx((10, 16, 32), abs=0.01)  # la casa siguió a la vista: el zoom del usuario
    doc = mueve.doc("fuera")
    zona = [float(v) for v in estado(doc)["zona"].strip("()").split()]
    cx, cy, alto = vista(doc)
    assert (cx, cy) == pytest.approx(((zona[0] + zona[2]) / 2, (zona[1] + zona[3]) / 2), abs=0.01)  # la lámina
    t = mueve.pasos["fuera"]
    linea = lineas_veredicto(t)[-1]
    assert linea.startswith("NO CABE · dentro del lote:") and "fuera del lote" in linea
    assert linea.endswith("«Mejor» la devuelve")


def test_deshacer_retorno_vuelve_a_antes_de_nbmueve(mueve):
    antes, despues = mueve.doc("fuera"), mueve.doc("retorno")
    assert estado(despues) == estado(antes)
    assert igual(poligono(despues, "NB-HUELLA")[1], poligono(antes, "NB-HUELLA")[1])
    assert conteo(despues) == conteo(antes)


# --------------------------------------------------------------------------- sesión 2: errores


@pytest.fixture(scope="module")
def errores(tmp_path_factory):
    carpeta = _carpeta(tmp_path_factory, "mueve-errores")
    apagado, mudo = carpeta / "sin-puente", carpeta / "puente-mudo"
    for c in (apagado, mudo):
        c.mkdir(exist_ok=True)
        for f in c.glob("*"):
            f.unlink()
    pasos = [
        ("vacio", ["NBMUEVE"]),
        ("dibujado", ["NBDIBUJA", VIT, "el-quisco-01", "General"]),
        ("sin_casa", ["(command \"_.ERASE\" (ssget \"_X\" '((8 . \"NB-HUELLA\"))) \"\")", "NBMUEVE", "I", "M", "S"]),
        ("copiada", [f"(command \"_.COPY\" {SEL} \"\" '(0 0 0) '(40 0 0))", "NBMUEVE", "I", "M", "S"]),
        ("sin_puente", [f"(setq nb:*carpeta* {accore.lisp_ruta(apagado)})", "NBMUEVE"]),
        # el puente da señales pero no contesta: el paso espera 2 s, lo dice y NBMUEVE termina solo
        ("puente_mudo", [f"(setq nb:*carpeta* {accore.lisp_ruta(mudo)} nb:*espera-s* 2)",
                         '(nb:escribir (nb:ruta "puente.txt") (rtos (getvar "CDATE") 2 6))', "NBMUEVE", "I"]),
    ]
    s = correr_sesion(carpeta, pasos)
    s.apagado, s.mudo = apagado, mudo
    return s


def test_errores_sin_errores_de_lisp(errores):
    sin_errores_lisp(errores.salida)


def test_sin_dibujo(errores):
    t = errores.pasos["vacio"]
    assert "Primero dibuje con NBDIBUJA" in t and "Mover la vivienda" not in t


def test_sin_casa_mejor_la_pone(errores):
    t = errores.pasos["sin_casa"]
    assert "no encuentro la vivienda" in t and "M (Mejor) pone la casa donde mejor cumple" in t
    assert lineas_veredicto(t) == ["CABE · a 6,21 m del vecino más cercano (mín. 4 m) · el motor la puso en la mejor "
                                   "posición"]
    comprobar_dibujo(errores.doc("sin_casa"), nativo("el-quisco-01", "general"), "el-quisco-01")


def test_casa_copiada(errores):
    t = errores.pasos["copiada"]
    assert "hay 2 polilíneas cerradas en NB-HUELLA" in t and "M (Mejor)" in t
    poligono(errores.doc("copiada"), "NB-HUELLA")  # Mejor redibuja: queda una sola casa


def test_puente_apagado(errores):
    t = errores.pasos["sin_puente"]
    assert "el puente no da señales" in t and "uv run python autocad/puente.py" in t and "Mover la vivienda" not in t
    assert not list(errores.apagado.glob("req-*.json"))


def test_puente_mudo_termina_solo(errores):
    t = errores.pasos["puente_mudo"]
    assert "el motor no respondió en 2 s" in t and t.count("Mover la vivienda") == 1
    assert not list(errores.mudo.glob("req-*.json"))  # no deja el pedido colgando


# --------------------------------------------------------------------------- sesión 3: lotes girados, esquina y la app


@pytest.fixture(scope="module")
def lotes(tmp_path_factory):
    carpeta = _carpeta(tmp_path_factory, "mueve-lotes")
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
        for ruta, cuerpo in (("/autocad/mover", {"direccion": "izquierda"}),  # nada dibujado todavía
                             ("/autocad/dibujar", {"vit": VIT, "lote": "el-quisco-01"}),
                             ("/autocad/mover", {"direccion": "izquierda", "metros": 4}),
                             ("/autocad/mover", {"dx_m": 4, "dy_m": 0}),
                             ("/autocad/mover", {"mejor": True})):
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
    dxf = {k: carpeta / f"{k}.dxf" for k in ("escucha", "osm0", "osm_izq", "osm_fondo", "esq0", "esq_der")}
    lineas = [f'(setvar "TRUSTEDPATHS" {accore.lisp_ruta(LSP.parent)})', f"(setq nb:*carpeta* {accore.lisp_ruta(ipc)})",
              f"(load {accore.lisp_ruta(LSP)})", "(setq nb:*escucha-max-s* 120)", "NBESCUCHA",
              accore.dxfout(dxf["escucha"]),
              "NBDIBUJA", VIT, "lo-barnechea-04", "General", accore.dxfout(dxf["osm0"]),
              "NBMUEVE", "I", "S", accore.dxfout(dxf["osm_izq"]),
              "NBMUEVE", "F", "F", "S", accore.dxfout(dxf["osm_fondo"]),
              "NBDIBUJA", VIT, "puerto-varas-02", "General", accore.dxfout(dxf["esq0"]),
              "NBMUEVE", "D", "S", accore.dxfout(dxf["esq_der"])]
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
    return {"salida": salida, "log": log, "dxf": dxf, "registro": registro}


def _desplazamiento(antes: Path, despues: Path) -> tuple[float, float]:
    a, b = centro(ezdxf.readfile(antes)), centro(ezdxf.readfile(despues))
    return (b[0] - a[0], b[1] - a[1])


def test_lotes_sin_errores(lotes):
    sin_errores_lisp(lotes["salida"])


def test_lote_girado_las_direcciones_siguen_el_frente(lotes):
    """lo-barnechea-04 (sitio mapeado en OpenStreetMap): su frente va a -142°; izquierda y fondo salen de él."""
    lo = cargar_datos().lote("lo-barnechea-04")
    e = MV.ejes_del_lote(lo.poligono, lo.frente_arista)
    assert abs(e.izquierda[0]) < 0.9 and abs(e.izquierda[1]) < 0.9  # ni X ni Y del dibujo
    d = lotes["dxf"]
    assert _desplazamiento(d["osm0"], d["osm_izq"]) == pytest.approx(e.izquierda, abs=1e-3)
    assert _desplazamiento(d["osm_izq"], d["osm_fondo"]) == pytest.approx((2 * e.fondo[0], 2 * e.fondo[1]), abs=1e-3)
    dx, dy = e.izquierda[0] + 2 * e.fondo[0], e.izquierda[1] + 2 * e.fondo[1]
    ev = corrida("lo-barnechea-04", dx, dy)
    doc = ezdxf.readfile(d["osm_fondo"])
    assert estado(doc)["veredicto"] == ev.veredicto
    assert igual(poligono(doc, "NB-HUELLA")[1], list(ev.emplazamiento.huella.exterior.coords))


def test_lote_de_esquina_usa_el_frente_principal(lotes):
    lo = cargar_datos().lote("puerto-varas-02")
    assert len(lo.frentes_aristas) > 1
    e = MV.ejes_del_lote(lo.poligono, lo.frente_arista)
    d = lotes["dxf"]
    assert _desplazamiento(d["esq0"], d["esq_der"]) == pytest.approx((-e.izquierda[0], -e.izquierda[1]), abs=1e-3)
    ev = corrida("puerto-varas-02", -e.izquierda[0], -e.izquierda[1])
    assert estado(ezdxf.readfile(d["esq_der"]))["veredicto"] == ev.veredicto
    assert "es de esquina" not in lotes["salida"]


def test_post_mover_con_nbescucha(lotes):
    log = lotes["log"]
    assert "error" not in log, log
    (_, sin, _), (_, dib, _), (_, izq, _), (_, vuelta, _), (_, mejor, _) = log["pedidos"]
    assert sin["estado"] == "error" and "Primero dibuje con NBDIBUJA" in sin["error"]
    assert dib["estado"] == "dibujado"
    assert [p["estado"] for p in (izq, vuelta, mejor)] == ["dibujado"] * 3
    assert izq["accion"] == "mover" and izq["resultado"]["veredicto"] == corrida("el-quisco-01", -4).veredicto
    assert izq["resultado"]["linea"].startswith("NO CABE · distancia a los vecinos: a 2,21 m; mín. 4 m")
    assert izq["resultado"]["linea"].endswith("quedó a 4 m a la izquierda de la mejor posición")
    assert vuelta["resultado"]["veredicto"] == "cabe"
    assert mejor["resultado"]["linea"].endswith("ya estaba en la mejor posición")
    assert all(dt < 10 for _, _, dt in log["pedidos"])
    u = log["estado_final"]["ultimo"]
    assert (u["accion"], u["veredicto"], u["dibujado"]) == ("mover", "cabe", True)
    assert "dejé de escuchar a la app (5 pedido(s) atendidos)" in lotes["salida"]
    doc = ezdxf.readfile(lotes["dxf"]["escucha"])
    comprobar_dibujo(doc, nativo("el-quisco-01", "general"), "el-quisco-01")
    assert collections.Counter(r.split()[1] for r in lotes["registro"] if len(r.split()) > 1)["mover"] >= 4
