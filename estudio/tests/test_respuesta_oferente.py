"""Ciclo de la consulta al oferente: borrador → enviada → respondida (sin enviar correos)."""

from __future__ import annotations

from io import BytesIO

from conftest import LICITACION
from fastapi import FastAPI
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from nextbrick_estudio.agente_herramientas import Herramientas
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.llm import Respuesta
from nextbrick_estudio.modelos import ValorUF
from nextbrick_estudio.respuesta_oferente import ResumenLLM

BASE = f"/api/estudio/licitaciones/{LICITACION}"
PVC = f"{LICITACION}-cantidad_baja-redes-del-pacifico-nb-alc-pvc-110"
OMISION = f"{LICITACION}-omision-redes-del-pacifico-nb-res-ret-000"
PRECIO = f"{LICITACION}-precio_fuera_de_rango-hidro-norte-nb-rse-ace-100"
FICHA = f"{LICITACION}-ficha_proveedor-redes-del-pacifico"
RESPUESTA = "Estimados:\nLa cantidad correcta es 3.000 ML.\nSe nos pasó una fila.\nSaludos"


class LLMFalso:
    """Imita un `ClienteLLM` sin red: devuelve un resumen fijo y cuenta las llamadas."""

    nombre = "anthropic"
    modelo = "falso"

    def __init__(self) -> None:
        self.llamadas = 0

    def pedir(self, system, user, schema, documento_pdf=None, **_: object) -> Respuesta:
        self.llamadas += 1
        return Respuesta(ResumenLLM(resumen="Corrige\nla cantidad a 3.000 ML",
                                    propone_resuelto=True, motivo="Entregó la cifra"))


def _app(uf: ValorUF, llm=None, limite: LimitePorIP | None = None):
    servicio = crear_servicio_demo(uf=uf)
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, lambda: None, llm_respuestas=lambda: llm,
                                    limite_respuestas=limite), prefix="/api/estudio")
    return TestClient(app), servicio


def _enviar(c: TestClient, hid: str, **cuerpo: object):
    assert c.post(f"{BASE}/hallazgos/{hid}/consulta").status_code == 200
    return c.post(f"{BASE}/hallazgos/{hid}/consulta/enviada", json=cuerpo)


def _responder(c: TestClient, hid: str, **cuerpo: object):
    return c.post(f"{BASE}/hallazgos/{hid}/consulta/respuesta", json=cuerpo)


def _estado(c: TestClient, hid: str) -> dict | None:
    return next((x for x in c.get(f"{BASE}/consultas").json() if x["hallazgo_id"] == hid), None)


def _posicion(c: TestClient, oferente: str, preset: str = "precio") -> dict:
    rk = c.get(f"{BASE}/ranking", params={"preset": preset}).json()["oferentes"]
    return next(o for o in rk if o["oferente"] == oferente)


def test_flujo_borrador_enviada_respondida(uf: ValorUF) -> None:
    c, _ = _app(uf)
    assert c.get(f"{BASE}/consultas").json() == []
    assert c.post(f"{BASE}/hallazgos/{PVC}/consulta").status_code == 200
    assert _estado(c, PVC)["estado"] == "borrador"

    r = c.post(f"{BASE}/hallazgos/{PVC}/consulta/enviada",
               json={"asunto": "Asunto editado", "cuerpo": "Cuerpo editado por la persona"})
    assert r.status_code == 200
    enviada = _estado(c, PVC)
    assert (enviada["estado"], enviada["canal"], enviada["asunto"], enviada["cuerpo"]) == (
        "enviada", "manual", "Asunto editado", "Cuerpo editado por la persona")
    assert enviada["enviada_en"] and enviada["borrador"]["cuerpo"] != enviada["cuerpo"]

    r = _responder(c, PVC, texto="Confirmamos los 912 ML: el resto va en otra partida.")
    assert r.status_code == 200
    respondida = _estado(c, PVC)
    assert respondida["estado"] == "respondida" and respondida["hallazgo_vigente"]
    ultima = respondida["ultima_respuesta"]
    assert ultima["correccion"] is None and ultima["resumen_por"] == "texto"
    assert r.json()["ranking"] is None  # sin cifra corregida no se recalcula nada


