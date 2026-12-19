"""El mismo contrato de `AlmacenCatalogo` en memoria y en Postgres.

Postgres sale de `NEXTBRICK_TEST_DATABASE_URL` o de un contenedor Docker desechable
(puerto 55437). Sin ninguno, esos casos se saltan. Nunca se usa `DATABASE_URL`.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import time
import uuid
from collections.abc import Callable, Iterator

import pytest

from nextbrick_estudio.catalogo_almacen import (
    AlmacenCatalogo, AlmacenCatalogoMemoria, PartidaAdministrada, crear_almacen_catalogo,
)

psycopg = pytest.importorskip("psycopg")

from nextbrick_estudio.catalogo_pg import AlmacenCatalogoPostgres  # noqa: E402

VARIABLE_TEST = "NEXTBRICK_TEST_DATABASE_URL"
PUERTO = 55437
DSN_DOCKER = f"postgresql://postgres:test@localhost:{PUERTO}/postgres"


def _partida(codigo: str = "NB-TER-POR-060", nombre: str = "Porcelanato 60x60") -> PartidaAdministrada:
    return PartidaAdministrada(codigo=codigo, nombre=nombre, unidad="m2",
                               especialidad="terminaciones", autor="NdV",
                               actualizado_en="2026-12-19T10:00:00+00:00")


@pytest.fixture(scope="session")
def dsn_catalogo() -> Iterator[str]:
    dsn = os.environ.get(VARIABLE_TEST, "").strip()
    if dsn:
        if dsn == os.environ.get("DATABASE_URL", "").strip():
            pytest.fail(f"{VARIABLE_TEST} apunta a la misma base que DATABASE_URL")
        yield dsn
        return
    if shutil.which("docker") is None or subprocess.run(
            ["docker", "info"], capture_output=True, check=False).returncode != 0:
        pytest.skip(f"Sin {VARIABLE_TEST} ni Docker: se saltan los casos de Postgres")
    nombre = f"nextbrick-catalogo-pg-{uuid.uuid4().hex[:8]}"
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
def nuevo_almacen(request: pytest.FixtureRequest) -> Callable[[], AlmacenCatalogo]:
    """Cada llamada da otra instancia sobre el mismo almacenamiento limpio."""
    if request.param == "memoria":
        compartido = AlmacenCatalogoMemoria()
        return lambda: compartido
    dsn = request.getfixturevalue("dsn_catalogo")
    with psycopg.connect(dsn, autocommit=True) as conexion:
        conexion.execute("DROP TABLE IF EXISTS estudio_catalogo_partidas")
    return lambda: AlmacenCatalogoPostgres(dsn)


def test_guarda_reemplaza_y_persiste_entre_instancias(
        nuevo_almacen: Callable[[], AlmacenCatalogo]) -> None:
    assert nuevo_almacen().partidas() == ()
    nuevo_almacen().guardar([_partida(), _partida("NB-EST-HOR-025", "Hormigón H25")])
    nuevo_almacen().guardar([_partida(nombre="Porcelanato 60x60 piso")])
    partidas = nuevo_almacen().partidas()
    assert [p.codigo for p in partidas] == ["NB-TER-POR-060", "NB-EST-HOR-025"]
    assert partidas[0].nombre == "Porcelanato 60x60 piso" and partidas[0].autor == "NdV"


def test_borrar(nuevo_almacen: Callable[[], AlmacenCatalogo]) -> None:
    nuevo_almacen().guardar([_partida()])
    assert nuevo_almacen().borrar("NB-TER-POR-060") is True
    assert nuevo_almacen().borrar("NB-TER-POR-060") is False
    assert nuevo_almacen().partidas() == ()


def test_sin_dsn_o_sin_base_usa_memoria() -> None:
    assert crear_almacen_catalogo("").persistencia == "memoria"
    caida = crear_almacen_catalogo("postgresql://nadie:x@127.0.0.1:1/nada")
    assert caida.persistencia == "memoria"
