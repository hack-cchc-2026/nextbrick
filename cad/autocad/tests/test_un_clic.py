"""El modo un clic sin AutoCAD: el apretón de manos (abriendo → cargando → dibujando → escuchando → dibujado) con un
AutoCAD falso que reacciona a lo que se escribe como lo haría nextbrick.lsp (lisp.txt con el saludo, el pedido
atendido, escucha.txt), un reloj falso (los tiempos máximos pasan sin esperar) y un escritor que solo anota.

Se prueba: el texto exacto que se escribe (y que nada del pedido se escribe nunca), que sin acuse no se reintenta,
que sin AutoCAD al frente o con un diálogo no se escribe más, los tiempos máximos de cada paso, que el modo manual
no escribe nunca, y cómo se escribe la ruta de nextbrick.lsp (espacios, tildes, comillas).

Nunca se corre osascript ni se abre AutoCAD (conftest.py lo impide). Carpeta propia; el servidor en un puerto libre.
"""

from __future__ import annotations

import subprocess
import threading
import time
from pathlib import Path

import pytest
from nextbrick_cad.datos import cargar_datos

import puente as P
import servidor_local as SL
import teclas as T
import un_clic as U
from lector_lisp import leer

VIT = "baumax-pequeno-condominio-3p"
DATOS = cargar_datos()
OK = T.Resultado(True, "OK", "AXStandardWindow:Dibujo1.dwg")


class Reloj:
    """Un reloj que avanza solo cuando el apretón de manos duerme; en cada paso, el AutoCAD falso puede hacer algo."""

    def __init__(self) -> None:
        self.t = 1000.0
        self.al_dormir: list = []

    def ahora(self) -> float:
        return self.t

    def dormir(self, dt: float) -> None:
        self.t += dt
        for f in self.al_dormir:
            f(self.t)


class AutoCADFalso:
    """Lo que haría AutoCAD con nextbrick.lsp, a nivel de archivos. `carga`: si al escribir (load …) se carga (un
    aviso de seguridad lo impide); `escucha`: si NBESCUCHA arranca; `abierto`: si la app corre; `al_inicio`: si al
    abrir un dibujo nextbrick.lsp se carga solo (Cargar al inicio); `abre_tras_s` y `ventana_tras_s`: cuánto tarda
    en aparecer el proceso y en estar lista la ventana del dibujo."""

    def __init__(self, pu: P.Puente, reloj: Reloj, *, carga=True, escucha=True, abierto=True, al_inicio=False,
                 resultado: T.Resultado = OK, abre_tras_s=2.0, ventana_tras_s=5.0, dibujo="Dibujo1.dwg") -> None:
        self.pu, self.reloj = pu, reloj
        self.carga, self.escucha, self.al_inicio, self.resultado = carga, escucha, al_inicio, resultado
        self.abre_tras_s, self.ventana_tras_s = abre_tras_s, ventana_tras_s
        self.desde: float | None = time.time() - 60 if abierto else None
        self.dibujo = dibujo
        self.escritos: list[str] = []
        self.cuando: list[float] = []  # la hora (falsa) de cada escritura
        self.abiertos: list[Path] = []
        self.t_abrir: float | None = None
        self.ventana_lista_en: float | None = None
        self.sondeos = 0
        self.cargado = False
        self.toma = True  # NBRUN toma el pedido (False: NBRUN en un dibujo sin NextBrick, «comando desconocido»)
        reloj.al_dormir.append(self._paso)

    # ---- lo que se inyecta

    def autocad_desde(self) -> float | None:
        return self.desde

    def escritor(self, texto: str) -> T.Resultado:
        self.escritos.append(texto)
        self.cuando.append(self.reloj.t)
        if not self.resultado.ok:
            return self.resultado
        if texto.startswith("(load ") and self.carga:
            self.cargar()
        elif texto == "NBRUN" and self.cargado and self.toma:
            self.nbrun()
        elif texto == "NBESCUCHA" and self.cargado and self.escucha:
            self.pu.ruta("escucha.txt").write_text(P.hora_cdate() + " " + self.dibujo)
        return self.resultado

    def sondeo(self) -> T.Sondeo:
        self.sondeos += 1
        if self.desde is None:
            return T.Sondeo(corre=False, codigo="NO_CORRE")
        # ya abierto (no lo abrió el puente): su ventana está lista; si lo abrió el puente, cuando corresponda
        lista = self.t_abrir is None or (self.ventana_lista_en is not None and self.reloj.t >= self.ventana_lista_en)
        if not lista:
            return T.Sondeo(True, True, False, codigo="SIN_VENTANA")
        return T.Sondeo(True, True, True, "AXStandardWindow", self.dibujo, "OK")

    def abrir(self, ruta: Path) -> str | None:
        self.abiertos.append(ruta)
        self.t_abrir = self.reloj.t
        self.dibujo = ruta.name
        return None

    # ---- lo que pasa solo

    def _paso(self, t: float) -> None:
        if self.t_abrir is None:
            return
        if self.desde is None and t - self.t_abrir >= self.abre_tras_s:
            self.desde = time.time()
        if self.ventana_lista_en is None and self.desde is not None and t - self.t_abrir >= self.ventana_tras_s:
            self.ventana_lista_en = t
            if self.al_inicio:  # Cargar al inicio: nextbrick.lsp se anuncia en el dibujo y atiende abrir.txt
                self.cargar(saludo=False)

    def cargar(self, saludo: bool = True) -> None:
        """nextbrick.lsp se carga: lisp.txt con el saludo (si un-clic.txt es fresco) y atiende el pedido."""
        self.cargado = True
        uc = self.pu.ruta("un-clic.txt")
        lineas = uc.read_text().split() if uc.exists() else []
        sid = lineas[1] if saludo and len(lineas) >= 3 and lineas[2] == "cargando" else ""
        if sid:
            uc.unlink()
        self.pu.ruta("lisp.txt").write_text(f"nextbrick.lsp 1.3 cargado en {self.dibujo} 1\nversion={P.version_en_disco()}"
                                            f"\ndibujo={self.dibujo}\nhora=1\nsaludo={sid}\n")
        nota = self.pu.ruta("abrir.txt")
        if sid or (nota.exists() and nota.read_text().split()[2] == self.dibujo):
            nota.unlink(missing_ok=True)
            self.nbrun()

    def nbrun(self) -> None:
        """NBRUN: toma pendiente.lsp, pide al puente y deja el «hecho»."""
        ruta = self.pu.ruta("pendiente.lsp")
        if not ruta.exists():
            return
        accion, pid, *args = leer(ruta.read_text(encoding="utf-8"))[0]
        ruta.unlink()
        req = {"accion": accion, "pendiente": pid, "version_lisp": P.version_en_disco(), "dibujo": self.dibujo}
        if accion == "dibujar":
            req.update(vit=args[0], lote=args[1], regimen=args[2])
        else:  # verificar / mover sin casa: el puente contesta con un error, igual queda «hecho»
            req.update(vit=VIT, lote="el-quisco-01", regimen="general")
            req["accion"] = "dibujar"
        import json

        n = len(list(self.pu.carpeta.glob("hecho-*"))) + len(self.escritos) + int(self.reloj.t)
        (self.pu.carpeta / f"req-f{n}.json").write_text(json.dumps(req))
        self.pu.una_vuelta()
        (self.pu.carpeta / f"hecho-f{n}.txt").write_text("ok 160 0 0 0")
        self.pu.una_vuelta()


