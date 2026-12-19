"""Moneda e IVA: cada cotización se lleva a neto en CLP antes de comparar (paso 02)."""

from __future__ import annotations

from datetime import date
from io import BytesIO
from pathlib import Path

import pytest
from conftest import LICITACION
from fastapi import FastAPI
from fastapi.testclient import TestClient
from nextbrick_estudio import textos
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.lectura import leer_cotizacion
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.modelos import Fuente, ValorUF
from nextbrick_estudio.normalizacion import normalizar_cotizacion, proveedor_uf
from nextbrick_estudio.uf_historica import UFEnFecha
from openpyxl import load_workbook

BASE = "/api/estudio"
ELECTRICAS = "alto-maule-electricas"
EJEMPLO = Path(__file__).resolve().parents[1] / "ejemplos" / "cotizacion-ejemplo.csv"
NETO_EJEMPLO = 183_458_800
OFERENTE = "Montajes Quebrada Verde"
CLAVES_NUEVAS = {"moneda_original", "iva_original", "factor_aplicado", "uf_usada"}


@pytest.fixture
def cliente(uf: ValorUF) -> TestClient:
    servicio = crear_servicio_demo(uf=uf)
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None,
                                    limite_subidas=LimitePorIP(maximo=100)), prefix=BASE)
    return TestClient(app)


# --- Armar variantes del CSV de ejemplo -------------------------------------------------------

def _cl(valor: float, decimales: int = 0) -> str:
    texto = f"{valor:,.{decimales}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def _partidas() -> list[tuple[str, str, float, float]]:
    """(descripción, unidad, cantidad, P.U.) de las 15 partidas del ejemplo."""
    filas = EJEMPLO.read_text(encoding="utf-8").splitlines()[2:-1]
    salida = []
    for f in filas:
        d, u, q, pu, _ = f.split(";")
        salida.append((d, u, float(q.replace(".", "")),
                       float(pu.replace(".", "").replace(",", "."))))
    return salida


def _csv(factor: float = 1.0, titulo: str = "", encabezado_pu: str = "P.U.",
         encabezado_total: str = "Total", cierre: tuple[tuple[str, float], ...] | None = None,
         decimales: int = 2) -> bytes:
    filas = [f"Montajes Quebrada Verde (FICTICIO);{titulo};;;",
             f"Descripcion;Unid;Cantidad;{encabezado_pu};{encabezado_total}"]
    neto = 0.0
    for d, u, q, pu in _partidas():
        total = q * pu
        neto += total
        filas.append(f"{d};{u};{_cl(q)};{_cl(pu * factor, decimales)};"
                     f"{_cl(total * factor, decimales)}")
    for texto, valor in (cierre if cierre is not None else (("TOTAL", neto * factor),)):
        filas.append(f"{texto};;;;{_cl(valor, decimales)}")
    return ("\n".join(filas) + "\n").encode("utf-8")


def _subir(cliente: TestClient, contenido: bytes, oferente: str = OFERENTE,
           licitacion: str = LICITACION) -> dict:
    r = cliente.post(f"{BASE}/licitaciones/{licitacion}/cotizaciones",
                     data={"oferente": oferente},
                     files={"archivo": ("cotizacion.csv", contenido, "text/csv")})
    assert r.status_code == 200, r.text
    return r.json()


def _cotizacion(cliente: TestClient, oferente: str, licitacion: str = LICITACION) -> dict:
    lic = cliente.get(f"{BASE}/licitaciones/{licitacion}").json()
    return next(c for c in lic["cotizaciones"] if c["oferente"] == oferente)


def _hallazgos(cliente: TestClient, oferente: str, licitacion: str = LICITACION) -> list[dict]:
    return [h for h in cliente.get(f"{BASE}/licitaciones/{licitacion}/hallazgos").json()
            if h["tipo"] == "iva_o_moneda" and h["oferente"] == oferente]


# --- Detección y normalización ----------------------------------------------------------------

