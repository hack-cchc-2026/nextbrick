"""El servidor MCP (mcp_autocad.py): deja pedidos para NBRUN y lee el resultado. Nunca escribe en AutoCAD."""

from __future__ import annotations

import asyncio
import json
import threading
import time

import pytest

import mcp_autocad as M
from lector_lisp import leer

VIT = "baumax-pequeno-condominio-3p"


@pytest.fixture
def carpeta(tmp_path, monkeypatch):
    c = tmp_path / "ipc"
    monkeypatch.setenv("NEXTBRICK_AUTOCAD_DIR", str(c))
    monkeypatch.delenv("NEXTBRICK_AUTOCAD_TECLAS", raising=False)
    monkeypatch.setattr(M, "asegurar_puente", lambda: "prueba")
    monkeypatch.setattr(M, "teclear", lambda *a: pytest.fail("en modo manual no se escribe en AutoCAD"))
    return c


def test_herramientas_registradas():
    nombres = {t.name for t in asyncio.run(M.mcp.list_tools())}
    assert nombres == {"autocad_dibujar", "autocad_verificar", "autocad_leer_huella", "autocad_estado"}


def test_dibujar_deja_el_pedido_y_pide_nbrun(carpeta):
    r = M.autocad_dibujar(VIT, "el-quisco-01", "art_6_2_9")
    assert r["estado"] == "pendiente" and r["modo"] == "manual" and "NBRUN" in r["instruccion"]
    linea = (carpeta / "pendiente.lsp").read_text(encoding="utf-8")
    assert leer(linea)[0] == ["dibujar", r["pedido"], VIT, "el-quisco-01", "art_6_2_9"]


@pytest.mark.parametrize("fn, accion", [(M.autocad_verificar, "verificar"), (M.autocad_leer_huella, "leer")])
def test_verificar_y_leer(carpeta, fn, accion):
    r = fn()
    assert leer((carpeta / "pendiente.lsp").read_text(encoding="utf-8"))[0] == [accion, r["pedido"]]


@pytest.mark.parametrize("vit, lote, reg, frase", [
    ("no-existe", "el-quisco-01", "general", "VIT"),
    (VIT, "no-existe", "general", "lote"),
    (VIT, "el-quisco-01", "6.2.9", "Régimen"),
])
def test_dibujar_rechaza_ids_malos_sin_dejar_pedido(carpeta, vit, lote, reg, frase):
    r = M.autocad_dibujar(vit, lote, reg)
    assert r["estado"] == "error" and frase in r["error"]
    assert not (carpeta / "pendiente.lsp").exists()


def test_espera_el_resultado_de_su_pedido(carpeta):
    def autocad_responde():
        # lo que harían NBRUN + el puente: ultimo.json con el id del pendiente, primero sin dibujar, luego dibujado
        for _ in range(100):
            p = carpeta / "pendiente.lsp"
            if p.exists():
                id_ = leer(p.read_text(encoding="utf-8"))[0][1]
                break
            time.sleep(0.02)
        (carpeta / "ultimo.json").write_text(json.dumps({"pendiente": "otro", "dibujado": True}), encoding="utf-8")
        time.sleep(0.3)
        (carpeta / "ultimo.json").write_text(json.dumps({"pendiente": id_, "veredicto": "cabe", "dibujado": False}))
        time.sleep(0.3)
        (carpeta / "ultimo.json").write_text(json.dumps({"pendiente": id_, "veredicto": "cabe", "dibujado": True}))

    threading.Thread(target=autocad_responde, daemon=True).start()
    r = M.autocad_dibujar(VIT, "el-quisco-01", esperar_s=5)
    assert r["estado"] == "listo" and r["resultado"]["veredicto"] == "cabe"


def test_modo_teclas_escribe_nbrun(carpeta, monkeypatch):
    monkeypatch.setenv("NEXTBRICK_AUTOCAD_TECLAS", "1")
    llamado = []
    monkeypatch.setattr(M, "teclear", lambda cmd="NBRUN": llamado.append(cmd))
    r = M.autocad_verificar(esperar_s=0)
    assert r["modo"] == "teclas" and llamado == ["NBRUN"] and r["estado"] == "pendiente"


def test_modo_teclas_sin_permiso_cae_a_manual(carpeta, monkeypatch):
    monkeypatch.setenv("NEXTBRICK_AUTOCAD_TECLAS", "1")
    monkeypatch.setattr(M, "teclear", lambda cmd="NBRUN": "macOS no deja escribir en AutoCAD: …")
    r = M.autocad_verificar()
    assert r["estado"] == "sin_teclear" and "NBRUN" in r["instruccion"]


def test_teclear_solo_usa_osascript_con_argumentos(monkeypatch):
    """El AppleScript recibe la app y el comando como argumentos (no se arma texto con ellos)."""
    visto = {}

    class R:
        returncode, stdout, stderr = 0, "OK\n", ""

    def falso_run(cmd, **kw):
        visto["cmd"] = cmd
        return R()

    monkeypatch.setattr(M.subprocess, "run", falso_run)
    assert M.teclear("NBRUN") is None
    assert visto["cmd"][0] == "osascript" and visto["cmd"][-2:] == [M.APP_ID, "NBRUN"]
    assert "keystroke (item 2 of argv)" in M.TECLEAR


def test_estado_dice_que_falta(carpeta):
    e = M.autocad_estado()
    assert e["puente"]["corriendo"] is False and e["lisp"] is None
    assert any("puente.py" in p for p in e["que_falta"]) and any("APPLOAD" in p for p in e["que_falta"])
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "puente.txt").write_text("20261218.120000\n1\n")
    (carpeta / "lisp.txt").write_text("nextbrick.lsp 1.0 cargado\n")
    M.autocad_verificar()
    e = M.autocad_estado()
    assert e["puente"]["corriendo"] is True and e["lisp"] and e["pendiente"]
    assert e["que_falta"] == ["Hay un pedido esperando: escriba NBRUN en AutoCAD."]
