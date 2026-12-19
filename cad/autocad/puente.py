"""Puente entre AutoCAD y el motor: vigila ~/nextbrick-cad/, llama al motor y contesta en AutoLISP.

    cd cad && uv run python autocad/puente.py            # deja esta Terminal abierta durante la demo
    cd cad && uv run python autocad/puente.py --un-clic  # además carga NextBrick y escribe NBESCUCHA (un_clic.py)

AutoCAD (nextbrick.lsp) deja un pedido `req-<id>.json`; el puente lo toma (lo renombra, así dos
puentes nunca atienden el mismo), llama al motor y escribe `res-<id>.lsp` de una vez (a un
temporal y luego renombra). Cada pedido deja una línea en la Terminal, pensada para leerse en el
escenario. Cuando AutoCAD termina de dibujar deja `hecho-<id>.txt` y el puente lo anota.

Acciones:
  dibujar    VIT + lote + régimen → el motor elige dónde poner la casa y se dibuja todo
  mejor      igual que dibujar, e informa cuánto se movió la casa desde donde estaba
  verificar  la huella y el lote tal como están dibujados → se verifican y se redibuja todo
  leer       solo lee la huella y el lote (para un agente); no cambia el dibujo
  demo       una escena de NBDEMO, la demo guiada (ver demo.py)
  mover      NBMUEVE: mueve la casa dibujada (en los términos del lote), la verifica y redibuja (ver mover.py)

Otros archivos de la carpeta: `puente.txt` (latido: la hora, cada segundo), `catalogo.lsp`
(VIT y lotes para las listas de NBVIT y NBLOTE), `ultimo.json` (el último resultado, para el MCP),
`pendiente.lsp` (lo que pidió un agente o la app web; AutoCAD lo ejecuta con NBRUN o NBESCUCHA),
`escucha.txt` (latido de NBESCUCHA mientras AutoCAD escucha a la app), `lisp.txt` (nextbrick.lsp se cargó: versión,
dibujo y, si lo cargó el puente, el saludo), `latido-lisp.txt` (cada comando NB*: hora, versión y dibujo) y
`un-clic.txt` (el puente va a cargar nextbrick.lsp escribiendo en AutoCAD: ver un_clic.py).

Además, salvo con `--sin-http`, un servidor HTTP local (solo 127.0.0.1, puerto 8765) para que la app web
pida dibujos y lea lo que AutoCAD muestra: ver servidor_local.py y el contrato en LEEME.md.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import threading
import time
import traceback
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))  # entmake.py y vivo.py, junto a este archivo

import ezdxf  # noqa: E402
from nextbrick_cad import servicios as S  # noqa: E402
from nextbrick_cad.datos import Datos, ErrorDatos, cargar_datos  # noqa: E402
from nextbrick_cad.dxf import APPID, MARCA_ORDEN_VIT, VAR_FRENTE, VAR_LOTE, VAR_REGIMEN, VAR_VIT, verificar_dxf  # noqa: E402
from nextbrick_cad.emplazar import Posicion  # noqa: E402
from nextbrick_cad.escena import VEREDICTO_TXT  # noqa: E402
from nextbrick_cad.formato import m as fm  # noqa: E402
from nextbrick_cad.formato import num_es  # noqa: E402
from nextbrick_cad.motor import Evaluacion, evaluar  # noqa: E402
from shapely.geometry import Polygon  # noqa: E402

import entmake as E  # noqa: E402
import vivo as V  # noqa: E402

REGIMENES = ("general", "art_6_2_9")
OTRO = {"general": "art_6_2_9", "art_6_2_9": "general"}
ACCIONES = ("dibujar", "mejor", "verificar", "leer", "demo", "mover")
CADUCA_PEDIDO_S = 60  # nextbrick.lsp deja de esperar a los 15 s: un pedido más viejo ya no lo espera nadie
CADUCA_RESPUESTA_S = 300
LATIDO_ESCUCHA_S = 4.0  # NBESCUCHA escribe escucha.txt cada segundo: más viejo que esto, ya no escucha
LSP = Path(__file__).resolve().with_name("nextbrick.lsp")
_VERSION_LSP = re.compile(r'\(setq nb:\*version\* "([^"]+)"\)')
_VERSION_LINEA = re.compile(r"^nextbrick\.lsp (\S+) cargado")


def carpeta_defecto() -> Path:
    return Path(os.environ.get("NEXTBRICK_AUTOCAD_DIR") or (Path.home() / "nextbrick-cad")).expanduser()


def hora_cdate(t: float | None = None) -> str:
    """La hora con el formato de la variable CDATE de AutoCAD (AAAAMMDD.HHMMSS), que nextbrick.lsp compara."""
    return time.strftime("%Y%m%d.%H%M%S", time.localtime(t))


def escribir_atomico(ruta: Path, texto: str) -> None:
    tmp = ruta.with_name(ruta.name + ".tmp")
    tmp.write_text(texto, encoding="utf-8")
    os.replace(tmp, ruta)


def nuevo_id() -> str:
    """Un id de pedido nuevo: la hora y seis letras al azar (AAAAMMDD-HHMMSS-xxxxxx)."""
    return time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]


def dejar_pendiente(carpeta: Path | str, accion: str, *args: str) -> str:
    """Escribe pendiente.lsp: una lista de textos ("accion" "id" ...) que nextbrick.lsp lee con read y ejecuta
    con NBRUN (o solo, si está en NBESCUCHA). Hay un solo pedido pendiente: uno nuevo reemplaza al anterior.
    Devuelve el id del pedido."""
    c = Path(carpeta).expanduser()
    c.mkdir(parents=True, exist_ok=True)
    id_ = nuevo_id()
    linea = "(" + " ".join(E.texto_lisp(x) for x in (accion, id_, *args)) + ")\n"
    escribir_atomico(c / "pendiente.lsp", linea)
    return id_


def version_en_disco(lsp: Path = LSP) -> str | None:
    """La versión de nextbrick.lsp en el disco (la que se cargaría ahora con APPLOAD)."""
    try:
        m = _VERSION_LSP.search(lsp.read_text(encoding="utf-8"))
    except OSError:
        return None
    return m.group(1) if m else None


def leer_claves(ruta: Path) -> tuple[dict[str, str], float | None]:
    """Las líneas «clave=valor» de un archivo de nextbrick.lsp (lisp.txt, latido-lisp.txt) y su hora de escritura.
    La primera línea de lisp.txt («nextbrick.lsp 1.3 cargado en …», también la de versiones viejas) da la versión."""
    try:
        t = ruta.stat().st_mtime
        texto = ruta.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}, None
    out: dict[str, str] = {}
    lineas = texto.splitlines()
    if lineas:
        m = _VERSION_LINEA.match(lineas[0].strip())
        if m:
            out["version"] = m.group(1)
    for ln in lineas:
        k, sep, v = ln.partition("=")
        if sep and k.strip() and " " not in k.strip():
            out[k.strip()] = v.strip()
    return out, t


def edad_archivo(ruta: Path) -> float | None:
    """Segundos desde la última escritura del archivo, o None si no existe."""
    try:
        return time.time() - ruta.stat().st_mtime
    except FileNotFoundError:
        return None


class ErrorPedido(ValueError):
    """Un pedido que el motor no puede atender; el mensaje va tal cual a la línea de comandos."""


@dataclass
class Respuesta:
    texto: str  # el programa AutoLISP
    info: dict[str, Any] = field(default_factory=dict)  # para ultimo.json
    resumen: str = ""  # la línea del registro


# --------------------------------------------------------------------------- geometría de lo dibujado


def _puntos(v: Any, que: str) -> list[tuple[float, float]]:
    if not isinstance(v, list) or len(v) < 3:
        raise ErrorPedido(f"{que.capitalize()} llegó sin vértices suficientes desde AutoCAD.")
    try:
        pts = [(float(p[0]), float(p[1])) for p in v]
    except (TypeError, ValueError, IndexError) as e:
        raise ErrorPedido(f"{que.capitalize()} llegó con coordenadas que no son números.") from e
    if not all(math.isfinite(c) for p in pts for c in p):
        raise ErrorPedido(f"{que.capitalize()} llegó con coordenadas no finitas.")
    return pts


def documento_dibujado(lote: list, huella: list, *, vit: str | None, lote_id: str | None, regimen: str,
                       frente: int | None, marcada: bool = False) -> ezdxf.document.Drawing:
    """Un DXF en memoria con lo que hay en AutoCAD: así se verifica con el mismo `verificar_dxf` del motor.

    `marcada`: la polilínea de AutoCAD conserva la marca del motor (XDATA NEXTBRICK), o sea, es la que
    dibujó NextBrick, quizás movida o girada: su vértice 0 sigue siendo el 0 de la VIT y el motor sabe
    qué fachada tiene ventanas aunque la forma sea simétrica."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 6
    msp = doc.modelspace()
    msp.add_lwpolyline(lote, format="xy", close=True, dxfattribs={"layer": "NB-LOTE"})
    pl = msp.add_lwpolyline(huella, format="xy", close=True, dxfattribs={"layer": "NB-HUELLA"})
    if marcada:
        doc.appids.add(APPID)
        pl.set_xdata(APPID, [(1000, MARCA_ORDEN_VIT)])
    cv = doc.header.custom_vars
    if vit:
        cv.append(VAR_VIT, vit)
    if lote_id:
        cv.append(VAR_LOTE, lote_id)
    if frente is not None:
        cv.append(VAR_FRENTE, str(int(frente)))
    cv.append(VAR_REGIMEN, regimen)
    return doc