def test_csv_neto_queda_igual_y_expone_las_claves_nuevas(cliente: TestClient) -> None:
    _subir(cliente, EJEMPLO.read_bytes())
    c = _cotizacion(cliente, OFERENTE)
    assert CLAVES_NUEVAS <= c.keys()
    assert (c["moneda_original"], c["iva_original"], c["factor_aplicado"], c["uf_usada"]) == (
        "CLP", "neto", 1.0, None)
    assert c["neto_ofertado"] == NETO_EJEMPLO
    assert _hallazgos(cliente, OFERENTE) == []


def test_detecta_iva_incluido_por_texto_y_compara_neto(cliente: TestClient) -> None:
    _subir(cliente, _csv(1.19, titulo="Valores con IVA incluido"))
    c = _cotizacion(cliente, OFERENTE)
    assert (c["moneda_original"], c["iva_original"]) == ("CLP", "incluido")
    assert c["factor_aplicado"] == pytest.approx(1 / 1.19)
    assert c["neto_ofertado"] == pytest.approx(NETO_EJEMPLO, abs=2)
    assert "IVA incluido" in c["evidencias_normalizacion"][0]["texto"]
    [h] = _hallazgos(cliente, OFERENTE)
    assert h["motivo"] == "normalizada" and h["fuentes"]
    assert h["diferencia_clp"] == pytest.approx(NETO_EJEMPLO * 0.19, abs=2)


def test_detecta_iva_incluido_por_fila_de_total(cliente: TestClient) -> None:
    neto = NETO_EJEMPLO
    cierre = (("Neto", neto), ("IVA 19%", neto * 0.19), ("Total", neto * 1.19))
    _subir(cliente, _csv(1.19, cierre=cierre))  # sin ningún texto que diga IVA incluido
    c = _cotizacion(cliente, OFERENTE)
    assert c["iva_original"] == "incluido"
    assert c["neto_ofertado"] == pytest.approx(neto, abs=2)
    assert c["total_declarado"] == pytest.approx(neto, abs=2)
    assert "× 1,19" in c["evidencias_normalizacion"][0]["texto"]
    assert c["avisos_lectura"] == []  # la suma calza con el neto ya normalizado


def test_fila_de_total_con_partidas_netas_es_neto(cliente: TestClient) -> None:
    neto = NETO_EJEMPLO
    cierre = (("Neto", neto), ("IVA 19%", neto * 0.19), ("Total", neto * 1.19))
    _subir(cliente, _csv(1.0, cierre=cierre))
    c = _cotizacion(cliente, OFERENTE)
    assert (c["iva_original"], c["factor_aplicado"], c["neto_ofertado"]) == ("neto", 1.0, neto)


def test_desconocido_deja_aviso_sin_hallazgo_si_no_hay_diferencia(cliente: TestClient) -> None:
    _subir(cliente, _csv(1.0))  # solo «TOTAL», sin decir si trae IVA
    c = _cotizacion(cliente, OFERENTE)
    assert c["iva_original"] == "desconocido" and c["aviso_normalizacion"]
    assert c["neto_ofertado"] == NETO_EJEMPLO
    assert _hallazgos(cliente, OFERENTE) == []


