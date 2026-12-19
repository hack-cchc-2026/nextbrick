"""El modo un clic con nextbrick.lsp de verdad (AcCoreConsole, sin ventana): lo que el puente «escribe» se graba y
se le da a AcCoreConsole como líneas del guion, en el mismo orden y solo cuando el puente lo escribió.

- Sesión 1, AutoCAD abierto sin NextBrick: el puente escribe la carga; nextbrick.lsp contesta el saludo (lisp.txt),
  atiende el pedido en ese dibujo y avisa; el puente escribe NBESCUCHA; AutoCAD escucha (franja NB-ESCUCHA, latido),
  dibuja un pedido más de la app y, al salir, borra la franja. latido-lisp.txt queda con la versión y el dibujo.
  Con AutoCAD «cerrado» (el proceso falso termina), el estado pasa a «cerrado».
- Sesión 2, AutoCAD cerrado: el puente abre la lámina (un DXF), espera la ventana, escribe la carga; nextbrick.lsp se
  carga en ESE dibujo (/i) y lo anota en lisp.txt.
- Sesión 3, una nota un-clic.txt vieja y nextbrick.lsp en una carpeta con espacios y tildes, cargado con el mismo
  texto que escribiría el puente: se carga, pero no atiende nada (la nota es vieja).

Nunca se corre osascript ni se abre AutoCAD: el escritor y el sondeo son falsos. Carpeta propia y puerto libre:
nunca ~/nextbrick-cad ni el 8765.
"""

from __future__ import annotations

import json
import shutil
import threading
import time
import urllib.request
from pathlib import Path

import ezdxf
import pytest
from nextbrick_cad.datos import cargar_datos

import accore
import puente as P
import servidor_local as SL
import teclas as T
import un_clic as U
from test_accoreconsole import CARGADO, LSP, VERSION_LSP, VIT, _carpeta, conteo, esperado, estado, nativo, sin_errores_lisp

pytestmark = pytest.mark.skipif(not accore.disponible(), reason="AutoCAD 2027 para Mac no está instalado")

OK = T.Resultado(True, "OK", "AXStandardWindow:Dibujo")


def esperar_tecla(ruta: Path, s: float = 120) -> str:
    """Una línea del guion: AutoCAD espera hasta que el puente «escriba» (el archivo aparece), como una persona que
    mira la pantalla. Después, el guion sigue con la línea que el puente escribió."""
    return (f"(progn (setq nb:t0 (getvar \"MILLISECS\")) (while (and (not (findfile {accore.lisp_ruta(ruta)})) "
            f"(< (- (getvar \"MILLISECS\") nb:t0) {int(s * 1000)})) (command \"_.DELAY\" 100)) (princ))")


class Grabador:
    """El escritor falso: anota cada texto y deja tecla-N.txt (para la línea del guion que espera)."""

    def __init__(self, carpeta: Path) -> None:
        self.carpeta = carpeta
        self.escritos: list[str] = []
        self.hay = threading.Event()

    def __call__(self, texto: str) -> T.Resultado:
        self.escritos.append(texto)
        (self.carpeta / f"tecla-{len(self.escritos)}.txt").write_text(texto, encoding="utf-8")
        self.hay.set()
        return OK

    def esperar(self, n: int, s: float = 20) -> str:
        t0 = time.time()
        while len(self.escritos) < n:
            assert time.time() - t0 < s, f"el puente no escribió la línea {n}"
            time.sleep(0.05)
        return self.escritos[n - 1]


