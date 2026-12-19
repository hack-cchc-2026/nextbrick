"""Servidor HTTP local del puente: la app web pide dibujos a AutoCAD y lee lo que AutoCAD muestra.

Escucha SOLO en 127.0.0.1 (por defecto el puerto 8765; `--puerto` lo cambia, `--sin-http` lo apaga). No sirve
archivos ni recibe rutas: solo deja el mismo pedido pendiente que la herramienta MCP `autocad_dibujar`, que
AutoCAD ejecuta con NBRUN (o solo, si está en NBESCUCHA; o, en modo un clic, el puente carga NextBrick y escribe
NBESCUCHA: ver un_clic.py). O abre un PROYECTO (parque-los-boldos, mirador-los-aromos): su DXF, hecho por el motor,
se abre con `open -a` en planta (2D) y, en modo un clic, el puente carga NextBrick en ese dibujo y lo deja libre
para NB3DMODE, NBAESTHETIC y NBOPTIMAL (ver abrir.py).

Contrato (estable; ver LEEME.md; lo nuevo es opcional y las claves de antes siguen iguales):

    GET  /autocad/estado          {ok, puente: true, autocad_cargado, ultimo: {vit, lote, regimen, veredicto,
                                   veredicto_txt, hora} | null, modo: "manual"|"teclas"|"un_clic", escuchando,
                                   pendiente, estado_autocad: "cerrado"|"abierto_sin_nextbrick"|"cargado"|"escuchando",
                                   que_hacer, dibujo_nextbrick, version_lisp, version_archivo, desactualizado, un_clic,
                                   proyectos: [{id, nombre}]}
    POST /autocad/dibujar         {vit, lote, regimen?, posicion?, escuchar?} → {ok, pendiente_id, modo, instruccion,
                                   estado_autocad, paso?, paso_txt?, repetido?}
    POST /autocad/verificar       {escuchar?} (o sin cuerpo)       → lo mismo
    POST /autocad/mover           {dx_m, dy_m} | {direccion: "izquierda"|"derecha"|"fondo"|"calle", metros?} |
                                  {mejor: true}  (+ escuchar?)     → lo mismo
    POST /autocad/reiniciar       (sin cuerpo) → {ok, pedidos_descartados, escuchaba, olvido_ultimo, estado_autocad,
                                  instruccion}: «Reiniciar la demo»: descarta los pedidos que esperan, suelta AutoCAD
                                  y olvida el último resultado. No borra el dibujo.
    POST /autocad/soltar          (sin cuerpo) → {ok, escuchaba, estado_autocad, instruccion}: AutoCAD deja NBESCUCHA
                                  en menos de un segundo (y, si un apretón de manos iba a escribirlo, ya no lo escribe)
    GET  /autocad/pendiente/{id}  {ok, id, estado: "pendiente"|"dibujado"|"error", resultado, error,
                                   paso: "esperando"|"abriendo"|"cargando"|"dibujando"|"escuchando"|"dibujado"|"error",
                                   paso_txt, paso_fallido, pasos: [{id, estado}], modo, escuchando}
                                  pasos: abriendo|cargando|dibujando|escuchando, cada uno hecho|en_curso|error|
                                  pendiente|omitido; «escuchando» solo en modo un clic (nunca en dibuja y suelta).
                                  Un proyecto (accion "proyecto"): estado "pendiente"|"abierto"|"error", paso
                                  "abriendo"|"cargando"|"listo"|"error", pasos abriendo|cargando; escuchando: false
    GET  /autocad/abrir?vit=…&lote=…&regimen=…[&posicion=x,y,giro][&escuchar=0|1][&volver=URL]
                                  un enlace: lo dibuja en AutoCAD según su estado (ver abrir.py); contesta una
                                  página (Accept: text/html) o JSON (Accept: application/json o ?formato=json)
    POST /autocad/abrir           {vit, lote, regimen?, posicion?, escuchar?} → {ok, pendiente_id, estado_autocad,
                                   accion, instruccion, archivo, vit_nombre, lote_nombre, veredicto, veredicto_txt, …}
    GET  /autocad/abrir?proyecto=…[&vista=2d|3d][&volver=URL][&formato=…]   un proyecto, con las mismas reglas
    POST /autocad/abrir           {proyecto, vista?: "2d"|"3d"} → {ok, pendiente_id, modo, instruccion,
                                   estado_autocad, accion: "abierto"|"error_al_abrir", archivo, proyecto,
                                   proyecto_nombre, vista,
                                   que_hacer, paso?, paso_txt?, pasos?, un_clic?, repetido?}: el DXF del proyecto se
                                   abre SIEMPRE con `open -a` (si AutoCAD escuchaba, antes se suelta). Solo ids de
                                   listar_proyectos(); mezclado con vit/lote, o con otra vista, es un 400

`autocad_cargado` es verdadero solo si AutoCAD está abierto y nextbrick.lsp dio señales en esta sesión de AutoCAD
(o si escucha). Un pedido igual a otro que sigue esperando (misma acción, VIT, lote, régimen y posición) no crea uno
nuevo: devuelve el mismo `pendiente_id` con `repetido: true`. `escuchar` (en modo un clic, verdadero por omisión):
después de dibujar, el puente deja AutoCAD en NBESCUCHA.

Errores: {ok: false, error: "…"} con 400 (pedido inválido), 403 (origen no permitido), 404 o 413.

Navegadores permitidos (CORS): https://brickies.app, https://www.brickies.app, https://nextbrick-tawny.vercel.app,
http://localhost:*, http://127.0.0.1:* y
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
from nextbrick_cad.proyectos import cargar_proyecto, listar_proyectos


import abrir as AB
import mover as MV
import puente as P
import teclas as T
import un_clic as U

if TYPE_CHECKING:
    from puente import Puente

PUERTO = 8765
MAX_CUERPO = 4096
ORIGENES = ("https://brickies.app", "https://www.brickies.app", "https://nextbrick-tawny.vercel.app", "null")
_LOCAL = re.compile(r"^http://(localhost|127\.0\.0\.1)(:\d{1,5})?$")
_HOST = re.compile(r"^(localhost|127\.0\.0\.1)(:\d{1,5})?$")
_ID = re.compile(r"^[0-9A-Za-z-]{1,64}$")
CLAVES = {"dibujar": {"vit", "lote", "regimen", "posicion"}, "verificar": set(),
          "mover": {"dx_m", "dy_m", "direccion", "metros", "mejor"}, "abrir": {"vit", "lote", "regimen", "posicion"}}
COMUNES = {"escuchar"}  # en cualquier pedido: después de dibujar, dejar AutoCAD escuchando (modo un clic)
RUTAS_POST = ("/autocad/dibujar", "/autocad/verificar", "/autocad/mover", "/autocad/abrir", "/autocad/soltar")
DESTINOS_ENLACE = ("document", "iframe", "frame", "empty")  # Sec-Fetch-Dest: un clic, un iframe o fetch; no <img>
INSTRUCCION_MANUAL = "Escribe NBRUN en AutoCAD"
INSTRUCCION_ESCUCHANDO = "AutoCAD está en NBESCUCHA: lo dibuja solo en un momento"
PS_CACHE_S = 1.0  # `ps` a lo más una vez por segundo (la app pregunta el estado seguido)
VERSION_PUENTE = "1.5"  # sube cuando cambia el contrato HTTP (1.4: /autocad/soltar, pasos, dibuja y suelta;
                       # 1.5: /autocad/abrir con un proyecto, que se abre en 2D, y `proyectos` en el estado)
CON_PROYECTO = {"vit", "lote", "regimen", "posicion"}  # lo que no se mezcla con un proyecto
SOLTAR_ESPERA_S = 2.0  # antes de abrir un proyecto: cuánto se espera, a lo más, a que NBESCUCHA suelte AutoCAD


def origen_permitido(origen: str | None) -> bool:
    """Sin Origin (curl, un script local) se permite: lo que corre en este Mac ya puede escribir la carpeta."""
    return origen is None or origen in ORIGENES or bool(_LOCAL.match(origen))


class ErrorHttp(Exception):
    def __init__(self, codigo: int, mensaje: str) -> None:
        super().__init__(mensaje)
        self.codigo = codigo


class Servidor(ThreadingHTTPServer):
    daemon_threads = True
    # True: al reiniciar el puente, una conexión vieja del navegador (FIN_WAIT) no deja el puerto «en uso».
    # Un segundo puente en el mismo puerto falla igual: SO_REUSEADDR no permite dos procesos escuchando.
    allow_reuse_address = True

    def __init__(self, puente: "Puente", puerto: int = PUERTO, *, teclas: bool = False, un_clic: bool = False,
                 abridor: Callable[[Path], str | None] | None = None,
                 autocad_desde: Callable[[], float | None] | None = None, **un_clic_kw: Any) -> None:
        self.puente = puente
        self.un_clic = un_clic
        self.teclas = teclas or un_clic  # un clic escribe en AutoCAD: es el modo teclas que además deja escuchando
        # el enlace /autocad/abrir: quién abre el DXF en AutoCAD y desde cuándo corre AutoCAD (las pruebas los
        # reemplazan: nunca abren AutoCAD de verdad)
        self.abridor = abridor or AB.abrir_con_autocad
        self._autocad_desde = autocad_desde or AB.autocad_desde
        self._cache_ps = autocad_desde is None  # una función inyectada (las pruebas) se pregunta siempre
        self._ps: tuple[float, float | None] | None = None
        self._ultimo_abrir: tuple[tuple, float, dict[str, Any]] | None = None
        self._cerrojo_abrir = threading.Lock()
        # antes de abrir un proyecto con AutoCAD escuchando: cuánto se espera que lo suelte, y cómo se duerme
        self.espera_soltar_s = SOLTAR_ESPERA_S
        self._dormir: Callable[[float], None] = time.sleep
        # el apretón de manos del modo un clic (y --teclas): las pruebas inyectan quién escribe y quién mira
        # (escritor, sondeo), los tiempos, el reloj y dormir (ver un_clic.UnClic)
        self.saludos: U.UnClic | None = None
        if self.teclas:
            self.saludos = U.UnClic(puente, autocad_desde=self.autocad_desde, escuchar_permitido=un_clic, **un_clic_kw)
        super().__init__(("127.0.0.1", puerto), Manejador)

    def autocad_desde(self) -> float | None:
        """Desde cuándo corre AutoCAD (`ps`, a lo más una vez por segundo)."""
        if not self._cache_ps:
            return self._autocad_desde()
        ahora = time.monotonic()
        if self._ps is None or ahora - self._ps[0] > PS_CACHE_S:
            self._ps = (ahora, self._autocad_desde())
        return self._ps[1]

    def modo_nombre(self) -> str:
        return "un_clic" if self.un_clic else "teclas" if self.teclas else "manual"

    def modo_txt(self) -> str:
        """El nombre del modo para las personas («teclas» es «dibuja y suelta»)."""
        return {"un_clic": "un clic", "teclas": "dibuja y suelta", "manual": "manual"}[self.modo_nombre()]

    def soltar(self) -> dict[str, Any]:
        """POST /autocad/soltar: AutoCAD deja de escuchar (soltar.txt) y un apretón de manos en curso ya no escribe
        NBESCUCHA."""
        p = self.puente
        cancelado = self.saludos.no_escuchar() if self.saludos is not None else False
        r = p.soltar()
        estaba = r["escuchaba"]
        instruccion = ("AutoCAD deja de escuchar en menos de un segundo: vuelve a ser tuyo." if estaba else
                       "AutoCAD no estaba escuchando: ya es tuyo." + (" (El puente ya no escribirá NBESCUCHA.)"
                                                                       if cancelado else ""))
        return {"ok": True, "escuchaba": estaba, "estado_autocad": "cargado" if estaba else self.estado_autocad(),
                "instruccion": instruccion}

    def reiniciar(self) -> dict[str, Any]:
        """POST /autocad/reiniciar: «Reiniciar la demo». Descarta los pedidos que esperan, suelta AutoCAD si estaba
        escuchando y olvida el último resultado: el puente queda como recién encendido. No borra el dibujo."""
        p = self.puente
        if self.saludos is not None:
            self.saludos.no_escuchar()
        o = p.olvidar()   # antes de soltar: con un nextbrick.lsp viejo, soltar deja «fin-escucha» en pendiente.lsp
        with self._cerrojo_abrir:  # el mismo enlace, justo después de reiniciar, se atiende de nuevo (no «repetido»)
            self._ultimo_abrir = None
        estaba = p.soltar("«Reiniciar la demo» en la app")["escuchaba"]
        n = o["pedidos_descartados"]
        partes = [("Descarté 1 pedido que esperaba." if n == 1 else f"Descarté {n} pedidos que esperaban.") if n
                  else "No había pedidos esperando."]
        if estaba:
            partes.append("AutoCAD deja de escuchar en menos de un segundo.")
        partes.append("Lo próximo que mandes se dibuja desde cero.")
        return {"ok": True, "pedidos_descartados": n, "escuchaba": estaba, "olvido_ultimo": o["habia_ultimo"],
                "estado_autocad": "cargado" if estaba else self.estado_autocad(), "instruccion": " ".join(partes)}

    def estado_autocad(self) -> str:
        return AB.estado_autocad(self.puente, self.autocad_desde())

    def _escuchar(self, cuerpo: dict[str, Any]) -> bool:
        """`escuchar` del pedido (verdadero o falso); si no viene, el del modo (un clic: sí). Solo el modo un clic deja
        AutoCAD escuchando: en dibuja y suelta (--teclas) y en manual es siempre falso, pida lo que pida la app."""
        v = cuerpo.pop("escuchar", None)
        if v is not None and not isinstance(v, bool):
            raise ErrorHttp(400, "escuchar: true o false.")
        if not self.un_clic:
            return False
        return True if v is None else v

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
        # tras un movimiento (NBMUEVE o POST /autocad/mover): la línea de NBMUEVE, qué cambió y cuál fue el paso;
        # null si lo último fue un dibujo o una verificación
        for k in ("linea", "cambio", "movimiento"):
            out[k] = u.get(k) or None
        for clave, buscar in (("vit", p.datos.vit), ("lote", p.datos.lote)):
            try:
                out[f"{clave}_nombre"] = buscar(str(u.get(clave))).nombre
            except Exception:  # noqa: BLE001 - un id viejo que ya no está en los datos
                out[f"{clave}_nombre"] = None
        return out

    def estado(self) -> dict[str, Any]:
        p = self.puente
        est = self.estado_autocad()
        escuchando = est == "escuchando"
        pendiente = None
        try:
            linea = p.ruta("pendiente.lsp").read_text(encoding="utf-8")
            m = re.match(r'\(\s*"[^"]*"\s+"([^"]+)"', linea)
            pendiente = m.group(1) if m else None
        except OSError:
            pass
        with p.cerrojo:
            act = p.actividad_autocad
        li = p.lisp()
        vivo = est in ("cargado", "escuchando")
        desactualizado = vivo and li["desactualizado"]
        s = self.saludos.actual if self.saludos else None
        return {
            "ok": True, "puente": True,
            "autocad_cargado": vivo,
            "ultimo": self.ultimo(),
            "modo": self.modo_nombre(),
            "escuchando": escuchando,
            "pendiente": pendiente,
            "actividad_autocad_hace_s": None if act is None else round(time.time() - act, 1),
            "estado_autocad": est,
            "que_hacer": AB.que_hacer(est, self.modo_nombre(), desactualizado=desactualizado),
            "dibujo_nextbrick": li["dibujo"] if vivo else None,
            "version_lisp": li["version"] if vivo else None,
            "version_archivo": li["version_archivo"],
            "version_puente": VERSION_PUENTE,
            "version_lsp": li["version_archivo"],  # el nextbrick.lsp de este puente (el cargado: version_lisp)
            "desactualizado": desactualizado,
            "un_clic": None if s is None else {"pendiente_id": s.id, **s.vista()},
            "proyectos": self.proyectos(),
        }

    def proyectos(self) -> list[dict[str, str]]:
        """Los proyectos que el enlace sabe abrir: [{id, nombre}] (uno que no se puede leer no se ofrece)."""
        raiz = getattr(self.puente.datos, "raiz", None)
        out = []
        for pid in listar_proyectos(raiz):
            try:
                out.append({"id": pid, "nombre": cargar_proyecto(pid, raiz).nombre})
            except Exception:  # noqa: BLE001 - un proyecto roto no tumba el estado
                continue
        return out

    def _instruccion(self, accion: str, estado: str, id_: str, escuchar: bool) -> tuple[str, dict[str, Any]]:
        """Qué hacer (o qué hizo el puente) según el estado de AutoCAD y el modo. En modo un clic / teclas, empieza
        el apretón de manos (o se suma al que está en curso). Nunca dice «NBRUN» si NextBrick no está cargado."""
        if estado == "escuchando":
            return INSTRUCCION_ESCUCHANDO, {}
        if self.saludos is not None and estado != "cerrado":
            s = self.saludos.iniciar(id_, estado=estado, escuchar=escuchar)
            if s.paso == "error":
                return s.paso_txt, {"paso": s.paso, "paso_txt": s.paso_txt, "pasos": s.pasos()}
            que = ("lo dibuja en AutoCAD (escribe NBRUN, o carga NextBrick si hace falta)"
                   + (" y deja AutoCAD escuchando" if escuchar else "; después AutoCAD queda libre"))
            return (f"Enviado a AutoCAD ({self.modo_txt()}): el puente {que}. AutoCAD tiene que quedar al frente: no "
                    "escribas en él mientras tanto.", {"paso": s.paso, "paso_txt": s.paso_txt, "pasos": s.pasos()})
        if estado == "cargado":
            return INSTRUCCION_MANUAL, {}
        if estado == "abierto_sin_nextbrick":
            return ("Falta cargar NextBrick en AutoCAD: escribe APPLOAD, elige nextbrick.lsp y Cargar; después escribe "
                    "NBRUN."), {}
        if accion == "dibujar":  # quien pide esto ya apretó «Abrir en AutoCAD»: no se le dice que lo apriete
            return ("AutoCAD está cerrado: ábrelo, carga NextBrick (APPLOAD → nextbrick.lsp) y escribe NBRUN; el "
                    "pedido te espera."), {}
        return ("AutoCAD está cerrado: primero abre en AutoCAD una vivienda; después se puede mover o verificar."), {}

    def pedir(self, accion: str, cuerpo: dict[str, Any], *, estado: str | None = None) -> dict[str, Any]:
        """Valida y deja el pedido en pendiente.lsp. Lo que no está en el catálogo, se rechaza (400). Si el mismo
        pedido ya está esperando, no se crea otro: se devuelve su id (`repetido`)."""
        p = self.puente
        cuerpo = dict(cuerpo)
        escuchar = self._escuchar(cuerpo)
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
        estado = estado or self.estado_autocad()
        if accion == "dibujar" and estado == "cerrado" and self.saludos is not None:
            return self.abrir({**cuerpo, "escuchar": escuchar})  # un clic: abre AutoCAD con la lámina y sigue
        with p.cerrojo:  # escribir y anotar juntos: dos pedidos seguidos quedan en orden
            igual = p.pendiente_igual(accion, tuple(args))
            if igual is not None:
                id_ = igual["id"]
            else:
                id_ = P.dejar_pendiente(p.carpeta, accion, *args)
                p.nuevo_pedido_app(id_, accion, datos, tuple(args))
        instruccion, extra_r = self._instruccion(accion, estado, id_, escuchar)
        p.anotar(f"{'app web':<15} {accion} {' '.join(args[:3])} → pendiente {id_}"
                 + (" (el mismo de recién)" if igual is not None else "") + f" · {instruccion}")
        r = {"ok": True, "pendiente_id": id_, "modo": self.modo_nombre(), "instruccion": instruccion,
             "estado_autocad": estado, **extra_r}
        if igual is not None:
            r["repetido"] = True
        return r

    def validar_dibujo(self, cuerpo: dict[str, Any]) -> tuple[list[str], dict[str, Any]]:
        """{vit, lote, regimen?, posicion?} → los argumentos de pendiente.lsp y lo que se anota. Solo ids del catálogo."""
        p = self.puente
        vit, lote, regimen = cuerpo.get("vit"), cuerpo.get("lote"), cuerpo.get("regimen") or "general"
        if not isinstance(vit, str) or vit not in p.datos.vits():
            raise ErrorHttp(400, "VIT desconocida: usa un id del catálogo.")
        if not isinstance(lote, str) or lote not in p.datos.lotes():
            raise ErrorHttp(400, "Lote desconocido: usa un id del catálogo.")
        if regimen not in P.REGIMENES:
            raise ErrorHttp(400, "Régimen desconocido: usa general o art_6_2_9.")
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
        la lámina en un DXF (cerrado, o abierto sin NextBrick). En modo un clic, además carga NextBrick y deja
        AutoCAD escuchando. El mismo enlace dos veces en 3 s (o mientras su apretón de manos sigue) cuenta una vez."""
        if "proyecto" in cuerpo:
            return self.abrir_proyecto(cuerpo, nota)
        p = self.puente
        cuerpo = dict(cuerpo)
        escuchar = self._escuchar(cuerpo)
        extra = set(cuerpo) - CLAVES["abrir"]
        if extra:
            raise ErrorHttp(400, f"Campos desconocidos: {', '.join(sorted(extra))}.")
        args, datos = self.validar_dibujo(cuerpo)
        clave = tuple(args)
        with self._cerrojo_abrir:
            u = self._ultimo_abrir
            if u is not None and u[0] == clave:
                s_ = self.saludos.de(u[2]["pendiente_id"]) if self.saludos else None
                if time.time() - u[1] < AB.REPETIDO_S or (s_ is not None and s_.fin is None):
                    return {**u[2], "repetido": True}
            vit, lote, regimen = datos["vit"], datos["lote"], datos["regimen"]
            try:
                ev, otro, _ = p.evaluar_dibujo({"vit": vit, "lote": lote, "posicion": datos["posicion"]}, regimen)
            except P.ErrorPedido as e:
                raise ErrorHttp(400, str(e)) from e
            estado = self.estado_autocad()
            archivo = None
            if estado in ("cerrado", "abierto_sin_nextbrick"):
                with p.cerrojo:
                    id_ = P.dejar_pendiente(p.carpeta, "dibujar", *args)
                    p.nuevo_pedido_app(id_, "dibujar", datos, tuple(args))
                ruta = AB.escribir_dxf(p.carpeta, ev, otro, id_)
                AB.nota_para_lisp(p.carpeta, id_, ruta)
                archivo = str(ruta)
                err = self.abridor(ruta)
                accion = "abierto" if err is None else "error_al_abrir"
                instruccion = ("Abriendo AutoCAD con la lámina ya dibujada" if err is None else
                               f"{err} El archivo con la lámina quedó en {ruta}")
                r = {"ok": True, "pendiente_id": id_, "modo": self.modo_nombre(), "instruccion": instruccion}
                if err is None and self.saludos is not None:
                    sal = self.saludos.iniciar(id_, estado=estado, escuchar=escuchar, archivo=ruta)
                    r.update(paso=sal.paso, paso_txt=sal.paso_txt, pasos=sal.pasos(), un_clic=True)
                    if sal.paso == "error":
                        r["instruccion"] = f"{instruccion}. {sal.paso_txt}"
                    else:
                        r["instruccion"] = (f"Enviado a AutoCAD ({self.modo_txt()}): " + instruccion[0].lower()
                                            + instruccion[1:] + "; el puente carga NextBrick"
                                            + (" y lo deja escuchando" if escuchar else "; después AutoCAD queda libre")
                                            + ".")
                p.anotar(f"{'enlace':<15} abrir {vit} {lote} {regimen} → {ruta.name} · {r['instruccion']}")
            else:
                AB.borrar_nota(p.carpeta)
                r = self.pedir("dibujar", {**{k: v for k, v in cuerpo.items() if v is not None}, "escuchar": escuchar},
                               estado=estado)
                if r.get("paso") and r["paso"] != "error" and self.saludos is not None:
                    accion = "un_clic"
                    r["un_clic"] = True
                else:
                    accion = "pendiente"
            vit_nombre, lote_nombre = AB.nombres(p, vit, lote)
            r.update(estado_autocad=estado, accion=accion, archivo=archivo, vit=vit, lote=lote, regimen=regimen,
                     vit_nombre=vit_nombre, lote_nombre=lote_nombre, veredicto=ev.veredicto,
                     veredicto_txt=AB.veredicto_txt(ev.veredicto),
                     que_hacer=AB.que_hacer(estado, self.modo_nombre(), accion=accion))
            if nota:
                r["nota"] = nota
            self._ultimo_abrir = (clave, time.time(), r)
            return r

    # ---- un proyecto

    def validar_proyecto(self, cuerpo: dict[str, Any]) -> tuple[str, str]:
        """{proyecto, vista?} → (id, vista). Solo ids de listar_proyectos(); vista 2d (por omisión) o 3d. Un proyecto
        no se mezcla con vit, lote, regimen ni posicion, y nunca deja AutoCAD escuchando."""
        cuerpo = dict(cuerpo)
        if CON_PROYECTO & set(cuerpo):
            raise ErrorHttp(400, "Un proyecto se abre solo: no se mezcla con vit, lote, regimen ni posicion (pide "
                                 "uno u otro).")
        if cuerpo.pop("escuchar", None) not in (None, False):
            raise ErrorHttp(400, "Un proyecto nunca deja AutoCAD escuchando: escuchar solo puede ser false.")
        extra = set(cuerpo) - {"proyecto", "vista"}
        if extra:
            raise ErrorHttp(400, f"Campos desconocidos: {', '.join(sorted(extra))}.")
        ids = listar_proyectos(getattr(self.puente.datos, "raiz", None))
        pid = cuerpo.get("proyecto")
        if not isinstance(pid, str) or pid not in ids:
            raise ErrorHttp(400, "Proyecto desconocido: usa " + (" o ".join(ids) if ids else "un proyecto de la lista")
                            + ".")
        vista = cuerpo.get("vista")
        vista = "2d" if vista in (None, "") else vista
        if vista not in AB.VISTAS:
            raise ErrorHttp(400, "Vista desconocida: usa 2d (la planta) o 3d.")
        return pid, vista

    def _esperar_soltar(self) -> bool:
        """Tras soltar AutoCAD: espera (a lo más `espera_soltar_s`) que NBESCUCHA termine (borra escucha.txt al
        salir)."""
        t0 = time.monotonic()
        while self.puente.escuchando():
            if time.monotonic() - t0 >= self.espera_soltar_s:
                return False
            self._dormir(0.1)
        return True

    def abrir_proyecto(self, cuerpo: dict[str, Any], nota: str | None = None) -> dict[str, Any]:
        """Un proyecto: su DXF (planta y edificio en 3D, abre en `vista`) en abrir/, y `open -a` SIEMPRE, esté AutoCAD
        como esté: es un dibujo hecho, AutoLISP no lo dibuja. Antes se descarta la lámina que esperaba (nextbrick.lsp
        no la dibuja en el proyecto) y, si AutoCAD escuchaba, se suelta (como /autocad/soltar). En modo un clic o
        dibuja y suelta, el puente carga NextBrick en ese dibujo y termina sin dejarlo escuchando (un_clic.py,
        solo_cargar). El mismo proyecto dos veces en 3 s (o mientras su apretón de manos sigue) cuenta una vez."""
        p = self.puente
        pid, vista = self.validar_proyecto(cuerpo)
        clave = ("proyecto", pid, vista)
        with self._cerrojo_abrir:
            u = self._ultimo_abrir
            if u is not None and u[0] == clave:
                s_ = self.saludos.de(u[2]["pendiente_id"]) if self.saludos else None
                if time.time() - u[1] < AB.REPETIDO_S or (s_ is not None and s_.fin is None):
                    return {**u[2], "repetido": True}
            proyecto = cargar_proyecto(pid, getattr(p.datos, "raiz", None))
            estado = self.estado_autocad()
            id_ = P.nuevo_id()
            try:
                ruta = AB.escribir_dxf_proyecto(p.carpeta, proyecto, vista, id_)
            except Exception as e:  # noqa: BLE001 - se dice claro, y AutoCAD no se toca
                raise ErrorHttp(500, f"No pude armar el DXF del proyecto ({type(e).__name__}: {e}).") from e
            # lo que esperaba en pendiente.lsp (una lámina) ya no se dibuja: tampoco en el proyecto, al cargar
            descartados = p.descartar_pedidos("Se abrió un proyecto en AutoCAD antes de que AutoCAD lo tomara.")
            for nombre in ("pendiente.lsp", "abrir.txt"):
                try:
                    p.ruta(nombre).unlink()
                except OSError:
                    pass
            # AutoCAD escuchando: se suelta antes de abrir (como /autocad/soltar), así el dibujo nuevo no queda trabado
            if self.saludos is not None:
                self.saludos.no_escuchar()
            soltado = None
            if estado == "escuchando":
                p.soltar("se abre un proyecto")
                soltado = self._esperar_soltar()
            err = self.abridor(ruta)
            archivo, nombre = str(ruta), proyecto.nombre
            accion = "abierto" if err is None else "error_al_abrir"
            un_clic = err is None and self.saludos is not None
            error = None if err is None else f"{err} El archivo del proyecto quedó en {ruta}"
            with p.cerrojo:  # en curso mientras el puente carga NextBrick: «Reiniciar» no lo descarta
                p.nuevo_pedido_app(id_, "proyecto", {"proyecto": pid, "vista": vista})
                p.pedidos_app[id_].update(
                    estado="error" if err else "pendiente" if un_clic else "abierto", en_curso=un_clic, error=error,
                    resultado={"proyecto": pid, "proyecto_nombre": nombre, "vista": vista, "archivo": archivo})
            instruccion = (f"Abriendo «{nombre}» en AutoCAD, {U.VISTA_TXT[vista]}" if err is None else error)
            r: dict[str, Any] = {"ok": True, "pendiente_id": id_, "modo": self.modo_nombre(),
                                 "instruccion": instruccion}
            if un_clic:
                assert self.saludos is not None
                sal = self.saludos.iniciar(id_, estado=estado, escuchar=False, archivo=ruta, solo_cargar=True,
                                           vista=vista)
                r.update(paso=sal.paso, paso_txt=sal.paso_txt, pasos=sal.pasos(), un_clic=True)
                r["instruccion"] = (f"{instruccion}. {sal.paso_txt}" if sal.paso == "error" else
                                    f"Enviado a AutoCAD ({self.modo_txt()}): " + instruccion[0].lower()
                                    + instruccion[1:] + "; el puente carga NextBrick en ese dibujo y AutoCAD queda "
                                    "libre.")
            r.update(estado_autocad=estado, accion=accion, archivo=archivo, proyecto=pid, proyecto_nombre=nombre,
                     vista=vista, que_hacer=AB.que_hacer_proyecto(self.modo_nombre(), accion, vista))
            if nota:
                r["nota"] = nota
            p.anotar(f"{'enlace':<15} proyecto {pid} ({vista}) → {ruta.name} · {r['instruccion']}"
                     + (f" · descarté {descartados} pedido(s) que esperaban" if descartados else "")
                     + ("" if soltado is None else " · AutoCAD soltado" if soltado else
                        " · AutoCAD seguía escuchando al abrir"))
            self._ultimo_abrir = (clave, time.time(), r)
            return r

    def _pendiente_proyecto(self, id_: str, r: dict[str, Any], s: "U.Saludo | None") -> dict[str, Any]:
        """/autocad/pendiente/{id} de un proyecto: estado «pendiente» (el puente sigue: abriendo, cargando),
        «abierto» (listo: abierto y, en modo un clic, con NextBrick cargado) o «error» (con el texto). Nunca queda
        escuchando."""
        estado = r["estado"]
        if s is not None and s.solo_cargar:
            estado = {"listo": "abierto", "error": "error"}.get(s.paso, "pendiente")
            paso, txt, pasos = s.paso, s.paso_txt, s.pasos()
            fallido, error = (s.paso_fallido, s.error) if s.paso == "error" else (None, None)
        elif estado == "error":
            error = r.get("error")
            paso, txt, fallido = "error", f"No se pudo abrir el proyecto: {error}", "abriendo"
            pasos = [{"id": "abriendo", "estado": "error"}]
        else:  # modo manual (o un apretón de manos que ya se olvidó)
            vista = (r.get("pedido") or {}).get("vista") or "2d"
            fin = estado == "abierto"
            paso = "listo" if fin else "abriendo"
            txt = AB.listo_manual(vista) if fin else U.PROYECTO_TXT["abriendo"]
            fallido, error = None, None
            pasos = [{"id": "abriendo", "estado": "hecho" if fin else "en_curso"}]
        return {"ok": True, "id": id_, "accion": "proyecto", "estado": estado, "resultado": r.get("resultado"),
                "error": error, "paso": paso, "paso_txt": txt, "paso_fallido": fallido, "pasos": pasos,
                "modo": self.modo_nombre(), "escuchando": False}

    def pendiente(self, id_: str) -> dict[str, Any]:
        """El pedido, con `paso` y `paso_txt`: en qué va (abriendo, cargando, dibujando, escuchando, dibujado, error,
        o esperando a que alguien escriba NBRUN), en castellano."""
        p = self.puente
        with p.cerrojo:
            r = p.pedidos_app.get(id_)
            r = None if r is None else dict(r)
        if r is None:
            raise ErrorHttp(404, "No conozco ese pedido (¿se reinició el puente?).")
        s = self.saludos.de(id_) if self.saludos else None
        if r.get("accion") == "proyecto":
            return self._pendiente_proyecto(id_, r, s)
        estado = r["estado"]
        if estado == "dibujado":
            if s is not None and s.paso == "dibujado":
                paso, txt = "dibujado", s.paso_txt
            elif s is not None and s.fin is None:
                paso, txt = s.paso, s.paso_txt  # dibujado: el puente todavía deja AutoCAD escuchando
            else:
                paso, txt = "dibujado", "Ya está dibujado" + (" · AutoCAD quedó escuchando" if p.escuchando() else "")
        elif estado == "error":
            paso, txt = "error", f"AutoCAD no lo dibujó: {r.get('error') or 'error'}"
        elif s is not None and s.id == id_:
            paso, txt = s.paso, s.paso_txt
        elif r.get("en_curso"):
            paso, txt = "dibujando", U.PASOS_TXT["dibujando"]
        else:
            est = self.estado_autocad()
            paso = "esperando"
            txt = ("AutoCAD está escuchando: lo dibuja solo en un momento." if est == "escuchando" else
                   AB.que_hacer(est, "manual", accion="pendiente"))
        # lo mismo, para máquinas: qué paso falló y la lista de pasos con su estado
        if s is not None:
            pasos = s.pasos()
            fallido = s.paso_fallido if paso == "error" else None
            if estado == "error" and fallido is None:
                fallido = "dibujando"
            if estado == "error" and not any(x["estado"] == "error" for x in pasos):
                pasos = [x if x["id"] != "dibujando" else {**x, "estado": "error"} for x in pasos]
        else:
            fallido = "dibujando" if estado == "error" else None
            pasos = [{"id": "dibujando", "estado": {"dibujado": "hecho", "error": "error"}.get(
                estado, "en_curso" if paso == "dibujando" else "pendiente")}]
        escucha = bool(s is not None and s.escuchando) or (estado == "dibujado" and p.escuchando())
        return {"ok": True, "id": id_, "accion": r.get("accion"), "estado": estado,
                "resultado": r.get("resultado"), "error": r.get("error"), "paso": paso, "paso_txt": txt,
                "paso_fallido": fallido, "pasos": pasos, "modo": self.modo_nombre(), "escuchando": escucha}


