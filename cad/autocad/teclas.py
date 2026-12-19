"""Escribir en el AutoCAD abierto con osascript/System Events: el modo «teclas» y el modo «un clic».

Lo usan el puente (`puente.py --teclas` o `--un-clic`, ver un_clic.py) y el servidor MCP (mcp_autocad.py).
Técnica tomada de okanbskn/autocad-mac-mcp (ver CREDITOS.md). Necesita que macOS dé permiso de Accesibilidad a
la app que corre el proceso (Terminal, Claude…) en Ajustes del Sistema → Privacidad y seguridad → Accesibilidad.

Está apagado por omisión. Se enciende con NEXTBRICK_AUTOCAD_TECLAS=1 (o `--teclas` en el puente).

Dos guiones:
- TECLEAR (el de siempre, solo para el MCP): trae AutoCAD al frente, Esc dos veces y escribe el comando.
- GUION (el del puente): además, antes de escribir, revisa que AutoCAD quedó al frente y que su ventana activa no
  es un diálogo ni tiene una hoja encima; si algo no calza, no escribe nada y dice qué vio. Y otro modo, «sondear»,
  que solo mira (sin traer AutoCAD al frente ni escribir): si corre, si está al frente, su ventana y su título.

El texto a escribir y la app van siempre como argumentos del AppleScript (nunca se arma código con ellos), y el
puente solo escribe textos fijos: `(load "<ruta de nextbrick.lsp>")` y `NBESCUCHA` (ver un_clic.py).
"""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass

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

# Lo que devuelve: "OK:<subrol>:<título>" (escribió, o en «sondear» la ventana activa sirve), "FONDO:…" (sondear:
# AutoCAD no está al frente), "NO_CORRE", "NO_FRENTE", "SIN_VENTANA" o "DIALOGO:<qué>". Nunca escribe si no es OK.
GUION = r'''
on revisar(p)
    tell application "System Events"
        if (count of windows of p) is 0 then return "SIN_VENTANA"
        set w to missing value
        try
            set w to value of attribute "AXFocusedWindow" of p
        end try
        if w is missing value then set w to window 1 of p
        try
            if (count of sheets of w) > 0 then return "DIALOGO:hoja"
        end try
        set sr to ""
        try
            set sr to (value of attribute "AXSubrole" of w) as text
        end try
        if sr is in {"AXDialog", "AXSystemDialog", "AXSystemFloatingWindow"} then return "DIALOGO:" & sr
        try
            if (value of attribute "AXModal" of w) is true then return "DIALOGO:modal"
        end try
        set t to ""
        try
            set t to (value of attribute "AXTitle" of w) as text
        end try
        return "OK:" & sr & ":" & t
    end tell
end revisar

on run argv
    set appId to item 1 of argv
    set modo to item 2 of argv
    set texto to item 3 of argv
    set escapes to (item 4 of argv) as integer
    try
        if not (application id appId is running) then return "NO_CORRE"
    on error
        return "NO_CORRE"
    end try
    if modo is "sondear" then
        tell application "System Events"
            set p to first application process whose bundle identifier is appId
            set r to my revisar(p)
            set nombres to ""
            repeat with w in (windows of p)
                try
                    set nombres to nombres & linefeed & ((name of w) as text)
                end try
            end repeat
            if frontmost of p then return r & nombres
            return "FONDO:" & r & nombres
        end tell
    end if
    tell application id appId to activate
    tell application "System Events"
        set p to first application process whose bundle identifier is appId
        repeat 40 times
            if frontmost of p then exit repeat
            delay 0.05
        end repeat
        if not (frontmost of p) then return "NO_FRENTE"
        delay 0.2
        set r to my revisar(p)
        if r does not start with "OK" then return r
        repeat escapes times
            key code 53
        end repeat
        delay 0.1
        if not (frontmost of p) then return "NO_FRENTE"
        keystroke texto
        key code 36
    end tell
    return r
end run
'''

_PERMISO = ("-1719", "-25211", "-1743", "1002", "not allowed", "no tiene permiso", "not authorized")

MENSAJES = {
    "NO_CORRE": "AutoCAD no está abierto.",
    "NO_FRENTE": "AutoCAD no quedó al frente (otra ventana tomó el foco): no escribí nada.",
    "SIN_VENTANA": "AutoCAD no tiene ninguna ventana abierta: no escribí nada.",
    "DIALOGO": "AutoCAD tiene un diálogo o un aviso abierto: no escribí nada. Ciérrelo (o conteste el aviso).",
    "PERMISO": ("macOS no deja escribir en AutoCAD: dé permiso de Accesibilidad a la app que corre el puente "
                "(Ajustes del Sistema → Privacidad y seguridad → Accesibilidad) o use el modo manual."),
    "FALLO": "No pude usar osascript para escribir en AutoCAD.",
}


@dataclass(frozen=True)
class Resultado:
    """Lo que pasó al intentar escribir. `codigo`: OK, NO_CORRE, NO_FRENTE, SIN_VENTANA, DIALOGO, PERMISO o FALLO;
    `detalle`: el subrol y el título de la ventana (OK) o el error tal cual."""
    ok: bool
    codigo: str
    detalle: str = ""

    def mensaje(self) -> str:
        base = MENSAJES.get(self.codigo, self.codigo)
        return f"{base} ({self.detalle})" if self.detalle and not self.ok else base


