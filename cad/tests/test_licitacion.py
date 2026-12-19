"""Puente 06 → 07: la licitación como parámetro de cada pedido (`nextbrick_cad.licitacion`).

Las respuestas del estudio son reales: `fixtures/estudio/produccion/` se capturó de producción el 19-12-2026
con GET de solo lectura (`/api/estudio/licitaciones`, `/licitaciones/{id}` y `/licitaciones/{id}/contexto-cad`).
Esa versión del estudio todavía no mandaba `adjudicacion` en `contexto-cad` (forma vieja); la forma nueva se
prueba agregándola como la arma `Servicio.contexto_cad` en main.

`fixtures/compat/` son respuestas de `/api/cad` sin licitación, generadas con el código de antes de este cambio
(datos de `fixtures/data`): sin `licitacion`, las respuestas tienen que ser idénticas, byte a byte. Si alguien
cambia el motor a propósito, se regeneran pidiendo lo mismo que `PEDIDOS_COMPAT`.
"""

from __future__ import annotations

import copy
import io
import json
import os
import shutil
import subprocess
import sys
import urllib.error
from pathlib import Path

import pytest
from apoyo import FIXTURES, MAULE, MIRADOR, REALES, VIT_REAL, EstudioFalso, instalar_estudio, leer_produccion

from nextbrick_cad import licitacion as L
from nextbrick_cad import servicios as S
from nextbrick_cad.datos import Datos

COMPAT = Path(__file__).parent / "fixtures" / "compat"
MSG_MAULE = ("No hay lotes cargados para la Región del Maule: se muestran lotes de otras regiones como referencia, "
             "y los precios de los complementos no corresponden a la región.")


@pytest.fixture(autouse=True)
def cache_limpia():
    L.limpiar_cache()
    yield
    L.limpiar_cache()


@pytest.fixture(scope="module")
def base() -> Datos:
    """Los datos reales con el traspaso de siempre (archivo de ejemplo): el estudio de mentira no lo toca."""
    if not (REALES / "normativa" / "oguc.json").exists():
        pytest.skip("sin datos reales en cad/data")
    return Datos(REALES, estudio=False)


@pytest.fixture
def estudio(monkeypatch):
    s = EstudioFalso()
    instalar_estudio(monkeypatch, s)
    return s


