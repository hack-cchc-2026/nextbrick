"""Traspaso en vivo desde el estudio (pasos 01–06): `GET /api/estudio/licitaciones/{id}/contexto-cad`.

`fixtures/estudio/contexto-cad-mirador-sanitarias.json` es una respuesta real de ese endpoint (módulo
`nextbrick_estudio` de origin/main, licitación demo, preset `equilibrado`). El motor la tiene que leer tal
cual, tomar de ahí la UF, los pesos y los precios que traiga, y completar con el archivo de ejemplo los
códigos que el estudio no trae (marcados ficticios).
"""

from __future__ import annotations

import io
import json
import sys
import types
from pathlib import Path

import pytest
from apoyo import FIXTURES

from nextbrick_cad import servicios as S
from nextbrick_cad.comparar import pesos_efectivos
from nextbrick_cad.datos import Datos, combinar_handoff, handoff_desde_dict

ESTUDIO = Path(__file__).parent / "fixtures" / "estudio" / "contexto-cad-mirador-sanitarias.json"


def _respuesta() -> dict:
    return json.loads(ESTUDIO.read_text(encoding="utf-8"))


def test_lee_la_respuesta_del_estudio_tal_cual():
    r = _respuesta()
    h = handoff_desde_dict(r, "contexto-cad")
    assert len(h.precios) == len(r["precios_uf"]) > 0
    assert h.pesos_mandante == {k: float(v) for k, v in r["pesos_mandante"].items()}
    assert h.uf_del_dia["valor_clp"] == r["uf_del_dia"]["valor_clp"]
    # la fuente de la UF viene como {texto, url}: queda como texto
    assert isinstance(h.uf_del_dia["fuente"], str) and "UF" in h.uf_del_dia["fuente"]
    assert h.proyecto_tipo == {}  # el estudio manda null
    p = next(p for p in h.precios if p.codigo_nb == "NB-RSE-ACE-100")
    assert p.region == "05" and p.n_registros == 5 and not p.historia_insuficiente and p.fuentes
    # sus precios dicen «(dato sintético)» en cada fuente: se tratan como precios de ejemplo
    assert p.ficticio and h.ficticio


def test_unidades_en_mayuscula_y_precio_nulo():
    r = _respuesta()
    r["precios_uf"][0]["unidad"] = "ML"
    r["precios_uf"][1]["unidad"] = "M3"
    r["precios_uf"][2].update(uf_por_unidad=None, historia_insuficiente=True)
    h = handoff_desde_dict(r)
    assert [p.unidad for p in h.precios[:2]] == ["m", "m3"]
    assert h.precios[2].uf_por_unidad is None and h.precios[2].historia_insuficiente


def test_combinar_completa_con_el_archivo_de_ejemplo():
    vivo = handoff_desde_dict(_respuesta(), "estudio")
    respaldo = Datos(FIXTURES, estudio=False).handoff()
    h = combinar_handoff(vivo, respaldo)
    del_estudio = {p.codigo_nb for p in vivo.precios}
    del_archivo = {p.codigo_nb for p in respaldo.precios}
    assert {p.codigo_nb for p in h.precios} == del_estudio | del_archivo
    assert set(h.codigos_de_respaldo) == del_archivo - del_estudio
    assert h.pesos_mandante == vivo.pesos_mandante and h.uf_del_dia == vivo.uf_del_dia
    originales = {p.codigo_nb: p for p in respaldo.precios}
    assert all(p.ficticio == (originales[p.codigo_nb].ficticio or respaldo.ficticio)
               for p in h.precios if p.codigo_nb in h.codigos_de_respaldo)


def _url_falsa(monkeypatch, cuerpo: dict | Exception, vistos: list[str]):
    import urllib.request

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def urlopen(pedido, timeout=None):
        vistos.append(pedido.full_url)
        if isinstance(cuerpo, Exception):
            raise cuerpo
        return Resp(json.dumps(cuerpo).encode())

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)


