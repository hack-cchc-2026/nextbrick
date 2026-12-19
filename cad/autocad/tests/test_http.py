"""Servidor HTTP local del puente (servidor_local.py): contrato, CORS, validación y modo teclas (simulado).

El servidor corre en este mismo proceso, en un puerto libre y con su propia carpeta de intercambio: nunca el
8765 ni ~/nextbrick-cad del puente de la demo.
"""

from __future__ import annotations

import http.client
import json
import time

import pytest
from nextbrick_cad.datos import cargar_datos
from nextbrick_cad.motor import evaluar

import puente as P
import servidor_local as SL
import teclas as T
from lector_lisp import leer

VIT = "baumax-pequeno-condominio-3p"
VERCEL = "https://nextbrick-tawny.vercel.app"


@pytest.fixture
def srv(tmp_path):
    pu = P.Puente(tmp_path / "ipc", cargar_datos(), registro=lambda s: None, colores=False)
    pu.preparar()
    s = SL.iniciar(pu, 0)
    yield s
    s.shutdown()
    s.server_close()


def pedir(s, metodo: str, ruta: str, cuerpo=None, *, origen: str | None = None, cabeceras: dict | None = None,
          crudo: bytes | None = None):
    c = http.client.HTTPConnection("127.0.0.1", s.server_address[1], timeout=5)
    h = dict(cabeceras or {})
    if origen is not None:
        h["Origin"] = origen
    datos = crudo if crudo is not None else (None if cuerpo is None else json.dumps(cuerpo).encode())
    if datos is not None:
        h.setdefault("Content-Type", "application/json")
    c.request(metodo, ruta, body=datos, headers=h)
    r = c.getresponse()
    texto = r.read()
    c.close()
    return r.status, {k.lower(): v for k, v in r.getheaders()}, (json.loads(texto) if texto else None)


def pendiente_lsp(s) -> list | None:
    ruta = s.puente.ruta("pendiente.lsp")
    return leer(ruta.read_text(encoding="utf-8"))[0] if ruta.exists() else None


# --------------------------------------------------------------------------- contrato


def test_solo_escucha_en_127_0_0_1(srv):
    assert srv.server_address[0] == "127.0.0.1"


def test_estado_sin_autocad(srv):
    st, h, r = pedir(srv, "GET", "/autocad/estado")
    assert st == 200 and h["content-type"].startswith("application/json")
    assert r["ok"] is True and r["puente"] is True and r["autocad_cargado"] is False
    assert r["ultimo"] is None and r["modo"] == "manual" and r["escuchando"] is False and r["pendiente"] is None


def test_dibujar_deja_el_mismo_pendiente_que_el_mcp(srv):
    st, _, r = pedir(srv, "POST", "/autocad/dibujar", {"vit": VIT, "lote": "el-quisco-01"}, origen=VERCEL)
    assert st == 200 and r["ok"] is True and r["modo"] == "manual"
    assert r["instruccion"] == "Escribe NBRUN en AutoCAD"
    assert pendiente_lsp(srv) == ["dibujar", r["pendiente_id"], VIT, "el-quisco-01", "general"]
    _, _, e = pedir(srv, "GET", f"/autocad/pendiente/{r['pendiente_id']}")
    assert e["estado"] == "pendiente" and e["resultado"] is None
    assert pedir(srv, "GET", "/autocad/estado")[2]["pendiente"] == r["pendiente_id"]


def test_dibujar_con_posicion_y_regimen(srv):
    cuerpo = {"vit": VIT, "lote": "lo-barnechea-02", "regimen": "art_6_2_9",
              "posicion": {"x": 7, "y": 9.5, "rotacion_grados": 90}}
    st, _, r = pedir(srv, "POST", "/autocad/dibujar", cuerpo)
    assert st == 200
    assert pendiente_lsp(srv) == ["dibujar", r["pendiente_id"], VIT, "lo-barnechea-02", "art_6_2_9",
                                  "7.0000", "9.5000", "90.0000"]


def test_verificar_sin_cuerpo(srv):
    st, _, r = pedir(srv, "POST", "/autocad/verificar")
    assert st == 200 and r["ok"] and r["instruccion"] == "Escribe NBRUN en AutoCAD"
    assert pendiente_lsp(srv) == ["verificar", r["pendiente_id"]]


