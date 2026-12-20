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


def test_resumen_cuenta_todos_los_hallazgos_nuevos_del_correo(cliente: TestClient) -> None:
    """La cotización de un oferente también levanta hallazgos de los otros (con tres ofertas
    recién se comparan precios): el resumen del correo los cuenta todos, no solo los propios."""
    d = _enviar(cliente, "<lota-conteo@gmail.example>")
    hallazgos = cliente.get(f"{BASE}/licitaciones/{LID}/hallazgos").json()
    assert d["hallazgos_nuevos_correo"] == len(hallazgos) > 0


def _bandeja(c: TestClient) -> list[dict]:
    return c.get(f"{BASE}/ingesta/bandeja").json()


def test_tras_limpiar_demo_el_correo_nuevo_aparece_en_la_bandeja(cliente: TestClient) -> None:
    """Limpiar, correo, limpiar, correo: el segundo correo se ve en la bandeja (el archivado no
    lo tapa), aunque traiga el mismo Message-ID que el archivado."""
    for message_id in ("<lota-a@gmail.example>", "<lota-b@gmail.example>",
                       "<lota-b@gmail.example>"):
        assert cliente.post(f"{BASE}/demo/reiniciar").status_code == 200
        assert not [c for c in _bandeja(cliente) if c.get("licitacion_id") == LID]
        d = _enviar(cliente, message_id)
        assert d["estado"] == "procesado" and not d.get("duplicado"), d
        visibles = [c for c in _bandeja(cliente) if c.get("licitacion_id") == LID]
        assert [c["id"] for c in visibles] == [d["id"]]
        assert visibles[0]["resumen"]["hallazgos_nuevos"] > 0


def test_reenvio_del_mismo_mensaje_sigue_siendo_duplicado(cliente: TestClient) -> None:
    primero = _enviar(cliente, "<lota-dup@gmail.example>")
    otra = _enviar(cliente, "<lota-dup@gmail.example>")
    assert otra["duplicado"] and otra["id"] == primero["id"]
    assert len([c for c in _bandeja(cliente) if c.get("licitacion_id") == LID]) == 1


def test_el_correo_se_ve_como_procesando_mientras_se_carga(cliente: TestClient,
                                                           monkeypatch: pytest.MonkeyPatch
                                                           ) -> None:
    from nextbrick_estudio import ingesta_correo

    vistos: list[list[str]] = []
    original = ingesta_correo._clasificar_y_cargar

    def espiar(*args: object, **kwargs: object) -> dict:
        vistos.append([c["estado"] for c in _bandeja(cliente)])
        return original(*args, **kwargs)

    monkeypatch.setattr(ingesta_correo, "_clasificar_y_cargar", espiar)
    _enviar(cliente, "<lota-procesando@gmail.example>")
    assert vistos == [["procesando"]]


class _Corte(BaseException):
    """La función de Vercel se corta a medias (no es una excepción que el código atrape)."""


def test_correo_cortado_a_medias_se_reprocesa_con_el_reintento(cliente: TestClient,
                                                               monkeypatch: pytest.MonkeyPatch
                                                               ) -> None:
    """Si el proceso muere después de crear la licitación pero antes de cerrar el correo, el
    correo queda visible como `procesando`; vencido ese plazo, el reintento del proveedor (mismo
    Message-ID) lo procesa de nuevo en el mismo registro en vez de tomarlo por duplicado."""
    from nextbrick_estudio import ingesta_correo

    original = ingesta_correo._clasificar_y_cargar

    def cortar(*args: object, **kwargs: object) -> dict:
        raise _Corte

    monkeypatch.setattr(ingesta_correo, "_clasificar_y_cargar", cortar)
    with pytest.raises(_Corte):
        _enviar(cliente, "<lota-corte@gmail.example>")
    [colgado] = _bandeja(cliente)
    assert colgado["estado"] == "procesando"
    monkeypatch.setattr(ingesta_correo, "_clasificar_y_cargar", original)
    monkeypatch.setattr(ingesta_correo, "PROCESANDO_VENCE_S", -1)
    d = _enviar(cliente, "<lota-corte@gmail.example>")
    assert d["estado"] == "procesado" and not d.get("duplicado") and d["id"] == colgado["id"]
    assert [c["id"] for c in _bandeja(cliente)] == [colgado["id"]]