def test_sin_modelo_el_resumen_son_las_primeras_lineas_y_no_propone(uf: ValorUF) -> None:
    c, _ = _app(uf)
    _enviar(c, PVC)
    ultima = _responder(c, PVC, texto=RESPUESTA).json()["consulta"]["ultima_respuesta"]
    assert ultima["resumen"] == "Estimados: La cantidad correcta es 3.000 ML."
    assert ultima["propone_resuelto"] is None


def test_con_modelo_resume_y_propone_pero_no_decide(uf: ValorUF) -> None:
    llm = LLMFalso()
    c, _ = _app(uf, llm)
    _enviar(c, PVC)
    ultima = _responder(c, PVC, texto=RESPUESTA).json()["consulta"]["ultima_respuesta"]
    assert llm.llamadas == 1
    assert (ultima["resumen"], ultima["resumen_por"], ultima["propone_resuelto"]) == (
        "Corrige la cantidad a 3.000 ML", "modelo", True)
    pvc = next(h for h in c.get(f"{BASE}/hallazgos").json() if h["id"] == PVC)
    assert pvc["estado"] == "pendiente"  # la persona decide


def test_cantidad_corregida_mueve_el_ranking_y_guarda_el_original(uf: ValorUF) -> None:
    c, _ = _app(uf)
    antes = _posicion(c, "Redes del Pacífico")
    assert antes["posicion"] == 2
    _enviar(c, PVC)
    r = _responder(c, PVC, texto=RESPUESTA, cantidad_corregida=3000).json()

    despues = _posicion(c, "Redes del Pacífico")
    assert despues["posicion"] == 4 and despues["ofertado"] > antes["ofertado"]
    corr = r["consulta"]["ultima_respuesta"]["correccion"]
    assert corr["cantidad"] == {"original": 912, "anterior": 912, "corregida": 3000}
    assert corr["fuente"].startswith("respuesta del oferente, ")
    # 3.000 ML queda dentro del umbral de la mediana: el hallazgo ya no aparece.
    assert r["hallazgo_antes"]["valor"] == 912 and r["hallazgo_despues"] is None
    assert r["ranking"]["antes"] != r["ranking"]["despues"]
    assert _estado(c, PVC)["hallazgo_vigente"] is False


def test_omision_con_cantidad_y_precio_agrega_la_partida(uf: ValorUF) -> None:
    c, _ = _app(uf)
    antes = _posicion(c, "Redes del Pacífico")
    _enviar(c, OMISION)
    r = _responder(c, OMISION, texto="Adjuntamos la partida", cantidad_corregida=140,
                   precio_corregido=20000, adjunta_partida=True)
    assert r.status_code == 200 and r.json()["hallazgo_despues"] is None
    assert _posicion(c, "Redes del Pacífico")["ofertado"] == antes["ofertado"] + 140 * 20000


def test_precio_corregido_queda_citado_como_fuente(uf: ValorUF) -> None:
    c, _ = _app(uf)
    _enviar(c, PRECIO)
    r = _responder(c, PRECIO, texto="El P.U. correcto es 130.000", precio_corregido=130000).json()
    h = r["hallazgo_despues"]
    assert h["pu_ofertado"] == 130000
    assert any("respuesta del oferente" in f["texto"] for f in h["fuentes"])


def test_reiniciar_borra_consultas_respuestas_y_correcciones(uf: ValorUF) -> None:
    c, _ = _app(uf)
    antes = _posicion(c, "Redes del Pacífico")
    _enviar(c, PVC)
    _responder(c, PVC, texto=RESPUESTA, cantidad_corregida=3000)
    assert c.post(f"{BASE}/reiniciar").status_code == 200
    assert c.get(f"{BASE}/consultas").json() == []
    assert _posicion(c, "Redes del Pacífico") == antes