def test_de_pendiente_a_dibujado(srv):
    """La vuelta completa sin AutoCAD: lo que haría NBRUN (pedido con «pendiente») y su hecho-*.txt."""
    pu = srv.puente
    _, _, r = pedir(srv, "POST", "/autocad/dibujar", {"vit": VIT, "lote": "el-quisco-01"})
    pid = r["pendiente_id"]
    (pu.carpeta / "req-x1.json").write_text(json.dumps({"accion": "dibujar", "vit": VIT, "lote": "el-quisco-01",
                                                         "regimen": "general", "pendiente": pid}))
    pu.una_vuelta()
    _, _, e = pedir(srv, "GET", f"/autocad/pendiente/{pid}")
    assert e["estado"] == "pendiente" and e["resultado"]["veredicto"] == "cabe"  # calculado, falta dibujarlo
    (pu.carpeta / "hecho-x1.txt").write_text("ok 160 0 0 0")
    pu.una_vuelta()
    _, _, e = pedir(srv, "GET", f"/autocad/pendiente/{pid}")
    assert e["estado"] == "dibujado" and e["error"] is None
    _, _, st = pedir(srv, "GET", "/autocad/estado")
    u = st["ultimo"]
    assert (u["vit"], u["lote"], u["regimen"], u["veredicto"]) == (VIT, "el-quisco-01", "general", "cabe")
    assert u["veredicto_txt"] == "Cabe" and u["hora"] and u["dibujado"] is True and st["autocad_cargado"] is False


def test_lo_que_verifica_autocad_vuelve_a_la_app(srv):
    """Después de NBVERIFICA (la casa movida a mano), `ultimo` dice lo que AutoCAD muestra ahora."""
    pu = srv.puente
    d = cargar_datos()
    h = [[x - 4.0, y] for x, y in list(evaluar(d, VIT, "el-quisco-01").emplazamiento.huella.exterior.coords)[:-1]]
    (pu.carpeta / "req-v1.json").write_text(json.dumps({
        "accion": "verificar", "vit": VIT, "lote": "el-quisco-01", "regimen": "general", "frente_arista": 0,
        "lote_poligono": [list(p) for p in d.lote("el-quisco-01").poligono], "huella": h, "huella_marcada": True}))
    pu.una_vuelta()
    u = pedir(srv, "GET", "/autocad/estado")[2]["ultimo"]
    assert u["veredicto"] == "no_cabe" and u["accion"] == "verificar" and u["no_cumple"]


def test_pedido_reemplazado_y_desconocido(srv):
    _, _, a = pedir(srv, "POST", "/autocad/dibujar", {"vit": VIT, "lote": "el-quisco-01"})
    _, _, b = pedir(srv, "POST", "/autocad/dibujar", {"vit": VIT, "lote": "lo-barnechea-02"})
    ea = pedir(srv, "GET", f"/autocad/pendiente/{a['pendiente_id']}")[2]
    assert ea["estado"] == "error" and "reemplaz" in ea["error"]
    assert pedir(srv, "GET", f"/autocad/pendiente/{b['pendiente_id']}")[2]["estado"] == "pendiente"
    assert pedir(srv, "GET", "/autocad/pendiente/20990101-000000-abcdef")[0] == 404
    assert pedir(srv, "GET", "/autocad/pendiente/..%2F..%2Fetc")[0] == 400


def test_error_del_motor_llega_al_pedido(srv):
    pu = srv.puente
    _, _, r = pedir(srv, "POST", "/autocad/verificar")
    (pu.carpeta / "req-e1.json").write_text(json.dumps({"accion": "verificar", "pendiente": r["pendiente_id"]}))
    pu.una_vuelta()
    e = pedir(srv, "GET", f"/autocad/pendiente/{r['pendiente_id']}")[2]
    assert e["estado"] == "error" and e["error"]


# --------------------------------------------------------------------------- validación


@pytest.mark.parametrize("cuerpo", [
    {"vit": "no-existe", "lote": "el-quisco-01"},
    {"vit": VIT, "lote": "../../etc/passwd"},
    {"vit": VIT},
    {"vit": VIT, "lote": "el-quisco-01", "regimen": "otro"},
    {"vit": VIT, "lote": "el-quisco-01", "posicion": {"x": "nan", "y": 0}},
    {"vit": VIT, "lote": "el-quisco-01", "posicion": {"y": 0}},
    {"vit": VIT, "lote": "el-quisco-01", "archivo": "/tmp/x.dxf"},
    {"vit": ["a"], "lote": "el-quisco-01"},
])
def test_rechaza_lo_que_no_esta_en_el_catalogo(srv, cuerpo):
    st, _, r = pedir(srv, "POST", "/autocad/dibujar", cuerpo)
    assert st == 400 and r["ok"] is False and r["error"]
    assert pendiente_lsp(srv) is None  # sin efectos


