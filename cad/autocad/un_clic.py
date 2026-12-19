"""El puente escribe en AutoCAD por usted: un pedido de la app (/autocad/abrir, /dibujar, /mover…) termina con la
lámina dibujada sin que nadie escriba nada. Dos modos, los dos opcionales (por omisión el puente nunca escribe en
AutoCAD):

  `--dibuja-y-suelta` (= `--teclas`)  el recomendado para una demo: cada clic dibuja y AutoCAD queda libre.
  `--un-clic`                          además deja AutoCAD en NBESCUCHA (el próximo clic se dibuja solo, pero mientras
                                       escucha AutoCAD no se puede usar; se suelta con Esc, «Soltar AutoCAD» o solo
                                       tras 60 s sin pedidos).

El apretón de manos (cada paso espera su acuse en la carpeta de intercambio, con un tiempo máximo):

  abriendo    (si el puente abrió la lámina con `open -a`) espera que AutoCAD corra y que la ventana del dibujo esté
              lista y sin diálogos, o que nextbrick.lsp se anuncie solo en ese dibujo («Cargar al inicio»: entonces
              no hay que cargarlo, y S::STARTUP atiende el pedido).
  (corto)     si NextBrick ya está cargado en esta sesión, en la versión del archivo, y la ventana de AutoCAD muestra
              el dibujo en que dio su última señal: escribe solo `NBRUN` + Enter. Si NBRUN no toma el pedido en
              unos segundos, carga NextBrick (abajo), una vez.
  cargando    deja un-clic.txt (hora, id, «cargando», escuchar) y escribe en la línea de comandos
              `(load "<ruta de nextbrick.lsp>")` + Enter. Acuse: nextbrick.lsp, al cargarse, escribe lisp.txt con
              «saludo=<id>» y atiende ahí mismo el pedido pendiente (como NBRUN), en el dibujo que esté al frente.
  dibujando   espera que AutoCAD termine el dibujo (hecho-<id>.txt, que el puente ya sigue).
  escuchando  con «escuchar» (por omisión en --un-clic) escribe `NBESCUCHA` + Enter. Acuse: el latido escucha.txt.
              Desde ahí, cada pedido se dibuja solo, sin escribir nada.
  dibujado    listo: «Ya está dibujado · AutoCAD quedó escuchando» (o «… quedó libre»).
  error       un paso no tuvo su acuse a tiempo, o AutoCAD no estaba al frente, o tenía un diálogo: el puente deja de
              escribir (nunca reintenta solo) y dice qué paso falló y qué hacer a mano.

Por qué cargar y después escribir NBESCUCHA (dos pasos con acuse) y no quedarse escuchando al cargar: un bucle
durante la carga de un dibujo (Cargar al inicio, S::STARTUP) congelaría la apertura; escrito en la línea de comandos,
NBESCUCHA es exactamente lo que haría una persona, y Esc lo corta como siempre.

Por qué teclas y no el portapapeles: Cmd+V en AutoCAD, si el foco no está en la línea de comandos, es PEGAPORTAPAPELES
(pega el texto como un objeto en el dibujo), y restaurar el portapapeles del usuario no es confiable (imágenes,
archivos, gestores de portapapeles). Por eso se escribe con teclas, y solo con ASCII: si la ruta tiene tildes o eñes,
esas letras van como (chr N) dentro de un (strcat …), que no depende de la distribución del teclado.

Seguridad: se escriben solo tres textos fijos, que no dependen del pedido: la carga de nextbrick.lsp desde la ruta
de este puente, NBRUN y NBESCUCHA. Nada del pedido (ids, nombres, posiciones) se escribe nunca en AutoCAD; los ids ya vienen
validados contra el catálogo. Antes de escribir, el guion de teclas.py revisa que AutoCAD esté al frente y sin
diálogos, y no escribe si algo no calza. Un apretón de manos a la vez; tras uno fallido, otro no escribe antes de
`entre_fallas_s`.
"""

from __future__ import annotations

import math
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable

import teclas as T

if TYPE_CHECKING:
    from puente import Puente

LSP = Path(__file__).resolve().with_name("nextbrick.lsp")
ESCUCHAR = "NBESCUCHA"
CORRER = "NBRUN"  # con NextBrick ya cargado (y al día) en el dibujo que se ve: lo más corto que dibuja
FINALES = ("dibujado", "error")
ORDEN = ("abriendo", "cargando", "dibujando", "escuchando")  # los pasos con trabajo, en el orden en que pueden ir

