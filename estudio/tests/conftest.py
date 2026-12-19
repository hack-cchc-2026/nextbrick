"""Fixtures del estudio. Nada sale a la red: UF fija y sin modelo (o un modelo falso)."""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from nextbrick_estudio import gasto, llm_fallas  # noqa: E402
from nextbrick_estudio.api import crear_router, crear_servicio_demo  # noqa: E402
from nextbrick_estudio.config import LICITACION_DEMO  # noqa: E402
from nextbrick_estudio.modelos import Resultado, ValorUF  # noqa: E402
from nextbrick_estudio.pipeline import Recursos, cargar_recursos, procesar  # noqa: E402
from nextbrick_estudio.repositorio import RepositorioMemoria  # noqa: E402
from nextbrick_estudio.uf import limpiar_cache, uf_respaldo  # noqa: E402
from nextbrick_estudio.uf_historica import UFEnFecha  # noqa: E402

LICITACION = "mirador-sanitarias"
COTIZACIONES = LICITACION_DEMO / "cotizaciones"


@pytest.fixture(autouse=True)
def sin_red(monkeypatch: pytest.MonkeyPatch) -> None:
    """Cualquier intento de abrir una URL en un test falla en voz alta."""
    def prohibido(*_: object, **__: object) -> None:
        raise AssertionError("Los tests no deben salir a la red")

    monkeypatch.setattr("urllib.request.urlopen", prohibido)
    for nombre in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "LLM_PROVIDER", "OPENAI_MODEL",
                   "LLM_MAX_LLAMADAS_DIA", "LLM_PRECIO_ENTRADA_USD_MTOK",
                   "LLM_PRECIO_SALIDA_USD_MTOK", "LLM_PRECIO_CACHE_USD_MTOK", "LLM_TIMEOUT_S",
                   "LLM_TIMEOUT_AGENTE_S", "LLM_TIMEOUT_PDF_S"):
        monkeypatch.delenv(nombre, raising=False)


@pytest.fixture(autouse=True)
def uf_sin_cache() -> None:
    """La caché diaria de la UF no pasa de un test a otro."""
    limpiar_cache()


@pytest.fixture(autouse=True)
def gasto_limpio() -> None:
    """Cada test parte con el contador del modelo en cero y sin respuestas guardadas."""
    gasto.usar_almacen(RepositorioMemoria())


@pytest.fixture(autouse=True)
def cortacircuito_cerrado() -> None:
    """Las fallas del modelo de un test no dejan en pausa al siguiente."""
    llm_fallas.cortacircuito.reiniciar()


def sin_uf_historica(dia: date) -> UFEnFecha:
    """UF por fecha sin red: nunca hay valor (la del día, aproximada)."""
    return UFEnFecha(uf_respaldo(cargar_recursos().config.uf), True)


@pytest.fixture(scope="session")
def recursos() -> Recursos:
    return cargar_recursos()


@pytest.fixture(scope="session")
def uf(recursos: Recursos) -> ValorUF:
    return uf_respaldo(recursos.config.uf)


@pytest.fixture(scope="session")
def resultado(recursos: Recursos, uf: ValorUF) -> Resultado:
    return procesar(LICITACION_DEMO, recursos, uf)


@pytest.fixture
def cliente(uf: ValorUF) -> TestClient:
    servicio = crear_servicio_demo(uf=uf)
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio), prefix="/api/estudio")
    return TestClient(app)
