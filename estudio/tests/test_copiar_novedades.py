"""POST /licitaciones/{id}/copiar y GET /licitaciones/{id}/novedades, /novedades."""

from __future__ import annotations

import time
from pathlib import Path

import pytest
from conftest import LICITACION
from fastapi import FastAPI
from fastapi.testclient import TestClient
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.modelos import ValorUF
from nextbrick_estudio.repositorio import RepositorioMemoria

BASE = "/api/estudio"
EJEMPLOS = Path(__file__).resolve().parents[1] / "ejemplos"
ITEMIZADO = EJEMPLOS / "itemizado-ejemplo.csv"
COTIZACION = EJEMPLOS / "cotizacion-ejemplo.csv"
OFERENTE = "Montajes Quebrada Verde"


def _cliente(uf: ValorUF, limite: LimitePorIP | None = None) -> TestClient:
    servicio = crear_servicio_demo(uf=uf, repo=RepositorioMemoria())
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None,
                                    limite_subidas=LimitePorIP(maximo=100),
                                    limite_agente=LimitePorIP(maximo=100),
                                    limite_creaciones=limite or LimitePorIP(maximo=100)),
                       prefix=BASE)
    return TestClient(app)


@pytest.fixture
def cliente(uf: ValorUF) -> TestClient:
    return _cliente(uf)


def _copiar(cliente: TestClient, origen: str = LICITACION, **cuerpo: str):
    return cliente.post(f"{BASE}/licitaciones/{origen}/copiar",
                        json={"nombre": "Sanitarias Torre Norte", **cuerpo})


def _subir(cliente: TestClient, lic: str, oferente: str = OFERENTE):
    return cliente.post(f"{BASE}/licitaciones/{lic}/cotizaciones", data={"oferente": oferente},
                        files={"archivo": (COTIZACION.name, COTIZACION.read_bytes(), "text/csv")})


def _novedades(cliente: TestClient, lic: str, **params: str) -> dict:
    r = cliente.get(f"{BASE}/licitaciones/{lic}/novedades", params=params)
    assert r.status_code == 200, r.text
    return r.json()


# --- copiar --------------------------------------------------------------------------------

def test_copiar_una_demo_trae_su_itemizado_y_no_sus_cotizaciones(cliente: TestClient) -> None:
    demo = next(l for l in cliente.get(f"{BASE}/licitaciones").json() if l["id"] == LICITACION)
    cliente.post(f"{BASE}/licitaciones/{LICITACION}/adjudicacion",
                 json={"oferente": cliente.get(f"{BASE}/licitaciones/{LICITACION}/ranking")
                       .json()["oferentes"][0]["oferente"]})
    r = _copiar(cliente, autor="NV")
    assert r.status_code == 201, r.text
    copia = r.json()
    assert copia["id"].startswith("sanitarias-torre-norte-") and copia["demo"] is False
    assert copia["copiada_de"] == LICITACION
    assert copia["region"] == demo["region"]  # heredada
    assert copia["partidas"] == demo["partidas"] > 0
    assert copia["n_cotizaciones"] == 0
    detalle = cliente.get(f"{BASE}/licitaciones/{copia['id']}").json()
    assert detalle["n_cotizaciones"] == 0 and detalle["adjudicacion"] is None
    assert cliente.get(f"{BASE}/licitaciones/{copia['id']}/hallazgos").json() == []
    assert cliente.get(f"{BASE}/licitaciones/{copia['id']}/agente").status_code == 404
    eventos = cliente.get(f"{BASE}/licitaciones/{copia['id']}/auditoria").json()
    assert [(e["accion"], e["objetivo"], e["autor"]) for e in eventos] == [
        ("copiar_licitacion", LICITACION, "NV")]


def test_copiar_una_creada_trae_su_itemizado_con_dudosas_y_sus_datos(
        cliente: TestClient) -> None:
    creada = cliente.post(f"{BASE}/licitaciones", data={
        "nombre": "Sanitarias Lircay", "obra": "Edificio Lircay", "region": "8",
        "especialidad": "Sanitarias", "criterio_mandante": "precio"},
        files={"itemizado": ("it.csv", ITEMIZADO.read_bytes(), "text/csv")}).json()
    assert _subir(cliente, creada["id"]).status_code == 200
    r = _copiar(cliente, creada["id"], region="13")
    assert r.status_code == 201, r.text
    copia = r.json()
    assert (copia["obra"], copia["especialidad"], copia["criterio_mandante"]) == (
        "Edificio Lircay", "Sanitarias", "precio")
    assert copia["region"] == "13"
    assert copia["partidas"] == creada["partidas"]
    assert copia["partidas_dudosas"] == creada["partidas_dudosas"] == 1
    assert [p["codigo"] for p in copia["itemizado"]] == [p["codigo"] for p in creada["itemizado"]]
    assert copia["n_cotizaciones"] == 0
    assert cliente.get(f"{BASE}/licitaciones/{copia['id']}").json()["n_cotizaciones"] == 0