TIEMPOS = U.Tiempos(abrir_s=60, sin_titulo_s=25, anuncio_s=2, carga_s=20, toma_s=4, dibujo_s=30, escucha_s=10,
                    entre_fallas_s=10, intervalo=0.25)


@pytest.fixture
def armar(tmp_path):
    hechos: list = []

    def _armar(*, un_clic=True, teclas=False, en_hilo=False, tiempos=TIEMPOS, **kw):
        registro: list[str] = []
        pu = P.Puente(tmp_path / f"ipc{len(hechos)}", DATOS, registro=registro.append, colores=False)
        pu.preparar()
        reloj = Reloj()
        ac = AutoCADFalso(pu, reloj, **kw)
        extra = {}
        if un_clic or teclas:
            extra = dict(escritor=ac.escritor, sondeo=ac.sondeo, tiempos=tiempos, reloj=reloj.ahora,
                         dormir=reloj.dormir, en_hilo=en_hilo)
        s = SL.Servidor(pu, 0, un_clic=un_clic, teclas=teclas, abridor=ac.abrir, autocad_desde=ac.autocad_desde,
                        **extra)
        s.ac, s.reloj, s.registro = ac, reloj, registro
        hechos.append(s)
        return s

    yield _armar
    for s in hechos:
        s.server_close()


def pasos(s) -> list[str]:
    """Los pasos por los que pasó el apretón de manos, según el registro del puente."""
    return [ln.split("un clic: ", 1)[1].split(" ·")[0] for ln in s.registro
            if "un clic: " in ln and " · pedido " in ln]


def sin_nextbrick(s) -> None:
    """AutoCAD abierto, sin señales de nextbrick.lsp en esta sesión."""
    assert s.estado_autocad() == "abierto_sin_nextbrick"


# --------------------------------------------------------------------------- lo que se escribe


def test_sin_nextbrick_carga_dibuja_y_deja_escuchando(armar):
    s = armar()
    sin_nextbrick(s)
    r = s.pedir("dibujar", {"vit": VIT, "lote": "el-quisco-01"})
    assert r["instruccion"].startswith("Enviado a AutoCAD (un clic)") and r["modo"] == "un_clic"
    assert s.ac.escritos == [U.texto_carga(U.LSP), "NBESCUCHA"]  # exactamente esto, en este orden
    e = s.pendiente(r["pendiente_id"])
    assert (e["estado"], e["paso"], e["paso_txt"]) == ("dibujado", "dibujado",
                                                         "Ya está dibujado · AutoCAD quedó escuchando")
    assert pasos(s) == ["cargando", "dibujando", "escuchando"]
    assert not s.puente.ruta("un-clic.txt").exists()  # nextbrick.lsp la consumió
    est = s.estado()
    assert est["estado_autocad"] == "escuchando" and est["un_clic"]["paso"] == "dibujado"


def test_el_texto_de_carga_es_fijo(armar):
    s = armar()
    assert s.saludos.texto_carga == f'(load "{U.LSP}")'
    assert s.saludos.texto_carga.isascii() and str(U.LSP).endswith("cad/autocad/nextbrick.lsp")


def test_nada_del_pedido_se_escribe_en_autocad(armar):
    """Distintos pedidos (con posición, de otro lote, mover, verificar): siempre los mismos dos textos fijos."""
    vistos: list[str] = []
    pedidos = [("dibujar", {"vit": VIT, "lote": "lo-barnechea-02", "regimen": "art_6_2_9",
                            "posicion": {"x": 7.25, "y": 9.5, "rotacion_grados": 90}}),
               ("dibujar", {"vit": "baumax-edificio-5p", "lote": "puerto-varas-02"}),
               ("mover", {"direccion": "izquierda", "metros": 3}),
               ("verificar", {})]
    for accion, cuerpo in pedidos:
        s = armar()
        r = s.pedir(accion, cuerpo)
        vistos += s.ac.escritos
        for t in s.ac.escritos:
            for dato in (r["pendiente_id"], VIT, "lo-barnechea-02", "puerto-varas-02", "art_6_2_9", "7.25", "izquierda"):
                assert dato not in t
    assert set(vistos) == {U.texto_carga(U.LSP), "NBESCUCHA"}


def test_cargado_igual_vuelve_a_cargar(armar):
    """Con NextBrick ya cargado también se escribe la carga: así queda la versión del disco y en el dibujo que está
    al frente (cada dibujo de AutoCAD tiene su propio AutoLISP)."""
    s = armar()
    s.puente.ruta("lisp.txt").write_text("nextbrick.lsp 1.1 cargado en Otro.dwg 1\n")
    assert s.estado_autocad() == "cargado" and s.estado()["desactualizado"] is True
    s.pedir("dibujar", {"vit": VIT, "lote": "el-quisco-01"})
    assert s.ac.escritos == [U.texto_carga(U.LSP), "NBESCUCHA"]
    est = s.estado()
    assert est["desactualizado"] is False and est["version_lisp"] == P.version_en_disco()


def test_escuchando_no_escribe_nada(armar):
    s = armar()
    s.puente.ruta("escucha.txt").write_text("escuchando")
    r = s.pedir("dibujar", {"vit": VIT, "lote": "el-quisco-01"})
    assert s.ac.escritos == [] and r["instruccion"] == SL.INSTRUCCION_ESCUCHANDO
    assert s.pendiente(r["pendiente_id"])["paso"] == "esperando"


def test_escuchar_falso_no_escribe_nbescucha(armar):
    s = armar()
    r = s.pedir("dibujar", {"vit": VIT, "lote": "el-quisco-01", "escuchar": False})
    assert s.ac.escritos == [U.texto_carga(U.LSP)]
    assert s.pendiente(r["pendiente_id"])["paso_txt"] == "Ya está dibujado · AutoCAD quedó libre"
    with pytest.raises(SL.ErrorHttp):
        s.pedir("dibujar", {"vit": VIT, "lote": "el-quisco-01", "escuchar": "sí"})


