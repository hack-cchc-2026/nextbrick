"""El enlace «Abrir en AutoCAD» (GET/POST /autocad/abrir) sin AutoCAD: los tres estados, la validación, HTML o
JSON, el límite de repetición, el enlace de vuelta y el DXF que se abre.

Nunca abre AutoCAD: `abridor` es un grabador y `autocad_desde` se fija en cada prueba. Puerto libre y carpeta
propia: nunca el 8765 ni ~/nextbrick-cad.
"""

from __future__ import annotations

import collections
import http.client
import json
import os
import re
import subprocess
import time
from pathlib import Path
from urllib.parse import quote

import ezdxf
import pytest
from nextbrick_cad.datos import cargar_datos
from nextbrick_cad.dxf import exportar_dxf
from nextbrick_cad.emplazar import Posicion
from nextbrick_cad.motor import evaluar

import abrir as AB
import puente as P
import servidor_local as SL
import teclas as T
from lector_lisp import leer

VIT = "baumax-pequeno-condominio-3p"
LOTE = "el-quisco-01"
VERCEL = "https://nextbrick-tawny.vercel.app"


class Grabador:
    def __init__(self, error: str | None = None) -> None:
        self.abiertos: list[Path] = []
        self.error = error

    def __call__(self, ruta: Path) -> str | None:
        self.abiertos.append(ruta)
        return self.error


@pytest.fixture
def ab(tmp_path):
    pu = P.Puente(tmp_path / "ipc", cargar_datos(), registro=lambda s: None, colores=False)
    pu.preparar()
    g = Grabador()
    reloj = {"desde": None}
    s = SL.iniciar(pu, 0, abridor=g, autocad_desde=lambda: reloj["desde"])
    s.grabador, s.reloj = g, reloj
    yield s
    s.shutdown()
    s.server_close()


def get(s, ruta: str, *, aceptar: str = "application/json", cabeceras: dict | None = None):
    c = http.client.HTTPConnection("127.0.0.1", s.server_address[1], timeout=10)
    c.request("GET", ruta, headers={"Accept": aceptar, **(cabeceras or {})})
    r = c.getresponse()
    texto = r.read().decode("utf-8")
    c.close()
    h = {k.lower(): v for k, v in r.getheaders()}
    return r.status, h, (json.loads(texto) if h.get("content-type", "").startswith("application/json") else texto)


def post(s, ruta: str, cuerpo: dict, origen: str | None = None):
    c = http.client.HTTPConnection("127.0.0.1", s.server_address[1], timeout=10)
    h = {"Content-Type": "application/json", **({"Origin": origen} if origen else {})}
    c.request("POST", ruta, body=json.dumps(cuerpo).encode(), headers=h)
    r = c.getresponse()
    out = r.status, json.loads(r.read())
    c.close()
    return out


def enlace(lote: str = LOTE, **mas) -> str:
    q = {"vit": VIT, "lote": lote, **mas}
    return "/autocad/abrir?" + "&".join(f"{k}={quote(str(v), safe='')}" for k, v in q.items())


def pendiente_lsp(s) -> list | None:
    ruta = s.puente.ruta("pendiente.lsp")
    return leer(ruta.read_text(encoding="utf-8"))[0] if ruta.exists() else None


def escuchando(s) -> None:
    s.puente.ruta("escucha.txt").write_text(P.hora_cdate() + "\n")


def cargado(s, hace_s: float = 100) -> None:
    """AutoCAD abierto hace `hace_s` segundos, y nextbrick.lsp cargado ahora."""
    s.reloj["desde"] = time.time() - hace_s
    s.puente.ruta("lisp.txt").write_text("nextbrick.lsp cargado\n")


def nativo(lote: str = LOTE, regimen: str = "general", pos: Posicion | None = None):
    return evaluar(cargar_datos(), VIT, lote, regimen=regimen, posicion=pos)


# --------------------------------------------------------------------------- los tres estados


