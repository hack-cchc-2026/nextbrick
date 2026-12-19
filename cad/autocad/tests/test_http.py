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
    """El servidor en un puerto libre, con AutoCAD «abierto y con NextBrick cargado» (inyectado: nunca el real)."""
    pu = P.Puente(tmp_path / "ipc", cargar_datos(), registro=lambda s: None, colores=False)
    pu.preparar()
    reloj = {"desde": time.time() - 60}
    s = SL.iniciar(pu, 0, autocad_desde=lambda: reloj["desde"])
    s.reloj = reloj
    pu.ruta("lisp.txt").write_text(f"nextbrick.lsp {P.version_en_disco()} cargado en Dibujo1.dwg 1\n"
                                    f"version={P.version_en_disco()}\ndibujo=Dibujo1.dwg\n")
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
    srv.reloj["desde"] = None  # AutoCAD cerrado (lisp.txt de antes no cuenta)
    st, h, r = pedir(srv, "GET", "/autocad/estado")
    assert st == 200 and h["content-type"].startswith("application/json")
    assert r["ok"] is True and r["puente"] is True and r["autocad_cargado"] is False
    assert r["ultimo"] is None and r["modo"] == "manual" and r["escuchando"] is False and r["pendiente"] is None
    assert r["estado_autocad"] == "cerrado" and r["que_hacer"].startswith("AutoCAD está cerrado")
    assert r["un_clic"] is None and r["version_archivo"] == P.version_en_disco()


def test_estado_cargado(srv):
    r = pedir(srv, "GET", "/autocad/estado")[2]
    assert (r["estado_autocad"], r["autocad_cargado"], r["dibujo_nextbrick"]) == ("cargado", True, "Dibujo1.dwg")
    assert "NBRUN" in r["que_hacer"]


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
    assert u["veredicto_txt"] == "Cabe" and u["hora"] and u["dibujado"] is True and st["autocad_cargado"] is True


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


@pytest.mark.parametrize("origen", [VERCEL, "https://brickies.app", "https://www.brickies.app", "http://localhost:3000", "http://127.0.0.1:5173", "http://localhost",
                                    "null"])
def test_origenes_permitidos(srv, origen):
    st, h, _ = pedir(srv, "GET", "/autocad/estado", origen=origen)
    assert st == 200 and h["access-control-allow-origin"] == origen and "Origin" in h["vary"]


@pytest.mark.parametrize("origen", ["https://evil.example", "http://localhost.evil.example", "https://localhost:3000",
                                    "http://192.168.1.5:3000", "https://nextbrick-tawny.vercel.app.evil.example",
                                    "http://brickies.app", "https://brickies.app.evil.example",
                                    "https://otro.brickies.app"])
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


# --------------------------------------------------------------------------- estados honestos y modo teclas


def test_cerrado_no_dice_nbrun(srv):
    srv.reloj["desde"] = None
    st, _, r = pedir(srv, "POST", "/autocad/dibujar", {"vit": VIT, "lote": "el-quisco-01"})
    assert st == 200 and r["estado_autocad"] == "cerrado" and "NBRUN" in r["instruccion"]
    assert r["instruccion"].startswith("AutoCAD está cerrado: ábrelo") and "Abrir en AutoCAD" not in r["instruccion"]
    _, _, r = pedir(srv, "POST", "/autocad/mover", {"mejor": True})
    assert r["instruccion"].startswith("AutoCAD está cerrado") and "NBRUN" not in r["instruccion"]
    e = pedir(srv, "GET", "/autocad/estado")[2]
    assert (e["estado_autocad"], e["autocad_cargado"]) == ("cerrado", False)


def test_abierto_sin_nextbrick_pide_appload_no_nbrun(srv):
    import os

    viejo = time.time() - 3600
    os.utime(srv.puente.ruta("lisp.txt"), (viejo, viejo))
    _, _, r = pedir(srv, "POST", "/autocad/dibujar", {"vit": VIT, "lote": "el-quisco-01"})
    assert r["estado_autocad"] == "abierto_sin_nextbrick"
    assert r["instruccion"].startswith("Falta cargar NextBrick en AutoCAD: escribe APPLOAD")
    _, _, e = pedir(srv, "GET", f"/autocad/pendiente/{r['pendiente_id']}")
    assert e["paso"] == "esperando" and "APPLOAD" in e["paso_txt"] and "NBRUN" not in e["paso_txt"]


