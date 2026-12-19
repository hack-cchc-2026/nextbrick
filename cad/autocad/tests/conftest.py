"""Pruebas del puente con AutoCAD: `cd cad && uv run pytest autocad/tests`.

Las de AcCoreConsole (test_accoreconsole.py) corren AutoCAD sin ventana y se saltan si no está
instalado AutoCAD 2027 para Mac.
"""

import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI.parent), str(AQUI)]  # entmake, vivo, puente, mcp_autocad · accore, lector_lisp

import subprocess

import pytest

_RUN_REAL = subprocess.run
_POPEN_REAL = subprocess.Popen
PROHIBIDOS = ("osascript", "open")  # escribir en AutoCAD / abrir AutoCAD: nunca desde una prueba


def _programa(args) -> str:
    if isinstance(args, (list, tuple)) and args:
        return Path(str(args[0])).name
    return Path(str(args).split()[0]).name if args else ""


def _run_vigilado(args, *a, **k):
    prog = _programa(args)
    if prog in PROHIBIDOS:
        pytest.fail(f"una prueba intentó correr {prog} de verdad: inyecte un escritor / abridor falso")
    if prog == "ps":  # nunca ver el AutoCAD real de este Mac: sin AutoCAD, salvo que la prueba lo inyecte
        return subprocess.CompletedProcess(args, 0, "", "")
    return _RUN_REAL(args, *a, **k)


class _PopenVigilado(_POPEN_REAL):
    def __init__(self, args, *a, **k):
        if _programa(args) in PROHIBIDOS:
            pytest.fail(f"una prueba intentó correr {_programa(args)} de verdad")
        super().__init__(args, *a, **k)


@pytest.fixture(autouse=True)
def _sin_autocad_real(monkeypatch):
    """Ninguna prueba escribe en el AutoCAD real ni lo abre (osascript, open), ni ve si está abierto (ps): las
    que lo necesitan inyectan un escritor, un sondeo, un abridor o `autocad_desde` falsos, o reemplazan
    subprocess.run con uno falso (y entonces este guardia queda debajo, sin usarse)."""
    monkeypatch.setattr(subprocess, "run", _run_vigilado)
    monkeypatch.setattr(subprocess, "Popen", _PopenVigilado)
    yield