def test_cerrado_abre_un_dxf_con_la_lamina(ab):
    st, h, r = get(ab, enlace())
    assert st == 200 and h["content-type"].startswith("application/json")
    assert r["ok"] and r["estado_autocad"] == "cerrado" and r["accion"] == "abierto"
    assert r["instruccion"] == "Abriendo AutoCAD con la lámina ya dibujada"
    ruta = Path(r["archivo"])
    assert ab.grabador.abiertos == [ruta] and ruta.parent == ab.puente.carpeta / "abrir" and ruta.exists()
    assert re.fullmatch(r"nextbrick-el-quisco-01-general-[0-9a-f-]+\.dxf", ruta.name)
    # el pedido queda pendiente, con la nota para nextbrick.lsp (hora, id, nombre del DXF)
    assert pendiente_lsp(ab) == ["dibujar", r["pendiente_id"], VIT, LOTE, "general"]
    hora, id_, nombre = ab.puente.ruta("abrir.txt").read_text().split()
    assert (id_, nombre) == (r["pendiente_id"], ruta.name) and abs(float(hora) - float(P.hora_cdate())) < 0.0002
    ev = nativo()
    assert (r["veredicto"], r["veredicto_txt"], r["vit_nombre"]) == (ev.veredicto, "Cabe", "Pequeño Condominio 3 pisos")
    assert get(ab, f"/autocad/pendiente/{r['pendiente_id']}")[2]["estado"] == "pendiente"


def test_el_dxf_es_la_lamina_del_motor_con_el_estado_de_nextbrick(ab):
    r = get(ab, enlace(regimen="art_6_2_9"))[2]
    doc = ezdxf.readfile(r["archivo"])
    ev = nativo(regimen="art_6_2_9")
    e = ev.emplazamiento
    otro = nativo(regimen="general", pos=Posicion(e.origen[0], e.origen[1], e.rotacion_grados))
    motor = exportar_dxf(ev, otro=otro)  # la misma lámina que baja la web

    def cuenta(d):
        return collections.Counter((x.dxftype(), x.dxf.layer) for x in d.modelspace())

    assert cuenta(doc) == cuenta(motor)
    assert sorted(t.dxf.text for t in doc.modelspace().query("TEXT")) == \
        sorted(t.dxf.text for t in motor.modelspace().query("TEXT"))
    # lo que nextbrick.lsp guarda al dibujar, ya en el archivo
    estado = dict(t.value.split("=", 1) for t in doc.rootdict.get("NEXTBRICK").tags if t.code == 1)
    v = ev.verificacion
    assert {k: estado[k] for k in ("vit", "lote", "regimen", "frente", "nv", "veredicto")} == {
        "vit": VIT, "lote": LOTE, "regimen": "art_6_2_9", "frente": str(v.lote.frente_arista),
        "nv": str(len(v.vit.huella)), "veredicto": ev.veredicto}
    z = [float(x) for x in estado["zona"].strip("()").split()]
    assert len(z) == 4 and z[0] < z[2] and z[1] < z[3]
    huella = [x for x in doc.modelspace().query("LWPOLYLINE") if x.dxf.layer == "NB-HUELLA"]
    assert len(huella) == 1 and huella[0].has_xdata("NEXTBRICK")
    grupo = doc.groups.get("NB_VIVIENDA")
    assert grupo is not None and huella[0] in list(grupo)
    assert all(x.dxf.layer == "NB-HUELLA" for x in grupo)
    assert [t.value for t in doc.rootdict.get("NEXTBRICK_DETALLE").tags if t.code == 1]
    assert doc.header["$INSUNITS"] == 6 and doc.header["$LWDISPLAY"] == 1


def test_cargado_deja_el_pedido_para_nbrun(ab):
    cargado(ab)
    r = get(ab, enlace())[2]
    assert (r["estado_autocad"], r["accion"], r["instruccion"]) == ("cargado", "pendiente", "Escribe NBRUN en AutoCAD")
    assert r["archivo"] is None and not ab.grabador.abiertos and not ab.puente.ruta("abrir.txt").exists()
    assert pendiente_lsp(ab) == ["dibujar", r["pendiente_id"], VIT, LOTE, "general"]