class Manejador(BaseHTTPRequestHandler):
    server: Servidor
    protocol_version = "HTTP/1.1"
    server_version = f"NextBrickPuente/{VERSION_PUENTE}"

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
                self._html(e.codigo, f"<!DOCTYPE html><html lang=es><meta charset=utf-8><title>Brickies by NextBrick</title>"
                                     f"<p>No se pudo abrir en AutoCAD: {AB.html.escape(str(e))}</p></html>")
                return
            raise
        if not html_:
            self._json(200, r)
            return
        host = self.headers.get("Host", "127.0.0.1")
        enlace = f"http://{host}/autocad/abrir?" + "&".join(
            f"{k}={AB.quote(str(r[k]))}" for k in (("proyecto", "vista") if r.get("proyecto") else
                                                    ("vit", "lote", "regimen")))
        if cuerpo.get("posicion") and not r.get("proyecto"):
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
            raise ErrorHttp(403, "Host no permitido: usa http://127.0.0.1.")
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
            elif metodo == "POST" and ruta == "/autocad/soltar":
                self._cuerpo()  # se lee (y se valida) aunque no se use
                self._json(200, self.server.soltar())
            elif metodo == "POST" and ruta == "/autocad/reiniciar":
                self._cuerpo()
                self._json(200, self.server.reiniciar())
            elif metodo == "POST" and ruta in RUTAS_POST:
                self._json(200, self.server.pedir(ruta.rsplit("/", 1)[1], self._cuerpo()))
            elif ruta in ("/autocad/estado", "/autocad/reiniciar") or ruta in RUTAS_POST or ruta.startswith("/autocad/pendiente/"):
                raise ErrorHttp(405, "Método no permitido.")
            else:
                raise ErrorHttp(404, "No existe: usa /autocad/estado, /autocad/dibujar, /autocad/verificar, "
                                     "/autocad/mover, /autocad/abrir, /autocad/soltar, /autocad/reiniciar o "
                                     "/autocad/pendiente/{id}.")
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


def iniciar(puente: "Puente", puerto: int = PUERTO, *, teclas: bool = False, un_clic: bool = False,
            abridor: Callable[[Path], str | None] | None = None,
            autocad_desde: Callable[[], float | None] | None = None, **un_clic_kw: Any) -> Servidor:
    """Arranca el servidor en un hilo aparte (127.0.0.1:puerto; 0 = uno libre). `shutdown()` lo detiene.
    `un_clic_kw`: escritor, sondeo, tiempos, lsp, reloj, dormir, en_hilo (las pruebas; ver un_clic.UnClic)."""
    s = Servidor(puente, puerto, teclas=teclas, un_clic=un_clic, abridor=abridor, autocad_desde=autocad_desde,
                 **un_clic_kw)
    threading.Thread(target=s.serve_forever, kwargs={"poll_interval": 0.1}, name="nextbrick-http", daemon=True).start()
    return s