class Puente:
    """El puente en un hilo y su servidor HTTP en un puerto libre, en modo un clic con escritor y sondeo falsos."""

    def __init__(self, carpeta: Path, *, abierto: bool) -> None:
        self.ipc = carpeta / "ipc"
        self.ipc.mkdir(parents=True, exist_ok=True)
        for f in self.ipc.glob("*"):
            if f.is_file():
                f.unlink()
        self.registro: list[str] = []
        self.pu = P.Puente(self.ipc, cargar_datos(), registro=self.registro.append, colores=False)
        self.parar = threading.Event()
        self.hilo = threading.Thread(target=self.pu.bucle, kwargs={"intervalo": 0.05, "parar": self.parar}, daemon=True)
        self.hilo.start()
        self.reloj = {"desde": time.time() - 60 if abierto else None}
        self.abiertos: list[Path] = []
        self.grabador = Grabador(carpeta)
        tiempos = U.Tiempos(abrir_s=30, anuncio_s=0.5, carga_s=150, toma_s=60, dibujo_s=90, escucha_s=60,
                            intervalo=0.1)
        self.srv = SL.iniciar(self.pu, 0, un_clic=True, abridor=self.abrir, autocad_desde=lambda: self.reloj["desde"],
                              escritor=self.grabador, sondeo=self.sondeo, tiempos=tiempos)
        self.base = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def abrir(self, ruta: Path) -> str | None:  # `open -a`, falso: AutoCAD «arranca» con ese dibujo
        self.abiertos.append(ruta)
        self.reloj["desde"] = time.time()
        return None

    def sondeo(self) -> T.Sondeo:
        if self.reloj["desde"] is None:
            return T.Sondeo(corre=False, codigo="NO_CORRE")
        titulo = self.abiertos[-1].name if self.abiertos else "Dibujo1.dwg"
        return T.Sondeo(True, True, True, "AXStandardWindow", titulo, "OK")

    def http(self, metodo: str, ruta: str, cuerpo=None) -> dict:
        r = urllib.request.Request(self.base + ruta, method=metodo,
                                   data=None if cuerpo is None else json.dumps(cuerpo).encode(),
                                   headers={"Content-Type": "application/json", "Origin": "null"})
        with urllib.request.urlopen(r, timeout=10) as f:
            return json.loads(f.read())

    def seguir(self, id_: str, s: float = 240) -> list[tuple[str, str]]:
        """Los pasos que ve la app en /autocad/pendiente/{id}, sin repetir, hasta «dibujado» o «error»."""
        vistos: list[tuple[str, str]] = []
        t0 = time.time()
        while time.time() - t0 < s:
            e = self.http("GET", f"/autocad/pendiente/{id_}")
            par = (e["paso"], e["paso_txt"])
            if not vistos or vistos[-1] != par:
                vistos.append(par)
            if e["paso"] in ("dibujado", "error"):
                break
            time.sleep(0.1)
        return vistos

    def cerrar(self) -> None:
        self.parar.set()
        self.hilo.join(3)
        self.srv.shutdown()
        self.srv.server_close()


def claves(ruta: Path) -> dict[str, str]:
    return P.leer_claves(ruta)[0]


# --------------------------------------------------------------------------- sesión 1: abierto sin NextBrick


@pytest.fixture(scope="module")
def abierto(tmp_path_factory):
    carpeta = _carpeta(tmp_path_factory, "un-clic-abierto")
    for f in carpeta.glob("tecla-*.txt"):
        f.unlink()
    b = Puente(carpeta, abierto=True)
    log: dict = {"estado_inicial": b.http("GET", "/autocad/estado")}
    r = b.http("POST", "/autocad/dibujar", {"vit": VIT, "lote": "el-quisco-01"})
    log["pedido"] = r
    carga = b.grabador.esperar(1)

    def app():
        log["pasos"] = b.seguir(r["pendiente_id"])
        log["estado_escuchando"] = b.http("GET", "/autocad/estado")
        m = b.http("POST", "/autocad/mover", {"mejor": True})
        log["mover"] = (m, b.seguir(m["pendiente_id"], 60))
        P.dejar_pendiente(b.ipc, "fin-escucha")

    conductor = threading.Thread(target=app, daemon=True)
    conductor.start()
    lineas = [f'(setvar "TRUSTEDPATHS" {accore.lisp_ruta(LSP.parent)})',  # el AutoCAD de la persona: carpeta de
              f"(setq nb:*carpeta* {accore.lisp_ruta(b.ipc)})",          # confianza y carpeta de intercambio
              carga,  # lo que escribió el puente
              "(setq nb:*escucha-max-s* 150)", f"(setq nb:*escucha-dxf* {accore.lisp_ruta(carpeta / 'escuchando.dxf')})",
              accore.dxfout(carpeta / "cargado.dxf"),
              esperar_tecla(carpeta / "tecla-2.txt"),
              "NBESCUCHA",  # la segunda línea que escribe el puente (se comprueba abajo que fue esta)
              accore.dxfout(carpeta / "despues.dxf")]
    try:
        salida = accore.correr(lineas, carpeta, timeout=300)
    finally:
        conductor.join(30)
        log["estado_tras_salir"] = b.http("GET", "/autocad/estado")
        b.reloj["desde"] = None  # AutoCAD se cerró
        log["estado_cerrado"] = b.http("GET", "/autocad/estado")
        b.cerrar()
    (carpeta / "registro-puente.txt").write_text("\n".join(b.registro) + "\n", encoding="utf-8")
    return {"salida": salida, "log": log, "carpeta": carpeta, "ipc": b.ipc, "escritos": b.grabador.escritos}


