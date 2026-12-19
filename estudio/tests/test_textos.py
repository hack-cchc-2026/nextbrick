"""Textos para personas: plurales, cifras chilenas, fechas legibles y sin jerga técnica."""

from __future__ import annotations

import re

import pytest
from conftest import LICITACION
from fastapi.testclient import TestClient
from nextbrick_estudio import agente_foco, agente_guion, rondas, textos
from nextbrick_estudio.lectura import validar
from nextbrick_estudio.modelos import CNC, FichaProveedor, LineaCruda, Origen, TipoLinea
from nextbrick_estudio.respuestas import hallazgo_ficha

BASE = "/api/estudio"


# --- helpers ------------------------------------------------------------------------------------

@pytest.mark.parametrize(("n", "esperado"), [
    (1, "1 alerta"), (0, "0 alertas"), (3, "3 alertas"), (1500, "1.500 alertas")])
def test_plural_concuerda_con_la_cantidad(n: int, esperado: str) -> None:
    assert textos.plural(n, "alerta") == esperado


def test_plural_con_forma_irregular_y_cero_en_palabras() -> None:
    assert textos.plural(2, "versión", "versiones") == "2 versiones"
    assert textos.plural(1, "semana") == "1 semana"
    assert textos.plural(1, "línea dudosa", "líneas dudosas",
                         ninguno="ninguna") == "1 línea dudosa"
    assert textos.plural(0, "línea dudosa", "líneas dudosas",
                         ninguno="ninguna línea dudosa") == "ninguna línea dudosa"


def test_cifra_usa_punto_de_miles_y_coma_decimal() -> None:
    assert textos.cifra(198226800) == "198.226.800"
    assert textos.cifra(2409.5, 1) == "2.409,5"
    assert textos.cifra(999) == "999"


@pytest.mark.parametrize(("pct", "esperado"), [
    (-1.5, "bajó 1,5 %"), (2.0, "subió 2 %"), (12.4, "subió 12,4 %"), (0, "se mantuvo")])
def test_variacion_en_palabras_y_con_coma(pct: float, esperado: str) -> None:
    assert textos.variacion(pct) == esperado


def test_fecha_en_un_solo_formato_legible() -> None:
    assert textos.fecha("2026-12-22") == "22-12-2026"
    assert textos.fecha("2026-12-22T18:30:00-03:00") == "22-12-2026 a las 18:30 h"
    assert textos.fecha(None) is None
    assert textos.fecha("pronto") == "pronto"


def test_resumen_guardado_antes_se_lee_con_el_texto_de_hoy() -> None:
    viejo = ("Revisé 5 cotizaciones: 1 alertas del paso 04 y 0 líneas dudosas pendientes. "
             "Todas las cifras salen de las herramientas.")
    assert textos.resumen_vigente(viejo) == (
        "Revisé 5 cotizaciones: 1 alerta al comparar oferentes y ninguna línea dudosa "
        f"pendiente. {textos.FRASE_CIFRAS}")


# --- 1. fechas ----------------------------------------------------------------------------------

def test_borrador_de_la_ronda_cita_la_fecha_legible() -> None:
    cuerpo = rondas.solicitud("Mirador", 1, "2026-12-22", None, None)["cuerpo"]
    assert "a más tardar el 22-12-2026" in cuerpo and "2026-12-22" not in cuerpo


def test_alertas_de_integral_usan_el_mismo_formato_de_fecha(cliente: TestClient) -> None:
    rk = cliente.get(f"{BASE}/licitaciones/{LICITACION}/ranking",
                     params={"preset": "integral"}).json()
    textos_ = [a["texto"] for o in rk["oferentes"] for a in o["alertas_comerciales"]]
    assert textos_ and not any(re.search(r"\d{4}-\d{2}-\d{2}", t) for t in textos_)


# --- 2. plurales --------------------------------------------------------------------------------

def test_resumen_del_guion_concuerda_y_sin_jerga() -> None:
    d = {"oferentes": ["A"], "alertas": [{}], "dudosas": [], "item": [], "ciclo": {},
         "presupuesto": {}, "condiciones": {}, "versiones": [], "fichas": [], "ranking": None}
    resumen, _ = agente_guion.cierre(d)
    assert resumen.startswith("Revisé 1 cotización: 1 alerta al comparar oferentes y ninguna "
                              "línea dudosa pendiente.")
    assert "herramientas" not in resumen and "paso 04" not in resumen


def test_causas_del_ppc_con_semana_en_singular() -> None:
    ficha = FichaProveedor(rut="1-9", oferente="X", corto="X", sin_historia=False, ficticio=True,
                           ppc=80.0, semanas_registradas=4,
                           cnc=(CNC(causa="Lluvia", semanas=1), CNC(causa="Material", semanas=3)),
                           contratos=(), indicadores=(), fuente_contratos=None)
    assert hallazgo_ficha(ficha, "h", "pendiente")["cnc"] == ["Lluvia (1 semana)",
                                                             "Material (3 semanas)"]


# --- 3. versión corregida -----------------------------------------------------------------------

def test_version_corregida_dice_si_bajo_o_subio_con_coma() -> None:
    pasos = [{"herramienta": "versiones_cotizacion",
              "resultado": {"cambios": {"a": 2, "de": 1, "total": {"diferencia_pct": -1.5}}}}]
    assert "Es la v2: el total bajó 1,5 % respecto de la v1." in agente_foco._extras(pasos)


# --- 4. cifras de los avisos --------------------------------------------------------------------

def test_aviso_de_suma_con_punto_de_miles() -> None:
    linea = LineaCruda(descripcion="Tubo", unidad="m", cantidad=1, pu=198226800,
                       total=198226800, tipo=TipoLinea.PARTIDA, origen=Origen(archivo="c.csv"))
    avisos = validar([linea], 200000000, 0.5)
    assert any("(198.226.800)" in a and "(200.000.000)" in a for a in avisos)


# --- 5 y 6. fuentes y alertas comerciales sin jerga ----------------------------------------------

def test_fuentes_de_condiciones_y_alertas_comerciales_sin_jerga(cliente: TestClient) -> None:
    hallazgos = cliente.get(f"{BASE}/licitaciones/{LICITACION}/hallazgos").json()
    fuentes = [f["texto"] for h in hallazgos for f in h.get("fuentes") or []]
    assert fuentes and not any("(config)" in f or "leído por código" in f for f in fuentes)
    rk = cliente.get(f"{BASE}/licitaciones/{LICITACION}/ranking",
                     params={"preset": "integral"}).json()
    alertas = [a for o in rk["oferentes"] for a in o["alertas_comerciales"]]
    assert alertas and not any("(" in a["texto"] or "P.U." in a["texto"] for a in alertas)
    assert {a["tipo"] for a in alertas} >= {"exclusion", "validez_corta"}


# --- 7. recomendación sin modelo ----------------------------------------------------------------

def test_recomendacion_nombra_el_criterio_sin_preset() -> None:
    d = {"oferentes": ["A"], "alertas": [], "dudosas": [], "item": [], "ciclo": {},
         "presupuesto": {}, "condiciones": {}, "versiones": [], "fichas": [],
         "ranking": {"preset": "equilibrado", "oferentes": [{"oferente": "A", "puntaje": 90}]}}
    _, recomendacion = agente_guion.cierre(d)
    assert recomendacion.startswith("Con el criterio equilibrado, A queda primero")
    assert "preset" not in recomendacion