def test_autocad_abierto_sin_nextbrick_abre_la_lamina(ab):
    """lisp.txt de una sesión anterior de AutoCAD no cuenta: AutoCAD está abierto sin NextBrick y se abre la lámina
    (llega dibujada); lo que hay que hacer dice APPLOAD, nunca NBRUN."""
    cargado(ab, hace_s=100)
    os.utime(ab.puente.ruta("lisp.txt"), (time.time() - 3600, time.time() - 3600))
    r = get(ab, enlace())[2]
    assert r["estado_autocad"] == "abierto_sin_nextbrick" and r["accion"] == "abierto"
    assert len(ab.grabador.abiertos) == 1 and "APPLOAD" in r["que_hacer"] and "NBRUN" not in r["que_hacer"]
    e = get(ab, "/autocad/estado")[2]
    assert (e["estado_autocad"], e["autocad_cargado"]) == ("abierto_sin_nextbrick", False)
    assert "APPLOAD" in e["que_hacer"] and "NBRUN" not in e["que_hacer"]


def test_un_comando_nb_reciente_tambien_cuenta_como_cargado(ab):
    """latido-lisp.txt (cada comando NB*) dice que NextBrick sigue cargado aunque lisp.txt sea viejo."""
    cargado(ab, hace_s=100)
    os.utime(ab.puente.ruta("lisp.txt"), (time.time() - 3600, time.time() - 3600))
    ab.puente.ruta("latido-lisp.txt").write_text("hora=1\nversion=1.3\ndibujo=Casa.dwg\n")
    e = get(ab, "/autocad/estado")[2]
    assert (e["estado_autocad"], e["autocad_cargado"], e["dibujo_nextbrick"]) == ("cargado", True, "Casa.dwg")


def test_autocad_cerrado_no_esta_cargado_aunque_haya_lisp_txt(ab):
    """Con AutoCAD cerrado, autocad_cargado es falso aunque quede lisp.txt de la sesión anterior."""
    cargado(ab)
    ab.reloj["desde"] = None
    e = get(ab, "/autocad/estado")[2]
    assert (e["estado_autocad"], e["autocad_cargado"], e["dibujo_nextbrick"]) == ("cerrado", False, None)
    assert "cerrado" in e["que_hacer"] and "NBRUN" not in e["que_hacer"]


def test_escuchando_lo_dibuja_solo(ab):
    escuchando(ab)
    r = get(ab, enlace(lote="lo-barnechea-02"))[2]
    assert r["estado_autocad"] == "escuchando" and r["accion"] == "pendiente"
    assert "NBESCUCHA" in r["instruccion"] and not ab.grabador.abiertos
    assert pendiente_lsp(ab) == ["dibujar", r["pendiente_id"], VIT, "lo-barnechea-02", "general"]


def test_cargado_manual_dice_nbrun(ab):
    cargado(ab)
    r = get(ab, enlace())[2]
    assert (r["estado_autocad"], r["accion"]) == ("cargado", "pendiente") and r["instruccion"] == "Escribe NBRUN en AutoCAD"
    assert not ab.grabador.abiertos


def test_si_autocad_no_se_puede_abrir_lo_dice_y_deja_el_archivo(ab):
    ab.abridor = Grabador("No encontré AutoCAD en /Applications/Autodesk: ábralo y abra el archivo a mano.")
    r = get(ab, enlace())[2]
    assert r["ok"] and r["accion"] == "error_al_abrir"
    assert r["instruccion"].startswith("No encontré AutoCAD") and r["archivo"] in r["instruccion"]
    assert Path(r["archivo"]).exists()


def test_con_posicion_y_un_nuevo_dxf_por_pedido(ab):
    auto = nativo().emplazamiento
    pos = f"{auto.origen[0] - 4:.4f},{auto.origen[1]:.4f},{auto.rotacion_grados:g}"
    r = get(ab, enlace(posicion=pos))[2]
    assert r["veredicto"] == "no_cabe"
    assert pendiente_lsp(ab)[5:] == [f"{auto.origen[0] - 4:.4f}", f"{auto.origen[1]:.4f}", f"{auto.rotacion_grados:.4f}"]
    r2 = get(ab, enlace())[2]
    assert r2["archivo"] != r["archivo"] and Path(r["archivo"]).exists()  # el que AutoCAD tiene abierto no se pisa