def _cliente(monkeypatch, raiz: Path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from nextbrick_cad.api import router

    monkeypatch.setenv("NEXTBRICK_CAD_DATA", str(raiz))
    app = FastAPI()
    app.include_router(router, prefix="/api/cad")
    return TestClient(app)


# --------------------------------------------------------------------------- una licitación por pedido


def test_dos_licitaciones_en_un_proceso_no_se_mezclan(estudio, base):
    a = L.resolver(base, MIRADOR)  # preset por omisión: equilibrado
    b = L.resolver(base, MAULE, "precio")
    assert a.licitacion.region == "05" and b.licitacion.region == "07"
    assert a.handoff().pesos_mandante["cadena_de_valor"] == 44 and b.handoff().pesos_mandante["cadena_de_valor"] == 22
    regiones_a = {p.region for p in a.handoff().precios}
    regiones_b = {p.region for p in b.handoff().precios}
    assert "07" in regiones_b and "07" not in regiones_a  # las partidas eléctricas del Maule no pasan a la otra
    assert any(p.codigo_nb == "NB-EXC-ZAN-000" for p in a.handoff().precios)
    assert not any(p.codigo_nb == "NB-EXC-ZAN-000" for p in b.handoff().precios)
    # los pesos usados en la comparación son los de cada una
    assert S.comparar_lotes(a, VIT_REAL, ["el-quisco-01"])["pesos"]["cadena_de_valor"] == 44
    assert S.comparar_lotes(b, VIT_REAL, ["el-quisco-01"])["pesos"]["cadena_de_valor"] == 22
    # la caché: pedirlas de nuevo no vuelve a leer, y cada una sigue con lo suyo
    assert L.resolver(base, MIRADOR, "equilibrado") is a and L.resolver(base, MAULE, "precio") is b
    assert estudio.llamadas == [(MIRADOR, "equilibrado"), (MAULE, "precio")]
    assert L.resolver(base, MIRADOR).handoff().pesos_mandante["cadena_de_valor"] == 44
    # los datos de base no cambian: sin licitación, lo de siempre
    assert base.handoff() is not a.handoff() and base.handoff().origen == "archivo"


def test_los_costos_usan_los_precios_de_cada_licitacion(monkeypatch, base):
    """Misma VIT y lote, dos licitaciones con distinto precio de un complemento: distinto costo."""
    caro = leer_produccion(f"contexto-cad-{MIRADOR}-equilibrado.json")
    for p in caro["precios_uf"]:
        if p["region"] == "10" and not p["historia_insuficiente"]:
            p["uf_por_unidad"] = round(p["uf_por_unidad"] * 2, 4)
    servicio = EstudioFalso()
    servicio.contextos[(MAULE, "equilibrado")] = {**caro, "licitacion": {**caro["licitacion"], "id": MAULE}}
    instalar_estudio(monkeypatch, servicio)
    a = S.complementar_ids(L.resolver(base, MIRADOR), VIT_REAL, "puerto-varas-01")
    b = S.complementar_ids(L.resolver(base, MAULE), VIT_REAL, "puerto-varas-01")
    base = S.complementar_ids(base, VIT_REAL, "puerto-varas-01")
    assert a["costo_complementos_uf"] and b["costo_complementos_uf"]
    assert b["costo_complementos_uf"] == pytest.approx(2 * a["costo_complementos_uf"], rel=0.02)
    assert a["fuente_precios"]["ruta"].startswith(f"estudio: licitación {MIRADOR}")
    assert b["fuente_precios"]["ruta"].startswith(f"estudio: licitación {MAULE}")
    assert base["fuente_precios"]["origen"] == "archivo" and "licitacion" not in base
    # la UF de la licitación (real, de mindicador) da el costo en pesos
    uf = leer_produccion(f"contexto-cad-{MIRADOR}-equilibrado.json")["uf_del_dia"]["valor_clp"]
    assert a["costo_complementos_clp"] == round(a["costo_complementos_uf"] * uf)
    # mezcla precios base y ficticios: el total lo dice
    assert a["precios_ficticios"] and a["etiqueta_precios"] == "precios de ejemplo (ficticios)"


def test_historia_insuficiente_no_se_costea(monkeypatch, base):
    ctx = leer_produccion(f"contexto-cad-{MIRADOR}-equilibrado.json")
    for p in ctx["precios_uf"]:
        if p["region"] == "10":
            p.update(historia_insuficiente=True, n_registros=2)
    servicio = EstudioFalso()
    servicio.contextos[(MIRADOR, "equilibrado")] = ctx
    instalar_estudio(monkeypatch, servicio)
    c = S.complementar_ids(L.resolver(base, MIRADOR), VIT_REAL, "puerto-varas-01")
    assert c["costo_complementos_uf"] is None
    partidas = [p for f in c["fichas"] for a in f["alternativas"] for p in a["cuesta"]["partidas"]]
    assert any("historia de precios insuficiente (2 registros)" in (p["nota"] or "") for p in partidas)


def test_la_cache_vence_y_no_cruza_licitaciones(estudio, base, monkeypatch):
    t = [1000.0]
    monkeypatch.setattr(L, "_reloj", lambda: t[0])
    monkeypatch.setenv(L.ENV_TTL, "60")
    a = L.resolver(base, MIRADOR)
    t[0] += 30
    assert L.resolver(base, MIRADOR) is a
    L.resolver(base, MAULE)
    t[0] += 31  # 61 s después de leer la primera
    a2 = L.resolver(base, MIRADOR)
    assert a2 is not a and estudio.llamadas == [(MIRADOR, "equilibrado"), (MAULE, "equilibrado"), (MIRADOR, "equilibrado")]
    assert L.resolver(base, MAULE) is not None and len(estudio.llamadas) == 3  # la otra sigue vigente
    assert L.resolver(base, MIRADOR, refrescar=True) is not a2 and len(estudio.llamadas) == 4
    # otra base de datos, otra entrada
    otra = Datos(REALES, estudio=False)
    assert L.resolver(otra, MIRADOR).base is otra and len(estudio.llamadas) == 5


def test_preset_solo_sin_licitacion_no_hace_nada(base):
    assert L.datos_para(base, None, "precio") is base and L.datos_para(base, "  ", None) is base


# --------------------------------------------------------------------------- errores


def test_licitacion_desconocida_404_en_espanol(estudio, monkeypatch):
    c = _cliente(monkeypatch, REALES)
    esperado = "No existe la licitación «no-existe» en el estudio (pasos 01–06)."
    pedidos = [
        c.post("/api/cad/verificar", json={"vit": VIT_REAL, "lote": "el-quisco-01", "licitacion": "no-existe"}),
        c.post("/api/cad/comparar", json={"vit": VIT_REAL, "licitacion": "no-existe"}),
        c.post("/api/cad/emplazar/sugerir", json={"vit": VIT_REAL, "lote": "el-quisco-01", "licitacion": "no-existe"}),
        c.get("/api/cad/inicio", params={"licitacion": "no-existe"}),
        c.get("/api/cad/svg", params={"vit": VIT_REAL, "lote": "el-quisco-01", "licitacion": "no-existe"}),
        c.get("/api/cad/dxf", params={"vit": VIT_REAL, "lote": "el-quisco-01", "licitacion": "no-existe"}),
    ]
    for r in pedidos:
        assert r.status_code == 404, r.text
        assert r.json() == {"detail": esperado}


def test_preset_desconocido_e_id_invalido_422(estudio, monkeypatch):
    c = _cliente(monkeypatch, REALES)
    r = c.get("/api/cad/inicio", params={"licitacion": MIRADOR, "preset": "barato"})
    assert r.status_code == 422 and r.json()["detail"] == "Preset desconocido «barato»: use uno de equilibrado, precio, cumplimiento."
    r = c.post("/api/cad/verificar", json={"vit": VIT_REAL, "lote": "el-quisco-01", "licitacion": "../etc"})
    assert r.status_code == 422 and r.json()["detail"].startswith("Id de licitación inválido")
    r = c.get("/api/cad/inicio")
    assert r.status_code == 422 and "Falta el parámetro licitacion" in r.json()["detail"]


def test_el_estudio_falla_se_usa_el_archivo_y_se_avisa_sin_guardar(monkeypatch, base):
    class Roto(EstudioFalso):
        def contexto_cad(self, licitacion, preset):
            self.llamadas.append((licitacion, preset))
            raise RuntimeError("base de datos caída")

    s = Roto()
    instalar_estudio(monkeypatch, s)
    d = L.resolver(base, MIRADOR)
    assert not d.licitacion.encontrada and d.licitacion.fuente == "archivo" and d.handoff().origen == "archivo"
    assert "RuntimeError: base de datos caída" in d.licitacion.avisos[0]
    assert "precios, UF y pesos ficticios" in d.licitacion.avisos[0]
    L.resolver(base, MIRADOR)
    assert len(s.llamadas) == 2  # una falla no queda en caché: el pedido siguiente vuelve a probar


def test_sin_estudio_ni_url_usa_el_ejemplo_y_lo_dice(base):
    d = L.resolver(base, MAULE)  # conftest apaga el estudio en este proceso
    lic = d.licitacion
    assert not lic.encontrada and lic.region is None and lic.adjudicada is None
    assert lic.avisos and lic.avisos[0].startswith(f"No pude leer la licitación «{MAULE}»: No hay conexión con el estudio")
    r = L.inicio(base, MAULE)
    assert r["relacion"]["es_proyecto_de_vivienda"] is None
    assert r["uf_del_dia"]["ficticio"] is True and r["pesos"]["fuente"] == "pesos del archivo de ejemplo (ficticios)"
    assert r["lotes"]["candidatos"] and r["lotes"]["candidatos"][0]["fuera_de_region"] is None


# --------------------------------------------------------------------------- sin licitación: lo de siempre

PEDIDOS_COMPAT = {
    "verificar-ambos.json": ("/api/cad/verificar", {"vit": "baumax-ejemplo", "lote": "fria-01", "regimen": "ambos", "svg": False}),
    "verificar-general-prueba.json": ("/api/cad/verificar", {"vit": "vit-prueba", "lote": "prueba-01", "regimen": "general", "svg": False}),
    "comparar.json": ("/api/cad/comparar", {"vit": "baumax-ejemplo", "regimen": "general"}),
    "sugerir.json": ("/api/cad/emplazar/sugerir", {"vit": "baumax-ejemplo", "lote": "fria-01", "regimen": "general", "n": 3}),
}


@pytest.mark.parametrize("archivo", sorted(PEDIDOS_COMPAT))
def test_sin_licitacion_responde_byte_a_byte_lo_de_antes(monkeypatch, archivo):
    c = _cliente(monkeypatch, FIXTURES)
    ruta, cuerpo = PEDIDOS_COMPAT[archivo]
    antes = (COMPAT / archivo).read_bytes()
    r = c.post(ruta, json=cuerpo)
    assert r.status_code == 200 and r.content == antes
    r = c.post(ruta, json={**cuerpo, "preset": "precio", "licitacion": None})  # preset solo: se ignora
    assert r.status_code == 200 and r.content == antes


# --------------------------------------------------------------------------- región sin lotes


def test_region_sin_lotes_lo_dice_y_marca_cada_lote(estudio, monkeypatch):
    c = _cliente(monkeypatch, REALES)
    r = c.get("/api/cad/inicio", params={"licitacion": MAULE})
    assert r.status_code == 200, r.text
    lotes = r.json()["lotes"]
    assert lotes["hay_en_region"] is False and lotes["mensaje"] == MSG_MAULE
    assert lotes["candidatos"] and all(x["fuera_de_region"] is True for x in lotes["candidatos"])
    assert lotes["lote_inicial"] == lotes["candidatos"][0]["lote"]
    r = c.post("/api/cad/verificar", json={"vit": VIT_REAL, "lote": "puerto-varas-01", "regimen": "ambos",
                                           "svg": False, "licitacion": MAULE})
    lic = r.json()["licitacion"]
    assert lic["lote_fuera_de_region"] is True
    assert lic["aviso_region"] == ("El lote está en la Región de Los Lagos y la licitación en la Región del Maule: los "
                                   "precios de los complementos son los de la Región de Los Lagos, no los de la licitación.")
    r = c.post("/api/cad/comparar", json={"vit": VIT_REAL, "licitacion": MAULE})
    assert all(f["fuera_de_region"] is True for f in r.json()["filas"])
    r = c.post("/api/cad/comparar", json={"vit": VIT_REAL, "licitacion": MIRADOR})
    assert {f["lote"]: f["fuera_de_region"] for f in r.json()["filas"]}["el-quisco-01"] is False
    assert {f["lote"]: f["fuera_de_region"] for f in r.json()["filas"]}["puerto-varas-01"] is True


# --------------------------------------------------------------------------- inicio, con las respuestas base


def _forma_inicio(r: dict) -> None:
    assert set(r) == {"licitacion", "que_usa_cady", "relacion", "proyecto_tipo", "lotes", "uf_del_dia", "pesos",
                      "fuente_precios", "avisos", "siguiente"}
    assert r["que_usa_cady"] == L.QUE_USA_CADY and r["que_usa_cady"] in r["relacion"]["frase"]
    pt = r["proyecto_tipo"]
    assert pt["de_la_licitacion"] is None and pt["elegida_por"] == "omision" and pt["vit"]["id"] == L.VIT_POR_OMISION
    assert pt["frase"].startswith("La licitación no nombra una vivienda tipo: se elige aquí.")
    uf = leer_produccion(f"contexto-cad-{MIRADOR}-equilibrado.json")["uf_del_dia"]
    assert r["uf_del_dia"]["valor_clp"] == uf["valor_clp"] and r["uf_del_dia"]["ficticio"] is False
    assert r["uf_del_dia"]["frase"] == "UF del 19-12-2026: $41.582,1 · fuente: mindicador.cl (Banco Central de Chile)."
    fp = r["fuente_precios"]
    assert fp["origen"] == "estudio" and fp["reales"] == 9 and fp["reales_publicos"] == 9
    assert fp["reales"] + fp["ficticios"] == fp["precios"]
    assert fp["complementos"]["por_region"]["13"]["reales"] == 0  # la RM no tiene precio público todavía
    v = r["siguiente"]["verificar"]
    assert v["vit"] == L.VIT_POR_OMISION and v["lote"] == r["lotes"]["lote_inicial"]
    assert r["siguiente"]["parametros"] == {"licitacion": r["licitacion"]["id"], "preset": "equilibrado"}
    assert r["avisos"] == []


def test_inicio_mirador_sanitarias(estudio, base):
    r = L.inicio(base, MIRADOR)
    _forma_inicio(r)
    li = r["licitacion"]
    assert {k: li[k] for k in ("id", "nombre", "obra", "region", "region_nombre", "comuna", "especialidad",
                               "n_cotizaciones", "partidas", "preset", "fuente", "encontrada")} == {
        "id": MIRADOR, "nombre": "Sanitarias", "obra": "Mirador del Puerto", "region": "05",
        "region_nombre": "Valparaíso", "comuna": "Valparaíso", "especialidad": "Sanitarias", "n_cotizaciones": 5,
        "partidas": 15, "preset": "equilibrado", "fuente": "estudio", "encontrada": True}
    assert li["especialidad_fuente"] == "nombre de la licitación (el estudio no informa una especialidad)"
    # producción todavía no manda la adjudicación en contexto-cad: se lee del detalle de la licitación
    assert li["adjudicada"] is False and li["adjudicatario"] is None
    assert li["adjudicacion_fuente"] == "detalle de la licitación (GET /licitaciones/{id})"
    rel = r["relacion"]
    assert rel["es_proyecto_de_vivienda"] is False and rel["ficha_parecida"]["id"] == "sanitario"
    assert rel["frase"].startswith("«Sanitarias» (Mirador del Puerto) es un paquete de partidas, no un proyecto de "
                                   "vivienda: la licitación no adjudicó una casa.")
    lo = r["lotes"]
    # 4 lotes ficticios y 2 sitios de proyectos Minvu en El Quisco, 3 sitios Minvu en Quilpué; 22 lotes en otras regiones
    assert lo["hay_en_region"] is True and lo["otras_regiones"] == 22
    assert {x["region_codigo"] for x in lo["candidatos"]} == {"05"}  # nunca se mezclan regiones
    assert all(x["fuera_de_region"] is False and x["misma_comuna"] is False for x in lo["candidatos"])
    assert lo["mensaje"].startswith("Hay 9 lotes cargados en la Región de Valparaíso, en El Quisco y Quilpué. Ninguno en "
                                    "Valparaíso, la comuna de la licitación.")
    assert lo["lote_inicial"] == "el-quisco-01"
    assert r["pesos"]["valores"]["cadena_de_valor"] == 44
    assert r["pesos"]["fuente"] == "pesos del mandante de la licitación, criterio «equilibrado» (estudio)"
    assert r["fuente_precios"]["region_licitacion"] == {"region": "05", "precios": 52, "de_complementos": 37}


def test_inicio_alto_maule_electricas(estudio, base):
    r = L.inicio(base, MAULE, "precio")
    li = r["licitacion"]
    assert (li["nombre"], li["region"], li["region_nombre"], li["comuna"], li["preset"]) == (
        "Eléctricas", "07", "Maule", "Talca", "precio")
    assert r["pesos"]["valores"] == {"productividad": 70.0, "cadena_de_valor": 22.0, "trabajadores": 3.0,
                                     "seguridad": 2.5, "medio_ambiente": 2.5}
    rel = r["relacion"]
    assert rel["ficha_parecida"] is None
    assert "Sus 15 precios de la Región del Maule son del paquete: ninguno es de un complemento de vivienda." in rel["frase"]
    assert r["lotes"]["mensaje"] == MSG_MAULE and r["lotes"]["otras_regiones"] == 0
    r = L.inicio(base, MAULE)  # con equilibrado, la forma completa
    _forma_inicio(r)


# --------------------------------------------------------------------------- adjudicación: las dos formas


def _con_adjudicacion(ctx: dict, adj) -> dict:
    return {**ctx, "adjudicacion": adj}


def test_adjudicacion_forma_nueva_en_contexto_cad(monkeypatch, base):
    s = EstudioFalso()
    ctx = s.contextos[(MAULE, "equilibrado")]
    s.contextos[(MAULE, "equilibrado")] = _con_adjudicacion(ctx, {
        "oferente": "Faradio Montajes", "oferente_corto": "Faradio", "fecha": "2026-12-19T04:10:00+00:00",
        "preset": "equilibrado"})
    s.detalles[MAULE]["adjudicacion"] = None  # si contexto-cad la trae, manda contexto-cad
    instalar_estudio(monkeypatch, s)
    li = L.inicio(base, MAULE)["licitacion"]
    assert (li["adjudicada"], li["adjudicatario"], li["adjudicatario_corto"], li["adjudicada_en"]) == (
        True, "Faradio Montajes", "Faradio", "2026-12-19T04:10:00+00:00")
    assert li["adjudicacion_fuente"] == "contexto-cad del estudio" and li["adjudicacion_frase"] == "Adjudicada a Faradio Montajes."
    d = L.resolver(base, MAULE)
    res = S.resultado(S.evaluar_ids(d, VIT_REAL, "el-quisco-01"), datos=d)
    assert res["licitacion"]["adjudicada"] is True and res["licitacion"]["adjudicatario"] == "Faradio Montajes"
    # contexto-cad con adjudicacion: null → se sabe que no está adjudicada
    s.contextos[(MAULE, "equilibrado")] = _con_adjudicacion(ctx, None)
    li = L.inicio(base, MAULE)["licitacion"]
    assert li["adjudicada"] is False and li["adjudicacion_fuente"] == "contexto-cad del estudio"


def test_adjudicacion_forma_vieja_desde_el_detalle(monkeypatch, base):
    s = EstudioFalso()  # contexto-cad de producción: sin la clave adjudicacion
    s.detalles[MIRADOR]["adjudicacion"] = {"licitacion": MIRADOR, "oferente": "Hidro Norte",
                                           "registrada_en": "2026-12-19T03:00:00+00:00"}
    instalar_estudio(monkeypatch, s)
    li = L.inicio(base, MIRADOR)["licitacion"]
    assert (li["adjudicada"], li["adjudicatario"], li["adjudicada_en"]) == (True, "Hidro Norte", "2026-12-19T03:00:00+00:00")
    assert li["adjudicacion_fuente"] == "detalle de la licitación (GET /licitaciones/{id})"


def test_adjudicacion_solo_del_listado_dice_que_no_sabe_a_quien(monkeypatch, base):
    s = EstudioFalso()
    s.detalles[MIRADOR].pop("adjudicacion")
    for x in s.listado:
        x["adjudicada"] = x["id"] == MIRADOR
    instalar_estudio(monkeypatch, s)
    li = L.inicio(base, MIRADOR)["licitacion"]
    assert li["adjudicada"] is True and li["adjudicatario"] is None
    assert li["adjudicacion_frase"] == "Adjudicada (el estudio no dice a quién)."


def test_inicio_siempre_relee_la_adjudicacion(monkeypatch, base):
    s = EstudioFalso()
    instalar_estudio(monkeypatch, s)
    assert L.inicio(base, MAULE)["licitacion"]["adjudicada"] is False
    s.detalles[MAULE]["adjudicacion"] = {"licitacion": MAULE, "oferente": "Ohmnia Eléctrica", "registrada_en": "x"}
    assert L.resolver(base, MAULE).licitacion.adjudicada is False  # en caché (60 s)
    assert L.inicio(base, MAULE)["licitacion"]["adjudicatario"] == "Ohmnia Eléctrica"  # inicio vuelve a leer
    assert L.resolver(base, MAULE).licitacion.adjudicatario == "Ohmnia Eléctrica"  # y deja la caché al día


# --------------------------------------------------------------------------- por HTTP (NEXTBRICK_CAD_HANDOFF_URL)


def _red_falsa(monkeypatch, respuestas: dict[str, object], vistos: list[str]):
    import urllib.request

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def urlopen(pedido, timeout=None):
        url = pedido.full_url
        vistos.append(url)
        r = respuestas.get(url)
        if r is None:
            raise urllib.error.HTTPError(url, 404, "Not Found", {}, io.BytesIO(b'{"detail": "No existe"}'))
        if isinstance(r, Exception):
            raise r
        return Resp(json.dumps(r).encode())

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)