def test_desconocido_19_por_ciento_sobre_los_demas_es_sospecha(cliente: TestClient) -> None:
    neto_otro = cliente.get(f"{BASE}/licitaciones/{ELECTRICAS}").json()["cotizaciones"][1]
    assert neto_otro["oferente"] == "Ohmnia Eléctrica" and neto_otro["iva_original"] == "neto"
    # Ohmnia (factor 1,04 sobre la base) vuelve a cotizar con P.U. ≈ 19 % sobre la mediana de
    # los demás (base × 1,19) y un CSV que no dice si trae IVA (sin las notas de condiciones).
    alza = 1.19 / 1.04
    contenido = (Path(__file__).resolve().parents[1] / "demo" / ELECTRICAS / "cotizaciones"
                 / "OHMNIA-P-1120.csv").read_text(encoding="utf-8")
    filas = contenido.splitlines()
    fin = next(i for i, f in enumerate(filas) if f.startswith("TOTAL NETO"))

    def a_num(t: str) -> float:
        return float(t.replace(".", "").replace(",", "."))

    nuevas = [filas[0], filas[1]]
    for f in filas[2:fin]:
        d, u, q, pu, total = f.split(";")
        nuevas.append(f"{d};{u};{q};{_cl(a_num(pu) * alza, 2)};{_cl(a_num(total) * alza)}")
    nuevas.append("TOTAL;;;;" + _cl(a_num(filas[fin].split(";")[-1]) * alza))
    _subir(cliente, ("\n".join(nuevas) + "\n").encode(), oferente="Ohmnia Eléctrica",
           licitacion=ELECTRICAS)
    c = _cotizacion(cliente, "Ohmnia Eléctrica", ELECTRICAS)
    assert c["iva_original"] == "desconocido" and c["factor_aplicado"] == 1.0
    [h] = _hallazgos(cliente, "Ohmnia Eléctrica", ELECTRICAS)
    assert h["motivo"] == "sospecha_iva"
    assert h["delta_pct"] == pytest.approx(19, abs=4)
    assert h["referencia"] == pytest.approx(c["neto_ofertado"] / 1.19, abs=1)
    assert "IVA" in h["fuentes"][0]["texto"]


def test_uf_se_convierte_con_la_uf_del_dia_de_recepcion(tmp_path: Path) -> None:
    uf_del_10 = ValorUF(fecha="2026-12-10", valor_clp=39_000.0, ficticio=False,
                        fuente=Fuente(texto="mindicador.cl", url="https://mindicador.cl"))
    pedidas: list[str] = []

    def uf_para(recibido_en: str) -> tuple[ValorUF, None]:
        pedidas.append(recibido_en)
        return uf_del_10, None

    archivo = tmp_path / "cotizacion-uf.csv"
    archivo.write_bytes(_csv(1 / 39_000, titulo="Valores netos en UF", encabezado_pu="P.U. UF",
                             encabezado_total="Total UF", decimales=6))
    lineas, declarado, avisos = leer_cotizacion(archivo)
    normalizadas, nuevo_declarado, _, n = normalizar_cotizacion(
        archivo, lineas, declarado, avisos, "2026-12-10T11:00:00-03:00", uf_para, 1.0)
    assert pedidas == ["2026-12-10T11:00:00-03:00"]
    assert (n.moneda_original, n.iva_original, n.uf_usada) == ("UF", "neto", uf_del_10)
    assert n.factor_aplicado == 39_000.0
    assert n.neto_original == pytest.approx(NETO_EJEMPLO / 39_000, rel=1e-6)
    assert sum(l.total for l in normalizadas if l.descripcion != "TOTAL") == pytest.approx(
        NETO_EJEMPLO, abs=20)
    assert nuevo_declarado == pytest.approx(NETO_EJEMPLO, abs=20)
    assert lineas[0].pu == pytest.approx(15_900 / 39_000, abs=1e-6)  # el original no cambia


def test_proveedor_uf_usa_la_uf_de_esa_fecha_y_avisa_si_no_hay(recursos, uf: ValorUF) -> None:
    del_10 = ValorUF(fecha="2026-12-10", valor_clp=39_001.5, ficticio=False,
                     fuente=Fuente(texto="mindicador.cl"))
    pedidas: list[date] = []

    def uf_en(dia: date) -> UFEnFecha:
        pedidas.append(dia)
        if dia == date(2026, 12, 10):
            return UFEnFecha(del_10, aproximada=False)
        return UFEnFecha(uf, aproximada=True)  # sin valor de ese día

    uf_para = proveedor_uf(recursos.config.uf, uf, uf_en)
    assert uf_para(f"{uf.fecha}T12:00:00-03:00") == (uf, None)  # el día del motor: sin pedir
    assert uf_para("2026-12-10T23:30:00-03:00") == (del_10, None)
    usada, aviso = uf_para("2026-11-02T12:00:00-03:00")
    assert usada == uf and f"UF del {textos.fecha('2026-11-02')}:" in aviso
    assert pedidas == [date(2026, 12, 10), date(2026, 11, 2)]


