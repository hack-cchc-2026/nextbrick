"""El enlace «Abrir en AutoCAD»: GET /autocad/abrir?vit=…&lote=…&regimen=… (y POST con el cuerpo de /dibujar), o
un proyecto: GET /autocad/abrir?proyecto=…[&vista=2d|3d] (y POST {proyecto, vista?}).

Un enlace normal (<a href>), que sirve desde cualquier página, una lámina de la presentación o un correo en el
Mac del presentador. Lo que hace depende de lo que el puente sabe de AutoCAD (`estado_autocad`, de verdad: si la app
corre, por `ps`, y si nextbrick.lsp dio señales después de que se abrió: lisp.txt, latido-lisp.txt, escucha.txt):

  escuchando             AutoCAD está en NBESCUCHA: el pedido queda pendiente y AutoCAD lo dibuja solo.
  cargado                AutoCAD está abierto y nextbrick.lsp dio señales en esta sesión: el pedido queda pendiente y
                         hay que escribir NBRUN (en modo un clic, el puente carga NextBrick y escribe NBESCUCHA).
  abierto_sin_nextbrick  AutoCAD está abierto pero nextbrick.lsp no dio señales en esta sesión: como «cerrado».
  cerrado                AutoCAD no está abierto: el puente arma la lámina con el motor en un DXF (carpeta de
                         intercambio, abrir/) y se la pasa a AutoCAD (`open -a`). Llega dibujada, sin comandos.
              El DXF trae además el estado de NextBrick (VIT, lote y régimen, la marca de la casa y su grupo): si
              nextbrick.lsp se carga en ese dibujo, NBMUEVE, NBVERIFICA y NBMEJOR funcionan sin redibujar. Y el
              pedido queda pendiente con una nota (abrir.txt) para que nextbrick.lsp, si se carga en ESE dibujo
              antes de 3 minutos (por ejemplo, porque está en «Cargar al inicio»), lo atienda solo. En modo un clic
              (`puente.py --un-clic`), el puente espera la ventana, carga NextBrick escribiendo en la línea de
              comandos y deja AutoCAD escuchando (ver un_clic.py).

Un proyecto (los de `nextbrick_cad.proyectos.listar_proyectos()`: hoy parque-los-boldos y mirador-los-aromos) es un
dibujo hecho: el motor escribe su DXF (`exportar_dxf_3d`, con la planta y el edificio en 3D; `vista` dice cuál se ve
al abrir, por omisión la planta) en abrir/ y se lo pasa a AutoCAD con `open -a`, SIEMPRE, esté AutoCAD como esté:
nunca lo dibuja AutoLISP. Antes, si AutoCAD escuchaba (NBESCUCHA), se suelta; y la lámina que esperaba en
pendiente.lsp se descarta (nextbrick.lsp no la dibuja en el proyecto). En modo un clic (o dibuja y suelta) el puente
espera esa ventana y carga NextBrick en ESE dibujo, sin dejarlo escuchando (ver un_clic.py): lo siguiente lo escribe
la persona (NB3DMODE, NBAESTHETIC, NBOPTIMAL).

Como es un GET que hace algo, se restringe: solo 127.0.0.1, solo ids del catálogo (o de la lista de proyectos),
ninguna ruta de archivo en el pedido, y el mismo enlace dos veces en 3 s cuenta una vez. Cualquier página abierta en
este Mac puede usarlo (como el botón de la galería): lo peor que logra es dibujar un par VIT × lote del catálogo, o
abrir uno de los proyectos, en AutoCAD.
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
from nextbrick_cad.dxf3d import exportar_dxf_3d
from nextbrick_cad.escena import VEREDICTO_TXT, construir
from nextbrick_cad.motor import Evaluacion
from nextbrick_cad.proyectos import Proyecto

import un_clic as U
import vivo as V

if TYPE_CHECKING:
    from puente import Puente

ESTADOS = ("escuchando", "cargado", "abierto_sin_nextbrick", "cerrado")
REPETIDO_S = 3.0  # el mismo enlace dos veces en este lapso (un doble clic, un navegador que precarga) cuenta una
FRESCO_S = 180  # nextbrick.lsp atiende solo el pedido del enlace si se carga antes de esto (ver nb:al-cargar)
GUARDAR_DXF = 10  # DXF del enlace que se conservan en la carpeta abrir/ (láminas y proyectos, juntos)
CAMPOS_GET = {"vit", "lote", "regimen", "posicion", "escuchar", "licitacion", "preset", "volver", "formato", "proyecto",
              "vista"}
VISTAS = ("2d", "3d")  # en qué vista abre el DXF de un proyecto (2d, la planta, por omisión)
NO_USADOS = ("licitacion", "preset")  # se aceptan para que un enlace de la app no falle, pero el puente no los usa
_ID_SEGURO = re.compile(r"[^0-9A-Za-z_-]+")
_APP = re.compile(r"/AutoCAD (\d{4})\.app$")
_PROCESO = re.compile(r"/AutoCAD \d{4}\.app/Contents/MacOS/")  # la app, no AcCoreConsole (Contents/Helpers/…)


class ErrorEnlace(ValueError):
    """Un enlace que no sirve: el mensaje va tal cual al navegador (400)."""


# --------------------------------------------------------------------------- AutoCAD en este Mac


def _mdfind() -> list[str]:
    """Las apps de AutoCAD que conoce Spotlight, estén donde estén (solo lee el índice; no abre nada)."""
    try:
        p = subprocess.run(["mdfind", "kMDItemCFBundleIdentifier == 'com.autodesk.AutoCAD*'"], capture_output=True,
                           text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return []
    return [ln.strip() for ln in p.stdout.splitlines() if ln.strip()]


def buscar_autocad(*, mdfind: Callable[[], list[str]] = _mdfind, raices: tuple[Path, ...] | None = None) -> Path | None:
    """La app de AutoCAD: NEXTBRICK_AUTOCAD_APP (o `puente.py --autocad-app`) si se dio; si no, la versión más
    nueva en /Applications/Autodesk, ~/Applications/Autodesk, /Applications o ~/Applications; si no está en ninguna,
    la que encuentre Spotlight (mdfind, por su identificador com.autodesk.AutoCAD…), esté donde esté. None: no hay."""
    dada = os.environ.get("NEXTBRICK_AUTOCAD_APP", "").strip()
    if dada:
        return Path(dada).expanduser()
    halladas: list[tuple[int, Path]] = []
    if raices is None:
        raices = (Path("/Applications/Autodesk"), Path.home() / "Applications" / "Autodesk", Path("/Applications"),
                  Path.home() / "Applications")
    for raiz in raices:
        for app in [*raiz.glob("AutoCAD */AutoCAD *.app"), *raiz.glob("AutoCAD *.app")]:
            m = _APP.search(str(app))
            if m:
                halladas.append((int(m.group(1)), app))
    if not halladas:
        for ruta in mdfind():
            m = _APP.search(ruta)
            if m and Path(ruta).exists():
                halladas.append((int(m.group(1)), Path(ruta)))
    return max(halladas)[1] if halladas else None


NO_ENCONTRADO = ("No encontré AutoCAD en este Mac (busqué en /Applications, en ~/Applications y con Spotlight). "
                 "Ábrelo tú y abre el archivo con la lámina a mano; o dime dónde está: NEXTBRICK_AUTOCAD_APP="
                 "\"/ruta/AutoCAD 2027.app\" (o puente.py --autocad-app).")


def abrir_con_autocad(ruta: Path, app: Path | None = None) -> str | None:
    """`open -a <AutoCAD> <archivo>`: abre el DXF en AutoCAD (lo inicia si está cerrado). None si macOS lo
    aceptó; si no, qué pasó, en castellano. La ruta la arma el puente (nunca viene en el pedido)."""
    app = app or buscar_autocad()
    if app is None:
        return NO_ENCONTRADO
    if not app.exists():
        return (f"No encontré AutoCAD donde me dijeron: {app} no existe. Corrige NEXTBRICK_AUTOCAD_APP (o "
                "puente.py --autocad-app), o ábrelo tú y abre el archivo con la lámina a mano.")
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
    """escuchando (el latido de NBESCUCHA está al día), cerrado (la app AutoCAD no corre: `desde` es None),
    cargado (corre y nextbrick.lsp dio señales después de que se abrió: se cargó, corrió un comando NB* o mandó un
    pedido) o abierto_sin_nextbrick (corre, pero nextbrick.lsp no dio señales en esta sesión de AutoCAD)."""
    if pu.escuchando():
        return "escuchando"
    if desde is None:
        return "cerrado"
    senal = pu.lisp()["desde"]
    return "cargado" if senal is not None and senal >= desde - 1 else "abierto_sin_nextbrick"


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
        g = doc.groups.new("NB_VIVIENDA", description="Vivienda NextBrick: muévela entera y escribe NBVERIFICA")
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
    _podar(d)
    return ruta


def escribir_dxf_proyecto(carpeta: Path, proyecto: Proyecto, vista: str, id_: str) -> Path:
    """El DXF del proyecto (planta y edificio en 3D; abre en `vista`) en <carpeta>/abrir/, con un nombre nuevo
    (proyecto-<id>-<pedido>.dxf), y deja solo los últimos GUARDAR_DXF. El nombre sale del id ya validado contra la
    lista de proyectos y del id del pedido, limpiados igual: nada de la ruta viene del pedido."""
    if vista not in VISTAS:
        raise ValueError("La vista debe ser 2d o 3d.")
    d = carpeta / "abrir"
    d.mkdir(parents=True, exist_ok=True)
    nombre = "-".join(_ID_SEGURO.sub("", x)[:60] for x in ("proyecto", proyecto.id, id_)) + ".dxf"
    ruta = exportar_dxf_3d(proyecto, d / nombre, vista=vista)
    _podar(d)
    return ruta


def _podar(d: Path) -> None:
    """Deja en abrir/ solo los últimos GUARDAR_DXF archivos del enlace (láminas nextbrick-*, proyectos proyecto-*)."""
    def edad(p: Path) -> float:
        try:
            return p.stat().st_mtime
        except OSError:
            return 0.0

    todos = sorted([*d.glob("nextbrick-*.dxf"), *d.glob("proyecto-*.dxf")], key=edad)
    for p in todos[:-GUARDAR_DXF]:
        try:
            p.unlink()
        except OSError:
            pass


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
    """De ?vit=…&lote=…&regimen=…&posicion=x,y,giro al cuerpo de /dibujar (o de ?proyecto=…&vista=… al de un
    proyecto), y lo demás (volver, formato, avisos). posicion: tres números separados por comas, con punto decimal
    (metros, metros, grados). Si viene `proyecto` (aunque vacío), va en el cuerpo: el servidor lo valida."""
    pares = parse_qsl(consulta, keep_blank_values=True, max_num_fields=20)
    vistos: dict[str, str] = {}
    for k, val in pares:
        if k not in CAMPOS_GET:
            raise ErrorEnlace(f"Parámetro desconocido: {k[:40]}. Usa vit, lote, regimen y posicion (o proyecto y "
                              "vista).")
        if k in vistos:
            raise ErrorEnlace(f"El parámetro {k} viene dos veces.")
        vistos[k] = val
    cuerpo: dict[str, Any] = {k: vistos[k] for k in ("vit", "lote", "regimen") if vistos.get(k)}
    cuerpo.update({k: vistos[k] for k in ("proyecto", "vista") if k in vistos})
    if vistos.get("escuchar"):
        if vistos["escuchar"] not in ("0", "1"):
            raise ErrorEnlace("escuchar: 1 (dejar AutoCAD escuchando) o 0.")
        cuerpo["escuchar"] = vistos["escuchar"] == "1"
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
        otros["nota"] = (f"{' y '.join(ignorados)}: el puente de AutoCAD todavía no los usa; "
                         + ("el dibujo es el del proyecto." if "proyecto" in vistos else
                            "la lámina es la del motor para esa VIT y ese lote."))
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
    "escuchando": "AutoCAD está en NBESCUCHA: la lámina aparece sola en un momento. Si no aparece, mira que AutoCAD "
                  "siga escuchando (la línea de comandos dice «escuchando la app»).",
    "cargado": "En AutoCAD, escribe NBRUN y Enter: la lámina se dibuja.",
    "abierto_sin_nextbrick": "AutoCAD está abierto, pero NextBrick no está cargado: carga NextBrick (en AutoCAD, "
                             "APPLOAD → nextbrick.lsp → Cargar) y escribe NBESCUCHA; desde ahí, cada pedido se dibuja "
                             "solo.",
    "cerrado": "AutoCAD está cerrado: «Abrir en AutoCAD» lo abre con la lámina ya dibujada (tarda unos segundos). "
               "Para moverla o verificarla, carga NextBrick (APPLOAD → nextbrick.lsp) y escribe NBESCUCHA.",
}
QUE_HACER_ABIERTO = ("AutoCAD se abre con la lámina ya dibujada (tarda unos segundos si estaba cerrado). Si NextBrick "
                     "se carga al abrir AutoCAD, queda viva (NBMUEVE, NBVERIFICA); si no, APPLOAD → nextbrick.lsp y "
                     "NBESCUCHA. Si AutoCAD no se abre, abre el archivo a mano.")
QUE_HACER_UN_CLIC = {
    "escuchando": QUE_HACER["escuchando"],
    "cargado": "Modo un clic: al pedir, el puente vuelve a cargar NextBrick en AutoCAD, lo dibuja y deja AutoCAD "
               "escuchando. AutoCAD tiene que poder quedar al frente, sin diálogos abiertos.",
    "abierto_sin_nextbrick": "Modo un clic: al pedir, el puente abre la lámina en AutoCAD, carga NextBrick (escribe en "
                             "la línea de comandos) y deja AutoCAD escuchando. No escribas en AutoCAD mientras tanto.",
    "cerrado": "Modo un clic: al pedir, el puente abre AutoCAD con la lámina, carga NextBrick y deja AutoCAD "
               "escuchando (tarda unos segundos; no escribas en AutoCAD mientras tanto).",
}
QUE_HACER_SUELTA = {  # puente --dibuja-y-suelta (= --teclas): el modo recomendado para una demo
    "escuchando": QUE_HACER["escuchando"],
    "cargado": "Modo dibuja y suelta: al pedir, el puente escribe NBRUN en AutoCAD (o vuelve a cargar NextBrick si "
               "hace falta) y lo dibuja; después AutoCAD queda libre. AutoCAD tiene que poder quedar al frente, sin "
               "diálogos abiertos.",
    "abierto_sin_nextbrick": "Modo dibuja y suelta: al pedir, el puente carga NextBrick en AutoCAD (escribe en la "
                             "línea de comandos) y lo dibuja; después AutoCAD queda libre. No escribas en AutoCAD "
                             "mientras tanto.",
    "cerrado": "Modo dibuja y suelta: al pedir, el puente abre AutoCAD con la lámina y carga NextBrick; después "
               "AutoCAD queda libre (tarda unos segundos; no escribas en AutoCAD mientras tanto).",
}
SOLTAR = ("Mientras AutoCAD escucha no se puede usar: Esc en AutoCAD, o «Soltar AutoCAD» en la app, lo devuelve "
          "(y solo, tras 60 s sin pedidos).")
# después de apretar «Abrir en AutoCAD» (o de un pedido que ya espera) no se dice que se apriete otra vez
QUE_HACER_PEDIDO_CERRADO = ("AutoCAD está cerrado: ábrelo, carga NextBrick (APPLOAD → nextbrick.lsp) y escribe NBRUN; "
                            "el pedido te espera.")
QUE_HACER_SIN_ABRIR = ("No pude abrir AutoCAD: ábrelo tú y abre a mano el archivo con la lámina (abajo); para moverla "
                       "o verificarla, carga NextBrick (APPLOAD → nextbrick.lsp).")
DESACTUALIZADO = "NextBrick en AutoCAD está desactualizado: vuelve a cargarlo con APPLOAD"


def que_hacer(estado: str, modo: str = "manual", *, accion: str | None = None, desactualizado: bool = False) -> str:
    """Qué hacer ahora, en castellano y sin rutas, según el estado real de AutoCAD y el modo del puente. Nunca dice
    «escriba NBRUN» si NextBrick no está cargado."""
    if accion == "abierto" and modo == "manual":
        texto = QUE_HACER_ABIERTO
    elif accion == "error_al_abrir":
        texto = QUE_HACER_SIN_ABRIR
    elif accion == "pendiente" and estado == "cerrado":
        texto = QUE_HACER_PEDIDO_CERRADO
    elif accion in ("abierto", "un_clic"):
        fin = "deja AutoCAD escuchando" if modo == "un_clic" else "después AutoCAD queda libre"
        texto = (f"El puente lo hace solo: abre la lámina si hace falta, carga NextBrick, la dibuja y {fin}. Esta "
                 "página muestra cada paso; si uno falla, dice qué hacer a mano.")
    else:
        texto = {"un_clic": QUE_HACER_UN_CLIC, "teclas": QUE_HACER_SUELTA}.get(modo, QUE_HACER)[estado]
    if estado == "escuchando" or (modo == "un_clic" and accion in ("abierto", "un_clic")):
        texto += " " + SOLTAR
    if desactualizado:
        cola = " (si está escuchando, primero Esc)" if estado == "escuchando" else ""
        texto = f"{DESACTUALIZADO}{cola} → nextbrick.lsp → Cargar. " + texto
    return texto


def que_hacer_proyecto(modo: str, accion: str, vista: str = "2d") -> str:
    """Qué hacer con un proyecto que se abrió (o no se pudo abrir), según el modo del puente. Siempre termina con los
    comandos que siguen (NB3DMODE, NBAESTHETIC, NBOPTIMAL); nunca NBRUN ni NBESCUCHA."""
    cmds, en = U.COMANDOS_PROYECTO[vista], U.VISTA_TXT[vista]
    if accion == "error_al_abrir":
        return ("No pude abrir AutoCAD: ábrelo tú y abre a mano el archivo del proyecto (abajo). Si NextBrick no "
                "está cargado en ese dibujo, cárgalo una vez: APPLOAD → nextbrick.lsp → Cargar. Después, en "
                f"AutoCAD: {cmds}.")
    if modo == "manual":
        return (f"AutoCAD abre el proyecto {en} (tarda unos segundos si estaba cerrado). Si NextBrick no está cargado "
                "en ese dibujo (cada dibujo tiene el suyo; con «Cargar al inicio» se carga solo), cárgalo una vez: "
                f"APPLOAD → nextbrick.lsp → Cargar. Después, en AutoCAD: {cmds}. Si AutoCAD no se abre, abre el "
                "archivo a mano.")
    return (f"El puente lo hace solo: abre el proyecto {en} y carga NextBrick en ese dibujo; AutoCAD queda libre "
            f"(nunca escuchando). No escribas en AutoCAD mientras tanto. Después, en AutoCAD: {cmds}. Esta página "
            "muestra cada paso; si uno falla, dice qué hacer a mano.")


def listo_manual(vista: str = "2d") -> str:
    """El paso final de un proyecto en modo manual: se abrió, pero el puente no sabe si NextBrick está cargado."""
    return (f"Enviado: AutoCAD abre el proyecto {U.VISTA_TXT[vista]}. Si NextBrick no está cargado en ese dibujo, "
            "cárgalo una vez (APPLOAD → nextbrick.lsp → Cargar); después, en AutoCAD: "
            f"{U.COMANDOS_PROYECTO[vista]}.")


def pagina(r: dict[str, Any], volver: str | None, enlace: str) -> str:
    """La página que ve quien hizo clic: qué se mandó, en qué quedó AutoCAD, qué hacer si no pasa nada. Sigue el
    pedido (GET /autocad/pendiente/{id}) y cambia a «Ya está dibujado» (un proyecto: a «El proyecto está
    abierto…», con los comandos que siguen)."""
    e = html.escape
    proyecto = bool(r.get("proyecto"))
    comandos = ""
    if proyecto:
        vista = r.get("vista") if r.get("vista") in VISTAS else "2d"
        titulo = f"Enviado a AutoCAD: {r['proyecto_nombre']} · se abre {U.VISTA_TXT[vista]}"
        comandos = ("<p>Después, en AutoCAD (con NextBrick cargado en ese dibujo):</p><ul>"
                    + "".join(f"<li><code>{e(c)}</code> {e(t)}</li>" for c, t in U.COMANDOS_LISTA[vista]) + "</ul>")
    else:
        titulo = f"Enviado a AutoCAD: {r['vit_nombre']} en {r['lote_nombre']} · {r['veredicto_txt'].upper()}"
    archivo = f"<p class=chica>Archivo: <code>{e(r['archivo'])}</code></p>" if r.get("archivo") else ""
    nota = f"<p class=chica>{e(r['nota'])}</p>" if r.get("nota") else ""
    vuelta = f'<p><a href="{e(volver, quote=True)}">← Volver</a></p>' if volver else ""
    datos = json.dumps({"id": r["pendiente_id"], "estado": r["estado_autocad"], "proyecto": proyecto}).replace(
        "</", "<\\/")
    que = r.get("que_hacer") or QUE_HACER[r["estado_autocad"]]
    return f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Brickies by NextBrick · Abrir en AutoCAD</title>
<style>
body{{font:16px/1.5 -apple-system,system-ui,sans-serif;max-width:40em;margin:3em auto;padding:0 1em;color:#1E2227;background:#F6F4EF}}
h1{{font-size:1.25em;margin:0 0 .6em}}
.estado{{padding:.7em 1em;border-radius:8px;background:#FFF;border-left:6px solid #E8A33D}}
.estado.listo{{border-left-color:#2E7D32}}.estado.error{{border-left-color:#C62828}}
.chica{{font-size:.9em;color:#555}}code{{word-break:break-all}}
button{{font:inherit;padding:.4em 1em;border-radius:6px;border:1px solid #1E2227;background:#FFF;cursor:pointer}}
</style></head><body>
<h1>{e(titulo)}</h1>
<p id=estado class=estado>{e(r['instruccion'])}</p>
<p id=paso class=chica></p>
<p>{e(que)}</p>
{comandos}{archivo}{nota}
<p><button id=soltar type=button hidden>Soltar AutoCAD</button> <span id=soltado class=chica></span></p>
<p class=chica>Este enlace se puede copiar y pegar en otra página o en una presentación:<br><code>{e(enlace)}</code></p>
{vuelta}
<script type="application/json" id=nb>{datos}</script>
<script>
(function(){{
  var d = JSON.parse(document.getElementById('nb').textContent), caja = document.getElementById('estado'),
      paso = document.getElementById('paso'), t0 = Date.now(), soltar = document.getElementById('soltar'),
      soltado = document.getElementById('soltado');
  // «Soltar AutoCAD»: visible mientras AutoCAD escucha (o va a quedar escuchando); AutoCAD vuelve a ser tuyo
  function mirarEscucha(){{
    fetch('/autocad/estado', {{cache: 'no-store'}}).then(function(r){{ return r.json(); }}).then(function(e){{
      // un proyecto nunca deja AutoCAD escuchando: el botón solo si de verdad escucha
      var u = e.un_clic, va = !d.proyecto && u && u.en_curso && !u.solo_cargar && e.modo === 'un_clic';
      soltar.hidden = !(e.escuchando || va);
      if(Date.now() - t0 < 600000){{ setTimeout(mirarEscucha, 2000); }}
    }}, function(){{}});
  }}
  soltar.addEventListener('click', function(){{
    soltar.disabled = true;
    fetch('/autocad/soltar', {{method: 'POST'}}).then(function(r){{ return r.json(); }}).then(function(r){{
      soltado.textContent = r.instruccion || ''; soltar.disabled = false;
    }}, function(){{ soltado.textContent = 'No se pudo hablar con el puente.'; soltar.disabled = false; }});
  }});
  mirarEscucha();
  function vuelta(){{
    fetch('/autocad/pendiente/' + encodeURIComponent(d.id), {{cache: 'no-store'}}).then(function(r){{ return r.json(); }}).then(function(p){{
      if(p.accion === 'proyecto'){{  // abierto (listo) o error; mientras tanto, el paso
        if(p.estado === 'abierto'){{
          caja.className = 'estado listo'; caja.textContent = p.paso_txt; paso.textContent = ''; return;
        }}
        if(p.estado === 'error'){{
          caja.className = 'estado error';
          caja.textContent = p.paso_txt || ('No se pudo: ' + (p.error || 'error') + '.'); return;
        }}
      }}
      var sigue = p.paso && p.paso !== 'dibujado' && p.paso !== 'error' && p.paso !== 'esperando';
      if(p.accion !== 'proyecto' && p.estado === 'dibujado' && !sigue){{
        caja.className = 'estado listo';
        caja.textContent = 'Ya está dibujado en AutoCAD' + (p.resultado && p.resultado.veredicto_txt ? ': ' + p.resultado.veredicto_txt.toUpperCase() : '') + '.';
        paso.textContent = p.paso_txt && p.paso_txt !== 'Ya está dibujado' ? p.paso_txt.replace(/^Ya está dibujado( · )?/, '') : '';
        return;
      }}
      if(p.accion !== 'proyecto' && p.estado === 'error'){{
        caja.className = 'estado error'; caja.textContent = 'AutoCAD no lo dibujó: ' + (p.error || 'error') + '.';
        return;
      }}
      if(p.paso === 'error'){{ caja.className = 'estado error'; caja.textContent = p.paso_txt; }}
      else if(p.paso_txt){{ caja.className = 'estado'; caja.textContent = p.paso_txt; }}
      if(Date.now() - t0 < 180000){{ setTimeout(vuelta, 1000); }}
      else {{ paso.textContent = 'Dejé de mirar (3 minutos). Si AutoCAD lo dibuja después, igual queda dibujado.'; }}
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