PASOS_TXT = {
    "abriendo": "Abriendo AutoCAD…",
    "cargando": "Cargando NextBrick en AutoCAD…",
    "dibujando": "Dibujando…",
    "escuchando": "Ya está dibujado · dejando AutoCAD escuchando…",
    "dibujado": "Ya está dibujado · AutoCAD quedó escuchando",
    "libre": "Ya está dibujado · AutoCAD quedó libre",
}

A_MANO = {
    "abriendo": "Abra la lámina en AutoCAD a mano (el archivo que muestra la página), cargue NextBrick (APPLOAD → "
                "nextbrick.lsp) y escriba NBRUN.",
    "cargando": "Cargue NextBrick a mano: en AutoCAD, APPLOAD → nextbrick.lsp → Cargar; después escriba NBRUN.",
    "dibujando": "En AutoCAD, escriba NBRUN y Enter.",
    "escuchando": "En AutoCAD, escriba NBESCUCHA y Enter.",
}


@dataclass
class Tiempos:
    """Cuánto se espera cada acuse (segundos). Las pruebas los acortan o los alargan."""
    abrir_s: float = 120.0  # de `open -a` a la ventana del dibujo lista (AutoCAD en frío tarda)
    sin_titulo_s: float = 25.0  # si el título de la ventana no trae el nombre del DXF, se escribe igual pasado esto
    anuncio_s: float = 3.0  # con la ventana lista, cuánto se espera a que nextbrick.lsp se anuncie solo
    carga_s: float = 20.0  # de escribir (load …) a lisp.txt con el saludo (un aviso de seguridad lo frena)
    toma_s: float = 4.0  # tras cargar, cuánto se espera a que nextbrick.lsp tome el pedido
    dibujo_s: float = 45.0  # de tomar el pedido a dibujarlo
    escucha_s: float = 10.0  # de escribir NBESCUCHA al latido escucha.txt
    entre_fallas_s: float = 10.0  # tras un apretón de manos fallido, otro no escribe antes de esto
    intervalo: float = 0.25


def texto_lisp(s: str) -> str:
    """Un texto como expresión AutoLISP escrita solo con ASCII: "…", o (strcat "…" (chr 241) "…") si tiene letras
    fuera del ASCII (las teclas las escriben mal según la distribución del teclado; chr no)."""
    if any(ord(c) < 32 or ord(c) == 127 for c in s):
        raise ValueError("La ruta de nextbrick.lsp tiene caracteres de control: no se puede escribir en AutoCAD. "
                         "Mueva el repositorio a otra carpeta.")
    partes: list[str] = []
    actual = ""
    for c in s:
        if ord(c) < 128:
            actual += "\\" + c if c in '"\\' else c
            continue
        if actual:
            partes.append(f'"{actual}"')
            actual = ""
        partes.append(f"(chr {ord(c)})")
    if actual or not partes:
        partes.append(f'"{actual}"')
    return partes[0] if len(partes) == 1 else "(strcat " + " ".join(partes) + ")"


def texto_carga(lsp: Path = LSP) -> str:
    """Lo que se escribe en la línea de comandos para cargar nextbrick.lsp: (load "<ruta absoluta>")."""
    return f"(load {texto_lisp(str(Path(lsp).resolve()))})"


class _Falla(Exception):
    def __init__(self, paso: str, mensaje: str) -> None:
        super().__init__(mensaje)
        self.paso, self.mensaje = paso, mensaje