def test_uf_subida_sin_red_usa_la_uf_del_motor_con_aviso(cliente: TestClient, uf: ValorUF
                                                         ) -> None:
    _subir(cliente, _csv(1 / uf.valor_clp, titulo="Valores en UF", encabezado_pu="P.U. UF",
                         encabezado_total="Total UF", decimales=6))
    c = _cotizacion(cliente, OFERENTE)
    assert c["moneda_original"] == "UF" and c["uf_usada"]["valor_clp"] == uf.valor_clp
    assert c["neto_ofertado"] == pytest.approx(NETO_EJEMPLO, abs=50)


# --- Corrección manual --------------------------------------------------------------------------

def _ranking(cliente: TestClient, preset: str = "precio") -> dict[str, dict]:
    rk = cliente.get(f"{BASE}/licitaciones/{ELECTRICAS}/ranking?preset={preset}").json()
    return {o["oferente_corto"]: o for o in rk["oferentes"]}


def test_override_recalcula_ranking_y_queda_en_la_auditoria(cliente: TestClient) -> None:
    url = f"{BASE}/licitaciones/{ELECTRICAS}/cotizaciones/Voltamar/normalizacion"
    antes = _ranking(cliente)["Voltamar"]
    r = cliente.post(url, json={"iva": "incluido", "autor": "NV"})
    assert r.status_code == 200, r.text
    c = r.json()
    assert (c["oferente"], c["iva_original"], c["normalizacion_manual"]) == (
        "Voltamar Instalaciones", "incluido", True)
    assert c["neto_ofertado"] == pytest.approx(antes["ofertado"] / 1.19, abs=2)
    assert _ranking(cliente)["Voltamar"]["ofertado"] == c["neto_ofertado"]
    [h] = _hallazgos(cliente, "Voltamar Instalaciones", ELECTRICAS)
    assert h["motivo"] == "normalizada"

    [evento] = [e for e in cliente.get(f"{BASE}/licitaciones/{ELECTRICAS}/auditoria").json()
                if e["accion"] == "corregir_normalizacion"]
    assert evento["autor"] == "NV" and evento["objetivo"] == "Voltamar Instalaciones"
    assert (evento["antes"]["iva"], evento["despues"]["iva"]) == ("neto", "incluido")

    de_vuelta = cliente.post(url, json={"iva": "neto"}).json()
    assert de_vuelta["neto_ofertado"] == pytest.approx(antes["ofertado"], abs=2)
    assert _hallazgos(cliente, "Voltamar Instalaciones", ELECTRICAS) == []


def test_override_de_moneda_y_reiniciar_vuelve_a_lo_detectado(cliente: TestClient) -> None:
    url = f"{BASE}/licitaciones/{ELECTRICAS}/cotizaciones/Faradio%20Montajes/normalizacion"
    original = _ranking(cliente)["Faradio"]["ofertado"]
    c = cliente.post(url, json={"iva": "neto"}).json()  # la persona dice que no traía IVA
    assert c["neto_ofertado"] == pytest.approx(original * 1.19, abs=2)
    cliente.post(f"{BASE}/licitaciones/{ELECTRICAS}/reiniciar")
    assert _ranking(cliente)["Faradio"]["ofertado"] == original


def test_override_valida_cuerpo_y_oferente(cliente: TestClient) -> None:
    base = f"{BASE}/licitaciones/{ELECTRICAS}/cotizaciones"
    assert cliente.post(f"{base}/Voltamar/normalizacion", json={}).status_code == 422
    assert cliente.post(f"{base}/Voltamar/normalizacion",
                        json={"iva": "a veces"}).status_code == 422
    assert cliente.post(f"{base}/Nadie/normalizacion", json={"iva": "neto"}).status_code == 404
    assert cliente.post(f"{BASE}/licitaciones/no-existe/cotizaciones/Voltamar/normalizacion",
                        json={"iva": "neto"}).status_code == 404


# --- Demo: un caso con IVA incluido y otro en UF, sin cambiar los rankings ------------------

