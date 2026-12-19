"""El kit de pruebas (`estudio/ejemplos/kit`) se lee entero y provoca lo que promete su LEEME.

Para cada licitación del kit, contra el backend en memoria y sin modelo: importa el catálogo del
kit, carga el histórico, crea la licitación con su itemizado, carga el presupuesto, invita a los
oferentes, sube cada cotización (web) y manda el correo de prueba (Postmark). Comprueba que cada
archivo se lee, que el neto en pesos calza y que los hallazgos de cada oferente son exactamente
los que anuncia `casos.json` (de donde salen los LEEME). Regenerar: `scripts/generar_kit.py`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.ingesta_bandeja import BandejaMemoria
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.modelos import ValorUF
from nextbrick_estudio.repositorio import RepositorioMemoria

BASE = "/api/estudio"
KIT = Path(__file__).resolve().parents[1] / "ejemplos" / "kit"
CASOS = json.loads((KIT / "casos.json").read_text(encoding="utf-8"))
SECRETO = "secreto-de-prueba-kit"
# Hallazgos que se comparan con su código de partida; los demás, solo por tipo.
CON_CODIGO = {"omision", "exclusion", "cantidad_baja", "cantidad_alta", "global_sin_desglose",
              "precio_fuera_de_rango"}
TOLERANCIA_NETO = {"CLP": 0.005, "UF": 0.03}  # en UF depende de la UF que use el backend
TIPOS = {".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
         ".csv": "text/csv", ".pdf": "application/pdf", ".json": "application/json"}

Json = dict[str, Any]


def _limite() -> LimitePorIP:
    return LimitePorIP(maximo=1000)


@pytest.fixture
def cliente(uf: ValorUF, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("INGESTA_SECRETO", SECRETO)
    servicio = crear_servicio_demo(uf=uf, repo=RepositorioMemoria())
    bandeja = BandejaMemoria()
    app = FastAPI()
    app.include_router(crear_router(
        lambda: servicio, redactor=lambda: None, interprete=lambda: None,
        limite_subidas=_limite(), limite_creaciones=_limite(), limite_historico=_limite(),
        limite_catalogo=_limite(), limite_invitados=_limite(), limite_ingesta=_limite(),
        bandeja_correo=lambda: bandeja),
        prefix=BASE)
    return TestClient(app)


def _archivo(ruta: Path) -> dict[str, tuple[str, bytes, str]]:
    return {"archivo": (ruta.name, ruta.read_bytes(), TIPOS[ruta.suffix])}


def _ok(respuesta, codigo: int = 200) -> Json:
    assert respuesta.status_code == codigo, respuesta.text
    return respuesta.json()


def _cargar_memoria(cliente: TestClient) -> None:
    catalogo = _ok(cliente.post(f"{BASE}/catalogo/importar", files=_archivo(KIT / "catalogo.csv")))
    assert catalogo["dudosas"] == [], catalogo
    for tipo in ("precios", "proveedores"):
        cargado = _ok(cliente.post(f"{BASE}/historico/{tipo}",
                                   files=_archivo(KIT / f"historico-{tipo}.csv")))
        assert not cargado.get("dudosas"), cargado


def _crear(cliente: TestClient, caso: Json) -> str:
    carpeta = KIT / caso["carpeta"]
    itemizado = carpeta / "itemizado.csv"
    lic = _ok(cliente.post(f"{BASE}/licitaciones", data={
        "nombre": caso["nombre"], "obra": caso["obra"], "region": caso["region"],
        "especialidad": caso["especialidad"]},
        files={"itemizado": (itemizado.name, itemizado.read_bytes(), "text/csv")}), 201)
    assert (lic["partidas"], lic["partidas_dudosas"]) == (caso["partidas"], 0), lic["dudosas"]
    ppto = _ok(cliente.put(f"{BASE}/licitaciones/{lic['id']}/presupuesto",
                           files=_archivo(carpeta / "presupuesto.csv")))
    assert ppto["partidas_cargadas"] == caso["partidas"] and ppto["ignoradas"] == []
    invitados = json.loads((carpeta / "invitados.json").read_text(encoding="utf-8"))
    _ok(cliente.post(f"{BASE}/licitaciones/{lic['id']}/invitados", json=invitados), 201)
    return lic["id"]


def _correo(cliente: TestClient, ruta: Path, licitacion_id: str | None) -> Json:
    texto = ruta.read_text(encoding="utf-8")
    if licitacion_id:
        texto = texto.replace(CASOS["marca_licitacion"], licitacion_id)
    return _ok(cliente.post(f"{BASE}/ingesta/correo", json=json.loads(texto),
                            headers={"X-Ingesta-Secreto": SECRETO}))


def _subir(cliente: TestClient, lic_id: str, carpeta: Path, oferta: Json) -> None:
    if oferta["por_correo"]:
        recibido = _correo(cliente, carpeta / oferta["correo"], lic_id)
        assert recibido["estado"] == "procesado", recibido
        assert recibido["resumen"]["partidas"] == oferta["partidas_esperadas"], recibido
        return
    r = _ok(cliente.post(f"{BASE}/licitaciones/{lic_id}/cotizaciones",
                         data={"oferente": oferta["oferente"], "rut": oferta["rut"]},
                         files=_archivo(carpeta / oferta["archivo"])))
    assert r["partidas_leidas"] == oferta["partidas_esperadas"], r
    assert r["rut_valido"] is True
    avisos = " ".join(r["avisos_lectura"])
    for aviso in oferta["avisos"]:
        assert aviso in avisos, (oferta["archivo"], r["avisos_lectura"])


def _clave(h: Json) -> tuple[str, str | None]:
    return h["tipo"], h["codigo"] if h["tipo"] in CON_CODIGO else None


def _revisar(cliente: TestClient, lic_id: str, caso: Json) -> None:
    detalle = _ok(cliente.get(f"{BASE}/licitaciones/{lic_id}"))
    netos = {c["oferente"]: c["neto_ofertado"] for c in detalle["cotizaciones"]}
    hallazgos = [h for h in _ok(cliente.get(f"{BASE}/licitaciones/{lic_id}/hallazgos"))
                 if h["tipo"] != "ficha_proveedor"]
    for oferta in caso["ofertas"]:
        nombre, esperado = oferta["oferente"], oferta["neto_clp_esperado"]
        assert netos[nombre] == pytest.approx(esperado, rel=TOLERANCIA_NETO[oferta["moneda"]]), nombre
        reales = {_clave(h) for h in hallazgos if h["oferente"] == nombre}
        prometidos = {_clave(e) for e in oferta["espera"]}
        assert reales == prometidos, (oferta["archivo"], reales)
    ppto = _ok(cliente.get(f"{BASE}/licitaciones/{lic_id}/presupuesto"))
    assert sorted(a["codigo"] for a in ppto["alertas_presupuesto"]) == sorted(
        caso["alertas_presupuesto"])


@pytest.mark.parametrize("caso", CASOS["licitaciones"], ids=lambda c: c["clave"])
def test_licitacion_del_kit_se_lee_y_da_los_hallazgos_del_leeme(cliente: TestClient,
                                                                caso: Json) -> None:
    _cargar_memoria(cliente)
    lic_id = _crear(cliente, caso)
    for oferta in caso["ofertas"]:
        _subir(cliente, lic_id, KIT / caso["carpeta"], oferta)
    _revisar(cliente, lic_id, caso)


def test_correo_sin_licitacion_queda_en_la_bandeja(cliente: TestClient) -> None:
    recibido = _correo(cliente, KIT / CASOS["correo_sin_licitacion"], None)
    assert recibido["estado"] == "sin_licitacion", recibido
    bandeja = _ok(cliente.get(f"{BASE}/ingesta/bandeja"))
    assert [c["estado"] for c in bandeja] == ["sin_licitacion"]


def test_kit_liviano_y_sin_archivos_de_la_organizacion() -> None:
    archivos = [p for p in KIT.rglob("*") if p.is_file()]
    assert sum(p.stat().st_size for p in archivos) < 2 * 1024 * 1024
    assert not [p for p in archivos if p.suffix.lower() in {".dxf", ".docx", ".xml"}
                or p.name.startswith(("01_", "02_", "03_", "04_"))]
