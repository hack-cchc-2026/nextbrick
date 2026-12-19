"""NBMUEVE sin AutoCAD: las direcciones del lote, la acción «mover» del puente y POST /autocad/mover.

Lo que hace AutoCAD de verdad (el bucle, DESHACER, el zoom) está en test_accore_mueve.py.
"""

from __future__ import annotations

import json
import math

import pytest
from nextbrick_cad.datos import cargar_datos
from nextbrick_cad.emplazar import Posicion
from nextbrick_cad.motor import Evaluacion, evaluar
from shapely import affinity
from shapely.geometry import Point, Polygon

import entmake as E
import mover as MV
import puente as P
from lector_lisp import Par, datos, leer
from test_http import pedir, pendiente_lsp, srv  # noqa: F401 - el servidor de prueba (puerto libre)

VIT = "baumax-pequeno-condominio-3p"
D = cargar_datos()


@pytest.fixture(scope="module")
def pu(tmp_path_factory):
    p = P.Puente(tmp_path_factory.mktemp("ipc"), D, registro=lambda s: None, colores=False)
    p.preparar()
    return p


def nativo(lote: str, pos: Posicion | None = None, regimen: str = "general") -> Evaluacion:
    ev = evaluar(D, VIT, lote, regimen=regimen, posicion=pos)
    assert isinstance(ev, Evaluacion)
    return ev


def huella(ev: Evaluacion) -> list[list[float]]:
    return [[x, y] for x, y in list(ev.emplazamiento.huella.exterior.coords)[:-1]]


def pedido(lote: str, mover: dict, *, h=None, vista=None, **extra) -> dict:
    return {"id": "m1", "accion": "mover", "vit": VIT, "lote": lote, "regimen": "general",
            "frente_arista": D.lote(lote).frente_arista, "lote_poligono": [list(p) for p in D.lote(lote).poligono],
            "huella": h if h is not None else huella(nativo(lote)), "huella_marcada": True, "mover": mover,
            "vista": vista, **extra}


def fin(programa: str) -> dict:
    ult = [ln for ln in programa.splitlines() if ln.startswith("(nb:fin ")][-1]
    return {x.a: x.b for x in datos(leer(ult)[0][1]) if isinstance(x, Par)} | {
        x[0]: x[1:] for x in datos(leer(ult)[0][1]) if isinstance(x, list)}


def centro(pts) -> tuple[float, float]:
    c = Polygon(pts).centroid
    return (c.x, c.y)


# --------------------------------------------------------------------------- las direcciones salen del frente del lote


def test_ejes_en_un_lote_derecho():
    e = MV.ejes_del_lote(D.lote("el-quisco-01").poligono, 0)  # la calle abajo (y = 0), el lote hacia arriba
    assert e.fondo == pytest.approx((0, 1)) and e.izquierda == pytest.approx((-1, 0))
    assert e.vector("derecha", 2) == pytest.approx((2, 0)) and e.vector("calle", 1) == pytest.approx((0, -1))


@pytest.mark.parametrize("lote", ["lo-barnechea-04", "puerto-varas-02", "nueva-imperial-02", "puerto-varas-01"])
def test_ejes_en_lotes_girados_y_de_esquina(lote):
    """Fondo: perpendicular al frente principal y hacia adentro; izquierda: a lo largo del frente, a la
    izquierda de quien mira el lote desde la calle. Nunca los ejes X e Y del dibujo."""
    lo = D.lote(lote)
    pts, f = lo.poligono, lo.frente_arista
    e = MV.ejes_del_lote(pts, f)
    (x0, y0), (x1, y1) = pts[f], pts[(f + 1) % len(pts)]
    frente = ((x1 - x0) / math.hypot(x1 - x0, y1 - y0), (y1 - y0) / math.hypot(x1 - x0, y1 - y0))
    assert abs(e.fondo[0] * frente[0] + e.fondo[1] * frente[1]) < 1e-9  # perpendicular al frente
    assert abs(abs(e.izquierda[0] * frente[0] + e.izquierda[1] * frente[1]) - 1) < 1e-9  # paralela al frente
    medio = ((x0 + x1) / 2, (y0 + y1) / 2)
    adentro = Polygon(pts).buffer(-0.01)
    assert adentro.contains(Point(medio[0] + e.fondo[0] * 0.5, medio[1] + e.fondo[1] * 0.5))
    # la izquierda de quien mira hacia el fondo: girar «fondo» 90° antihorario
    assert e.izquierda == pytest.approx((-e.fondo[1], e.fondo[0]))
    assert abs(math.degrees(math.atan2(*reversed(e.izquierda))) % 90) > 1  # el lote está girado de verdad


