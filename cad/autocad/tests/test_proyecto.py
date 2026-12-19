"""El enlace con un PROYECTO (GET/POST /autocad/abrir con `proyecto`), sin AutoCAD: el DXF del motor en abrir/, que
se abre SIEMPRE con `open -a` (aquí un grabador), en planta (2D) por omisión; la validación y sus 400; la repetición
en 3 s; la página; /autocad/pendiente/{id}; /autocad/estado con la lista de proyectos; y «Reiniciar» después.

El apretón de manos de un clic con un proyecto (solo cargar NextBrick) está en test_un_clic.py.

Nunca abre AutoCAD: `abridor` es un grabador y `autocad_desde` se fija en cada prueba. Puerto libre y carpeta
propia: nunca el 8765 ni ~/nextbrick-cad.
"""

from __future__ import annotations

import http.client
import json
import os
import re
import time
from pathlib import Path
from urllib.parse import quote

import ezdxf
import pytest
from nextbrick_cad.datos import cargar_datos
from nextbrick_cad.proyectos import listar_proyectos

import abrir as AB
import puente as P
import servidor_local as SL
import un_clic as U

BOLDOS = "parque-los-boldos"
AROMOS = "mirador-los-aromos"
VIT = "baumax-pequeno-condominio-3p"
VERCEL = "https://nextbrick-tawny.vercel.app"
COMANDOS = ("NB3DMODE", "NBAESTHETIC", "NBOPTIMAL")


class Grabador:
    """El «abrir AutoCAD» falso: anota qué se abrió y, en ese momento, si AutoCAD todavía escuchaba."""

    def __init__(self, error: str | None = None) -> None:
        self.abiertos: list[Path] = []
        self.escuchaba_al_abrir: list[bool] = []
        self.error = error
        self.puente: P.Puente | None = None

    def __call__(self, ruta: Path) -> str | None:
        self.abiertos.append(ruta)
        self.escuchaba_al_abrir.append(bool(self.puente and self.puente.escuchando()))
        return self.error


@pytest.fixture
def srv(tmp_path):
    """Modo manual (sin un clic), AutoCAD cerrado salvo que la prueba diga otra cosa."""
    pu = P.Puente(tmp_path / "ipc", cargar_datos(), registro=lambda s: None, colores=False)
    pu.preparar()
    g = Grabador()
    g.puente = pu
    reloj = {"desde": None}
    s = SL.iniciar(pu, 0, abridor=g, autocad_desde=lambda: reloj["desde"])
    s.grabador, s.reloj = g, reloj
    yield s
    s.shutdown()
    s.server_close()


def get(s, ruta: str, *, aceptar: str = "application/json", cabeceras: dict | None = None):
    c = http.client.HTTPConnection("127.0.0.1", s.server_address[1], timeout=30)
    c.request("GET", ruta, headers={"Accept": aceptar, **(cabeceras or {})})
    r = c.getresponse()
    texto = r.read().decode("utf-8")
    c.close()
    h = {k.lower(): v for k, v in r.getheaders()}
    return r.status, h, (json.loads(texto) if h.get("content-type", "").startswith("application/json") else texto)


def post(s, ruta: str, cuerpo: dict | None = None, origen: str | None = None):
    c = http.client.HTTPConnection("127.0.0.1", s.server_address[1], timeout=30)
    h = {"Content-Type": "application/json", **({"Origin": origen} if origen else {})}
    c.request("POST", ruta, body=None if cuerpo is None else json.dumps(cuerpo).encode(), headers=h)
    r = c.getresponse()
    out = r.status, json.loads(r.read())
    c.close()
    return out


def enlace(proyecto: str = BOLDOS, **mas) -> str:
    q = {"proyecto": proyecto, **mas}
    return "/autocad/abrir?" + "&".join(f"{k}={quote(str(v), safe='')}" for k, v in q.items())


