"""El agente redacta la consulta al oferente; el modelo (borde externo) va simulado."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from conftest import LICITACION
from fastapi import FastAPI
from fastapi.testclient import TestClient

from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.consultas import BorradorLLM, RedactorLLM, crear_redactor
from nextbrick_estudio.llm import ClaudeLLM
from nextbrick_estudio.modelos import ValorUF

BASE = f"/api/estudio/licitaciones/{LICITACION}"
CON_CONSULTA = {"cantidad_baja", "cantidad_alta", "omision", "global_sin_desglose",
                "precio_fuera_de_rango", "codigo_dudoso"}


class ClienteFalso:
    """Imita `anthropic.Anthropic().messages.parse` sin red."""

    def __init__(self, stop_reason: str = "end_turn", salida: object = None,
                 error: Exception | None = None) -> None:
        self.llamadas: list[dict] = []
        self.messages = SimpleNamespace(parse=self._parse)
        self._respuesta = SimpleNamespace(stop_reason=stop_reason, parsed_output=salida)
        self._error = error

    def _parse(self, **kwargs: object) -> SimpleNamespace:
        self.llamadas.append(kwargs)
        if self._error:
            raise self._error
        return self._respuesta


def _cliente(uf: ValorUF, redactor: RedactorLLM | None = None) -> TestClient:
    servicio = crear_servicio_demo(uf=uf)
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, lambda: redactor), prefix="/api/estudio")
    return TestClient(app)


def _hallazgo(c: TestClient, tipo: str, codigo: str | None = None) -> dict:
    return next(h for h in c.get(f"{BASE}/hallazgos").json()
                if h["tipo"] == tipo and (codigo is None or h["codigo"] == codigo))


def _consulta(c: TestClient, hallazgo_id: str):
    return c.post(f"{BASE}/hallazgos/{hallazgo_id}/consulta")


def test_sin_modelo_la_plantilla_cita_las_cifras_del_hallazgo(uf: ValorUF) -> None:
    c = _cliente(uf)
    pvc = _hallazgo(c, "cantidad_baja", "NB-ALC-PVC-110")
    r = _consulta(c, pvc["id"])
    assert r.status_code == 200
    datos = r.json()
    assert (datos["hallazgo_id"], datos["oferente"], datos["generado_por"]) == (
        pvc["id"], "Redes del Pacífico", "plantilla")
    assert "912 ML" in datos["cuerpo"] and "2.409,5 ML" in datos["cuerpo"]
    assert "Cañería PVC 110 mm alcantarillado" in datos["cuerpo"]
    assert {x["etiqueta"] for x in datos["cifras_citadas"]} == {
        "cantidad_cotizada", "mediana_otros_oferentes"}


def test_todos_los_tipos_con_consulta_tienen_plantilla(uf: ValorUF) -> None:
    c = _cliente(uf)
    hallazgos = [h for h in c.get(f"{BASE}/hallazgos").json() if h["tipo"] in CON_CONSULTA]
    assert {h["tipo"] for h in hallazgos} == CON_CONSULTA
    for h in hallazgos:
        datos = _consulta(c, h["id"]).json()
        assert datos["asunto"] and datos["cuerpo"].startswith(f"Estimados {h['oferente']}:"), h["tipo"]
        assert datos["cifras_citadas"], h["tipo"]


def test_ficha_de_proveedor_no_amerita_consulta_y_desconocido_da_404(uf: ValorUF) -> None:
    c = _cliente(uf)
    ficha = _hallazgo(c, "ficha_proveedor")
    assert _consulta(c, ficha["id"]).status_code == 422
    assert _consulta(c, "no-existe").status_code == 404
    assert c.post(f"/api/estudio/licitaciones/otra/hallazgos/{ficha['id']}/consulta").status_code == 404


def test_con_modelo_usa_su_texto_si_solo_cita_cifras_del_hallazgo(uf: ValorUF) -> None:
    salida = BorradorLLM(asunto="Cantidad de Cañería PVC 110 mm",
                         cuerpo="Estimados Redes del Pacífico:\n\nCotizaron 912 ML y la mediana del "
                                "resto es 2.409,5 ML (62,1% menos). ¿Lo pueden revisar?\n\nSaludos")
    falso = ClienteFalso(salida=salida)
    c = _cliente(uf, RedactorLLM(ClaudeLLM(falso, "claude-opus-5-5")))
    datos = _consulta(c, _hallazgo(c, "cantidad_baja", "NB-ALC-PVC-110")["id"]).json()
    assert datos["generado_por"] == "modelo" and datos["cuerpo"] == salida.cuerpo
    assert len(datos["cifras_citadas"]) == 3
    assert falso.llamadas[0]["output_format"] is BorradorLLM


def test_si_el_modelo_inventa_un_numero_se_usa_la_plantilla(uf: ValorUF) -> None:
    salida = BorradorLLM(asunto="Consulta", cuerpo="Cotizaron 912 ML; respondan en 5 días hábiles.")
    c = _cliente(uf, RedactorLLM(ClaudeLLM(ClienteFalso(salida=salida), "m")))
    datos = _consulta(c, _hallazgo(c, "cantidad_baja", "NB-ALC-PVC-110")["id"]).json()
    assert datos["generado_por"] == "plantilla" and "5 días" not in datos["cuerpo"]


def test_si_el_modelo_falla_o_se_niega_se_usa_la_plantilla(uf: ValorUF) -> None:
    for falso in (ClienteFalso(error=TimeoutError("sin red")), ClienteFalso("refusal", None)):
        c = _cliente(uf, RedactorLLM(ClaudeLLM(falso, "m")))
        datos = _consulta(c, _hallazgo(c, "omision")["id"]).json()
        assert datos["generado_por"] == "plantilla"


def test_consulta_no_cambia_el_estado_de_los_hallazgos(uf: ValorUF) -> None:
    c = _cliente(uf)
    _consulta(c, _hallazgo(c, "precio_fuera_de_rango")["id"])
    assert all(h["estado"] == "pendiente" for h in c.get(f"{BASE}/hallazgos").json())


def test_sin_clave_no_hay_redactor() -> None:
    assert crear_redactor("claude-opus-5-5") is None


def _precio(**extra: object) -> dict:
    return {"id": "H-1", "tipo": "precio_fuera_de_rango", "oferente": "Multifer",
            "partida_nombre": "Cemento", "valor": 1200.0, "pu_ofertado": 1200.0,
            "referencia": 6000.0, "delta_pct": -80.0, "unidad": None, **extra}


def test_plantilla_de_precio_bajo_el_rango_y_sin_unidad() -> None:
    from nextbrick_estudio.consultas import plantilla

    _, cuerpo = plantilla(_precio())
    assert "bajo el rango" in cuerpo and "sobre el rango" not in cuerpo
    assert "por ," not in cuerpo and "$1.200," in cuerpo
    _, cuerpo = plantilla(_precio(valor=9000.0, pu_ofertado=9000.0, delta_pct=50.0, unidad="saco"))
    assert "$9.000 por saco, que queda sobre el rango" in cuerpo


def test_plantilla_sin_unidad_no_deja_espacio_antes_del_punto() -> None:
    from nextbrick_estudio.consultas import plantilla

    h = {"id": "H-2", "tipo": "omision", "oferente": "Nuevo Día", "partida_nombre": "Clavos",
         "referencia": 38.0, "unidad": ""}
    _, cuerpo = plantilla(h)
    assert "mediana de 38." in cuerpo


@pytest.mark.parametrize("h", [
    {"tipo": "precio_fuera_de_rango", "valor": None, "referencia": None, "delta_pct": -40.0},
    {"tipo": "omision", "referencia": None},
    {"tipo": "cantidad_baja", "valor": None, "referencia": None, "delta_pct": None},
    {"tipo": "global_sin_desglose", "valor": None, "referencia": None},
    {"tipo": "codigo_dudoso", "valor": None, "texto_original": "Huincha 8 m"},
    {"tipo": "exclusion", "referencia": None, "texto_original": "No incluye flete"},
    {"tipo": "plazo_mayor", "valor": 60.0, "referencia": None},
])
def test_plantilla_sin_cifras_no_deja_huecos(h: dict) -> None:
    import re

    from nextbrick_estudio.consultas import plantilla

    asunto, cuerpo = plantilla({"id": "H-9", "oferente": "OSAN SPA", "partida_nombre": None, **h})
    assert not re.search(r"\(sin dato\)|None| [,.;:?!]|\(\)|  |por ,", asunto + cuerpo), cuerpo
    if h["tipo"] == "precio_fuera_de_rango":
        assert "bajo el rango" in cuerpo