# Los mismos rankings que antes de que Faradio cotizara con IVA y Ampere en UF.
RANKINGS_ALTO_MAULE = {  # (oferente, posición, por precio, ajustado, ofertado, ajustado $)
    "precio": [("Faradio", 1, 2, 1, 98052497, 98052497),
               ("Voltamar", 2, 1, 2, 88033347, 101218117),
               ("Ampere", 3, 3, 3, 111939417, 104878077),
               ("Ohmnia", 4, 4, 4, 122317326, 122317326)],
    "equilibrado": [("Faradio", 1, 2, 1, 98052497, 98052497),
                    ("Ampere", 2, 3, 3, 111939417, 104878077),
                    ("Voltamar", 3, 1, 2, 88033347, 101218117),
                    ("Ohmnia", 4, 4, 4, 122317326, 122317326)],
    "cumplimiento": [("Faradio", 1, 2, 1, 98052497, 98052497),
                     ("Ohmnia", 2, 4, 4, 122317326, 122317326),
                     ("Ampere", 3, 3, 3, 111939417, 104878077),
                     ("Voltamar", 4, 1, 2, 88033347, 101218117)],
}


def test_demo_alto_maule_normaliza_iva_y_uf_sin_cambiar_rankings(cliente: TestClient,
                                                                 uf: ValorUF) -> None:
    faradio = _cotizacion(cliente, "Faradio Montajes", ELECTRICAS)
    ampere = _cotizacion(cliente, "Ampere Lontué", ELECTRICAS)
    assert (faradio["moneda_original"], faradio["iva_original"]) == ("CLP", "incluido")
    assert (ampere["moneda_original"], ampere["iva_original"]) == ("UF", "neto")
    assert ampere["uf_usada"]["fecha"] == "2026-12-18" == uf.fecha  # día de recepción
    assert ampere["factor_aplicado"] == uf.valor_clp
    for preset, esperado in RANKINGS_ALTO_MAULE.items():
        filas = _ranking(cliente, preset)
        orden = sorted(filas.values(), key=lambda f: f["posicion"])
        assert [(f["oferente_corto"], f["posicion"], f["posicion_por_precio"],
                 f["posicion_ajustado"], f["ofertado"], f["ajustado"]) for f in orden] == esperado
    mirador = cliente.get(f"{BASE}/licitaciones/{LICITACION}").json()["cotizaciones"]
    assert {c["moneda_original"] for c in mirador} == {"CLP"}
    assert all(c["factor_aplicado"] == 1.0 for c in mirador)


def test_cuadro_e_informe_dicen_moneda_e_iva_de_origen(cliente: TestClient) -> None:
    r = cliente.get(f"{BASE}/licitaciones/{ELECTRICAS}/cuadro.xlsx?criterio=precio")
    assert r.status_code == 200
    hoja = load_workbook(BytesIO(r.content))["Resumen"]
    filas = [[c.value for c in f] for f in hoja.iter_rows()]
    encabezado = next(f for f in filas if f[0] == "Lugar")
    col = encabezado.index("Moneda e IVA de origen")
    por_oferente = {f[1]: f[col] for f in filas[filas.index(encabezado) + 1:] if f[1]}
    assert "IVA incluido" in por_oferente["Faradio Montajes"]
    assert por_oferente["Ampere Lontué"].startswith("UF a $")
    hallazgos = load_workbook(BytesIO(r.content))["Hallazgos"]
    assert "IVA o moneda" in {f[0].value for f in hallazgos.iter_rows(min_row=2)}
    assert cliente.get(f"{BASE}/licitaciones/{ELECTRICAS}/informe.pdf?criterio=precio"
                       ).status_code == 200


def test_reajuste_segun_uf_no_vuelve_uf_una_cotizacion_en_pesos(cliente: TestClient) -> None:
    _subir(cliente, _csv(1.0, titulo="Reajuste según UF. Valores netos, más IVA."))
    c = _cotizacion(cliente, OFERENTE)
    assert (c["moneda_original"], c["iva_original"], c["neto_ofertado"]) == (
        "CLP", "neto", NETO_EJEMPLO)