def test_url_con_plantilla_y_forma_vieja(monkeypatch, base):
    url = "https://estudio.test/api/estudio"
    vistos: list[str] = []
    _red_falsa(monkeypatch, {
        f"{url}/licitaciones/{MAULE}/contexto-cad?preset=precio": leer_produccion(f"contexto-cad-{MAULE}-precio.json"),
        f"{url}/licitaciones/{MAULE}": leer_produccion(f"licitacion-{MAULE}.json"),
        f"{url}/licitaciones": leer_produccion("licitaciones.json"),
    }, vistos)
    monkeypatch.setenv("NEXTBRICK_CAD_HANDOFF_URL", f"{url}/licitaciones/{{licitacion}}/contexto-cad?preset={{preset}}")
    d = L.resolver(base, MAULE, "precio")
    assert d.licitacion.fuente == "url" and d.handoff().origen == "url"
    assert d.handoff().pesos_mandante["productividad"] == 70 and d.licitacion.adjudicada is False
    assert vistos[0] == f"{url}/licitaciones/{MAULE}/contexto-cad?preset=precio"
    assert f"{url}/licitaciones/{MAULE}" in vistos  # forma vieja: pide el detalle para la adjudicación
    with pytest.raises(L.LicitacionDesconocida) as e:
        L.resolver(base, "no-existe")
    assert e.value.args[0] == "No existe la licitación «no-existe» en el estudio (pasos 01–06)."


