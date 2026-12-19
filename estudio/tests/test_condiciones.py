"""Condiciones comerciales: el código lee números y exclusiones; el modelo solo la prosa."""

from __future__ import annotations

import io

from fastapi import FastAPI
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from pydantic import BaseModel

from nextbrick_estudio import llm
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.condiciones import extraer, leer_condiciones
from nextbrick_estudio.condiciones_modelo import ExclusionesLLM, ExclusionLLM, interpretar
from nextbrick_estudio.config import LICITACION_DEMO
from nextbrick_estudio.llm import Respuesta
from nextbrick_estudio.modelos import Nota, Origen, ValorUF
from nextbrick_estudio.pipeline import Recursos
from nextbrick_estudio.repositorio import RepositorioMemoria
from nextbrick_estudio.servicio import Servicio

BASE = "/api/estudio/licitaciones"
PDF_IS = LICITACION_DEMO.parent / "pdf" / "ppto-IS.pdf"
LICITACIONES = ("mirador-sanitarias", "alto-maule-electricas")


def _notas(*textos: str) -> list[Nota]:
    return [Nota(texto=t, origen=Origen(archivo="cot.xlsx", hoja="Hoja1", fila=20 + i))
            for i, t in enumerate(textos)]


class ModeloFalso:
    """`ClienteLLM` sin red: responde `salida` (o falla con `falla`) y cuenta las llamadas."""

    nombre = "openai"
    modelo = "falso"

    def __init__(self, salida: BaseModel | None = None, falla: str | None = None) -> None:
        self.salida, self.falla, self.llamadas = salida, falla, 0

    def pedir(self, system, user, schema, documento_pdf=None, **_: object) -> Respuesta:
        self.llamadas += 1
        if self.falla:
            return Respuesta(None, "El modelo no respondió a tiempo", falla=self.falla)
        return Respuesta(self.salida)


# --- extracción por código ------------------------------------------------------------------

def test_codigo_saca_plazo_validez_anticipo_iva_y_garantias_de_las_notas() -> None:
    c = extraer(_notas("Plazo de ejecución: 16 semanas desde la entrega de terreno.",
                       "Validez de la oferta: 7 días", "Anticipo 30% a la firma del contrato.",
                       "Forma de pago: estados de pago mensuales contra avance, retención 5%.",
                       "Boleta de garantía de fiel cumplimiento 10% del contrato.",
                       "Reajuste mensual según IPC.", "Valores netos, más IVA."))
    assert c.plazo_dias.valor == 112
    assert c.validez_dias.valor == 7
    assert c.anticipo_pct.valor == 30
    assert c.retencion_pct.valor == 5
    assert c.garantia_pct.valor == 10
    assert c.reajuste.valor == "IPC"
    assert c.iva_incluido.valor is False
    assert c.forma_pago.valor.startswith("estados de pago mensuales")
    assert c.anticipo_pct.origen.fila == 22  # cada dato con su celda


def test_codigo_entiende_sin_anticipo_iva_incluido_y_validez_con_fecha() -> None:
    c = extraer(_notas("Sin anticipo.", "Precios con IVA incluido.",
                       "Oferta válida hasta el 22-12-2026.", "Precios fijos, sin reajuste."))
    assert c.anticipo_pct.valor == 0
    assert c.iva_incluido.valor is True
    assert c.validez_hasta.valor == "2026-12-22"
    assert c.reajuste.valor == "ninguno"
    assert c.plazo_dias is None  # lo que no dice queda None, nunca cero


def test_exclusion_explicita_se_lee_por_codigo_y_calza_con_el_catalogo(recursos: Recursos) -> None:
    c = extraer(_notas("No incluye retiro de escombros ni transporte a botadero."),
                diccionario=recursos.diccionario, catalogo=recursos.catalogo)
    assert [e.texto for e in c.exclusiones] == ["retiro de escombros", "transporte a botadero"]
    assert c.exclusiones[0].codigos == ("NB-RES-RET-000",)
    assert c.interpretado_por == "codigo" and c.exclusiones_texto == ()


def test_condiciones_del_pdf_con_pagina() -> None:
    c = leer_condiciones(PDF_IS, [])
    assert c.plazo_dias.valor == 112 and c.retencion_pct.valor == 5
    assert c.validez_dias.valor == 30
    assert c.plazo_dias.origen.hoja == "página 1"
    assert "empalmes y derechos de servicios" in [e.texto for e in c.exclusiones]


# --- prosa: modelo falso y modelo caído ------------------------------------------------------

PROSA = "La rotura de pavimentos la coordinará el mandante con la inspección técnica."