def test_ejes_no_dependen_del_sentido_del_poligono():
    pts = D.lote("lo-barnechea-04").poligono
    f = D.lote("lo-barnechea-04").frente_arista
    al_reves = list(reversed(pts))  # horario: la arista f pasa a ser la n-2-f, recorrida al revés
    e1, e2 = MV.ejes_del_lote(pts, f), MV.ejes_del_lote(al_reves, len(pts) - 2 - f)
    assert e1.fondo == pytest.approx(e2.fondo) and e1.izquierda == pytest.approx(e2.izquierda)


def test_girar_en_torno_al_centro_conserva_el_orden():
    h = huella(nativo("el-quisco-01"))
    g = MV.mover_huella(h, girar=90)
    assert centro(g) == pytest.approx(centro(h))
    assert Polygon(g).equals_exact(affinity.rotate(Polygon(h), 90, origin=Polygon(h).centroid), 1e-9)
    assert g[0] == pytest.approx(list(affinity.rotate(Polygon(h), 90, origin=Polygon(h).centroid).exterior.coords)[0])


# --------------------------------------------------------------------------- la acción «mover»


def test_cuatro_pasos_a_la_izquierda_es_lo_que_dice_el_motor(pu):
    auto = nativo("el-quisco-01").emplazamiento
    h = huella(nativo("el-quisco-01"))
    for k in range(1, 5):
        r = pu.atender(pedido("el-quisco-01", {"direccion": "izquierda", "metros": 1}, h=h))
        h = r.info["huella"]
        ev = nativo("el-quisco-01", Posicion(auto.origen[0] - k, auto.origen[1], auto.rotacion_grados))
        assert r.info["veredicto"] == ev.veredicto, k
        assert Polygon(h).symmetric_difference(ev.emplazamiento.huella).area < 1e-4
    assert r.info["linea"] == ("NO CABE · distancia a los vecinos: a 2,21 m; mín. 4 m; también rasantes · "
                               "quedó a 4 m a la izquierda de la mejor posición")
    lineas = fin(r.texto)["lineas"]  # el veredicto y qué cambió con el último paso
    assert lineas[0] == r.info["linea"] and lineas[1] == "  antes → ahora: " + r.info["cambio"]
    assert "distancia a los vecinos 3,21 m → 2,21 m (mín. 4 m) · no cumple" in r.info["cambio"]
    assert r.info["accion"] == "mover" and r.info["movimiento"] == "1 m a la izquierda"


def test_cabe_en_una_linea(pu):
    r = pu.atender(pedido("el-quisco-01", {"direccion": "fondo", "metros": 1}))
    assert r.info["linea"] == "CABE · a 6,21 m del vecino más cercano (mín. 4 m)"


def test_mejor_la_devuelve(pu):
    h = [[x - 4, y] for x, y in huella(nativo("el-quisco-01"))]
    r = pu.atender(pedido("el-quisco-01", {"mejor": True}, h=h))
    assert r.info["veredicto"] == "cabe"
    assert r.info["linea"].endswith("el motor la movió 4 m hasta la mejor posición")
    r = pu.atender(pedido("el-quisco-01", {"mejor": True}))
    assert r.info["linea"].endswith("ya estaba en la mejor posición")
    sin_casa = pedido("el-quisco-01", {"mejor": True}, h=[])
    sin_casa.update(huella=None, lote_poligono=None)
    assert pu.atender(sin_casa).info["linea"].endswith("el motor la puso en la mejor posición")


def test_fuera_del_lote_dice_como_volver(pu):
    r = pu.atender(pedido("el-quisco-01", {"direccion": "izquierda", "metros": 12}))
    assert r.info["veredicto"] == "no_cabe"
    assert "fuera del lote" in r.info["linea"] and r.info["linea"].endswith("«Mejor» la devuelve")
    assert "quedó a 12 m a la izquierda de la mejor posición" in r.info["linea"]


