"""Modo «teclas» (opcional): escribir un comando en el AutoCAD abierto con osascript/System Events.

Lo usan el servidor MCP (mcp_autocad.py) y el puente (puente.py --teclas). Técnica tomada de
okanbskn/autocad-mac-mcp (ver CREDITOS.md). Necesita que macOS dé permiso de Accesibilidad a la app
que corre el proceso (Terminal, Claude…) en Ajustes del Sistema → Privacidad y seguridad →
Accesibilidad. Antes de escribir pulsa Esc dos veces: cancela lo que el usuario tuviera a medias.

Está apagado por omisión. Se enciende con NEXTBRICK_AUTOCAD_TECLAS=1 (o `--teclas` en el puente).
"""

from __future__ import annotations

import os
import subprocess

APP_ID = os.environ.get("NEXTBRICK_AUTOCAD_APP_ID", "com.autodesk.AutoCAD2027")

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


def activado() -> bool:
    """¿Pidió el usuario el modo teclas con la variable de entorno?"""
    return os.environ.get("NEXTBRICK_AUTOCAD_TECLAS", "").strip().lower() in ("1", "si", "sí", "true")


def teclear(comando: str = "NBRUN") -> str | None:
    """Escribe `comando` + Enter en AutoCAD. Devuelve None si pudo, o un mensaje de error en castellano.

    La app y el comando van como argumentos del AppleScript (nunca se arma texto con ellos)."""
    try:
        p = subprocess.run(["osascript", "-e", TECLEAR, APP_ID, comando], capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"No se pudo usar osascript: {e}"
    err = (p.stderr or "").strip()
    if p.returncode != 0:
        if any(k in err for k in ("-1719", "-25211", "1002", "not allowed", "no tiene permiso")):
            return ("macOS no deja escribir en AutoCAD: dé permiso de Accesibilidad a la app que corre este "
                    "proceso (Ajustes del Sistema → Privacidad y seguridad → Accesibilidad) o use el modo manual. "
                    f"Detalle: {err}")
        return f"osascript falló: {err}"
    if p.stdout.strip() == "NO_CORRE":
        return f"AutoCAD ({APP_ID}) no está abierto."
    return None