def test_desde_url(monkeypatch):
    vistos: list[str] = []
    _url_falsa(monkeypatch, _respuesta(), vistos)
    url = "http://localhost:8000/api/estudio/licitaciones/mirador-sanitarias/contexto-cad?preset=equilibrado"
    d = Datos(FIXTURES, handoff_url=url, estudio=False)
    h = d.handoff()
    assert vistos == [url] and h.origen == "url"
    assert h.pesos_mandante == {k: float(v) for k, v in _respuesta()["pesos_mandante"].items()}
    assert h.codigos_de_respaldo  # nuestros códigos no están en la licitación demo
    # los pesos del estudio mandan en la comparación
    pesos, notas = pesos_efectivos(d, None)
    assert pesos["cadena_de_valor"] == 44 and not notas
    r = d.resumen()
    assert r["handoff_origen"] == "url" and r["handoff_codigos_de_respaldo"]


def test_url_caida_usa_el_archivo_y_avisa(monkeypatch):
    _url_falsa(monkeypatch, OSError("conexión rechazada"), [])
    d = Datos(FIXTURES, handoff_url="http://localhost:9/nada", estudio=False)
    h = d.handoff()
    assert h is not None and h.origen == "archivo"
    assert any("localhost:9" in a and "archivo de ejemplo" in a for a in d.avisos)


def test_estudio_en_el_mismo_proceso(monkeypatch):
    llamadas = []

    class Servicio:
        def contexto_cad(self, licitacion, preset):
            llamadas.append((licitacion, preset))
            r = _respuesta()  # en el mismo proceso, `model_dump()` deja tuplas donde el JSON tiene listas
            r["precios_uf"] = tuple({**p, "fuentes": tuple(p["fuentes"])} for p in r["precios_uf"])
            return r

    paquete = types.ModuleType("nextbrick_estudio")
    paquete.__path__ = []  # paquete
    api = types.ModuleType("nextbrick_estudio.api")
    api.servicio_por_defecto = lambda: Servicio()
    config = types.ModuleType("nextbrick_estudio.config")
    config.LICITACION_DEMO = Path("/x/demo/mirador-sanitarias")
    paquete.__spec__ = importlib_spec("nextbrick_estudio")
    monkeypatch.setitem(sys.modules, "nextbrick_estudio", paquete)
    monkeypatch.setitem(sys.modules, "nextbrick_estudio.api", api)
    monkeypatch.setitem(sys.modules, "nextbrick_estudio.config", config)
    monkeypatch.delenv("NEXTBRICK_CAD_LICITACION", raising=False)
    monkeypatch.setenv("NEXTBRICK_CAD_PRESET", "precio")
    d = Datos(FIXTURES, estudio=True)
    h = d.handoff()
    assert llamadas == [("mirador-sanitarias", "precio")]
    assert h.origen == "estudio" and h.pesos_mandante["cadena_de_valor"] == 44


def importlib_spec(nombre: str):
    import importlib.machinery

    return importlib.machinery.ModuleSpec(nombre, loader=None, is_package=True)


def test_sin_estudio_instalado_queda_el_archivo():
    d = Datos(FIXTURES, estudio=True)  # nextbrick_estudio no está instalado en el entorno de cad
    if "nextbrick_estudio" in sys.modules:
        pytest.skip("el estudio está instalado en este entorno")
    assert d.handoff().origen == "archivo" and not d.avisos


def test_los_costos_dicen_de_donde_salen_los_precios(monkeypatch, reales):
    """Con el estudio conectado, los complementos siguen costeados (con los precios de respaldo) y lo dicen."""
    vistos: list[str] = []
    _url_falsa(monkeypatch, _respuesta(), vistos)
    d = Datos(reales.raiz, handoff_url="http://estudio/api/estudio/licitaciones/x/contexto-cad", estudio=False)
    c = S.complementar_ids(d, "baumax-pequeno-condominio-3p", "puerto-varas-01", regimen="general")
    assert c["fuente_precios"]["origen"] == "url" and c["fuente_precios"]["codigos_de_respaldo"]
    if c["costo_complementos_uf"] is not None:
        assert c["precios_ficticios"] and c["etiqueta_precios"] == "precios de ejemplo (ficticios)"
