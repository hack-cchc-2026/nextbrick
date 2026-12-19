"""Paso 11 · Cierre de contrato: lo que pasó en la obra vuelve a la ficha y al histórico."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.cierre_api import crear_router_cierre
from conftest import sin_uf_historica
from nextbrick_estudio.config import LICITACIONES_DEMO
from nextbrick_estudio.pipeline import cargar_recursos, procesar
from nextbrick_estudio.repositorio import RepositorioMemoria
from nextbrick_estudio.modelos import ValorUF
from nextbrick_estudio.validacion import instalar as instalar_validacion
from nextbrick_estudio.servicio import Servicio
from nextbrick_estudio.uf_historica import UFEnFecha

API = "/api/estudio"
LIC = "mirador-sanitarias"
OFERENTE = "Sanitaria Cordillera"  # ficha limpia en la demo: sin hallazgo de ficha
RUT = "76.111.111-1"
DEMO = Path(__file__).resolve().parents[1] / "demo"
OTRA = "prueba-mismo-proveedor"


@pytest.fixture
def servicio(uf: ValorUF) -> Servicio:
    return crear_servicio_demo(uf=uf)


@pytest.fixture
def cliente(servicio: Servicio) -> TestClient:
    return _cliente(servicio)


def _cliente(servicio: Servicio) -> TestClient:
    app = FastAPI()
    app.include_router(crear_router_cierre(lambda: servicio, uf_en=sin_uf_historica),
                       prefix=API)
    app.include_router(crear_router(lambda: servicio), prefix=API)
    instalar_validacion(app, prefijo=API)
    return TestClient(app)


def _neto(servicio: Servicio, oferente: str = OFERENTE) -> float:
    cot = next(c for c in servicio.resultado(LIC).cotizaciones if c.oferente == oferente)
    return cot.neto_ofertado


def _codigo_partida(servicio: Servicio) -> str:
    cot = next(c for c in servicio.resultado(LIC).cotizaciones if c.oferente == OFERENTE)
    return next(linea.codigo for linea in cot.lineas
                if linea.comparable and linea.cruda.pu and linea.cruda.cantidad)


def _cuerpo(servicio: Servicio, **extra: Any) -> dict[str, Any]:
    neto = _neto(servicio)
    codigo = _codigo_partida(servicio)
    return {"monto_final_clp": round(neto * 1.15), "fecha_termino": "2026-11-30",
            "atraso_dias": 20, "ppc": 70, "autor": "NV",
            "aumentos": [{"partida_codigo": codigo, "descripcion": "Más metros de cañería",
                          "monto_clp": round(neto * 0.15), "motivo": "Cambio de proyecto"}],
            **extra}


def _ficha(cliente: TestClient, lic: str, oferente: str) -> dict[str, Any] | None:
    return next((h for h in cliente.get(f"{API}/licitaciones/{lic}/hallazgos").json()
                 if h["tipo"] == "ficha_proveedor" and h["oferente"] == oferente), None)


def _adjudicar(cliente: TestClient, oferente: str = OFERENTE) -> None:
    r = cliente.post(f"{API}/licitaciones/{LIC}/adjudicacion", json={"oferente": oferente})
    assert r.status_code == 200


def test_cierre_empeora_la_ficha_y_alimenta_el_historico(cliente: TestClient,
                                                         servicio: Servicio) -> None:
    assert _ficha(cliente, LIC, OFERENTE) is None  # ficha limpia: no es hallazgo
    _adjudicar(cliente)
    codigo = _codigo_partida(servicio)

    r = cliente.post(f"{API}/licitaciones/{LIC}/cierre", json=_cuerpo(servicio))

    assert r.status_code == 200, r.text
    cuerpo = r.json()
    assert cuerpo["aumento_obra_pct"] == pytest.approx(15, abs=0.01)
    assert cuerpo["cierre"]["oferente"] == OFERENTE and cuerpo["cierre"]["rut"] == RUT
    assert cuerpo["cierre"]["origen"] == f"cierre:{LIC}"
    assert cuerpo["cierre"]["uf"]["aproximada"] is True  # sin UF histórica: la del día
    assert len(cuerpo["ficha_despues"]["contratos"]) == len(cuerpo["ficha_antes"]["contratos"]) + 1
    assert cuerpo["ficha_antes"]["destaca"] is False and cuerpo["ficha_despues"]["destaca"]
    puntaje = {i["clave"]: i["puntaje"] for i in cuerpo["ficha_antes"]["indicadores"]}
    despues = {i["clave"]: i["puntaje"] for i in cuerpo["ficha_despues"]["indicadores"]}
    assert despues["aumentos_de_obra"] < puntaje["aumentos_de_obra"]
    assert despues["atraso"] < puntaje["atraso"]
    assert cuerpo["ficha_despues"]["ppc"] == 70
    ajustado = next(p for p in cuerpo["precios_agregados"] if p["codigo"] == codigo)
    assert ajustado["pu_final_clp"] > ajustado["pu_clp"]
    assert all(p["origen"] == f"cierre:{LIC}" and p["uf_aproximada"]
               for p in cuerpo["precios_agregados"])

    # la memoria del cierre es para las licitaciones que vienen: aquí no nace un hallazgo
    assert _ficha(cliente, LIC, OFERENTE) is None
    vigente = servicio.recursos.proveedores[RUT]
    assert any(c["aumento_pct"] == pytest.approx(15, abs=0.01) and c["atraso_dias"] == 20
               and codigo in c["partidas_con_aumento"] for c in vigente["contratos"])
    historico = cliente.get(f"{API}/historico").json()
    assert historico["cierres"]["n"] == 1
    assert historico["cierres"]["precios"] == len(cuerpo["precios_agregados"])
    assert historico["precios"]["vigentes"] > historico["precios"]["demo"]
    assert cliente.get(f"{API}/licitaciones/{LIC}/cierre").json() == {
        **cuerpo, "cierre": {k: v for k, v in cuerpo["cierre"].items()
                             if k != "reemplaza_cierre_previo"}}
    eventos = cliente.get(f"{API}/licitaciones/{LIC}/auditoria").json()
    assert any(e["accion"] == "cerrar_contrato" and e["autor"] == "NV"
               for e in (eventos if isinstance(eventos, list) else eventos["eventos"]))


def test_ficha_nueva_en_licitacion_creada_con_el_mismo_rut(cliente: TestClient,
                                                           servicio: Servicio) -> None:
    """La memoria es por RUT: el contrato cerrado aparece en cualquier licitación donde cotice."""
    _adjudicar(cliente)
    cliente.post(f"{API}/licitaciones/{LIC}/cierre", json=_cuerpo(servicio))

    vigente = servicio.recursos.proveedores[RUT]

    assert any(c["obra"].startswith("Mirador del Puerto") and c["aumento_pct"] > 14
               for c in vigente["contratos"])


def test_reiniciar_borra_el_cierre_y_lo_que_aporto(cliente: TestClient,
                                                   servicio: Servicio) -> None:
    antes = len(servicio.recursos.historicos)
    _adjudicar(cliente)
    cliente.post(f"{API}/licitaciones/{LIC}/cierre", json=_cuerpo(servicio))
    assert len(servicio.recursos.historicos) > antes

    assert cliente.post(f"{API}/licitaciones/{LIC}/reiniciar").status_code == 200

    assert cliente.get(f"{API}/licitaciones/{LIC}/cierre").status_code == 404
    assert len(servicio.recursos.historicos) == antes
    assert _ficha(cliente, LIC, OFERENTE) is None
    assert cliente.get(f"{API}/historico").json()["cierres"]["n"] == 0


def test_borrar_historico_cargado_no_borra_cierres(cliente: TestClient,
                                                   servicio: Servicio) -> None:
    _adjudicar(cliente)
    cliente.post(f"{API}/licitaciones/{LIC}/cierre", json=_cuerpo(servicio))

    assert cliente.delete(f"{API}/historico/cargado").status_code == 200

    assert cliente.get(f"{API}/licitaciones/{LIC}/cierre").status_code == 200
    assert any(c["obra"].startswith("Mirador del Puerto")
               for c in servicio.recursos.proveedores[RUT]["contratos"])


def test_sin_adjudicar_es_409(cliente: TestClient, servicio: Servicio) -> None:
    r = cliente.post(f"{API}/licitaciones/{LIC}/cierre", json=_cuerpo(servicio))
    assert r.status_code == 409
    assert "adjudica" in r.json()["detail"]


def test_licitacion_inexistente_es_404(cliente: TestClient, servicio: Servicio) -> None:
    assert cliente.post(f"{API}/licitaciones/no-existe/cierre",
                        json=_cuerpo(servicio)).status_code == 404
    assert cliente.get(f"{API}/licitaciones/no-existe/cierre").status_code == 404
    assert cliente.get(f"{API}/licitaciones/{LIC}/cierre").status_code == 404


@pytest.mark.parametrize("cambio", [
    {"monto_final_clp": -1}, {"monto_final_clp": 0}, {"fecha_termino": "30-11-2026"},
    {"fecha_termino": "2026-13-01"}, {"atraso_dias": -3}, {"ppc": 140},
    {"aumentos": [{"descripcion": "x", "monto_clp": -5, "motivo": "y"}]},
    {"aumentos": [{"descripcion": "", "monto_clp": 5, "motivo": "y"}]},
])
def test_datos_invalidos_son_422(cliente: TestClient, servicio: Servicio,
                                 cambio: dict[str, Any]) -> None:
    _adjudicar(cliente)
    r = cliente.post(f"{API}/licitaciones/{LIC}/cierre", json=_cuerpo(servicio, **cambio))
    assert r.status_code == 422


@pytest.mark.parametrize(("cambio", "texto"), [
    ({"fecha_termino": "2999-01-01"}, "futura"),
    ({"aumentos": [{"partida_codigo": "NO-EXISTE", "descripcion": "x", "monto_clp": 5,
                    "motivo": "y"}]}, "NO-EXISTE"),
])
def test_cierre_que_no_cuadra_es_400(cliente: TestClient, servicio: Servicio,
                                     cambio: dict[str, Any], texto: str) -> None:
    _adjudicar(cliente)
    r = cliente.post(f"{API}/licitaciones/{LIC}/cierre", json=_cuerpo(servicio, **cambio))
    assert r.status_code == 400
    assert texto in r.json()["detail"]


def test_uf_historica_si_existe(servicio: Servicio, uf: ValorUF) -> None:
    historica = ValorUF(fecha="2026-11-30", valor_clp=uf.valor_clp * 2, fuente=uf.fuente,
                        ficticio=False)
    app = FastAPI()
    app.include_router(crear_router_cierre(lambda: servicio, lambda _d: UFEnFecha(historica, False)),
                       prefix=API)
    app.include_router(crear_router(lambda: servicio), prefix=API)
    cliente = TestClient(app)
    _adjudicar(cliente)

    cuerpo = cliente.post(f"{API}/licitaciones/{LIC}/cierre", json=_cuerpo(servicio)).json()

    assert cuerpo["cierre"]["uf"] == {"valor_clp": uf.valor_clp * 2, "fecha": "2026-11-30",
                                      "aproximada": False}
    assert not any(p["uf_aproximada"] for p in cuerpo["precios_agregados"])


def test_volver_a_cerrar_reemplaza(cliente: TestClient, servicio: Servicio) -> None:
    _adjudicar(cliente)
    cliente.post(f"{API}/licitaciones/{LIC}/cierre", json=_cuerpo(servicio))

    r = cliente.post(f"{API}/licitaciones/{LIC}/cierre",
                     json=_cuerpo(servicio, monto_final_clp=_neto(servicio), aumentos=[],
                                  atraso_dias=0))

    assert r.json()["cierre"]["reemplaza_cierre_previo"] is True
    assert r.json()["aumento_obra_pct"] == 0
    assert cliente.get(f"{API}/historico").json()["cierres"]["n"] == 1
    assert _ficha(cliente, LIC, OFERENTE) is None  # el contrato corregido ya no tiene problemas


def _servicio_con_otra_licitacion(uf: ValorUF, carpeta: Path) -> Servicio:
    """La demo más una licitación de prueba (otra obra) donde también cotiza Sanitaria
    Cordillera con el mismo RUT: las demo no comparten oferentes."""
    shutil.copytree(DEMO / LIC, carpeta)
    datos = json.loads((carpeta / "licitacion.json").read_text(encoding="utf-8"))
    datos["licitacion"] = {**datos["licitacion"], "id": OTRA, "obra": "Torre Lircay"}
    (carpeta / "licitacion.json").write_text(json.dumps(datos), encoding="utf-8")
    recursos = cargar_recursos()
    resultados = [procesar(c, recursos, uf) for c in (*LICITACIONES_DEMO, carpeta)]
    return Servicio(recursos, RepositorioMemoria(), {r.licitacion.id: r for r in resultados})


def test_cierre_no_agrega_hallazgo_en_su_licitacion_pero_si_en_otra(
        uf: ValorUF, tmp_path: Path) -> None:
    servicio = _servicio_con_otra_licitacion(uf, tmp_path / OTRA)
    cliente = _cliente(servicio)
    otra = OTRA
    ids_antes = {h["id"] for h in cliente.get(f"{API}/licitaciones/{LIC}/hallazgos").json()}
    assert _ficha(cliente, otra, OFERENTE) is None  # sin el cierre, ficha limpia en ambas
    _adjudicar(cliente)

    assert cliente.post(f"{API}/licitaciones/{LIC}/cierre",
                        json=_cuerpo(servicio)).status_code == 200

    ids_despues = {h["id"] for h in cliente.get(f"{API}/licitaciones/{LIC}/hallazgos").json()}
    assert ids_despues == ids_antes  # en mirador no nace ningún hallazgo nuevo
    ficha = _ficha(cliente, otra, OFERENTE)
    assert ficha is not None and ficha["rut"] == RUT  # en la otra sí, con el contrato cerrado
    assert any(c["obra"].startswith("Mirador del Puerto")
               and c["aumento_pct"] == pytest.approx(15, abs=0.01) for c in ficha["contratos"])


def _evento_reiniciar(cliente: TestClient) -> dict[str, Any]:
    eventos = cliente.get(f"{API}/licitaciones/{LIC}/auditoria").json()
    lista = eventos if isinstance(eventos, list) else eventos["eventos"]
    return [e for e in lista if e["accion"] == "reiniciar"][-1]


def test_reiniciar_dice_en_la_auditoria_si_borro_un_cierre(cliente: TestClient,
                                                         servicio: Servicio) -> None:
    _adjudicar(cliente)
    cliente.post(f"{API}/licitaciones/{LIC}/cierre", json=_cuerpo(servicio))

    cliente.post(f"{API}/licitaciones/{LIC}/reiniciar")
    con_cierre = _evento_reiniciar(cliente)["despues"]
    cliente.post(f"{API}/licitaciones/{LIC}/reiniciar")
    sin_cierre = _evento_reiniciar(cliente)["despues"]

    assert con_cierre["borro_cierre"] is True
    assert con_cierre["cierre_oferente"] == OFERENTE
    assert con_cierre["aumento_obra_pct"] == pytest.approx(15, abs=0.01)
    assert sin_cierre["borro_cierre"] is False and "cierre_oferente" not in sin_cierre


def test_422_explica_en_espanol_y_guarda_la_lista(cliente: TestClient,
                                                  servicio: Servicio) -> None:
    _adjudicar(cliente)
    r = cliente.post(f"{API}/licitaciones/{LIC}/cierre",
                     json=_cuerpo(servicio, monto_final_clp=0, fecha_termino="30-11-2026"))

    assert r.status_code == 422
    cuerpo = r.json()
    assert "monto_final_clp: debe ser mayor que 0;" in cuerpo["detail"]
    assert "fecha_termino: debe ser una fecha con formato AAAA-MM-DD" in cuerpo["detail"]
    assert {tuple(e["loc"]) for e in cuerpo["errores"]} >= {
        ("body", "monto_final_clp"), ("body", "fecha_termino")}


def test_422_de_un_aumento_dice_cual_y_falta_campo(cliente: TestClient,
                                                   servicio: Servicio) -> None:
    _adjudicar(cliente)
    cuerpo = _cuerpo(servicio, aumentos=[{"descripcion": "", "monto_clp": 5, "motivo": "y"}])
    del cuerpo["atraso_dias"]

    detalle = cliente.post(f"{API}/licitaciones/{LIC}/cierre", json=cuerpo).json()["detail"]

    assert "aumentos[0].descripcion: no puede estar vacío" in detalle
    assert "atraso_dias: es obligatorio" in detalle