def test_validaciones(uf: ValorUF) -> None:
    c, _ = _app(uf)
    # respuesta sin envío
    assert c.post(f"{BASE}/hallazgos/{PVC}/consulta").status_code == 200
    assert _responder(c, PVC, texto="hola").status_code == 409
    # cuerpo inválido
    assert c.post(f"{BASE}/hallazgos/{PVC}/consulta/enviada").status_code == 200
    assert _responder(c, PVC, texto="   ").status_code == 422
    assert _responder(c, PVC, texto="x", cantidad_corregida=0).status_code == 422
    assert _responder(c, PVC, texto="x", precio_corregido=-5).status_code == 422
    # omisión sin precio
    _enviar(c, OMISION)
    assert _responder(c, OMISION, texto="x", cantidad_corregida=10).status_code == 422
    # no se reenvía una respondida
    assert _responder(c, PVC, texto="ok").status_code == 200
    assert c.post(f"{BASE}/hallazgos/{PVC}/consulta/enviada").status_code == 409
    # inexistentes y tipos sin consulta
    assert c.post(f"{BASE}/hallazgos/{FICHA}/consulta/enviada",
                  json={"asunto": "a", "cuerpo": "b"}).status_code == 422
    assert c.post(f"{BASE}/hallazgos/no-existe/consulta/enviada",
                  json={"asunto": "a", "cuerpo": "b"}).status_code == 404
    assert c.get("/api/estudio/licitaciones/otra/consultas").status_code == 404


def test_enviada_sin_borrador_ni_textos_pide_los_textos(uf: ValorUF) -> None:
    c, _ = _app(uf)
    assert c.post(f"{BASE}/hallazgos/{PVC}/consulta/enviada").status_code == 422
    r = c.post(f"{BASE}/hallazgos/{PVC}/consulta/enviada", json={"asunto": "a", "cuerpo": "b"})
    assert r.status_code == 200 and r.json()["estado"] == "enviada"


def test_limite_por_ip_como_la_consulta(uf: ValorUF) -> None:
    c, _ = _app(uf, limite=LimitePorIP(maximo=1))
    url = f"{BASE}/hallazgos/{PVC}/consulta/enviada"
    assert c.post(url, json={"asunto": "a", "cuerpo": "b"}).status_code == 200
    r = c.post(url, json={"asunto": "a", "cuerpo": "b"})
    assert r.status_code == 429 and r.headers["retry-after"] == "60"


def test_excel_y_agente_leen_el_estado_de_la_consulta(uf: ValorUF) -> None:
    c, servicio = _app(uf)
    _enviar(c, PRECIO)
    _responder(c, PRECIO, texto="El P.U. correcto es 130.000", precio_corregido=130000)

    libro = load_workbook(BytesIO(c.get(f"{BASE}/cuadro.xlsx").content))
    filas = list(libro["Hallazgos"].iter_rows(values_only=True))
    assert filas[0][-1] == "Consulta al oferente"
    estados = {f[-1] for f in filas[1:] if f[-1]}
    assert any(e.startswith("Respondida") and "130.000" in e for e in estados)
    assert "Sin consulta" in estados

    salida = Herramientas(servicio).ejecutar("consultas_registradas",
                                             {"licitacion_id": LICITACION, "motivo": "ver"})
    (consulta,) = salida["consultas"]
    assert consulta["estado"] == "respondida"
    assert consulta["respuestas"][0]["correccion"]["precio"]["corregida"] == 130000


def _ranking_corto(c: TestClient, preset: str) -> list[dict]:
    rk = c.get(f"{BASE}/ranking", params={"preset": preset}).json()["oferentes"]
    return [{k: o[k] for k in ("oferente", "posicion", "puntaje", "ofertado", "ajustado")}
            for o in rk]


def test_ranking_de_la_respuesta_usa_el_criterio_pedido(uf: ValorUF) -> None:
    c, _ = _app(uf)
    _enviar(c, PVC)
    r = c.post(f"{BASE}/hallazgos/{PVC}/consulta/respuesta", params={"criterio": "precio"},
               json={"texto": RESPUESTA, "cantidad_corregida": 3000}).json()
    assert r["ranking"]["criterio"] == r["ranking"]["preset"] == "precio"
    assert r["ranking"]["despues"] == _ranking_corto(c, "precio")
    assert r["ranking"]["despues"] != _ranking_corto(c, "equilibrado")