def _falla(dib: V.Dibujo) -> str:
    """« · falla: distancia a los vecinos, rasantes» para la línea del registro, o ""."""
    resto = dib.lineas[0].partition("falla: ")[2]
    return f" · falla: {resto}" if resto else ""


def posicion_de(v: Any) -> Posicion | None:
    """{"x", "y", "rotacion_grados"} o [x, y, rotación] (números o textos con números) → Posicion; None si no viene."""
    if v in (None, "", [], {}):
        return None
    try:
        if isinstance(v, dict):
            x, y, r = v["x"], v["y"], v.get("rotacion_grados") or 0
        else:
            x, y, r = (list(v) + [0])[:3]
        pos = Posicion(float(x), float(y), float(r or 0))
    except (KeyError, TypeError, ValueError) as e:
        raise ErrorPedido("La posición debe ser {\"x\": metros, \"y\": metros, \"rotacion_grados\": grados}.") from e
    if not all(math.isfinite(c) and abs(c) < 1e5 for c in (pos.x, pos.y, pos.rotacion_grados)):
        raise ErrorPedido("La posición trae números no finitos o demasiado grandes.")
    return pos


def _parecido(a: list[tuple[float, float]], b: list[tuple[float, float]]) -> float:
    """Área de la diferencia simétrica relativa al área de b (0 = iguales)."""
    pa, pb = Polygon(a).buffer(0), Polygon(b).buffer(0)
    return pa.symmetric_difference(pb).area / max(pb.area, 1e-9)


# --------------------------------------------------------------------------- el puente


