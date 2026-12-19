"""Textos para personas: plurales, cifras chilenas, fechas legibles y sin jerga técnica."""

from __future__ import annotations

import re
from datetime import date

import pytest
from conftest import LICITACION
from fastapi.testclient import TestClient
from nextbrick_estudio import (
    agente_foco, agente_guion, agente_herramientas, condiciones_hallazgos, pasos_flujo,
    pipeline, recordatorio, rondas, textos, uf,
)
from nextbrick_estudio.config import cargar_config
from nextbrick_estudio.lectura import validar
from nextbrick_estudio.modelos import (
    CNC, FichaProveedor, Fuente, Indicador, LineaCruda, Metodo, Origen, TipoLinea, ValorUF,
)
from nextbrick_estudio.respuestas import NOTA_SINTETICA, hallazgo_ficha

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


HOY = date(2026, 12, 19)


def test_fecha_como_el_resto_de_la_app_y_el_anio_solo_si_no_es_este() -> None:
    assert textos.fecha("2026-12-22", hoy=HOY) == "22 de diciembre"
    assert textos.fecha("2026-03-05", hoy=HOY) == "5 de marzo"
    assert textos.fecha("2024-03-15", hoy=HOY) == "15 de marzo de 2024"
    assert textos.fecha("2027-01-02", hoy=HOY) == "2 de enero de 2027"
    assert textos.fecha(date(2026, 12, 22), hoy=HOY) == "22 de diciembre"
    assert textos.fecha(None) is None
    assert textos.fecha("pronto") == "pronto"


def test_fecha_con_hora_en_la_hora_de_chile() -> None:
    assert textos.fecha("2026-12-22T18:30:00-03:00", hoy=HOY) == "22 de diciembre a las 18:30"
    assert textos.fecha("2026-12-22T21:30:00+00:00", hoy=HOY) == "22 de diciembre a las 18:30"
    assert textos.fecha("2026-12-22T18:30", hoy=HOY) == "22 de diciembre a las 18:30"


def test_anio_en_curso_se_mide_en_chile() -> None:
    assert textos.fecha(textos.hoy_en_chile().isoformat()).count(" de ") == 1


def test_resumen_guardado_antes_se_lee_con_el_texto_de_hoy() -> None:
    viejo = ("Revisé 5 cotizaciones: 1 alertas del paso 04 y 0 líneas dudosas pendientes. "
             "Todas las cifras salen de las herramientas.")
    assert textos.resumen_vigente(viejo) == (
        "Revisé 5 cotizaciones: 1 alerta al comparar oferentes y ninguna línea dudosa "
        f"pendiente. {textos.FRASE_CIFRAS}")


# --- 1. fechas ----------------------------------------------------------------------------------

def test_borrador_de_la_ronda_cita_la_fecha_legible() -> None:
    cuerpo = rondas.solicitud("Mirador", 1, "2026-12-22", None, None)["cuerpo"]
    assert f"a más tardar el {textos.fecha('2026-12-22')}," in cuerpo
    assert "22 de diciembre" in cuerpo and not re.search(r"2026-12-22|22-12-2026", cuerpo)


def test_alertas_de_integral_usan_el_mismo_formato_de_fecha(cliente: TestClient) -> None:
    rk = cliente.get(f"{BASE}/licitaciones/{LICITACION}/ranking",
                     params={"preset": "integral"}).json()
    textos_ = [a["texto"] for o in rk["oferentes"] for a in o["alertas_comerciales"]]
    assert textos_ and not any(re.search(r"\d{4}-\d{2}-\d{2}|\d{2}-\d{2}-\d{4}", t)
                               for t in textos_)
    assert any(re.search(r"vence el \d{1,2} de [a-z]+", t) for t in textos_)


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


# --- Segunda pasada (pedido de Felipe) -----------------------------------------------------------

ISO = re.compile(r"\d{4}-\d{2}-\d{2}")


def test_billi_cita_precios_y_uf_con_la_fecha_de_la_app(cliente: TestClient) -> None:
    hallazgos = cliente.get(f"{BASE}/licitaciones/{LICITACION}/hallazgos").json()
    precio = [f["texto"] for h in hallazgos if h["tipo"] == "precio_fuera_de_rango"
              for f in h["fuentes"]]
    assert precio and not any(ISO.search(t) or re.search(r"\d{2}-\d{2}-\d{4}", t)
                              for t in precio)
    assert any(re.search(r", \d{1,2} de [a-z]+", t) for t in precio)
    assert any(t.startswith("UF del ") for t in precio)