def test_teclas_sin_un_clic_no_deja_escuchando(armar):
    s = armar(un_clic=False)
    ac = s.ac
    s2 = SL.Servidor(s.puente, 0, teclas=True, autocad_desde=ac.autocad_desde, escritor=ac.escritor,
                     sondeo=ac.sondeo, tiempos=TIEMPOS, reloj=s.reloj.ahora, dormir=s.reloj.dormir, en_hilo=False)
    try:
        r = s2.pedir("dibujar", {"vit": VIT, "lote": "el-quisco-01"})
        assert r["modo"] == "teclas" and ac.escritos == [U.texto_carga(U.LSP)]
    finally:
        s2.server_close()


# --------------------------------------------------------------------------- AutoCAD cerrado: abrir y esperar


def test_cerrado_abre_espera_la_ventana_y_carga(armar):
    s = armar(abierto=False)
    assert s.estado_autocad() == "cerrado"
    r = s.pedir("dibujar", {"vit": VIT, "lote": "el-quisco-01"})  # /dibujar con AutoCAD cerrado: como el enlace
    assert r["accion"] == "abierto" and r["un_clic"] is True and len(s.ac.abiertos) == 1
    assert s.ac.escritos == [U.texto_carga(U.LSP), "NBESCUCHA"]
    assert s.ac.cuando[0] >= s.ac.ventana_lista_en  # no escribió antes de que la ventana estuviera lista
    assert pasos(s) == ["abriendo", "cargando", "dibujando", "escuchando"]
    e = s.pendiente(r["pendiente_id"])
    assert e["paso"] == "dibujado" and "quedó escuchando" in e["paso_txt"]


def test_cargar_al_inicio_solo_escribe_nbescucha(armar):
    """Si nextbrick.lsp está en «Cargar al inicio», se anuncia en el dibujo que abrió el puente: no se escribe la
    carga, solo NBESCUCHA."""
    s = armar(abierto=False, al_inicio=True)
    r = s.abrir({"vit": VIT, "lote": "el-quisco-01"})
    assert s.ac.escritos == ["NBESCUCHA"]
    assert s.pendiente(r["pendiente_id"])["paso"] == "dibujado"
    assert any("Cargar al inicio" in ln for ln in s.registro)


def test_la_ventana_no_llega_no_escribe(armar):
    s = armar(abierto=False, ventana_tras_s=1e9)
    r = s.abrir({"vit": VIT, "lote": "el-quisco-01"})
    e = s.pendiente(r["pendiente_id"])
    assert s.ac.escritos == [] and e["paso"] == "error" and "abriendo autocad" in e["paso_txt"].lower()
    assert "SIN_VENTANA" in e["paso_txt"] and "APPLOAD" in e["paso_txt"]
    assert s.reloj.t - s.ac.t_abrir >= TIEMPOS.abrir_s


def test_abrir_con_dialogo_no_escribe(armar):
    s = armar(abierto=False)
    s.ac.sondeo = lambda: T.Sondeo(True, True, False, "AXDialog", "Aviso", "DIALOGO")  # type: ignore[method-assign]
    s.saludos.sondeo = s.ac.sondeo
    r = s.abrir({"vit": VIT, "lote": "el-quisco-01"})
    e = s.pendiente(r["pendiente_id"])
    assert s.ac.escritos == [] and e["paso"] == "error" and "DIALOGO" in e["paso_txt"]


# --------------------------------------------------------------------------- fallas: una vez, y dice qué hacer


def test_sin_acuse_de_carga_no_reintenta(armar):
    """Un aviso de seguridad (SECURELOAD) frena la carga: una sola escritura, error en «cargando» con lo que hay que
    hacer a mano. Si después alguien elige «Cargar», el pedido se dibuja igual (un-clic.txt queda)."""
    s = armar(carga=False)
    r = s.pedir("dibujar", {"vit": VIT, "lote": "el-quisco-01"})
    e = s.pendiente(r["pendiente_id"])
    assert s.ac.escritos == [U.texto_carga(U.LSP)]
    assert (e["estado"], e["paso"]) == ("pendiente", "error")
    assert "aviso de seguridad" in e["paso_txt"] and "«Cargar»" in e["paso_txt"] and "APPLOAD" in e["paso_txt"]
    assert s.saludos.de(r["pendiente_id"]).paso_fallido == "cargando"
    assert s.puente.ruta("un-clic.txt").exists()
    s.ac.cargar()  # tarde: la persona eligió «Cargar» en el aviso
    e = s.pendiente(r["pendiente_id"])
    assert (e["estado"], e["paso"], e["paso_txt"]) == ("dibujado", "dibujado", "Ya está dibujado")
    assert s.ac.escritos == [U.texto_carga(U.LSP)]  # nada más


@pytest.mark.parametrize("codigo", ["NO_FRENTE", "DIALOGO", "SIN_VENTANA", "PERMISO"])
def test_sin_autocad_al_frente_o_con_dialogo_no_sigue(armar, codigo):
    s = armar(resultado=T.Resultado(False, codigo, "detalle"))
    r = s.pedir("dibujar", {"vit": VIT, "lote": "el-quisco-01"})
    e = s.pendiente(r["pendiente_id"])
    assert len(s.ac.escritos) == 1 and e["paso"] == "error"  # un intento (que no escribió): nunca otro
    assert T.MENSAJES[codigo] in e["paso_txt"] and "APPLOAD" in e["paso_txt"]


def test_sin_acuse_de_escucha_queda_dibujado_con_aviso(armar):
    s = armar(escucha=False)
    r = s.pedir("dibujar", {"vit": VIT, "lote": "el-quisco-01"})
    e = s.pendiente(r["pendiente_id"])
    assert s.ac.escritos == [U.texto_carga(U.LSP), "NBESCUCHA"]
    assert e["paso"] == "dibujado" and e["paso_txt"].startswith("Ya está dibujado, pero AutoCAD no quedó escuchando")


def test_autocad_cerrado_no_escribe(armar):
    s = armar(abierto=False)
    sal = s.saludos.iniciar("x1", estado="abierto_sin_nextbrick", escuchar=True)
    assert s.ac.escritos == [] and sal.paso == "error" and "AutoCAD no está abierto: no escribí nada" in sal.paso_txt


def test_tras_una_falla_no_escribe_enseguida(armar):
    s = armar(carga=False)
    s.pedir("dibujar", {"vit": VIT, "lote": "el-quisco-01"})
    r = s.pedir("dibujar", {"vit": VIT, "lote": "el-quisco-02"})
    assert len(s.ac.escritos) == 1 and r["paso"] == "error" and "hace un momento" in r["instruccion"]
    s.reloj.t += TIEMPOS.entre_fallas_s + 1  # un clic más tarde sí vuelve a intentar (lo pidió una persona)
    s.pedir("dibujar", {"vit": VIT, "lote": "el-quisco-03"})
    assert len(s.ac.escritos) == 2