def test_pedidos_iguales_son_uno_solo(srv):
    """La app reenvió seis veces el mismo dibujo en 2 s: queda un pedido, con el mismo id."""
    ids = {pedir(srv, "POST", "/autocad/dibujar", {"vit": VIT, "lote": "el-quisco-01"})[2]["pendiente_id"]
           for _ in range(6)}
    assert len(ids) == 1
    _, _, r = pedir(srv, "POST", "/autocad/dibujar", {"vit": VIT, "lote": "el-quisco-01"})
    assert r["repetido"] is True and r["pendiente_id"] in ids
    _, _, e = pedir(srv, "GET", f"/autocad/pendiente/{r['pendiente_id']}")
    assert e["estado"] == "pendiente"  # no lo reemplazó su propio repetido
    otro = pedir(srv, "POST", "/autocad/dibujar", {"vit": VIT, "lote": "el-quisco-01", "regimen": "art_6_2_9"})[2]
    assert otro["pendiente_id"] not in ids and "repetido" not in otro
    _, _, e = pedir(srv, "GET", f"/autocad/pendiente/{r['pendiente_id']}")
    assert e["estado"] == "error" and "más nuevo" in e["error"]


def test_version_vieja_en_autocad_lo_dice(srv):
    srv.puente.ruta("lisp.txt").write_text("nextbrick.lsp 1.1 cargado en Dibujo1.dwg 46000.5\n")
    e = pedir(srv, "GET", "/autocad/estado")[2]
    assert e["desactualizado"] is True and (e["version_lisp"], e["version_archivo"]) == ("1.1", P.version_en_disco())
    assert e["que_hacer"].startswith("NextBrick en AutoCAD está desactualizado: vuelve a cargarlo con APPLOAD")
    srv.puente.ruta("lisp.txt").write_text(f"nextbrick.lsp {P.version_en_disco()} cargado en X.dwg 1\n")
    assert pedir(srv, "GET", "/autocad/estado")[2]["desactualizado"] is False


class _Escritor:
    def __init__(self, resultado=None):
        self.escritos: list[str] = []
        self.resultado = resultado or T.Resultado(True, "OK", "OK:AXStandardWindow:Dibujo1.dwg")

    def __call__(self, texto: str):
        self.escritos.append(texto)
        return self.resultado


def _teclas(srv, escritor, **kw):
    """Otro servidor sobre la misma carpeta, en modo teclas, con un escritor falso (nunca osascript)."""
    import un_clic as U

    t = U.Tiempos(carga_s=0.3, toma_s=0.1, dibujo_s=0.3, escucha_s=0.3, intervalo=0.02, entre_fallas_s=0)
    s = SL.iniciar(srv.puente, 0, teclas=True, autocad_desde=lambda: srv.reloj["desde"], escritor=escritor,
                   sondeo=lambda: T.Sondeo(True, True, True, "AXStandardWindow", "Dibujo1.dwg", "OK", ""),
                   tiempos=t, **kw)
    return s


def _esperar_paso(s, id_, finales=("dibujado", "error"), segundos=5.0):
    t0 = time.time()
    while time.time() - t0 < segundos:
        _, _, e = pedir(s, "GET", f"/autocad/pendiente/{id_}")
        if e["paso"] in finales:
            return e
        time.sleep(0.02)
    raise AssertionError(f"no llegó a {finales}: {e}")


def test_dibuja_y_suelta_con_nextbrick_al_dia_escribe_nbrun(srv):
    """--dibuja-y-suelta (= --teclas) con NextBrick al día en el dibujo que se ve: escribe NBRUN, lo más corto. Aquí
    nadie toma el pedido (no hay AutoCAD de verdad): entonces carga NextBrick una vez, sin acuse → error, sin más."""
    esc = _Escritor()
    s = _teclas(srv, esc)
    try:
        st, _, r = pedir(s, "POST", "/autocad/dibujar", {"vit": VIT, "lote": "el-quisco-01"})
        assert st == 200 and r["modo"] == "teclas"
        assert r["instruccion"].startswith("Enviado a AutoCAD (dibuja y suelta)") and "queda libre" in r["instruccion"]
        assert "escuchando" not in r["instruccion"]
        e = _esperar_paso(s, r["pendiente_id"])
        assert e["paso"] == "error" and "APPLOAD" in e["paso_txt"] and e["estado"] == "pendiente"
        assert esc.escritos == ["NBRUN", s.saludos.texto_carga]  # NBRUN; sin acuse, una carga; nunca NBESCUCHA
        est = pedir(s, "GET", "/autocad/estado")[2]
        assert est["modo"] == "teclas" and "queda libre" in est["que_hacer"] and "escuchando" not in est["que_hacer"]
    finally:
        s.shutdown()
        s.server_close()


