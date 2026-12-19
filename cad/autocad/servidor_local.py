"""Servidor HTTP local del puente: la app web pide dibujos a AutoCAD y lee lo que AutoCAD muestra.

Escucha SOLO en 127.0.0.1 (por defecto el puerto 8765; `--puerto` lo cambia, `--sin-http` lo apaga). No sirve
archivos ni recibe rutas: solo deja el mismo pedido pendiente que la herramienta MCP `autocad_dibujar`, que
AutoCAD ejecuta con NBRUN (o solo, si está en NBESCUCHA, o si el puente está en modo teclas).

Contrato (estable; ver LEEME.md):

    GET  /autocad/estado          {ok, puente: true, autocad_cargado, ultimo: {vit, lote, regimen, veredicto,
                                   veredicto_txt, hora} | null, modo: "manual"|"teclas", escuchando, pendiente}
    POST /autocad/dibujar         {vit, lote, regimen?, posicion?} → {ok, pendiente_id, modo, instruccion}
    POST /autocad/verificar       {} (o sin cuerpo)                → {ok, pendiente_id, modo, instruccion}
    POST /autocad/mover           {dx_m, dy_m} | {direccion: "izquierda"|"derecha"|"fondo"|"calle", metros?} |
                                  {mejor: true}                    → {ok, pendiente_id, modo, instruccion}
    GET  /autocad/pendiente/{id}  {ok, id, estado: "pendiente"|"dibujado"|"error", resultado, error}
    GET  /autocad/abrir?vit=…&lote=…&regimen=…[&posicion=x,y,giro][&volver=URL]
                                  un enlace: lo dibuja en AutoCAD según su estado (ver abrir.py); contesta una
                                  página (Accept: text/html) o JSON (Accept: application/json o ?formato=json)
    POST /autocad/abrir           {vit, lote, regimen?, posicion?} → {ok, pendiente_id, estado_autocad, accion,
                                   instruccion, archivo, vit_nombre, lote_nombre, veredicto, veredicto_txt, …}

Errores: {ok: false, error: "…"} con 400 (pedido inválido), 403 (origen no permitido), 404 o 413.

Navegadores permitidos (CORS): https://nextbrick-tawny.vercel.app, http://localhost:*, http://127.0.0.1:* y
`null` (una página abierta como archivo, como la galería de `nextbrick-cad demo`). Responde el preflight
OPTIONS y, si el navegador lo pide, `Access-Control-Allow-Private-Network: true` (una página https que llama a
127.0.0.1). Un Host que no sea 127.0.0.1 o localhost se rechaza (contra el «DNS rebinding»).
"""

from __future__ import annotations

import json
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable

from nextbrick_cad.escena import VEREDICTO_TXT


import abrir as AB
import mover as MV
import puente as P
import teclas as T

if TYPE_CHECKING:
    from puente import Puente

PUERTO = 8765
MAX_CUERPO = 4096
ORIGENES = ("https://nextbrick-tawny.vercel.app", "null")
_LOCAL = re.compile(r"^http://(localhost|127\.0\.0\.1)(:\d{1,5})?$")
_HOST = re.compile(r"^(localhost|127\.0\.0\.1)(:\d{1,5})?$")
_ID = re.compile(r"^[0-9A-Za-z-]{1,64}$")
CLAVES = {"dibujar": {"vit", "lote", "regimen", "posicion"}, "verificar": set(),
          "mover": {"dx_m", "dy_m", "direccion", "metros", "mejor"}, "abrir": {"vit", "lote", "regimen", "posicion"}}
RUTAS_POST = ("/autocad/dibujar", "/autocad/verificar", "/autocad/mover", "/autocad/abrir")
DESTINOS_ENLACE = ("document", "iframe", "frame", "empty")  # Sec-Fetch-Dest: un clic, un iframe o fetch; no <img>
INSTRUCCION_MANUAL = "Escribe NBRUN en AutoCAD"


def origen_permitido(origen: str | None) -> bool:
    """Sin Origin (curl, un script local) se permite: lo que corre en este Mac ya puede escribir la carpeta."""
    return origen is None or origen in ORIGENES or bool(_LOCAL.match(origen))