def test_un_pedido_durante_el_apreton_de_manos_se_suma(armar):
    """Mientras el puente espera que AutoCAD cargue, otro pedido no vuelve a escribir: se suma (y AutoCAD dibuja el
    último, como siempre)."""
    s = armar(en_hilo=True, tiempos=U.Tiempos(carga_s=5, toma_s=2, dibujo_s=5, escucha_s=2, intervalo=0.01))
    s.saludos.reloj, s.saludos.dormir = time.monotonic, time.sleep
    listo = threading.Event()
    s.ac.carga = False
    r1 = s.pedir("dibujar", {"vit": VIT, "lote": "el-quisco-01"})
    t0 = time.time()
    while not s.ac.escritos and time.time() - t0 < 3:
        time.sleep(0.01)
    r2 = s.pedir("dibujar", {"vit": VIT, "lote": "el-quisco-02"})
    assert r2["paso"] == "cargando" and s.saludos.de(r1["pendiente_id"]) is s.saludos.de(r2["pendiente_id"])
    threading.Timer(0.1, lambda: (s.ac.cargar(), listo.set())).start()
    listo.wait(3)
    t0 = time.time()
    while s.pendiente(r2["pendiente_id"])["paso"] != "dibujado" and time.time() - t0 < 5:
        time.sleep(0.02)
    assert s.ac.escritos == [U.texto_carga(U.LSP), "NBESCUCHA"]
    assert s.pendiente(r2["pendiente_id"])["estado"] == "dibujado"
    assert s.pendiente(r1["pendiente_id"])["estado"] == "error"  # lo reemplazó el más nuevo


def test_pedidos_iguales_no_escriben_dos_veces(armar):
    """La app reenvía el mismo pedido: un solo id y una sola escritura (el apretón de manos falló y el reenvío llega
    antes de `entre_fallas_s`)."""
    s = armar(carga=False)
    ids = {s.pedir("dibujar", {"vit": VIT, "lote": "el-quisco-01"})["pendiente_id"] for _ in range(3)}
    assert len(ids) == 1 and s.ac.escritos == [U.texto_carga(U.LSP)]


# --------------------------------------------------------------------------- el modo manual no escribe nunca


def test_manual_nunca_escribe_y_dice_lo_que_corresponde(armar, monkeypatch):
    for f in ("escribir", "sondear", "teclear"):
        monkeypatch.setattr(T, f, lambda *a, **k: pytest.fail("en modo manual no se escribe en AutoCAD"))
    s = armar(un_clic=False)
    assert s.saludos is None
    r = s.pedir("dibujar", {"vit": VIT, "lote": "el-quisco-01"})
    assert r["instruccion"].startswith("Falta cargar NextBrick en AutoCAD: escribe APPLOAD")
    s.puente.ruta("lisp.txt").write_text("nextbrick.lsp 1.3 cargado en Dibujo1.dwg 1\n")
    assert s.pedir("dibujar", {"vit": VIT, "lote": "el-quisco-02"})["instruccion"] == SL.INSTRUCCION_MANUAL
    s.ac.desde = None
    r = s.pedir("verificar", {})
    assert r["instruccion"].startswith("AutoCAD está cerrado") and "NBRUN" not in r["instruccion"]
    assert s.ac.escritos == []


# --------------------------------------------------------------------------- la ruta escrita y osascript


def test_texto_lisp_espacios_tildes_y_comillas():
    assert U.texto_carga(Path("/Users/x/Mi Carpeta/nextbrick.lsp")) == '(load "/Users/x/Mi Carpeta/nextbrick.lsp")'
    t = U.texto_carga(Path('/Users/x/Diseño año/a "b" \\c/nextbrick.lsp'))
    assert t == ('(load (strcat "/Users/x/Dise" (chr 241) "o a" (chr 241) "o/a \\"b\\" \\\\c/nextbrick.lsp"))')
    assert t.isascii()
    assert U.texto_lisp("ñ") == "(chr 241)" and U.texto_lisp("") == '""'
    for malo in ("a\nb", "a\tb", "a\x7fb"):
        with pytest.raises(ValueError):
            U.texto_lisp(malo)


class _Run:
    def __init__(self, rc=0, out="", err=""):
        self.args: list = []
        self.rc, self.out, self.err = rc, out, err

    def __call__(self, args, **kw):
        self.args.append(args)
        return subprocess.CompletedProcess(args, self.rc, self.out, self.err)


def test_escribir_pasa_el_texto_como_argumento(monkeypatch):
    run = _Run(out="OK:AXStandardWindow:Dibujo1.dwg")
    monkeypatch.setattr(T.subprocess, "run", run)
    r = T.escribir("NBESCUCHA")
    assert r.ok and r.detalle == "AXStandardWindow:Dibujo1.dwg"
    assert run.args == [["osascript", "-e", T.GUION, T.APP_ID, "escribir", "NBESCUCHA", "2"]]
    assert "keystroke texto" in T.GUION and "{" not in T.APP_ID  # el texto va como argumento, nunca en el guion


@pytest.mark.parametrize("out,codigo", [("NO_FRENTE", "NO_FRENTE"), ("DIALOGO:AXDialog:Aviso", "DIALOGO"),
                                        ("SIN_VENTANA", "SIN_VENTANA"), ("NO_CORRE", "NO_CORRE"), ("raro", "FALLO")])
def test_escribir_no_escribe_si_algo_no_calza(monkeypatch, out, codigo):
    monkeypatch.setattr(T.subprocess, "run", _Run(out=out))
    r = T.escribir("NBESCUCHA")
    assert not r.ok and r.codigo == codigo


def test_escribir_sin_permiso(monkeypatch):
    monkeypatch.setattr(T.subprocess, "run", _Run(rc=1, err="System Events got an error: not allowed (-1719)"))
    r = T.escribir("NBESCUCHA")
    assert (r.ok, r.codigo) == (False, "PERMISO") and "Accesibilidad" in r.mensaje()


def test_sondear_solo_mira(monkeypatch):
    run = _Run(out="FONDO:OK:AXStandardWindow:nextbrick-el-quisco-01.dxf")
    monkeypatch.setattr(T.subprocess, "run", run)
    so = T.sondear()
    assert (so.corre, so.frente, so.lista, so.subrol, so.titulo) == (True, False, True, "AXStandardWindow",
                                                                      "nextbrick-el-quisco-01.dxf")
    assert run.args[0][4:] == ["sondear", "", "0"]
    monkeypatch.setattr(T.subprocess, "run", _Run(out="DIALOGO:AXDialog:Aviso de seguridad"))
    assert (T.sondear().lista, T.sondear().codigo) == (False, "DIALOGO")