def test_dibuja_y_suelta_con_version_vieja_carga(srv):
    """NextBrick viejo en AutoCAD: no se escribe NBRUN (correría el código viejo): se carga el del disco."""
    srv.puente.ruta("lisp.txt").write_text("nextbrick.lsp 1.1 cargado en Dibujo1.dwg 1\nversion=1.1\ndibujo=Dibujo1.dwg\n")
    esc = _Escritor()
    s = _teclas(srv, esc)
    try:
        _, _, r = pedir(s, "POST", "/autocad/dibujar", {"vit": VIT, "lote": "el-quisco-01"})
        _esperar_paso(s, r["pendiente_id"])
        assert esc.escritos == [s.saludos.texto_carga]
    finally:
        s.shutdown()
        s.server_close()


def test_soltar_autocad(srv):
    """POST /autocad/soltar: deja soltar.txt (nextbrick.lsp deja NBESCUCHA) y dice si AutoCAD escuchaba."""
    st, _, r = pedir(srv, "POST", "/autocad/soltar")
    assert st == 200 and r["ok"] and r["escuchaba"] is False and "ya es tuyo" in r["instruccion"]
    assert srv.puente.ruta("soltar.txt").exists()
    srv.puente.ruta("soltar.txt").unlink()
    srv.puente.ruta("escucha.txt").write_text("escuchando")
    st, _, r = pedir(srv, "POST", "/autocad/soltar")
    assert r["escuchaba"] is True and "deja de escuchar" in r["instruccion"]
    assert srv.puente.ruta("soltar.txt").exists() and not srv.puente.ruta("pendiente.lsp").exists()
    assert pedir(srv, "GET", "/autocad/soltar")[0] == 405


def test_soltar_con_nextbrick_viejo_deja_fin_escucha(srv):
    """Un nextbrick.lsp viejo (1.3) no mira soltar.txt: si no hay un pedido esperando, va además «fin-escucha»."""
    srv.puente.ruta("lisp.txt").write_text("nextbrick.lsp 1.3 cargado en Dibujo1.dwg 1\nversion=1.3\ndibujo=Dibujo1.dwg\n")
    srv.puente.ruta("escucha.txt").write_text("escuchando")
    r = pedir(srv, "POST", "/autocad/soltar")[2]
    assert r["escuchaba"] is True
    assert "fin-escucha" in srv.puente.ruta("pendiente.lsp").read_text()


def test_modo_teclas_sin_permiso_lo_dice(srv):
    esc = _Escritor(T.Resultado(False, "PERMISO", "not allowed assistive access (-1719)"))
    s = _teclas(srv, esc)
    try:
        _, _, r = pedir(s, "POST", "/autocad/dibujar", {"vit": VIT, "lote": "el-quisco-01"})
        e = _esperar_paso(s, r["pendiente_id"])
        # NextBrick ya cargado: el intento era NBRUN, y lo que hay que hacer a mano es escribirlo
        assert e["paso"] == "error" and "Accesibilidad" in e["paso_txt"] and "escribe NBRUN" in e["paso_txt"]
        assert esc.escritos == ["NBRUN"]  # una vez: nunca reintenta solo
    finally:
        s.shutdown()
        s.server_close()