def test_se_guardan_solo_los_ultimos_dxf(ab):
    lotes = [x for x in cargar_datos().lotes()][:4]
    for k in range(AB.GUARDAR_DXF + 2):
        get(ab, enlace(lote=lotes[k % len(lotes)], regimen=("general", "art_6_2_9")[k % 2]))
        ab._ultimo_abrir = None  # sin esperar los 3 s
    assert len(list((ab.puente.carpeta / "abrir").glob("*.dxf"))) == AB.GUARDAR_DXF


# --------------------------------------------------------------------------- validación y seguridad


@pytest.mark.parametrize("ruta, error", [
    ("/autocad/abrir?vit=no-existe&lote=el-quisco-01", "VIT desconocida"),
    ("/autocad/abrir?vit=baumax-pequeno-condominio-3p&lote=../../etc/passwd", "Lote desconocido"),
    ("/autocad/abrir?vit=baumax-pequeno-condominio-3p", "Lote desconocido"),
    ("/autocad/abrir?vit=baumax-pequeno-condominio-3p&lote=el-quisco-01&regimen=otro", "Régimen desconocido"),
    ("/autocad/abrir?vit=baumax-pequeno-condominio-3p&lote=el-quisco-01&archivo=/tmp/x.dxf", "Parámetro desconocido"),
    ("/autocad/abrir?vit=a&vit=baumax-pequeno-condominio-3p&lote=el-quisco-01", "viene dos veces"),
    ("/autocad/abrir?vit=baumax-pequeno-condominio-3p&lote=el-quisco-01&posicion=1,2", "x,y,giro"),
    ("/autocad/abrir?vit=baumax-pequeno-condominio-3p&lote=el-quisco-01&posicion=1,2,nan", "no finitos"),
])
def test_enlaces_invalidos(ab, ruta, error):
    st, _, r = get(ab, ruta)
    assert st == 400 and r["ok"] is False and error in r["error"]
    assert pendiente_lsp(ab) is None and not ab.grabador.abiertos and not (ab.puente.carpeta / "abrir").exists()


def test_enlace_invalido_en_el_navegador_es_una_pagina(ab):
    st, h, texto = get(ab, "/autocad/abrir?vit=x&lote=y", aceptar="text/html")
    assert st == 400 and h["content-type"].startswith("text/html") and "VIT desconocida" in texto
    st, h, texto = get(ab, "/autocad/abrir?vit=x&lote=y&archivo=<script>", aceptar="text/html")
    assert st == 400 and h["content-type"].startswith("text/html") and "Parámetro desconocido: archivo" in texto
    assert "<script>" not in texto
    st, h, r = get(ab, "/autocad/abrir?vit=x&formato=json", aceptar="text/html")
    assert st == 400 and r["ok"] is False


def test_licitacion_y_preset_se_aceptan_y_se_dice_que_no_se_usan(ab):
    r = get(ab, enlace(licitacion="1234-56-LE26", preset="rapido"))[2]
    assert r["ok"] and "todavía no los usa" in r["nota"]


def test_el_mismo_enlace_dos_veces_seguidas_cuenta_una(ab):
    r1 = get(ab, enlace())[2]
    r2 = get(ab, enlace())[2]
    assert r2["repetido"] is True and r2["pendiente_id"] == r1["pendiente_id"] and len(ab.grabador.abiertos) == 1
    r3 = get(ab, enlace(regimen="art_6_2_9"))[2]  # otro enlace: sí
    assert r3["pendiente_id"] != r1["pendiente_id"] and len(ab.grabador.abiertos) == 2
    ab._ultimo_abrir = (ab._ultimo_abrir[0], time.time() - AB.REPETIDO_S - 0.1, ab._ultimo_abrir[2])
    r4 = get(ab, enlace(regimen="art_6_2_9"))[2]  # pasados los 3 s: otra vez
    assert r4["pendiente_id"] != r3["pendiente_id"] and len(ab.grabador.abiertos) == 3