def test_el_guion_compila_solo_si_hay_osacompile():
    """Que el AppleScript sea válido (osacompile solo compila: no corre nada ni escribe)."""
    import shutil

    if not shutil.which("osacompile"):
        pytest.skip("sin osacompile")
    import tempfile

    with tempfile.TemporaryDirectory() as d:
        p = subprocess.Popen(["osacompile", "-o", f"{d}/g.scpt", "-e", T.GUION], stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE)
        _, err = p.communicate(timeout=30)
        assert p.returncode == 0, err.decode()


# --------------------------------------------------------------------------- versión


def test_version_vieja_se_avisa_una_vez_en_la_terminal(tmp_path):
    import json

    registro: list[str] = []
    pu = P.Puente(tmp_path / "ipc", DATOS, registro=registro.append, colores=False)
    pu.preparar()
    for i in range(2):
        (pu.carpeta / f"req-v{i}.json").write_text(json.dumps({"accion": "dibujar", "vit": VIT, "lote": "el-quisco-01",
                                                                "version_lisp": "1.1", "dibujo": "Casa.dwg"}))
        pu.una_vuelta()
    avisos = [ln for ln in registro if "desactualizado" in ln]
    assert len(avisos) == 1 and "vuelve a cargarlo con APPLOAD" in avisos[0] and "1.1" in avisos[0]
    li = pu.lisp()
    assert (li["version"], li["dibujo"], li["desactualizado"]) == ("1.1", "Casa.dwg", True)


def test_lisp_txt_viejo_se_avisa_en_la_terminal(tmp_path):
    """Un AutoCAD con nextbrick.lsp 1.1 cargado (lisp.txt de la versión vieja), sin pedidos: el estado lo nota y la
    Terminal del puente lo dice una vez."""
    registro: list[str] = []
    pu = P.Puente(tmp_path / "ipc", DATOS, registro=registro.append, colores=False)
    pu.preparar()
    pu.ruta("lisp.txt").write_text("nextbrick.lsp 1.1 cargado en Casa.dwg 46000.5\n")
    assert pu.lisp()["desactualizado"] is True and pu.lisp()["version"] == "1.1"
    assert len([ln for ln in registro if "desactualizado" in ln]) == 1


# --------------------------------------------------------------------------- dibuja y suelta: NBRUN si basta


def _cargado_al_dia(s, dibujo="Dibujo1.dwg") -> None:
    s.ac.cargar(saludo=False)
    s.ac.dibujo = dibujo
    assert s.estado_autocad() == "cargado" and s.estado()["desactualizado"] is False


def test_cargado_al_dia_escribe_solo_nbrun(armar):
    """NextBrick al día, cargado en el dibujo que muestra la ventana: solo NBRUN (y AutoCAD queda libre)."""
    s = armar()
    _cargado_al_dia(s)
    r = s.pedir("dibujar", {"vit": VIT, "lote": "el-quisco-01", "escuchar": False})
    e = s.pendiente(r["pendiente_id"])
    assert s.ac.escritos == ["NBRUN"]
    assert (e["estado"], e["paso"], e["paso_txt"]) == ("dibujado", "dibujado", "Ya está dibujado · AutoCAD quedó libre")
    assert any("ya está cargado en Dibujo1.dwg" in ln and "escribo NBRUN" in ln for ln in s.registro)


def test_otro_dibujo_al_frente_carga(armar):
    """La ventana muestra otro dibujo (ahí no hay AutoLISP de NextBrick): no se arriesga NBRUN, se carga."""
    s = armar()
    _cargado_al_dia(s, dibujo="Dibujo1.dwg")
    s.ac.dibujo = "Dibujo2.dwg"  # lo que muestra la ventana (sondeo) ahora
    s.pedir("dibujar", {"vit": VIT, "lote": "el-quisco-01", "escuchar": False})
    assert s.ac.escritos == [U.texto_carga(U.LSP)]


def test_nbrun_que_no_toma_el_pedido_carga_una_vez(armar):
    """NBRUN no tomó el pedido (p. ej. el AutoLISP se perdió): se carga NextBrick una vez y se dibuja."""
    s = armar()
    _cargado_al_dia(s)
    s.ac.toma = False
    r = s.pedir("dibujar", {"vit": VIT, "lote": "el-quisco-01", "escuchar": False})
    assert s.ac.escritos == ["NBRUN", U.texto_carga(U.LSP)]
    assert s.pendiente(r["pendiente_id"])["estado"] == "dibujado"


def test_la_ventana_del_dibujo_puede_no_ser_la_del_foco(armar):
    """En vivo el foco puede estar en una paleta sin título («AXUnknown:»): el dibujo se busca en todas las ventanas."""
    s = armar()
    _cargado_al_dia(s)
    s.saludos.sondeo = lambda: T.Sondeo(True, True, True, "AXUnknown", "", "OK",
                                        ventanas=("", "Autodesk AutoCAD 2027 - PRUEBA (NO COMERCIAL)    Dibujo1.dwg"))
    s.pedir("dibujar", {"vit": VIT, "lote": "el-quisco-01", "escuchar": False})
    assert s.ac.escritos == ["NBRUN"]


def test_soltar_durante_el_apreton_de_manos_no_escribe_nbescucha(armar):
    s = armar()
    s.saludos.en_hilo = True
    s.ac.carga = False  # se queda esperando el acuse de la carga
    s.saludos.reloj, s.saludos.dormir = time.monotonic, time.sleep
    s.saludos.t = U.Tiempos(carga_s=0.5, toma_s=0.2, dibujo_s=1, escucha_s=0.5, intervalo=0.01)
    r = s.pedir("dibujar", {"vit": VIT, "lote": "el-quisco-01"})
    assert s.soltar()["ok"] and s.saludos.de(r["pendiente_id"]).escuchar is False
    t0 = time.time()
    while s.saludos.activo() and time.time() - t0 < 3:
        time.sleep(0.02)
    assert "NBESCUCHA" not in s.ac.escritos and s.puente.ruta("soltar.txt").exists()


# --------------------------------------------------------------------------- dibuja y suelta: nunca NBESCUCHA


def _sin_escucha(s, r) -> None:
    """Ni se escribió NBESCUCHA, ni la app ve un paso «escuchando» (en la respuesta, en /pendiente, en /estado)."""
    assert U.ESCUCHAR not in s.ac.escritos, s.ac.escritos
    e = s.pendiente(r["pendiente_id"])
    for lista in (r.get("pasos") or [], e["pasos"], (s.estado()["un_clic"] or {}).get("pasos") or []):
        assert "escuchando" not in [x["id"] for x in lista], lista
    assert e["paso"] != "escuchando" and "escuchando" not in e["paso_txt"] and e["escuchando"] is False
    assert e["modo"] == "teclas" and "escuchando" not in pasos(s)