@dataclass(frozen=True)
class Sondeo:
    """Lo que se ve de AutoCAD sin tocarlo: si corre, si está al frente, si su ventana activa sirve para escribir
    (`lista`: hay ventana y no es un diálogo), su subrol (AXStandardWindow…) y su título (el nombre del dibujo)."""
    corre: bool
    frente: bool = False
    lista: bool = False
    subrol: str = ""
    titulo: str = ""
    codigo: str = ""
    detalle: str = ""
    ventanas: tuple[str, ...] = ()  # los títulos de todas sus ventanas (el foco puede estar en una paleta sin título)

    def muestra(self, nombre: str) -> bool:
        """¿Alguna ventana de AutoCAD (la del foco u otra) tiene `nombre` en su título? AutoCAD pone ahí el dibujo
        activo («Autodesk AutoCAD 2027 - … Dibujo1.dwg»)."""
        n = nombre.lower()
        return bool(n) and any(n in t.lower() for t in (self.titulo, *self.ventanas))


def activado() -> bool:
    """¿Pidió el usuario el modo teclas con la variable de entorno?"""
    return os.environ.get("NEXTBRICK_AUTOCAD_TECLAS", "").strip().lower() in ("1", "si", "sí", "true")


def un_clic_activado() -> bool:
    """¿Pidió el usuario el modo un clic con la variable de entorno NEXTBRICK_AUTOCAD_UN_CLIC=1?"""
    return os.environ.get("NEXTBRICK_AUTOCAD_UN_CLIC", "").strip().lower() in ("1", "si", "sí", "true")


def _osascript(*args: str, timeout: float = 20) -> tuple[int, str, str]:
    p = subprocess.run(["osascript", "-e", GUION, APP_ID, *args], capture_output=True, text=True, timeout=timeout)
    return p.returncode, (p.stdout or "").strip(), (p.stderr or "").strip()


def _error(rc: int, err: str) -> Resultado:
    if any(k in err for k in _PERMISO):
        return Resultado(False, "PERMISO", err)
    return Resultado(False, "FALLO", err or f"osascript terminó con {rc}")


def _ventana(resto: str) -> tuple[str, str]:
    subrol, _, titulo = resto.partition(":")
    return subrol, titulo


def escribir(texto: str, escapes: int = 2) -> Resultado:
    """Trae AutoCAD al frente y, si su ventana activa sirve (no es un diálogo), pulsa Esc `escapes` veces y escribe
    `texto` + Enter. Si algo no calza, no escribe nada. Nunca lanza excepciones."""
    try:
        rc, out, err = _osascript("escribir", texto, str(int(escapes)))
    except (OSError, subprocess.TimeoutExpired) as e:
        return Resultado(False, "FALLO", str(e))
    if rc != 0:
        return _error(rc, err)
    codigo, _, resto = out.partition(":")
    if codigo == "OK":
        return Resultado(True, "OK", resto)
    if codigo in ("NO_CORRE", "NO_FRENTE", "SIN_VENTANA", "DIALOGO"):
        return Resultado(False, codigo, resto)
    return Resultado(False, "FALLO", out)


def sondear() -> Sondeo:
    """Mira AutoCAD sin traerlo al frente ni escribir. Nunca lanza excepciones."""
    try:
        rc, out, err = _osascript("sondear", "", "0", timeout=10)
    except (OSError, subprocess.TimeoutExpired) as e:
        return Sondeo(corre=False, codigo="FALLO", detalle=str(e))
    if rc != 0:
        r = _error(rc, err)
        return Sondeo(corre=False, codigo=r.codigo, detalle=r.detalle)
    frente = True
    if out.startswith("FONDO:"):
        frente, out = False, out[len("FONDO:"):]
    primera, *ventanas = out.split("\n")
    vs = tuple(v.strip() for v in ventanas if v.strip())
    codigo, _, resto = primera.partition(":")
    if codigo == "NO_CORRE":
        return Sondeo(corre=False, codigo=codigo)
    if codigo == "OK":
        subrol, titulo = _ventana(resto)
        return Sondeo(corre=True, frente=frente, lista=True, subrol=subrol, titulo=titulo, codigo="OK", ventanas=vs)
    return Sondeo(corre=True, frente=frente, lista=False, codigo=codigo, detalle=resto, ventanas=vs)


def teclear(comando: str = "NBRUN") -> str | None:
    """El modo teclas del MCP: escribe `comando` + Enter en AutoCAD. Devuelve None si pudo, o un mensaje de error en
    castellano. La app y el comando van como argumentos del AppleScript (nunca se arma texto con ellos)."""
    try:
        p = subprocess.run(["osascript", "-e", TECLEAR, APP_ID, comando], capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"No se pudo usar osascript: {e}"
    err = (p.stderr or "").strip()
    if p.returncode != 0:
        if any(k in err for k in _PERMISO):
            return f"{MENSAJES['PERMISO']} Detalle: {err}"
        return f"osascript falló: {err}"
    if p.stdout.strip() == "NO_CORRE":
        return f"AutoCAD ({APP_ID}) no está abierto."
    return None