def test_girar_y_desplazar(pu):
    auto = nativo("el-quisco-01").emplazamiento
    r = pu.atender(pedido("el-quisco-01", {"girar": 90}))
    c = auto.huella.centroid
    o = affinity.rotate(Point(auto.origen), 90, origin=c)
    ev = nativo("el-quisco-01", Posicion(o.x, o.y, auto.rotacion_grados + 90))
    assert r.info["veredicto"] == ev.veredicto
    assert Polygon(r.info["huella"]).symmetric_difference(ev.emplazamiento.huella).area < 1e-4
    r = pu.atender(pedido("el-quisco-01", {"dx": 1.5, "dy": -1}))
    assert centro(r.info["huella"]) == pytest.approx((c.x + 1.5, c.y - 1))
    assert "1,5 m a la derecha y 1 m hacia la calle de la mejor posición" in r.info["linea"]


def test_lote_girado_los_pasos_siguen_el_frente(pu):
    lote = "lo-barnechea-04"
    e = MV.ejes_del_lote(D.lote(lote).poligono, D.lote(lote).frente_arista)
    h = huella(nativo(lote))
    for direccion, vector in (("izquierda", e.izquierda), ("fondo", e.fondo), ("derecha", (-e.izquierda[0], -e.izquierda[1])),
                              ("calle", (-e.fondo[0], -e.fondo[1]))):
        r = pu.atender(pedido(lote, {"direccion": direccion, "metros": 2}, h=h))
        dx, dy = (a - b for a, b in zip(centro(r.info["huella"]), centro(h)))
        assert (dx, dy) == pytest.approx((2 * vector[0], 2 * vector[1]), abs=1e-3), direccion


def test_no_vuelve_a_encuadrar_si_la_casa_sigue_a_la_vista(pu):
    grande = [[-100, -100], [200, -100], [200, 200], [-100, 200]]
    r = pu.atender(pedido("el-quisco-01", {"direccion": "fondo", "metros": 1}, vista=grande))
    assert '(nb:inicio "m1" nil)' in r.texto
    chica = [[5, 0], [15, 0], [15, 12], [5, 12]]  # la casa movida se sale
    r = pu.atender(pedido("el-quisco-01", {"direccion": "izquierda", "metros": 8}, vista=chica))
    assert '(nb:inicio "m1" nil)' not in r.texto and '(nb:inicio "m1" \'(' in r.texto
    r = pu.atender(pedido("el-quisco-01", {"direccion": "fondo", "metros": 1}))  # sin vista: encuadra
    assert '(nb:inicio "m1" \'(' in r.texto


def test_la_respuesta_es_ascii_y_de_la_lista_blanca(pu):
    r = pu.atender(pedido("el-quisco-01", {"direccion": "izquierda", "metros": 4}))
    r.texto.encode("ascii")  # «mín.», «quedó», «»» van como \U+XXXX
    for ln in r.texto.splitlines():
        assert ln.startswith(";;;") or ln.split(" ", 1)[0][1:] in E.PERMITIDAS
    assert "\\U+" in r.texto


@pytest.mark.parametrize("mover, error", [
    ({"direccion": "arriba", "metros": 1}, "Dirección desconocida"),
    ({"direccion": "izquierda", "metros": 0}, "mayor que 0"),
    ({"direccion": "izquierda", "metros": "nan"}, "número"),
    ({"direccion": "izquierda", "metros": 1e9}, "entre"),
    ({"girar": True}, "número"),
    ({}, "Falta el movimiento"),
    ({"saltar": 1}, "Movimiento desconocido"),
])
def test_movimientos_invalidos(pu, mover, error):
    with pytest.raises(P.ErrorPedido, match=error):
        pu.atender(pedido("el-quisco-01", mover))


def test_sin_casa_o_sin_dibujo(pu):
    p = pedido("el-quisco-01", {"direccion": "izquierda", "metros": 1})
    p.update(huella=None)
    with pytest.raises(P.ErrorPedido, match="no pudo leer la casa"):
        pu.atender(p)
    p.update(vit=None, lote=None, lote_poligono=None)
    with pytest.raises(P.ErrorPedido, match="Primero dibuje con NBDIBUJA"):
        pu.atender(p)