@pytest.mark.parametrize("escuchar", [None, True])
@pytest.mark.parametrize("ruta", ["dibujar", "abrir"])
@pytest.mark.parametrize("como", ["cargado", "abierto_sin_nextbrick", "cerrado"])
def test_dibuja_y_suelta_nunca_escribe_nbescucha(armar, ruta, como, escuchar):
    """--dibuja-y-suelta (= --teclas): ni /autocad/abrir ni /autocad/dibujar escriben NBESCUCHA, aunque la app pida
    escuchar: true, con AutoCAD cargado, abierto sin NextBrick o cerrado; y la lista de pasos no trae «escuchando»."""
    s = armar(un_clic=False, teclas=True, abierto=como != "cerrado")
    if como == "cargado":
        _cargado_al_dia(s)
    assert s.estado_autocad() == como
    cuerpo = {"vit": VIT, "lote": "el-quisco-01"} | ({} if escuchar is None else {"escuchar": escuchar})
    r = s.abrir(cuerpo) if ruta == "abrir" else s.pedir("dibujar", cuerpo)
    e = s.pendiente(r["pendiente_id"])
    assert (e["estado"], e["paso"]) == ("dibujado", "dibujado"), e
    assert e["paso_txt"] == "Ya está dibujado · AutoCAD quedó libre"
    assert [x["estado"] for x in e["pasos"]] == ["hecho"] * len(e["pasos"]) and e["paso_fallido"] is None
    _sin_escucha(s, r)
    assert "escuchando" not in r["instruccion"] and "queda libre" in r["instruccion"]


def test_dibuja_y_suelta_si_falla_dice_que_paso(armar):
    """Sin acuse de la carga: la app sabe qué paso falló (paso_fallido, y pasos con su estado), sin «escuchando»."""
    s = armar(un_clic=False, teclas=True, carga=False)
    r = s.pedir("dibujar", {"vit": VIT, "lote": "el-quisco-01", "escuchar": True})
    e = s.pendiente(r["pendiente_id"])
    assert (e["paso"], e["paso_fallido"]) == ("error", "cargando")
    assert e["pasos"] == [{"id": "cargando", "estado": "error"}, {"id": "dibujando", "estado": "omitido"}]
    _sin_escucha(s, r)


def test_un_clic_pasos_con_escucha(armar):
    """En modo un clic, la lista sí trae «escuchando» (y todo hecho al final)."""
    s = armar()
    sin_nextbrick(s)
    r = s.pedir("dibujar", {"vit": VIT, "lote": "el-quisco-01"})
    e = s.pendiente(r["pendiente_id"])
    assert e["pasos"] == [{"id": p, "estado": "hecho"} for p in ("cargando", "dibujando", "escuchando")]
    assert e["escuchando"] is True and e["modo"] == "un_clic" and e["paso_fallido"] is None


def test_nunca_escribe_nbescucha_sin_permiso_aunque_se_lo_pidan(armar):
    """La última barrera: un UnClic de dibuja y suelta no escribe NBESCUCHA aunque se le pida directo."""
    s = armar(un_clic=False, teclas=True)
    sin_nextbrick(s)
    sal = s.saludos.iniciar("x1", estado="abierto_sin_nextbrick", escuchar=True)
    assert sal.escuchar is False
    with pytest.raises(U._Falla):
        s.saludos._teclear(sal, U.ESCUCHAR, "escuchando", fatal=True)
    assert U.ESCUCHAR not in s.ac.escritos


# --------------------------------------------------------------------------- nunca «aprieta el botón que apretaste»

BOTON = "Abrir en AutoCAD"


def _textos(r: dict) -> list[str]:
    return [str(r.get(k) or "") for k in ("instruccion", "que_hacer", "paso_txt", "error")]


@pytest.mark.parametrize("modo", ["manual", "teclas", "un_clic"])
@pytest.mark.parametrize("como", ["cargado", "abierto_sin_nextbrick", "cerrado", "escuchando", "no_abre"])
@pytest.mark.parametrize("ruta", ["dibujar", "abrir"])
def test_nunca_pide_apretar_el_boton_que_se_apreto(armar, modo, como, ruta):
    """Quien llama a /autocad/dibujar o /autocad/abrir ya apretó «Abrir en AutoCAD»: ni la respuesta ni lo que dice
    /pendiente después le piden que lo apriete (antes, con AutoCAD cerrado: «use "Abrir en AutoCAD"»)."""
    s = armar(un_clic=modo == "un_clic", teclas=modo == "teclas", abierto=como not in ("cerrado", "no_abre"))
    if como == "no_abre":  # AutoCAD cerrado y macOS no lo puede abrir (o no está instalado)
        s.abridor = lambda ruta: "macOS no pudo abrir AutoCAD: x."
    if como == "cargado":
        _cargado_al_dia(s)
    if como == "escuchando":
        s.puente.ruta("escucha.txt").write_text(P.hora_cdate() + " Dibujo1.dwg")
    assert s.estado_autocad() == ("cerrado" if como == "no_abre" else como)
    cuerpo = {"vit": VIT, "lote": "el-quisco-01"}
    r = s.abrir(cuerpo) if ruta == "abrir" else s.pedir("dibujar", cuerpo)
    e = s.pendiente(r["pendiente_id"])
    for t in _textos(r) + _textos(e):
        assert BOTON not in t and "usted" not in t.lower(), t


# --------------------------------------------------------------------------- un proyecto: abrir y cargar, nada más

BOLDOS = "parque-los-boldos"


def _sin_dibujar_ni_escuchar(s, r) -> dict:
    """Un proyecto: solo la carga (a lo más una vez), nunca NBRUN ni NBESCUCHA; termina en «listo» sin escuchar."""
    assert U.CORRER not in s.ac.escritos and U.ESCUCHAR not in s.ac.escritos, s.ac.escritos
    assert s.ac.escritos in ([], [U.texto_carga(U.LSP)]), s.ac.escritos
    e = s.pendiente(r["pendiente_id"])
    assert e["accion"] == "proyecto" and e["escuchando"] is False and not s.puente.escuchando()
    assert "escuchando" not in [x["id"] for x in e["pasos"]] and "dibujando" not in [x["id"] for x in e["pasos"]]
    return e


