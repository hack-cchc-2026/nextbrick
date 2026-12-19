"""P.U. de $1 (o $0) como marcador de «no oferto esta línea» (práctica de Mercado Público).

Real: en 926853-3-LP25 un oferente puso $1 en 11 de 13 líneas y salía 1.º con 100 puntos sin
ningún hallazgo. Esas líneas son omisiones: no suman al total y se valorizan con los demás."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import LICITACION
from fastapi import FastAPI
from fastapi.testclient import TestClient

from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.modelos import ValorUF

BASE = "/api/estudio"
LIC = f"{BASE}/licitaciones/{LICITACION}"
EJEMPLO = Path(__file__).resolve().parents[1] / "ejemplos" / "cotizacion-ejemplo.csv"
OFERENTE = "Montajes Quebrada Verde"
REALES = 2  # las 2 primeras filas mantienen su precio; el resto va a $1 o $0


@pytest.fixture
def cliente(uf: ValorUF) -> TestClient:
    servicio = crear_servicio_demo(uf=uf)
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None,
                                    limite_subidas=LimitePorIP(maximo=100)), prefix=BASE)
    return TestClient(app)


def _con_marcadores(pu: str = "1") -> bytes:
    filas = EJEMPLO.read_text(encoding="utf-8").splitlines()
    cuerpo = []
    for n, f in enumerate(filas[2:-1]):
        d, u, q, p, t = f.split(";")
        if n >= REALES:
            p, t = pu, q.replace(".", "") if pu == "1" else "0"
            d = f"{d} (No postulo)" if n == REALES else d
        cuerpo.append(";".join((d, u, q, p, t)))
    return ("\n".join([*filas[:2], *cuerpo]) + "\n").encode("utf-8")


def _subir(cliente: TestClient, contenido: bytes) -> dict:
    r = cliente.post(f"{LIC}/cotizaciones", data={"oferente": OFERENTE},
                     files={"archivo": ("cot.csv", contenido, "text/csv")})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.parametrize("pu", ["1", "0"])
def test_pu_simbolico_es_omision_y_no_gana_el_ranking(cliente: TestClient, pu: str) -> None:
    _subir(cliente, _con_marcadores(pu))
    hallazgos = [h for h in cliente.get(f"{LIC}/hallazgos").json() if h["oferente"] == OFERENTE]
    omisiones = [h for h in hallazgos if h["tipo"] == "omision"]
    assert len(omisiones) >= 10
    assert all(h["diferencia_clp"] and h["diferencia_clp"] > 0 for h in omisiones)
    textos = " ".join(f["texto"] for h in omisiones for f in h["fuentes"])
    assert "no oferta" in textos and f"${pu}" in textos
    filas = cliente.get(f"{LIC}/ranking").json()["oferentes"]
    mia = next(f for f in filas if f["oferente"] == OFERENTE)
    assert mia["posicion"] != 1
    assert mia["ajustado"] > mia["ofertado"] * 3  # las omisiones se valorizan con los demás


def test_precio_bajo_pero_real_no_es_marcador(cliente: TestClient) -> None:
    """Un P.U. de $2 o más es un precio (raro, pero precio): no se toca."""
    _subir(cliente, _con_marcadores("2"))
    hallazgos = [h for h in cliente.get(f"{LIC}/hallazgos").json()
                 if h["oferente"] == OFERENTE and h["tipo"] == "omision"]
    assert not any("no oferta" in f["texto"] for h in hallazgos for f in h["fuentes"])


def test_todas_las_lineas_en_1_se_rechaza_con_un_mensaje_claro(cliente: TestClient) -> None:
    filas = EJEMPLO.read_text(encoding="utf-8").splitlines()
    cuerpo = [";".join((*f.split(";")[:3], "1", f.split(";")[2].replace(".", "")))
              for f in filas[2:-1]]
    r = cliente.post(f"{LIC}/cotizaciones", data={"oferente": OFERENTE},
                     files={"archivo": ("cot.csv", ("\n".join([*filas[:2], *cuerpo]) + "\n")
                                        .encode(), "text/csv")})
    assert r.status_code == 422
    assert "$1" in r.json()["detail"]
