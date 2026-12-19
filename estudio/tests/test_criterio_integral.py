"""Preset `integral`: pondera condiciones comerciales y presupuesto sin mover los presets viejos."""

from __future__ import annotations

import json
from io import BytesIO
from pathlib import Path

import pdfplumber
import pytest
from conftest import LICITACION
from fastapi.testclient import TestClient
from nextbrick_estudio.ajuste import ajustados
from nextbrick_estudio.config import Config
from nextbrick_estudio.criterio_integral import evaluar
from nextbrick_estudio.modelos import (
    Condiciones, Cotizacion, Dato, Exclusion, Origen, Resultado,
)
from nextbrick_estudio.pipeline import Recursos
from nextbrick_estudio.ponderar import ranking

BASE = "/api/estudio"
ELECTRICAS = "alto-maule-electricas"
CLAVES_ALERTA = {"tipo", "texto", "impacto", "puntos"}
# Foto de los rankings que usan el pitch y el video: (oferente_corto, posición, puntaje).
FOTO_DEMO = json.loads((Path(__file__).parent / "datos" / "rankings_demo.json")
                       .read_text(encoding="utf-8"))


@pytest.mark.parametrize("clave", sorted(FOTO_DEMO))
def test_presets_viejos_no_cambian_orden_ni_puntaje(cliente: TestClient, clave: str) -> None:
    lic, preset = clave.split("/")
    rk = cliente.get(f"{BASE}/licitaciones/{lic}/ranking", params={"preset": preset}).json()
    assert [[o["oferente_corto"], o["posicion"], o["puntaje"]]
            for o in rk["oferentes"]] == FOTO_DEMO[clave]


def test_presets_viejos_conservan_sus_pilares(cliente: TestClient) -> None:
    rk = cliente.get(f"{BASE}/licitaciones/{LICITACION}/ranking",
                     params={"preset": "equilibrado"}).json()
    assert "condiciones" not in rk["pilares"]
    assert all("condiciones" not in o["por_pilar"] for o in rk["oferentes"])


@pytest.mark.parametrize("lic", [LICITACION, ELECTRICAS])
def test_ranking_integral_pondera_condiciones(cliente: TestClient, lic: str) -> None:
    r = cliente.get(f"{BASE}/licitaciones/{lic}/ranking", params={"preset": "integral"})
    assert r.status_code == 200
    rk = r.json()
    assert rk["preset"] == "integral" and rk["pesos"]["condiciones"] > 0
    assert rk["pilares"]["condiciones"] > 0
    assert all(o["por_criterio"]["condiciones"] is not None for o in rk["oferentes"])


@pytest.mark.parametrize("preset", ["precio", "equilibrado", "cumplimiento", "integral"])
def test_alertas_comerciales_en_todo_preset(cliente: TestClient, preset: str) -> None:
    rk = cliente.get(f"{BASE}/licitaciones/{LICITACION}/ranking",
                     params={"preset": preset}).json()
    por = {o["oferente_corto"]: o["alertas_comerciales"] for o in rk["oferentes"]}
    assert all(CLAVES_ALERTA <= set(a) for alertas in por.values() for a in alertas)
    assert {a["tipo"] for a in por["Redes"]} >= {"validez_corta", "exclusion"}
    assert [a["tipo"] for a in por["Aqua"]] == ["anticipo_alto"]
    assert por["Cordillera"] == []


def test_redes_pierde_puntos_por_condiciones_aunque_su_total_no_cambie(
        cliente: TestClient) -> None:
    """Repaso de Felipe: Redes queda con 72 en equilibrado y en integral, pero sus condiciones
    sí le restan: integral también baja el peso de cumplimiento y plazo, donde Redes es débil,
    y eso compensa. `puntos_condiciones` dice cuánto le cuestan."""
    def por(preset: str) -> dict[str, dict]:
        rk = cliente.get(f"{BASE}/licitaciones/{LICITACION}/ranking",
                         params={"preset": preset}).json()
        return {o["oferente_corto"]: o for o in rk["oferentes"]}

    equilibrado, integral = por("equilibrado"), por("integral")
    redes = integral["Redes"]
    assert redes["puntaje"] == equilibrado["Redes"]["puntaje"]
    assert redes["por_criterio"]["condiciones"] < 100
    assert redes["puntos_condiciones"] > 0
    assert integral["Cordillera"]["puntos_condiciones"] == 0  # sin reparos, no pierde nada
    assert all(o["puntos_condiciones"] == 0 for o in equilibrado.values())


def test_descartar_el_hallazgo_quita_la_alerta(cliente: TestClient) -> None:
    hallazgos = cliente.get(f"{BASE}/licitaciones/{LICITACION}/hallazgos").json()
    anticipo = next(h for h in hallazgos if h["tipo"] == "anticipo_alto")
    cliente.post(f"{BASE}/hallazgos/{anticipo['id']}/decision", json={"decision": "descartar"})
    rk = cliente.get(f"{BASE}/licitaciones/{LICITACION}/ranking",
                     params={"preset": "integral"}).json()
    aqua = next(o for o in rk["oferentes"] if o["oferente_corto"] == "Aqua")
    assert aqua["alertas_comerciales"] == []
    assert aqua["por_criterio"]["condiciones"] == 100


