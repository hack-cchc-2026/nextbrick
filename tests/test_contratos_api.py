"""La API del estudio queda documentada: cada ruta con resumen y área, y las docs responden.

Si este test falla por una ruta nueva, dale resumen y área en
`estudio/src/nextbrick_estudio/contratos_rutas.py` (o `summary=` y `tags=` en el decorador) y
regenera `docs/contratos.md` con `uv run python scripts/contratos.py`.
"""

import pytest
from fastapi.testclient import TestClient

from api.index import crear_app
from nextbrick_estudio.contratos import clave, operaciones, sin_documentar
from nextbrick_estudio.contratos_rutas import AREAS, RUTAS

PREFIJO = "/api/estudio"


@pytest.fixture(scope="module")
def app():
    return crear_app()


@pytest.fixture(scope="module")
def cliente(app):
    return TestClient(app)


def test_toda_ruta_del_estudio_tiene_resumen_y_area(app):
    """Se mira el OpenAPI crudo de FastAPI (sin los metadatos aplicados)."""
    from fastapi.openapi.utils import get_openapi

    crudo = get_openapi(title="x", version="0", routes=app.routes)
    faltan = sin_documentar(crudo, PREFIJO)
    assert not faltan, (
        "Rutas de /api/estudio sin resumen o sin área: " + ", ".join(faltan)
        + ". Agrégalas en nextbrick_estudio/contratos_rutas.py o con summary= y tags=.")


def test_no_hay_metadatos_de_rutas_que_ya_no_existen(app):
    existentes = {clave(m, r) for m, _, r, _ in operaciones(app.openapi(), PREFIJO)}
    sobran = set(RUTAS) - existentes
    assert not sobran, f"contratos_rutas.py documenta rutas que no existen: {sorted(sobran)}"


def test_el_openapi_documentado_trae_resumen_area_y_errores(app):
    for metodo, ruta, relativa, op in operaciones(app.openapi(), PREFIJO):
        assert op.get("summary"), ruta
        assert op.get("tags") and all(t in AREAS for t in op["tags"]), (ruta, op.get("tags"))
        meta = RUTAS.get(clave(metodo, relativa))
        if meta is not None:
            for codigo in meta.errores:
                assert str(codigo) in op["responses"], (ruta, codigo)


def test_openapi_del_estudio_responde_con_paths(cliente):
    r = cliente.get(f"{PREFIJO}/openapi.json")
    assert r.status_code == 200
    paths = r.json()["paths"]
    assert paths and all(p.startswith(PREFIJO + "/") for p in paths)
    assert f"{PREFIJO}/licitaciones" in paths


def test_docs_del_estudio_y_de_la_app_responden(cliente):
    docs = cliente.get(f"{PREFIJO}/docs")
    assert docs.status_code == 200 and f"{PREFIJO}/openapi.json" in docs.text
    assert cliente.get("/api/docs").status_code == 200
    completo = cliente.get("/api/openapi.json").json()["paths"]
    assert "/api/salud" in completo and any(p.startswith("/api/cad") for p in completo)


def test_las_rutas_de_docs_no_aparecen_como_endpoints(cliente):
    paths = cliente.get(f"{PREFIJO}/openapi.json").json()["paths"]
    assert f"{PREFIJO}/docs" not in paths and f"{PREFIJO}/openapi.json" not in paths


def test_summary_y_tags_en_el_decorador_tambien_cuentan():
    from fastapi import FastAPI
    from fastapi.openapi.utils import get_openapi

    otra = FastAPI()

    @otra.get(f"{PREFIJO}/con-metadatos", summary="Algo nuevo", tags=["cierre"])
    def con_metadatos() -> dict:
        return {}

    @otra.get(f"{PREFIJO}/sin-metadatos", tags=["estudio"])
    def sin_metadatos() -> dict:
        return {}

    crudo = get_openapi(title="x", version="0", routes=otra.routes)
    assert sin_documentar(crudo, PREFIJO) == ["GET /sin-metadatos"]