def cargado(s, hace_s: float = 100) -> None:
    """AutoCAD abierto hace `hace_s` segundos, y nextbrick.lsp cargado ahora."""
    s.reloj["desde"] = time.time() - hace_s
    s.puente.ruta("lisp.txt").write_text(f"nextbrick.lsp {P.version_en_disco()} cargado en Dibujo1.dwg 1\n"
                                         f"version={P.version_en_disco()}\ndibujo=Dibujo1.dwg\n")


def escuchando(s) -> None:
    cargado(s)
    s.puente.ruta("escucha.txt").write_text(P.hora_cdate() + " Dibujo1.dwg\n")


def capas(ruta: str | Path) -> tuple[dict[str, bool], dict[str, bool]]:
    """{capa: prendida} de las capas 2D (las del juego de planos) y de las NB3D-, del DXF que quedó en el disco."""
    doc = ezdxf.readfile(ruta)
    dos = {c.dxf.name: not c.is_off() for c in doc.layers if c.dxf.name.startswith(("A-", "E-", "S-", "EL-"))}
    tres = {c.dxf.name: not c.is_off() for c in doc.layers if c.dxf.name.startswith("NB3D-")}
    return dos, tres


def textos(r: dict) -> str:
    return " ".join(str(r.get(k) or "") for k in ("instruccion", "que_hacer", "paso_txt", "error"))


# --------------------------------------------------------------------------- abre el DXF, en 2D por omisión


def test_post_proyecto_abre_el_dxf_en_planta(srv):
    st, r = post(srv, "/autocad/abrir", {"proyecto": BOLDOS}, origen=VERCEL)
    assert st == 200 and r["ok"] is True and r["accion"] == "abierto" and r["modo"] == "manual"
    assert (r["proyecto"], r["proyecto_nombre"], r["vista"]) == (BOLDOS, "Condominio Parque Los Boldos", "2d")
    assert r["estado_autocad"] == "cerrado" and r["pendiente_id"]
    assert r["instruccion"] == "Abriendo «Condominio Parque Los Boldos» en AutoCAD, en planta (2D)"
    ruta = Path(r["archivo"])
    assert srv.grabador.abiertos == [ruta] and ruta.parent == srv.puente.carpeta / "abrir" and ruta.exists()
    assert re.fullmatch(rf"proyecto-{BOLDOS}-{re.escape(r['pendiente_id'])}\.dxf", ruta.name)
    # manual: cargar NextBrick una vez (APPLOAD) y los tres comandos; nunca NBRUN ni NBESCUCHA
    assert "APPLOAD" in r["que_hacer"] and all(c in r["que_hacer"] for c in COMANDOS)
    assert "NBRUN" not in textos(r) and "NBESCUCHA" not in textos(r) and "usted" not in textos(r)
    # un proyecto no deja pedido para NBRUN ni nota para nextbrick.lsp
    assert not srv.puente.ruta("pendiente.lsp").exists() and not srv.puente.ruta("abrir.txt").exists()
    assert set(r) >= {"ok", "pendiente_id", "modo", "instruccion", "estado_autocad", "accion", "archivo", "proyecto",
                      "proyecto_nombre", "vista", "que_hacer"}
    assert "paso" not in r and "un_clic" not in r  # modo manual: sin apretón de manos


def test_el_dxf_2d_trae_la_planta_prendida_y_el_3d_apagado(srv):
    r = post(srv, "/autocad/abrir", {"proyecto": BOLDOS, "vista": "2d"})[1]
    dos, tres = capas(r["archivo"])
    assert dos and tres
    # en planta abre la arquitectura (A-*); las redes (E-, S-, EL-) quedan apagadas hasta NBREDES
    assert all(v for k, v in dos.items() if k.startswith("A-")), [k for k, v in dos.items() if not v]
    assert not any(v for k, v in dos.items() if not k.startswith("A-"))
    assert not any(tres.values()), [k for k, v in tres.items() if v]
    doc = ezdxf.readfile(r["archivo"])
    assert all(not c.is_off() for c in doc.layers if c.dxf.name.startswith("NBDET-")) and doc.views.has_entry("NB-2D")