def test_url_sin_plantilla_y_forma_nueva(monkeypatch, base):
    url = "https://estudio.test/api/estudio"
    ctx = _con_adjudicacion(leer_produccion(f"contexto-cad-{MIRADOR}-equilibrado.json"), {
        "oferente": "Hidro Norte", "oferente_corto": "Hidro Norte", "fecha": "2026-12-19", "preset": "equilibrado"})
    vistos: list[str] = []
    _red_falsa(monkeypatch, {f"{url}/licitaciones/{MIRADOR}/contexto-cad?preset=equilibrado": ctx,
                             f"{url}/licitaciones": leer_produccion("licitaciones.json")}, vistos)
    # la URL de siempre (una licitación fija): se cambia el tramo del id y el preset
    monkeypatch.setenv("NEXTBRICK_CAD_HANDOFF_URL", f"{url}/licitaciones/otra/contexto-cad?preset=precio")
    d = L.resolver(base, MIRADOR)
    assert d.licitacion.adjudicatario == "Hidro Norte" and d.licitacion.adjudicacion_fuente == "contexto-cad del estudio"
    assert f"{url}/licitaciones/{MIRADOR}" not in vistos  # forma nueva: no hace falta el detalle


def test_url_preset_desconocido_y_caida(monkeypatch, base):
    import urllib.request

    def urlopen(pedido, timeout=None):
        if "preset=barato" in pedido.full_url:
            raise urllib.error.HTTPError(pedido.full_url, 422, "", {}, io.BytesIO(
                "{\"detail\": \"Preset desconocido: barato\"}".encode()))
        raise OSError("conexión rechazada")

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    monkeypatch.setenv("NEXTBRICK_CAD_HANDOFF_URL", "http://localhost:9/api/estudio/licitaciones/{licitacion}/contexto-cad?preset={preset}")
    with pytest.raises(L.PresetDesconocido, match="Preset desconocido: barato"):
        L.resolver(base, MIRADOR, "barato")
    d = L.resolver(base, MIRADOR)
    assert not d.licitacion.encontrada and "OSError: conexión rechazada" in d.licitacion.avisos[0]