def test_copiar_valida_404_400_y_429(uf: ValorUF) -> None:
    cliente = _cliente(uf, LimitePorIP(maximo=1))
    assert _copiar(cliente, "no-existe").status_code == 404
    assert _copiar(cliente, nombre="x").status_code == 400
    assert _copiar(cliente, region="99").status_code == 400
    assert _copiar(cliente).status_code == 201
    assert _copiar(cliente).status_code == 429


# --- novedades -----------------------------------------------------------------------------

def test_novedades_muestra_la_subida_y_la_corrida_en_orden(cliente: TestClient) -> None:
    copia = _copiar(cliente).json()
    subida = _subir(cliente, copia["id"])
    assert subida.status_code == 200, subida.text
    datos = _novedades(cliente, copia["id"])
    tipos = [n["tipo"] for n in datos["novedades"]]
    assert tipos == ["licitacion_creada", "cotizacion_recibida", "corrida_agente"]
    assert datos["no_vistas"] == 3 and datos["hasta"] == datos["novedades"][-1]["fecha"]
    llegada, corrida = datos["novedades"][1], datos["novedades"][2]
    assert OFERENTE in llegada["titulo"] and "15 partidas leídas" in llegada["detalle"]
    n = len(subida.json()["hallazgos_nuevos"])
    assert f"{n} hallazgo" in llegada["detalle"]
    assert corrida["enlace"] == {"corrida_id": subida.json()["corrida_agente"]["corrida_id"]}
    assert "hallazgo" in corrida["titulo"] and corrida["detalle"]
    assert all(set(x) == {"fecha", "licitacion_id", "tipo", "titulo", "detalle", "enlace"}
               for x in datos["novedades"])


def test_desde_filtra_lo_ya_visto(cliente: TestClient) -> None:
    copia = _copiar(cliente).json()
    visto = _novedades(cliente, copia["id"])["hasta"]
    time.sleep(1.1)  # las fechas van al segundo
    assert _subir(cliente, copia["id"]).status_code == 200
    datos = _novedades(cliente, copia["id"], desde=visto)
    assert [n["tipo"] for n in datos["novedades"]] == ["cotizacion_recibida", "corrida_agente"]
    assert datos["no_vistas"] == 2
    assert _novedades(cliente, copia["id"], desde=datos["hasta"])["novedades"] == []
    # con zona Z y sin zona (UTC) también
    assert _novedades(cliente, copia["id"], desde="2000-01-01T00:00:00Z")["no_vistas"] == 3
    assert _novedades(cliente, copia["id"], desde="2000-01-01T00:00:00")["no_vistas"] == 3


def test_novedades_404_y_desde_invalido(cliente: TestClient) -> None:
    assert cliente.get(f"{BASE}/licitaciones/no-existe/novedades").status_code == 404
    r = cliente.get(f"{BASE}/licitaciones/{LICITACION}/novedades", params={"desde": "ayer"})
    assert r.status_code == 400
    assert cliente.get(f"{BASE}/novedades", params={"desde": "ayer"}).status_code == 400


def test_novedades_de_consulta_y_adjudicacion(cliente: TestClient) -> None:
    hallazgo = cliente.get(f"{BASE}/licitaciones/{LICITACION}/hallazgos").json()[0]
    url = f"{BASE}/licitaciones/{LICITACION}/hallazgos/{hallazgo['id']}/consulta"
    assert cliente.post(url).status_code == 200
    assert cliente.post(f"{url}/enviada", json={}).status_code == 200, \
        cliente.post(f"{url}/enviada", json={}).text
    assert cliente.post(f"{url}/respuesta",
                        json={"texto": "El precio incluye flete."}).status_code == 200
    ganador = cliente.get(f"{BASE}/licitaciones/{LICITACION}/ranking").json()["oferentes"][0]
    cliente.post(f"{BASE}/licitaciones/{LICITACION}/adjudicacion",
                 json={"oferente": ganador["oferente"], "autor": "NV"})
    datos = _novedades(cliente, LICITACION)
    tipos = [n["tipo"] for n in datos["novedades"]]
    assert tipos == ["consulta_enviada", "consulta_respondida", "adjudicacion"]
    assert datos["novedades"][0]["enlace"] == {"hallazgo_id": hallazgo["id"]}
    assert "flete" in datos["novedades"][1]["detalle"]
    assert ganador["oferente"] in datos["novedades"][2]["titulo"]