def test_el_dxf_3d_al_reves(srv):
    st, _, r = get(srv, enlace(AROMOS, vista="3d"))
    assert st == 200 and (r["proyecto"], r["vista"], r["accion"]) == (AROMOS, "3d", "abierto")
    assert r["proyecto_nombre"] == "Edificio Mirador Los Aromos" and "en 3D" in r["instruccion"]
    assert "NB2DMODE" in r["que_hacer"]
    dos, tres = capas(r["archivo"])
    assert dos and tres and all(tres.values()) and not any(dos.values())


@pytest.mark.parametrize("como", ["cerrado", "abierto_sin_nextbrick", "cargado", "escuchando"])
def test_se_abre_siempre_este_como_este_autocad(srv, como):
    """Un proyecto es un dibujo hecho: `open -a` en los cuatro estados (nunca se deja para NBRUN)."""
    if como == "abierto_sin_nextbrick":
        srv.reloj["desde"] = time.time() - 100
    elif como == "cargado":
        cargado(srv)
    elif como == "escuchando":
        escuchando(srv)
        srv.espera_soltar_s = 0.3  # nadie suelta de verdad aquí: no esperar los 2 s
    assert srv.estado_autocad() == como
    r = post(srv, "/autocad/abrir", {"proyecto": BOLDOS})[1]
    assert r["estado_autocad"] == como and r["accion"] == "abierto"
    assert len(srv.grabador.abiertos) == 1 and Path(r["archivo"]).exists()
    assert not srv.puente.ruta("pendiente.lsp").exists() or como == "escuchando"


def test_escuchando_se_suelta_antes_de_abrir(srv):
    """AutoCAD en NBESCUCHA: soltar.txt (como /autocad/soltar), se espera que NBESCUCHA salga y recién ahí se abre."""
    escuchando(srv)
    pu = srv.puente
    soltado = []

    def dormir(dt):  # lo que hace nextbrick.lsp: ve soltar.txt, lo borra, sale y borra su latido
        if pu.ruta("soltar.txt").exists():
            soltado.append(True)
            pu.ruta("soltar.txt").unlink()
            pu.ruta("escucha.txt").unlink(missing_ok=True)

    srv._dormir = dormir
    r = post(srv, "/autocad/abrir", {"proyecto": BOLDOS})[1]
    assert r["estado_autocad"] == "escuchando" and r["accion"] == "abierto"
    assert soltado == [True] and srv.grabador.escuchaba_al_abrir == [False]
    e = get(srv, f"/autocad/pendiente/{r['pendiente_id']}")[2]
    assert e["escuchando"] is False and e["estado"] == "abierto"


def test_si_autocad_no_se_puede_abrir_lo_dice_y_deja_el_archivo(srv):
    srv.abridor = Grabador("macOS no pudo abrir AutoCAD: x.")
    r = post(srv, "/autocad/abrir", {"proyecto": BOLDOS})[1]
    assert r["ok"] and r["accion"] == "error_al_abrir" and r["archivo"] in r["instruccion"]
    assert Path(r["archivo"]).exists() and "APPLOAD" in r["que_hacer"] and "NB3DMODE" in r["que_hacer"]
    e = get(srv, f"/autocad/pendiente/{r['pendiente_id']}")[2]
    assert (e["estado"], e["paso"], e["paso_fallido"]) == ("error", "error", "abriendo")
    assert "macOS no pudo abrir AutoCAD" in e["error"] and e["pasos"] == [{"id": "abriendo", "estado": "error"}]


def test_se_guardan_solo_los_ultimos_dxf_laminas_y_proyectos_juntos(srv):
    d = srv.puente.carpeta / "abrir"
    d.mkdir(parents=True)
    viejo = time.time() - 3600
    for k in range(AB.GUARDAR_DXF + 3):
        f = d / f"nextbrick-lote-general-{k:02d}.dxf"
        f.write_text("0\nEOF\n")
        os.utime(f, (viejo + k, viejo + k))
    (d / "otro-archivo.dxf").write_text("x")  # lo que no es del enlace no se toca
    r = post(srv, "/autocad/abrir", {"proyecto": BOLDOS})[1]
    quedan = sorted(p.name for p in d.glob("*.dxf") if p.name != "otro-archivo.dxf")
    assert len(quedan) == AB.GUARDAR_DXF and Path(r["archivo"]).name in quedan
    assert "nextbrick-lote-general-00.dxf" not in quedan and (d / "otro-archivo.dxf").exists()