@dataclass
class Saludo:
    """Un apretón de manos en curso (o terminado). `id`: el pedido que sigue (uno nuevo reemplaza al anterior)."""
    id: str
    estado_inicial: str
    escuchar: bool
    archivo: Path | None = None
    ids: set[str] = field(default_factory=set)
    paso: str = "cargando"
    paso_txt: str = PASOS_TXT["cargando"]
    paso_fallido: str | None = None
    error: str | None = None
    escuchando: bool = False
    escritos: list[str] = field(default_factory=list)  # lo que se intentó escribir, en orden
    recorrido: list[str] = field(default_factory=list)  # los pasos por los que pasó, en orden (sin repetir)
    id_saludo: str | None = None  # el id que va en un-clic.txt (y vuelve en lisp.txt)
    inicio: float = field(default_factory=time.time)  # hora real (para comparar con archivos)
    fin: float | None = None

    def pasos(self) -> list[dict[str, str]]:
        """Los pasos de este pedido, para la app: [{id, estado}], en orden. estado: «hecho», «en_curso», «error»,
        «pendiente» (todavía no llega) u «omitido» (no se hizo porque otro falló). «escuchando» aparece solo si el
        pedido deja AutoCAD escuchando (nunca en dibuja y suelta)."""
        hechos = [p for p in self.recorrido if p in ORDEN]
        quedan = [p for p in ORDEN[ORDEN.index(hechos[-1]) + 1 if hechos else 0:]
                  if p not in hechos and (p != "escuchando" or self.escuchar) and p != "abriendo"
                  and (p != "cargando" or (hechos and hechos[-1] == "abriendo"))]
        fallo = self.paso == "error"
        out = []
        for p in hechos:
            if fallo and p == self.paso_fallido:
                e = "error"
            elif p == "escuchando" and self.fin is not None and not self.escuchando:
                e = "error"  # dibujado, pero AutoCAD no quedó escuchando
            elif p == self.paso and self.fin is None:
                e = "en_curso"
            else:
                e = "hecho"
            out.append({"id": p, "estado": e})
        out += [{"id": p, "estado": "omitido" if fallo or self.fin is not None else "pendiente"} for p in quedan]
        return out

    def vista(self) -> dict[str, Any]:
        return {"paso": self.paso, "paso_txt": self.paso_txt, "escuchando": self.escuchando,
                "paso_fallido": self.paso_fallido, "en_curso": self.fin is None, "pasos": self.pasos()}


