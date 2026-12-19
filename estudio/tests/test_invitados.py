"""Ciclo de vida de la licitación: cierre, estado, oferentes invitados y recordatorios."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from conftest import LICITACION
from fastapi import FastAPI
from fastapi.testclient import TestClient

from nextbrick_estudio import agente, gasto, invitados, textos
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.llm import Respuesta
from nextbrick_estudio.modelos import ValorUF
from nextbrick_estudio.recordatorio import BorradorRecordatorio
from nextbrick_estudio.repositorio import RepositorioMemoria

BASE = "/api/estudio"
LIC = f"{BASE}/licitaciones/{LICITACION}"
EJEMPLOS = Path(__file__).resolve().parents[1] / "ejemplos"
COTIZACION = EJEMPLOS / "cotizacion-ejemplo.csv"
ITEMIZADO = EJEMPLOS / "itemizado-ejemplo.csv"
FALTANTE = "Montajes Quebrada Verde"
FALTANTE_ID = "montajes-quebrada-verde"
CLAVES_LISTADO = {"id", "nombre", "obra", "region", "comuna", "ficticio", "n_cotizaciones",
                  "adjudicada", "demo", "especialidad", "criterio_mandante", "creada_en",
                  "partidas", "partidas_dudosas"}
CLAVES_DETALLE = {"id", "nombre", "obra", "n_cotizaciones", "pasos", "region", "comuna",
                  "ficticio", "uf_del_dia", "cotizaciones", "adjudicacion"}
NUEVAS = {"estado", "fecha_cierre", "dias_para_cierre", "invitados_pendientes"}


class LLMFalso:
    nombre = "anthropic"
    modelo = "falso"

    def __init__(self, cuerpo: str) -> None:
        self.cuerpo = cuerpo
        self.llamadas = 0

    def pedir(self, system, user, schema, documento_pdf=None, **_):
        self.llamadas += 1
        return Respuesta(BorradorRecordatorio(asunto="Recordatorio de cotización",
                                              cuerpo=self.cuerpo))


def _cliente(uf: ValorUF, llm=None) -> TestClient:
    servicio = crear_servicio_demo(uf=uf, repo=RepositorioMemoria())
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None, llm_respuestas=lambda: llm,
                                    limite_subidas=LimitePorIP(maximo=100),
                                    limite_invitados=LimitePorIP(maximo=100)), prefix=BASE)
    return TestClient(app)


@pytest.fixture
def cliente(uf: ValorUF) -> TestClient:
    return _cliente(uf)


def _subir(cliente: TestClient, oferente: str, url: str = LIC):
    return cliente.post(f"{url}/cotizaciones", data={"oferente": oferente},
                        files={"archivo": ("cot.csv", COTIZACION.read_bytes(), "text/csv")})


def _invitados(cliente: TestClient) -> dict:
    r = cliente.get(f"{LIC}/invitados")
    assert r.status_code == 200, r.text
    return r.json()


def _reloj(monkeypatch: pytest.MonkeyPatch, momento: datetime) -> None:
    monkeypatch.setattr(invitados, "ahora", lambda: momento)


def _auditoria(cliente: TestClient) -> list[dict]:
    datos = cliente.get(f"{LIC}/auditoria").json()
    return datos["eventos"] if isinstance(datos, dict) else datos


# --- precarga de la demo y estado de cada invitado -------------------------------------------

def test_demo_precarga_a_los_que_cotizaron_mas_uno_que_falta(cliente: TestClient) -> None:
    datos = _invitados(cliente)
    estados = {i["nombre"]: i["estado"] for i in datos["invitados"]}
    assert estados.pop(FALTANTE) == "invitado"
    assert len(estados) == 5 and set(estados.values()) == {"cotizó"}
    assert datos["faltan"] == [FALTANTE]
    assert datos["resumen"] == {"total": 6, "cotizaron": 5, "declinaron": 0, "faltan": 1}
    assert datos["estado"] == "abierta" and datos["dias_para_cierre"] == 7
    assert datos["cotizaron_sin_invitacion"] == []


def test_el_invitado_pasa_a_cotizo_al_subir_su_cotizacion(cliente: TestClient) -> None:
    assert _subir(cliente, f"  {FALTANTE.upper()} ").status_code == 200
    datos = _invitados(cliente)
    faltante = next(i for i in datos["invitados"] if i["id"] == FALTANTE_ID)
    assert faltante["estado"] == "cotizó"
    assert datos["faltan"] == [] and datos["resumen"]["faltan"] == 0
    assert cliente.get(LIC).json()["invitados_pendientes"] == 0


def test_el_rut_tambien_calza_con_la_cotizacion(cliente: TestClient) -> None:
    cliente.delete(f"{LIC}/invitados/hidro-norte")
    r = cliente.post(f"{LIC}/invitados", json=[{"nombre": "HN Ingeniería Ltda",
                                                 "rut": "77222222-2"}])
    assert r.status_code == 201, r.text
    nuevo = next(i for i in r.json()["invitados"] if i["nombre"] == "HN Ingeniería Ltda")
    assert nuevo["estado"] == "cotizó" and nuevo["oferente_cotizacion"] == "Hidro Norte"


def test_invitar_no_duplica_y_valida(cliente: TestClient) -> None:
    r = cliente.post(f"{LIC}/invitados", json={"invitados": [
        {"nombre": "Nueva Constructora", "contacto": "estudios@nueva.example"},
        {"nombre": "hidro norte"}], "autor": "NdV"})
    assert r.status_code == 201, r.text
    assert r.json()["agregados"] == ["nueva-constructora"]
    assert r.json()["repetidos"] == ["hidro norte"]
    assert r.json()["resumen"]["faltan"] == 2
    assert cliente.post(f"{LIC}/invitados", json=[]).status_code == 422
    assert cliente.post(f"{LIC}/invitados", json=[{"nombre": "X"}]).status_code == 422
    assert cliente.post(f"{LIC}/invitados",
                        json=[{"nombre": "Otra", "rut": "abc"}]).status_code == 422
    assert cliente.post(f"{BASE}/licitaciones/no-existe/invitados",
                        json=[{"nombre": "Otra"}]).status_code == 404
    eventos = [e for e in _auditoria(cliente) if e["accion"] == "invitar_oferente"]
    assert [(e["objetivo"], e["autor"]) for e in eventos] == [("Nueva Constructora", "NdV")]


def test_declinar_y_quitar(cliente: TestClient) -> None:
    r = cliente.post(f"{LIC}/invitados/{FALTANTE_ID}/declino",
                     json={"motivo": "Sin capacidad este mes", "autor": "FM"})
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "declinó"
    assert r.json()["declino"]["motivo"] == "Sin capacidad este mes"
    assert _invitados(cliente)["resumen"] == {"total": 6, "cotizaron": 5, "declinaron": 1,
                                             "faltan": 0}
    assert cliente.delete(f"{LIC}/invitados/{FALTANTE_ID}").status_code == 200
    assert cliente.delete(f"{LIC}/invitados/{FALTANTE_ID}").status_code == 404
    assert _invitados(cliente)["resumen"]["total"] == 5
    acciones = [e["accion"] for e in _auditoria(cliente)]
    assert acciones == ["declinar_invitacion", "quitar_invitado"]


# --- fecha de cierre y estado ------------------------------------------------------------

def test_vencida_cuando_pasa_la_fecha_con_reloj_falso(cliente: TestClient,
                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    r = cliente.patch(LIC, json={"fecha_cierre": "2027-01-10T18:00:00-03:00", "autor": "NdV"})
    assert r.status_code == 200, r.text
    _reloj(monkeypatch, datetime(2027, 1, 8, 18, 0, tzinfo=timezone(timedelta(hours=-3))))
    detalle = cliente.get(LIC).json()
    assert (detalle["estado"], detalle["dias_para_cierre"]) == ("abierta", 2)
    _reloj(monkeypatch, datetime(2027, 1, 12, 21, 0, tzinfo=timezone.utc))
    detalle = cliente.get(LIC).json()
    assert detalle["estado"] == "vencida" and detalle["dias_para_cierre"] == -2
    assert detalle["fecha_cierre"] == "2027-01-10T18:00:00-03:00"
    fila = next(f for f in cliente.get(f"{BASE}/licitaciones").json() if f["id"] == LICITACION)
    assert fila["estado"] == "vencida"
    assert _subir(cliente, FALTANTE).status_code == 200  # vencida aún recibe (llegó tarde)
    evento = next(e for e in _auditoria(cliente) if e["accion"] == "cambiar_ciclo_licitacion")
    assert evento["despues"]["fecha_cierre"] == "2027-01-10T18:00:00-03:00"
    assert evento["autor"] == "NdV"


def test_fecha_sin_hora_cierra_a_las_18_de_chile(cliente: TestClient) -> None:
    r = cliente.patch(LIC, json={"fecha_cierre": "2030-03-01"})
    assert r.json()["fecha_cierre"] == "2030-03-01T18:00:00-03:00"
    assert cliente.patch(LIC, json={"fecha_cierre": None}).json()["fecha_cierre"] is None
    assert cliente.patch(LIC, json={"fecha_cierre": "mañana"}).status_code == 422
    assert cliente.patch(LIC, json={"estado": "adjudicada"}).status_code == 422
    assert cliente.patch(f"{BASE}/licitaciones/no-existe", json={}).status_code == 404


def test_cerrada_no_recibe_cotizaciones_y_se_puede_reabrir(cliente: TestClient) -> None:
    assert cliente.patch(LIC, json={"estado": "cerrada"}).json()["estado"] == "cerrada"
    r = _subir(cliente, FALTANTE)
    assert r.status_code == 409 and "cerrada" in r.json()["detail"]
    nombre = cliente.get(LIC).json()["nombre"]
    assert f"«{nombre}»" in r.json()["detail"] and LICITACION not in r.json()["detail"]
    assert cliente.patch(LIC, json={"estado": "abierta"}).json()["estado"] == "abierta"
    assert _subir(cliente, FALTANTE).status_code == 200


def test_adjudicada_no_recibe_cotizaciones(cliente: TestClient) -> None:
    oferente = cliente.get(f"{LIC}/ranking").json()["oferentes"][0]["oferente"]
    cliente.post(f"{LIC}/adjudicacion", json={"oferente": oferente})
    assert cliente.get(LIC).json()["estado"] == "adjudicada"
    r = _subir(cliente, FALTANTE)
    assert r.status_code == 409 and "adjudicada" in r.json()["detail"]


# --- recordatorio ------------------------------------------------------------------------

def test_recordatorio_con_plantilla_sin_modelo(cliente: TestClient,
                                               monkeypatch: pytest.MonkeyPatch) -> None:
    cliente.patch(LIC, json={"fecha_cierre": "2027-01-10T18:00:00-03:00"})
    momento = datetime(2027, 1, 7, 12, 0, tzinfo=timezone.utc)
    _reloj(monkeypatch, momento)
    r = cliente.post(f"{LIC}/invitados/{FALTANTE_ID}/recordatorio", json={"autor": "NdV"})
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["generado_por"] == "plantilla" and b["enviado"] is False
    assert b["para"] == "estudios@quebradaverde.example"
    assert f"cierra el {textos.fecha('2027-01-10')} a las" in b["cuerpo"]
    assert b["cuerpo"].startswith(f"Estimados {FALTANTE}:")
    assert b["dias_para_cierre"] == 3 and b["recordatorios"] == 1
    invitado = next(i for i in _invitados(cliente)["invitados"] if i["id"] == FALTANTE_ID)
    assert invitado["ultimo_recordatorio"] == momento.isoformat(timespec="seconds")
    assert invitado["recordatorios"] == 1
    assert cliente.post(f"{LIC}/invitados/hidro-norte/recordatorio").status_code == 409
    assert cliente.post(f"{LIC}/invitados/no-existe/recordatorio").status_code == 404
    assert any(e["accion"] == "registrar_recordatorio" for e in _auditoria(cliente))


def test_recordatorio_con_modelo_y_revision_de_numeros(uf: ValorUF) -> None:
    bueno = LLMFalso(f"Estimados {FALTANTE}:\n\nLes recordamos enviar su cotización. Saludos.")
    r = _cliente(uf, bueno).post(f"{LIC}/invitados/{FALTANTE_ID}/recordatorio")
    assert r.json()["generado_por"] == "modelo" and bueno.llamadas == 1
    gasto.usar_almacen(RepositorioMemoria())  # sin la respuesta ya pagada del caso anterior
    inventa = LLMFalso("Estimados: tienen hasta el 31 de enero con 15% de descuento.")
    r = _cliente(uf, inventa).post(f"{LIC}/invitados/{FALTANTE_ID}/recordatorio")
    assert r.json()["generado_por"] == "plantilla"


def test_recordatorio_a_licitacion_cerrada_da_409(cliente: TestClient) -> None:
    cliente.patch(LIC, json={"estado": "cerrada"})
    assert cliente.post(f"{LIC}/invitados/{FALTANTE_ID}/recordatorio").status_code == 409


# --- reiniciar, claves existentes y agente --------------------------------------------------

def test_reiniciar_vuelve_a_la_precarga(cliente: TestClient) -> None:
    cliente.post(f"{LIC}/invitados", json=[{"nombre": "Nueva Constructora"}])
    cliente.post(f"{LIC}/invitados/{FALTANTE_ID}/declino", json={"motivo": "no"})
    cliente.patch(LIC, json={"estado": "cerrada"})
    assert cliente.post(f"{LIC}/reiniciar").status_code == 200
    datos = _invitados(cliente)
    assert datos["estado"] == "abierta" and datos["faltan"] == [FALTANTE]
    assert datos["resumen"]["total"] == 6


def test_claves_existentes_intactas_y_nuevas_sumadas(cliente: TestClient) -> None:
    for fila in cliente.get(f"{BASE}/licitaciones").json():
        assert CLAVES_LISTADO | NUEVAS <= set(fila)
    detalle = cliente.get(LIC).json()
    assert CLAVES_DETALLE | NUEVAS <= set(detalle)
    assert detalle["n_cotizaciones"] == 5 and detalle["invitados_pendientes"] == 1


def test_licitacion_creada_parte_sin_invitados_y_al_borrarla_se_olvidan(
        cliente: TestClient) -> None:
    r = cliente.post(f"{BASE}/licitaciones", data={
        "nombre": "Sanitarias Lircay", "obra": "Edificio Lircay", "region": "8",
        "especialidad": "Sanitarias"},
        files={"itemizado": ("itemizado.csv", ITEMIZADO.read_bytes(), "text/csv")})
    lic = r.json()["id"]
    url = f"{BASE}/licitaciones/{lic}"
    datos = cliente.get(f"{url}/invitados").json()
    assert datos["invitados"] == [] and datos["estado"] == "abierta"
    assert datos["fecha_cierre"] is None and datos["dias_para_cierre"] is None
    cliente.post(f"{url}/invitados", json=[{"nombre": "Montajes Quebrada Verde"}])
    assert _subir(cliente, "Montajes Quebrada Verde", url).status_code == 200
    assert cliente.get(f"{url}/invitados").json()["resumen"]["cotizaron"] == 1
    assert cliente.delete(url).status_code == 200


def test_el_agente_sabe_quien_falta_y_cuando_cierra(uf: ValorUF) -> None:
    servicio = crear_servicio_demo(uf=uf, repo=RepositorioMemoria())
    corrida = agente.correr(servicio, LICITACION, None, lambda *_: None)
    primero = corrida["pasos"][0]
    assert primero["herramienta"] == "listar_cotizaciones"
    assert primero["resultado"]["ciclo"]["faltan"][0]["nombre"] == FALTANTE
    assert f"falta {FALTANTE}, cierra en 7 días" in primero["resultado_resumido"]


# --- ingesta por correo ------------------------------------------------------------------

def _cliente_correo(uf: ValorUF, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    from nextbrick_estudio.ingesta_bandeja import BandejaMemoria
    monkeypatch.setenv("INGESTA_SECRETO", "secreto-de-prueba-no-real")
    servicio = crear_servicio_demo(uf=uf, repo=RepositorioMemoria())
    bandeja = BandejaMemoria()
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None, bandeja_correo=lambda: bandeja,
                                    limite_ingesta=LimitePorIP(maximo=100)), prefix=BASE)
    return TestClient(app)


def _correo(de: str) -> dict:
    import base64
    return {"de": de, "asunto": f"Cotización [NB:{LICITACION}]", "texto": "Adjunto.",
            "adjuntos": [{"nombre": "cotizacion.csv", "tipo": "text/csv",
                          "contenido_base64": base64.b64encode(
                              COTIZACION.read_bytes()).decode()}]}


@pytest.mark.parametrize("de", [
    "Ventas <estudios@quebradaverde.example>",      # contacto exacto, nombre que no calza
    "Juan Pérez <juan.perez@quebradaverde.example>",  # mismo dominio que el contacto
])
def test_correo_de_un_invitado_lo_deja_en_cotizo(uf: ValorUF, monkeypatch: pytest.MonkeyPatch,
                                                 de: str) -> None:
    cliente = _cliente_correo(uf, monkeypatch)
    r = cliente.post(f"{BASE}/ingesta/correo", json=_correo(de),
                     headers={"X-Ingesta-Secreto": "secreto-de-prueba-no-real"})
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "procesado" and r.json()["oferente"] == FALTANTE
    datos = _invitados(cliente)
    assert next(i for i in datos["invitados"] if i["id"] == FALTANTE_ID)["estado"] == "cotizó"
    assert datos["faltan"] == []


def test_oferente_de_reconoce_invitados_sin_romper_lo_anterior() -> None:
    from nextbrick_estudio.ingesta_correo import oferente_de
    invitados_ = [("Lumen Andes Eléctrica", "cotizaciones@lumenandes.example")]
    assert oferente_de("x <a@lumenandes.example>", ["Faradio Montajes"],
                       invitados_) == "Lumen Andes Eléctrica"
    assert oferente_de("LUMEN ANDES ELECTRICA <a@gmail.com>", [],
                       invitados_) == "Lumen Andes Eléctrica"
    assert oferente_de("Faradio <v@faradio.cl>", ["Faradio Montajes"],
                       invitados_) == "Faradio Montajes"
    assert oferente_de("Otro <o@gmail.com>", ["Faradio Montajes"]) == "Otro"


def test_fecha_sin_hora_en_invierno_cierra_a_las_18_de_chile_con_su_horario(
        cliente: TestClient) -> None:
    # America/Santiago: en julio rige -04:00 (antes el desfase fijo la dejaba a las 19:00)
    assert cliente.patch(LIC, json={"fecha_cierre": "2030-07-15"}).json()["fecha_cierre"] \
        == "2030-07-15T18:00:00-04:00"
    assert cliente.patch(LIC, json={"fecha_cierre": "2030-12-15"}).json()["fecha_cierre"] \
        == "2030-12-15T18:00:00-03:00"


def test_hora_sin_zona_se_lee_en_hora_de_chile_del_dia() -> None:
    from nextbrick_estudio.invitados import leer_fecha
    assert leer_fecha("2030-07-15T09:30").isoformat() == "2030-07-15T09:30:00-04:00"
    assert leer_fecha("2030-01-15T09:30").isoformat() == "2030-01-15T09:30:00-03:00"
    assert leer_fecha("2030-07-15T09:30:00Z").utcoffset().total_seconds() == 0


def test_rut_con_digito_verificador_malo_se_acepta_con_aviso(cliente: TestClient) -> None:
    r = cliente.post(f"{LIC}/invitados", json=[
        {"nombre": "Rut Bueno SpA", "rut": "12.345.678-5"},
        {"nombre": "Rut Malo SpA", "rut": "12.345.678-9"},
        {"nombre": "Rut K SpA", "rut": "10000013-k"},
        {"nombre": "Sin Rut SpA"}])
    assert r.status_code == 201, r.text  # nunca 422 por el dígito
    por_nombre = {i["nombre"]: i for i in r.json()["invitados"]}
    assert por_nombre["Rut Bueno SpA"]["rut_valido"] is True
    assert por_nombre["Rut Malo SpA"]["rut_valido"] is False
    assert por_nombre["Rut K SpA"]["rut_valido"] is True
    assert por_nombre["Sin Rut SpA"]["rut_valido"] is None
    [aviso] = r.json()["avisos_rut"]
    assert "12.345.678-9" in aviso and "dígito verificador" in aviso
    listado = cliente.get(f"{LIC}/invitados").json()["invitados"]
    assert all("rut_valido" in i for i in listado)


def test_subir_con_rut_de_digito_malo_no_se_rechaza(cliente: TestClient) -> None:
    def subir(rut: str | None):
        datos = {"oferente": "Constructora Rut", **({"rut": rut} if rut else {})}
        return cliente.post(f"{LIC}/cotizaciones", data=datos, files={
            "archivo": ("c.csv", COTIZACION.read_bytes(), "text/csv")})
    malo = subir("12.345.678-9")
    assert malo.status_code == 200, malo.text
    assert malo.json()["rut_valido"] is False and "12.345.678-9" in malo.json()["aviso_rut"]
    bueno = subir("12.345.678-5").json()
    assert bueno["rut_valido"] is True and bueno["aviso_rut"] is None
    assert subir(None).json()["rut_valido"] is None
    assert subir("abc").status_code == 400  # el formato se sigue exigiendo