def test_rechaza_cuerpos_raros(srv):
    assert pedir(srv, "POST", "/autocad/dibujar", crudo=b"no es json")[0] == 400
    assert pedir(srv, "POST", "/autocad/dibujar", crudo=b"[1, 2]")[0] == 400
    assert pedir(srv, "POST", "/autocad/dibujar", crudo=b'{"vit": "x"}',
                 cabeceras={"Content-Type": "text/plain"})[0] == 400
    assert pedir(srv, "POST", "/autocad/dibujar", crudo=b"{" + b" " * 5000 + b"}")[0] == 413
    assert pedir(srv, "POST", "/autocad/verificar", {"vit": VIT})[0] == 400
    assert pedir(srv, "GET", "/autocad/dibujar")[0] == 405
    assert pedir(srv, "GET", "/")[0] == 404
    assert pedir(srv, "GET", "/autocad/../../etc/passwd")[0] == 404
    assert pendiente_lsp(srv) is None


# --------------------------------------------------------------------------- CORS y red privada


@pytest.mark.parametrize("origen", [VERCEL, "http://localhost:3000", "http://127.0.0.1:5173", "http://localhost",
                                    "null"])
def test_origenes_permitidos(srv, origen):
    st, h, _ = pedir(srv, "GET", "/autocad/estado", origen=origen)
    assert st == 200 and h["access-control-allow-origin"] == origen and "Origin" in h["vary"]


@pytest.mark.parametrize("origen", ["https://evil.example", "http://localhost.evil.example", "https://localhost:3000",
                                    "http://192.168.1.5:3000", "https://nextbrick-tawny.vercel.app.evil.example"])
def test_origenes_rechazados_sin_efectos(srv, origen):
    st, h, r = pedir(srv, "POST", "/autocad/dibujar", {"vit": VIT, "lote": "el-quisco-01"}, origen=origen)
    assert st == 403 and "access-control-allow-origin" not in h and r["ok"] is False
    assert pendiente_lsp(srv) is None
    assert pedir(srv, "OPTIONS", "/autocad/dibujar", origen=origen)[0] == 403


def test_preflight_con_red_privada(srv):
    st, h, _ = pedir(srv, "OPTIONS", "/autocad/dibujar", origen=VERCEL, cabeceras={
        "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type",
        "Access-Control-Request-Private-Network": "true"})
    assert st == 204
    assert h["access-control-allow-origin"] == VERCEL
    assert "POST" in h["access-control-allow-methods"] and "Content-Type" in h["access-control-allow-headers"]
    assert h["access-control-allow-private-network"] == "true"
    st, h, _ = pedir(srv, "OPTIONS", "/autocad/estado", origen="http://localhost:3000")
    assert st == 204 and "access-control-allow-private-network" not in h  # solo si el navegador lo pide


def test_host_ajeno_se_rechaza(srv):
    """Contra el «DNS rebinding»: una página de otro dominio que resuelve a 127.0.0.1 trae otro Host."""
    st, _, _ = pedir(srv, "GET", "/autocad/estado", cabeceras={"Host": "evil.example:8765"})
    assert st == 403
    st, _, _ = pedir(srv, "GET", "/autocad/estado", cabeceras={"Host": f"localhost:{srv.server_address[1]}"})
    assert st == 200


# --------------------------------------------------------------------------- modo teclas (osascript simulado)


class _Llamadas:
    def __init__(self, rc=0, err=""):
        self.args: list = []
        self.rc, self.err = rc, err

    def __call__(self, args, **kw):
        self.args.append(args)
        return type("R", (), {"returncode": self.rc, "stderr": self.err, "stdout": ""})()


def test_modo_teclas_escribe_nbrun(srv, monkeypatch):
    llamadas = _Llamadas()
    monkeypatch.setattr(T.subprocess, "run", llamadas)
    srv.teclas = True
    st, _, r = pedir(srv, "POST", "/autocad/dibujar", {"vit": VIT, "lote": "el-quisco-01"})
    assert st == 200 and r["modo"] == "teclas" and "NBRUN" in r["instruccion"]
    assert llamadas.args == [["osascript", "-e", T.TECLEAR, T.APP_ID, "NBRUN"]]
    assert pedir(srv, "GET", "/autocad/estado")[2]["modo"] == "teclas"


