"""El enlace «Abrir en AutoCAD» con AutoCAD de verdad (AcCoreConsole, sin ventana).

Con AutoCAD «cerrado», GET /autocad/abrir arma un DXF y lo pasa a AutoCAD (aquí, a un grabador: nunca se abre la
ventana). Después AcCoreConsole abre ese DXF (/i) y carga nextbrick.lsp, como lo haría «Cargar al inicio»:
- el pedido del enlace se atiende solo al cargar, la lámina queda viva y la app ve «dibujado»;
- sin pedido (o uno viejo, o en otro dibujo) no se atiende nada, pero el DXF ya trae el estado: NBMUEVE funciona
  directamente sobre la lámina abierta.

AcCoreConsole no hace la carga de inicio (ver accore.py): por eso nextbrick.lsp se carga desde el guion. Lo que
solo la ventana puede probar está en LEEME («Lo que solo se puede probar con AutoCAD abierto»).
"""

from __future__ import annotations

import json
import threading
import time
import urllib.request
from pathlib import Path

import ezdxf
import pytest
from nextbrick_cad.datos import cargar_datos
from nextbrick_cad.emplazar import Posicion

import accore
import puente as P
import servidor_local as SL
from test_accoreconsole import LSP, VIT, _carpeta, comprobar_dibujo, estado, igual, nativo, poligono, sin_errores_lisp

pytestmark = pytest.mark.skipif(not accore.disponible(), reason="AutoCAD 2027 para Mac no está instalado")

LOTE = "el-quisco-01"


def corrida(dx: float):
    e = nativo(LOTE, "general").emplazamiento
    return nativo(LOTE, "general", Posicion(e.origen[0] + dx, e.origen[1], e.rotacion_grados))


@pytest.fixture(scope="module")
def enlace(tmp_path_factory):
    carpeta = _carpeta(tmp_path_factory, "abrir")
    ipc = carpeta / "ipc"
    ipc.mkdir(parents=True, exist_ok=True)
    for f in [*ipc.glob("*.*"), *(ipc / "abrir").glob("*.dxf")]:
        f.unlink()
    registro: list[str] = []
    pu = P.Puente(ipc, cargar_datos(), registro=registro.append, colores=False)
    parar = threading.Event()
    hilo = threading.Thread(target=pu.bucle, kwargs={"intervalo": 0.05, "parar": parar}, daemon=True)
    hilo.start()
    abiertos: list[Path] = []
    srv = SL.iniciar(pu, 0, abridor=lambda r: abiertos.append(r), autocad_desde=lambda: None)  # AutoCAD «cerrado»
    base = f"http://127.0.0.1:{srv.server_address[1]}"

    def get(ruta):
        with urllib.request.urlopen(urllib.request.Request(base + ruta, headers={"Accept": "application/json"}),
                                    timeout=10) as f:
            return json.loads(f.read())

    def sesion(nombre: str, dibujo: Path | None, pasos: list[str]) -> str:
        c = carpeta / nombre
        c.mkdir(exist_ok=True)
        lineas = [f'(setvar "TRUSTEDPATHS" {accore.lisp_ruta(LSP.parent)})',
                  f"(setq nb:*carpeta* {accore.lisp_ruta(ipc)})",
                  f"(load {accore.lisp_ruta(LSP)})", accore.dxfout(c / "al-cargar.dxf"),
                  *pasos, accore.dxfout(c / "fin.dxf")]
        return accore.correr(lineas, c, timeout=180, dibujo=dibujo)

    out: dict = {"carpeta": carpeta, "ipc": ipc, "abiertos": abiertos, "registro": registro}
    try:
        time.sleep(0.3)
        # 1. el enlace con AutoCAD cerrado, y AutoCAD abre ese DXF con NextBrick cargándose al abrir
        r = get(f"/autocad/abrir?vit={VIT}&lote={LOTE}")
        out["r1"] = r
        out["s1"] = sesion("vivo", Path(r["archivo"]), ["NBMUEVE", "I", "S"])
        time.sleep(0.5)
        out["p1"] = get(f"/autocad/pendiente/{r['pendiente_id']}")
        # 2. otro enlace, pero la nota es vieja (AutoCAD tardó más de 3 minutos): no se atiende solo; el DXF igual
        #    trae el estado y NBMUEVE funciona
        srv._ultimo_abrir = None
        r = get(f"/autocad/abrir?vit={VIT}&lote={LOTE}&regimen=general")
        hora, id_, nombre = (ipc / "abrir.txt").read_text().split()
        (ipc / "abrir.txt").write_text(f"{P.hora_cdate(time.time() - 600)}\n{id_}\n{nombre}\n")
        out["r2"] = r
        out["s2"] = sesion("viejo", Path(r["archivo"]), ["NBMUEVE", "D", "S"])
        out["p2"] = get(f"/autocad/pendiente/{r['pendiente_id']}")
        out["pendiente2"] = (ipc / "pendiente.lsp").exists()
        # 3. nota al día, pero nextbrick.lsp se carga en OTRO dibujo (uno nuevo): no se atiende ahí
        (ipc / "abrir.txt").write_text(f"{P.hora_cdate()}\n{id_}\n{nombre}\n")
        out["s3"] = sesion("otro", None, [])
        out["pendiente3"] = (ipc / "pendiente.lsp").exists()
    finally:
        parar.set()
        hilo.join(3)
        srv.shutdown()
        srv.server_close()
    (carpeta / "registro-puente.txt").write_text("\n".join(registro) + "\n", encoding="utf-8")
    return out