def test_error_por_la_carpeta_vuelve_como_nb_error(pu):
    """Lo que AutoCAD recibe si el pedido no sirve: (nb:error …), sin borrar ni dibujar nada."""
    (pu.carpeta / "req-e9.json").write_text(json.dumps({"accion": "mover", "mover": {"direccion": "izquierda"}}))
    pu.una_vuelta()
    texto = (pu.carpeta / "res-e9.lsp").read_text(encoding="ascii")
    assert "(nb:error " in texto and "(nb:inicio" not in texto and "Primero dibuje con NBDIBUJA" in _texto(texto)


def _texto(s: str) -> str:
    import re

    return re.sub(r"\\U\+([0-9A-F]{4})", lambda m: chr(int(m.group(1), 16)), s)


# --------------------------------------------------------------------------- POST /autocad/mover


def test_post_mover_deja_el_pendiente(srv):  # noqa: F811
    st, h, r = pedir(srv, "POST", "/autocad/mover", {"direccion": "izquierda", "metros": 4}, origen="null")
    assert st == 200 and r["ok"] and r["instruccion"] == "Escribe NBRUN en AutoCAD" and h["access-control-allow-origin"] == "null"
    assert pendiente_lsp(srv) == ["mover", r["pendiente_id"], "direccion", "izquierda", "4.0000"]
    _, _, r = pedir(srv, "POST", "/autocad/mover", {"direccion": "fondo"})
    assert pendiente_lsp(srv) == ["mover", r["pendiente_id"], "direccion", "fondo", "1.0000"]  # 1 m por omisión
    _, _, r = pedir(srv, "POST", "/autocad/mover", {"dx_m": -1.25, "dy_m": 3})
    assert pendiente_lsp(srv) == ["mover", r["pendiente_id"], "desplazar", "-1.2500", "3.0000"]
    _, _, r = pedir(srv, "POST", "/autocad/mover", {"mejor": True})
    assert pendiente_lsp(srv) == ["mover", r["pendiente_id"], "mejor"]
    assert pedir(srv, "GET", f"/autocad/pendiente/{r['pendiente_id']}")[2]["accion"] == "mover"


@pytest.mark.parametrize("cuerpo", [
    {}, {"direccion": "arriba"}, {"direccion": "izquierda", "metros": -1}, {"direccion": "izquierda", "metros": "x"},
    {"dx_m": "nan"}, {"dx_m": 1, "direccion": "fondo"}, {"mejor": False}, {"mejor": "true"}, {"mejor": True, "dx_m": 1},
    {"direccion": "izquierda", "archivo": "/tmp/x"}, {"dx_m": 1e7}, {"direccion": ["izquierda"]},
])
def test_post_mover_rechaza(srv, cuerpo):  # noqa: F811
    st, _, r = pedir(srv, "POST", "/autocad/mover", cuerpo)
    assert st == 400 and r["ok"] is False and r["error"]
    assert pendiente_lsp(srv) is None  # sin efectos


def test_post_mover_mismas_reglas_que_las_otras_rutas(srv):  # noqa: F811
    assert pedir(srv, "GET", "/autocad/mover")[0] == 405
    st, h, _ = pedir(srv, "POST", "/autocad/mover", {"mejor": True}, origen="https://evil.example")
    assert st == 403 and "access-control-allow-origin" not in h and pendiente_lsp(srv) is None
    st, h, _ = pedir(srv, "OPTIONS", "/autocad/mover", origen="https://nextbrick-tawny.vercel.app",
                     cabeceras={"Access-Control-Request-Method": "POST", "Access-Control-Request-Private-Network": "true"})
    assert st == 204 and h["access-control-allow-private-network"] == "true"
    assert pedir(srv, "POST", "/autocad/mover", crudo=b"{" + b" " * 5000 + b"}")[0] == 413
    assert pedir(srv, "POST", "/autocad/mover", {"mejor": True}, cabeceras={"Host": "evil.example"})[0] == 403