def test_no_se_dispara_como_imagen_ni_desde_otro_origen(ab):
    assert get(ab, enlace(), cabeceras={"Sec-Fetch-Dest": "image"})[0] == 403
    assert get(ab, enlace(), cabeceras={"Sec-Fetch-Dest": "script"})[0] == 403
    assert get(ab, enlace(), cabeceras={"Origin": "https://evil.example"})[0] == 403
    assert get(ab, enlace(), cabeceras={"Host": "evil.example"})[0] == 403
    assert pendiente_lsp(ab) is None and not ab.grabador.abiertos
    assert get(ab, enlace(), cabeceras={"Sec-Fetch-Dest": "document", "Sec-Fetch-Site": "cross-site"})[0] == 200


# --------------------------------------------------------------------------- la página


def test_pagina_html_en_castellano_que_sigue_el_pedido(ab):
    st, h, texto = get(ab, enlace(), aceptar="text/html,application/xhtml+xml,*/*;q=0.8")
    assert st == 200 and h["content-type"].startswith("text/html") and h["cache-control"] == "no-store"
    assert "default-src 'none'" in h["content-security-policy"] and h["x-frame-options"] == "DENY"
    assert "Enviado a AutoCAD: Pequeño Condominio 3 pisos en " in texto and "· CABE</h1>" in texto
    assert "Abriendo AutoCAD con la lámina ya dibujada" in texto and "abre el archivo a mano" in texto
    assert "/autocad/pendiente/" in texto and "Ya está dibujado" in texto
    pid = json.loads(re.search(r'<script type="application/json" id=nb>(.*?)</script>', texto).group(1))["id"]
    assert pid == pendiente_lsp(ab)[1]
    assert f"/autocad/abrir?vit={VIT}&amp;lote={LOTE}&amp;regimen=general" in texto  # el enlace para copiar
    assert "Volver" not in texto


def test_formato_json_manda_sobre_accept(ab):
    st, h, r = get(ab, enlace(formato="json"), aceptar="text/html")
    assert h["content-type"].startswith("application/json") and r["ok"]


@pytest.mark.parametrize("volver, hay", [
    (f"{VERCEL}/recorrido?paso=3", True),
    ("http://localhost:3000/galeria", True),
    ("http://127.0.0.1:8000/", True),
    ("https://evil.example/", False),
    ("javascript:alert(1)", False),
    ("http://localhost.evil.example/", False),
    ("https://user@nextbrick-tawny.vercel.app/", False),
    ("null", False),
    ("file:///etc/passwd", False),
])
def test_volver_solo_a_origenes_permitidos(ab, volver, hay):
    texto = get(ab, enlace(volver=volver), aceptar="text/html")[2]
    assert ("← Volver" in texto) is hay
    if hay:
        assert f'href="{volver}"' in texto
    ab._ultimo_abrir = None


def test_post_abrir_con_el_cuerpo_de_dibujar(ab):
    escuchando(ab)
    st, r = post(ab, "/autocad/abrir", {"vit": VIT, "lote": LOTE, "regimen": "general"}, origen=VERCEL)
    assert st == 200 and r["estado_autocad"] == "escuchando" and r["pendiente_id"]
    st, r = post(ab, "/autocad/abrir", {"vit": VIT, "lote": LOTE, "volver": "x"})
    assert st == 400 and "Campos desconocidos" in r["error"]
    st, r = post(ab, "/autocad/abrir", {"vit": VIT, "lote": LOTE}, origen="https://evil.example")
    assert st == 403


# --------------------------------------------------------------------------- AutoCAD en este Mac (sin abrirlo)


def test_autocad_desde_lee_ps_y_no_confunde_accoreconsole(monkeypatch):
    salida = ("Sat Dec 19 08:00:00 2026     /Applications/Autodesk/AutoCAD 2027/AutoCAD 2027.app/Contents/Helpers/"
              "AcCoreConsole.app/Contents/MacOS/AcCoreConsole /s x.scr\n"
              "Sat Dec 19 09:30:15 2026     /Applications/Autodesk/AutoCAD 2027/AutoCAD 2027.app/Contents/MacOS/AutoCAD\n"
              "Sat Dec 19 07:00:00 2026     /usr/bin/python3 algo\n")
    monkeypatch.setattr(AB.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, salida, ""))
    assert AB.autocad_desde() == time.mktime(time.strptime("Sat Dec 19 09:30:15 2026", "%a %b %d %H:%M:%S %Y"))
    monkeypatch.setattr(AB.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, salida.split("\n")[0], ""))
    assert AB.autocad_desde() is None