def test_criterio_en_el_cuerpo_y_por_defecto_equilibrado(uf: ValorUF) -> None:
    c, _ = _app(uf)
    _enviar(c, PVC)
    r = _responder(c, PVC, texto=RESPUESTA, cantidad_corregida=3000, criterio="cumplimiento")
    assert r.json()["ranking"]["despues"] == _ranking_corto(c, "cumplimiento")
    c2, _ = _app(uf)
    _enviar(c2, PVC)
    r2 = _responder(c2, PVC, texto=RESPUESTA, cantidad_corregida=3000).json()
    assert r2["ranking"]["preset"] == "equilibrado"
    assert r2["ranking"]["despues"] == _ranking_corto(c2, "equilibrado")


def test_criterio_desconocido_da_422_y_no_guarda_la_respuesta(uf: ValorUF) -> None:
    c, _ = _app(uf)
    _enviar(c, PVC)
    r = _responder(c, PVC, texto=RESPUESTA, cantidad_corregida=3000, criterio="barato")
    assert r.status_code == 422 and "barato" in r.json()["detail"]
    assert _estado(c, PVC)["estado"] == "enviada"


def test_cantidad_que_pasa_de_baja_a_alta_sigue_abierta_con_id_nuevo(uf: ValorUF) -> None:
    c, _ = _app(uf)
    _enviar(c, PVC)
    r = _responder(c, PVC, texto="Son 30.000 ML", cantidad_corregida=30000).json()
    nuevo = PVC.replace("cantidad_baja", "cantidad_alta")
    assert r["hallazgo_despues"]["id"] == nuevo and r["hallazgo_despues"]["tipo"] == "cantidad_alta"
    assert r["hallazgo_cambio_id"] is True and r["id_nuevo"] == nuevo
    assert r["cerrado"] is False
    assert "sigue abierto" in r["nota"] and "«cantidad alta»" in r["nota"]
    assert "id_nuevo" not in r["nota"]
    assert nuevo in {h["id"] for h in c.get(f"{BASE}/hallazgos").json()}


def test_correccion_que_cierra_lo_dice_y_el_hallazgo_ya_no_aparece(uf: ValorUF) -> None:
    c, _ = _app(uf)
    _enviar(c, PVC)
    r = _responder(c, PVC, texto=RESPUESTA, cantidad_corregida=3000).json()
    assert r["cerrado"] is True and r["hallazgo_cambio_id"] is False and r["id_nuevo"] is None
    assert r["nota"] == "Con la corrección, el hallazgo ya no aparece en la lista de hallazgos"
    assert "decide" not in r["nota"]
    assert PVC not in {h["id"] for h in c.get(f"{BASE}/hallazgos").json()}


def test_correccion_que_no_cierra_dice_que_sigue_abierto(uf: ValorUF) -> None:
    c, _ = _app(uf)
    _enviar(c, PRECIO)
    r = _responder(c, PRECIO, texto="El P.U. correcto es 130.000", precio_corregido=130000).json()
    assert r["hallazgo_despues"]["id"] == PRECIO
    assert r["cerrado"] is False and r["hallazgo_cambio_id"] is False
    assert r["nota"] == "Con la corrección, el hallazgo sigue abierto"


def test_segunda_respuesta_tras_el_cambio_de_id_sigue_el_hallazgo_nuevo(uf: ValorUF) -> None:
    c, _ = _app(uf)
    _enviar(c, PVC)
    _responder(c, PVC, texto="Son 30.000 ML", cantidad_corregida=30000)
    r = _responder(c, PVC, texto="Perdón, son 40.000 ML", cantidad_corregida=40000).json()
    assert r["cerrado"] is False and r["hallazgo_cambio_id"] is True
    assert r["id_nuevo"] == PVC.replace("cantidad_baja", "cantidad_alta")


def test_respuesta_acepta_el_criterio_integral(uf: ValorUF) -> None:
    c, _ = _app(uf)
    _enviar(c, PVC)
    r = c.post(f"{BASE}/hallazgos/{PVC}/consulta/respuesta", params={"criterio": "integral"},
               json={"texto": RESPUESTA, "cantidad_corregida": 3000}).json()
    assert r["ranking"]["criterio"] == "integral"
    assert r["ranking"]["despues"] == _ranking_corto(c, "integral")
