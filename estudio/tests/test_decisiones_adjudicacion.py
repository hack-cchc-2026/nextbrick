"""Huecos del flujo: código elegido para una línea dudosa, adjudicar por nombre corto, nada se
reemplaza después de adjudicar, `hallazgos_nuevos` sin repetidos y RUT del oferente en la web."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import LICITACION
from fastapi import FastAPI
from fastapi.testclient import TestClient
from nextbrick_estudio import invitados, licitaciones_creadas
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.modelos import ValorUF
from nextbrick_estudio.repositorio import RepositorioMemoria

BASE = "/api/estudio"
EJEMPLOS = Path(__file__).resolve().parents[1] / "ejemplos"
ITEMIZADO = EJEMPLOS / "itemizado-ejemplo.csv"
COTIZACION = EJEMPLOS / "cotizacion-ejemplo.csv"
CAMPOS = {"nombre": "Huecos del flujo", "obra": "Obra de prueba", "region": "5",
          "especialidad": "sanitarias"}
SIN_CANDIDATO = "Xyzzy qwerty plugh"  # ni diccionario ni sugerencia local: sin código
EXCAVACION = "NB-EXC-ZAN-000"
LINEA_ITEMIZADO = "Tubería sanitaria tipo pesado"  # dudosa del itemizado, sin sugerencia
RUT_CON_HISTORIA = "76.111.111-1"  # en datos/proveedores.json, con contratos


@pytest.fixture
def servicio(uf: ValorUF):
    return crear_servicio_demo(uf=uf, repo=RepositorioMemoria())


@pytest.fixture
def cliente(servicio) -> TestClient:
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None,
                                    limite_subidas=LimitePorIP(maximo=100),
                                    limite_invitados=LimitePorIP(maximo=100)), prefix=BASE)
    return TestClient(app)


def _crear(cliente: TestClient) -> str:
    r = cliente.post(f"{BASE}/licitaciones", data=CAMPOS,
                     files={"itemizado": ("itemizado.csv", ITEMIZADO.read_bytes(), "text/csv")})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _cotizacion(oferente: str, excavacion: str = "Excavacion zanja") -> bytes:
    texto = COTIZACION.read_text(encoding="utf-8").replace("Excavacion zanja", excavacion)
    return texto.replace("Montajes Quebrada Verde", oferente, 1).encode("utf-8")


def _subir(cliente: TestClient, lic: str, oferente: str, contenido: bytes | None = None,
           **campos: str):
    datos = _cotizacion(oferente) if contenido is None else contenido
    return cliente.post(f"{BASE}/licitaciones/{lic}/cotizaciones",
                        data={"oferente": oferente, **campos},
                        files={"archivo": ("cotizacion.csv", datos, "text/csv")})


def _hallazgos(cliente: TestClient, lic: str) -> list[dict]:
    return cliente.get(f"{BASE}/licitaciones/{lic}/hallazgos").json()


def _decidir(cliente: TestClient, hid: str, decision: str = "confirmar", **extra: str):
    return cliente.post(f"{BASE}/hallazgos/{hid}/decision", json={"decision": decision, **extra})


# --- 1. código elegido para una línea dudosa --------------------------------------------------


def test_confirmar_dudosa_de_cotizacion_con_codigo_elegido(cliente: TestClient) -> None:
    lic = _crear(cliente)
    oferente = "Excavaciones Raras"
    r = _subir(cliente, lic, oferente, _cotizacion(oferente, SIN_CANDIDATO))
    assert r.status_code == 200, r.text
    hallazgos = _hallazgos(cliente, lic)
    dudosa = next(h for h in hallazgos if h["tipo"] == "codigo_dudoso"
                  and h["texto_original"] == SIN_CANDIDATO)
    assert dudosa["codigo"] is None
    omision = [h for h in hallazgos if h["oferente"] == oferente and h["codigo"] == EXCAVACION
               and h["tipo"] != "codigo_dudoso"]
    assert omision, "sin la línea, el oferente aparece omitiendo la excavación"
    dudosas_antes = cliente.get(f"{BASE}/licitaciones/{lic}").json()["cotizaciones"][0][
        "lineas_dudosas"]

    datos = _decidir(cliente, dudosa["id"], codigo=EXCAVACION.lower())
    assert datos.status_code == 200, datos.text
    cuerpo = datos.json()
    assert cuerpo["estado"] == "confirmada" and cuerpo["codigo"] == EXCAVACION
    assert cuerpo["sinonimo_aprendido"]["codigo"] == EXCAVACION

    despues = _hallazgos(cliente, lic)
    confirmada = next(h for h in despues if h["id"] == dudosa["id"])
    assert confirmada["estado"] == "confirmada" and confirmada["codigo"] == EXCAVACION
    # entra a la comparación: ya no omite la excavación y deja de contar como dudosa
    assert not [h for h in despues if h["id"] in {o["id"] for o in omision}]
    detalle = cliente.get(f"{BASE}/licitaciones/{lic}").json()["cotizaciones"][0]
    assert detalle["lineas_dudosas"] == dudosas_antes - 1
    aprendidos = cliente.get(f"{BASE}/sinonimos").json()["aprendidos"]
    assert {(s["texto_original"], s["codigo"]) for s in aprendidos} >= {
        (SIN_CANDIDATO, EXCAVACION)}

    # descartar la devuelve a dudosa (y olvida el sinónimo)
    assert _decidir(cliente, dudosa["id"], "descartar").status_code == 200
    assert [h for h in _hallazgos(cliente, lic) if h["id"] in {o["id"] for o in omision}]


def test_codigo_que_no_esta_en_el_catalogo_o_en_otro_hallazgo_da_422(
        cliente: TestClient) -> None:
    lic = _crear(cliente)
    _subir(cliente, lic, "Otro", _cotizacion("Otro", SIN_CANDIDATO))
    hallazgos = _hallazgos(cliente, lic)
    dudosa = next(h for h in hallazgos if h["texto_original"] == SIN_CANDIDATO)
    r = _decidir(cliente, dudosa["id"], codigo="NB-NO-EXISTE")
    assert r.status_code == 422 and "catálogo" in r.json()["detail"]
    assert next(h for h in _hallazgos(cliente, lic)
                if h["id"] == dudosa["id"])["estado"] == "pendiente"
    otro = next(h for h in hallazgos if h["tipo"] != "codigo_dudoso")
    assert _decidir(cliente, otro["id"], codigo=EXCAVACION).status_code == 422


def test_linea_del_itemizado_sin_sugerencia_se_resuelve_con_codigo(cliente: TestClient) -> None:
    lic = _crear(cliente)
    url = f"{BASE}/licitaciones/{lic}"
    h = next(h for h in _hallazgos(cliente, lic)
             if h["oferente"] == licitaciones_creadas.OFERENTE_ITEMIZADO)
    assert h["texto_original"] == LINEA_ITEMIZADO and h["codigo"] is None
    codigo = "NB-ALC-PVC-110"
    assert cliente.put(f"{url}/presupuesto",
                       json=[{"codigo": codigo, "pu_estimado_clp": 1000}]).status_code == 200
    antes = cliente.get(url).json()["presupuesto"]["total"]

    # sin código no entra (como antes); con código sí
    assert _decidir(cliente, h["id"]).status_code == 200
    assert cliente.get(url).json()["presupuesto"]["total"] == antes
    r = _decidir(cliente, h["id"], codigo=codigo)
    assert r.status_code == 200 and r.json()["codigo"] == codigo
    assert cliente.get(url).json()["presupuesto"]["total"] == antes + 300 * 1000
    confirmada = next(x for x in _hallazgos(cliente, lic) if x["id"] == h["id"])
    assert confirmada["codigo"] == codigo and confirmada["estado"] == "confirmada"


def test_confirmar_la_dudosa_del_itemizado_suma_a_partidas(cliente: TestClient) -> None:
    lic = _crear(cliente)
    url = f"{BASE}/licitaciones/{lic}"

    def fila() -> dict:
        return next(f for f in cliente.get(f"{BASE}/licitaciones").json() if f["id"] == lic)

    antes, antes_fila = cliente.get(url).json()["partidas"], fila()
    assert antes_fila["partidas"] == antes and antes_fila["partidas_dudosas"] == 1
    h = next(h for h in _hallazgos(cliente, lic)
             if h["oferente"] == licitaciones_creadas.OFERENTE_ITEMIZADO)
    assert _decidir(cliente, h["id"]).status_code == 200  # sin código no entra: no cuenta
    assert cliente.get(url).json()["partidas"] == antes

    assert _decidir(cliente, h["id"], codigo="NB-ALC-PVC-110").status_code == 200
    assert cliente.get(url).json()["partidas"] == antes + 1
    assert fila()["partidas"] == antes + 1 and fila()["partidas_dudosas"] == 0


# --- 2. adjudicar por nombre corto ---------------------------------------------------------


def test_adjudicar_acepta_nombre_corto_sin_mayusculas_ni_tildes(cliente: TestClient) -> None:
    url = f"{BASE}/licitaciones/{LICITACION}/adjudicacion"
    r = cliente.post(url, json={"oferente": "redes del pacifico"})
    assert r.status_code == 200, r.text
    assert r.json()["oferente"] == "Redes del Pacífico"
    r = cliente.post(url, json={"oferente": "CORDILLERA"})  # el corto
    assert r.status_code == 200 and r.json()["oferente"] == "Sanitaria Cordillera"
    detalle = cliente.get(f"{BASE}/licitaciones/{LICITACION}").json()
    assert detalle["adjudicacion"]["oferente"] == "Sanitaria Cordillera"
    assert cliente.post(url, json={"oferente": "nadie"}).status_code == 404


def test_adjudicar_en_creada_con_nombre_en_minusculas(cliente: TestClient) -> None:
    lic = _crear(cliente)
    _subir(cliente, lic, "Hidro Sur")
    r = cliente.post(f"{BASE}/licitaciones/{lic}/adjudicacion", json={"oferente": "hidro sur"})
    assert r.status_code == 200 and r.json()["oferente"] == "Hidro Sur"


# --- 3. nada se reemplaza después de adjudicar; hallazgos nuevos de verdad ------------------


def test_despues_de_adjudicar_no_se_reemplaza_por_web_ni_por_versiones(
        cliente: TestClient, servicio) -> None:
    lic = _crear(cliente)
    url = f"{BASE}/licitaciones/{lic}"
    assert _subir(cliente, lic, "Hidro Sur").status_code == 200
    assert _subir(cliente, lic, "Hidro Sur", _cotizacion("Hidro Sur", "Excavación de zanja")
                  ).status_code == 200  # v2
    assert cliente.post(f"{url}/adjudicacion", json={"oferente": "Hidro Sur"}).status_code == 200
    vigente = cliente.get(f"{url}/cotizaciones/Hidro Sur/versiones").json()["vigente"]

    r = _subir(cliente, lic, "hidro sur")
    assert r.status_code == 409 and "adjudicada" in r.json()["detail"]
    r = cliente.post(f"{url}/cotizaciones/Hidro Sur/versiones/1/vigente", json={})
    assert r.status_code == 409 and "adjudicada" in r.json()["detail"]
    assert cliente.get(f"{url}/cotizaciones/Hidro Sur/versiones").json()["vigente"] == vigente
    # ni por el servicio directo (lo que usa el correo)
    cot = servicio.resultado(lic).cotizaciones[0]
    with pytest.raises(invitados.LicitacionCerrada):
        servicio.subir_version(lic, cot, "correo")


def test_hallazgos_nuevos_trae_solo_los_que_no_estaban(cliente: TestClient) -> None:
    lic = _crear(cliente)
    primera = _subir(cliente, lic, "Hidro Sur").json()
    assert primera["hallazgos_nuevos"]
    repetida = _subir(cliente, lic, "Hidro Sur").json()
    assert repetida["reemplazada"] is True and repetida["hallazgos_nuevos"] == []
    assert {h["id"] for h in primera["hallazgos_nuevos"]} <= {h["id"] for h in
                                                            _hallazgos(cliente, lic)}
    nueva = _subir(cliente, lic, "Hidro Sur", _cotizacion("Hidro Sur", SIN_CANDIDATO)).json()
    assert [h["texto_original"] for h in nueva["hallazgos_nuevos"]
            if h["tipo"] == "codigo_dudoso"] == [SIN_CANDIDATO]
    previos = {h["id"] for h in primera["hallazgos_nuevos"]}
    assert not previos & {h["id"] for h in nueva["hallazgos_nuevos"]}


# --- 4. RUT del oferente en la subida web -------------------------------------------------


def _cotizacion_de(cliente: TestClient, lic: str, oferente: str) -> dict:
    return next(c for c in cliente.get(f"{BASE}/licitaciones/{lic}").json()["cotizaciones"]
                if c["oferente"] == oferente)


def test_subida_con_rut_lo_guarda_y_trae_la_ficha(cliente: TestClient) -> None:
    lic = _crear(cliente)
    r = _subir(cliente, lic, "Constructora Nueva", rut="76111111-1")
    assert r.status_code == 200, r.text
    assert _cotizacion_de(cliente, lic, "Constructora Nueva")["rut"] == RUT_CON_HISTORIA
    ranking = cliente.get(f"{BASE}/licitaciones/{lic}/ranking").json()["oferentes"]
    assert next(o for o in ranking if o["oferente"] == "Constructora Nueva")[
        "sin_historia"] is False
    _subir(cliente, lic, "Sin Rut")
    assert _cotizacion_de(cliente, lic, "Sin Rut")["rut"] == "sin RUT"  # como antes


def test_rut_invalido_da_400(cliente: TestClient) -> None:
    lic = _crear(cliente)
    r = _subir(cliente, lic, "Constructora Nueva", rut="no-es-rut")
    assert r.status_code == 400 and "RUT" in r.json()["detail"]


def test_sin_rut_usa_el_del_invitado_que_calza(cliente: TestClient) -> None:
    lic = _crear(cliente)
    r = cliente.post(f"{BASE}/licitaciones/{lic}/invitados",
                     json=[{"nombre": "Hidráulica Sur", "rut": "76.333.333-3"}])
    assert r.status_code == 201, r.text
    assert _subir(cliente, lic, "hidraulica sur").status_code == 200
    assert _cotizacion_de(cliente, lic, "hidraulica sur")["rut"] == "76.333.333-3"
    # el RUT de la subida manda sobre el del invitado
    _subir(cliente, lic, "Hidráulica Sur", rut="77.222.222-2")
    assert _cotizacion_de(cliente, lic, "Hidráulica Sur")["rut"] == "77.222.222-2"
