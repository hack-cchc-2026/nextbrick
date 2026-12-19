"""Rendimiento sin cambiar respuestas: conexiones reutilizadas y cabeceras de caché.

- El pool (`conexiones_pg`) solo reutiliza el socket: lo que una instancia decide, otra lo ve.
- Las respuestas son idénticas con y sin reutilizar conexiones.
- Un GET ya en caliente no abre conexiones nuevas.
- Solo las rutas estáticas llevan `Cache-Control`.
Los casos de Postgres usan el mismo `dsn_prueba` que `test_repositorio_pg` (se saltan sin base).
"""

from __future__ import annotations

import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from nextbrick_estudio import conexiones_pg  # noqa: E402
from nextbrick_estudio.api import crear_router, crear_servicio_demo  # noqa: E402
from nextbrick_estudio.conexiones_pg import PING_TRAS_S, Pool  # noqa: E402
from nextbrick_estudio.modelos import ValorUF  # noqa: E402
from nextbrick_estudio.servicio import Servicio  # noqa: E402

psycopg = pytest.importorskip("psycopg")

from psycopg.pq import TransactionStatus  # noqa: E402
from test_repositorio_pg import _borrar_tablas, dsn_prueba  # noqa: E402,F401

from nextbrick_estudio.historico_pg import AlmacenHistoricoPostgres  # noqa: E402
from nextbrick_estudio.repositorio_pg import RepositorioPostgres  # noqa: E402

LIC = "mirador-sanitarias"
PRESETS = ("equilibrado", "precio", "cumplimiento")


# --- pool sin base: reglas de préstamo y devolución ------------------------------------------

class _Info:
    def __init__(self) -> None:
        self.transaction_status = TransactionStatus.IDLE


class ConexionFalsa:
    def __init__(self, ping_falla: bool = False) -> None:
        self.closed = False
        self.broken = False
        self.info = _Info()
        self.pings = 0
        self._ping_falla = ping_falla

    def execute(self, _sql: str) -> None:
        self.pings += 1
        if self._ping_falla:
            self.broken = True
            raise psycopg.OperationalError("conexión cortada")

    def close(self) -> None:
        self.closed = True


def _pool(abiertas: list[ConexionFalsa], reloj: list[float], **kw: Any) -> Pool:
    def abrir(_dsn: str, _t: int) -> ConexionFalsa:
        conexion = ConexionFalsa(**kw)
        abiertas.append(conexion)
        return conexion
    return Pool("postgresql://x", 5, reloj=lambda: reloj[0], abrir=abrir)  # type: ignore[arg-type]


def test_pool_reutiliza_la_conexion_sana() -> None:
    abiertas: list[ConexionFalsa] = []
    pool = _pool(abiertas, [0.0])
    primera = pool.prestar()
    pool.devolver(primera)
    assert pool.prestar() is primera and len(abiertas) == 1 and primera.pings == 0


def test_pool_no_reutiliza_rota_cerrada_ni_con_transaccion_abierta() -> None:
    abiertas: list[ConexionFalsa] = []
    pool = _pool(abiertas, [0.0])
    for estropear in (lambda c: setattr(c, "broken", True),
                      lambda c: setattr(c, "closed", True),
                      lambda c: setattr(c.info, "transaction_status", TransactionStatus.INERROR)):
        conexion = pool.prestar()
        estropear(conexion)
        pool.devolver(conexion)
        otra = pool.prestar()
        assert otra is not conexion and conexion.closed
        pool.devolver(otra)


def test_pool_prueba_la_conexion_quieta_y_la_cambia_si_murio() -> None:
    abiertas: list[ConexionFalsa] = []
    reloj = [0.0]
    pool = _pool(abiertas, reloj, ping_falla=True)
    vieja = pool.prestar()
    pool.devolver(vieja)
    reloj[0] += PING_TRAS_S + 1
    nueva = pool.prestar()
    assert vieja.pings == 1 and vieja.closed and nueva is not vieja


def test_pool_apagado_por_entorno_abre_una_por_operacion(monkeypatch) -> None:
    monkeypatch.setenv(conexiones_pg.VARIABLE_REUTILIZAR, "0")
    abiertas: list[ConexionFalsa] = []
    pool = _pool(abiertas, [0.0])
    primera = pool.prestar()
    pool.devolver(primera)
    assert primera.closed and pool.prestar() is not primera


# --- con Postgres: dos instancias sobre la misma base -----------------------------------------

def _dsn_instancia(dsn: str, nombre: str) -> str:
    """Otra clave de pool para la misma base: simula otra instancia serverless."""
    return f"{dsn}{'&' if '?' in dsn else '?'}application_name={nombre}"


@pytest.fixture
def base_limpia(dsn_prueba: str) -> Iterator[str]:  # noqa: F811
    conexiones_pg.vaciar_todos()
    _borrar_tablas(dsn_prueba)
    with psycopg.connect(dsn_prueba, autocommit=True) as c:
        for tabla in ("estudio_historico_precios", "estudio_historico_proveedores",
                      "estudio_historico_estado"):
            c.execute(f"DROP TABLE IF EXISTS {tabla}")  # nombres fijos, no input
    yield dsn_prueba
    conexiones_pg.vaciar_todos()


def _servicio(dsn: str, uf: ValorUF) -> Servicio:
    return crear_servicio_demo(uf=uf, repo=RepositorioPostgres(dsn),
                               historico=AlmacenHistoricoPostgres(dsn))


def _cliente(servicio: Servicio) -> TestClient:
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio), prefix="/api/estudio")
    return TestClient(app)