def test_descarta_la_lamina_que_esperaba(srv):
    """Una lámina VIT × lote que esperaba NBRUN no se dibuja después en el proyecto: queda en error, dicho claro."""
    cargado(srv)
    a = post(srv, "/autocad/dibujar", {"vit": VIT, "lote": "el-quisco-01"})[1]
    assert srv.puente.ruta("pendiente.lsp").exists()
    r = post(srv, "/autocad/abrir", {"proyecto": BOLDOS})[1]
    assert r["accion"] == "abierto" and not srv.puente.ruta("pendiente.lsp").exists()
    e = get(srv, f"/autocad/pendiente/{a['pendiente_id']}")[2]
    assert e["estado"] == "error" and "Se abrió un proyecto" in e["error"]


# --------------------------------------------------------------------------- validación y seguridad


@pytest.mark.parametrize("cuerpo, error", [
    ({"proyecto": "no-existe"}, "Proyecto desconocido"),
    ({"proyecto": "../../etc/passwd"}, "Proyecto desconocido"),
    ({"proyecto": ""}, "Proyecto desconocido"),
    ({"proyecto": None}, "Proyecto desconocido"),
    ({"proyecto": ["parque-los-boldos"]}, "Proyecto desconocido"),
    ({"proyecto": BOLDOS, "vit": VIT}, "no se mezcla"),
    ({"proyecto": BOLDOS, "lote": "el-quisco-01"}, "no se mezcla"),
    ({"proyecto": BOLDOS, "vit": VIT, "lote": "el-quisco-01"}, "no se mezcla"),
    ({"proyecto": BOLDOS, "vista": "4d"}, "Vista desconocida"),
    ({"proyecto": BOLDOS, "vista": 2}, "Vista desconocida"),
    ({"proyecto": BOLDOS, "escuchar": True}, "nunca deja AutoCAD escuchando"),
    ({"proyecto": BOLDOS, "archivo": "/tmp/x.dxf"}, "Campos desconocidos: archivo"),
    ({"vit": VIT, "lote": "el-quisco-01", "vista": "2d"}, "Campos desconocidos: vista"),
])
def test_post_invalido(srv, cuerpo, error):
    st, r = post(srv, "/autocad/abrir", cuerpo)
    assert st == 400 and r["ok"] is False and error in r["error"], r
    assert not srv.grabador.abiertos and not (srv.puente.carpeta / "abrir").exists()
    assert not srv.puente.ruta("pendiente.lsp").exists()


@pytest.mark.parametrize("ruta, error", [
    ("/autocad/abrir?proyecto=no-existe", "Proyecto desconocido"),
    ("/autocad/abrir?proyecto=", "Proyecto desconocido"),
    ("/autocad/abrir?proyecto=..%2F..%2Fetc", "Proyecto desconocido"),
    (f"/autocad/abrir?proyecto={BOLDOS}&vit={VIT}", "no se mezcla"),
    (f"/autocad/abrir?proyecto={BOLDOS}&lote=el-quisco-01", "no se mezcla"),
    (f"/autocad/abrir?proyecto={BOLDOS}&vista=planta", "Vista desconocida"),
    (f"/autocad/abrir?proyecto={BOLDOS}&escuchar=1", "nunca deja AutoCAD escuchando"),
    (f"/autocad/abrir?proyecto={BOLDOS}&proyecto={AROMOS}", "viene dos veces"),
    (f"/autocad/abrir?proyecto={BOLDOS}&ruta=/tmp/x.dxf", "Parámetro desconocido"),
    ("/autocad/abrir?vista=2d", "Campos desconocidos: vista"),
])
def test_enlaces_invalidos(srv, ruta, error):
    st, _, r = get(srv, ruta)
    assert st == 400 and r["ok"] is False and error in r["error"], r
    assert not srv.grabador.abiertos and not (srv.puente.carpeta / "abrir").exists()


