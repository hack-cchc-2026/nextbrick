"""El mismo contrato de `AlmacenHistorico` en memoria y en Postgres.

Postgres sale de `NEXTBRICK_TEST_DATABASE_URL` o de un contenedor Docker desechable
(puerto 55433). Sin ninguno, esos casos se saltan. Nunca se usa `DATABASE_URL`.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import time
import uuid
from collections.abc import Callable, Iterator

import pytest

from nextbrick_estudio.historico_almacen import (
    AlmacenHistorico, AlmacenHistoricoMemoria, Modos, PrecioCargado, ProveedorCargado,
    crear_almacen_historico,
)
from nextbrick_estudio.modelos import Contrato

psycopg = pytest.importorskip("psycopg")

from nextbrick_estudio.historico_pg import AlmacenHistoricoPostgres  # noqa: E402

VARIABLE_TEST = "NEXTBRICK_TEST_DATABASE_URL"
PUERTO = 55433
DSN_DOCKER = f"postgresql://postgres:test@localhost:{PUERTO}/postgres"
TABLAS = ("estudio_historico_precios", "estudio_historico_proveedores",
          "estudio_historico_estado")


def _precio(codigo: str = "NB-LUM-LED-018", precio: float = 0.59) -> PrecioCargado:
    return PrecioCargado(codigo=codigo, region="07", fecha="2025-02-10", precio_uf=precio,
                         unidad="un", obra="Edificio Lircay", rut_proveedor="76.123.456-0",
                         uf_aproximada=True, archivo="x.csv")


def _proveedor(ppc: float | None = 64.0) -> ProveedorCargado:
    return ProveedorCargado(rut="77.707.707-7", nombre="Ohmnia", ppc=ppc, semanas=22,
                            contratos=(Contrato(obra="Lircay", aumento_pct=11, atraso_dias=18),))


@pytest.fixture(scope="session")
def dsn_historico() -> Iterator[str]:
    dsn = os.environ.get(VARIABLE_TEST, "").strip()
    if dsn:
        if dsn == os.environ.get("DATABASE_URL", "").strip():
            pytest.fail(f"{VARIABLE_TEST} apunta a la misma base que DATABASE_URL")
        yield dsn
        return
    if shutil.which("docker") is None or subprocess.run(
            ["docker", "info"], capture_output=True, check=False).returncode != 0:
        pytest.skip(f"Sin {VARIABLE_TEST} ni Docker: se saltan los casos de Postgres")
    nombre = f"nextbrick-historico-pg-{uuid.uuid4().hex[:8]}"
    arranque = subprocess.run(
        ["docker", "run", "--rm", "-d", "--name", nombre, "-p", f"{PUERTO}:5432",
         "-e", "POSTGRES_PASSWORD=test", "postgres:16"],
        capture_output=True, text=True, check=False)
    if arranque.returncode != 0:
        pytest.skip(f"No se pudo levantar Postgres en Docker: {arranque.stderr.strip()[:200]}")
    try:
        limite = time.monotonic() + 30
        while time.monotonic() < limite:
            try:
                with psycopg.connect(DSN_DOCKER, connect_timeout=2):
                    break
            except psycopg.Error:
                time.sleep(0.5)
        else:
            pytest.skip("Postgres en Docker no respondió a tiempo")
        yield DSN_DOCKER
    finally:
        subprocess.run(["docker", "stop", nombre], capture_output=True, check=False)


@pytest.fixture(params=["memoria", "postgres"])
def nuevo_almacen(request: pytest.FixtureRequest) -> Callable[[], AlmacenHistorico]:
    """Cada llamada da otra instancia sobre el mismo almacenamiento limpio."""
    if request.param == "memoria":
        compartido = AlmacenHistoricoMemoria()
        return lambda: compartido
    dsn = request.getfixturevalue("dsn_historico")
    with psycopg.connect(dsn, autocommit=True) as conexion:
        for tabla in TABLAS:
            conexion.execute(f"DROP TABLE IF EXISTS {tabla}")  # nombres fijos, no input
    return lambda: AlmacenHistoricoPostgres(dsn)


def test_parte_vacio(nuevo_almacen: Callable[[], AlmacenHistorico]) -> None:
    almacen = nuevo_almacen()
    assert (almacen.version(), almacen.precios(), almacen.proveedores()) == (0, (), ())
    assert almacen.modos() == Modos()


def test_sumar_no_duplica_y_persiste_entre_instancias(
        nuevo_almacen: Callable[[], AlmacenHistorico]) -> None:
    assert nuevo_almacen().guardar_precios([_precio(), _precio(precio=0.6)], "sumar") == 2
    assert nuevo_almacen().guardar_precios([_precio()], "sumar") == 0
    otra = nuevo_almacen()
    assert sorted(p.precio_uf for p in otra.precios()) == [0.59, 0.6]
    assert otra.precios()[0].uf_aproximada is True
    assert otra.version() == 2


def test_reemplazar_deja_solo_lo_nuevo_y_fija_el_modo(
        nuevo_almacen: Callable[[], AlmacenHistorico]) -> None:
    nuevo_almacen().guardar_precios([_precio(), _precio(precio=0.6)], "sumar")
    nuevo_almacen().guardar_precios([_precio("NB-ENC-CEN-000", 0.35)], "reemplazar")
    otra = nuevo_almacen()
    assert [p.codigo for p in otra.precios()] == ["NB-ENC-CEN-000"]
    assert otra.modos().precios == "reemplazar"


def test_proveedores_y_borrar(nuevo_almacen: Callable[[], AlmacenHistorico]) -> None:
    nuevo_almacen().guardar_proveedores([_proveedor()], "sumar")
    nuevo_almacen().guardar_proveedores([_proveedor(ppc=70.0)], "sumar")
    otra = nuevo_almacen()
    assert [(p.rut, p.ppc, len(p.contratos)) for p in otra.proveedores()] == [
        ("77.707.707-7", 70.0, 1)]
    otra.guardar_precios([_precio()], "reemplazar")

    assert nuevo_almacen().borrar() == (1, 1)
    final = nuevo_almacen()
    assert (final.precios(), final.proveedores(), final.modos()) == ((), (), Modos())


def test_sin_dsn_usa_memoria(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert isinstance(crear_almacen_historico(), AlmacenHistoricoMemoria)


def test_postgres_caido_usa_memoria() -> None:
    assert isinstance(crear_almacen_historico("postgresql://nadie:x@127.0.0.1:1/db"),
                      AlmacenHistoricoMemoria)


def test_uf_historica_persiste_en_postgres_y_no_pisa_lo_guardado(dsn_historico: str) -> None:
    from datetime import date

    from nextbrick_estudio.uf_historica_pg import AlmacenUFPostgres

    with psycopg.connect(dsn_historico, autocommit=True) as conexion:
        conexion.execute("DROP TABLE IF EXISTS estudio_uf_historica")
    AlmacenUFPostgres(dsn_historico).guardar({date(2024, 6, 3): 37500.5})
    otra = AlmacenUFPostgres(dsn_historico)
    otra.guardar({date(2024, 6, 3): 1.0, date(2024, 6, 4): 37510.0})
    assert otra.leer(date(2024, 6, 3)) == 37500.5
    assert otra.leer(date(2024, 6, 4)) == 37510.0
    assert otra.leer(date(2024, 6, 5)) is None
