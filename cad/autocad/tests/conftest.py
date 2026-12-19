"""Pruebas del puente con AutoCAD: `cd cad && uv run pytest autocad/tests`.

Las de AcCoreConsole (test_accoreconsole.py) corren AutoCAD sin ventana y se saltan si no está
instalado AutoCAD 2027 para Mac.
"""

import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI.parent), str(AQUI)]  # entmake, vivo, puente, mcp_autocad · accore, lector_lisp