def test_proyectos_validos_son_los_de_la_lista():
    assert listar_proyectos() == [AROMOS, BOLDOS]


def test_escuchar_falso_se_acepta(srv):
    st, r = post(srv, "/autocad/abrir", {"proyecto": BOLDOS, "escuchar": False})
    assert st == 200 and r["accion"] == "abierto"
    st, _, r = get(srv, enlace(AROMOS, escuchar=0))
    assert st == 200 and r["accion"] == "abierto"


def test_no_se_dispara_como_imagen_ni_desde_otro_origen(srv):
    assert get(srv, enlace(), cabeceras={"Sec-Fetch-Dest": "image"})[0] == 403
    assert get(srv, enlace(), cabeceras={"Sec-Fetch-Dest": "script"})[0] == 403
    assert get(srv, enlace(), cabeceras={"Origin": "https://evil.example"})[0] == 403
    assert get(srv, enlace(), cabeceras={"Host": "evil.example"})[0] == 403
    assert post(srv, "/autocad/abrir", {"proyecto": BOLDOS}, origen="https://evil.example")[0] == 403
    assert not srv.grabador.abiertos and not (srv.puente.carpeta / "abrir").exists()
    st, _, r = get(srv, enlace(), cabeceras={"Sec-Fetch-Dest": "document", "Sec-Fetch-Site": "cross-site"})
    assert st == 200 and r["accion"] == "abierto"


def test_el_mismo_proyecto_dos_veces_seguidas_cuenta_una(srv):
    r1 = get(srv, enlace())[2]
    r2 = post(srv, "/autocad/abrir", {"proyecto": BOLDOS, "vista": "2d"})[1]  # el mismo, por POST
    assert r2["repetido"] is True and r2["pendiente_id"] == r1["pendiente_id"] and len(srv.grabador.abiertos) == 1
    r3 = get(srv, enlace(vista="3d"))[2]  # otra vista: sí
    assert r3["pendiente_id"] != r1["pendiente_id"] and len(srv.grabador.abiertos) == 2
    srv._ultimo_abrir = (srv._ultimo_abrir[0], time.time() - AB.REPETIDO_S - 0.1, srv._ultimo_abrir[2])
    r4 = get(srv, enlace(vista="3d"))[2]  # pasados los 3 s: otra vez
    assert r4["pendiente_id"] != r3["pendiente_id"] and len(srv.grabador.abiertos) == 3


# --------------------------------------------------------------------------- la página


def test_pagina_del_proyecto(srv):
    st, h, texto = get(srv, enlace(volver=f"{VERCEL}/cady"), aceptar="text/html,application/xhtml+xml,*/*;q=0.8")
    assert st == 200 and h["content-type"].startswith("text/html") and h["cache-control"] == "no-store"
    assert "default-src 'none'" in h["content-security-policy"] and h["x-frame-options"] == "DENY"
    assert "<h1>Enviado a AutoCAD: Condominio Parque Los Boldos · se abre en planta (2D)</h1>" in texto
    for c in COMANDOS:
        assert f"<code>{c}</code>" in texto
    visible = texto.split("<script")[0]  # lo que se lee (el guion es el mismo de las láminas)
    assert "CABE" not in visible and "veredicto" not in visible.lower() and "VIT" not in visible
    assert "NBRUN" not in visible and "NBESCUCHA" not in visible
    assert f"/autocad/abrir?proyecto={BOLDOS}&amp;vista=2d" in texto  # el enlace para copiar
    datos = json.loads(re.search(r'<script type="application/json" id=nb>(.*?)</script>', texto).group(1))
    assert datos["proyecto"] is True and datos["id"]
    assert f'href="{VERCEL}/cady"' in texto and "← Volver" in texto
    assert "p.accion === 'proyecto'" in texto and "/autocad/pendiente/" in texto


