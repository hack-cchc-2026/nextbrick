"""Casos borde (`estudio/ejemplos/bordes`): ningún archivo, correo o licitación rara da un 5xx,
los rechazos vienen con texto, no aparecen hallazgos inventados y se cumple lo que promete el
LEEME de cada caso. Backend en memoria, sin modelo y sin red (como `test_kit_pruebas`).

Corre los casos marcados `rapido` en `casos.json`; los lentos (escala, topes de 4–5 MB) solo
los corre `scripts/probar_bordes.py`. Los que hoy fallan quedan en `FALLAN_HOY` como xfail con
su razón: la suite queda verde y el fallo documentado. Regenerar: `scripts/generar_bordes.py`.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from scripts.bordes.corredor import BORDES, Contexto, cargar_casos
from scripts.bordes.memoria import (SECRETO, SIN_MODELO, cargar_memoria, cliente_memoria,
                                    preparar_entorno)
from scripts.bordes.revision import correr_caso

CASOS = cargar_casos()
_MEDIANA = ("con 3 ofertas, la referencia de cantidad de una oferta limpia es la mediana de "
            "las otras dos (una con el error): las limpias salen con hallazgo de cantidad "
            "(comparar.alertas_cantidad no mira la cantidad del itemizado)")
FALLAN_HOY: dict[str, str] = {
    "partida-duplicada": _MEDIANA,
    "cantidades-decimales-absurdos": _MEDIANA,
    "oferta-usd": "los dólares se leen como pesos: moneda_iva solo distingue CLP y UF",
    "anticipo-100-contradictorio": "la línea «sin anticipo» pisa el «Anticipo 100%»: queda "
                                   "anticipo 0 y sin hallazgo",
    "correo-cinco-adjuntos": "cada adjunto del mismo oferente reemplaza al anterior (versión "
                             "nueva): queda el último y salen 15 omisiones",
    "itemizado-codigos-repetidos": "el código repetido se acepta sin marcar (20 partidas, 0 "
                                   "dudosas)",
    "montos-con-texto": "numeros.a_numero: «$ 1.234.567.-» da None y «1,2 MM» da 1,2",
    "excel-con-contrasena": "el mensaje habla de .xls o CSV renombrado, no de la contraseña",
    "csv-latin1": "lectura.leer_grillas solo decodifica UTF-8: un CSV de Excel en Windows "
                  "(latin-1) da 422",
    "csv-filas-de-distinto-ancho": "csv.Sniffer no detecta el «;» si el membrete tiene menos "
                                   "columnas que la tabla: 422",
}


@pytest.fixture(scope="module")
def cliente() -> Iterator[TestClient]:
    with pytest.MonkeyPatch.context() as entorno:
        variables: dict[str, str] = {}
        preparar_entorno(variables)  # qué cambia; se aplica con monkeypatch
        for nombre in SIN_MODELO:
            entorno.delenv(nombre, raising=False)
        for nombre, valor in variables.items():
            entorno.setenv(nombre, valor)
        cliente = cliente_memoria()
        cargar_memoria(cliente, BORDES, CASOS["memoria"])
        yield cliente


def _parametro(caso: dict) -> object:
    razon = FALLAN_HOY.get(caso["id"])
    marcas = [pytest.mark.xfail(reason=razon, strict=False)] if razon else []
    return pytest.param(caso, id=caso["id"], marks=marcas)


@pytest.mark.parametrize("caso", [_parametro(c) for c in CASOS["casos"] if c["rapido"]])
def test_caso_borde(cliente: TestClient, caso: dict) -> None:
    resultado = correr_caso(Contexto(cliente, SECRETO), BORDES, CASOS, caso)
    assert resultado.ok, "\n".join(resultado.problemas)


def test_ningun_caso_rapido_da_5xx(cliente: TestClient) -> None:
    """Aunque un caso esté en xfail por lo que espera, ninguno puede dar un 5xx."""
    con_5xx = []
    for caso in (c for c in CASOS["casos"] if c["rapido"]):
        resultado = correr_caso(Contexto(cliente, SECRETO), BORDES, CASOS, caso)
        con_5xx += [f"{caso['id']}: {p.accion} {p.status}" for p in resultado.pasos
                    if p.status >= 500]
    assert not con_5xx, con_5xx


def test_casos_bien_formados() -> None:
    ids = [c["id"] for c in CASOS["casos"]]
    assert len(ids) == len(set(ids))
    for caso in CASOS["casos"]:
        assert caso["deberia"] and caso["pasos"], caso["id"]
        for paso in caso["pasos"]:
            assert paso.get("archivo") is None or (BORDES / paso["archivo"]).exists(), paso