def test_post_mover_vuelve_con_la_linea(srv):  # noqa: F811
    """La vuelta sin AutoCAD: lo que haría NBRUN con el pendiente (un pedido «mover» con «pendiente») y su hecho."""
    pu = srv.puente
    _, _, r = pedir(srv, "POST", "/autocad/mover", {"direccion": "izquierda", "metros": 4})
    pid = r["pendiente_id"]
    (pu.carpeta / "req-m1.json").write_text(json.dumps(
        pedido("el-quisco-01", {"direccion": "izquierda", "metros": 4.0}, pendiente=pid) | {"id": "m1"}))
    pu.una_vuelta()
    (pu.carpeta / "hecho-m1.txt").write_text("ok 170 0 0 0")
    pu.una_vuelta()
    e = pedir(srv, "GET", f"/autocad/pendiente/{pid}")[2]
    assert e["estado"] == "dibujado" and e["resultado"]["veredicto"] == "no_cabe"
    assert e["resultado"]["linea"].startswith("NO CABE · distancia a los vecinos: a 2,21 m")
    u = pedir(srv, "GET", "/autocad/estado")[2]["ultimo"]
    assert (u["accion"], u["veredicto"], u["dibujado"]) == ("mover", "no_cabe", True)
    # lo que ya calcula el puente para NBMUEVE, también en `ultimo` (la app lo cuenta sin seguir el pedido)
    assert u["linea"] == e["resultado"]["linea"] and u["cambio"] == e["resultado"]["cambio"]
    assert "distancia a los vecinos" in u["cambio"] and u["movimiento"] and "izquierda" in u["movimiento"]


def test_faltan_datos_no_habla_de_la_mejor_posicion(pu):
    """En lo-barnechea-04 esta casa da FALTAN DATOS en cualquier lugar: la línea no dice «no cabe en ninguna»."""
    assert nativo("lo-barnechea-04").veredicto == "faltan_datos"
    r = pu.atender(pedido("lo-barnechea-04", {"direccion": "fondo", "metros": 1}))
    assert r.info["veredicto"] == "faltan_datos"
    assert r.info["linea"].startswith("FALTAN DATOS") and "posición" not in r.info["linea"]


def test_en_un_lote_donde_no_cabe_lo_dice(pu):
    lote = "lo-barnechea-02"  # La Dehesa, angosto: con la norma general no cabe en ninguna posición
    assert nativo(lote).veredicto == "no_cabe"
    r = pu.atender(pedido(lote, {"direccion": "izquierda", "metros": 1}))
    assert r.info["linea"].endswith("en este lote no cabe en ninguna posición")


# --------------------------------------------------------------------------- qué cambió, y qué no se arregla moviéndola


def mensajes(programa: str) -> list[str]:
    return [leer(ln)[0][1] for ln in programa.splitlines() if ln.startswith("(nb:mensaje ")]


def test_el_quisco_04_no_cabe_en_ninguna_posicion(pu):
    """Uso de suelo y densidad fallan igual en todas las posiciones: lo dice el motor (no una lista fija). La
    distancia a los vecinos también falla corrida 3 m, pero cambia con la posición: no es «fija»."""
    alc = MV.alcance(pu, VIT, "el-quisco-04", "general")
    assert not alc.cabe_en_alguna and alc.fijas == ("uso de suelo", "densidad") and alc.en_todas == ()
    assert not alc.otro_cabe
    assert alc.frase() == ("En este lote no cabe en ninguna posición: uso de suelo y densidad no dependen de dónde "
                           "esté la vivienda. Prueba otro lote (NBLOTE): con densificación predial (art. 6.2.9) "
                           "tampoco cabe.")
    # al entrar a NBMUEVE: el veredicto de partida y la frase, sin dibujar
    r = pu.atender(pedido("el-quisco-04", {"ver": True}))
    assert r.info == {} and "(nb:inicio" not in r.texto and "(nb:fin" not in r.texto
    m = mensajes(r.texto)
    assert len(m) == 2 and m[0].startswith("Así está ahora: NO CABE · uso de suelo") and m[1] == alc.frase()
    # un paso: el veredicto, qué cambió y por qué no cabe en ninguna posición
    r = pu.atender(pedido("el-quisco-04", {"direccion": "izquierda", "metros": 3}))
    lineas = fin(r.texto)["lineas"]
    assert lineas[0].endswith("· en este lote no cabe en ninguna posición")
    assert lineas[1] == ("  antes → ahora: distancia a los vecinos 6,21 m → 3,21 m (mín. 4 m) · ya no cumple; "
                         "rasantes: permite 17,06 m → 8,82 m (la casa: 8,21 m) · cumple")
    assert r.info["fijo"] == alc.frase() and r.info["cabe_en_alguna"] is False