def test_url_que_no_se_puede_plantillar(monkeypatch, base):
    monkeypatch.setenv("NEXTBRICK_CAD_HANDOFF_URL", "http://localhost:9/contexto.json")
    d = L.resolver(base, MIRADOR)
    assert not d.licitacion.encontrada and "no sé armar la URL para otra licitación" in d.licitacion.avisos[0]


# --------------------------------------------------------------------------- CLI y MCP


def test_cli_con_licitacion(estudio, capsys, tmp_path):
    from nextbrick_cad.cli import main

    assert main(["--datos", str(REALES), "comparar", "--vit", VIT_REAL, "--licitacion", MAULE, "--preset", "precio",
                 "--json"]) == 0
    res = json.loads(capsys.readouterr().out)
    assert res["licitacion"]["id"] == MAULE and res["pesos"]["productividad"] == 70
    assert main(["--datos", str(REALES), "verificar", "--vit", VIT_REAL, "--lote", "el-quisco-01",
                 "--licitacion", MIRADOR, "--salida", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert out.startswith(f"Licitación {MIRADOR} · Sanitarias · región 05 (Valparaíso)")
    assert json.loads((tmp_path / "resultado.json").read_text())["licitacion"]["lote_fuera_de_region"] is False
    assert main(["--datos", str(REALES), "inicio", "--licitacion", MAULE]) == 0
    assert MSG_MAULE in capsys.readouterr().out
    assert main(["--datos", str(REALES), "inicio", "--licitacion", "no-existe"]) == 2
    assert "No existe la licitación «no-existe»" in capsys.readouterr().err


def test_mcp_acepta_licitacion(estudio, monkeypatch):
    pytest.importorskip("mcp")
    monkeypatch.setenv("NEXTBRICK_CAD_DATA", str(REALES))
    from nextbrick_cad import servidor

    r = servidor.verificar(VIT_REAL, "el-quisco-01", licitacion=MAULE)
    assert r["licitacion"]["id"] == MAULE and r["licitacion"]["lote_fuera_de_region"] is True
    assert servidor.inicio_licitacion(MIRADOR)["lotes"]["lote_inicial"] == "el-quisco-01"
    assert servidor.comparar_lotes(VIT_REAL, licitacion=MAULE, preset="precio")["pesos"]["productividad"] == 70


# --------------------------------------------------------------------------- el router sin mcp ni estudio

_SIN_MCP = r"""
import importlib.abc, os, sys
class SinMcp(importlib.abc.MetaPathFinder):
    def find_spec(self, nombre, path=None, target=None):
        if nombre == "mcp" or nombre.startswith("mcp."):
            raise ModuleNotFoundError(f"No module named {nombre!r}")
sys.meta_path.insert(0, SinMcp())
os.environ["NEXTBRICK_CAD_HANDOFF_ESTUDIO"] = "1"  # prendido: igual no está
os.environ.pop("NEXTBRICK_CAD_HANDOFF_URL", None)
from fastapi import FastAPI
from fastapi.testclient import TestClient
from nextbrick_cad.api import router
app = FastAPI(); app.include_router(router, prefix="/api/cad"); c = TestClient(app)
r = c.get("/api/cad/inicio", params={"licitacion": "alto-maule-electricas"})
assert r.status_code == 200, r.text
d = r.json()
assert d["licitacion"]["encontrada"] is False and d["licitacion"]["fuente"] == "archivo", d["licitacion"]
assert "No hay conexión con el estudio" in d["avisos"][0], d["avisos"]
r = c.post("/api/cad/verificar", json={"vit": "baumax-pequeno-condominio-3p", "lote": "el-quisco-01", "svg": False})
assert r.status_code == 200 and "licitacion" not in r.json()
assert "mcp" not in sys.modules and "nextbrick_estudio" not in sys.modules
print("ok", "%d.%d" % sys.version_info[:2])
"""


def _python_312() -> list[str] | None:
    """Un Python 3.12 con fastapi, shapely y ezdxf (como el de Vercel), sin mcp ni el estudio."""
    raiz = Path(__file__).resolve().parents[2]
    cand = raiz / ".venv" / "bin" / "python"  # el entorno de la app raíz (uv sync en la raíz)
    if cand.exists():
        v = subprocess.run([str(cand), "-c", "import sys, fastapi, shapely, ezdxf, httpx; print(sys.version_info[:2])"],
                           capture_output=True, text=True)
        if v.returncode == 0 and v.stdout.strip() == "(3, 12)":
            return [str(cand)]
    uv = shutil.which("uv")
    if uv:
        cmd = [uv, "run", "--offline", "--no-project", "--python", "3.12", "--with", "fastapi", "--with", "httpx",
               "--with", "shapely", "--with", "ezdxf", "python"]
        v = subprocess.run([*cmd, "-c", "import sys; print(sys.version_info[:2])"], capture_output=True, text=True)
        if v.returncode == 0 and v.stdout.strip().endswith("(3, 12)"):
            return cmd
    return None


def _correr_sin_mcp(python: list[str]) -> str:
    src = Path(__file__).resolve().parents[1] / "src"
    entorno = {k: v for k, v in os.environ.items() if not k.startswith("NEXTBRICK_CAD")}
    entorno.update(PYTHONPATH=str(src), NEXTBRICK_CAD_DATA=str(REALES))
    r = subprocess.run([*python, "-c", _SIN_MCP], capture_output=True, text=True, env=entorno, cwd=str(src))
    assert r.returncode == 0, r.stderr[-2000:]
    return r.stdout.strip()


def test_router_sin_mcp_ni_estudio_en_python_312():
    python = _python_312()
    if python is None:
        pytest.skip("no hay un Python 3.12 con fastapi, shapely y ezdxf (uv sync en la raíz del repo)")
    assert _correr_sin_mcp(python) == "ok 3.12"


def test_router_sin_mcp_ni_estudio_en_este_python():
    assert _correr_sin_mcp([sys.executable]).startswith("ok ")


def test_textos_para_la_pantalla_sin_rutas_ni_tercera_persona():
    """Pedido del front: `lotes.mensaje` no nombra rutas de la API, y hay una `frase_corta` en la voz de Cady
    que no ofrece cambiar la vivienda (la pantalla no lo permite)."""
    import json
    import re
    from pathlib import Path

    for f in sorted((Path(__file__).parents[1] / "ejemplos").glob("inicio-*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        assert not re.search(r"/[a-z]{4,}", d["lotes"]["mensaje"]), d["lotes"]["mensaje"]
        for clave in ("relacion", "proyecto_tipo"):
            corta = d[clave]["frase_corta"]
            assert corta and len(corta) <= 160, corta
            assert "Cady" not in corta and "cambiar" not in corta.lower(), corta
            assert d[clave]["frase"], "la frase larga sigue estando"
