"""El router cumple el contrato del front (`web/js/api.js` y `web/mock/*.json`)."""

from __future__ import annotations

import json
from pathlib import Path

from conftest import LICITACION
from fastapi.testclient import TestClient

MOCK = Path(__file__).resolve().parents[2] / "web" / "mock"
BASE = "/api/estudio"


def _mock(nombre: str) -> object:
    return json.loads((MOCK / f"{nombre}.json").read_text(encoding="utf-8"))


def _hallazgos(cliente: TestClient) -> list[dict]:
    r = cliente.get(f"{BASE}/licitaciones/{LICITACION}/hallazgos")
    assert r.status_code == 200
    return r.json()


def test_licitacion_tiene_las_claves_del_mock(cliente: TestClient) -> None:
    mock = _mock("licitacion")
    datos = cliente.get(f"{BASE}/licitaciones/{mock['id']}").json()
    assert set(mock) <= set(datos)
    assert set(datos["pasos"]) == set(mock["pasos"])
    assert (datos["nombre"], datos["obra"], datos["n_cotizaciones"]) == (
        mock["nombre"], mock["obra"], mock["n_cotizaciones"])
    assert set(datos["pasos"].values()) <= {"pendiente", "en_curso", "listo"}
    assert set(datos["pasos_detalle"]) == set(mock["pasos"]) | {"11"}


def test_hallazgos_tienen_las_claves_del_mock_por_tipo(cliente: TestClient) -> None:
    datos = _hallazgos(cliente)
    por_tipo = {h["tipo"]: h for h in datos}
    for h_mock in _mock("hallazgos"):
        tipo = "cantidad_alta" if (h_mock["delta_pct"] or 0) > 0 and h_mock["tipo"] == "cantidad_baja" \
            else h_mock["tipo"]
        assert set(h_mock) <= set(por_tipo[tipo]), tipo
        assert set(h_mock["fuente"]) == set(por_tipo[tipo]["fuente"])


def test_hallazgos_traen_nombres_legibles_y_diferencia(cliente: TestClient) -> None:
    datos = _hallazgos(cliente)
    pvc = next(h for h in datos if h["tipo"] == "cantidad_baja" and h["codigo"] == "NB-ALC-PVC-110")
    assert pvc["oferente_corto"] == "Redes"
    assert pvc["partida_nombre"] == "Cañería PVC 110 mm alcantarillado"
    assert pvc["unidad"] == "ML" and pvc["diferencia_clp"] > 14_000_000
    assert all(h["estado"] == "pendiente" for h in datos)
    assert all(h["fuentes"] for h in datos)  # ninguna alerta sin fuente
    assert len({h["id"] for h in datos}) == len(datos)
    ficha = next(h for h in datos if h["tipo"] == "ficha_proveedor")
    assert ficha["oferente"] == "Redes del Pacífico" and (ficha["valor"], ficha["referencia"]) == (2, 3)


def test_decision_cambia_el_estado(cliente: TestClient) -> None:
    h = _hallazgos(cliente)[0]
    r = cliente.post(f"{BASE}/hallazgos/{h['id']}/decision", json={"decision": "confirmar"})
    assert r.status_code == 200 and r.json()["estado"] == "confirmada"
    otra = next(x for x in _hallazgos(cliente) if x["id"] == h["id"])
    assert otra["estado"] == "confirmada"


def test_decision_invalida_o_desconocida(cliente: TestClient) -> None:
    h = _hallazgos(cliente)[0]
    assert cliente.post(f"{BASE}/hallazgos/{h['id']}/decision",
                        json={"decision": "adjudicar"}).status_code == 422
    assert cliente.post(f"{BASE}/hallazgos/no-existe/decision",
                        json={"decision": "confirmar"}).status_code == 404


def test_ranking_tiene_la_forma_del_mock_en_cada_preset(cliente: TestClient) -> None:
    mock = _mock("ranking")
    for preset, m in mock.items():
        datos = cliente.get(f"{BASE}/licitaciones/{LICITACION}/ranking",
                            params={"preset": preset}).json()
        assert set(m) <= set(datos)
        assert datos["pesos"] == m["pesos"]
        assert set(m["oferentes"][0]) <= set(datos["oferentes"][0])
        assert [o["posicion"] for o in datos["oferentes"]] == [1, 2, 3, 4, 5]
        assert sum(datos["pilares"].values()) == 100


