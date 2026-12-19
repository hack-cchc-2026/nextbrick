"""contexto-cad entrega precio para cada partida de complementación de CAD, con `ficticio` explícito.

La última parte lee nuestra respuesta con el cargador de Vicente (`cad/`), que necesita shapely;
sin shapely esa parte se salta.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest
from conftest import LICITACION
from fastapi.testclient import TestClient

BASE = "/api/estudio"
RAIZ = Path(__file__).resolve().parents[2]
CAD_SRC = RAIZ / "cad" / "src"
ALTERNATIVAS = RAIZ / "cad" / "data" / "complementos" / "alternativas.json"
REGIONES_LOTES = ("05", "09", "10", "13")
# un lote de cada región de los lotes de ejemplo de CAD
LOTE_POR_REGION = {"05": "el-quisco-01", "09": "nueva-imperial-01", "10": "puerto-varas-01",
                   "13": "lo-barnechea-01"}
VIT_DEMO = "baumax-pequeno-condominio-3p"


def _codigos_cad() -> set[str]:
    codigos: set[str] = set()

    def recorrer(x: object) -> None:
        if isinstance(x, dict):
            if x.get("codigo_nb") and x.get("unidad"):
                codigos.add(x["codigo_nb"])
            for v in x.values():
                recorrer(v)
        elif isinstance(x, list):
            for v in x:
                recorrer(v)

    recorrer(json.loads(ALTERNATIVAS.read_text(encoding="utf-8")))
    return codigos


def _partidas_de(ficha: dict) -> list[dict]:
    """Partidas costeadas de una ficha de la salida de `complementar` (lote + alternativas)."""
    del_lote = [p for it in ficha["lo_que_agrega_el_lote"]["items"] for p in it["partidas"]]
    return del_lote + [p for a in ficha["alternativas"] for p in a["cuesta"]["partidas"]]


def _contexto(cliente: TestClient) -> dict:
    return cliente.get(f"{BASE}/licitaciones/{LICITACION}/contexto-cad").json()


def test_cada_precio_dice_si_es_ficticio_y_su_fecha(cliente: TestClient) -> None:
    precios = _contexto(cliente)["precios_uf"]
    assert precios and all(isinstance(p["ficticio"], bool) for p in precios)
    con_valor = [p for p in precios if p["uf_por_unidad"] is not None]
    assert all(p["fecha"] for p in con_valor)
    # los históricos de la demo son sintéticos
    acero = next(p for p in precios if p["codigo_nb"] == "NB-RSE-ACE-100")
    assert acero["ficticio"] is True and acero["fecha"]


def test_cada_codigo_de_cad_tiene_precio_en_cada_region_de_sus_lotes(cliente: TestClient) -> None:
    precios = _contexto(cliente)["precios_uf"]
    con_precio = {(p["codigo_nb"], p["region"]) for p in precios if p["uf_por_unidad"] is not None}
    faltan = {(c, r) for c in _codigos_cad() for r in REGIONES_LOTES} - con_precio
    assert not faltan
    # sin duplicados por código y región
    claves = [(p["codigo_nb"], p["region"]) for p in precios]
    assert len(claves) == len(set(claves))


def test_el_dato_publico_va_real_y_el_resto_sintetico(cliente: TestClient) -> None:
    precios = {(p["codigo_nb"], p["region"]): p for p in _contexto(cliente)["precios_uf"]}
    excavacion = precios[("NB-MOV-EXC-000", "05")]
    assert excavacion["ficticio"] is False
    assert excavacion["fuentes"][0]["url"].startswith("https://www.minvu.gob.cl/")
    assert "sin gastos generales ni utilidades" in excavacion["nota"]
    sintetico = precios[("NB-FUN-CAB-000", "13")]
    assert sintetico["ficticio"] is True
    assert sintetico["fuentes"][0]["texto"] == "valor sintético para la demo"


falta_shapely = importlib.util.find_spec("shapely") is None


@pytest.mark.skipif(falta_shapely, reason="el motor CAD necesita shapely (uv run --with shapely --with ezdxf)")
def test_el_cargador_de_cad_encuentra_precio_para_los_complementos(
        cliente: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(CAD_SRC))
    for modulo in [m for m in sys.modules if m.startswith("nextbrick_cad")]:
        monkeypatch.delitem(sys.modules, modulo)
    from nextbrick_cad.complementar import buscar_precio
    from nextbrick_cad.datos import Datos, handoff_desde_dict
    from nextbrick_cad.servicios import complementar_ids

    cuerpo = _contexto(cliente)
    handoff = handoff_desde_dict(cuerpo)
    for codigo in _codigos_cad():
        for region in REGIONES_LOTES:
            precio, _ = buscar_precio(handoff, codigo, region)
            assert precio is not None and precio.uf_por_unidad is not None, (codigo, region)

    ruta = tmp_path / "contexto-cad.json"
    ruta.write_text(json.dumps(cuerpo), encoding="utf-8")
    datos = Datos(handoff=ruta)
    for region, lote in LOTE_POR_REGION.items():
        assert datos.lote(lote).region_codigo == region
        salida = complementar_ids(datos, VIT_DEMO, lote, incluir_verdes=True)
        partidas = [p for f in salida["fichas"] for p in _partidas_de(f)]
        assert any(p.get("costo_uf") is not None for p in partidas), lote
        sin_precio = [p["codigo_nb"] for p in partidas if "sin precio" in (p.get("nota") or "")]
        assert not sin_precio, (lote, sin_precio)