def test_modo_teclas_sin_permiso_cae_a_manual(srv, monkeypatch):
    monkeypatch.setattr(T.subprocess, "run", _Llamadas(rc=1, err="not allowed assistive access (-1719)"))
    srv.teclas = True
    _, _, r = pedir(srv, "POST", "/autocad/dibujar", {"vit": VIT, "lote": "el-quisco-01"})
    assert r["instruccion"].startswith("Escribe NBRUN en AutoCAD (") and "Accesibilidad" in r["instruccion"]


def test_manual_y_escucha_no_tocan_autocad(srv, monkeypatch):
    llamadas = _Llamadas()
    monkeypatch.setattr(T.subprocess, "run", llamadas)
    pedir(srv, "POST", "/autocad/dibujar", {"vit": VIT, "lote": "el-quisco-01"})  # manual
    srv.teclas = True
    srv.puente.ruta("escucha.txt").write_text("escuchando")  # AutoCAD en NBESCUCHA: no hace falta teclear
    _, _, r = pedir(srv, "POST", "/autocad/dibujar", {"vit": VIT, "lote": "el-quisco-01"})
    assert llamadas.args == [] and "NBESCUCHA" in r["instruccion"]
    st = pedir(srv, "GET", "/autocad/estado")[2]
    assert st["escuchando"] is True and st["autocad_cargado"] is True


def test_escucha_vieja_no_cuenta(srv):
    import os

    ruta = srv.puente.ruta("escucha.txt")
    ruta.write_text("escuchando")
    viejo = time.time() - 30
    os.utime(ruta, (viejo, viejo))
    assert pedir(srv, "GET", "/autocad/estado")[2]["escuchando"] is False


def test_teclas_apagado_por_defecto(monkeypatch):
    monkeypatch.delenv("NEXTBRICK_AUTOCAD_TECLAS", raising=False)
    assert T.activado() is False
    monkeypatch.setenv("NEXTBRICK_AUTOCAD_TECLAS", "1")
    assert T.activado() is True


def test_el_puente_sin_http_ni_teclas_por_defecto(monkeypatch):
    """`puente.py` abre el servidor en 8765 salvo --sin-http, y el modo teclas solo con --teclas."""
    abiertos = []

    def iniciar(p, puerto, teclas):
        abiertos.append((puerto, teclas))
        raise OSError(48, "Address already in use")

    monkeypatch.setattr(SL, "iniciar", iniciar)
    monkeypatch.setattr(P.Puente, "bucle", lambda self, intervalo=0.1, parar=None: None)
    monkeypatch.delenv("NEXTBRICK_AUTOCAD_TECLAS", raising=False)
    import tempfile

    with tempfile.TemporaryDirectory() as c:
        assert P.main(["--carpeta", c]) == 0
        assert P.main(["--carpeta", c, "--puerto", "9999", "--teclas"]) == 0
        assert P.main(["--carpeta", c, "--sin-http"]) == 0
    assert abiertos == [(8765, False), (9999, True)]


# --------------------------------------------------------------------------- el cliente de la galería


def test_leeme_trae_el_cliente_de_referencia():
    from pathlib import Path

    from nextbrick_cad.galeria import CLIENTE_AUTOCAD_JS

    leeme = (Path(SL.__file__).with_name("LEEME.md")).read_text(encoding="utf-8")
    assert CLIENTE_AUTOCAD_JS.strip() in leeme
    for ruta in ("/autocad/estado", "/autocad/dibujar", "/autocad/verificar", "/autocad/mover", "/autocad/pendiente/"):
        assert ruta in CLIENTE_AUTOCAD_JS and ruta in leeme
    assert "http://127.0.0.1:8765" in CLIENTE_AUTOCAD_JS and "NB_AUTOCAD_URL" in CLIENTE_AUTOCAD_JS


def test_galeria_con_boton_de_autocad():
    from nextbrick_cad.galeria import CLIENTE_AUTOCAD_JS, generar_demo

    html = generar_demo(cargar_datos(), modo="api")
    assert 'id="det-autocad"' in html and CLIENTE_AUTOCAD_JS in html
    assert "NBAutoCAD.montar(document.getElementById('det-autocad')" in html
    for txt in ("Abrir en AutoCAD", "puente apagado", "esperando NBRUN", "dibujado: ", "AutoCAD muestra ahora: "):
        assert txt in html