def test_novedades_globales_juntan_licitaciones(cliente: TestClient) -> None:
    copia = _copiar(cliente).json()
    _subir(cliente, LICITACION)
    datos = cliente.get(f"{BASE}/novedades").json()
    lics = {n["licitacion_id"] for n in datos["novedades"]}
    assert {copia["id"], LICITACION} <= lics
    fechas = [n["fecha"] for n in datos["novedades"]]
    assert fechas == sorted(fechas) and len(datos["novedades"]) <= 50


def test_novedades_marca_la_cotizacion_que_llego_por_correo(
        uf: ValorUF, monkeypatch: pytest.MonkeyPatch) -> None:
    import base64

    from nextbrick_estudio.ingesta_bandeja import BandejaMemoria
    monkeypatch.setenv("INGESTA_SECRETO", "secreto-de-prueba-no-real")
    servicio = crear_servicio_demo(uf=uf, repo=RepositorioMemoria())
    bandeja = BandejaMemoria()
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None, bandeja_correo=lambda: bandeja,
                                    limite_ingesta=LimitePorIP(maximo=100)), prefix=BASE)
    cliente = TestClient(app)
    r = cliente.post(f"{BASE}/ingesta/correo", headers={
        "X-Ingesta-Secreto": "secreto-de-prueba-no-real"}, json={
        "de": f"{OFERENTE} <ventas@quebradaverde.cl>", "asunto": f"Cotización [NB:{LICITACION}]",
        "texto": "Adjunto.", "adjuntos": [{
            "nombre": "cotizacion.csv", "tipo": "text/csv",
            "contenido_base64": base64.b64encode(COTIZACION.read_bytes()).decode()}]})
    assert r.status_code == 200 and r.json()["estado"] == "procesado", r.text
    novedades = _novedades(cliente, LICITACION)["novedades"]
    assert [n["tipo"] for n in novedades] == ["cotizacion_recibida", "corrida_agente"]
    assert novedades[0]["titulo"] == f"Llegó por correo la cotización de {OFERENTE}"
    assert novedades[1]["enlace"] == {"corrida_id": r.json()["corrida_agente_id"]}


def test_copiar_trae_el_presupuesto_cargado_pero_no_el_ficticio_de_la_demo(
        cliente: TestClient) -> None:
    sin = _copiar(cliente).json()
    assert sin["presupuesto_copiado"] is False
    assert cliente.get(f"{BASE}/licitaciones/{sin['id']}/presupuesto").json()["total"] in (0, None)
    r = cliente.put(f"{BASE}/licitaciones/{LICITACION}/presupuesto",
                    json=[{"codigo": "NB-EXC-ZAN-000", "pu_estimado_clp": 12345}])
    assert r.status_code == 200, r.text
    copia = _copiar(cliente).json()
    assert copia["presupuesto_copiado"] is True
    ppto = cliente.get(f"{BASE}/licitaciones/{copia['id']}/presupuesto").json()
    fila = next(p for p in ppto["partidas"] if p["codigo"] == "NB-EXC-ZAN-000")
    assert fila["pu_estimado_clp"] == 12345 and fila["origen"] == "cargado"


def test_novedades_muestra_el_cierre_de_contrato(uf: ValorUF) -> None:
    from nextbrick_estudio import auditoria
    servicio = crear_servicio_demo(uf=uf, repo=RepositorioMemoria())
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None), prefix=BASE)
    auditoria.registrar(servicio.repo, licitacion_id=LICITACION, accion="cerrar_contrato",
                        objetivo="Hidro Sur", antes=None,
                        despues={"aumento_obra_pct": 15.0, "atraso_dias": 20,
                                 "precios_agregados": 3, "monto_final_clp": 1},
                        autor="NV")
    [cierre] = _novedades(TestClient(app), LICITACION)["novedades"]
    assert cierre["tipo"] == "cierre" and cierre["titulo"] == "Contrato cerrado con Hidro Sur"
    assert cierre["detalle"] == ("Aumento de obra 15.0 %, 20 días de atraso; "
                                 "3 precios al histórico.")