def test_uf_de_respaldo_se_explica_para_personas() -> None:
    respaldo = ValorUF(fecha="2026-12-18", valor_clp=41574.08, ficticio=True,
                       fuente=Fuente(texto="Valor de respaldo copiado a mano, por si el "
                                           "servicio de la UF no responde"))
    texto = uf.fuente_legible(respaldo).texto
    assert texto.startswith(f"UF del {textos.fecha('2026-12-18')}: $41.574,08 · Valor de respaldo")
    assert "mindicador" not in texto and not ISO.search(texto)


def test_config_de_la_uf_de_respaldo_sin_jerga() -> None:
    texto = uf.uf_respaldo(cargar_config().uf).fuente.texto
    assert "por si el servicio de la UF no responde" in texto
    assert "mindicador" not in texto and not re.search(r"\d{2}-\d{2}-\d{4}", texto)


def test_uni_explica_el_candidato_sin_jerga() -> None:
    texto = pipeline.fuente_dudosa(Metodo.SUGERENCIA_LOCAL).texto
    assert "se propone la partida cuyo nombre más se parece al de la línea" in texto
    assert not any("sugerencia local" in t for t in pipeline.FUENTES_DUDOSA.values())


def _ficha(ficticio: bool, fuente_lps: str) -> FichaProveedor:
    lps = Fuente(texto=fuente_lps)
    cierres = Fuente(texto="Cierres de contrato de obras anteriores · dato sintético")
    return FichaProveedor(
        rut="1-9", oferente="X", corto="X", sin_historia=False, ficticio=ficticio, ppc=70.0,
        semanas_registradas=4, cnc=(), contratos=(), fuente_contratos=cierres,
        indicadores=(Indicador(clave="ppc", pilar="p", puntaje=0.5, explicacion="", fuente=lps),
                     Indicador(clave="atraso", pilar="p", puntaje=0.5, explicacion="",
                               fuente=cierres)))


def test_archi_dice_una_vez_que_es_dato_sintetico_y_sin_nombre_en_ingles() -> None:
    vieja = "Reuniones semanales de obra (Last Planner System) · dato sintético"
    fuentes = [f["texto"] for f in hallazgo_ficha(_ficha(True, vieja), "h", "pendiente")["fuentes"]]
    assert fuentes == ["Cierres de contrato de obras anteriores",
                       "Reuniones semanales de planificación de obra", NOTA_SINTETICA]
    reales = hallazgo_ficha(_ficha(False, "Reuniones semanales de obra"), "h", "pendiente")
    assert not any("sintétic" in f["texto"] for f in reales["fuentes"])


def test_archi_en_la_api_marca_sintetico_una_sola_vez(cliente: TestClient) -> None:
    hallazgos = cliente.get(f"{BASE}/licitaciones/{LICITACION}/hallazgos").json()
    fichas = [h for h in hallazgos if h["tipo"] == "ficha_proveedor"]
    assert fichas
    for h in fichas:
        textos_ = [f["texto"] for f in h["fuentes"]]
        assert not any("Last Planner" in t for t in textos_)
        assert sum("sintétic" in t for t in textos_) == (1 if h["ficticio"] else 0)


@pytest.mark.parametrize(("nombre", "esperado"), [
    ("Retiro de residuos a botadero autorizado", "retiro de residuos a botadero autorizado"),
    ("PVC sanitario 110 mm", "PVC sanitario 110 mm"), ("F30-1 vigente", "F30-1 vigente"),
    ("AutoCAD", "AutoCAD"), ("excavación", "excavación")])
def test_nombre_de_partida_a_media_frase(nombre: str, esperado: str) -> None:
    assert textos.a_media_frase(nombre) == esperado


def test_alerta_de_exclusion_sin_mayuscula_a_media_frase(cliente: TestClient) -> None:
    rk = cliente.get(f"{BASE}/licitaciones/{LICITACION}/ranking",
                     params={"preset": "integral"}).json()
    exclusiones = [a["texto"] for o in rk["oferentes"] for a in o["alertas_comerciales"]
                   if a["tipo"] == "exclusion"]
    assert exclusiones and all(re.match(r"Excluye ([a-zñáéíóú]|[A-Z0-9]{2,}|la partida)", t)
                               for t in exclusiones)


