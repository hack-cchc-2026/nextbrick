"""«Reiniciar demo» de la obra real de Lota: `sin_licitacion` la borra y el correo `[NB:nueva]`
del guion (Camino B: itemizado + 6 cotizaciones) la vuelve a crear con el MISMO id; se puede
repetir cuantas veces se quiera."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.ingesta_bandeja import BandejaMemoria
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.modelos import ValorUF
from nextbrick_estudio.repositorio import RepositorioMemoria

from scripts import generar_respaldos_lota as gen

BASE = "/api/estudio"
SECRETO = "secreto-de-prueba"
LID = gen.ID_PRODUCCION
OBRA = gen.CARPETA


@pytest.fixture
def cliente(uf: ValorUF, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("INGESTA_SECRETO", SECRETO)
    servicio = crear_servicio_demo(uf=uf, repo=RepositorioMemoria())
    bandeja = BandejaMemoria()
    lim = LimitePorIP(maximo=1000)
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None, bandeja_correo=lambda: bandeja,
                                    limite_ingesta=lim, limite_creaciones=lim,
                                    limite_subidas=lim, limite_historico=lim), prefix=BASE)
    c = TestClient(app)
    historico = OBRA / "historico-proveedores.csv"
    r = c.post(f"{BASE}/historico/proveedores", params={"modo": "sumar"},
               files={"archivo": (historico.name, historico.read_bytes(), "text/csv")})
    assert r.status_code == 200, r.text
    return c


def _reiniciar(c: TestClient, punto: str | None = None):
    return c.post(f"{BASE}/licitaciones/{LID}/reiniciar-demo",
                  params={"punto": punto} if punto else None)


def _enviar(c: TestClient, message_id: str, cotizaciones: bool = True) -> dict:
    r = c.post(f"{BASE}/ingesta/correo", headers={"X-Ingesta-Secreto": SECRETO},
               json=gen.correo_nueva(message_id, cotizaciones))
    assert r.status_code == 200, r.text
    return r.json()


def _listado(c: TestClient) -> dict:
    return {l["id"]: l for l in c.get(f"{BASE}/licitaciones").json()}


def test_disponible_aunque_no_exista_y_por_omision_sin_licitacion(cliente: TestClient) -> None:
    d = cliente.get(f"{BASE}/licitaciones/{LID}/reiniciar-demo")
    assert d.status_code == 200, d.text
    assert d.json()["punto_por_omision"] == "sin_licitacion"
    assert [p["punto"] for p in d.json()["puntos"]] == ["sin_licitacion", "cero", "completa"]
    r = _reiniciar(cliente)  # sin punto: sin_licitacion, y no existe: igual responde
    assert r.status_code == 200 and r.json()["punto"] == "sin_licitacion", r.text
    assert cliente.get(f"{BASE}/licitaciones/{LID}").status_code == 404


def test_reiniciar_y_reenviar_el_correo_varias_veces(cliente: TestClient) -> None:
    for ronda in range(2):
        assert _reiniciar(cliente, "sin_licitacion").status_code == 200
        assert cliente.get(f"{BASE}/licitaciones/{LID}").status_code == 404
        d = _enviar(cliente, f"<lota-ronda-{ronda}@gmail.example>")
        assert d["estado"] == "procesado" and d["licitacion_creada"], d
        assert d["licitacion_id"] == LID, d
        lic = _listado(cliente)[LID]
        assert lic["n_cotizaciones"] == 6 and lic["region"] == "08", lic
        assert lic["origen"] == "correo"
        assert lic["nombre"] == "Licitación Materiales proyecto 807 PMU-E · Lota"
        assert len([i for i in _listado(cliente) if i.startswith("licitacion-materiales")]) == 1
        ranking = cliente.get(f"{BASE}/licitaciones/{LID}/ranking").json()["oferentes"]
        assert ranking[0]["oferente"].startswith("COMERCIALIZADORA NUEVO D")


def test_cero_y_completa(cliente: TestClient) -> None:
    assert _reiniciar(cliente, "cero").status_code == 200
    lic = cliente.get(f"{BASE}/licitaciones/{LID}").json()
    assert lic["cotizaciones"] == [] and lic["region"] == "08"
    assert _reiniciar(cliente, "completa").status_code == 200
    assert _listado(cliente)[LID]["n_cotizaciones"] == 6
    # con la licitación viva, otro [NB:nueva] con el mismo itemizado no crea otra
    d = _enviar(cliente, "<lota-viva@gmail.example>", cotizaciones=False)
    assert d["licitacion_id"] == LID and _listado(cliente)[LID]["n_cotizaciones"] == 6


def test_respaldos_al_dia_con_la_obra(monkeypatch: pytest.MonkeyPatch) -> None:
    """Si cambian los archivos de la obra, hay que regenerar los respaldos (el script)."""
    monkeypatch.setenv("INGESTA_SECRETO", SECRETO)
    for nombre, datos in gen.generar().items():
        guardado = json.loads((OBRA / "respaldos" / nombre).read_text(encoding="utf-8"))
        assert datos == guardado, (f"respaldos/{nombre} desactualizado: correr "
                                   "uv run python scripts/generar_respaldos_lota.py")


def test_otro_itemizado_sin_codigos_no_cae_en_lota(tmp_path: Path) -> None:
    """La firma sin códigos (ítem, descripción, cantidad) distingue un itemizado cambiado."""
    from nextbrick_estudio import reinicio_demo
    from openpyxl import load_workbook

    original = gen.CORREO_DEMO / gen.ITEMIZADO
    assert reinicio_demo.obra_del_itemizado(original.name, original.read_bytes()) is not None
    libro = load_workbook(original)
    hoja = libro.active
    for fila in hoja.iter_rows():
        for celda in fila:
            if isinstance(celda.value, (int, float)) and not isinstance(celda.value, bool) \
                    and celda.column > 2:
                celda.value = celda.value + 1
    cambiado = tmp_path / gen.ITEMIZADO
    libro.save(cambiado)
    assert reinicio_demo.obra_del_itemizado(cambiado.name, cambiado.read_bytes()) is None