def test_pagina_de_un_error_es_una_pagina(srv):
    st, h, texto = get(srv, "/autocad/abrir?proyecto=no-existe", aceptar="text/html")
    assert st == 400 and h["content-type"].startswith("text/html") and "Proyecto desconocido" in texto


def test_licitacion_se_acepta_y_se_dice_que_no_se_usa(srv):
    r = get(srv, enlace(licitacion="1234-56-LE26"))[2]
    assert r["ok"] and "todavía no los usa" in r["nota"] and "del proyecto" in r["nota"]


# --------------------------------------------------------------------------- pendiente, estado y reiniciar


def test_pendiente_del_proyecto_en_modo_manual(srv):
    r = post(srv, "/autocad/abrir", {"proyecto": BOLDOS})[1]
    st, _, e = get(srv, f"/autocad/pendiente/{r['pendiente_id']}")
    assert st == 200 and e["ok"] and e["accion"] == "proyecto"
    assert (e["estado"], e["paso"], e["paso_fallido"], e["escuchando"]) == ("abierto", "listo", None, False)
    assert e["pasos"] == [{"id": "abriendo", "estado": "hecho"}] and e["error"] is None
    assert e["resultado"] == {"proyecto": BOLDOS, "proyecto_nombre": "Condominio Parque Los Boldos", "vista": "2d",
                              "archivo": r["archivo"]}
    assert "APPLOAD" in e["paso_txt"] and all(c in e["paso_txt"] for c in COMANDOS) and "NBRUN" not in e["paso_txt"]


def test_estado_lista_los_proyectos_y_la_version(srv):
    st, h, e = get(srv, "/autocad/estado")
    assert e["proyectos"] == [{"id": AROMOS, "nombre": "Edificio Mirador Los Aromos"},
                              {"id": BOLDOS, "nombre": "Condominio Parque Los Boldos"}]
    assert e["version_puente"] == SL.VERSION_PUENTE == "1.5" and h["server"].startswith("NextBrickPuente/1.5 ")
    post(srv, "/autocad/abrir", {"proyecto": BOLDOS})
    e = get(srv, "/autocad/estado")[2]
    assert e["pendiente"] is None and e["un_clic"] is None and e["escuchando"] is False


def test_reiniciar_despues_de_un_proyecto(srv):
    """«Reiniciar»: el proyecto ya abierto no cuenta como descartado y sigue respondiendo; la lámina que esperaba sí se
    descarta; y el mismo enlace, justo después, se atiende de nuevo (no es «repetido»)."""
    cargado(srv)
    r = post(srv, "/autocad/abrir", {"proyecto": BOLDOS})[1]
    b = post(srv, "/autocad/dibujar", {"vit": VIT, "lote": "el-quisco-02"})[1]
    st, rr = post(srv, "/autocad/reiniciar", origen=VERCEL)
    assert st == 200 and rr["pedidos_descartados"] == 1
    e = get(srv, f"/autocad/pendiente/{r['pendiente_id']}")[2]
    assert e["estado"] == "abierto" and e["error"] is None
    assert get(srv, f"/autocad/pendiente/{b['pendiente_id']}")[2]["estado"] == "error"
    assert not srv.puente.ruta("pendiente.lsp").exists()
    r2 = post(srv, "/autocad/abrir", {"proyecto": BOLDOS})[1]
    assert "repetido" not in r2 and r2["pendiente_id"] != r["pendiente_id"] and len(srv.grabador.abiertos) == 2
    assert post(srv, "/autocad/reiniciar")[1]["pedidos_descartados"] == 0


def test_lo_de_antes_sigue_igual(srv):
    """El enlace VIT × lote no cambió: mismas claves, sin las del proyecto."""
    r = get(srv, f"/autocad/abrir?vit={VIT}&lote=el-quisco-01")[2]
    assert r["accion"] == "abierto" and r["vit_nombre"] and "proyecto" not in r
    assert U.PASOS_TXT["dibujado"] == "Ya está dibujado · AutoCAD quedó escuchando"