def test_el_quisco_01_cambia_con_la_posicion(pu):
    alc = MV.alcance(pu, VIT, "el-quisco-01", "general")
    assert alc.cabe_en_alguna and alc.fijas == () and alc.frase().startswith("En este lote sí cabe")
    m = mensajes(pu.atender(pedido("el-quisco-01", {"ver": True})).texto)
    assert m == ["Así está ahora: CABE · a 6,21 m del vecino más cercano (mín. 4 m).",
                 "Cabe donde está; en cada paso el motor la vuelve a verificar."]
    r = pu.atender(pedido("el-quisco-01", {"direccion": "izquierda", "metros": 3}))
    assert r.info["veredicto"] == "no_cabe" and r.info["fijo"] is None
    assert r.info["cambio"].startswith("distancia a los vecinos 6,21 m → 3,21 m (mín. 4 m) · ya no cumple")
    r = pu.atender(pedido("el-quisco-01", {"direccion": "derecha", "metros": 3}, h=r.info["huella"]))
    assert r.info["veredicto"] == "cabe"
    assert r.info["cambio"].startswith("distancia a los vecinos 3,21 m → 6,21 m (mín. 4 m) · ahora cumple")
    # corrida: al entrar dice dónde está la mejor posición
    e = nativo("el-quisco-01").emplazamiento
    h = huella(nativo("el-quisco-01", Posicion(e.origen[0] - 3, e.origen[1], e.rotacion_grados)))
    m = mensajes(pu.atender(pedido("el-quisco-01", {"ver": True}, h=h)).texto)
    assert m[1] == "En este lote sí cabe: está a 3 m a la izquierda de la mejor posición; «Mejor» (M) la lleva ahí."


def test_lo_barnechea_02_el_regimen_cambia_la_respuesta(pu):
    """Con la norma general no cabe en ninguna posición (la distancia a los vecinos no alcanza ni en la mejor); con
    densificación predial (art. 6.2.9) sí: la frase lo dice y nombra NBREGIMEN."""
    g = MV.alcance(pu, VIT, "lo-barnechea-02", "general")
    assert not g.cabe_en_alguna and g.en_todas == ("distancia a los vecinos",) and g.otro_cabe
    assert g.frase() == ("En este lote no cabe en ninguna posición con la norma general: distancia a los vecinos no "
                         "alcanza ni en la mejor posición que encuentra el motor. Con densificación predial "
                         "(art. 6.2.9) sí cabe: NBREGIMEN cambia el régimen.")
    a = MV.alcance(pu, VIT, "lo-barnechea-02", "art_6_2_9")
    assert a.cabe_en_alguna and a.mejor.veredicto == "cabe_sujeto_a_confirmacion"
    r = pu.atender(pedido("lo-barnechea-02", {"direccion": "izquierda", "metros": 1}))
    assert r.info["fijo"] == g.frase() and fin(r.texto)["lineas"][1].startswith("  antes → ahora: ")


def test_sin_cambios_lo_dice(pu):
    """Un paso que no cambia ninguna medida (girar 360°) lo dice: el motor igual la volvió a verificar."""
    r = pu.atender(pedido("el-quisco-01", {"girar": 360}))
    assert fin(r.texto)["lineas"][1] == "  antes → ahora: ninguna medida cambió con este paso"


def test_la_franja_de_nbmueve(pu):
    """La franja (capa NB-MUEVE) va dentro del margen de arriba de la lámina; en NBDEMO no (ya está la suya)."""
    def franjas(texto):
        return [ln for ln in texto.splitlines() if '"NB-MUEVE"' in ln and '"TEXT"' in ln]

    r = pu.atender(pedido("el-quisco-04", {"direccion": "izquierda", "metros": 3}))
    assert len(franjas(r.texto)) == 2  # el paso con qué cambió, y por qué no cabe en ninguna posición
    r = pu.atender(pedido("el-quisco-04", {"direccion": "izquierda", "metros": 3}, en_demo=True))
    assert franjas(r.texto) == []
    r = pu.atender(pedido("el-quisco-01", {"direccion": "derecha", "metros": 1}))
    assert len(franjas(r.texto)) == 1  # cabe en alguna posición: solo la línea del paso