class UnClic:
    """El apretón de manos del modo un clic. Todo lo que toca AutoCAD se inyecta (las pruebas nunca abren AutoCAD
    ni escriben en él): `escritor` (escribir un texto + Enter, teclas.escribir), `sondeo` (mirar la ventana sin
    tocarla, teclas.sondear), `autocad_desde` (desde cuándo corre la app, por `ps`), `reloj` y `dormir`."""

    def __init__(self, pu: "Puente", *, escritor: Callable[[str], T.Resultado] | None = None,
                 sondeo: Callable[[], T.Sondeo] | None = None, autocad_desde: Callable[[], float | None] | None = None,
                 lsp: Path = LSP, tiempos: Tiempos | None = None, reloj: Callable[[], float] = time.monotonic,
                 dormir: Callable[[float], None] = time.sleep, en_hilo: bool = True,
                 escuchar_permitido: bool = True) -> None:
        import abrir as AB

        self.pu = pu
        self.escritor = escritor or T.escribir
        self.sondeo = sondeo or T.sondear
        self.autocad_desde = autocad_desde or AB.autocad_desde
        self.texto_carga = texto_carga(lsp)
        self.t = tiempos or Tiempos()
        self.reloj, self.dormir, self.en_hilo = reloj, dormir, en_hilo
        # False en dibuja y suelta (--teclas): NBESCUCHA no se escribe nunca, ni lo pide un pedido
        self.escuchar_permitido = escuchar_permitido
        self._cerrojo = threading.Lock()
        self.actual: Saludo | None = None
        self.por_id: dict[str, Saludo] = {}
        self._ultima_falla = -math.inf

    # ---- de afuera

    def activo(self) -> bool:
        with self._cerrojo:
            return self.actual is not None and self.actual.fin is None

    def de(self, id_: str) -> Saludo | None:
        with self._cerrojo:
            return self.por_id.get(id_)

    def no_escuchar(self) -> bool:
        """«Soltar AutoCAD» durante un apretón de manos: si todavía no escribió NBESCUCHA, ya no lo escribe."""
        with self._cerrojo:
            s = self.actual
            if s is None or s.fin is not None or not s.escuchar:
                return False
            s.escuchar = False
        self.pu.anotar("un clic: soltar AutoCAD · no escribo NBESCUCHA")
        return True

    def iniciar(self, id_: str, *, estado: str, escuchar: bool, archivo: Path | None = None) -> Saludo:
        """Empieza un apretón de manos para el pedido `id_`; si ya hay uno en curso, el pedido se suma a él (no se
        vuelve a escribir nada). Si el último falló hace menos de `entre_fallas_s`, no escribe: queda en error."""
        escuchar = escuchar and self.escuchar_permitido
        with self._cerrojo:
            s = self.actual
            if s is not None and s.fin is None:
                s.id = id_
                s.ids.add(id_)
                self.por_id[id_] = s
                return s
            s = Saludo(id=id_, estado_inicial=estado, escuchar=escuchar, archivo=archivo, ids={id_})
            s.paso, s.paso_txt = ("abriendo", PASOS_TXT["abriendo"]) if archivo is not None else \
                ("cargando", PASOS_TXT["cargando"])
            s.recorrido = [s.paso]
            self.actual = s
            self.por_id[id_] = s
            if len(self.por_id) > 200:
                for k in list(self.por_id)[:50]:
                    del self.por_id[k]
            reciente = self.reloj() - self._ultima_falla < self.t.entre_fallas_s
        self.pu.anotar(f"un clic: {s.paso} · pedido {id_}")
        if reciente:
            self._fallar(s, s.paso, "El intento anterior falló hace un momento y el puente no vuelve a escribir en "
                                    "AutoCAD tan seguido. Revise AutoCAD y vuelva a hacer clic en unos segundos.")
            self._cerrar(s)
            return s
        if self.en_hilo:
            threading.Thread(target=self.correr, args=(s,), name="nextbrick-un-clic", daemon=True).start()
        else:
            self.correr(s)
        return s

    # ---- el apretón de manos

    def correr(self, s: Saludo) -> None:
        try:
            self._correr(s)
        except _Falla as f:
            self._fallar(s, f.paso, f.mensaje)
        except Exception as e:  # noqa: BLE001 - el puente no se cae por un apretón de manos
            self._fallar(s, s.paso, f"Falló el puente ({type(e).__name__}: {e}). Revise la Terminal del puente.")
        finally:
            self._cerrar(s)

    def _correr(self, s: Saludo) -> None:
        t = self.t
        if s.archivo is not None:
            self._poner(s, "abriendo")
            self._esperar_ventana(s)
        corto = self._corto(s)
        if corto:
            # NextBrick 1.x al día ya está cargado en el dibujo que AutoCAD muestra: NBRUN basta (y no se recarga
            # nada). Si NBRUN no toma el pedido (otro dibujo al frente, o se perdió el AutoLISP), se carga una vez.
            with self._cerrojo:  # no hay que cargar: «cargando» era solo lo que se veía al empezar
                s.recorrido = [p for p in s.recorrido if p != "cargando"]
            self._poner(s, "dibujando")
            self._teclear(s, CORRER, "dibujando", fatal=True)
            if not self._esperar(lambda: self._tomado(s), t.toma_s):
                self.pu.anotar(f"un clic: NBRUN no tomó el pedido en {t.toma_s:g} s en {corto}: cargo NextBrick")
                with self._cerrojo:
                    s.recorrido = [p for p in s.recorrido if p != "dibujando"]
                self._poner(s, "cargando")
                self._cargar(s)
        elif not self._anunciado_en(s):
            self._poner(s, "cargando")
            self._cargar(s)
        else:
            self.pu.anotar(f"un clic: NextBrick se cargó solo en {s.archivo.name if s.archivo else 'AutoCAD'} "
                           "(Cargar al inicio): no hace falta escribir la carga")
        if self._esperar(lambda: self._tomado(s), t.toma_s):
            self._poner(s, "dibujando")
            self._esperar_dibujo(s)
        if s.escuchar and self.escuchar_permitido:
            dibujado = self._final(s)
            self._poner(s, "escuchando", PASOS_TXT["escuchando"] if dibujado else
                        "NextBrick está cargado · dejando AutoCAD escuchando a la app…")
            if self.pu.escuchando():
                s.escuchando = True
            elif self._teclear(s, ESCUCHAR, "escuchando", fatal=not dibujado):
                s.escuchando = self._esperar(self.pu.escuchando, t.escucha_s)
                if not s.escuchando and not dibujado:
                    raise _Falla("escuchando", "AutoCAD no confirmó que quedó escuchando (NBESCUCHA) en "
                                               f"{t.escucha_s:g} s. {A_MANO['escuchando']}")
        if not self._final(s):
            self._poner(s, "dibujando")
            self._esperar_dibujo(s)
        self._terminar(s)

    def _corto(self, s: Saludo) -> str | None:
        """El dibujo en que basta escribir NBRUN, o None: NextBrick cargado en esta sesión de AutoCAD, en la versión del
        archivo, y ese dibujo es el que muestra la ventana de AutoCAD (cada dibujo tiene su propio AutoLISP)."""
        if s.archivo is not None or s.estado_inicial != "cargado":
            return None
        li = self.pu.lisp()
        dibujo = str(li.get("dibujo") or "")
        if not dibujo or li.get("desactualizado") or not li.get("version") or li.get("version") != li.get(
                "version_archivo"):
            return None
        so = self.sondeo()
        visto = f"{so.codigo or '-'} {so.subrol or '-'} «{so.titulo}»" + (f" + {len(so.ventanas)} ventana(s)"
                                                                         if so.ventanas else "")
        if so.corre and so.lista and so.muestra(dibujo):
            self.pu.anotar(f"un clic: NextBrick {li['version']} ya está cargado en {dibujo} ({visto}): escribo NBRUN")
            return dibujo
        self.pu.anotar(f"un clic: no veo {dibujo} en la ventana de AutoCAD ({visto}): cargo NextBrick")
        return None

    def _cargar(self, s: Saludo) -> None:
        from puente import escribir_atomico, hora_cdate

        if self.autocad_desde() is None:  # sin AutoCAD no se deja la nota ni se escribe
            raise _Falla("cargando", f"AutoCAD no está abierto: no escribí nada. {A_MANO['cargando']}")
        s.id_saludo = s.id
        escribir_atomico(self.pu.ruta("un-clic.txt"),
                         f"{hora_cdate()}\n{s.id}\ncargando\n{1 if s.escuchar else 0}\n")
        self._teclear(s, self.texto_carga, "cargando", fatal=True)
        if not self._esperar(lambda: self._acuse_carga(s), self.t.carga_s):
            # un-clic.txt se queda: si había un aviso de seguridad y el usuario elige «Cargar» antes de 90 s,
            # nextbrick.lsp igual atiende el pedido (y la página lo verá dibujado)
            raise _Falla("cargando",
                         f"AutoCAD no confirmó que cargó NextBrick en {self.t.carga_s:g} s. Si apareció un aviso de "
                         "seguridad, elija «Cargar» (la lámina se dibuja igual"
                         + ("; después escriba NBESCUCHA" if s.escuchar else "") + "); para que "
                         "no vuelva a aparecer, agregue la carpeta de nextbrick.lsp a las ubicaciones de confianza "
                         "(LEEME, «Un clic»). Si no apareció nada: " + A_MANO["cargando"])

    def _teclear(self, s: Saludo, texto: str, paso: str, *, fatal: bool) -> bool:
        """Escribe `texto` + Enter en AutoCAD (una sola vez: nunca se reintenta). Con AutoCAD cerrado, no escribe."""
        if texto == ESCUCHAR and not self.escuchar_permitido:  # dibuja y suelta: nunca deja AutoCAD escuchando
            raise _Falla(paso, "Este puente está en modo dibuja y suelta: no deja AutoCAD escuchando.")
        if self.autocad_desde() is None:
            msg = f"AutoCAD no está abierto: no escribí nada. {A_MANO[paso]}"
            if fatal:
                raise _Falla(paso, msg)
            s.paso_txt = msg
            return False
        s.escritos.append(texto)
        r = self.escritor(texto)
        if r.ok:
            self.pu.anotar(f"un clic: escribí en AutoCAD  {texto}  ({r.detalle})")
            return True
        self.pu.anotar(f"un clic: no escribí  {texto}: {r.mensaje()}")
        if fatal:
            raise _Falla(paso, f"{r.mensaje()} {A_MANO[paso]}")
        return False

    def _esperar_ventana(self, s: Saludo) -> None:
        """AutoCAD corre y la ventana del dibujo está lista (sin diálogos), dos veces seguidas; o nextbrick.lsp ya se
        anunció en ese dibujo. Solo mira (sondeo): no trae AutoCAD al frente ni escribe."""
        t = self.t
        t0 = self.reloj()
        nombre = s.archivo.stem.lower() if s.archivo else ""
        seguidas, visto = 0, None
        while True:
            if self._anunciado_en(s):
                return
            if self.autocad_desde() is not None:
                so = self.sondeo()
                desc = f"{so.codigo or '-'} {so.subrol or '-'} «{so.titulo}»" + ("" if so.frente else " (atrás)")
                if desc != visto:
                    self.pu.anotar(f"un clic: AutoCAD → {desc}")
                    visto = desc
                if so.codigo == "PERMISO":
                    raise _Falla("abriendo", T.MENSAJES["PERMISO"])
                con_titulo = so.muestra(nombre)  # en la ventana del foco o en otra (el foco puede ser una paleta)
                sin_titulo = so.subrol == "AXStandardWindow" and self.reloj() - t0 >= t.sin_titulo_s
                seguidas = seguidas + 1 if so.corre and so.lista and (con_titulo or sin_titulo) else 0
                if seguidas >= 2:
                    self._esperar(lambda: self._anunciado_en(s), t.anuncio_s)  # ¿Cargar al inicio?
                    return
            if self.reloj() - t0 > t.abrir_s:
                raise _Falla("abriendo", f"AutoCAD no terminó de abrir la lámina en {t.abrir_s:g} s"
                                         + (f" (lo último que vi: {visto})" if visto else "") + ". " + A_MANO["abriendo"])
            self.dormir(t.intervalo)

    def _esperar_dibujo(self, s: Saludo) -> None:
        if not self._esperar(lambda: self._final(s), self.t.dibujo_s):
            raise _Falla("dibujando", f"AutoCAD no terminó de dibujar en {self.t.dibujo_s:g} s: mire la línea de "
                                      "comandos de AutoCAD y la Terminal del puente. " + A_MANO["dibujando"])

    # ---- acuses

    def _pedido(self, s: Saludo) -> dict[str, Any]:
        with self.pu.cerrojo:
            return dict(self.pu.pedidos_app.get(s.id) or {})

    def _tomado(self, s: Saludo) -> bool:
        p = self._pedido(s)
        return bool(p.get("en_curso")) or p.get("estado") in FINALES

    def _final(self, s: Saludo) -> bool:
        return self._pedido(s).get("estado") in FINALES

    def _acuse_carga(self, s: Saludo) -> bool:
        return bool(s.id_saludo) and self.pu.lisp().get("saludo") == s.id_saludo

    def _anunciado_en(self, s: Saludo) -> bool:
        """nextbrick.lsp se cargó solo en el DXF que abrió el puente, después de empezar este apretón de manos."""
        if s.archivo is None:
            return False
        li = self.pu.lisp()
        return (li.get("carga") or 0) >= s.inicio - 1 and str(li.get("dibujo") or "").lower() == s.archivo.name.lower()

    def _esperar(self, cond: Callable[[], bool], segundos: float) -> bool:
        t0 = self.reloj()
        while True:
            if cond():
                return True
            if self.reloj() - t0 >= segundos:
                return cond()
            self.dormir(self.t.intervalo)

    # ---- estado

    def _poner(self, s: Saludo, paso: str, txt: str | None = None) -> None:
        with self._cerrojo:
            if s.paso != paso:
                self.pu.anotar(f"un clic: {paso} · pedido {s.id}")
            s.paso, s.paso_txt = paso, txt or PASOS_TXT[paso]
            if paso in ORDEN and paso not in s.recorrido:
                s.recorrido.append(paso)

    def _fallar(self, s: Saludo, paso: str, mensaje: str) -> None:
        with self._cerrojo:
            s.paso, s.paso_fallido, s.error = "error", paso, mensaje
            s.paso_txt = f"No se pudo ({PASOS_TXT.get(paso, paso).rstrip('…').lower()}): {mensaje}"
            self._ultima_falla = self.reloj()
        self.pu.anotar(self.pu._c(f"un clic: falló al {paso}: {mensaje}", "rojo"))

    def _terminar(self, s: Saludo) -> None:
        p = self._pedido(s)
        with self._cerrojo:
            if p.get("estado") == "dibujado":
                s.paso = "dibujado"
                if s.escuchando:
                    s.paso_txt = PASOS_TXT["dibujado"]
                elif s.escuchar:
                    s.paso_txt = ("Ya está dibujado, pero AutoCAD no quedó escuchando: escriba NBESCUCHA en AutoCAD "
                                  "para que el próximo pedido se dibuje solo.")
                else:
                    s.paso_txt = PASOS_TXT["libre"]
            else:
                s.paso, s.paso_fallido = "error", "dibujando"
                s.error = p.get("error") or "AutoCAD no lo dibujó."
                s.paso_txt = f"AutoCAD no lo dibujó: {s.error}" + (" · AutoCAD quedó escuchando" if s.escuchando else "")
        self.pu.anotar(f"un clic: {s.paso_txt}")

    def _cerrar(self, s: Saludo) -> None:
        with self._cerrojo:
            s.fin = self.reloj()