def test_prosa_que_el_codigo_no_entiende_queda_como_texto() -> None:
    c = extraer(_notas("Validez de la oferta: 30 días", PROSA))
    assert [n.texto for n in c.exclusiones_texto] == [PROSA]
    assert c.interpretado_por == "texto"


def test_modelo_falso_interpreta_la_prosa_y_el_codigo_valida_lo_que_devuelve() -> None:
    c = extraer(_notas(PROSA))
    modelo = ModeloFalso(ExclusionesLLM(exclusiones=[
        ExclusionLLM(frase=0, texto="rotura y reposición de pavimentos", codigo="NB-EXC-ZAN-000"),
        ExclusionLLM(frase=0, texto="algo inventado", codigo="NB-NO-EXISTE"),
        ExclusionLLM(frase=7, texto="frase que no existe", codigo=None)]))
    r = interpretar(c, {"NB-EXC-ZAN-000": "Excavación de zanjas"}, cliente=modelo)
    assert modelo.llamadas == 1
    assert r.interpretado_por == "modelo"
    assert [(e.texto, e.codigos, e.interpretado_por) for e in r.exclusiones] == [
        ("rotura y reposición de pavimentos", ("NB-EXC-ZAN-000",), "modelo"),
        ("algo inventado", (), "modelo")]  # código inventado: se descarta; índice malo: fuera
    assert r.exclusiones[0].origen == c.exclusiones_texto[0].origen
    assert r.exclusiones_texto == c.exclusiones_texto  # el texto crudo queda como respaldo


def test_modelo_caido_deja_el_texto_crudo() -> None:
    c = extraer(_notas(PROSA))
    r = interpretar(c, {}, cliente=ModeloFalso(falla="timeout"))
    assert r.interpretado_por == "texto"
    assert r.exclusiones == () and [n.texto for n in r.exclusiones_texto] == [PROSA]


def test_sin_prosa_pendiente_no_se_llama_al_modelo() -> None:
    modelo = ModeloFalso(ExclusionesLLM(exclusiones=[]))
    interpretar(extraer(_notas("Validez de la oferta: 30 días")), {}, cliente=modelo)
    assert modelo.llamadas == 0


# --- demo: endpoint, hallazgos nuevos y ranking intacto ------------------------------------

def _ids(c: TestClient, lic: str, tipos: set[str]) -> set[tuple[str, str]]:
    return {(h["tipo"], h["oferente_corto"]) for h in c.get(f"{BASE}/{lic}/hallazgos").json()
            if h["tipo"] in tipos}


TIPOS = {"exclusion", "validez_corta", "anticipo_alto", "plazo_mayor"}


def test_hallazgos_de_condiciones_en_las_dos_demo(cliente: TestClient) -> None:
    assert _ids(cliente, "mirador-sanitarias", TIPOS) == {
        ("exclusion", "Redes"), ("validez_corta", "Redes"), ("plazo_mayor", "Instala Sur"),
        ("anticipo_alto", "Aqua")}
    assert _ids(cliente, "alto-maule-electricas", TIPOS) == {
        ("exclusion", "Ampere"), ("validez_corta", "Voltamar"), ("plazo_mayor", "Voltamar"),
        ("anticipo_alto", "Ohmnia")}


def test_hallazgo_de_exclusion_cita_la_celda_y_la_partida(cliente: TestClient) -> None:
    h = next(x for x in cliente.get(f"{BASE}/mirador-sanitarias/hallazgos").json()
             if x["tipo"] == "exclusion")
    assert h["codigo"] == "NB-RES-RET-000" and h["oferente"] == "Redes del Pacífico"
    assert h["fuente"]["archivo"] == "COT-RDP-0412.xlsx" and h["fuente"]["fila"]
    assert h["texto_original"] == "retiro de escombros" and h["estado"] == "pendiente"
    borrador = cliente.post(f"{BASE}/mirador-sanitarias/hallazgos/{h['id']}/consulta").json()
    assert "retiro de escombros" in borrador["cuerpo"]