def test_sin_errores_de_lisp(enlace):
    for s in ("s1", "s2", "s3"):
        sin_errores_lisp(enlace[s])


def test_el_enlace_abrio_un_dxf_sin_abrir_autocad_de_verdad(enlace):
    assert enlace["r1"]["estado_autocad"] == "cerrado" and enlace["abiertos"][0] == Path(enlace["r1"]["archivo"])


def test_al_cargar_en_ese_dibujo_atiende_el_pedido_del_enlace(enlace):
    s = enlace["s1"]
    assert "este dibujo lo abrió el enlace de la app" in s and "escriba NBESCUCHA" in s
    assert enlace["p1"]["estado"] == "dibujado" and enlace["p1"]["resultado"]["veredicto"] == "cabe"
    assert not (enlace["ipc"] / "abrir.txt").exists() or enlace["r2"]  # la nota se consumió (luego hubo otra)
    doc = ezdxf.readfile(enlace["carpeta"] / "vivo" / "al-cargar.dxf")
    comprobar_dibujo(doc, nativo(LOTE, "general"), LOTE)  # la lámina viva, igual a la que dibuja NBDIBUJA


def test_y_queda_viva_nbmueve_la_mueve(enlace):
    doc = ezdxf.readfile(enlace["carpeta"] / "vivo" / "fin.dxf")
    ev = corrida(-1)
    assert estado(doc)["veredicto"] == ev.veredicto
    assert igual(poligono(doc, "NB-HUELLA")[1], list(ev.emplazamiento.huella.exterior.coords))


def test_nota_vieja_no_se_atiende_pero_el_dxf_ya_es_de_nextbrick(enlace):
    s = enlace["s2"]
    assert "lo abrió el enlace" not in s and enlace["p2"]["estado"] == "pendiente" and enlace["pendiente2"]
    antes = ezdxf.readfile(enlace["carpeta"] / "viejo" / "al-cargar.dxf")
    assert estado(antes)["vit"] == VIT and estado(antes)["lote"] == LOTE  # el estado vino en el DXF
    assert "Primero dibuje con NBDIBUJA" not in s
    doc = ezdxf.readfile(enlace["carpeta"] / "viejo" / "fin.dxf")
    ev = corrida(1)
    assert estado(doc)["veredicto"] == ev.veredicto
    assert igual(poligono(doc, "NB-HUELLA")[1], list(ev.emplazamiento.huella.exterior.coords))
    assert "CABE · a 5,21 m del vecino más cercano (mín. 4 m)" in s


def test_en_otro_dibujo_no_se_atiende(enlace):
    assert "lo abrió el enlace" not in enlace["s3"] and enlace["pendiente3"]
    doc = ezdxf.readfile(enlace["carpeta"] / "otro" / "fin.dxf")
    assert doc.rootdict.get("NEXTBRICK") is None