@pytest.mark.parametrize("como", ["cerrado", "abierto_sin_nextbrick", "cargado"])
def test_proyecto_un_clic_abre_y_carga_una_vez(armar, como):
    """Esté como esté AutoCAD: `open -a` con el DXF del proyecto, espera esa ventana, escribe la carga UNA vez y
    termina en «listo» (2D), sin NBRUN aunque NextBrick ya esté cargado en otro dibujo, y sin NBESCUCHA."""
    s = armar(abierto=como != "cerrado")
    if como == "cargado":
        _cargado_al_dia(s)
    assert s.estado_autocad() == como
    r = s.abrir({"proyecto": BOLDOS})
    ruta = Path(r["archivo"])
    assert r["accion"] == "abierto" and r["un_clic"] is True and s.ac.abiertos == [ruta]
    assert r["instruccion"].startswith("Enviado a AutoCAD (un clic): abriendo «Condominio Parque Los Boldos»")
    assert "queda libre" in r["instruccion"] and "escuchando" not in r["instruccion"].replace("nunca escuchando", "")
    assert s.ac.escritos == [U.texto_carga(U.LSP)]
    assert s.ac.cuando[0] >= s.ac.ventana_lista_en  # no escribió antes de que la ventana del proyecto estuviera lista
    e = _sin_dibujar_ni_escuchar(s, r)
    assert (e["estado"], e["paso"], e["paso_fallido"], e["error"]) == ("abierto", "listo", None, None)
    assert e["paso_txt"] == ("El proyecto está abierto en planta (2D). En AutoCAD: NB3DMODE lo pasa a 3D, NBAESTHETIC "
                             "pone la versión visual y NBOPTIMAL muestra las mejores mejoras de material.")
    assert e["pasos"] == [{"id": "abriendo", "estado": "hecho"}, {"id": "cargando", "estado": "hecho"}]
    assert pasos(s) == ["abriendo", "cargando"]
    # NextBrick quedó cargado en ESE dibujo, y nada más: ningún pedido ni nota
    assert s.puente.lisp()["dibujo"] == ruta.name
    for f in ("pendiente.lsp", "abrir.txt", "un-clic.txt", "escucha.txt"):
        assert not s.puente.ruta(f).exists(), f
    est = s.estado()
    assert est["un_clic"]["paso"] == "listo" and est["un_clic"]["solo_cargar"] is True and est["escuchando"] is False


def test_proyecto_un_clic_en_3d(armar):
    s = armar(abierto=False)
    r = s.abrir({"proyecto": BOLDOS, "vista": "3d"})
    e = _sin_dibujar_ni_escuchar(s, r)
    assert e["paso"] == "listo" and e["paso_txt"].startswith("El proyecto está abierto en 3D. En AutoCAD: NB2DMODE")


def test_proyecto_un_clic_escuchando_suelta_primero(armar):
    """AutoCAD en NBESCUCHA: se suelta antes de abrir (soltar.txt; NBESCUCHA sale y borra su latido), y el puente
    carga NextBrick en el proyecto sin volver a dejarlo escuchando."""
    s = armar()
    _cargado_al_dia(s)
    pu = s.puente
    pu.ruta("escucha.txt").write_text(P.hora_cdate() + " Dibujo1.dwg")
    assert s.estado_autocad() == "escuchando"
    visto: list = []

    def nbescucha_sale(dt):  # lo que hace nextbrick.lsp al ver soltar.txt
        if pu.ruta("soltar.txt").exists():
            visto.append("soltar")
            pu.ruta("soltar.txt").unlink()
            pu.ruta("escucha.txt").unlink(missing_ok=True)

    abrir_real = s.abridor
    s.abridor = lambda ruta: (visto.append("escuchaba" if pu.escuchando() else "abrir"), abrir_real(ruta))[1]
    s._dormir = nbescucha_sale
    r = s.abrir({"proyecto": BOLDOS})
    assert r["estado_autocad"] == "escuchando" and visto == ["soltar", "abrir"]
    e = _sin_dibujar_ni_escuchar(s, r)
    assert e["estado"] == "abierto" and s.ac.escritos == [U.texto_carga(U.LSP)]


def test_proyecto_un_clic_cargar_al_inicio_no_escribe_nada(armar):
    """nextbrick.lsp en «Cargar al inicio»: se anuncia en el proyecto; el puente no escribe nada."""
    s = armar(abierto=False, al_inicio=True)
    r = s.abrir({"proyecto": BOLDOS})
    e = _sin_dibujar_ni_escuchar(s, r)
    assert s.ac.escritos == [] and e["estado"] == "abierto" and e["paso"] == "listo"
    assert e["pasos"] == [{"id": "abriendo", "estado": "hecho"}, {"id": "cargando", "estado": "hecho"}]
    assert any("Cargar al inicio" in ln for ln in s.registro)


def test_proyecto_un_clic_no_dibuja_la_lamina_que_esperaba(armar):
    """Una lámina esperaba (y un un-clic.txt de un apretón de manos que falló): con un saludo, nextbrick.lsp la
    dibujaría al cargarse, justo en el proyecto. Se descarta, el puente carga sin saludo, y nada se dibuja."""
    s = armar()
    pu = s.puente
    args = (VIT, "el-quisco-01", "general")
    pid = P.dejar_pendiente(pu.carpeta, "dibujar", *args)
    pu.nuevo_pedido_app(pid, "dibujar", {"vit": VIT, "lote": "el-quisco-01"}, args)
    pu.ruta("un-clic.txt").write_text(f"{P.hora_cdate()}\n{pid}\ncargando\n1\n")
    r = s.abrir({"proyecto": BOLDOS})
    e = _sin_dibujar_ni_escuchar(s, r)
    assert e["estado"] == "abierto" and s.ac.escritos == [U.texto_carga(U.LSP)]
    viejo = s.pendiente(pid)
    assert viejo["estado"] == "error" and "Se abrió un proyecto" in viejo["error"]
    assert not list(pu.carpeta.glob("req-*")) and pu.ultimo_veredicto is None  # nada llegó al motor
    assert pu.lisp()["saludo"] is None


def test_proyecto_un_clic_sin_acuse_dice_que_hacer(armar):
    """Un aviso de seguridad frena la carga: una sola escritura y el error dice qué hacer (APPLOAD y los comandos,
    nunca NBRUN)."""
    s = armar(carga=False)
    r = s.abrir({"proyecto": BOLDOS})
    e = _sin_dibujar_ni_escuchar(s, r)
    assert s.ac.escritos == [U.texto_carga(U.LSP)]
    assert (e["estado"], e["paso"], e["paso_fallido"]) == ("error", "error", "cargando")
    assert e["pasos"] == [{"id": "abriendo", "estado": "hecho"}, {"id": "cargando", "estado": "error"}]
    for t in ("aviso de seguridad", "«Cargar»", "APPLOAD", "NB3DMODE"):
        assert t in e["paso_txt"] and t in e["error"], t
    assert "NBRUN" not in e["paso_txt"] and "lámina" not in e["paso_txt"]
    # «Reiniciar» después no lo cuenta como descartado: el proyecto se abrió
    assert s.reiniciar()["pedidos_descartados"] == 0 and s.pendiente(r["pendiente_id"])["estado"] == "error"


