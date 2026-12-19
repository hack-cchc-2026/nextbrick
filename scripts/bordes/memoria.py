"""Backend en memoria para los casos borde: sin modelo, sin red y sin límite de subidas
(como `estudio/tests/test_kit_pruebas.py`)."""

from __future__ import annotations

from collections.abc import MutableMapping
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from nextbrick_estudio import gasto
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.ingesta_bandeja import BandejaMemoria
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.pipeline import cargar_recursos
from nextbrick_estudio.repositorio import RepositorioMemoria
from nextbrick_estudio.uf import uf_respaldo

BASE = "/api/estudio"
SECRETO = "secreto-de-prueba-bordes"
SIN_MODELO = ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "LLM_PROVIDER", "DATABASE_URL")


def _limite() -> LimitePorIP:
    return LimitePorIP(maximo=100_000)


class _ClienteIPRotativa(TestClient):
    """Cada pedido con otra IP (`X-Forwarded-For`): ningún límite por IP corta la corrida,
    tampoco los que `crear_router` no deja inyectar (p. ej. el del presupuesto)."""

    _n = 0

    def request(self, method: str, url: Any, **kw: Any) -> Any:  # type: ignore[override]
        _ClienteIPRotativa._n += 1
        n = _ClienteIPRotativa._n
        cabeceras = {**(kw.pop("headers", None) or {}),
                     "X-Forwarded-For": f"10.{n // 65536 % 256}.{n // 256 % 256}.{n % 256}"}
        return super().request(method, url, headers=cabeceras, **kw)


def preparar_entorno(entorno: MutableMapping[str, str]) -> None:
    """Sin modelo ni Postgres y con el secreto de la ingesta. El test lo hace con monkeypatch
    para no dejarle el entorno cambiado a los demás tests."""
    for nombre in SIN_MODELO:
        entorno.pop(nombre, None)
    entorno["INGESTA_SECRETO"] = SECRETO


def cliente_memoria() -> TestClient:
    """`raise_server_exceptions=False`: un error sin capturar llega como 500, como en Vercel.
    Llamar antes a `preparar_entorno`."""
    gasto.usar_almacen(RepositorioMemoria())
    servicio = crear_servicio_demo(uf=uf_respaldo(cargar_recursos().config.uf),
                                   repo=RepositorioMemoria())
    bandeja = BandejaMemoria()
    app = FastAPI()
    app.include_router(crear_router(
        lambda: servicio, redactor=lambda: None, interprete=lambda: None,
        limite_subidas=_limite(), limite_creaciones=_limite(), limite_historico=_limite(),
        limite_catalogo=_limite(), limite_invitados=_limite(), limite_ingesta=_limite(),
        bandeja_correo=lambda: bandeja), prefix=BASE)
    return _ClienteIPRotativa(app, raise_server_exceptions=False)


def cargar_memoria(cliente: TestClient, raiz: Path, memoria: dict[str, str]) -> None:
    """Catálogo e histórico de precios del kit (para que haya contra qué comparar)."""
    for ruta, archivo in ((f"{BASE}/catalogo/importar", memoria["catalogo"]),
                          (f"{BASE}/historico/precios", memoria["historico_precios"])):
        p = (raiz / archivo).resolve()
        r = cliente.post(ruta, files={"archivo": (p.name, p.read_bytes(), "text/csv")})
        assert r.status_code == 200, r.text
