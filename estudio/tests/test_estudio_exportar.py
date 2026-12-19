"""El cuadro comparativo se descarga en Excel con las tres hojas y el mismo ranking de la API."""

from __future__ import annotations

from io import BytesIO

from conftest import LICITACION
from fastapi.testclient import TestClient
from openpyxl import load_workbook

BASE = "/api/estudio"


def test_descarga_cuadro_con_tres_hojas_y_ranking_de_la_api(cliente: TestClient) -> None:
    r = cliente.get(f"{BASE}/licitaciones/{LICITACION}/cuadro.xlsx", params={"criterio": "precio"})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/vnd.openxmlformats")
    assert f'filename="cuadro-{LICITACION}-precio.xlsx"' in r.headers["content-disposition"]
    assert r.headers["content-disposition"].startswith("attachment")

    libro = load_workbook(BytesIO(r.content))
    assert libro.sheetnames == ["Resumen", "Partidas", "Hallazgos", "Condiciones"]

    ranking = cliente.get(f"{BASE}/licitaciones/{LICITACION}/ranking",
                          params={"preset": "precio"}).json()["oferentes"]
    resumen = [fila for fila in libro["Resumen"].iter_rows(values_only=True)]
    i = next(n for n, f in enumerate(resumen) if f[0] == "Lugar")
    filas = resumen[i + 1:i + 1 + len(ranking)]
    assert [(f[1], f[3], f[4]) for f in filas] == [
        (o["oferente"], o["ofertado"], o["ajustado"]) for o in ranking]
    assert filas[0][1] == "Sanitaria Cordillera"  # 2° por precio ofertado, 1° ajustado

    hallazgos = cliente.get(f"{BASE}/licitaciones/{LICITACION}/hallazgos").json()
    assert libro["Hallazgos"].max_row - 1 >= len(hallazgos)
    # La omisión de Redes en retiro de escombros queda marcada en la hoja Partidas.
    partidas = libro["Partidas"]
    fila = next(f for f in partidas.iter_rows() if f[0].value == "NB-RES-RET-000")
    marcadas = [c for c in fila if c.fill.fill_type == "solid"]
    assert marcadas and any(c.value == "no cotizó" for c in marcadas)
    assert any("Datos de demo ficticios" in str(f[0]) for f in resumen)


def test_cuadro_de_licitacion_inexistente_o_criterio_invalido(cliente: TestClient) -> None:
    assert cliente.get(f"{BASE}/licitaciones/no-existe/cuadro.xlsx").status_code == 404
    assert cliente.get(f"{BASE}/licitaciones/{LICITACION}/cuadro.xlsx",
                       params={"criterio": "barato"}).status_code == 422