def test_ranking_preset_desconocido(cliente: TestClient) -> None:
    r = cliente.get(f"{BASE}/licitaciones/{LICITACION}/ranking", params={"preset": "barato"})
    assert r.status_code == 422


def test_descartar_mueve_el_ranking(cliente: TestClient) -> None:
    def redes() -> dict:
        datos = cliente.get(f"{BASE}/licitaciones/{LICITACION}/ranking",
                            params={"preset": "precio"}).json()
        return next(o for o in datos["oferentes"] if o["oferente"] == "Redes del Pacífico")

    antes = redes()
    for h in _hallazgos(cliente):
        if h["oferente"] == "Redes del Pacífico" and h["paso"] == "04":
            cliente.post(f"{BASE}/hallazgos/{h['id']}/decision", json={"decision": "descartar"})
    despues = redes()
    assert antes["ajustado"] > antes["ofertado"] == despues["ajustado"]


def test_adjudicacion_la_registra_la_persona(cliente: TestClient) -> None:
    r = cliente.post(f"{BASE}/licitaciones/{LICITACION}/adjudicacion",
                     json={"oferente": "Sanitaria Cordillera"})
    assert r.status_code == 200
    assert {"licitacion": LICITACION, "oferente": "Sanitaria Cordillera"}.items() <= r.json().items()
    lic = cliente.get(f"{BASE}/licitaciones/{LICITACION}").json()
    assert lic["adjudicacion"]["oferente"] == "Sanitaria Cordillera"
    assert cliente.post(f"{BASE}/licitaciones/{LICITACION}/adjudicacion",
                        json={"oferente": "Nadie SpA"}).status_code == 404


def test_reiniciar_deja_todo_pendiente_y_sin_adjudicacion(cliente: TestClient) -> None:
    h = _hallazgos(cliente)[0]
    cliente.post(f"{BASE}/hallazgos/{h['id']}/decision", json={"decision": "confirmar"})
    cliente.post(f"{BASE}/licitaciones/{LICITACION}/adjudicacion",
                 json={"oferente": "Sanitaria Cordillera"})
    r = cliente.post(f"{BASE}/licitaciones/{LICITACION}/reiniciar")
    assert r.status_code == 200 and r.json() == {"ok": True}
    assert all(x["estado"] == "pendiente" for x in _hallazgos(cliente))
    assert cliente.get(f"{BASE}/licitaciones/{LICITACION}").json()["adjudicacion"] is None
    assert cliente.post(f"{BASE}/licitaciones/otra/reiniciar").status_code == 404


def test_licitacion_desconocida(cliente: TestClient) -> None:
    assert cliente.get(f"{BASE}/licitaciones/otra").status_code == 404
    assert cliente.get(f"{BASE}/licitaciones/otra/hallazgos").status_code == 404


def test_contexto_cad_sigue_el_contrato_de_vicente(cliente: TestClient) -> None:
    datos = cliente.get(f"{BASE}/licitaciones/{LICITACION}/contexto-cad").json()
    assert {"licitacion", "proyecto_tipo", "uf_del_dia", "precios_uf", "pesos_mandante"} <= set(datos)
    acero = next(p for p in datos["precios_uf"] if p["codigo_nb"] == "NB-RSE-ACE-100")
    assert acero["region"] == "05" and acero["n_registros"] == 5
    assert acero["historia_insuficiente"] is False and acero["fuentes"]
    assert sum(datos["pesos_mandante"].values()) == 100


def test_contexto_cad_trae_la_adjudicacion_vigente_o_null(cliente: TestClient) -> None:
    url = f"{BASE}/licitaciones/{LICITACION}/contexto-cad"
    assert cliente.get(url).json()["adjudicacion"] is None
    oferente = cliente.get(f"{BASE}/licitaciones/{LICITACION}/ranking").json()[
        "oferentes"][0]["oferente"]
    assert cliente.post(f"{BASE}/licitaciones/{LICITACION}/adjudicacion",
                        json={"oferente": oferente}).status_code == 200
    adj = cliente.get(url, params={"preset": "precio"}).json()["adjudicacion"]
    assert adj["oferente"] == oferente and adj["oferente_corto"] and adj["fecha"]
    assert adj["preset"] == "precio"


