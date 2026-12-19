"""El enlace «Abrir en AutoCAD»: GET /autocad/abrir?vit=…&lote=…&regimen=… (y POST con el cuerpo de /dibujar).

Un enlace normal (<a href>), que sirve desde cualquier página, una lámina de la presentación o un correo en el
Mac del presentador. Lo que hace depende de lo que el puente sabe de AutoCAD:

  escuchando  AutoCAD está en NBESCUCHA: el pedido queda pendiente y AutoCAD lo dibuja solo (igual que /dibujar).
  cargado     AutoCAD está abierto y cargó nextbrick.lsp después de abrirse: el pedido queda pendiente y hay que
              escribir NBRUN (con `puente.py --teclas`, el puente lo escribe).
  cerrado     AutoCAD no está abierto, o no cargó nextbrick.lsp: el puente arma la lámina con el motor en un DXF
              (carpeta de intercambio, abrir/) y se la pasa a AutoCAD (`open -a`). Llega dibujada, sin comandos.
              El DXF trae además el estado de NextBrick (VIT, lote y régimen, la marca de la casa y su grupo): si
              nextbrick.lsp se carga en ese dibujo, NBMUEVE, NBVERIFICA y NBMEJOR funcionan sin redibujar. Y el
              pedido queda pendiente con una nota (abrir.txt) para que nextbrick.lsp, si se carga en ESE dibujo
              antes de 3 minutos (por ejemplo, porque está en «Cargar al inicio»), lo atienda solo.

Como es un GET que hace algo, se restringe: solo 127.0.0.1, solo ids del catálogo, ninguna ruta de archivo en el
pedido, y el mismo enlace dos veces en 3 s cuenta una vez. Cualquier página abierta en este Mac puede usarlo
(como el botón de la galería): lo peor que logra es dibujar un par VIT × lote del catálogo en AutoCAD.
"""

from __future__ import annotations

import html
import json
import os
import re
import subprocess
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable
from urllib.parse import parse_qsl, quote, urlsplit, urlunsplit

from ezdxf.document import Drawing
from nextbrick_cad.dxf import APPID, caja_lamina, exportar_dxf, lineas_detalle
from nextbrick_cad.escena import VEREDICTO_TXT, construir
from nextbrick_cad.motor import Evaluacion

import vivo as V

if TYPE_CHECKING:
    from puente import Puente

ESTADOS = ("escuchando", "cargado", "cerrado")
REPETIDO_S = 3.0  # el mismo enlace dos veces en este lapso (un doble clic, un navegador que precarga) cuenta una
FRESCO_S = 180  # nextbrick.lsp atiende solo el pedido del enlace si se carga antes de esto (ver nb:al-cargar)
GUARDAR_DXF = 10  # DXF del enlace que se conservan en la carpeta abrir/
CAMPOS_GET = {"vit", "lote", "regimen", "posicion", "licitacion", "preset", "volver", "formato"}
NO_USADOS = ("licitacion", "preset")  # se aceptan para que un enlace de la app no falle, pero el puente no los usa
_ID_SEGURO = re.compile(r"[^0-9A-Za-z_-]+")
_APP = re.compile(r"/AutoCAD (\d{4})\.app$")
_PROCESO = re.compile(r"/AutoCAD \d{4}\.app/Contents/MacOS/")  # la app, no AcCoreConsole (Contents/Helpers/…)


class ErrorEnlace(ValueError):
    """Un enlace que no sirve: el mensaje va tal cual al navegador (400)."""


# --------------------------------------------------------------------------- AutoCAD en este Mac


def buscar_autocad() -> Path | None:
    """La app de AutoCAD: NEXTBRICK_AUTOCAD_APP (o `puente.py --autocad-app`) si se dio; si no, la versión más
    nueva en /Applications/Autodesk (o ~/Applications/Autodesk)."""
    dada = os.environ.get("NEXTBRICK_AUTOCAD_APP", "").strip()
    if dada:
        return Path(dada).expanduser()
    halladas: list[tuple[int, Path]] = []
    for raiz in (Path("/Applications/Autodesk"), Path.home() / "Applications" / "Autodesk"):
        for app in raiz.glob("AutoCAD */AutoCAD *.app"):
            m = _APP.search(str(app))
            if m:
                halladas.append((int(m.group(1)), app))
    return max(halladas)[1] if halladas else None