def test_proyecto_un_clic_la_ventana_no_llega(armar):
    s = armar(abierto=False, ventana_tras_s=1e9)
    r = s.abrir({"proyecto": BOLDOS})
    e = s.pendiente(r["pendiente_id"])
    assert s.ac.escritos == [] and (e["estado"], e["paso_fallido"]) == ("error", "abriendo")
    assert e["pasos"] == [{"id": "abriendo", "estado": "error"}, {"id": "cargando", "estado": "omitido"}]
    assert "Abre a mano en AutoCAD el archivo del proyecto" in e["paso_txt"] and "NBRUN" not in e["paso_txt"]


@pytest.mark.parametrize("codigo", ["NO_FRENTE", "DIALOGO", "PERMISO"])
def test_proyecto_un_clic_sin_autocad_al_frente_no_sigue(armar, codigo):
    s = armar(resultado=T.Resultado(False, codigo, "detalle"))
    r = s.abrir({"proyecto": BOLDOS})
    e = s.pendiente(r["pendiente_id"])
    assert len(s.ac.escritos) == 1 and e["paso"] == "error" and e["paso_fallido"] == "cargando"
    assert T.MENSAJES[codigo] in e["paso_txt"] and "APPLOAD" in e["paso_txt"] and "NBRUN" not in e["paso_txt"]


def test_proyecto_dibuja_y_suelta(armar):
    s = armar(un_clic=False, teclas=True)
    r = s.abrir({"proyecto": BOLDOS})
    e = _sin_dibujar_ni_escuchar(s, r)
    assert r["modo"] == "teclas" and r["instruccion"].startswith("Enviado a AutoCAD (dibuja y suelta)")
    assert s.ac.escritos == [U.texto_carga(U.LSP)] and e["paso"] == "listo" and e["modo"] == "teclas"


def test_proyecto_manual_no_escribe(armar, monkeypatch):
    for f in ("escribir", "sondear", "teclear"):
        monkeypatch.setattr(T, f, lambda *a, **k: pytest.fail("en modo manual no se escribe en AutoCAD"))
    s = armar(un_clic=False)
    r = s.abrir({"proyecto": BOLDOS})
    assert s.saludos is None and len(s.ac.abiertos) == 1 and s.ac.escritos == []
    assert "paso" not in r and "APPLOAD" in r["que_hacer"]
    assert s.pendiente(r["pendiente_id"])["estado"] == "abierto"


def test_proyecto_no_se_suma_a_otro_apreton_de_manos(armar):
    """Un apretón de manos a la vez: un proyecto durante otro no escribe (y el otro ya no escribirá NBESCUCHA); una
    lámina durante un proyecto tampoco. Ninguno de los dos cuenta como falla para el siguiente clic."""
    s = armar()
    otro = U.Saludo(id="otro", estado_inicial="cargado", escuchar=True)
    s.saludos.actual = otro
    r = s.abrir({"proyecto": BOLDOS})
    e = s.pendiente(r["pendiente_id"])
    assert len(s.ac.abiertos) == 1 and s.ac.escritos == []  # el archivo se abrió igual; nada escrito
    assert (e["estado"], e["paso_fallido"]) == ("error", "cargando") and "no escribe dos cosas a la vez" in e["paso_txt"]
    assert "APPLOAD" in e["paso_txt"] and otro.escuchar is False and s.saludos.actual is otro
    # al revés: un proyecto en curso, y llega una lámina
    proy = U.Saludo(id="proy", estado_inicial="cargado", escuchar=False, solo_cargar=True)
    s.saludos.actual = proy
    r2 = s.pedir("dibujar", {"vit": VIT, "lote": "el-quisco-01"})
    assert r2["paso"] == "error" and "no escribe dos cosas a la vez" in r2["instruccion"] and s.ac.escritos == []
    assert s.saludos.actual is proy
    proy.fin = s.reloj.t  # terminó: el siguiente clic sí escribe (no quedó «falló hace un momento»)
    s.pedir("dibujar", {"vit": VIT, "lote": "el-quisco-02"})
    assert s.ac.escritos == [U.texto_carga(U.LSP), "NBESCUCHA"]


def test_proyecto_reiniciar_durante_el_apreton_de_manos(armar):
    """«Reiniciar» mientras el puente espera la ventana del proyecto: no lo descarta (el archivo ya se abrió), y al
    llegar la ventana el puente igual carga NextBrick y termina en «listo»."""
    s = armar(en_hilo=True, tiempos=U.Tiempos(abrir_s=5, anuncio_s=0.05, carga_s=2, intervalo=0.01))
    s.saludos.reloj, s.saludos.dormir = time.monotonic, time.sleep
    r = s.abrir({"proyecto": BOLDOS})
    assert r["paso"] == "abriendo" and s.pendiente(r["pendiente_id"])["estado"] == "pendiente"
    assert s.reiniciar()["pedidos_descartados"] == 0
    e = s.pendiente(r["pendiente_id"])
    assert e["estado"] == "pendiente" and e["paso"] in ("abriendo", "cargando")
    s.ac.t_abrir = None  # la ventana del proyecto ya está lista
    t0 = time.time()
    while s.pendiente(r["pendiente_id"])["paso"] not in ("listo", "error") and time.time() - t0 < 5:
        time.sleep(0.02)
    e = _sin_dibujar_ni_escuchar(s, r)
    assert (e["estado"], e["paso"]) == ("abierto", "listo") and s.ac.escritos == [U.texto_carga(U.LSP)]


def test_proyecto_repetido_mientras_sigue_el_apreton_de_manos(armar):
    s = armar(en_hilo=True, tiempos=U.Tiempos(abrir_s=2, anuncio_s=0.05, carga_s=1, intervalo=0.01))
    s.saludos.reloj, s.saludos.dormir = time.monotonic, time.sleep
    r1 = s.abrir({"proyecto": BOLDOS})
    s._ultimo_abrir = (s._ultimo_abrir[0], time.time() - 10, s._ultimo_abrir[2])  # pasaron los 3 s, pero sigue
    r2 = s.abrir({"proyecto": BOLDOS})
    assert r2["repetido"] is True and r2["pendiente_id"] == r1["pendiente_id"] and len(s.ac.abiertos) == 1
    s.ac.t_abrir = None
    t0 = time.time()
    while s.saludos.activo() and time.time() - t0 < 5:
        time.sleep(0.02)
    assert s.pendiente(r1["pendiente_id"])["paso"] == "listo"
