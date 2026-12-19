"""Las salidas de NBESCUCHA sin Esc, con nextbrick.lsp de verdad (AcCoreConsole, sin ventana): en una persona que no
sabe salir (o a quien Esc no la saca), AutoCAD tiene que soltarse solo.

Una sola sesión de AutoCAD, tres NBESCUCHA seguidos, con el puente corriendo en un hilo (carpeta propia, nunca
~/nextbrick-cad ni el 8765):
  1. 60 s sin pedidos (aquí 2 s): sale solo.
  2. «Soltar AutoCAD»: el puente (Puente.soltar, lo mismo que POST /autocad/soltar y Ctrl+C) deja soltar.txt.
  3. el puente se apaga: su latido (puente.txt) se detiene y NBESCUCHA lo nota.
Esc no se puede probar aquí: AcCoreConsole no tiene ventana (ver LEEME, «Soltar AutoCAD»).
"""

from __future__ import annotations

import threading
import time
from pathlib import Path

import pytest
from nextbrick_cad.datos import cargar_datos

import accore
import puente as P
from test_accoreconsole import LSP, _carpeta, sin_errores_lisp

pytestmark = pytest.mark.skipif(not accore.disponible(), reason="AutoCAD 2027 para Mac no está instalado")

PAUSA = '(command "_.DELAY" 1500)'  # entre un NBESCUCHA y el siguiente: escucha.txt no está (el hilo lo ve)


def _esperar(cond, s: float) -> bool:
    t0 = time.time()
    while time.time() - t0 < s:
        if cond():
            return True
        time.sleep(0.05)
    return False


@pytest.fixture(scope="module")
def tres(tmp_path_factory):
    carpeta = _carpeta(tmp_path_factory, "escucha-salidas")
    ipc = carpeta / "ipc"
    ipc.mkdir(parents=True, exist_ok=True)
    for f in ipc.glob("*"):
        if f.is_file():
            f.unlink()
    registro: list[str] = []
    pu = P.Puente(ipc, cargar_datos(), registro=registro.append, colores=False)
    parar = threading.Event()
    hilo = threading.Thread(target=pu.bucle, kwargs={"intervalo": 0.05, "parar": parar}, daemon=True)
    hilo.start()
    log: dict = {}
    escucha = ipc / "escucha.txt"

    def conductor():
        hay, no_hay = escucha.exists, lambda: not escucha.exists()
        log["1"] = _esperar(hay, 90) and _esperar(no_hay, 30)  # 1: sale solo, sin pedidos
        log["2_empieza"] = _esperar(hay, 30)
        time.sleep(1.0)
        log["2_soltar"] = pu.soltar("prueba")
        log["2"] = _esperar(no_hay, 10)
        log["soltar_borrado"] = not (ipc / "soltar.txt").exists()
        log["3_empieza"] = _esperar(hay, 30)
        parar.set()  # el puente se apaga: puente.txt deja de estar al día
        log["3_t0"] = time.time()
        log["3"] = _esperar(no_hay, 40)
        log["3_s"] = time.time() - log["3_t0"]

    c = threading.Thread(target=conductor, daemon=True)
    c.start()
    lineas = [f'(setvar "TRUSTEDPATHS" {accore.lisp_ruta(LSP.parent)})', f"(setq nb:*carpeta* {accore.lisp_ruta(ipc)})",
              f"(load {accore.lisp_ruta(LSP)})", "(setq nb:*escucha-max-s* 45)",
              "(setq nb:*escucha-libre-s* 2)", "NBESCUCHA", PAUSA,
              "(setq nb:*escucha-libre-s* 0)", "NBESCUCHA", PAUSA,
              "NBESCUCHA"]
    try:
        salida = accore.correr(lineas, carpeta, timeout=240)
    finally:
        parar.set()
        c.join(60)
        hilo.join(3)
    (carpeta / "registro-puente.txt").write_text("\n".join(registro) + "\n", encoding="utf-8")
    return {"salida": salida, "log": log, "ipc": ipc}


def test_sin_errores(tres):
    sin_errores_lisp(tres["salida"])


def test_sin_pedidos_suelta_solo(tres):
    assert tres["log"]["1"]
    assert "NextBrick: 2 s sin pedidos de la app: dejo de escuchar." in tres["salida"]


def test_soltar_autocad_lo_suelta(tres):
    log = tres["log"]
    assert log["2_empieza"] and log["2_soltar"] == {"escuchaba": True, "fin_escucha": False} and log["2"]
    assert "la app soltó AutoCAD («Soltar AutoCAD», o el puente se apagó)." in tres["salida"]
    assert log["soltar_borrado"]  # nextbrick.lsp lo consume: no corta el próximo NBESCUCHA


def test_puente_apagado_lo_suelta(tres):
    log = tres["log"]
    assert log["3_empieza"] and log["3"], log
    assert log["3_s"] < 20  # el latido vale 10 s; se mira cada 3 s
    assert "el puente no da señales: dejo de escuchar." in tres["salida"]


def test_nunca_llego_al_maximo_y_limpia(tres):
    s = tres["salida"]
    assert "llegó a su tiempo máximo" not in s
    assert s.count("dejé de escuchar a la app (0 pedido(s) atendidos). AutoCAD vuelve a ser tuyo") == 3
    assert not (tres["ipc"] / "escucha.txt").exists() and not (tres["ipc"] / "soltar.txt").exists()
