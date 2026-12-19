"""Versiones de cotización (v1, v2...), diff por código y rondas de mejor oferta."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pytest
from conftest import LICITACION
from fastapi import FastAPI
from fastapi.testclient import TestClient
from nextbrick_estudio import textos
from nextbrick_estudio.agente_herramientas import Herramientas
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.modelos import ValorUF
from nextbrick_estudio.servicio import Servicio

BASE = "/api/estudio"
LIC = f"{BASE}/licitaciones/{LICITACION}"
EJEMPLO = Path(__file__).resolve().parents[1] / "ejemplos" / "cotizacion-ejemplo.csv"
OFERENTE = "Montajes Quebrada Verde"
CLAVES_SUBIDA = {"oferente", "partidas_leidas", "reemplazada", "avisos_lectura",
                 "hallazgos_nuevos", "corrida_agente", "version", "version_anterior", "ronda",
                 "rut_valido", "aviso_rut"}
MANANA = (date.today() + timedelta(days=2)).isoformat()


def _v2() -> bytes:
    """La misma cotización corregida: más metros de PVC 110, excavación más barata y sin
    retiro de escombros (neto 2.379.000 menos)."""
    texto = EJEMPLO.read_text(encoding="utf-8")
    cambios = {
        "Cañeria PVC 110 alcantarillado;mts;980;10.400,00;10.192.000":
            "Cañeria PVC 110 alcantarillado;mts;1.100;10.400,00;11.440.000",
        "Excavacion zanja;m3;840;15.900,00;13.356.000": "Excavacion zanja;m3;840;15.000,00;12.600.000",
        "Retiro de escombros;m3;145;19.800,00;2.871.000\n": "",
        "TOTAL NETO;;;;183.458.800": "TOTAL NETO;;;;181.079.800",
    }
    for antes, despues in cambios.items():
        assert antes in texto
        texto = texto.replace(antes, despues)
    return texto.encode("utf-8")


@pytest.fixture
def servicio(uf: ValorUF) -> Servicio:
    return crear_servicio_demo(uf=uf)


@pytest.fixture
def cliente(servicio: Servicio) -> TestClient:
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None, llm_respuestas=lambda: None,
                                    limite_subidas=LimitePorIP(maximo=100)), prefix=BASE)
    return TestClient(app)


def _subir(cliente: TestClient, oferente: str = OFERENTE, contenido: bytes | None = None):
    r = cliente.post(f"{LIC}/cotizaciones", data={"oferente": oferente},
                     files={"archivo": ("c.csv", contenido or EJEMPLO.read_bytes(), "text/csv")})
    assert r.status_code == 200, r.text
    return r.json()


def _fila(cliente: TestClient, oferente: str) -> dict:
    rk = cliente.get(f"{LIC}/ranking").json()
    return next(o for o in rk["oferentes"] if o["oferente"] == oferente)


def test_subir_dos_veces_deja_v1_y_v2_y_el_contrato_intacto(cliente: TestClient) -> None:
    primera = _subir(cliente)
    assert set(primera) == CLAVES_SUBIDA
    assert (primera["reemplazada"], primera["version"], primera["version_anterior"]) == \
        (False, 1, None)
    segunda = _subir(cliente, oferente=OFERENTE.upper(), contenido=_v2())
    assert (segunda["reemplazada"], segunda["version"], segunda["version_anterior"]) == \
        (True, 2, 1)
    assert cliente.get(LIC).json()["n_cotizaciones"] == 6

    lista = cliente.get(f"{LIC}/cotizaciones/{OFERENTE}/versiones").json()
    assert lista["vigente"] == 2
    assert [(v["numero"], v["origen"], v["vigente"]) for v in lista["versiones"]] == \
        [(1, "subida", False), (2, "subida", True)]
    assert lista["versiones"][0]["partidas"] == 15 and lista["versiones"][1]["partidas"] == 14


def test_diff_por_codigo_entre_v1_y_v2(cliente: TestClient) -> None:
    _subir(cliente)
    _subir(cliente, contenido=_v2())
    d = cliente.get(f"{LIC}/cotizaciones/{OFERENTE}/versiones/diff?de=1&a=2").json()
    assert d["total"]["diferencia_clp"] == pytest.approx(-2_379_000)
    assert d["resumen"]["quitadas"] == 1 and d["resumen"]["modificadas"] == 2
    assert d["resumen"]["agregadas"] == 0
    por_desc = {f["descripcion"]: f for f in d["partidas"]}
    pvc = por_desc["Cañeria PVC 110 alcantarillado"]
    assert pvc["codigo"] and pvc["cambio"] == "modificada"
    assert (pvc["cantidad_de"], pvc["cantidad_a"], pvc["diferencia_cantidad"]) == (980, 1100, 120)
    exc = por_desc["Excavacion zanja"]
    assert (exc["pu_de"], exc["pu_a"]) == (15900, 15000) and exc["cantidad_de"] == exc["cantidad_a"]
    assert por_desc["Retiro de escombros"]["cambio"] == "quitada"
    assert set(d["hallazgos"]) >= {"resueltos", "aparecidos", "se_mantienen"}
    # sin parámetros: la vigente contra la anterior
    assert cliente.get(f"{LIC}/cotizaciones/{OFERENTE}/versiones/diff").json()["partidas"] == \
        d["partidas"]
    assert cliente.get(f"{LIC}/cotizaciones/{OFERENTE}/versiones/diff?de=1&a=9").status_code \
        == 404
    assert cliente.get(f"{LIC}/cotizaciones/Nadie/versiones").status_code == 404


def test_demo_es_v1_y_volver_a_v1_recalcula_el_ranking(cliente: TestClient) -> None:
    original = _fila(cliente, "Hidro Norte")["ofertado"]
    r = _subir(cliente, oferente="Hidro Norte")
    assert (r["reemplazada"], r["version"], r["version_anterior"]) == (True, 2, 1)
    assert _fila(cliente, "Hidro Norte")["ofertado"] == pytest.approx(183_458_800)

    lista = cliente.get(f"{LIC}/cotizaciones/hidro norte/versiones").json()
    assert [(v["numero"], v["origen"]) for v in lista["versiones"]] == [(1, "demo"), (2, "subida")]

    vuelta = cliente.post(f"{LIC}/cotizaciones/Hidro Norte/versiones/1/vigente",
                          json={"autor": "NdV"})
    assert vuelta.status_code == 200
    assert vuelta.json()["vigente"] == 1 and vuelta.json()["vigente_anterior"] == 2
    assert _fila(cliente, "Hidro Norte")["ofertado"] == pytest.approx(original)
    assert cliente.get(LIC).json()["n_cotizaciones"] == 5
    evento = cliente.get(f"{LIC}/auditoria").json()
    eventos = evento if isinstance(evento, list) else evento.get("eventos", [])
    assert any(e["accion"] == "cambiar_version_vigente" and e["autor"] == "NdV" for e in eventos)

    assert cliente.post(f"{LIC}/cotizaciones/Hidro Norte/versiones/2/vigente").status_code == 200
    assert _fila(cliente, "Hidro Norte")["ofertado"] == pytest.approx(183_458_800)
    assert _subir(cliente, oferente="Hidro Norte")["version"] == 3
    assert cliente.post(f"{LIC}/cotizaciones/Hidro Norte/versiones/7/vigente").status_code == 404


def test_ronda_por_omision_toma_los_3_primeros_del_ranking(cliente: TestClient) -> None:
    rk = cliente.get(f"{LIC}/ranking?preset=equilibrado").json()
    top3 = [o["oferente"] for o in sorted(rk["oferentes"], key=lambda o: o["posicion"])[:3]]
    r = cliente.post(f"{LIC}/rondas", json={"fecha_limite": MANANA})
    assert r.status_code == 200, r.text
    ronda = r.json()
    assert ronda["numero"] == 1 and ronda["estado"] == "abierta"
    assert ronda["oferentes"] == top3 and ronda["preset"] == "equilibrado"
    assert ronda["solicitud"]["generado_por"] == "plantilla"
    assert textos.fecha(MANANA) in ronda["solicitud"]["cuerpo"]
    assert cliente.post(f"{LIC}/rondas", json={"fecha_limite": MANANA}).status_code == 409
    assert [x["numero"] for x in cliente.get(f"{LIC}/rondas").json()] == [1]


def test_ronda_valida_fecha_y_oferentes(cliente: TestClient) -> None:
    assert cliente.post(f"{LIC}/rondas", json={"fecha_limite": "2020-01-01"}).status_code == 400
    assert cliente.post(f"{LIC}/rondas", json={"fecha_limite": "mañana"}).status_code == 400
    assert cliente.post(f"{LIC}/rondas", json={"fecha_limite": MANANA,
                                               "oferentes": ["Nadie"]}).status_code == 400
    assert cliente.post(f"{BASE}/licitaciones/otra/rondas",
                        json={"fecha_limite": MANANA}).status_code == 404
    assert cliente.post(f"{LIC}/rondas/1/cerrar").status_code == 404


def test_subida_en_ronda_y_cierre_con_ranking_antes_y_despues(cliente: TestClient) -> None:
    _subir(cliente)
    lider = sorted(cliente.get(f"{LIC}/ranking").json()["oferentes"],
                   key=lambda o: o["posicion"])[0]["oferente"]
    ronda = cliente.post(f"{LIC}/rondas", json={"fecha_limite": MANANA, "nota": "Plazo firme",
                                                "oferentes": [OFERENTE.lower(), lider]}).json()
    assert ronda["oferentes"] == [OFERENTE, lider]

    r = _subir(cliente, contenido=_v2())
    assert r["version"] == 2
    versiones = cliente.get(f"{LIC}/cotizaciones/{OFERENTE}/versiones").json()["versiones"]
    assert [v["ronda"] for v in versiones] == [None, 1]
    assert cliente.get(f"{LIC}/rondas").json()[0]["respuestas"][0]["oferente"] == OFERENTE

    cierre = cliente.post(f"{LIC}/rondas/1/cerrar", json={"autor": "NdV"})
    assert cierre.status_code == 200, cierre.text
    c = cierre.json()
    assert c["estado"] == "cerrada" and c["ranking_antes"] and c["ranking_despues"]
    res = c["resultado"]
    filas = {f["oferente"]: f for f in res["oferentes"]}
    assert filas[OFERENTE]["respondio"] is True and filas[lider]["respondio"] is False
    assert (filas[OFERENTE]["version_antes"], filas[OFERENTE]["version_despues"]) == (1, 2)
    assert filas[OFERENTE]["ahorro_clp"] == pytest.approx(2_379_000)
    assert filas[lider]["ahorro_clp"] == 0
    assert res["ahorro_total_clp"] == pytest.approx(2_379_000)
    assert res["respondieron"] == 1 and res["invitados"] == 2
    assert cliente.post(f"{LIC}/rondas/1/cerrar").status_code == 409
    # cerrada la ronda, una subida nueva ya no es de la ronda
    assert _subir(cliente)["version"] == 3
    assert cliente.get(f"{LIC}/cotizaciones/{OFERENTE}/versiones").json()["versiones"][-1][
        "ronda"] is None


def test_reiniciar_borra_versiones_y_rondas(cliente: TestClient) -> None:
    _subir(cliente, oferente="Hidro Norte")
    _subir(cliente)
    cliente.post(f"{LIC}/rondas", json={"fecha_limite": MANANA})
    assert cliente.post(f"{LIC}/reiniciar").status_code == 200
    lista = cliente.get(f"{LIC}/cotizaciones/Hidro Norte/versiones").json()
    assert [(v["numero"], v["origen"]) for v in lista["versiones"]] == [(1, "demo")]
    assert cliente.get(f"{LIC}/cotizaciones/{OFERENTE}/versiones").status_code == 404
    assert cliente.get(f"{LIC}/rondas").json() == []
    assert _subir(cliente, oferente="Hidro Norte")["version"] == 2


def test_herramienta_del_agente_cuenta_lo_que_corrigio(cliente: TestClient,
                                                       servicio: Servicio) -> None:
    _subir(cliente)
    caja = Herramientas(servicio)
    una = caja.ejecutar("versiones_cotizacion", {"licitacion_id": LICITACION,
                                                 "oferente": OFERENTE, "motivo": "x"})
    assert una["vigente"] == 1 and una["cambios"] is None
    _subir(cliente, contenido=_v2())
    r = caja.ejecutar("versiones_cotizacion", {"licitacion_id": LICITACION,
                                               "oferente": OFERENTE, "motivo": "x"})
    assert r["cambios"]["de"] == 1 and r["cambios"]["a"] == 2
    pvc = next(p for p in r["cambios"]["partidas"]
               if p["descripcion"] == "Cañeria PVC 110 alcantarillado")
    assert (pvc["cantidad_de"], pvc["cantidad_a"]) == (980, 1100)
    listado = caja.ejecutar("listar_cotizaciones", {"licitacion_id": LICITACION, "motivo": "x"})
    assert next(c for c in listado["cotizaciones"] if c["oferente"] == OFERENTE)["version"] == 2
    assert "error" in caja.ejecutar("versiones_cotizacion", {"licitacion_id": LICITACION,
                                                            "oferente": "Nadie", "motivo": "x"})


class _ModeloFalso:
    """Imita un `ClienteLLM` sin red: responde siempre la misma solicitud."""

    nombre = "anthropic"
    modelo = "falso"

    def __init__(self, cuerpo: str) -> None:
        self.cuerpo = cuerpo

    def pedir(self, system, user, schema, documento_pdf=None, *, esfuerzo="low",
              max_tokens=2000):
        from nextbrick_estudio.llm import Respuesta
        return Respuesta(schema(asunto="Mejor y última oferta", cuerpo=self.cuerpo))


def test_solicitud_usa_el_modelo_y_cae_a_plantilla_si_inventa_cifras() -> None:
    from nextbrick_estudio import rondas
    ok = rondas.solicitud("Mirador", 1, MANANA, None,
                          _ModeloFalso(f"Estimado oferente: envíe su oferta antes del {MANANA}."))
    assert ok["generado_por"] == "modelo"
    inventa = rondas.solicitud("Otra obra", 1, MANANA, None,  # otra pregunta: sin caché
                               _ModeloFalso("Bajen 5% como hizo el otro oferente."))
    assert inventa["generado_por"] == "plantilla" and textos.fecha(MANANA) in inventa["cuerpo"]
    assert rondas.solicitud("Mirador", 2, MANANA, None, None)["generado_por"] == "plantilla"


def test_ronda_con_preset_integral(cliente: TestClient) -> None:
    rk = cliente.get(f"{LIC}/ranking?preset=integral").json()
    top3 = [o["oferente"] for o in sorted(rk["oferentes"], key=lambda o: o["posicion"])[:3]]
    r = cliente.post(f"{LIC}/rondas", json={"fecha_limite": MANANA, "preset": "integral"})
    assert r.status_code == 200, r.text
    assert r.json()["preset"] == "integral" and r.json()["oferentes"] == top3


# --- campos aditivos para el front: versiones por oferente y ronda de la subida -----------


def test_detalle_y_ranking_traen_el_resumen_de_versiones_por_oferente(
        cliente: TestClient) -> None:
    _subir(cliente)
    _subir(cliente, contenido=_v2())
    cliente.post(f"{LIC}/cotizaciones/{OFERENTE}/versiones/1/vigente")
    for cuerpo in (cliente.get(LIC).json(), cliente.get(f"{LIC}/ranking").json()):
        filas = {f["oferente"]: f for f in cuerpo["versiones_por_oferente"]}
        assert set(filas) == {c["oferente"] for c in cliente.get(LIC).json()["cotizaciones"]}
        assert (filas[OFERENTE]["n_versiones"], filas[OFERENTE]["vigente"]) == (2, 1)
        otro = next(f for o, f in filas.items() if o != OFERENTE)
        assert (otro["n_versiones"], otro["vigente"]) == (1, 1)
        assert set(otro) == {"oferente", "oferente_corto", "n_versiones", "vigente"}


def test_la_subida_dice_si_entro_a_una_ronda_abierta(cliente: TestClient) -> None:
    assert _subir(cliente)["ronda"] is None
    cliente.post(f"{LIC}/rondas", json={"fecha_limite": MANANA, "oferentes": [OFERENTE]})
    assert _subir(cliente, contenido=_v2())["ronda"] == 1
    otro = next(o["oferente"] for o in cliente.get(f"{LIC}/ranking").json()["oferentes"]
                if o["oferente"] != OFERENTE)
    assert _subir(cliente, oferente=otro)["ronda"] is None  # no fue invitado a la ronda


def test_fecha_limite_sin_hora_vence_a_las_23_59_de_chile() -> None:
    from datetime import datetime, timezone

    from nextbrick_estudio import rondas

    ronda = {"fecha_limite": "2026-12-24"}  # verano: Chile es UTC-3
    chile_20_59 = datetime(2026, 12, 24, 23, 59, tzinfo=timezone.utc)
    chile_23_58 = datetime(2026, 12, 25, 2, 58, tzinfo=timezone.utc)
    chile_00_00 = datetime(2026, 12, 25, 3, 0, tzinfo=timezone.utc)
    assert rondas.fuera_de_plazo(ronda, chile_20_59) is False
    assert rondas.fuera_de_plazo(ronda, chile_23_58) is False
    assert rondas.fuera_de_plazo(ronda, chile_00_00) is True
    invierno = {"fecha_limite": "2026-07-10"}  # UTC-4
    assert rondas.fuera_de_plazo(invierno, datetime(2026, 7, 11, 3, 30, tzinfo=timezone.utc)) is False
    assert rondas.fuera_de_plazo(invierno, datetime(2026, 7, 11, 4, 0, tzinfo=timezone.utc)) is True
    con_hora = {"fecha_limite": "2026-12-24T12:00"}  # sin zona: hora de Chile
    assert rondas.fuera_de_plazo(con_hora, datetime(2026, 12, 24, 14, 0, tzinfo=timezone.utc)) is False