def test_manual_y_escucha_no_tocan_autocad(srv):
    pedir(srv, "POST", "/autocad/dibujar", {"vit": VIT, "lote": "el-quisco-01"})  # manual: el guardia de conftest
    esc = _Escritor()
    s = _teclas(srv, esc)
    try:
        srv.puente.ruta("escucha.txt").write_text("escuchando")  # AutoCAD en NBESCUCHA: no hace falta teclear
        _, _, r = pedir(s, "POST", "/autocad/dibujar", {"vit": VIT, "lote": "el-quisco-02"})
        assert esc.escritos == [] and "NBESCUCHA" in r["instruccion"]
        st = pedir(s, "GET", "/autocad/estado")[2]
        assert st["escuchando"] is True and st["autocad_cargado"] is True and st["estado_autocad"] == "escuchando"
    finally:
        s.shutdown()
        s.server_close()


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
    """`puente.py` abre el servidor en 8765 salvo --sin-http; escribe en AutoCAD solo con --teclas o --un-clic."""
    abiertos = []

    def iniciar(p, puerto, teclas, un_clic=False):
        abiertos.append((puerto, teclas, un_clic))
        raise OSError(48, "Address already in use")

    monkeypatch.setattr(SL, "iniciar", iniciar)
    monkeypatch.setattr(P.Puente, "bucle", lambda self, intervalo=0.1, parar=None: None)
    monkeypatch.delenv("NEXTBRICK_AUTOCAD_TECLAS", raising=False)
    monkeypatch.delenv("NEXTBRICK_AUTOCAD_UN_CLIC", raising=False)
    import tempfile

    with tempfile.TemporaryDirectory() as c:
        assert P.main(["--carpeta", c]) == 0
        assert P.main(["--carpeta", c, "--puerto", "9999", "--teclas"]) == 0
        assert P.main(["--carpeta", c, "--puerto", "9998", "--un-clic"]) == 0
        assert P.main(["--carpeta", c, "--sin-http"]) == 0
    assert abiertos == [(8765, False, False), (9999, True, False), (9998, True, True)]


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


def test_estado_dice_las_versiones(srv):
    """La app sabe qué puente y qué nextbrick.lsp hay (version_lisp sigue siendo la cargada en AutoCAD)."""
    st, h, e = pedir(srv, "GET", "/autocad/estado")
    assert e["version_puente"] == SL.VERSION_PUENTE and e["version_lsp"] == P.version_en_disco() == e["version_archivo"]
    assert e["version_lisp"] == P.version_en_disco() and h["server"].startswith(f"NextBrickPuente/{SL.VERSION_PUENTE}")
    for k in ("ok", "puente", "autocad_cargado", "ultimo", "modo", "escuchando", "pendiente", "estado_autocad",
              "que_hacer", "dibujo_nextbrick", "desactualizado", "un_clic"):  # lo de antes sigue
        assert k in e, k


def test_reiniciar_la_demo_descarta_lo_que_espera_y_olvida_lo_ultimo(srv):
    """Dos personas (o dos pestañas) dejaron pedidos: «Reiniciar la demo» deja el puente como recién encendido."""
    _, _, a = pedir(srv, "POST", "/autocad/dibujar", {"vit": VIT, "lote": "el-quisco-01"}, origen=VERCEL)
    (srv.puente.carpeta / "ultimo.json").write_text(
        '{"vit": "%s", "lote": "el-quisco-02", "regimen": "general", "veredicto": "no_cabe"}' % VIT, encoding="utf-8")
    assert pedir(srv, "GET", "/autocad/estado")[2]["ultimo"]["lote"] == "el-quisco-02"
    st, _, r = pedir(srv, "POST", "/autocad/reiniciar", origen=VERCEL)
    assert st == 200 and r["ok"] and r["pedidos_descartados"] == 1 and r["olvido_ultimo"] and r["escuchaba"] is False
    assert r["instruccion"].startswith("Descarté 1 pedido que esperaba.")
    assert pendiente_lsp(srv) is None
    e = pedir(srv, "GET", "/autocad/estado")[2]
    assert e["pendiente"] is None and e["ultimo"] is None
    p = pedir(srv, "GET", f"/autocad/pendiente/{a['pendiente_id']}")[2]
    assert p["estado"] == "error" and "reinició la demo" in p["error"]
    # otra vez, sin nada que limpiar: no falla; y lo siguiente se pide como siempre
    st, _, r2 = pedir(srv, "POST", "/autocad/reiniciar")
    assert st == 200 and r2["pedidos_descartados"] == 0 and r2["instruccion"].startswith("No había pedidos esperando.")
    st, _, b = pedir(srv, "POST", "/autocad/dibujar", {"vit": VIT, "lote": "el-quisco-03"})
    assert st == 200 and pendiente_lsp(srv)[1] == b["pendiente_id"]
    assert pedir(srv, "GET", "/autocad/reiniciar")[0] == 405