def test_abierto_sin_errores(abierto):
    sin_errores_lisp(abierto["salida"])
    assert f"NextBrick {VERSION_LSP} cargado (incluye NBMUEVE" in abierto["salida"]


def test_abierto_el_puente_escribe_solo_la_carga_y_nbescucha(abierto):
    assert abierto["escritos"] == [U.texto_carga(U.LSP), "NBESCUCHA"]
    assert abierto["log"]["estado_inicial"]["estado_autocad"] == "abierto_sin_nextbrick"
    assert abierto["log"]["pedido"]["instruccion"].startswith("Enviado a AutoCAD (un clic)")


def test_abierto_saluda_atiende_y_queda_escuchando(abierto):
    s, log = abierto["salida"], abierto["log"]
    assert "el puente me cargó (un clic); dibujo lo que pidió la app." in s
    assert "ahora el puente escribe NBESCUCHA" in s
    pasos = [p for p, _ in log["pasos"]]
    assert pasos[0] == "cargando" and pasos[-1] == "dibujado" and "error" not in pasos
    assert log["pasos"][-1][1] == "Ya está dibujado · AutoCAD quedó escuchando"
    e = log["estado_escuchando"]
    assert e["estado_autocad"] == "escuchando" and e["autocad_cargado"] is True and e["desactualizado"] is False
    m, pasos_m = log["mover"]
    assert m["instruccion"] == SL.INSTRUCCION_ESCUCHANDO and pasos_m[-1][0] == "dibujado"
    assert "dejé de escuchar a la app (1 pedido(s) atendidos)" in s


def test_abierto_lisp_txt_y_latido(abierto):
    ipc = abierto["ipc"]
    li = claves(ipc / "lisp.txt")
    assert li["version"] == VERSION_LSP and li["saludo"] == abierto["log"]["pedido"]["pendiente_id"]
    assert li["dibujo"] and (ipc / "lisp.txt").read_text().startswith(f"nextbrick.lsp {VERSION_LSP} cargado en {li['dibujo']}")
    la = claves(ipc / "latido-lisp.txt")
    assert la["version"] == VERSION_LSP and la["dibujo"] == li["dibujo"]
    assert not (ipc / "un-clic.txt").exists() and not (ipc / "escucha.txt").exists()
    assert abierto["log"]["estado_escuchando"]["dibujo_nextbrick"] == li["dibujo"]


def test_abierto_dibujo_y_franja_de_nbescucha(abierto):
    c = abierto["carpeta"]
    doc = ezdxf.readfile(c / "cargado.dxf")
    e = estado(doc)
    assert (e["vit"], e["lote"], e["regimen"]) == (VIT, "el-quisco-01", "general")
    assert conteo(doc) == esperado(nativo("el-quisco-01", "general"))
    # la franja es un MTEXT con fondo (o un TEXT, si el MTEXT no se pudo crear): grande, con cómo salir
    franja = [t.plain_text() if t.dxftype() == "MTEXT" else t.dxf.text
              for t in ezdxf.readfile(c / "escuchando.dxf").modelspace().query("MTEXT TEXT")
              if t.dxf.layer == "NB-ESCUCHA"]
    assert franja == ["AutoCAD está escuchando a la app · Esc para volver a usarlo"]
    despues = ezdxf.readfile(c / "despues.dxf")
    assert not [t for t in despues.modelspace() if t.dxf.layer == "NB-ESCUCHA"]  # al salir se borra
    assert "Mientras escucha, la línea de comandos está ocupada: para usar otro comando, pulsa Esc." in abierto["salida"]


def test_abierto_cerrar_autocad_es_cerrado(abierto):
    log = abierto["log"]
    assert log["estado_tras_salir"]["estado_autocad"] == "cargado"
    assert (log["estado_cerrado"]["estado_autocad"], log["estado_cerrado"]["autocad_cargado"]) == ("cerrado", False)
    assert log["estado_cerrado"]["dibujo_nextbrick"] is None


# --------------------------------------------------------------------------- sesión 2: cerrado, abre la lámina


