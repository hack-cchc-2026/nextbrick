"""Puente entre AutoCAD y el motor: vigila ~/nextbrick-cad/, llama al motor y contesta en AutoLISP.

    cd cad && uv run python autocad/puente.py            # deja esta Terminal abierta durante la demo

AutoCAD (nextbrick.lsp) deja un pedido `req-<id>.json`; el puente lo toma (lo renombra, así dos
puentes nunca atienden el mismo), llama al motor y escribe `res-<id>.lsp` de una vez (a un
temporal y luego renombra). Cada pedido deja una línea en la Terminal, pensada para leerse en el
escenario. Cuando AutoCAD termina de dibujar deja `hecho-<id>.txt` y el puente lo anota.

Acciones:
  dibujar    VIT + lote + régimen → el motor elige dónde poner la casa y se dibuja todo
  mejor      igual que dibujar, e informa cuánto se movió la casa desde donde estaba
  verificar  la huella y el lote tal como están dibujados → se verifican y se redibuja todo
  leer       solo lee la huella y el lote (para un agente); no cambia el dibujo

Otros archivos de la carpeta: `puente.txt` (latido: la hora, cada segundo), `catalogo.lsp`
(VIT y lotes para las listas de NBVIT y NBLOTE), `ultimo.json` (el último resultado, para el MCP).
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import threading
import time
import traceback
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
ACCIONES = ("dibujar", "mejor", "verificar", "leer")
CADUCA_PEDIDO_S = 60  # nextbrick.lsp deja de esperar a los 15 s: un pedido más viejo ya no lo espera nadie
CADUCA_RESPUESTA_S = 300


def carpeta_defecto() -> Path:
    return Path(os.environ.get("NEXTBRICK_AUTOCAD_DIR") or (Path.home() / "nextbrick-cad")).expanduser()


def hora_cdate(t: float | None = None) -> str:
    """La hora con el formato de la variable CDATE de AutoCAD (AAAAMMDD.HHMMSS), que nextbrick.lsp compara."""
    return time.strftime("%Y%m%d.%H%M%S", time.localtime(t))


def escribir_atomico(ruta: Path, texto: str) -> None:
    tmp = ruta.with_name(ruta.name + ".tmp")
    tmp.write_text(texto, encoding="utf-8")
    os.replace(tmp, ruta)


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
        self._ultimo = info
        escribir_atomico(self.ruta("ultimo.json"), json.dumps(info, ensure_ascii=False, indent=2))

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
                r = self.atender(pedido)
            except json.JSONDecodeError as e:
                r = self._fallo(pedido, f"El pedido de AutoCAD no se pudo leer ({e.msg}).")
            except (ErrorPedido, KeyError, ValueError, ErrorDatos) as e:
                r = self._fallo(pedido, str(e.args[0] if e.args else e))
            except Exception as e:  # el puente no se cae por un pedido: lo cuenta y sigue
                traceback.print_exc()
                r = self._fallo(pedido, f"El motor falló ({type(e).__name__}: {e}). Revise la Terminal del puente.")
            escribir_atomico(self.ruta(f"res-{id_}.lsp"), r.texto)
            tomado.unlink(missing_ok=True)
            dt = time.perf_counter() - t0
            self.anotar(f"{r.resumen}  {self._c(f'({num_es(dt, 2)} s)', 'gris')}")
            if r.info:
                self._escribir_ultimo({**r.info, "cuando": hora_cdate(), "dibujado": False})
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
            if partes[:1] == ["ok"] and len(partes) >= 3:
                hechas, fallos = int(partes[1]), int(partes[2])
                txt = f"AutoCAD dibujó {hechas} entidades" + (self._c(f", rechazó {fallos}", "rojo") if fallos else "")
                self.anotar(self._c(txt, "gris") if not fallos else txt)
                if self._ultimo.get("id") == id_:
                    self._escribir_ultimo({**self._ultimo, "dibujado": True, "entidades_dibujadas": hechas,
                                           "entidades_rechazadas": fallos})
            elif self._ultimo.get("id") == id_:
                self._escribir_ultimo({**self._ultimo, "dibujado": False, "error_autocad": texto})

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
            raise ErrorPedido(f"Acción desconocida «{accion}»: use una de {', '.join(ACCIONES)}.")
        regimen = pedido.get("regimen") or "general"
        if accion != "leer" and regimen not in REGIMENES:
            raise ErrorPedido(f"Régimen desconocido «{regimen}»: use general o art_6_2_9.")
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

    def _dibujar(self, pedido: dict[str, Any], regimen: str, *, mejor: bool = False) -> Respuesta:
        vit, lote = pedido.get("vit"), pedido.get("lote")
        if not vit or not lote:
            raise ErrorPedido("Falta la VIT o el lote: use NBDIBUJA para elegirlos.")
        ev = evaluar(self.datos, vit, lote, regimen=regimen)
        assert isinstance(ev, Evaluacion)
        otro = self._evaluar_en(ev, OTRO[regimen])
        avisos: list[str] = []
        e = ev.emplazamiento
        if e.modo == "mejor_esfuerzo":  # la frase del motor (dónde la dejó), o una genérica
            obs = [o for o in e.observaciones if "no cabe" in o.lower()]
            avisos.append(obs[0] if obs else "No hay posición donde la casa cumpla: se muestra la menos mala.")
        if mejor and pedido.get("huella"):
            antes = Polygon(_puntos(pedido["huella"], "la huella")).centroid
            despues = e.huella.centroid
            d = antes.distance(despues)
            avisos.insert(0, "La casa ya estaba en la mejor posición." if d < 0.01 else
                          f"La casa se movió {fm(d)} hasta la mejor posición que encontró el motor.")
        accion = "mejor" if mejor else "dibujar"
        dib = V.dibujo_vivo(ev, id_=pedido["id"], accion=accion, otro=otro, avisos=avisos)
        etiqueta = "mejor posición" if mejor else "dibujar"
        resumen = (f"{etiqueta:<15} {vit} en {lote} · {V.REGIMEN_CORTO[regimen]} → {self._veredicto_c(ev.veredicto)}"
                   + _falla(dib)
                   + self._c(f" · {dib.entidades} entidades", "gris"))
        return Respuesta(dib.programa, self._info(ev, pedido, dib), resumen)

    def _mejor(self, pedido: dict[str, Any], regimen: str) -> Respuesta:
        return self._dibujar(pedido, regimen, mejor=True)

    def _deducir(self, pedido: dict[str, Any], lote_pts: list, huella_pts: list) -> tuple[str, str]:
        """VIT y lote de un dibujo que no los trae guardados (p. ej. un DXF del motor abierto en AutoCAD)."""
        vit, lote = pedido.get("vit"), pedido.get("lote")
        if not lote:
            cands = sorted((_parecido(lote_pts, lo.poligono), lo.id) for lo in self.datos.lotes().values()
                           if len(lo.poligono) == len(lote_pts))
            if not cands or cands[0][0] > 0.01:
                raise ErrorPedido("El lote dibujado no coincide con ningún lote cargado: use NBDIBUJA para elegir uno.")
            lote = cands[0][1]
        if not vit:
            area = Polygon(huella_pts).area
            cands = sorted((abs(Polygon(v.huella).area - area) / max(area, 1e-9), v.id) for v in self.datos.vits().values())
            if not cands or cands[0][0] > 0.02:
                raise ErrorPedido("La huella dibujada no coincide con ninguna VIT cargada: use NBVIT para elegir una.")
            vit = cands[0][1]
        return vit, lote

    def _verificar(self, pedido: dict[str, Any], regimen: str) -> Respuesta:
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
        avisos += [o[len("DXF: "):] for o in ev.emplazamiento.observaciones if o.startswith("DXF: ")]
        if ev.veredicto == "no_cabe":  # ¿cabe en otra posición? Se dice, y cómo llegar ahí
            mejor = evaluar(self.datos, vit, lote, regimen=regimen)
            if isinstance(mejor, Evaluacion) and mejor.veredicto != "no_cabe":
                avisos.append(f"En otra posición de este lote el motor llega a «{VEREDICTO_TXT[mejor.veredicto]}»: "
                              "NBMEJOR mueve la casa ahí.")
        dib = V.dibujo_vivo(ev, id_=pedido["id"], accion="verificar", otro=otro, avisos=avisos)
        resumen = (f"{'verificar':<15} huella dibujada en {lote} · {V.REGIMEN_CORTO[regimen]} → "
                   f"{self._veredicto_c(ev.veredicto)}"
                   + _falla(dib)
                   + self._c(f" · {dib.entidades} entidades", "gris"))
        return Respuesta(dib.programa, self._info(ev, pedido, dib), resumen)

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
    ap = argparse.ArgumentParser(prog="puente.py", description="Puente NextBrick ↔ AutoCAD (archivos en una carpeta).")
    ap.add_argument("--carpeta", help="carpeta de intercambio (por omisión ~/nextbrick-cad o NEXTBRICK_AUTOCAD_DIR)")
    ap.add_argument("--datos", help="carpeta de datos del motor (por omisión cad/data o NEXTBRICK_CAD_DATA)")
    ap.add_argument("--intervalo", type=float, default=0.1, help="segundos entre revisiones de la carpeta")
    ap.add_argument("--una-vez", action="store_true", help="atiende lo pendiente y termina (para pruebas)")
    a = ap.parse_args(argv)
    p = Puente(a.carpeta, cargar_datos(a.datos))
    p.preparar()
    if a.una_vez:
        p.una_vuelta()
        return 0
    lsp = Path(__file__).resolve().with_name("nextbrick.lsp")
    print(p._c("Puente NextBrick ↔ AutoCAD", "negrita"))
    print(f"  carpeta de intercambio: {p.carpeta}")
    print(f"  datos del motor:        {p.datos.raiz}  ({len(p.datos.vits())} VIT, {len(p.datos.lotes())} lotes)")
    print(f"  en AutoCAD: APPLOAD → {lsp}  y luego NBDIBUJA")
    print("  Ctrl+C para salir.\n", flush=True)
    try:
        p.bucle(a.intervalo)
    except KeyboardInterrupt:
        print("\nPuente detenido.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