def abrir_con_autocad(ruta: Path, app: Path | None = None) -> str | None:
    """`open -a <AutoCAD> <archivo>`: abre el DXF en AutoCAD (lo inicia si está cerrado). None si macOS lo
    aceptó; si no, qué pasó, en castellano. La ruta la arma el puente (nunca viene en el pedido)."""
    app = app or buscar_autocad()
    if app is None:
        return ("No encontré AutoCAD en /Applications/Autodesk: ábralo y abra el archivo a mano, o indique dónde "
                "está con NEXTBRICK_AUTOCAD_APP (o puente.py --autocad-app).")
    try:
        p = subprocess.run(["open", "-a", str(app), str(ruta)], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"macOS no pudo abrir AutoCAD ({e})."
    if p.returncode != 0:
        return f"macOS no pudo abrir AutoCAD: {(p.stderr or p.stdout or '').strip() or p.returncode}."
    return None


def autocad_desde() -> float | None:
    """Desde cuándo corre AutoCAD (la app, no AcCoreConsole), o None si no está abierto. Solo lee `ps`."""
    try:
        p = subprocess.run(["ps", "-axo", "lstart=,command="], capture_output=True, text=True, timeout=5,
                           env={**os.environ, "LC_ALL": "C"})
    except (OSError, subprocess.TimeoutExpired):
        return None
    desde = None
    for linea in p.stdout.splitlines():
        if not _PROCESO.search(linea):
            continue
        try:
            t = time.mktime(time.strptime(" ".join(linea.split()[:5]), "%a %b %d %H:%M:%S %Y"))
        except ValueError:
            continue
        desde = t if desde is None else min(desde, t)
    return desde


def estado_autocad(pu: "Puente", desde: float | None) -> str:
    """escuchando (NBESCUCHA al día), cargado (AutoCAD abierto y nextbrick.lsp cargado después de abrirlo, según
    lisp.txt) o cerrado (no está abierto, o no cargó nextbrick.lsp en esta sesión)."""
    if pu.escuchando():
        return "escuchando"
    if desde is None:
        return "cerrado"
    try:
        cargado = pu.ruta("lisp.txt").stat().st_mtime
    except OSError:
        return "cerrado"
    return "cargado" if cargado >= desde - 1 else "cerrado"


# --------------------------------------------------------------------------- la lámina en un DXF, con estado


def _zona_txt(z: list[float]) -> str:
    return "(" + " ".join(f"{v:.6g}" for v in z) + ")"


def documento(ev: Evaluacion, otro: Evaluacion | None = None) -> Drawing:
    """La lámina del motor (la misma que baja la web) y, además, lo que nextbrick.lsp guarda al dibujar: el estado
    (diccionario NEXTBRICK), el detalle (NEXTBRICK_DETALLE) y el grupo de la casa (NB_VIVIENDA). Sin
    nextbrick.lsp es una lámina como cualquier otra; con él, el dibujo ya es «de NextBrick»."""
    doc = exportar_dxf(ev, otro=otro)
    msp = doc.modelspace()
    v = ev.verificacion
    lamina = caja_lamina(doc)
    zona = V._con_margen(lamina)
    zona_detalle = zona
    detalle_mt = [e for e in msp if e.dxf.layer.upper() == V.CAPA_DETALLE]
    if detalle_mt:
        zona_detalle = V._con_margen(V._union(lamina, V.caja(detalle_mt)))
    estado = {"vit": v.vit.id, "lote": v.lote.id, "regimen": ev.regimen, "frente": str(int(v.lote.frente_arista)),
              "nv": str(len(v.vit.huella)), "veredicto": ev.veredicto, "zona": _zona_txt(zona),
              "zona_detalle": _zona_txt(zona_detalle)}
    xr = doc.rootdict.add_xrecord("NEXTBRICK")
    xr.reset([(1, f"{k}={val}") for k, val in estado.items()])
    tags: list[tuple[int, str]] = []
    for t, _ in lineas_detalle(construir(ev), otro, ev):
        trozos = [t[i:i + 240] for i in range(0, len(t), 240)] or [""]
        tags += [(1, trozos[0])] + [(3, x) for x in trozos[1:]]
    doc.rootdict.add_xrecord("NEXTBRICK_DETALLE").reset(tags)
    casa = [e for e in msp if e.dxf.layer.upper() == V.CAPA_HUELLA]
    if casa:
        g = doc.groups.new("NB_VIVIENDA", description="Vivienda NextBrick: muévala entera y escriba NBVERIFICA")
        g.set_data(casa)
    if not doc.appids.has_entry(APPID):
        doc.appids.new(APPID)
    doc.header["$INSUNITS"] = 6
    doc.header["$LWDISPLAY"] = 1
    x0, y0, x1, y1 = zona
    doc.set_modelspace_vport(height=max(y1 - y0, (x1 - x0) / 1.6), center=((x0 + x1) / 2, (y0 + y1) / 2))
    return doc


def escribir_dxf(carpeta: Path, ev: Evaluacion, otro: Evaluacion | None, id_: str) -> Path:
    """Guarda la lámina en <carpeta>/abrir/ con un nombre nuevo (uno ya abierto en AutoCAD no se pisa) y deja solo
    los últimos GUARDAR_DXF. El nombre sale de ids del catálogo, limpiados igual."""
    d = carpeta / "abrir"
    d.mkdir(parents=True, exist_ok=True)
    v = ev.verificacion
    nombre = "-".join(_ID_SEGURO.sub("", x)[:60] for x in ("nextbrick", v.lote.id, ev.regimen, id_)) + ".dxf"
    ruta = d / nombre
    documento(ev, otro).saveas(ruta)
    viejos = sorted(d.glob("nextbrick-*.dxf"), key=lambda p: p.stat().st_mtime)[:-GUARDAR_DXF]
    for p in viejos:
        try:
            p.unlink()
        except OSError:
            pass
    return ruta


def nota_para_lisp(carpeta: Path, id_: str, ruta: Path) -> None:
    """abrir.txt: la hora (CDATE), el id del pedido y el nombre del DXF. nextbrick.lsp, al cargarse en ese dibujo
    antes de FRESCO_S, atiende el pedido solo (nb:al-cargar)."""
    from puente import escribir_atomico, hora_cdate

    escribir_atomico(carpeta / "abrir.txt", f"{hora_cdate()}\n{id_}\n{ruta.name}\n")


def borrar_nota(carpeta: Path) -> None:
    try:
        (carpeta / "abrir.txt").unlink()
    except OSError:
        pass


# --------------------------------------------------------------------------- el enlace


def cuerpo_de_enlace(consulta: str) -> tuple[dict[str, Any], dict[str, str]]:
    """De ?vit=…&lote=…&regimen=…&posicion=x,y,giro al cuerpo de /dibujar, y lo demás (volver, formato, avisos).
    posicion: tres números separados por comas, con punto decimal (metros, metros, grados)."""
    pares = parse_qsl(consulta, keep_blank_values=True, max_num_fields=20)
    vistos: dict[str, str] = {}
    for k, val in pares:
        if k not in CAMPOS_GET:
            raise ErrorEnlace(f"Parámetro desconocido: {k[:40]}. Use vit, lote, regimen y posicion.")
        if k in vistos:
            raise ErrorEnlace(f"El parámetro {k} viene dos veces.")
        vistos[k] = val
    cuerpo: dict[str, Any] = {k: vistos[k] for k in ("vit", "lote", "regimen") if vistos.get(k)}
    if vistos.get("posicion"):
        partes = vistos["posicion"].split(",")
        if len(partes) != 3:
            raise ErrorEnlace("posicion: x,y,giro (tres números con punto decimal, por ejemplo 6.2,2,0).")
        try:
            x, y, giro = (float(p) for p in partes)
        except ValueError as e:
            raise ErrorEnlace("posicion: x,y,giro (tres números con punto decimal, por ejemplo 6.2,2,0).") from e
        cuerpo["posicion"] = {"x": x, "y": y, "rotacion_grados": giro}
    otros = {k: vistos[k] for k in ("volver", "formato") if k in vistos}
    ignorados = [k for k in NO_USADOS if vistos.get(k)]
    if ignorados:
        otros["nota"] = (f"{' y '.join(ignorados)}: el puente de AutoCAD todavía no los usa; la lámina es la del "
                         "motor para esa VIT y ese lote.")
    return cuerpo, otros


def volver_seguro(v: str | None, permitido: Callable[[str], bool]) -> str | None:
    """El enlace de vuelta solo si es http(s) y su origen es uno de los que acepta el puente (CORS)."""
    if not v or len(v) > 2000:
        return None
    try:
        u = urlsplit(v)
    except ValueError:
        return None
    if u.scheme not in ("http", "https") or not u.netloc or "@" in u.netloc:
        return None
    if not permitido(f"{u.scheme}://{u.netloc}"):
        return None
    return urlunsplit(u)


def quiere_html(aceptar: str | None, formato: str | None) -> bool:
    if formato == "json":
        return False
    if formato == "html":
        return True
    a = (aceptar or "").lower()
    return "text/html" in a and not a.startswith("application/json")


QUE_HACER = {
    "escuchando": "AutoCAD está en NBESCUCHA: la lámina aparece sola en un momento. Si no aparece, mire que AutoCAD "
                  "siga escuchando (la línea de comandos dice «escuchando la app»).",
    "cargado": "En AutoCAD, escriba NBRUN y Enter: la lámina se dibuja. Para que la próxima vez se dibuje sola, deje "
               "AutoCAD en NBESCUCHA.",
    "cerrado": "AutoCAD se abre con la lámina ya dibujada (tarda unos segundos si estaba cerrado). Si NextBrick se "
               "carga al abrir AutoCAD, queda viva (NBMUEVE, NBVERIFICA); si no, APPLOAD → nextbrick.lsp. Si AutoCAD "
               "no se abre, abra el archivo a mano.",
}


def pagina(r: dict[str, Any], volver: str | None, enlace: str) -> str:
    """La página que ve quien hizo clic: qué se mandó, en qué quedó AutoCAD, qué hacer si no pasa nada. Sigue el
    pedido (GET /autocad/pendiente/{id}) y cambia a «Ya está dibujado»."""
    e = html.escape
    titulo = f"Enviado a AutoCAD: {r['vit_nombre']} en {r['lote_nombre']} · {r['veredicto_txt'].upper()}"
    archivo = f"<p class=chica>Archivo: <code>{e(r['archivo'])}</code></p>" if r.get("archivo") else ""
    nota = f"<p class=chica>{e(r['nota'])}</p>" if r.get("nota") else ""
    vuelta = f'<p><a href="{e(volver, quote=True)}">← Volver</a></p>' if volver else ""
    datos = json.dumps({"id": r["pendiente_id"], "estado": r["estado_autocad"]}).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>NextBrick · Abrir en AutoCAD</title>
<style>
body{{font:16px/1.5 -apple-system,system-ui,sans-serif;max-width:40em;margin:3em auto;padding:0 1em;color:#1E2227;background:#F6F4EF}}
h1{{font-size:1.25em;margin:0 0 .6em}}
.estado{{padding:.7em 1em;border-radius:8px;background:#FFF;border-left:6px solid #E8A33D}}
.estado.listo{{border-left-color:#2E7D32}}.estado.error{{border-left-color:#C62828}}
.chica{{font-size:.9em;color:#555}}code{{word-break:break-all}}
</style></head><body>
<h1>{e(titulo)}</h1>
<p id=estado class=estado>{e(r['instruccion'])}</p>
<p>{e(QUE_HACER[r['estado_autocad']])}</p>
{archivo}{nota}
<p class=chica>Este enlace se puede copiar y pegar en otra página o en una presentación:<br><code>{e(enlace)}</code></p>
{vuelta}
<script type="application/json" id=nb>{datos}</script>
<script>
(function(){{
  var d = JSON.parse(document.getElementById('nb').textContent), caja = document.getElementById('estado'), t0 = Date.now();
  function vuelta(){{
    fetch('/autocad/pendiente/' + encodeURIComponent(d.id), {{cache: 'no-store'}}).then(function(r){{ return r.json(); }}).then(function(p){{
      if(p.estado === 'dibujado'){{
        caja.className = 'estado listo';
        caja.textContent = 'Ya está dibujado en AutoCAD' + (p.resultado && p.resultado.veredicto_txt ? ': ' + p.resultado.veredicto_txt.toUpperCase() : '') + '.';
      }} else if(p.estado === 'error'){{
        caja.className = 'estado error'; caja.textContent = 'AutoCAD no lo dibujó: ' + (p.error || 'error') + '.';
      }} else if(Date.now() - t0 < 180000){{ setTimeout(vuelta, 1000); }}
    }}, function(){{ caja.className = 'estado error'; caja.textContent = 'Se perdió el contacto con el puente.'; }});
  }}
  setTimeout(vuelta, 800);
}})();
</script>
</body></html>
"""


def nombres(pu: "Puente", vit: str, lote: str) -> tuple[str, str]:
    return pu.datos.vit(vit).nombre or vit, pu.datos.lote(lote).nombre or lote


def veredicto_txt(v: str) -> str:
    return VEREDICTO_TXT.get(v, v)