def test_copiar_trae_los_invitados_limpios_y_arranca_abierta(cliente: TestClient) -> None:
    origen = f"{BASE}/licitaciones/{LICITACION}"
    cliente.patch(origen, json={"fecha_cierre": "2027-01-10T18:00:00-03:00",
                                "estado": "cerrada"})
    faltante = "montajes-quebrada-verde"
    cliente.post(f"{origen}/invitados/{faltante}/declino", json={"motivo": "Sin capacidad"})
    originales = cliente.get(f"{origen}/invitados").json()["invitados"]
    assert len(originales) == 6

    r = _copiar(cliente)
    assert r.status_code == 201, r.text
    copia = r.json()
    assert copia["invitados_copiados"] == 6
    detalle = cliente.get(f"{BASE}/licitaciones/{copia['id']}").json()
    assert (detalle["estado"], detalle["fecha_cierre"]) == ("abierta", None)
    datos = cliente.get(f"{BASE}/licitaciones/{copia['id']}/invitados").json()
    assert sorted((i["nombre"], i["rut"], i["contacto"]) for i in datos["invitados"]) == sorted(
        (i["nombre"], i["rut"], i["contacto"]) for i in originales)
    assert {i["estado"] for i in datos["invitados"]} == {"invitado"}  # nadie cotizó ni declinó
    assert all(i["declino"] is None and i["recordatorios"] == 0
               and i["ultimo_recordatorio"] is None for i in datos["invitados"])
    assert _subir(cliente, copia["id"]).status_code == 200  # abierta: recibe cotizaciones


def test_copiar_sin_invitados_informa_cero(cliente: TestClient) -> None:
    creada = cliente.post(f"{BASE}/licitaciones", data={
        "nombre": "Sanitarias Lircay", "obra": "Edificio Lircay", "region": "8"},
        files={"itemizado": ("it.csv", ITEMIZADO.read_bytes(), "text/csv")}).json()
    r = _copiar(cliente, creada["id"])
    assert r.status_code == 201, r.text
    assert r.json()["invitados_copiados"] == 0


def test_novedad_de_copia_nombra_a_la_original_por_su_nombre(cliente: TestClient) -> None:
    nombre = next(l["nombre"] for l in cliente.get(f"{BASE}/licitaciones").json()
                  if l["id"] == LICITACION)
    copia = _copiar(cliente).json()
    [creada] = _novedades(cliente, copia["id"])["novedades"]
    assert creada["titulo"] == f"Licitación copiada de {nombre}"


def test_novedad_de_copia_usa_el_id_si_la_original_ya_no_existe(cliente: TestClient) -> None:
    original = _copiar(cliente, nombre="Original Borrable").json()
    copia = _copiar(cliente, original["id"]).json()
    assert cliente.delete(f"{BASE}/licitaciones/{original['id']}").status_code == 200
    [creada] = _novedades(cliente, copia["id"])["novedades"]
    assert creada["titulo"] == f"Licitación copiada de {original['id']}"


def test_corrida_sin_hallazgos_nuevos_no_sale_en_novedades(cliente: TestClient) -> None:
    copia = _copiar(cliente).json()
    assert _subir(cliente, copia["id"]).status_code == 200
    antes = _novedades(cliente, copia["id"])
    time.sleep(1.1)  # las fechas van al segundo
    r = cliente.post(f"{BASE}/licitaciones/{copia['id']}/agente", params={"nueva": "true"})
    assert r.status_code == 200, r.text
    despues = _novedades(cliente, copia["id"])
    assert [n["tipo"] for n in despues["novedades"]] == [
        "licitacion_creada", "cotizacion_recibida", "corrida_agente"]
    assert despues["no_vistas"] == 3 and despues["hasta"] == antes["hasta"]
    nada = _novedades(cliente, copia["id"], desde=antes["hasta"])
    assert nada == {**nada, "novedades": [], "no_vistas": 0, "hasta": None}
    globales = cliente.get(f"{BASE}/novedades", params={"desde": antes["hasta"]}).json()
    assert globales["no_vistas"] == 0 and globales["novedades"] == []
    assert all("nada nuevo" not in n["titulo"]
               for n in cliente.get(f"{BASE}/novedades").json()["novedades"])
