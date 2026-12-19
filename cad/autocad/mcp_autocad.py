"""Herramientas MCP para que un agente trabaje sobre el AutoCAD abierto (AutoCAD para Mac incluido).

    claude mcp add nextbrick-autocad -- uv run --directory /ruta/a/cad python autocad/mcp_autocad.py

El agente no puede ejecutar nada dentro de AutoCAD por sí solo: deja un pedido en
~/nextbrick-cad/pendiente.lsp y AutoCAD lo ejecuta cuando alguien escribe NBRUN. Dos modos:

- «manual» (por omisión): la herramienta deja el pedido y responde qué escribir en AutoCAD.
  Con `esperar_s` > 0 espera ese rato a que alguien escriba NBRUN y devuelve el resultado.
- «teclas» (opcional, NEXTBRICK_AUTOCAD_TECLAS=1): además trae AutoCAD al frente y escribe NBRUN
  con osascript/System Events (técnica tomada de okanbskn/autocad-mac-mcp, ver CREDITOS.md).
  Necesita que macOS dé permiso de Accesibilidad a la app que corre este servidor (Terminal,
  Claude…) en Ajustes del Sistema → Privacidad y seguridad → Accesibilidad. Cancela con Esc lo que
  el usuario estuviera haciendo en AutoCAD.

Si el puente (puente.py) no está corriendo, este servidor atiende los pedidos de AutoCAD en un
hilo propio; si está corriendo, lo deja a él (cada pedido se toma una sola vez).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import entmake as E  # noqa: E402
from nextbrick_cad.datos import cargar_datos  # noqa: E402
from puente import Puente, carpeta_defecto, escribir_atomico  # noqa: E402

try:  # mcp ≥ 2: la clase se llama MCPServer
    from mcp.server.mcpserver import MCPServer as _Servidor
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Servidor

APP_ID = os.environ.get("NEXTBRICK_AUTOCAD_APP_ID", "com.autodesk.AutoCAD2027")
REGIMENES = ("general", "art_6_2_9")

INSTRUCCIONES = (
    "Herramientas sobre el AutoCAD abierto del usuario (vía nextbrick.lsp y el puente de archivos). "
    "autocad_dibujar pone una VIT en un lote y la dibuja en capas NB-*; autocad_verificar vuelve a verificar la "
    "casa donde el usuario la dejó; autocad_leer_huella devuelve sus coordenadas; autocad_estado dice si el "
    "puente y el LISP están listos y cuál fue el último resultado. En modo manual cada herramienta deja un pedido "
    "y hay que pedirle al usuario que escriba NBRUN en AutoCAD; luego autocad_estado trae el resultado. Las "
    "frases del veredicto vienen del motor: cítelas tal cual. Para VIT y lotes disponibles use el servidor "
    "nextbrick-cad (listar_vit, listar_lotes)."
)

mcp = _Servidor("nextbrick-autocad", instructions=INSTRUCCIONES)

_hilo: threading.Thread | None = None


def carpeta() -> Path:
    return carpeta_defecto()


def modo() -> str:
    return "teclas" if os.environ.get("NEXTBRICK_AUTOCAD_TECLAS", "").strip() in ("1", "si", "sí", "true") else "manual"


def _leer(ruta: Path) -> str | None:
    try:
        return ruta.read_text(encoding="utf-8")
    except (FileNotFoundError, UnicodeDecodeError):
        return None


def edad_latido(c: Path | None = None) -> float | None:
    """Segundos desde el último latido del puente (puente.txt), o None si nunca corrió."""
    r = (c or carpeta()) / "puente.txt"
    try:
        return time.time() - r.stat().st_mtime
    except FileNotFoundError:
        return None


def asegurar_puente() -> str:
    """Si nadie atiende la carpeta, atiende este proceso (en un hilo). Devuelve quién atiende."""
    global _hilo
    e = edad_latido()
    if e is not None and e < 3:
        return "puente.py" if _hilo is None or not _hilo.is_alive() else "este servidor MCP"
    if _hilo is None or not _hilo.is_alive():
        p = Puente(carpeta(), cargar_datos(), registro=lambda s: print(s, file=sys.stderr, flush=True), colores=False)
        _hilo = threading.Thread(target=p.bucle, name="puente-nextbrick", daemon=True)
        _hilo.start()
        time.sleep(0.3)
    return "este servidor MCP"


def dejar_pendiente(accion: str, *args: str) -> str:
    """Escribe pendiente.lsp: una lista de textos ("accion" "id" ...) que nextbrick.lsp lee con read."""
    c = carpeta()
    c.mkdir(parents=True, exist_ok=True)
    id_ = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
    linea = "(" + " ".join(E.texto_lisp(x) for x in (accion, id_, *args)) + ")\n"
    escribir_atomico(c / "pendiente.lsp", linea)
    return id_


TECLEAR = r'''
on run argv
    set appId to item 1 of argv
    try
        if not (application id appId is running) then return "NO_CORRE"
    on error
        return "NO_CORRE"
    end try
    tell application id appId to activate
    tell application "System Events"
        set p to first application process whose bundle identifier is appId
        repeat 40 times
            if frontmost of p then exit repeat
            delay 0.05
        end repeat
        delay 0.1
        key code 53
        key code 53
        keystroke (item 2 of argv)
        key code 36
    end tell
    return "OK"
end run
'''


def teclear(comando: str = "NBRUN") -> str | None:
    """Escribe `comando` + Enter en AutoCAD (modo «teclas»). Devuelve None o un mensaje de error."""
    try:
        p = subprocess.run(["osascript", "-e", TECLEAR, APP_ID, comando], capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"No se pudo usar osascript: {e}"
    err = (p.stderr or "").strip()
    if p.returncode != 0:
        if any(k in err for k in ("-1719", "-25211", "1002", "not allowed", "no tiene permiso")):
            return ("macOS no deja escribir en AutoCAD: dé permiso de Accesibilidad a la app que corre este "
                    "servidor (Ajustes del Sistema → Privacidad y seguridad → Accesibilidad) o use el modo manual. "
                    f"Detalle: {err}")
        return f"osascript falló: {err}"
    if p.stdout.strip() == "NO_CORRE":
        return f"AutoCAD ({APP_ID}) no está abierto."
    return None


def esperar(id_pendiente: str, segundos: float) -> dict[str, Any] | None:
    """El último resultado (ultimo.json) de este pedido, cuando AutoCAD terminó; None si no llegó a tiempo."""
    fin = time.time() + max(0.0, segundos)
    visto = None
    while True:
        t = _leer(carpeta() / "ultimo.json")
        if t:
            try:
                u = json.loads(t)
            except json.JSONDecodeError:
                u = None
            if isinstance(u, dict) and u.get("pendiente") == id_pendiente:
                visto = u
                if u.get("dibujado") or u.get("error") or u.get("error_autocad"):
                    return u
        if time.time() >= fin:
            return visto
        time.sleep(0.25)


def _pedir(accion: str, args: tuple[str, ...], esperar_s: float | None, que_hace: str) -> dict[str, Any]:
    atiende = asegurar_puente()
    id_ = dejar_pendiente(accion, *args)
    m = modo()
    out: dict[str, Any] = {"pedido": id_, "accion": accion, "modo": m, "atiende_el_puente": atiende,
                           "carpeta": str(carpeta())}
    if m == "teclas":
        err = teclear("NBRUN")
        if err:
            out.update(estado="sin_teclear", error=err,
                       instruccion=f"Pida al usuario que escriba NBRUN en AutoCAD para {que_hace}.")
            return out
        espera = 30.0 if esperar_s is None else esperar_s
    else:
        espera = 0.0 if esperar_s is None else esperar_s
        out["instruccion"] = (f"Pida al usuario que escriba NBRUN en la línea de comandos de AutoCAD para {que_hace}. "
                              "Después, autocad_estado trae el resultado.")
    r = esperar(id_, espera) if espera > 0 else None
    if r is None:
        out["estado"] = "pendiente"
    else:
        out.update(estado="error" if r.get("error") or r.get("error_autocad") else "listo", resultado=r)
    return out


# --------------------------------------------------------------------------- herramientas


@mcp.tool(description="Dibuja en el AutoCAD abierto la VIT `vit` en el lote `lote` (ids del motor), con el régimen "
          "«general» o «art_6_2_9»: lote, antejardín, distanciamientos, casa, fallas en rojo, cotas, cortes y un panel "
          "con el veredicto. El motor elige la posición. Deja un pedido que AutoCAD ejecuta con NBRUN; `esperar_s` "
          "espera el resultado ese rato (por omisión 0 en modo manual, 30 en modo teclas).")
def autocad_dibujar(vit: str, lote: str, regimen: str = "general", esperar_s: float | None = None) -> dict[str, Any]:
    if regimen not in REGIMENES:
        return {"estado": "error", "error": f"Régimen desconocido «{regimen}»: use general o art_6_2_9."}
    datos = cargar_datos()
    try:
        datos.vit(vit)
        datos.lote(lote)
    except KeyError as e:
        return {"estado": "error", "error": e.args[0]}
    return _pedir("dibujar", (vit, lote, regimen), esperar_s, f"dibujar {vit} en {lote}")


@mcp.tool(description="Vuelve a verificar la casa tal como está dibujada en AutoCAD (capa NB-HUELLA, por ejemplo después "
          "de que el usuario la movió o giró) contra el lote de NB-LOTE, y redibuja fallas, cotas y notas. Devuelve el "
          "veredicto y lo que no cumple cuando AutoCAD termina (NBRUN).")
def autocad_verificar(esperar_s: float | None = None) -> dict[str, Any]:
    return _pedir("verificar", (), esperar_s, "verificar la casa donde está")


@mcp.tool(description="Lee la huella (capa NB-HUELLA) y el lote (NB-LOTE) del dibujo abierto, sin cambiar nada: "
          "vértices en metros, área y centro. Necesita NBRUN en AutoCAD.")
def autocad_leer_huella(esperar_s: float | None = None) -> dict[str, Any]:
    return _pedir("leer", (), esperar_s, "leer la huella")


@mcp.tool(description="Estado del enlace con AutoCAD: modo (manual o teclas), si el puente está corriendo, si "
          "nextbrick.lsp se cargó, si hay un pedido esperando NBRUN y el último resultado (veredicto, frases, huella).")
def autocad_estado() -> dict[str, Any]:
    c = carpeta()
    e = edad_latido(c)
    ultimo = _leer(c / "ultimo.json")
    try:
        ultimo_d = json.loads(ultimo) if ultimo else None
    except json.JSONDecodeError:
        ultimo_d = None
    pendiente = _leer(c / "pendiente.lsp")
    lisp = _leer(c / "lisp.txt")
    pasos = []
    if e is None or e > 3:
        pasos.append("Inicie el puente: cd cad && uv run python autocad/puente.py (o use una herramienta autocad_*, "
                     "que lo atiende desde este servidor).")
    if not lisp:
        pasos.append("Cargue el LISP en AutoCAD: APPLOAD → cad/autocad/nextbrick.lsp.")
    if pendiente:
        pasos.append("Hay un pedido esperando: escriba NBRUN en AutoCAD.")
    return {
        "carpeta": str(c), "modo": modo(),
        "puente": {"corriendo": e is not None and e < 3, "ultimo_latido_hace_s": None if e is None else round(e, 1),
                   "hilo_en_este_servidor": bool(_hilo and _hilo.is_alive())},
        "lisp": lisp.strip() if lisp else None,
        "pendiente": pendiente.strip() if pendiente else None,
        "ultimo": ultimo_d,
        "que_falta": pasos,
    }


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