class Puente:
    def __init__(self, carpeta: Path | str | None = None, datos: Datos | None = None, *,
                 registro: Callable[[str], None] | None = None, colores: bool | None = None) -> None:
        self.carpeta = Path(carpeta).expanduser() if carpeta else carpeta_defecto()
        self.datos = datos if datos is not None else cargar_datos()
        self._registro = registro or (lambda s: print(s, flush=True))
        self.colores = sys.stdout.isatty() if colores is None else colores
        self._ultimo_latido = 0.0
        self._ultimo: dict[str, Any] = {}
        self.inicio = time.time()
        # para la app web (servidor_local.py): el último veredicto dibujado y el estado de cada pedido pendiente
        self.cerrojo = threading.RLock()
        self.ultimo_veredicto: dict[str, Any] | None = None
        self.pedidos_app: dict[str, dict[str, Any]] = {}  # id del pendiente → {"estado", "resultado", "error", …}
        self._req_a_pendiente: dict[str, str] = {}  # id del pedido de AutoCAD → id del pendiente que lo originó
        self.actividad_autocad: float | None = None  # hora del último pedido o «hecho» de AutoCAD
        self._version_pedido: tuple[float, str, str] | None = None  # (hora, versión, dibujo) del último pedido de AutoCAD
        self._aviso_version: str | None = None  # la versión vieja que ya se avisó en la Terminal
        self._disco: tuple[float, str | None] | None = None  # (mtime, versión) de nextbrick.lsp en el disco

    # ---- archivos

    def ruta(self, nombre: str) -> Path:
        return self.carpeta / nombre

    def preparar(self) -> None:
        self.carpeta.mkdir(parents=True, exist_ok=True)
        self.escribir_catalogo()
        self.latido(forzar=True)

    def latido(self, forzar: bool = False) -> None:
        ahora = time.time()
        if forzar or ahora - self._ultimo_latido >= 1.0:
            escribir_atomico(self.ruta("puente.txt"), f"{hora_cdate(ahora)}\n{os.getpid()}\n")
            self._ultimo_latido = ahora

    def escribir_catalogo(self) -> None:
        """catalogo.lsp: una lista por línea, ("vit" id descripción) o ("lote" id descripción)."""
        lineas = [";;; NextBrick · catálogo para NBVIT y NBLOTE (lo escribe puente.py)"]
        for v in S.listar_vit(self.datos):
            pisos = f"{v['pisos']} piso" + ("" if v['pisos'] == 1 else "s")
            desc = f"{v['nombre']} · {pisos} · {num_es(v['huella_m'][0])} × {num_es(v['huella_m'][1])} m"
            lineas.append(f"({E.texto_lisp('vit')} {E.texto_lisp(v['id'])} {E.texto_lisp(desc)})")
        for lo in S.listar_lotes(self.datos):
            desc = " · ".join(x for x in [lo.get("nombre"), lo.get("comuna")] if x)
            lineas.append(f"({E.texto_lisp('lote')} {E.texto_lisp(lo['id'])} {E.texto_lisp(desc)})")
        escribir_atomico(self.ruta("catalogo.lsp"), "\n".join(lineas) + "\n")

    def _escribir_ultimo(self, info: dict[str, Any]) -> None:
        info = {**info, "hora": info.get("hora") or time.strftime("%Y-%m-%dT%H:%M:%S")}
        with self.cerrojo:
            self._ultimo = info
            if info.get("veredicto") and info.get("vit") and not info.get("error"):
                self.ultimo_veredicto = info
        escribir_atomico(self.ruta("ultimo.json"), json.dumps(info, ensure_ascii=False, indent=2))

    def escuchando(self) -> bool:
        """¿Está AutoCAD en NBESCUCHA (escucha.txt al día)?"""
        e = edad_archivo(self.ruta("escucha.txt"))
        return e is not None and e < LATIDO_ESCUCHA_S

    def soltar(self, motivo: str = "«Soltar AutoCAD» en la app") -> dict[str, Any]:
        """Pide a NBESCUCHA que suelte AutoCAD: soltar.txt, que nextbrick.lsp 1.4 mira en cada vuelta (0,2 s). Si en
        AutoCAD hay un nextbrick.lsp más viejo y no hay un pedido esperando, deja además «fin-escucha» en
        pendiente.lsp (lo que ese entiende). Siempre se escribe: un latido atrasado no impide soltar."""
        estaba = self.escuchando()
        escribir_atomico(self.ruta("soltar.txt"), hora_cdate() + "\n")
        li = self.lisp()
        viejo = bool(li.get("version") and li.get("version") != li.get("version_archivo"))
        fin = False
        if estaba and viejo and not self.ruta("pendiente.lsp").exists():  # no reemplaza un pedido que espera
            dejar_pendiente(self.carpeta, "fin-escucha")
            fin = True
        self.anotar(self._c(f"soltar AutoCAD ({motivo})" + (": AutoCAD escuchaba, deja de escuchar en menos de un "
                                                            "segundo" if estaba else ": AutoCAD no estaba escuchando"),
                            "amarillo"))
        return {"escuchaba": estaba, "fin_escucha": fin}

    def olvidar(self, motivo: str = "«Reiniciar la demo» en la app") -> dict[str, Any]:
        """Deja el puente como recién encendido: descarta los pedidos que AutoCAD todavía no tomó (pendiente.lsp y
        los anotados), olvida el último resultado (ultimo.json) y borra los avisos sueltos de la carpeta. No toca lo
        que AutoCAD está dibujando en este momento ni borra nada del dibujo: el próximo pedido reemplaza la lámina."""
        with self.cerrojo:
            descartados = self.descartar_pedidos("Se reinició la demo antes de que AutoCAD lo tomara.")
            habia = self.ultimo_veredicto is not None or self.ruta("ultimo.json").exists()
            self.ultimo_veredicto = None
        for nombre in ("pendiente.lsp", "ultimo.json", "un-clic.txt"):
            try:
                self.ruta(nombre).unlink()
            except OSError:
                pass
        self.anotar(self._c(f"reiniciar la demo ({motivo}): {descartados} pedido(s) descartado(s)"
                            + (", último resultado olvidado" if habia else ""), "amarillo"))
        return {"pedidos_descartados": descartados, "habia_ultimo": habia}

    def descartar_pedidos(self, motivo: str) -> int:
        """Los pedidos de la app que AutoCAD todavía no tomó quedan en `error` con `motivo` (lo que AutoCAD está
        dibujando ahora no se toca). Devuelve cuántos. No borra archivos: eso lo decide quien llama."""
        n = 0
        with self.cerrojo:
            for p in self.pedidos_app.values():
                if p["estado"] == "pendiente" and not p.get("en_curso"):
                    p.update(estado="error", error=motivo)
                    n += 1
        return n

    def version_disco(self) -> str | None:
        """La versión de nextbrick.lsp en el disco (se vuelve a leer si el archivo cambió)."""
        try:
            t = LSP.stat().st_mtime
        except OSError:
            return None
        if self._disco is None or self._disco[0] != t:
            self._disco = (t, version_en_disco(LSP))
        return self._disco[1]

    def lisp(self) -> dict[str, Any]:
        """Lo que se sabe de nextbrick.lsp en AutoCAD, por sus señales: `desde` (la última: se cargó o corrió un
        comando NB*), `carga` (cuándo se cargó), `dibujo` (en qué dibujo, según la última señal), `version` (la de la
        última señal, también la que traen los pedidos de AutoCAD), `saludo` (el id, si lo cargó el puente) y
        `desactualizado` (esa versión no es la del archivo en el disco)."""
        carga, t_carga = leer_claves(self.ruta("lisp.txt"))
        latido, t_latido = leer_claves(self.ruta("latido-lisp.txt"))
        senales = [(t, d) for t, d in ((t_carga, carga), (t_latido, latido)) if t is not None]
        with self.cerrojo:
            vp = self._version_pedido
        if vp is not None:
            senales.append((vp[0], {"version": vp[1], "dibujo": vp[2]}))
        senales.sort(key=lambda x: x[0])
        desde = senales[-1][0] if senales else None
        dibujo = next((d["dibujo"] for _, d in reversed(senales) if d.get("dibujo")), None)
        version = next((d["version"] for _, d in reversed(senales) if d.get("version")), None)
        disco = self.version_disco()
        desactualizado = bool(version and disco and version != disco)
        if desactualizado:
            self._avisar_version(str(version), disco)
        return {"desde": desde, "carga": t_carga, "dibujo": dibujo, "version": version, "version_archivo": disco,
                "saludo": carga.get("saludo") or None, "desactualizado": desactualizado}

    def _avisar_version(self, v: str, disco: str | None) -> None:
        """Una vez por versión vieja: la línea en la Terminal del puente."""
        if not disco or v == disco or self._aviso_version == v:
            return
        self._aviso_version = v
        self.anotar(self._c(f"NextBrick en AutoCAD está desactualizado ({v}; el archivo es {disco}): vuelve a "
                            f"cargarlo con APPLOAD → {LSP}", "amarillo"))

    def _ver_version(self, pedido: dict[str, Any]) -> None:
        """Cada pedido de AutoCAD trae la versión de nextbrick.lsp que lo hizo: si no es la del disco, se avisa una vez."""
        v = pedido.get("version_lisp")
        if not isinstance(v, str) or not v:
            return
        with self.cerrojo:
            self._version_pedido = (time.time(), v, str(pedido.get("dibujo") or ""))
        self._avisar_version(v, self.version_disco())

    def nuevo_pedido_app(self, id_: str, accion: str, datos: dict[str, Any], args: tuple[str, ...] = ()) -> None:
        """Anota un pedido que la app dejó en pendiente.lsp; el anterior, si no se ejecutó, queda reemplazado."""
        with self.cerrojo:
            for otro in self.pedidos_app.values():
                if otro["estado"] == "pendiente" and not otro.get("en_curso"):
                    otro.update(estado="error", error="Lo reemplazó un pedido más nuevo antes de que AutoCAD lo tomara.")
            self.pedidos_app[id_] = {"id": id_, "accion": accion, "estado": "pendiente", "pedido": datos,
                                     "args": (accion, *args), "creado": time.time(), "resultado": None, "error": None}
            if len(self.pedidos_app) > 200:  # solo los recientes
                for k in sorted(self.pedidos_app, key=lambda k: self.pedidos_app[k]["creado"])[:50]:
                    del self.pedidos_app[k]

    def pendiente_igual(self, accion: str, args: tuple[str, ...]) -> dict[str, Any] | None:
        """El pedido de la app que sigue esperando en pendiente.lsp con la misma acción y los mismos datos (VIT, lote,
        régimen, posición), o None. Así seis clics seguidos en «Abrir en AutoCAD» son un solo pedido."""
        try:
            linea = self.ruta("pendiente.lsp").read_text(encoding="utf-8")
        except OSError:
            return None
        with self.cerrojo:
            for p in self.pedidos_app.values():
                if (p["estado"] == "pendiente" and not p.get("en_curso") and p.get("args") == (accion, *args)
                        and f'"{p["id"]}"' in linea):
                    return dict(p)
        return None

    def _resumen_app(self, info: dict[str, Any]) -> dict[str, Any]:
        out = {k: info.get(k) for k in ("vit", "lote", "regimen", "veredicto", "veredicto_txt", "no_cumple", "hora")}
        out["hora"] = out["hora"] or time.strftime("%Y-%m-%dT%H:%M:%S")
        if info.get("linea"):  # NBMUEVE / POST /autocad/mover: la línea que mostró AutoCAD, qué cambió y si cabe en
            out["linea"] = info["linea"]  # alguna posición del lote
            for k in ("cambio", "fijo", "cabe_en_alguna"):
                if k in info:
                    out[k] = info[k]
        return out

    def _anotar_pedido_app(self, r: "Respuesta") -> None:
        """Lo que contestó el motor a un pedido de la app (vía NBRUN o NBESCUCHA)."""
        pend = r.info.get("pendiente")
        with self.cerrojo:
            self.actividad_autocad = time.time()
            if not pend:
                return
            if r.info.get("id"):
                self._req_a_pendiente[str(r.info["id"])] = pend
            p = self.pedidos_app.setdefault(pend, {"id": pend, "accion": r.info.get("accion"), "creado": time.time(),
                                                   "pedido": None})
            if r.info.get("error"):
                p.update(estado="error", error=r.info["error"], resultado=None, en_curso=False)
            else:
                p.update(estado="pendiente", en_curso=True, resultado=self._resumen_app(r.info), error=None)

    # ---- registro

    def _c(self, texto: str, color: str) -> str:
        codigos = {"verde": "32", "rojo": "31", "amarillo": "33", "gris": "90", "negrita": "1"}
        return f"\033[{codigos[color]}m{texto}\033[0m" if self.colores else texto

    def anotar(self, texto: str) -> None:
        self._registro(f"{self._c(time.strftime('%H:%M:%S'), 'gris')}  {texto}")

    def _veredicto_c(self, veredicto: str) -> str:
        color = {"cabe": "verde", "no_cabe": "rojo"}.get(veredicto, "amarillo")
        return self._c(VEREDICTO_TXT.get(veredicto, veredicto).upper(), color)

    # ---- ciclo

    def pedidos(self) -> list[Path]:
        return sorted(self.carpeta.glob("req-*.json"))

    def procesar_pendientes(self) -> int:
        n = 0
        for ruta in self.pedidos():
            id_ = ruta.name[len("req-"):-len(".json")]
            try:
                edad = time.time() - ruta.stat().st_mtime
            except FileNotFoundError:
                continue
            tomado = ruta.with_name(f"req-{id_}.en-curso")
            try:
                os.replace(ruta, tomado)  # atómico: si otro puente lo tomó primero, aquí falla
            except FileNotFoundError:
                continue
            if edad > CADUCA_PEDIDO_S:
                tomado.unlink(missing_ok=True)
                self.anotar(self._c(f"pedido {id_} de hace {edad:.0f} s descartado (AutoCAD ya no lo espera)", "gris"))
                continue
            t0 = time.perf_counter()
            pedido: dict[str, Any] = {"id": id_}
            try:
                leido = json.loads(tomado.read_text(encoding="utf-8"))
                if not isinstance(leido, dict):
                    raise ErrorPedido("El pedido de AutoCAD no es un objeto JSON.")
                pedido = {**leido, "id": id_}
                self._ver_version(pedido)
                r = self.atender(pedido)
            except json.JSONDecodeError as e:
                r = self._fallo(pedido, f"El pedido de AutoCAD no se pudo leer ({e.msg}).")
            except (ErrorPedido, KeyError, ValueError, ErrorDatos) as e:
                r = self._fallo(pedido, str(e.args[0] if e.args else e))
            except Exception as e:  # el puente no se cae por un pedido: lo cuenta y sigue
                traceback.print_exc()
                r = self._fallo(pedido, f"El motor falló ({type(e).__name__}: {e}). Revisa la Terminal del puente.")
            escribir_atomico(self.ruta(f"res-{id_}.lsp"), r.texto)
            tomado.unlink(missing_ok=True)
            dt = time.perf_counter() - t0
            self.anotar(f"{r.resumen}  {self._c(f'({num_es(dt, 2)} s)', 'gris')}")
            if r.info:
                self._escribir_ultimo({**r.info, "cuando": hora_cdate(), "dibujado": False})
                self._anotar_pedido_app(r)
            else:
                with self.cerrojo:
                    self.actividad_autocad = time.time()
            n += 1
        return n

    def _fallo(self, pedido: dict[str, Any], msg: str) -> Respuesta:
        info = {"id": pedido.get("id"), "accion": pedido.get("accion"), "pendiente": pedido.get("pendiente"),
                "dibujo": pedido.get("dibujo"), "error": msg}
        return Respuesta(E.respuesta_error(str(pedido.get("id")), msg), info, self._c(f"error: {msg}", "rojo"))

    def revisar_hechos(self) -> None:
        """AutoCAD deja hecho-<id>.txt al terminar: «ok hechas fallos alternativas malas» o «error …»."""
        for ruta in sorted(self.carpeta.glob("hecho-*.txt")):
            id_ = ruta.name[len("hecho-"):-len(".txt")]
            try:
                texto = ruta.read_text(encoding="utf-8").strip()
            except (FileNotFoundError, UnicodeDecodeError):
                continue
            ruta.unlink(missing_ok=True)
            partes = texto.split()
            with self.cerrojo:
                self.actividad_autocad = time.time()
                pend = self.pedidos_app.get(self._req_a_pendiente.pop(id_, ""))
            if partes[:1] == ["ok"] and len(partes) >= 3:
                hechas, fallos = int(partes[1]), int(partes[2])
                txt = f"AutoCAD dibujó {hechas} entidades" + (self._c(f", rechazó {fallos}", "rojo") if fallos else "")
                self.anotar(self._c(txt, "gris") if not fallos else txt)
                if self._ultimo.get("id") == id_:
                    self._escribir_ultimo({**self._ultimo, "dibujado": True, "entidades_dibujadas": hechas,
                                           "entidades_rechazadas": fallos})
                if pend is not None:
                    with self.cerrojo:
                        pend.update(estado="dibujado", en_curso=False)
            else:
                if self._ultimo.get("id") == id_:
                    self._escribir_ultimo({**self._ultimo, "dibujado": False, "error_autocad": texto})
                if pend is not None:
                    with self.cerrojo:
                        pend.update(estado="error", en_curso=False, error=texto.partition(" ")[2] or texto)

    def limpiar(self) -> None:
        ahora = time.time()
        for patron, edad in (("res-*.lsp", CADUCA_RESPUESTA_S), ("req-*.en-curso", CADUCA_RESPUESTA_S),
                             ("*.tmp", CADUCA_RESPUESTA_S)):
            for r in self.carpeta.glob(patron):
                try:
                    if ahora - r.stat().st_mtime > edad:
                        r.unlink()
                except FileNotFoundError:
                    pass

    def una_vuelta(self) -> int:
        self.latido()
        n = self.procesar_pendientes()
        self.revisar_hechos()
        return n

    def bucle(self, intervalo: float = 0.1, parar: threading.Event | None = None) -> None:
        self.preparar()
        vueltas = 0
        while parar is None or not parar.is_set():
            self.una_vuelta()
            vueltas += 1
            if vueltas % 300 == 0:
                self.limpiar()
            time.sleep(intervalo)

    # ---- acciones

    def atender(self, pedido: dict[str, Any]) -> Respuesta:
        accion = pedido.get("accion")
        if accion not in ACCIONES:
            raise ErrorPedido(f"Acción desconocida «{accion}»: usa una de {', '.join(ACCIONES)}.")
        regimen = pedido.get("regimen") or "general"
        if accion != "leer" and regimen not in REGIMENES:
            raise ErrorPedido(f"Régimen desconocido «{regimen}»: usa general o art_6_2_9.")
        return getattr(self, f"_{accion}")(pedido, regimen)

    def _evaluar_en(self, ev: Evaluacion, regimen: str) -> Evaluacion:
        """La misma casa, en el mismo lugar, bajo otro régimen."""
        e = ev.emplazamiento
        v = ev.verificacion
        otro = evaluar(self.datos, v.vit.id, v.lote.id, regimen=regimen,
                       posicion=Posicion(e.origen[0], e.origen[1], e.rotacion_grados))
        assert isinstance(otro, Evaluacion)
        return otro

    def _info(self, ev: Evaluacion, pedido: dict[str, Any], dib: V.Dibujo) -> dict[str, Any]:
        v = ev.verificacion
        e = ev.emplazamiento
        return {
            **{k: dib.info[k] for k in ("id", "accion", "vit", "lote", "regimen", "veredicto", "veredicto_txt",
                                        "otro_regimen", "otro_veredicto", "lineas")},
            "pendiente": pedido.get("pendiente"),
            "dibujo": pedido.get("dibujo"),
            "huella": [[round(x, 4), round(y, 4)] for x, y in list(e.huella.exterior.coords)[:-1]],
            "lote_poligono": [[round(x, 4), round(y, 4)] for x, y in v.lote.poligono],
            "origen": [round(e.origen[0], 4), round(e.origen[1], 4)],
            "rotacion_grados": round(e.rotacion_grados, 4),
            "no_cumple": [c.titulo for c in v.chequeos if c.estado == "no_cumple"],
            "entidades": dib.entidades,
        }

    def evaluar_dibujo(self, pedido: dict[str, Any], regimen: str, *, mejor: bool = False,
                       posicion: Posicion | None = None) -> tuple[Evaluacion, Evaluacion, list[str]]:
        """La casa donde la pone el motor (o en `posicion`, o en la del pedido), con el otro régimen y los avisos."""
        vit, lote = pedido.get("vit"), pedido.get("lote")
        if not vit or not lote:
            raise ErrorPedido("Falta la VIT o el lote: usa NBDIBUJA para elegirlos.")
        pos = posicion if posicion is not None else (None if mejor else posicion_de(pedido.get("posicion")))
        ev = evaluar(self.datos, vit, lote, regimen=regimen, posicion=pos)
        assert isinstance(ev, Evaluacion)
        otro = self._evaluar_en(ev, OTRO[regimen])
        avisos: list[str] = []
        e = ev.emplazamiento
        if e.modo == "mejor_esfuerzo":  # la frase del motor (dónde la dejó), o una genérica
            obs = [o for o in e.observaciones if "no cabe" in o.lower()]
            avisos.append(obs[0] if obs else "No hay posición donde la casa cumpla: se muestra la menos mala.")
        if mejor and pedido.get("huella"):
            d = self.distancia_movida(pedido["huella"], ev)
            avisos.insert(0, "La casa ya estaba en la mejor posición." if d < 0.01 else
                          f"La casa se movió {fm(d)} hasta la mejor posición que encontró el motor.")
        return ev, otro, avisos

    @staticmethod
    def distancia_movida(huella: Any, ev: Evaluacion) -> float:
        """Cuánto hay entre el centro de la huella dibujada y el de la casa de `ev`."""
        return Polygon(_puntos(huella, "la huella")).centroid.distance(ev.emplazamiento.huella.centroid)

    def responder(self, ev: Evaluacion, otro: Evaluacion, avisos: list[str], pedido: dict[str, Any], accion: str,
                  etiqueta: str, *, decorar: V.Decorar | None = None, extra: dict[str, Any] | None = None,
                  capas_extra: dict[str, tuple[int, int, str]] | None = None) -> Respuesta:
        """El dibujo de `ev` como respuesta para AutoCAD, con su línea en el registro."""
        dib = V.dibujo_vivo(ev, id_=pedido["id"], accion=accion, otro=otro, avisos=avisos, decorar=decorar,
                            extra=extra, capas_extra=capas_extra)
        v = ev.verificacion
        resumen = (f"{etiqueta:<15} {v.vit.id} en {v.lote.id} · {V.REGIMEN_CORTO[ev.regimen]} → "
                   f"{self._veredicto_c(ev.veredicto)}"
                   + _falla(dib)
                   + self._c(f" · {dib.entidades} entidades", "gris"))
        info = self._info(ev, pedido, dib)
        if extra:
            info.update({k: v for k, v in extra.items() if k != "lineas"})
        return Respuesta(dib.programa, info, resumen)

    def _dibujar(self, pedido: dict[str, Any], regimen: str, *, mejor: bool = False) -> Respuesta:
        ev, otro, avisos = self.evaluar_dibujo(pedido, regimen, mejor=mejor)
        etiqueta = "mejor posición" if mejor else ("dibujar en x, y" if pedido.get("posicion") else "dibujar")
        return self.responder(ev, otro, avisos, pedido, "mejor" if mejor else "dibujar", etiqueta)

    def _mejor(self, pedido: dict[str, Any], regimen: str) -> Respuesta:
        return self._dibujar(pedido, regimen, mejor=True)

    def _deducir(self, pedido: dict[str, Any], lote_pts: list, huella_pts: list) -> tuple[str, str]:
        """VIT y lote de un dibujo que no los trae guardados (p. ej. un DXF del motor abierto en AutoCAD)."""
        vit, lote = pedido.get("vit"), pedido.get("lote")
        if not lote:
            cands = sorted((_parecido(lote_pts, lo.poligono), lo.id) for lo in self.datos.lotes().values()
                           if len(lo.poligono) == len(lote_pts))
            if not cands or cands[0][0] > 0.01:
                raise ErrorPedido("El lote dibujado no coincide con ningún lote cargado: usa NBDIBUJA para elegir uno.")
            lote = cands[0][1]
        if not vit:
            area = Polygon(huella_pts).area
            cands = sorted((abs(Polygon(v.huella).area - area) / max(area, 1e-9), v.id) for v in self.datos.vits().values())
            if not cands or cands[0][0] > 0.02:
                raise ErrorPedido("La huella dibujada no coincide con ninguna VIT cargada: usa NBVIT para elegir una.")
            vit = cands[0][1]
        return vit, lote

    def evaluar_dibujado(self, pedido: dict[str, Any], regimen: str) -> tuple[Evaluacion, Evaluacion, list[str]]:
        """La casa y el lote tal como están dibujados en AutoCAD, verificados con `regimen` y con el otro."""
        lote_pts = _puntos(pedido.get("lote_poligono"), "el lote")
        huella_pts = _puntos(pedido.get("huella"), "la huella")
        vit, lote = self._deducir(pedido, lote_pts, huella_pts)
        frente = pedido.get("frente_arista")
        if frente is None:
            frente = self.datos.lote(lote).frente_arista
        marcada = bool(pedido.get("huella_marcada"))
        docs = {r: documento_dibujado(lote_pts, huella_pts, vit=vit, lote_id=lote, regimen=r, frente=frente,
                                      marcada=marcada) for r in (regimen, OTRO[regimen])}
        ev = verificar_dxf(self.datos, docs[regimen], vit_id=vit, lote_id=lote, regimen=regimen)
        otro = verificar_dxf(self.datos, docs[OTRO[regimen]], vit_id=vit, lote_id=lote, regimen=OTRO[regimen])
        avisos = [str(a) for a in pedido.get("avisos_cad") or []]
        lo = self.datos.lote(lote)
        if len(lo.frentes_aristas) > 1 and len(lote_pts) != len(lo.poligono):
            # los frentes de un lote de esquina se guardan por número de arista: con otra cantidad de vértices
            # pueden quedar en otras aristas
            avisos.append(f"El lote es de esquina y quedó con {len(lote_pts)} vértices (tenía {len(lo.poligono)}): "
                          "sus calles se identifican por número de arista y pueden no calzar. NBLOTE lo redibuja.")
        avisos += [o[len("DXF: "):] for o in ev.emplazamiento.observaciones if o.startswith("DXF: ")]
        if ev.veredicto == "no_cabe":  # ¿cabe en otra posición? Se dice, y cómo llegar ahí
            mejor = evaluar(self.datos, vit, lote, regimen=regimen)
            if isinstance(mejor, Evaluacion) and mejor.veredicto != "no_cabe":
                avisos.append(f"En otra posición de este lote el motor llega a «{VEREDICTO_TXT[mejor.veredicto]}»: "
                              "NBMEJOR mueve la casa ahí.")
        return ev, otro, avisos

    def _verificar(self, pedido: dict[str, Any], regimen: str) -> Respuesta:
        ev, otro, avisos = self.evaluar_dibujado(pedido, regimen)
        dib = V.dibujo_vivo(ev, id_=pedido["id"], accion="verificar", otro=otro, avisos=avisos)
        resumen = (f"{'verificar':<15} huella dibujada en {ev.verificacion.lote.id} · {V.REGIMEN_CORTO[regimen]} → "
                   f"{self._veredicto_c(ev.veredicto)}"
                   + _falla(dib)
                   + self._c(f" · {dib.entidades} entidades", "gris"))
        return Respuesta(dib.programa, self._info(ev, pedido, dib), resumen)

    def _demo(self, pedido: dict[str, Any], regimen: str) -> Respuesta:
        import demo as D  # junto a este archivo

        return D.atender(self, pedido)

    def _mover(self, pedido: dict[str, Any], regimen: str) -> Respuesta:
        import mover as M  # junto a este archivo

        return M.atender(self, pedido, regimen)

    def _leer(self, pedido: dict[str, Any], regimen: str) -> Respuesta:
        huella = pedido.get("huella")
        info = {"id": pedido["id"], "accion": "leer", "pendiente": pedido.get("pendiente"),
                "dibujo": pedido.get("dibujo"), "vit": pedido.get("vit"), "lote": pedido.get("lote"),
                "regimen": pedido.get("regimen"), "huella": huella, "lote_poligono": pedido.get("lote_poligono"),
                "avisos_cad": pedido.get("avisos_cad") or []}
        if huella:
            pts = _puntos(huella, "la huella")
            pol = Polygon(pts)
            c = pol.centroid
            info.update(area_m2=round(pol.area, 3), centro=[round(c.x, 4), round(c.y, 4)])
            msg = (f"huella leída para el agente: {len(pts)} vértices, {num_es(pol.area, 1)} m², "
                   f"centro en ({num_es(c.x)}; {num_es(c.y)}).")
        else:
            msg = "no hay huella que leer en NB-HUELLA."
        p = E.Programa(pedido["id"], "leer")
        p.mensaje(msg[0].upper() + msg[1:])
        return Respuesta(p.texto(), info, f"{'leer':<15} {msg}")


