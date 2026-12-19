"""Correr AutoCAD sin ventana (AcCoreConsole) con un guion, para probar nextbrick.lsp de verdad.

Lo que se aprendió de AcCoreConsole de AutoCAD 2027 para Mac (versión X.119):
- Banderas: /i <dwg> (sin /i parte de acadiso.dwt), /s <guion.scr>, /l es-ES,
  /isolate <clave> <carpeta>: guarda las variables de usuario (TRUSTEDPATHS, SECURELOAD…) en esa
  carpeta y no en el perfil de AutoCAD del usuario. Se usa siempre /isolate.
- Con SECURELOAD = 1 y sin carpetas de confianza, `load` se cancela en silencio («Carga de
  archivos cancelada»): el guion pone la carpeta de nextbrick.lsp en TRUSTEDPATHS (solo en el
  perfil aislado).
- Cada línea del guion es lo que se escribiría en la línea de comandos; una expresión
  AutoLISP va en una sola línea. Al final: _.QUIT _Y.
- DXFOUT guarda el dibujo para leerlo con ezdxf: (command "_.DXFOUT" ruta "_V" "2010" "16").
- Tarda ~4 s en arrancar.
- No hace la carga de inicio por dibujo: un acaddoc.lsp en la ruta de soporte (o en la carpeta del dibujo)
  no se carga ni al partir ni con OPEN, aun con SECURELOAD = 0 en la sesión; y el perfil aislado se rehace
  en cada arranque (no se puede dejar nextbrick.lsp en «Cargar al inicio»). Lo que hace nextbrick.lsp al
  cargarse se prueba cargándolo desde el guion en el dibujo abierto con /i.
- No hay reactores (vlr-*) ni ActiveX (vla-*, vl-load-com falla), como en AutoCAD para Mac.
"""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

ACCORE = Path("/Applications/Autodesk/AutoCAD 2027/AutoCAD 2027.app/Contents/Helpers/"
              "AcCoreConsole.app/Contents/MacOS/AcCoreConsole")


def disponible() -> bool:
    return ACCORE.exists() and os.access(ACCORE, os.X_OK)


def lisp_ruta(p: Path | str) -> str:
    return '"' + str(p).replace("\\", "/") + '"'


def dxfout(ruta: Path | str) -> str:
    return f'(command "_.DXFOUT" {lisp_ruta(ruta)} "_V" "2010" "16")'


def correr(lineas: list[str], carpeta: Path, *, timeout: float = 180.0, aislar: Path | None = None,
           dibujo: Path | None = None) -> str:
    """Escribe el guion en `carpeta`, corre AcCoreConsole y devuelve todo lo que imprimió. Con `dibujo`, parte
    de ese archivo (/i) en vez de un dibujo nuevo."""
    carpeta.mkdir(parents=True, exist_ok=True)
    guion = carpeta / "guion.scr"
    guion.write_text("\n".join([*lineas, "_.QUIT _Y", ""]), encoding="utf-8")
    aislar = aislar or (carpeta / "perfil-aislado")
    aislar.mkdir(parents=True, exist_ok=True)
    args = [str(ACCORE), *(["/i", str(dibujo)] if dibujo else []), "/s", str(guion), "/l", "es-ES",
            "/isolate", "nextbrick-pruebas", str(aislar)]
    t0 = time.time()
    p = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                         cwd=str(carpeta))
    try:
        out, _ = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        p.kill()
        out, _ = p.communicate()
        out += b"\n!!! AcCoreConsole no termino a tiempo\n"
    texto = out.decode("utf-8", "replace")
    (carpeta / "salida-consola.txt").write_text(texto + f"\n[{time.time() - t0:.1f} s, rc={p.returncode}]\n",
                                                 encoding="utf-8")
    return texto