@pytest.mark.parametrize("ruta", ["cuadro.xlsx", "informe.pdf"])
def test_descargas_aceptan_integral(cliente: TestClient, ruta: str) -> None:
    r = cliente.get(f"{BASE}/licitaciones/{LICITACION}/{ruta}", params={"criterio": "integral"})
    assert r.status_code == 200 and r.content


def test_informe_integral_explica_las_condiciones_de_la_mas_barata(cliente: TestClient) -> None:
    r = cliente.get(f"{BASE}/licitaciones/{LICITACION}/informe.pdf",
                    params={"criterio": "integral"})
    with pdfplumber.open(BytesIO(r.content)) as pdf:
        texto = " ".join((p.extract_text() or "") for p in pdf.pages)
    assert "también pesan sus condiciones comerciales" in " ".join(texto.split())


def test_adjudicar_con_integral(cliente: TestClient) -> None:
    rk = cliente.get(f"{BASE}/licitaciones/{LICITACION}/ranking",
                     params={"preset": "integral"}).json()
    r = cliente.post(f"{BASE}/licitaciones/{LICITACION}/adjudicacion",
                     json={"oferente": rk["oferentes"][0]["oferente"], "criterio": "integral"})
    assert r.status_code in (200, 201), r.text


def test_preset_desconocido_lista_integral(cliente: TestClient) -> None:
    r = cliente.get(f"{BASE}/licitaciones/{LICITACION}/ranking", params={"preset": "nada"})
    assert r.status_code == 422 and "integral" in r.text


# --- dos ofertas iguales salvo las condiciones ---------------------------------------------

def _gemela(resultado: Resultado, condiciones: Condiciones) -> Resultado:
    """La demo con una copia exacta del primer oferente que solo cambia sus condiciones."""
    base = resultado.cotizaciones[0]
    rec = base.recepcion.model_copy(update={"oferente": "Gemela SpA", "corto": "Gemela"})
    gemela = Cotizacion(**{**base.model_dump(), "recepcion": rec, "condiciones": condiciones})
    original = base.model_copy(update={"condiciones": Condiciones()})
    ficha = next(f for f in resultado.fichas if f.oferente == base.oferente)
    return resultado.model_copy(update={
        "cotizaciones": (original, gemela),
        "fichas": (ficha, ficha.model_copy(update={"oferente": "Gemela SpA"})),
        "alertas": ()})


def _orden(r: Resultado, preset: str, config: Config) -> tuple[list[str], list[int]]:
    ajust = ajustados(r.cotizaciones, ())
    extras = {o: e.indicadores for o, e in evaluar(r, ajust, {}, config).items()}
    rk = ranking(r.cotizaciones, ajust, r.fichas, preset, config, extras=extras)
    return [f.corto for f in rk.filas], [f.puntaje for f in rk.filas]


ORIGEN = Origen(archivo="gemela.xlsx", hoja="Notas", fila=1)


def _validez_corta() -> Condiciones:
    return Condiciones(validez_dias=Dato(valor=3, texto="Validez: 3 días", origen=ORIGEN))


def _exclusion(resultado: Resultado) -> Condiciones:
    codigo = next(l.codigo for l in resultado.cotizaciones[0].lineas if l.codigo)
    return Condiciones(exclusiones=(Exclusion(texto="lo de la partida", codigos=(codigo,),
                                              origen=ORIGEN),))


@pytest.mark.parametrize("condiciones", ["validez", "exclusion"])
def test_integral_baja_a_la_gemela_con_malas_condiciones(
        resultado: Resultado, recursos: Recursos, condiciones: str) -> None:
    cond = _validez_corta() if condiciones == "validez" else _exclusion(resultado)
    r = _gemela(resultado, cond)
    corto = r.cotizaciones[0].recepcion.corto
    orden, puntajes = _orden(r, "integral", recursos.config)
    assert orden == [corto, "Gemela"] and puntajes[0] > puntajes[1]
    _, iguales = _orden(r, "equilibrado", recursos.config)
    assert iguales[0] == iguales[1]  # sin `integral` las condiciones no pesan


def test_gemela_trae_la_alerta_con_su_impacto(resultado: Resultado, recursos: Recursos) -> None:
    r = _gemela(resultado, _validez_corta())
    ev = evaluar(r, ajustados(r.cotizaciones, ()), {}, recursos.config)
    alerta = ev["Gemela SpA"].alertas[0]
    assert alerta["tipo"] == "validez_corta" and alerta["impacto"] == "alto"
    assert alerta["puntos"] == 30
    assert ev["Gemela SpA"].indicadores["condiciones_comerciales"] == pytest.approx(0.7)