def test_servicio_por_defecto_con_base_caida_sirve_la_demo_desde_memoria(
        monkeypatch, uf) -> None:
    from nextbrick_estudio import api
    from nextbrick_estudio.repositorio import RepositorioMemoria

    monkeypatch.setenv("DATABASE_URL", "postgresql://u:secreto@127.0.0.1:1/nada")
    monkeypatch.setattr(api, "obtener_uf", lambda _config: uf)
    api.servicio_por_defecto.cache_clear()
    try:
        servicio = api.servicio_por_defecto()
        assert isinstance(servicio._repo, RepositorioMemoria)
        assert api.servicio_por_defecto() is servicio  # se elige una sola vez
        assert servicio.hallazgos(LICITACION)
    finally:
        api.servicio_por_defecto.cache_clear()


def test_servicio_con_uf_ficticia_reintenta_cada_minuto_sin_pedir_red_en_cada_request(
        monkeypatch, uf) -> None:
    from nextbrick_estudio import api

    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("POSTGRES_URL", raising=False)
    real = uf.model_copy(update={"valor_clp": 41582.1, "ficticio": False})
    respuestas = [uf, uf, real]
    pedidos: list[int] = []

    def obtener(_config):
        pedidos.append(1)
        return respuestas[len(pedidos) - 1]

    monkeypatch.setattr(api, "obtener_uf", obtener)
    reloj = [1000.0]
    servicio_demo = api.ServicioDemo(reloj=lambda: reloj[0])

    inicial = servicio_demo()
    assert servicio_demo() is inicial and len(pedidos) == 1  # antes del minuto no pide red
    reloj[0] += api.REINTENTO_UF_S
    assert servicio_demo() is inicial and len(pedidos) == 2  # sigue ficticia: no reconstruye
    reloj[0] += api.REINTENTO_UF_S
    nuevo = servicio_demo()
    assert nuevo is not inicial and len(pedidos) == 3
    lic = next(iter(nuevo._resultados))
    assert nuevo.resultado(lic).uf.ficticio is False
    reloj[0] += 10 * api.REINTENTO_UF_S
    assert servicio_demo() is nuevo and len(pedidos) == 3  # con UF real no vuelve a pedir


def test_cada_hallazgo_trae_campos_legibles(cliente: TestClient) -> None:
    datos = _hallazgos(cliente)
    assert len(datos) == 13  # 9 de cantidades, precios y fichas + 4 de condiciones comerciales
    assert all(h["oferente_corto"] for h in datos)
    assert all(h["partida_nombre"] for h in datos if h["codigo"])
    cantidades = [h for h in datos if h["tipo"] in ("cantidad_baja", "cantidad_alta", "omision")]
    assert cantidades and all(h["diferencia_clp"] > 0 for h in cantidades)


def _dudoso(cliente: TestClient) -> dict:
    return next(h for h in _hallazgos(cliente) if h["tipo"] == "codigo_dudoso")


def test_confirmar_la_partida_dudosa_la_aprende_y_reiniciar_la_olvida(cliente: TestClient) -> None:
    h = _dudoso(cliente)
    assert (h["oferente_corto"], h["partida_nombre"]) == ("Aqua", "Cañería PVC 75 mm alcantarillado")
    assert h["estado"] == "pendiente" and h["sinonimo_aprendido"] is None
    r = cliente.post(f"{BASE}/hallazgos/{h['id']}/decision", json={"decision": "confirmar"}).json()
    assert r["estado"] == "confirmada"
    assert r["sinonimo_aprendido"]["codigo"] == "NB-ALC-PVC-075"
    assert r["sinonimo_aprendido"]["texto"] == "Tubería sanitaria tipo pesado"
    assert _dudoso(cliente)["sinonimo_aprendido"]["codigo"] == "NB-ALC-PVC-075"

    cliente.post(f"{BASE}/licitaciones/{LICITACION}/reiniciar")
    otra_vez = _dudoso(cliente)
    assert otra_vez["id"] == h["id"]
    assert otra_vez["estado"] == "pendiente" and otra_vez["sinonimo_aprendido"] is None


def test_ficha_no_repite_fuentes(cliente: TestClient) -> None:
    for ficha in (h for h in _hallazgos(cliente) if h["tipo"] == "ficha_proveedor"):
        textos = [f["texto"] for f in ficha["fuentes"]]
        assert len(textos) == len(set(textos)), textos


def test_omision_trae_al_que_omitio_en_la_comparacion(cliente: TestClient) -> None:
    om = next(h for h in _hallazgos(cliente) if h["tipo"] == "omision")
    suyo = [c for c in om["comparacion"] if c["oferente"] == om["oferente"]]
    assert suyo == [{"oferente": om["oferente"], "oferente_corto": om["oferente_corto"],
                     "cantidad": 0, "omitio": True}]
