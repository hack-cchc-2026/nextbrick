"""Auditoría de las acciones que escriben y administración de sinónimos aprendidos."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import LICITACION
from fastapi import FastAPI
from fastapi.testclient import TestClient

from nextbrick_estudio import sinonimos
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.modelos import ValorUF

BASE = "/api/estudio"
LIC = f"{BASE}/licitaciones/{LICITACION}"
EJEMPLO = Path(__file__).resolve().parents[1] / "ejemplos" / "cotizacion-ejemplo.csv"
OFERENTE = "Montajes Quebrada Verde"
TEXTO_DUDOSO = "Tubería sanitaria tipo pesado"


@pytest.fixture
def cliente(uf: ValorUF) -> TestClient:
    servicio = crear_servicio_demo(uf=uf)
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None,
                                    limite_subidas=LimitePorIP(maximo=100),
                                    limite_agente=LimitePorIP(maximo=100)), prefix=BASE)
    return TestClient(app)


def _hallazgos(cliente: TestClient) -> list[dict]:
    return cliente.get(f"{LIC}/hallazgos").json()


def _auditoria(cliente: TestClient) -> list[dict]:
    r = cliente.get(f"{LIC}/auditoria")
    assert r.status_code == 200
    return r.json()


def _subir(cliente: TestClient, extra: str = "", **datos: str):
    contenido = EJEMPLO.read_bytes() + extra.encode("utf-8")
    return cliente.post(f"{LIC}/cotizaciones", data={"oferente": OFERENTE, **datos},
                        files={"archivo": ("cot.csv", contenido, "text/csv")})


# --- auditoría -------------------------------------------------------------------

def test_decidir_con_autor_deja_evento_con_antes_y_despues(cliente: TestClient) -> None:
    h = next(x for x in _hallazgos(cliente) if x["tipo"] != "codigo_dudoso")
    r = cliente.post(f"{BASE}/hallazgos/{h['id']}/decision",
                     json={"decision": "descartar", "autor": "  NdV  "})
    assert r.status_code == 200
    [evento] = _auditoria(cliente)
    assert evento["accion"] == "decidir_hallazgo" and evento["objetivo"] == h["id"]
    assert evento["licitacion_id"] == LICITACION and evento["autor"] == "NdV"
    assert evento["antes"] == {"estado": "pendiente"}
    assert evento["despues"] == {"estado": "descartada", "oferente": h["oferente"]}
    assert evento["fecha"]


def test_autor_por_cabecera_y_por_defecto(cliente: TestClient) -> None:
    h = _hallazgos(cliente)[0]
    url = f"{BASE}/hallazgos/{h['id']}/decision"
    cliente.post(url, json={"decision": "confirmar"}, headers={"X-Autor": "FM"})
    cliente.post(url, json={"decision": "descartar"})
    cliente.post(url, json={"decision": "confirmar", "autor": "x" * 100})
    autores = [e["autor"] for e in _auditoria(cliente) if e["accion"] == "decidir_hallazgo"]
    assert autores == ["FM", "sin nombre", "x" * 40]


def test_corregir_codigo_queda_registrado(cliente: TestClient) -> None:
    h = next(x for x in _hallazgos(cliente) if x["tipo"] == "codigo_dudoso")
    cliente.post(f"{BASE}/hallazgos/{h['id']}/decision",
                 json={"decision": "confirmar", "autor": "NdV"})
    correccion = next(e for e in _auditoria(cliente) if e["accion"] == "corregir_codigo")
    assert correccion["antes"] == {"codigo": None}
    assert correccion["despues"] == {"codigo": "NB-ALC-PVC-075"}
    aprendido = cliente.get(f"{BASE}/sinonimos").json()["aprendidos"]
    assert [(s["codigo"], s["autor"]) for s in aprendido] == [("NB-ALC-PVC-075", "NdV")]


def test_reiniciar_registra_su_evento_y_no_borra_la_auditoria(cliente: TestClient) -> None:
    oferente = cliente.get(f"{LIC}/ranking").json()["oferentes"][0]["oferente"]
    h = next(x for x in _hallazgos(cliente) if x["tipo"] != "codigo_dudoso")
    cliente.post(f"{BASE}/hallazgos/{h['id']}/decision", json={"decision": "confirmar"})
    cliente.post(f"{LIC}/adjudicacion", json={"oferente": oferente, "autor": "NdV"})
    r = cliente.post(f"{LIC}/reiniciar", json={"autor": "FM"})
    assert r.status_code == 200 and r.json() == {"ok": True}
    acciones = [e["accion"] for e in _auditoria(cliente)]
    assert acciones == ["decidir_hallazgo", "adjudicar", "reiniciar"]
    reinicio = _auditoria(cliente)[-1]
    assert reinicio["autor"] == "FM"
    assert reinicio["antes"] == {"decisiones": 1, "adjudicacion": oferente,
                                 "cotizaciones_subidas": 0}
    assert reinicio["despues"]["decisiones"] == 0 and reinicio["despues"]["adjudicacion"] is None
    assert cliente.post(f"{LIC}/reiniciar").status_code == 200  # sin cuerpo sigue funcionando


def test_subir_cotizacion_y_correr_agente_quedan_registrados(cliente: TestClient) -> None:
    assert _subir(cliente, autor="NdV").status_code == 200
    assert cliente.post(f"{LIC}/agente", params={"nueva": 1},
                        headers={"X-Autor": "FM"}).status_code == 200
    assert cliente.post(f"{LIC}/agente").status_code == 200  # desde caché: no escribe
    eventos = _auditoria(cliente)
    assert [(e["accion"], e["autor"]) for e in eventos] == [
        ("subir_cotizacion", "NdV"), ("correr_agente", "NdV"), ("correr_agente", "FM")]
    assert eventos[0]["objetivo"] == OFERENTE
    assert eventos[0]["despues"]["partidas_leidas"] == 15


def test_auditoria_de_licitacion_inexistente_da_404(cliente: TestClient) -> None:
    assert cliente.get(f"{BASE}/licitaciones/no-existe/auditoria").status_code == 404


def test_las_respuestas_existentes_no_cambian_de_forma(cliente: TestClient) -> None:
    h1, h2 = _hallazgos(cliente)[:2]
    sin = cliente.post(f"{BASE}/hallazgos/{h1['id']}/decision", json={"decision": "confirmar"})
    con = cliente.post(f"{BASE}/hallazgos/{h2['id']}/decision",
                       json={"decision": "confirmar", "autor": "NdV"})
    assert set(sin.json()) == set(h1) and set(con.json()) == set(h2)
    subida = _subir(cliente, autor="NdV").json()  # antes de adjudicar: adjudicada da 409
    assert set(subida) == {"oferente", "partidas_leidas", "reemplazada", "avisos_lectura",
                           "hallazgos_nuevos", "corrida_agente",
                           "version", "version_anterior", "ronda",
                           "rut_valido", "aviso_rut"}  # claves nuevas
    oferente = cliente.get(f"{LIC}/ranking").json()["oferentes"][0]["oferente"]
    adj = cliente.post(f"{LIC}/adjudicacion", json={"oferente": oferente, "autor": "NdV"})
    assert set(adj.json()) == {"licitacion", "oferente", "registrada_en",
                               "borro_cierre"}  # clave nueva (cierre del anterior)


# --- sinónimos -------------------------------------------------------------------

def _dudosos_subidos(respuesta: dict) -> list[dict]:
    return [h for h in respuesta["hallazgos_nuevos"]
            if h["tipo"] == "codigo_dudoso" and h.get("texto_original") == TEXTO_DUDOSO]


def test_agregar_y_borrar_sinonimo_cambia_la_normalizacion(cliente: TestClient) -> None:
    linea = f"{TEXTO_DUDOSO};ml;100;9.000,00;900.000\n"
    assert _dudosos_subidos(_subir(cliente, linea).json())  # sin sinónimo: la ve una persona

    r = cliente.post(f"{BASE}/sinonimos", json={"texto": TEXTO_DUDOSO,
                                                "codigo": "NB-ALC-PVC-075", "autor": "NdV"})
    assert r.status_code == 201
    sinonimo = r.json()
    assert (sinonimo["codigo"], sinonimo["autor"], sinonimo["origen"]) == (
        "NB-ALC-PVC-075", "NdV", "aprendido")
    assert sinonimo["usos"] >= 1  # la línea de la demo y la subida traen ese texto
    assert not _dudosos_subidos(_subir(cliente, linea).json())  # con sinónimo: código directo

    borrado = cliente.request("DELETE", f"{BASE}/sinonimos/{sinonimo['id']}",
                              json={"autor": "FM"})
    assert borrado.status_code == 200
    assert cliente.get(f"{BASE}/sinonimos").json()["aprendidos"] == []
    assert _dudosos_subidos(_subir(cliente, linea).json())  # otra vez dudosa

    globales = cliente.get(f"{BASE}/auditoria").json()
    cambios = [(e["accion"], e["autor"], e["licitacion_id"]) for e in globales
               if e["accion"].endswith("_sinonimo")]
    assert cambios == [("agregar_sinonimo", "NdV", None), ("borrar_sinonimo", "FM", None)]


def test_sinonimo_con_codigo_inexistente_o_texto_vacio_da_422(cliente: TestClient) -> None:
    r = cliente.post(f"{BASE}/sinonimos", json={"texto": "algo", "codigo": "NB-NO-EXISTE"})
    assert r.status_code == 422 and "no existe" in r.json()["detail"]
    assert cliente.post(f"{BASE}/sinonimos",
                        json={"texto": "   ", "codigo": "NB-ALC-PVC-075"}).status_code == 422
    assert cliente.get(f"{BASE}/sinonimos").json()["aprendidos"] == []
    assert cliente.get(f"{BASE}/auditoria").json() == []


def test_listado_separa_catalogo_y_borrar_inexistente_da_404(cliente: TestClient) -> None:
    datos = cliente.get(f"{BASE}/sinonimos").json()
    assert datos["aprendidos"] == [] and datos["catalogo"]
    assert all(s["origen"] == "catalogo" for s in datos["catalogo"])
    assert cliente.delete(f"{BASE}/sinonimos/no-existe").status_code == 404


# --- sinónimos en la auditoría de cada licitación y texto original ---------------

def test_eventos_de_sinonimos_aparecen_en_la_auditoria_de_la_licitacion(
        cliente: TestClient) -> None:
    sinonimo = cliente.post(f"{BASE}/sinonimos", json={"texto": TEXTO_DUDOSO,
                            "codigo": "NB-ALC-PVC-075", "autor": "NdV"}).json()
    cliente.post(f"{BASE}/sinonimos", json={"texto": "texto que ninguna línea trae",
                                            "codigo": "NB-ALC-PVC-075", "autor": "NdV"})
    cliente.request("DELETE", f"{BASE}/sinonimos/{sinonimo['id']}", json={"autor": "FM"})

    de_licitacion = [(e["accion"], e["autor"]) for e in _auditoria(cliente)
                     if e["accion"].endswith("_sinonimo")]
    assert de_licitacion == [("agregar_sinonimo", "NdV"), ("borrar_sinonimo", "FM")]
    globales = [e for e in cliente.get(f"{BASE}/auditoria").json()
                if e["accion"].endswith("_sinonimo")]
    assert len(globales) == 3 and all(e["licitacion_id"] is None for e in globales)


def test_evento_de_sinonimo_no_aparece_en_licitacion_sin_ese_texto(cliente: TestClient) -> None:
    cliente.post(f"{BASE}/sinonimos", json={"texto": "texto que ninguna línea trae",
                                            "codigo": "NB-ALC-PVC-075"})
    assert [e for e in _auditoria(cliente) if e["accion"] == "agregar_sinonimo"] == []


def test_listado_trae_texto_original_y_licitacion_origen(cliente: TestClient) -> None:
    nuevo = cliente.post(f"{BASE}/sinonimos", json={"texto": f"  {TEXTO_DUDOSO} ",
                                                    "codigo": "NB-ALC-PVC-075"}).json()
    assert nuevo["texto_original"] == TEXTO_DUDOSO and nuevo["licitacion_origen"] is None

    h = next(x for x in _hallazgos(cliente) if x["tipo"] == "codigo_dudoso")
    cliente.post(f"{BASE}/hallazgos/{h['id']}/decision", json={"decision": "confirmar"})
    aprendidos = cliente.get(f"{BASE}/sinonimos").json()["aprendidos"]
    desde_hallazgo = next(s for s in aprendidos if s["licitacion_origen"] == LICITACION)
    assert desde_hallazgo["texto_original"] == h["texto_original"]


def test_texto_original_de_un_sinonimo_antiguo_sale_de_las_lineas(uf: ValorUF) -> None:
    servicio = crear_servicio_demo(uf=uf)
    servicio.repo.guardar_sinonimo(TEXTO_DUDOSO, "NB-ALC-PVC-075", "NdV")
    fila = dict(servicio.repo.sinonimos_detalle()[0])
    antiguo = {**fila, "texto_original": None, "licitacion_origen": None}  # fila previa al cambio
    servicio.repo.sinonimos_detalle = lambda: (antiguo,)  # type: ignore[method-assign]
    [sinonimo] = sinonimos.listar(servicio)["aprendidos"]
    assert sinonimo["texto_original"] == TEXTO_DUDOSO and sinonimo["licitacion_origen"] is None
    antiguo_sin_lineas = {**antiguo, "texto_normalizado": "texto que ninguna linea trae"}
    servicio.repo.sinonimos_detalle = lambda: (antiguo_sin_lineas,)  # type: ignore[method-assign]
    assert sinonimos.listar(servicio)["aprendidos"][0]["texto_original"] is None


def test_post_sinonimo_dice_que_reemplazo(cliente: TestClient) -> None:
    nuevo = cliente.post(f"{BASE}/sinonimos", json={"texto": "tubo raro", "codigo": "NB-ALC-PVC-075"})
    assert nuevo.status_code == 201 and nuevo.json()["reemplazo"] is None
    igual = cliente.post(f"{BASE}/sinonimos", json={"texto": "Tubo  RARO", "codigo": "NB-ALC-PVC-075"})
    assert igual.json()["reemplazo"] is None  # ya llevaba al mismo código: nada que avisar
    otro = cliente.post(f"{BASE}/sinonimos", json={"texto": "tubo raro", "codigo": "NB-ALC-PVC-110"})
    assert otro.status_code == 201
    assert otro.json()["codigo"] == "NB-ALC-PVC-110"
    assert otro.json()["reemplazo"] == {"antes": "NB-ALC-PVC-075"}


def test_post_sinonimo_tiene_limite_por_ip(uf: ValorUF) -> None:
    servicio = crear_servicio_demo(uf=uf)
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None,
                                    limite_sinonimos=LimitePorIP(maximo=2)), prefix=BASE)
    cliente = TestClient(app)
    cuerpo = {"texto": "tubo raro", "codigo": "NB-ALC-PVC-075"}
    assert [cliente.post(f"{BASE}/sinonimos", json=cuerpo).status_code
            for _ in range(3)] == [201, 201, 429]
    r = cliente.post(f"{BASE}/sinonimos", json=cuerpo)
    assert r.status_code == 429 and r.headers["Retry-After"] == "60"
    otra_ip = cliente.post(f"{BASE}/sinonimos", json=cuerpo,
                           headers={"X-Forwarded-For": "10.0.0.9"})
    assert otra_ip.status_code == 201


def test_confirmar_con_otro_codigo_guarda_el_que_sugirio_uni(cliente: TestClient) -> None:
    h = next(x for x in _hallazgos(cliente) if x["tipo"] == "codigo_dudoso")
    sugerido = h["codigo"]
    assert h["codigo_sugerido"] == sugerido
    elegido = "NB-ALC-PVC-110" if sugerido != "NB-ALC-PVC-110" else "NB-ALC-PVC-075"
    r = cliente.post(f"{BASE}/hallazgos/{h['id']}/decision",
                     json={"decision": "confirmar", "codigo": elegido, "autor": "NdV"})
    assert r.status_code == 200, r.text
    assert (r.json()["codigo"], r.json()["codigo_sugerido"]) == (elegido, sugerido)
    despues = next(x for x in _hallazgos(cliente) if x["id"] == h["id"])
    assert (despues["codigo"], despues["codigo_sugerido"]) == (elegido, sugerido)
    evento = next(e for e in _auditoria(cliente) if e["accion"] == "decidir_hallazgo")
    assert evento["despues"]["codigo"] == elegido
    assert evento["despues"]["codigo_sugerido"] == sugerido
    # otras decisiones (no dudosas) no suman esas claves
    otro = next(x for x in _hallazgos(cliente) if x["tipo"] != "codigo_dudoso")
    assert "codigo_sugerido" not in otro
    cliente.post(f"{BASE}/hallazgos/{otro['id']}/decision", json={"decision": "descartar"})
    ultimo = [e for e in _auditoria(cliente) if e["accion"] == "decidir_hallazgo"][-1]
    assert set(ultimo["despues"]) == {"estado", "oferente"}