@pytest.fixture(scope="module")
def cerrado(tmp_path_factory):
    carpeta = _carpeta(tmp_path_factory, "un-clic-cerrado")
    for f in carpeta.glob("tecla-*.txt"):
        f.unlink()
    b = Puente(carpeta, abierto=False)
    r = b.http("POST", "/autocad/abrir", {"vit": VIT, "lote": "lo-barnechea-02", "regimen": "art_6_2_9"})
    carga = b.grabador.esperar(1)
    log: dict = {"pedido": r}

    def app():
        log["pasos"] = b.seguir(r["pendiente_id"])
        P.dejar_pendiente(b.ipc, "fin-escucha")

    conductor = threading.Thread(target=app, daemon=True)
    conductor.start()
    lineas = [f'(setvar "TRUSTEDPATHS" {accore.lisp_ruta(LSP.parent)})', f"(setq nb:*carpeta* {accore.lisp_ruta(b.ipc)})",
              carga, "(setq nb:*escucha-max-s* 120)", accore.dxfout(carpeta / "cargado.dxf"),
              esperar_tecla(carpeta / "tecla-2.txt"), "NBESCUCHA"]
    try:
        salida = accore.correr(lineas, carpeta, timeout=300, dibujo=Path(r["archivo"]))
    finally:
        conductor.join(30)
        b.cerrar()
    (carpeta / "registro-puente.txt").write_text("\n".join(b.registro) + "\n", encoding="utf-8")
    return {"salida": salida, "log": log, "carpeta": carpeta, "ipc": b.ipc, "escritos": b.grabador.escritos,
            "abiertos": b.abiertos}


def test_cerrado_abre_la_lamina_y_carga_en_ese_dibujo(cerrado):
    sin_errores_lisp(cerrado["salida"])
    r = cerrado["log"]["pedido"]
    assert (r["estado_autocad"], r["accion"], r["un_clic"]) == ("cerrado", "abierto", True)
    assert cerrado["abiertos"] == [Path(r["archivo"])]
    assert cerrado["escritos"] == [U.texto_carga(U.LSP), "NBESCUCHA"]
    assert r["paso"] == "abriendo"  # lo que contesta el enlace; la app lo sigue desde ahí
    pasos = [p for p, _ in cerrado["log"]["pasos"]]
    assert "cargando" in pasos and pasos[-1] == "dibujado" and "error" not in pasos
    li = claves(cerrado["ipc"] / "lisp.txt")
    assert li["dibujo"].lower() == Path(r["archivo"]).name.lower() and li["saludo"] == r["pendiente_id"]
    assert not (cerrado["ipc"] / "abrir.txt").exists()  # la nota del enlace quedó atendida
    e = estado(ezdxf.readfile(cerrado["carpeta"] / "cargado.dxf"))
    assert (e["lote"], e["regimen"]) == ("lo-barnechea-02", "art_6_2_9")


# --------------------------------------------------------------------------- sesión 3: nota vieja, ruta con tildes


@pytest.fixture(scope="module")
def nota_vieja(tmp_path_factory):
    carpeta = _carpeta(tmp_path_factory, "un-clic-nota-vieja")
    copia = carpeta / "Carpeta con espacios" / "Diseño año" / "nextbrick.lsp"
    copia.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(LSP, copia)
    b = Puente(carpeta, abierto=True)
    id_ = P.dejar_pendiente(b.ipc, "dibujar", VIT, "el-quisco-01", "general")
    P.escribir_atomico(b.ipc / "un-clic.txt", f"{P.hora_cdate(time.time() - 300)}\n{id_}\ncargando\n1\n")
    lineas = [f'(setvar "TRUSTEDPATHS" {U.texto_lisp(str(copia.parent))})',
              f"(setq nb:*carpeta* {accore.lisp_ruta(b.ipc)})",
              U.texto_carga(copia)]
    try:
        salida = accore.correr(lineas, carpeta, timeout=180)
    finally:
        b.cerrar()
    return {"salida": salida, "ipc": b.ipc, "copia": copia}


def test_ruta_con_espacios_y_tildes_se_carga(nota_vieja):
    assert "(chr 241)" in U.texto_carga(nota_vieja["copia"])
    assert CARGADO in nota_vieja["salida"]
    sin_errores_lisp(nota_vieja["salida"])


def test_nota_vieja_no_atiende_nada(nota_vieja):
    ipc = nota_vieja["ipc"]
    assert claves(ipc / "lisp.txt")["saludo"] == ""
    assert (ipc / "pendiente.lsp").exists() and (ipc / "un-clic.txt").exists()
    assert "el puente me cargó" not in nota_vieja["salida"]
