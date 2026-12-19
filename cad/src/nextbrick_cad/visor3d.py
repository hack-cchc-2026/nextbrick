"""Página 3D de un proyecto: el edificio levantado desde los planos, con sus materiales, y al lado la
comparación con el presupuesto. Un solo HTML; dibuja con three.js.

`generar_visor(proyecto)` devuelve el HTML. three se carga de una de dos maneras:

    three_url="…/three.module.min.js"   lo pide por esa dirección (la app web ya lo sirve en /vendor/)
    three_url=None                       va dentro de la página, tomado de `web/vendor/` del repo, y la página
                                         abre directo desde el disco, sin red; si no encuentra esa carpeta,
                                         lo pide a un CDN (necesita internet)
"""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

from . import modelo3d
from .proyectos import Proyecto

ACTIVOS = Path(__file__).with_name("activos_visor3d")
CDN = "https://cdn.jsdelivr.net/npm/three@0.187.0/build/three.module.min.js"


def _vendor() -> Path | None:
    for base in Path(__file__).resolve().parents:
        v = base / "web" / "vendor"
        if (v / "three.module.min.js").is_file() and (v / "three.core.min.js").is_file():
            return v
    return None


def _cargador(three_url: str | None) -> tuple[str, str]:
    """El trozo de JS que deja `THREE` listo: por URL, o desde dos <script> de texto con el código en base64."""
    if three_url:
        return f"const THREE = await import({json.dumps(three_url)});", ""
    v = _vendor()
    if v is None:
        return f"const THREE = await import({json.dumps(CDN)});", ""
    b64 = {n: base64.b64encode((v / f"three.{n}.min.js").read_bytes()).decode("ascii") for n in ("core", "module")}
    incrustado = "".join(f'<script type="text/plain" id="three-{n}">{b}</script>' for n, b in b64.items())
    js = (
        "const texto = (id) => new TextDecoder().decode(Uint8Array.from(atob(document.getElementById(id).textContent), (c) => c.charCodeAt(0)));\n"
        "const nucleo = URL.createObjectURL(new Blob([texto('three-core')], { type: 'text/javascript' }));\n"
        "const modulo = texto('three-module').replaceAll('./three.core.min.js', nucleo);\n"
        "const THREE = await import(URL.createObjectURL(new Blob([modulo], { type: 'text/javascript' })));"
    )
    return js, incrustado


def generar_visor(proyecto: Proyecto, *, three_url: str | None = None, modelo: dict[str, Any] | None = None) -> str:
    modelo = modelo or modelo3d.construir(proyecto)
    comparacion = modelo3d.comparar(proyecto, modelo)
    datos = json.dumps({"modelo": modelo, "comparacion": comparacion}, ensure_ascii=False, separators=(",", ":"))
    datos = datos.replace("</", "<\\/")
    css = (ACTIVOS / "visor.css").read_text(encoding="utf-8")
    js = (ACTIVOS / "visor.js").read_text(encoding="utf-8").replace("export function", "function")
    cargar, incrustado = _cargador(three_url)
    return f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{proyecto.nombre} · 3D y materiales · Brickies by NextBrick</title>
<style>{css}</style></head><body>
<canvas id="lienzo"></canvas>
<div id="error"></div>
<aside class="panel" id="izq">
  <header><h1 id="titulo"></h1><div class="sub" id="subtitulo"></div>
    <span class="ficticio">Proyecto ficticio · paquete de datos de la Hack 2026 CChC</span>
    <div class="modos"><button data-modo="2d" aria-pressed="false">Vista 2D</button><button data-modo="3d" aria-pressed="true">Vista 3D</button></div>
  </header>
  <div class="cuerpo">
    <div class="fila"><label id="eNivel" for="rNivel">Mostrar</label><input id="rNivel" type="range" min="1" max="1" step="1"><output id="oNivel">todos</output></div>
    <div class="fila" id="filaSeparar"><label for="rSeparar">Separar pisos</label><input id="rSeparar" type="range" min="0" max="4" step="0.5" value="0"><output id="oSeparar">no</output></div>
    <div class="fila" id="filaEntorno" style="display:none"><label for="cEntorno">Terreno y barrio</label><input id="cEntorno" type="checkbox" checked><output></output></div>
    <div id="materiales"></div>
    <details><summary>Cómo se cubican los materiales</summary><p class="sub" id="notaMat"></p></details>
    <p class="sub" id="notaEntorno"></p>
  </div>
</aside>
<aside class="panel" id="der">
  <header><h1>Planos contra presupuesto</h1><div class="sub">Lo que mide el plano, contra lo que usa el presupuesto</div></header>
  <div class="cuerpo">
    <div class="frase" id="frase"></div>
    <div class="cifras" id="cifras"></div>
    <h2>Parámetros de cubicación</h2><table id="parametros"></table>
    <h2>Partidas que cambian</h2><table id="partidas"></table>
    <details><summary>Lo que el plano no trae y se supuso para dibujar</summary><ul id="supuestos"></ul></details>
  </div>
</aside>
<div id="pista"></div><div id="ayuda"></div>
<script type="application/json" id="datos">{datos}</script>
{incrustado}
<script type="module">
{js}
panel();
try {{
  {cargar}
  iniciar(THREE);
}} catch (err) {{
  const e = document.getElementById('error');
  e.style.display = 'flex';
  e.textContent = 'No se pudo abrir la vista 3D en este navegador (' + err.message + '). La comparación con el presupuesto está a la derecha.';
}}
</script>
</body></html>
"""
