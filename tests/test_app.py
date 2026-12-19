import sys
import types

from fastapi import APIRouter
from fastapi.testclient import TestClient

from api.index import crear_app


def test_salud_sin_modulos(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("POSTGRES_URL", raising=False)
    cliente = TestClient(crear_app())
    datos = cliente.get("/api/salud").json()
    assert datos["ok"] is True
    assert datos["base_datos"] is False
    assert set(datos["modulos"]) == {"estudio", "cad"}


def test_salud_informa_el_uso_del_modelo(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("LLM_MAX_LLAMADAS_DIA", "7")
    datos = TestClient(crear_app()).get("/api/salud").json()
    assert datos["llm_tope_dia"] == 7
    assert isinstance(datos["llm_llamadas_hoy"], int)


def test_salud_trae_tokens_y_costo_sin_perder_las_claves_viejas(monkeypatch):
    from nextbrick_estudio import gasto

    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("POSTGRES_URL", raising=False)
    monkeypatch.setenv("LLM_PRECIO_ENTRADA_USD_MTOK", "1")
    monkeypatch.setenv("LLM_PRECIO_SALIDA_USD_MTOK", "4")
    cliente = TestClient(crear_app())
    gasto.almacen().sumar_tokens_llm(gasto.hoy(), "modelo-salud", 1_000_000, 1_000_000, 0)
    datos = cliente.get("/api/salud").json()
    for clave in ("ok", "modulos", "version", "base_datos", "llm", "llm_llamadas_hoy",
                  "llm_tope_dia", "metricas_hoy"):
        assert clave in datos
    assert datos["llm_tokens_hoy"]["por_modelo"]["modelo-salud"] == {
        "entrada": 1_000_000, "salida": 1_000_000, "cacheados": 0}
    assert datos["llm_costo_hoy_usd"] >= 5.0
    assert datos["llm_costo_total_usd"] >= datos["llm_costo_hoy_usd"]


def test_salud_sin_precio_deja_el_costo_en_null(monkeypatch):
    for nombre in ("DATABASE_URL", "POSTGRES_URL", "LLM_PRECIO_ENTRADA_USD_MTOK",
                   "LLM_PRECIO_SALIDA_USD_MTOK"):
        monkeypatch.delenv(nombre, raising=False)
    datos = TestClient(crear_app()).get("/api/salud").json()
    assert datos["llm_costo_hoy_usd"] is None
    assert datos["llm_costo_total_usd"] is None
    assert datos["costo"] == "sin precio configurado"
    assert {"entrada", "salida", "cacheados", "por_modelo"} <= set(datos["llm_tokens_hoy"])


def test_modulo_faltante_responde_pendiente(monkeypatch):
    monkeypatch.setitem(sys.modules, "nextbrick_cad", None)  # fuerza ImportError
    monkeypatch.setitem(sys.modules, "nextbrick_cad.api", None)
    respuesta = TestClient(crear_app()).get("/api/cad/cualquier/cosa")
    assert respuesta.status_code == 503
    assert respuesta.json() == {"estado": "pendiente", "modulo": "cad"}


def test_router_estudio_se_monta_desde_nextbrick_estudio_api(monkeypatch):
    router = APIRouter()

    @router.get("/hola")
    def hola() -> dict:
        return {"hola": "estudio"}

    falso = types.ModuleType("nextbrick_estudio.api")
    falso.router = router
    monkeypatch.setitem(sys.modules, "nextbrick_estudio", types.ModuleType("nextbrick_estudio"))
    monkeypatch.setitem(sys.modules, "nextbrick_estudio.api", falso)
    cliente = TestClient(crear_app())
    assert cliente.get("/api/estudio/hola").json() == {"hola": "estudio"}
    assert cliente.get("/api/salud").json()["modulos"]["estudio"] is True


def test_base_datos_no_expone_valor(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgres://secreto")
    cuerpo = TestClient(crear_app()).get("/api/salud").text
    assert "secreto" not in cuerpo
    assert '"base_datos":true' in cuerpo


def test_router_cad_se_monta_desde_nextbrick_cad_api(monkeypatch):
    router = APIRouter()

    @router.get("/ping")
    def ping() -> dict:
        return {"cad": "ok"}

    falso = types.ModuleType("nextbrick_cad.api")
    falso.router = router
    monkeypatch.setitem(sys.modules, "nextbrick_cad", types.ModuleType("nextbrick_cad"))
    monkeypatch.setitem(sys.modules, "nextbrick_cad.api", falso)
    cliente = TestClient(crear_app())
    assert cliente.get("/api/cad/ping").json() == {"cad": "ok"}
    assert cliente.get("/api/salud").json()["modulos"]["cad"] is True


def test_raiz_sirve_el_front_y_sus_archivos():
    cliente = TestClient(crear_app())
    raiz = cliente.get("/")
    assert raiz.status_code == 200
    assert "text/html" in raiz.headers["content-type"]
    assert 'src="js/inicio.js"' in raiz.text
    for ruta in ("/js/inicio.js", "/js/api.js", "/css/app.css", "/mock/licitacion.json"):
        assert cliente.get(ruta).status_code == 200, ruta


def test_rutas_api_tienen_prioridad_sobre_el_front(monkeypatch):
    monkeypatch.setitem(sys.modules, "nextbrick_estudio", None)  # fuerza ImportError
    monkeypatch.setitem(sys.modules, "nextbrick_estudio.api", None)
    cliente = TestClient(crear_app())
    assert cliente.get("/api/salud").json()["ok"] is True
    assert cliente.get("/api/estudio/licitaciones/x").status_code == 503


def test_estudio_faltante_responde_pendiente_y_salud_lo_marca(monkeypatch):
    monkeypatch.setitem(sys.modules, "nextbrick_estudio", None)  # fuerza ImportError
    monkeypatch.setitem(sys.modules, "nextbrick_estudio.api", None)
    cliente = TestClient(crear_app())
    respuesta = cliente.get("/api/estudio/licitaciones")
    assert respuesta.status_code == 503
    assert respuesta.json() == {"estado": "pendiente", "modulo": "estudio"}
    assert cliente.get("/api/salud").json()["modulos"]["estudio"] is False


def test_salud_informa_el_proveedor_del_modelo_sin_exponer_la_clave(monkeypatch):
    for nombre in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "LLM_PROVIDER"):
        monkeypatch.delenv(nombre, raising=False)
    assert TestClient(crear_app()).get("/api/salud").json()["llm"] is None

    monkeypatch.setenv("OPENAI_API_KEY", "sk-secreta-openai")
    cuerpo = TestClient(crear_app()).get("/api/salud")
    assert cuerpo.json()["llm"] == "openai" and "sk-secreta" not in cuerpo.text

    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-secreta")
    assert TestClient(crear_app()).get("/api/salud").json()["llm"] == "anthropic"
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    cuerpo = TestClient(crear_app()).get("/api/salud")
    assert cuerpo.json()["llm"] == "openai" and "secreta" not in cuerpo.text


def test_422_del_estudio_en_espanol_y_el_resto_como_fastapi(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("POSTGRES_URL", raising=False)
    app = crear_app()

    @app.get("/api/otra-cosa")
    def otra_cosa(n: int) -> dict:
        return {"n": n}

    cliente = TestClient(app)
    r = cliente.post("/api/estudio/licitaciones/mirador-sanitarias/cierre",
                     json={"monto_final_clp": 0, "fecha_termino": "2026-11-30",
                           "atraso_dias": 0})
    assert r.status_code == 422
    assert r.json()["detail"] == "monto_final_clp: debe ser mayor que 0"
    assert r.json()["errores"][0]["loc"] == ["body", "monto_final_clp"]
    otra = cliente.get("/api/otra-cosa", params={"n": "x"})
    assert otra.status_code == 422 and isinstance(otra.json()["detail"], list)
