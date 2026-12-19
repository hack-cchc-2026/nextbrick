"""El modelo solo donde aporta criterio o lenguaje; el dato crudo lo procesa código.

El modelo (borde externo) va simulado con un cliente que anota cada llamada y falla si lo usan:
cargar el histórico, armar la demo y leer el encabezado de una cotización no lo tocan. La única
interpretación que queda en la subida (sugerir un código para una línea dudosa) nunca se aplica
sola.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import LICITACION
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from nextbrick_estudio import api, gasto, interprete, lectura_pdf, llm
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.interprete import InterpreteLLM, PropuestaCodigoLLM
from nextbrick_estudio.lectura import campo_de
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.modelos import ValorUF

BASE = "/api/estudio"
SUBIDA = f"{BASE}/licitaciones/{LICITACION}/cotizaciones"
EJEMPLOS = Path(__file__).resolve().parents[1] / "ejemplos"


class ModeloProhibido:
    """`ClienteLLM` que anota cada llamada y falla: ninguna ruta de dato crudo debe usarlo."""

    nombre = "openai"
    modelo = "prohibido"

    def __init__(self) -> None:
        self.llamadas: list[str] = []

    def pedir(self, system: str | None, user: str, schema: type[BaseModel],
              documento_pdf: Path | None = None, **_: object) -> object:
        self.llamadas.append(schema.__name__)
        raise AssertionError(f"Se llamó al modelo ({schema.__name__}) en una ruta sin criterio")


class ModeloSeguro:
    """`ClienteLLM` que siempre sugiere el mismo código con confianza alta."""

    nombre = "openai"
    modelo = "seguro"

    def __init__(self, codigo: str) -> None:
        self.codigo = codigo
        self.llamadas: list[str] = []

    def pedir(self, system: str | None, user: str, schema: type[BaseModel],
              documento_pdf: Path | None = None, **_: object) -> llm.Respuesta:
        self.llamadas.append(schema.__name__)
        return llm.Respuesta(PropuestaCodigoLLM(codigo=self.codigo, confianza=0.99, razon="x"))


def _app(servicio, modelo) -> TestClient:  # noqa: ANN001
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: InterpreteLLM(modelo),
                                    limite_subidas=LimitePorIP(maximo=100),
                                    limite_historico=LimitePorIP(maximo=100)), prefix=BASE)
    return TestClient(app)


def _subir_cotizacion(c: TestClient, nombre: str, contenido: bytes,
                      oferente: str = "Oferente Nuevo"):
    return c.post(SUBIDA, data={"oferente": oferente},
                  files={"archivo": (nombre, contenido, "text/csv")})


def test_cargar_historico_con_descripcion_desconocida_no_llama_al_modelo(uf: ValorUF) -> None:
    modelo = ModeloProhibido()
    c = _app(crear_servicio_demo(uf=uf), modelo)
    csv = ("fecha;region;codigo;descripcion;unidad;precio_unitario;moneda\n"
           "2025-02-10;07;NB-LUM-LED-018;Luminaria LED 18 W;un;23600;CLP\n"
           "2025-02-10;07;;Arriendo de andamio colgante especial;un;50000;CLP\n").encode()

    r = c.post(f"{BASE}/historico/precios", files={"archivo": ("h.csv", csv)})

    assert r.status_code == 200, r.text
    cuerpo = r.json()
    assert (cuerpo["filas_cargadas"], cuerpo["n_filas_dudosas"]) == (1, 1)
    dudosa = cuerpo["filas_dudosas"][0]
    assert dudosa["texto"] == "Arriendo de andamio colgante especial"
    assert dudosa["motivo"].startswith("Sin código: corrígelo o agrega el sinónimo")
    assert modelo.llamadas == []
    assert gasto.uso()["llm_llamadas_hoy"] == 0


def test_arrancar_la_demo_no_llama_al_modelo(monkeypatch: pytest.MonkeyPatch,
                                             uf: ValorUF) -> None:
    modelo = ModeloProhibido()
    creados: list[str] = []

    def crear_cliente(*_: object, **__: object) -> ModeloProhibido:
        creados.append("cliente")
        return modelo

    for modulo in (llm, interprete, lectura_pdf, api):
        if hasattr(modulo, "crear_cliente"):
            monkeypatch.setattr(modulo, "crear_cliente", crear_cliente)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-invalida")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("POSTGRES_URL", raising=False)
    monkeypatch.setattr(api, "obtener_uf", lambda _config: uf)

    servicio = api.ServicioDemo()()

    assert {r["id"] for r in servicio.licitaciones()} == {
        "mirador-sanitarias", "alto-maule-electricas",  # y las obras base, que se siembran solas
        "base-aeropuerto-el-tepual", "base-materiales-cet-copiapo", "base-cubiertas-rancagua",
        "lota-807-respaldo"}
    assert modelo.llamadas == [] and creados == []
    assert gasto.uso()["llm_llamadas_hoy"] == 0


def test_subir_cotizacion_con_encabezado_raro_da_422_sin_llamar_al_modelo(uf: ValorUF) -> None:
    modelo = ModeloProhibido()
    c = _app(crear_servicio_demo(uf=uf), modelo)
    raro = "Cosa;Medida;Numero;Plata\nExcavacion zanja;m3;840;15900\n".encode()

    r = _subir_cotizacion(c, "raro.csv", raro)

    assert r.status_code == 422
    detalle = r.json()["detail"]
    assert "No se encontró una tabla de precios" in detalle
    for columna in ("descripción", "unidad", "cantidad", "precio unitario o total"):
        assert columna in detalle
    assert modelo.llamadas == []


@pytest.mark.parametrize(("encabezado", "campo"), [
    ("Cant.", "cantidad"), ("Cubicación", "cantidad"), ("P.U.", "pu"), ("Precio unit.", "pu"),
    ("Prec.", "pu"), ("Valor unitario", "pu"), ("Valor total", "total"), ("U. medida", "unidad"),
    ("Unidad de medida", "unidad"), ("Concepto", "descripcion"),
])
def test_sinonimos_de_columna_del_encabezado(encabezado: str, campo: str) -> None:
    assert campo_de(encabezado) == campo


def test_encabezado_con_abreviaturas_se_lee_sin_modelo(uf: ValorUF) -> None:
    modelo = ModeloProhibido()
    c = _app(crear_servicio_demo(uf=uf), modelo)
    abreviado = ("Concepto;U. medida;Cant.;Precio unit.;Valor total\n"
                 "Excavacion zanja;m3;840;15900;13356000\n").encode()

    r = _subir_cotizacion(c, "abreviado.csv", abreviado)

    assert r.status_code == 200, r.text
    assert r.json()["partidas_leidas"] == 1
    assert modelo.llamadas == []


def test_la_sugerencia_de_codigo_para_una_linea_dudosa_no_se_aplica_sola(uf: ValorUF) -> None:
    modelo = ModeloSeguro("NB-ALC-PVC-110")
    c = _app(crear_servicio_demo(uf=uf), modelo)
    cotizacion = ("Descripcion;Unid;Cantidad;P.U.;Total\n"
                  "Tubo raro marca X 110;m;10;9000;90000\n").encode()

    r = _subir_cotizacion(c, "dudosa.csv", cotizacion)

    assert r.status_code == 200, r.text
    assert modelo.llamadas == ["PropuestaCodigoLLM"]
    dudosos = [h for h in c.get(f"{BASE}/licitaciones/{LICITACION}/hallazgos").json()
               if h["oferente"] == "Oferente Nuevo" and h["tipo"] == "codigo_dudoso"]
    assert len(dudosos) == 1
    assert dudosos[0]["codigo"] == "NB-ALC-PVC-110"  # sugerido, a confirmar por una persona
    assert dudosos[0]["estado"] == "pendiente"