class ErrorHttp(Exception):
    def __init__(self, codigo: int, mensaje: str) -> None:
        super().__init__(mensaje)
        self.codigo = codigo


class Servidor(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False  # que un segundo puente en el mismo puerto falle en vez de compartirlo

    def __init__(self, puente: "Puente", puerto: int = PUERTO, *, teclas: bool = False,
                 abridor: Callable[[Path], str | None] | None = None,
                 autocad_desde: Callable[[], float | None] | None = None) -> None:
        self.puente = puente
        self.teclas = teclas
        # el enlace /autocad/abrir: quién abre el DXF en AutoCAD y desde cuándo corre AutoCAD (las pruebas los
        # reemplazan: nunca abren AutoCAD de verdad)
        self.abridor = abridor or AB.abrir_con_autocad
        self.autocad_desde = autocad_desde or AB.autocad_desde
        self._ultimo_abrir: tuple[tuple, float, dict[str, Any]] | None = None
        self._cerrojo_abrir = threading.Lock()
        super().__init__(("127.0.0.1", puerto), Manejador)

    # ---- lo que contesta

    def ultimo(self) -> dict[str, Any] | None:
        p = self.puente
        with p.cerrojo:
            u = p.ultimo_veredicto
        if u is None:  # recién iniciado: lo que dejó la sesión anterior, si AutoCAD lo dibujó
            try:
                leido = json.loads(p.ruta("ultimo.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                leido = None
            if isinstance(leido, dict) and leido.get("veredicto") and leido.get("vit") and not leido.get("error"):
                u = leido
        if not u:
            return None
        out = {k: u.get(k) for k in ("vit", "lote", "regimen", "veredicto", "veredicto_txt", "hora")}
        out["veredicto_txt"] = out["veredicto_txt"] or VEREDICTO_TXT.get(str(out["veredicto"]), out["veredicto"])
        out["accion"] = u.get("accion")
        out["no_cumple"] = list(u.get("no_cumple") or [])
        out["dibujado"] = bool(u.get("dibujado"))
        for clave, buscar in (("vit", p.datos.vit), ("lote", p.datos.lote)):
            try:
                out[f"{clave}_nombre"] = buscar(str(u.get(clave))).nombre
            except Exception:  # noqa: BLE001 - un id viejo que ya no está en los datos
                out[f"{clave}_nombre"] = None
        return out

    def estado(self) -> dict[str, Any]:
        p = self.puente
        escuchando = p.escuchando()
        pendiente = None
        try:
            linea = p.ruta("pendiente.lsp").read_text(encoding="utf-8")
            m = re.match(r'\(\s*"[^"]*"\s+"([^"]+)"', linea)
            pendiente = m.group(1) if m else None
        except OSError:
            pass
        with p.cerrojo:
            act = p.actividad_autocad
        return {
            "ok": True, "puente": True,
            "autocad_cargado": escuchando or p.ruta("lisp.txt").exists(),
            "ultimo": self.ultimo(),
            "modo": "teclas" if self.teclas else "manual",
            "escuchando": escuchando,
            "pendiente": pendiente,
            "actividad_autocad_hace_s": None if act is None else round(time.time() - act, 1),
        }

    def pedir(self, accion: str, cuerpo: dict[str, Any]) -> dict[str, Any]:
        """Valida y deja el pedido en pendiente.lsp. Lo que no está en el catálogo, se rechaza (400)."""
        p = self.puente
        extra = set(cuerpo) - CLAVES[accion]
        if extra:
            raise ErrorHttp(400, f"Campos desconocidos: {', '.join(sorted(extra))}.")
        args: list[str] = []
        datos: dict[str, Any] = {}
        if accion == "dibujar":
            args, datos = self.validar_dibujo(cuerpo)
        elif accion == "mover":  # mueve la casa dibujada y la verifica (lo mismo que un paso de NBMUEVE)
            try:
                args, datos = MV.args_pendiente(cuerpo)
            except P.ErrorPedido as e:
                raise ErrorHttp(400, str(e)) from e
        with p.cerrojo:  # escribir y anotar juntos: dos pedidos seguidos quedan en orden
            id_ = P.dejar_pendiente(p.carpeta, accion, *args)
            p.nuevo_pedido_app(id_, accion, datos)
        modo = "teclas" if self.teclas else "manual"
        if p.escuchando():
            instruccion = "AutoCAD está en NBESCUCHA: lo dibuja solo en un momento"
        elif self.teclas:
            err = T.teclear("NBRUN")
            instruccion = "Enviado a AutoCAD (escribí NBRUN)" if err is None else f"{INSTRUCCION_MANUAL} ({err})"
        else:
            instruccion = INSTRUCCION_MANUAL
        p.anotar(f"{'app web':<15} {accion} {' '.join(args[:3])} → pendiente {id_} · {instruccion}")
        return {"ok": True, "pendiente_id": id_, "modo": modo, "instruccion": instruccion}

    def validar_dibujo(self, cuerpo: dict[str, Any]) -> tuple[list[str], dict[str, Any]]:
        """{vit, lote, regimen?, posicion?} → los argumentos de pendiente.lsp y lo que se anota. Solo ids del catálogo."""
        p = self.puente
        vit, lote, regimen = cuerpo.get("vit"), cuerpo.get("lote"), cuerpo.get("regimen") or "general"
        if not isinstance(vit, str) or vit not in p.datos.vits():
            raise ErrorHttp(400, "VIT desconocida: use un id del catálogo.")
        if not isinstance(lote, str) or lote not in p.datos.lotes():
            raise ErrorHttp(400, "Lote desconocido: use un id del catálogo.")
        if regimen not in P.REGIMENES:
            raise ErrorHttp(400, "Régimen desconocido: use general o art_6_2_9.")
        try:
            pos = P.posicion_de(cuerpo.get("posicion"))
        except P.ErrorPedido as e:
            raise ErrorHttp(400, str(e)) from e
        args = [vit, lote, regimen]
        if pos is not None:
            args += [f"{pos.x:.4f}", f"{pos.y:.4f}", f"{pos.rotacion_grados:.4f}"]
        datos = {"vit": vit, "lote": lote, "regimen": regimen,
                 "posicion": None if pos is None else {"x": pos.x, "y": pos.y, "rotacion_grados": pos.rotacion_grados}}
        return args, datos

    def abrir(self, cuerpo: dict[str, Any], nota: str | None = None) -> dict[str, Any]:
        """El enlace «Abrir en AutoCAD» (ver abrir.py): según AutoCAD, deja el pedido (escuchando, cargado) o abre
        la lámina en un DXF (cerrado). El mismo enlace dos veces en 3 s cuenta una vez."""
        p = self.puente
        extra = set(cuerpo) - CLAVES["abrir"]
        if extra:
            raise ErrorHttp(400, f"Campos desconocidos: {', '.join(sorted(extra))}.")
        args, datos = self.validar_dibujo(cuerpo)
        clave = tuple(args)
        with self._cerrojo_abrir:
            u = self._ultimo_abrir
            if u is not None and u[0] == clave and time.time() - u[1] < AB.REPETIDO_S:
                return {**u[2], "repetido": True}
            vit, lote, regimen = datos["vit"], datos["lote"], datos["regimen"]
            try:
                ev, otro, _ = p.evaluar_dibujo({"vit": vit, "lote": lote, "posicion": datos["posicion"]}, regimen)
            except P.ErrorPedido as e:
                raise ErrorHttp(400, str(e)) from e
            estado = AB.estado_autocad(p, self.autocad_desde())
            archivo = None
            if estado == "cerrado":
                with p.cerrojo:
                    id_ = P.dejar_pendiente(p.carpeta, "dibujar", *args)
                    p.nuevo_pedido_app(id_, "dibujar", datos)
                ruta = AB.escribir_dxf(p.carpeta, ev, otro, id_)
                AB.nota_para_lisp(p.carpeta, id_, ruta)
                archivo = str(ruta)
                err = self.abridor(ruta)
                accion = "abierto" if err is None else "error_al_abrir"
                instruccion = ("Abriendo AutoCAD con la lámina ya dibujada" if err is None else
                               f"{err} El archivo con la lámina quedó en {ruta}")
                p.anotar(f"{'enlace':<15} abrir {vit} {lote} {regimen} → {ruta.name} · {instruccion}")
                r = {"ok": True, "pendiente_id": id_, "modo": "teclas" if self.teclas else "manual",
                     "instruccion": instruccion}
            else:
                AB.borrar_nota(p.carpeta)
                r = self.pedir("dibujar", {k: v for k, v in cuerpo.items() if v is not None})
                accion = "teclas" if (estado == "cargado" and self.teclas and "Enviado" in r["instruccion"]) else "pendiente"
            vit_nombre, lote_nombre = AB.nombres(p, vit, lote)
            r.update(estado_autocad=estado, accion=accion, archivo=archivo, vit=vit, lote=lote, regimen=regimen,
                     vit_nombre=vit_nombre, lote_nombre=lote_nombre, veredicto=ev.veredicto,
                     veredicto_txt=AB.veredicto_txt(ev.veredicto))
            if nota:
                r["nota"] = nota
            self._ultimo_abrir = (clave, time.time(), r)
            return r

    def pendiente(self, id_: str) -> dict[str, Any]:
        p = self.puente
        with p.cerrojo:
            r = p.pedidos_app.get(id_)
            r = None if r is None else dict(r)
        if r is None:
            raise ErrorHttp(404, "No conozco ese pedido (¿se reinició el puente?).")
        return {"ok": True, "id": id_, "accion": r.get("accion"), "estado": r["estado"],
                "resultado": r.get("resultado"), "error": r.get("error")}


class Manejador(BaseHTTPRequestHandler):
    server: Servidor
    protocol_version = "HTTP/1.1"
    server_version = "NextBrickPuente/1.1"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002 - silencio: el puente ya anota
        return

    # ---- respuestas

    def _cors(self) -> None:
        origen = self.headers.get("Origin")
        if origen is not None and origen_permitido(origen):
            self.send_header("Access-Control-Allow-Origin", origen)
        self.send_header("Vary", "Origin")

    def _html(self, codigo: int, texto: str) -> None:
        datos = texto.encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(datos)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; "
                                                    "style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'")
        self._cors()
        self.end_headers()
        self.wfile.write(datos)

    def _abrir_get(self, consulta: str) -> None:
        """GET /autocad/abrir: un enlace. Solo desde este Mac, solo como clic (no <img> ni <script>)."""
        if self.client_address[0] not in ("127.0.0.1", "::1"):
            raise ErrorHttp(403, "Solo desde este Mac.")
        destino = (self.headers.get("Sec-Fetch-Dest") or "").lower()
        if destino and destino not in DESTINOS_ENLACE:
            raise ErrorHttp(403, "Este enlace se abre con un clic, no como imagen ni script.")
        formato = re.search(r"(?:^|&)formato=(json|html)(?:&|$)", consulta)
        html_ = AB.quiere_html(self.headers.get("Accept"), formato.group(1) if formato else None)
        try:
            try:
                cuerpo, otros = AB.cuerpo_de_enlace(consulta)
            except AB.ErrorEnlace as e:
                raise ErrorHttp(400, str(e)) from e
            r = self.server.abrir(cuerpo, otros.get("nota"))
        except ErrorHttp as e:
            if html_:
                self._html(e.codigo, f"<!DOCTYPE html><html lang=es><meta charset=utf-8><title>NextBrick</title>"
                                     f"<p>No se pudo abrir en AutoCAD: {AB.html.escape(str(e))}</p></html>")
                return
            raise
        if not html_:
            self._json(200, r)
            return
        host = self.headers.get("Host", "127.0.0.1")
        enlace = f"http://{host}/autocad/abrir?" + "&".join(
            f"{k}={AB.quote(str(r[k]))}" for k in ("vit", "lote", "regimen"))
        if cuerpo.get("posicion"):
            q = cuerpo["posicion"]
            enlace += f"&posicion={q['x']:g},{q['y']:g},{q['rotacion_grados']:g}"
        self._html(200, AB.pagina(r, AB.volver_seguro(otros.get("volver"), _volver_permitido), enlace))

    def _json(self, codigo: int, cuerpo: dict[str, Any]) -> None:
        datos = json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(datos)))
        self.send_header("Cache-Control", "no-store")
        self._cors()
        self.end_headers()
        self.wfile.write(datos)

    def _revisar(self) -> None:
        host = self.headers.get("Host", "")
        if not _HOST.match(host):
            raise ErrorHttp(403, "Host no permitido: use http://127.0.0.1.")
        if not origen_permitido(self.headers.get("Origin")):
            raise ErrorHttp(403, "Origen no permitido.")

    def _atender(self, metodo: str) -> None:
        try:
            self._revisar()
            ruta, _, consulta = self.path.partition("?")
            if metodo == "GET" and ruta == "/autocad/abrir":
                self._abrir_get(consulta)
            elif metodo == "POST" and ruta == "/autocad/abrir":
                self._json(200, self.server.abrir(self._cuerpo()))
            elif metodo == "GET" and ruta == "/autocad/estado":
                self._json(200, self.server.estado())
            elif metodo == "GET" and ruta.startswith("/autocad/pendiente/"):
                id_ = ruta[len("/autocad/pendiente/"):]
                if not _ID.match(id_):
                    raise ErrorHttp(400, "Id de pedido inválido.")
                self._json(200, self.server.pendiente(id_))
            elif metodo == "POST" and ruta in RUTAS_POST:
                self._json(200, self.server.pedir(ruta.rsplit("/", 1)[1], self._cuerpo()))
            elif ruta == "/autocad/estado" or ruta in RUTAS_POST or ruta.startswith("/autocad/pendiente/"):
                raise ErrorHttp(405, "Método no permitido.")
            else:
                raise ErrorHttp(404, "No existe: use /autocad/estado, /autocad/dibujar, /autocad/verificar, "
                                     "/autocad/mover, /autocad/abrir o /autocad/pendiente/{id}.")
        except ErrorHttp as e:
            self._json(e.codigo, {"ok": False, "error": str(e)})
        except Exception as e:  # noqa: BLE001 - el servidor no se cae por un pedido
            self._json(500, {"ok": False, "error": f"El puente falló ({type(e).__name__})."})

    def _cuerpo(self) -> dict[str, Any]:
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError as e:
            raise ErrorHttp(400, "Content-Length inválido.") from e
        if n > MAX_CUERPO:
            self.close_connection = True
            raise ErrorHttp(413, "Pedido demasiado grande.")
        crudo = self.rfile.read(n) if n > 0 else b""
        if not crudo.strip():
            return {}
        tipo = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if tipo != "application/json":
            raise ErrorHttp(400, "El cuerpo debe ser JSON (Content-Type: application/json).")
        try:
            cuerpo = json.loads(crudo.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as e:
            raise ErrorHttp(400, "El cuerpo no es JSON válido.") from e
        if not isinstance(cuerpo, dict):
            raise ErrorHttp(400, "El cuerpo debe ser un objeto JSON.")
        return cuerpo

    def do_GET(self) -> None:  # noqa: N802
        self._atender("GET")

    def do_POST(self) -> None:  # noqa: N802
        self._atender("POST")

    def do_OPTIONS(self) -> None:  # noqa: N802
        try:
            self._revisar()
        except ErrorHttp as e:
            self._json(e.codigo, {"ok": False, "error": str(e)})
            return
        self.send_response(204)
        self._cors()
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Max-Age", "600")
        if (self.headers.get("Access-Control-Request-Private-Network") or "").lower() == "true":
            self.send_header("Access-Control-Allow-Private-Network", "true")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_PUT(self) -> None:  # noqa: N802
        self._atender("PUT")

    def do_DELETE(self) -> None:  # noqa: N802
        self._atender("DELETE")


def _volver_permitido(origen: str) -> bool:
    return origen != "null" and origen_permitido(origen)


def iniciar(puente: "Puente", puerto: int = PUERTO, *, teclas: bool = False,
            abridor: Callable[[Path], str | None] | None = None,
            autocad_desde: Callable[[], float | None] | None = None) -> Servidor:
    """Arranca el servidor en un hilo aparte (127.0.0.1:puerto; 0 = uno libre). `shutdown()` lo detiene."""
    s = Servidor(puente, puerto, teclas=teclas, abridor=abridor, autocad_desde=autocad_desde)
    threading.Thread(target=s.serve_forever, kwargs={"poll_interval": 0.1}, name="nextbrick-http", daemon=True).start()
    return s