def test_la_app_de_autocad_se_puede_indicar(monkeypatch, tmp_path):
    monkeypatch.setenv("NEXTBRICK_AUTOCAD_APP", str(tmp_path / "Mi AutoCAD.app"))
    assert AB.buscar_autocad() == tmp_path / "Mi AutoCAD.app"
    # si no existe, se dice claro (y no se llama a open)
    assert AB.abrir_con_autocad(tmp_path / "x.dxf").startswith(f"No encontré AutoCAD donde me dijeron: {tmp_path}")
    (tmp_path / "Mi AutoCAD.app").mkdir()
    llamadas = []
    monkeypatch.setattr(AB.subprocess, "run",
                        lambda args, **k: llamadas.append(args) or subprocess.CompletedProcess(args, 0, "", ""))
    assert AB.abrir_con_autocad(tmp_path / "x.dxf") is None
    assert llamadas == [["open", "-a", str(tmp_path / "Mi AutoCAD.app"), str(tmp_path / "x.dxf")]]
    monkeypatch.setattr(AB.subprocess, "run", lambda args, **k: subprocess.CompletedProcess(args, 1, "", "no app"))
    assert "macOS no pudo abrir AutoCAD: no app" in AB.abrir_con_autocad(tmp_path / "x.dxf")


def test_la_app_por_omision_es_la_version_mas_nueva(monkeypatch, tmp_path):
    monkeypatch.delenv("NEXTBRICK_AUTOCAD_APP", raising=False)
    monkeypatch.setattr(AB.Path, "home", lambda: tmp_path)
    for v in ("2026", "2027", "2025"):
        (tmp_path / "Applications" / "Autodesk" / f"AutoCAD {v}" / f"AutoCAD {v}.app").mkdir(parents=True)
    real = Path("/Applications/Autodesk")
    encontrada = AB.buscar_autocad()
    assert encontrada is not None and encontrada.name.startswith("AutoCAD 20")
    if not real.exists():
        assert encontrada == tmp_path / "Applications/Autodesk/AutoCAD 2027/AutoCAD 2027.app"


def test_autocad_fuera_de_applications_autodesk(monkeypatch, tmp_path):
    """Instalado en otra parte: /Applications/AutoCAD 2027.app directo, o donde lo encuentre Spotlight (mdfind)."""
    monkeypatch.delenv("NEXTBRICK_AUTOCAD_APP", raising=False)
    apps = tmp_path / "Applications"
    (apps / "AutoCAD 2027.app").mkdir(parents=True)
    assert AB.buscar_autocad(mdfind=lambda: [], raices=(apps,)) == apps / "AutoCAD 2027.app"
    (apps / "AutoCAD 2027.app").rmdir()
    otra = tmp_path / "Datos" / "Autodesk" / "AutoCAD 2028" / "AutoCAD 2028.app"
    otra.mkdir(parents=True)
    raro = tmp_path / "Datos" / "Remove AutoCAD 2028.app"
    raro.mkdir(parents=True)
    assert AB.buscar_autocad(mdfind=lambda: [str(raro), str(otra), "/no/existe/AutoCAD 2029.app"],
                             raices=(apps,)) == otra
    assert AB.buscar_autocad(mdfind=lambda: [], raices=(apps,)) is None


def test_sin_autocad_lo_dice_claro(monkeypatch, tmp_path):
    monkeypatch.setattr(AB, "buscar_autocad", lambda: None)
    t = AB.abrir_con_autocad(tmp_path / "x.dxf")
    assert t.startswith("No encontré AutoCAD en este Mac") and "NEXTBRICK_AUTOCAD_APP" in t and "usted" not in t


def test_mdfind_solo_lee_spotlight(monkeypatch):
    llamadas = []
    monkeypatch.setattr(AB.subprocess, "run", lambda args, **k: llamadas.append(args) or subprocess.CompletedProcess(
        args, 0, "/Apps/AutoCAD 2027.app\n\n", ""))
    assert AB._mdfind() == ["/Apps/AutoCAD 2027.app"]
    assert llamadas[0][0] == "mdfind" and "com.autodesk.AutoCAD" in llamadas[0][1]