def test_cuadro_de_condiciones(cliente: TestClient) -> None:
    r = cliente.get(f"{BASE}/mirador-sanitarias/condiciones")
    assert r.status_code == 200
    cuadro = r.json()
    assert cuadro["plazo_estudio_dias"] == 120
    assert cuadro["umbrales"] == {"validez_minima_dias": 15, "anticipo_maximo_pct": 20}
    por = {o["oferente_corto"]: o for o in cuadro["oferentes"]}
    assert por["Redes"]["validez"]["dias"] == 7
    assert por["Redes"]["validez"]["vence_el"] == "2026-12-23"
    assert por["Redes"]["exclusiones"][0]["pide_el_itemizado"] == ["NB-RES-RET-000"]
    assert por["Cordillera"]["hallazgos"] == []  # condiciones limpias
    assert por["Instala Sur"]["interpretado_por"] == "texto"  # demo sin modelo: prosa cruda
    assert por["Aqua"]["anticipo_pct"]["fuente"]["hoja"] == "Resumen"
    assert cliente.get(f"{BASE}/no-existe/condiciones").status_code == 404


def test_ranking_y_hallazgos_previos_no_cambian(uf: ValorUF) -> None:
    """Las condiciones no tocan el ranking de los presets que no las ponderan (todos menos
    `integral`) ni los hallazgos que ya existían: la misma demo con las condiciones borradas da
    el mismo ranking (salvo `alertas_comerciales`) y los mismos hallazgos, menos los nuevos."""
    con = crear_servicio_demo(uf=uf)
    sin_condiciones = {
        lic: r.model_copy(update={"cotizaciones": tuple(
            c.model_copy(update={"condiciones": None}) for c in r.cotizaciones)})
        for lic in LICITACIONES for r in (con.resultado(lic),)}
    sin = Servicio(con.recursos_demo, RepositorioMemoria(), sin_condiciones)
    def sin_alertas(rk: dict) -> dict:  # `alertas_comerciales` solo explica, no pondera
        return {**rk, "oferentes": [{k: v for k, v in o.items() if k != "alertas_comerciales"}
                                    for o in rk["oferentes"]]}

    for lic in LICITACIONES:
        for preset in (p for p in con.presets() if p != "integral"):  # integral sí las pondera
            assert sin_alertas(con.ranking(lic, preset)) == sin_alertas(sin.ranking(lic, preset))
        ahora = [h for h in con.hallazgos(lic) if h["tipo"] not in TIPOS]
        assert ahora == sin.hallazgos(lic)
        assert len(con.hallazgos(lic)) == len(ahora) + 4


def test_excel_trae_hoja_condiciones(cliente: TestClient) -> None:
    r = cliente.get(f"{BASE}/mirador-sanitarias/cuadro.xlsx")
    libro = load_workbook(io.BytesIO(r.content))
    hoja = libro["Condiciones"]
    filas = {f[0]: f for f in hoja.iter_rows(min_row=2, values_only=True) if f[0]}
    assert filas["Redes del Pacífico"][2] == 7
    assert "retiro de escombros" in filas["Redes del Pacífico"][10]


class InterpreteNulo:
    """Hay modelo configurado, pero no sugiere códigos (solo importa que no sea None)."""

    def proponer_codigo(self, linea, catalogo):
        return None


def _subir_con_modelo(uf: ValorUF, monkeypatch, modelo: ModeloFalso) -> dict:
    monkeypatch.setattr(llm, "crear_cliente", lambda *a, **k: modelo)
    servicio = crear_servicio_demo(uf=uf)
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, lambda: None,
                                    interprete=lambda: InterpreteNulo()), prefix="/api/estudio")
    c = TestClient(app)
    archivo = (LICITACION_DEMO / "cotizaciones" / "ppto IS.xlsx").read_bytes()
    r = c.post(f"{BASE}/mirador-sanitarias/cotizaciones", data={"oferente": "Nuevo Oferente"},
               files={"archivo": ("ppto IS.xlsx", archivo)})
    assert r.status_code == 200, r.text
    return next(o for o in c.get(f"{BASE}/mirador-sanitarias/condiciones").json()["oferentes"]
                if o["oferente"] == "Nuevo Oferente")


def test_subida_con_modelo_interpreta_la_prosa(uf: ValorUF, monkeypatch) -> None:
    modelo = ModeloFalso(ExclusionesLLM(exclusiones=[
        ExclusionLLM(frase=0, texto="rotura y reposición de pavimentos", codigo=None)]))
    fila = _subir_con_modelo(uf, monkeypatch, modelo)
    assert fila["interpretado_por"] == "modelo"
    assert [e["texto"] for e in fila["exclusiones"]] == ["rotura y reposición de pavimentos"]


def test_subida_con_modelo_caido_deja_texto(uf: ValorUF, monkeypatch) -> None:
    fila = _subir_con_modelo(uf, monkeypatch, ModeloFalso(falla="timeout"))
    assert fila["interpretado_por"] == "texto"
    assert fila["exclusiones_texto"][0]["texto"].startswith("La rotura y reposición")