def _estado(cliente: TestClient, hallazgo_id: str) -> str:
    hallazgos = cliente.get(f"/api/estudio/licitaciones/{LIC}/hallazgos").json()
    return next(h["estado"] for h in hallazgos if h["id"] == hallazgo_id)


def test_lo_que_decide_una_instancia_lo_ve_la_otra(base_limpia: str, uf: ValorUF) -> None:
    a = _cliente(_servicio(_dsn_instancia(base_limpia, "a"), uf))
    b = _cliente(_servicio(_dsn_instancia(base_limpia, "b"), uf))
    hallazgo = a.get(f"/api/estudio/licitaciones/{LIC}/hallazgos").json()[0]["id"]
    ranking_antes = b.get(f"/api/estudio/licitaciones/{LIC}/ranking").json()
    assert _estado(b, hallazgo) == "pendiente"  # b ya tiene conexiones en su pool

    assert a.post(f"/api/estudio/hallazgos/{hallazgo}/decision",
                  json={"decision": "descartar"}).status_code == 200
    assert _estado(b, hallazgo) == "descartada"

    oferente = ranking_antes["oferentes"][0]["oferente"]
    assert b.post(f"/api/estudio/licitaciones/{LIC}/adjudicacion",
                  json={"oferente": oferente}).status_code == 200
    assert a.get(f"/api/estudio/licitaciones/{LIC}").json() == \
        b.get(f"/api/estudio/licitaciones/{LIC}").json()
    assert a.get(f"/api/estudio/licitaciones/{LIC}/contexto-cad").json()["adjudicacion"][
        "oferente"] == oferente

    assert b.post(f"/api/estudio/licitaciones/{LIC}/reiniciar").status_code == 200
    assert _estado(a, hallazgo) == "pendiente"
    assert a.get(f"/api/estudio/licitaciones/{LIC}/ranking").json() == ranking_antes


def _rutas_get() -> list[str]:
    p = f"/api/estudio/licitaciones/{LIC}"
    return ["/api/estudio/licitaciones", p, f"{p}/hallazgos",
            *(f"{p}/ranking?preset={x}" for x in PRESETS), f"{p}/contexto-cad",
            f"{p}/consultas", "/api/estudio/historico", "/api/estudio/precios-publicos"]


def _recorrido(cliente: TestClient) -> list[Any]:
    """GETs, una decisión y los mismos GETs otra vez (todo lo que la web pide)."""
    antes = [cliente.get(r).json() for r in _rutas_get()]
    hallazgo = antes[2][0]["id"]
    decision = cliente.post(f"/api/estudio/hallazgos/{hallazgo}/decision",
                            json={"decision": "confirmar"}).json()
    despues = [cliente.get(r).json() for r in _rutas_get()]
    cliente.post(f"/api/estudio/licitaciones/{LIC}/reiniciar")
    return [antes, decision, despues]


def test_respuestas_identicas_con_y_sin_reutilizar_conexiones(
        base_limpia: str, uf: ValorUF, monkeypatch) -> None:
    con_pool = _recorrido(_cliente(_servicio(base_limpia, uf)))
    conexiones_pg.vaciar_todos()
    _borrar_tablas(base_limpia)
    monkeypatch.setenv(conexiones_pg.VARIABLE_REUTILIZAR, "0")
    sin_pool = _recorrido(_cliente(_servicio(base_limpia, uf)))
    assert con_pool == sin_pool


def test_get_en_caliente_no_abre_conexiones_nuevas(base_limpia: str, uf: ValorUF,
                                                   monkeypatch) -> None:
    cliente = _cliente(_servicio(base_limpia, uf))
    for ruta in _rutas_get():
        assert cliente.get(ruta).status_code == 200  # calienta pool y esquema
    abiertas: list[int] = []
    original = psycopg.connect
    monkeypatch.setattr(psycopg, "connect", lambda *a, **k: abiertas.append(1) or original(*a, **k))
    for ruta in _rutas_get():
        assert cliente.get(ruta).status_code == 200
    assert abiertas == []


def test_conexion_cortada_por_la_base_se_reemplaza_tras_la_pausa(base_limpia: str) -> None:
    reloj = [0.0]
    pool = Pool(base_limpia, 5, reloj=lambda: reloj[0])
    conexion = pool.prestar()
    pid = conexion.info.backend_pid
    pool.devolver(conexion)
    with psycopg.connect(base_limpia, autocommit=True) as admin:
        admin.execute("SELECT pg_terminate_backend(%s)", (pid,))
    reloj[0] += PING_TRAS_S + 1
    nueva = pool.prestar()
    assert nueva.execute("SELECT 1").fetchone() == (1,) and nueva.info.backend_pid != pid
    pool.devolver(nueva)
    pool.vaciar()


# --- cabeceras de caché -----------------------------------------------------------------------

def test_cache_control_solo_en_rutas_estaticas(cliente: TestClient) -> None:
    publicos = cliente.get("/api/estudio/precios-publicos")
    assert "max-age" in publicos.headers["cache-control"]
    codigo = publicos.json()["codigos"][0]
    assert "max-age" in cliente.get(f"/api/estudio/precios-publicos/{codigo}").headers[
        "cache-control"]
    for ruta in (f"/api/estudio/licitaciones/{LIC}", f"/api/estudio/licitaciones/{LIC}/hallazgos",
                 "/api/estudio/licitaciones", f"/api/estudio/licitaciones/{LIC}/ranking"):
        assert "cache-control" not in cliente.get(ruta).headers
    assert "cache-control" not in cliente.get("/api/estudio/precios-publicos/NO-EXISTE").headers