# --- «bruto»: IVA solo si habla de un monto, no de la madera ------------------------------------

def _detectar_iva(tmp_path: Path, encabezado_pu: str, descripcion: str) -> str:
    from nextbrick_estudio.moneda_iva import detectar
    archivo = tmp_path / "cot.csv"
    archivo.write_text(f"Descripcion;Unid;Cantidad;{encabezado_pu};Total\n"
                       f"{descripcion};m;100;1.500;150.000\n"
                       "Clavo corriente 4 pulgadas;kg;10;2.000;20.000\n"
                       "TOTAL;;;;170.000\n", encoding="utf-8")
    lineas, _, _ = leer_cotizacion(archivo, 1.0)
    return detectar(archivo, lineas, 1.0).iva


@pytest.mark.parametrize("descripcion", ["PINO 2X4 MT BRUTO", "Madera en bruto 2x3",
                                         "Pino brutos dimensionado"])
def test_bruto_en_la_descripcion_de_una_partida_no_es_iva(tmp_path: Path,
                                                          descripcion: str) -> None:
    """Real (1638-32-LE25): «PINO … MT BRUTO» descontaba 19 % a todas las ofertas."""
    assert _detectar_iva(tmp_path, "P.U.", descripcion) == "desconocido"


@pytest.mark.parametrize("encabezado", ["Precio bruto", "Valor unitario bruto", "Bruto",
                                        "Montos brutos"])
def test_bruto_en_un_encabezado_de_precio_si_es_iva_incluido(tmp_path: Path,
                                                             encabezado: str) -> None:
    assert _detectar_iva(tmp_path, encabezado, "Pino dimensionado 2x4") == "incluido"


# --- Dólares: se avisan y no se comparan (no hay tipo de cambio en el repo) ---------------------

USD = Path(__file__).resolve().parents[1] / "ejemplos" / "bordes" / "contenido" / "oferta-usd.xlsx"


def _subir_archivo(cliente: TestClient, ruta: Path, oferente: str) -> dict:
    r = cliente.post(f"{BASE}/licitaciones/{LICITACION}/cotizaciones", data={"oferente": oferente},
                     files={"archivo": (ruta.name, ruta.read_bytes(), "application/octet-stream")})
    assert r.status_code == 200, r.text
    return r.json()


def test_oferta_en_usd_se_avisa_y_no_se_compara(cliente: TestClient) -> None:
    oferente = "Acabados Borde SpA"
    antes = {f["oferente"]: f["ajustado"]
             for f in cliente.get(f"{BASE}/licitaciones/{LICITACION}/ranking").json()["oferentes"]}
    _subir_archivo(cliente, USD, oferente)
    assert _cotizacion(cliente, oferente)["moneda_original"] == "USD"
    [h] = _hallazgos(cliente, oferente)
    assert h["motivo"] == "moneda_extranjera" and h["unidad"] == "USD"
    assert any("dólares" in f["texto"] for f in h["fuentes"])
    propios = [x for x in cliente.get(f"{BASE}/licitaciones/{LICITACION}/hallazgos").json()
               if x["oferente"] == oferente]
    assert not [x for x in propios if x["tipo"] in ("omision", "cantidad_baja", "cantidad_alta",
                                                     "precio_fuera_de_rango")]
    rk = cliente.get(f"{BASE}/licitaciones/{LICITACION}/ranking").json()
    assert oferente not in {f["oferente"] for f in rk["oferentes"]}
    assert any(s["oferente"] == oferente and "USD" in s["razon"] for s in rk["sin_datos"])
    assert {f["oferente"]: f["ajustado"] for f in rk["oferentes"]} == antes


def test_dolar_en_una_nota_de_reajuste_no_vuelve_usd_una_oferta_en_pesos(
        cliente: TestClient) -> None:
    _subir(cliente, _csv(1.0, titulo="Valores netos. Reajuste según tipo de cambio del dólar."))
    assert _cotizacion(cliente, OFERENTE)["moneda_original"] == "CLP"