def test_bitacora_dice_subio_o_bajo_con_coma() -> None:
    versiones = {"oferente": "A", "versiones": [], "vigente": 2,
                 "cambios": {"a": 2, "de": 1, "total": {"diferencia_pct": 1.5},
                             "resumen": {"agregadas": 1, "quitadas": 0, "modificadas": 2}}}
    texto = agente_herramientas.resumir("versiones_cotizacion", versiones)
    assert texto == "A: v2 frente a v1, 3 partidas cambiaron y el total subió 1,5 %"
    presupuesto = {"total_presupuesto_clp": 1, "ficticio": False, "alertas_presupuesto": [{}],
                   "oferentes": [{"corto": "A", "vs_presupuesto": {"diferencia_pct": 3.2}},
                                 {"corto": "B", "vs_presupuesto": {"diferencia_pct": -1.0}}]}
    assert agente_herramientas.resumir("presupuesto", presupuesto) == (
        "Frente al presupuesto: A 3,2 % sobre, B 1 % bajo; 1 partida con presupuesto bajo")


def test_bitacora_guardada_antes_se_lee_sin_signos_ni_punto_decimal() -> None:
    assert textos.resumen_vigente("Es la v2: el total cambió -1.5% respecto de la v1.") == (
        "Es la v2: el total bajó 1,5 % respecto de la v1.")
    assert textos.resumen_vigente("Versiones corregidas: A v2 (+1.5% vs su versión anterior).") \
        == "Versiones corregidas: A v2, que sube 1,5 % frente a su versión anterior."
    pasos = textos.pasos_vigentes([{"n": 1, "resultado_resumido":
                                    "A: v2 vs v1, 3 partidas cambiaron, total +1.5%"}])
    assert pasos == [{"n": 1, "resultado_resumido":
                      "A: v2 vs v1, 3 partidas cambiaron y el total subió 1,5 %"}]
    assert textos.resumen_vigente("Vs presupuesto (ficticio): A +3.2%, B -1.0%; x") == (
        "Frente al presupuesto (ficticio): A 3,2 % sobre, B 1 % bajo; x")
    assert textos.resumen_vigente("Cierres reales: A cerró X con 4.5% de aumento.") == (
        "Cierres reales: A cerró X con 4,5 % de aumento.")


def test_porcentajes_del_cierre_con_coma_decimal() -> None:
    cierre = {"aumento_obra_pct": 4.5, "atraso_dias": 3, "precios_agregados": 2}
    motivo = pasos_flujo._cierre("A", cierre)["motivo"]
    assert "aumento de obra 4,5 %" in motivo
    ficha = {"oferente": "A", "cierres_reales": [{"obra": "X", "aumento_obra_pct": 4.5}]}
    assert "con 4,5 % de aumento" in agente_guion._frase_fichas([ficha])
    real = {"oferente": "A", "ppc": 80, "contratos": [],
            "cierres_reales": [{"obra": "X", "aumento_obra_pct": 4.5, "atraso_dias": 3}]}
    assert "con aumento 4,5 % y 3 días de atraso" in agente_herramientas.resumir(
        "ficha_proveedor", real)


def test_nota_de_condiciones_sin_jerga() -> None:
    assert "el código" not in condiciones_hallazgos.NOTA
    assert "tal como los escribió el oferente" in condiciones_hallazgos.NOTA


def test_recordatorio_con_la_fecha_de_la_app() -> None:
    texto = recordatorio._fecha_texto("2026-12-26T18:00:00-03:00")
    assert texto == f"{textos.fecha('2026-12-26')} a las 18:00"


def test_dato_porcentual_negativo_conserva_el_signo() -> None:
    assert textos.porcentaje_dato(-10.83) == "-10,8 %"
    assert textos.porcentaje_dato(4.5) == "4,5 %"
    cierre = {"aumento_obra_pct": -2.0, "atraso_dias": 0}
    assert "aumento de obra -2 %" in pasos_flujo._cierre("A", cierre)["motivo"]
    assert textos.resumen_vigente("A cerró X con -2.5% de aumento.") == (
        "A cerró X con -2,5 % de aumento.")