# --------------------------------------------------------------------------- línea de comandos


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="puente.py", description="Puente Brickies ↔ AutoCAD (archivos en una carpeta).")
    ap.add_argument("--carpeta", help="carpeta de intercambio (por omisión ~/nextbrick-cad o NEXTBRICK_AUTOCAD_DIR)")
    ap.add_argument("--datos", help="carpeta de datos del motor (por omisión cad/data o NEXTBRICK_CAD_DATA)")
    ap.add_argument("--intervalo", type=float, default=0.1, help="segundos entre revisiones de la carpeta")
    ap.add_argument("--una-vez", action="store_true", help="atiende lo pendiente y termina (para pruebas)")
    ap.add_argument("--puerto", type=int, default=8765, help="puerto del servidor HTTP local para la app (127.0.0.1)")
    ap.add_argument("--sin-http", action="store_true", help="sin servidor HTTP local (solo archivos)")
    ap.add_argument("--un-clic", action="store_true",
                    help="modo un clic: cuando la app pide algo, el puente abre AutoCAD si hace falta, carga NextBrick "
                         "escribiendo (load \"…nextbrick.lsp\") en la línea de comandos, lo dibuja y escribe NBESCUCHA "
                         "(necesita permiso de Accesibilidad; también con NEXTBRICK_AUTOCAD_UN_CLIC=1)")
    ap.add_argument("--dibuja-y-suelta", "--teclas", dest="teclas", action="store_true",
                    help="el modo recomendado para una demo: cada clic en la app dibuja en AutoCAD (escribe NBRUN, o "
                         "carga NextBrick si falta o está desactualizado) y AutoCAD queda libre; necesita permiso de "
                         "Accesibilidad (también con NEXTBRICK_AUTOCAD_TECLAS=1)")
    ap.add_argument("--autocad-app", help="la app que abre el enlace /autocad/abrir cuando AutoCAD está cerrado (por "
                                          "omisión, la versión más nueva en /Applications/Autodesk, o "
                                          "NEXTBRICK_AUTOCAD_APP)")
    a = ap.parse_args(argv)
    if a.autocad_app:
        os.environ["NEXTBRICK_AUTOCAD_APP"] = a.autocad_app
    p = Puente(a.carpeta, cargar_datos(a.datos))
    p.preparar()
    if a.una_vez:
        p.una_vuelta()
        return 0
    import teclas as T

    lsp = LSP
    print(p._c("Puente Brickies ↔ AutoCAD", "negrita"))
    print(f"  carpeta de intercambio: {p.carpeta}")
    print(f"  datos del motor:        {p.datos.raiz}  ({len(p.datos.vits())} VIT, {len(p.datos.lotes())} lotes)")
    print(f"  en AutoCAD: APPLOAD → {lsp}  (versión {version_en_disco(lsp)}) y luego NBDIBUJA (o NBDEMO)")
    servidor = None
    un_clic = a.un_clic or T.un_clic_activado()
    teclas = un_clic or a.teclas or T.activado()
    if not a.sin_http:
        from servidor_local import iniciar

        try:
            servidor = iniciar(p, puerto=a.puerto, teclas=teclas, un_clic=un_clic)
        except OSError as e:
            print(p._c(f"  app web: no pude abrir el puerto {a.puerto} ({e.strerror or e}). ¿Hay otro puente "
                       "corriendo? Usa --puerto o --sin-http.", "rojo"))
        except ValueError as e:  # la ruta de nextbrick.lsp no se puede escribir con el teclado
            print(p._c(f"  {e}", "rojo"))
            return 2
        else:
            modo = {"un_clic": "un clic (abre AutoCAD si hace falta, dibuja y deja AutoCAD en NBESCUCHA; se suelta "
                               "con Esc, «Soltar AutoCAD» o solo tras 60 s sin pedidos)",
                    "teclas": "dibuja y suelta (cada clic dibuja en AutoCAD y AutoCAD queda libre)",
                    "manual": "manual (NBRUN o NBESCUCHA en AutoCAD)"}[servidor.modo_nombre()]
            puerto = servidor.server_address[1]
            print(f"  app web:                http://127.0.0.1:{puerto}/autocad/estado · modo {modo}")
            if servidor.teclas:
                print("  escribe en AutoCAD solo esto (con permiso de Accesibilidad): NBRUN si NextBrick ya está "
                      f"cargado y al día; si no, {servidor.saludos.texto_carga}"
                      + ("; y luego  NBESCUCHA" if servidor.un_clic else ""))
            import abrir as AB

            app = AB.buscar_autocad()
            print(f"  enlace:                 http://127.0.0.1:{puerto}/autocad/abrir?vit=…&lote=…  (abre "
                  f"{app.name if app else 'AutoCAD: no lo encontré; usa --autocad-app o NEXTBRICK_AUTOCAD_APP'})")
            ids = [x["id"] for x in servidor.proyectos()]
            if ids:
                print(f"  proyecto:               http://127.0.0.1:{puerto}/autocad/abrir?proyecto={ids[0]}  "
                      f"(en planta; también: {', '.join(ids[1:]) or '—'})")
    print("  Ctrl+C para salir.\n", flush=True)
    try:
        p.bucle(a.intervalo)
    except KeyboardInterrupt:
        print("\nPuente detenido.")
    finally:
        if servidor is not None:
            servidor.shutdown()
        try:  # que AutoCAD no quede escuchando a un puente que ya no está
            if p.escuchando():
                p.soltar("el puente se apagó")
        except OSError:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
