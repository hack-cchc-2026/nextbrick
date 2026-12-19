"""El mismo contrato del almacén del ciclo de licitación contra memoria y Postgres.

Postgres sale de `NEXTBRICK_TEST_DATABASE_URL` (nunca de `DATABASE_URL`); sin ella, se salta.
"""

from __future__ import annotations

import os

import pytest

from nextbrick_estudio.invitados_almacen import (
    AlmacenCiclo, AlmacenCicloMemoria, AlmacenCicloPostgres, almacen_de,
)
from nextbrick_estudio.repositorio import RepositorioMemoria

VARIABLE_TEST = "NEXTBRICK_TEST_DATABASE_URL"


def _limpio_pg(dsn: str) -> AlmacenCicloPostgres:
    psycopg = pytest.importorskip("psycopg")
    with psycopg.connect(dsn, autocommit=True) as c:
        for tabla in ("estudio_invitados", "estudio_licitacion_ciclo"):
            c.execute(f"DROP TABLE IF EXISTS {tabla}")  # nombres fijos
    return AlmacenCicloPostgres(dsn)


@pytest.fixture(params=["memoria", "postgres"])
def almacen(request: pytest.FixtureRequest) -> AlmacenCiclo:
    if request.param == "memoria":
        return AlmacenCicloMemoria()
    dsn = os.environ.get(VARIABLE_TEST, "").strip()
    if not dsn:
        pytest.skip(f"Sin {VARIABLE_TEST}: se salta Postgres")
    if dsn == os.environ.get("DATABASE_URL", "").strip():
        pytest.fail("No se prueba contra producción")
    return _limpio_pg(dsn)


def test_sembrar_una_sola_vez_y_borrar(almacen: AlmacenCiclo) -> None:
    assert almacen.sembrar("a", {"estado": "abierta"}, [("x", {"id": "x", "nombre": "X"}),
                                                        ("y", {"id": "y", "nombre": "Y"})])
    assert not almacen.sembrar("a", {"estado": "cerrada"}, [("z", {"id": "z"})])
    assert almacen.ciclo("a") == {"estado": "abierta"}
    assert [i["id"] for i in almacen.invitados("a")] == ["x", "y"]
    almacen.borrar("a")
    assert almacen.ciclo("a") is None and almacen.invitados("a") == ()


def test_guardar_reemplaza_conservando_el_orden(almacen: AlmacenCiclo) -> None:
    almacen.guardar_invitado("a", "x", {"id": "x", "n": 1})
    almacen.guardar_invitado("a", "y", {"id": "y", "n": 1})
    almacen.guardar_invitado("a", "x", {"id": "x", "n": 2})
    almacen.guardar_invitado("b", "z", {"id": "z"})
    assert [dict(i) for i in almacen.invitados("a")] == [{"id": "x", "n": 2},
                                                          {"id": "y", "n": 1}]
    assert set(almacen.conteo_invitados()) == {"a", "b"}
    assert almacen.borrar_invitado("a", "x") and not almacen.borrar_invitado("a", "x")
    almacen.guardar_ciclo("a", {"estado": "cerrada"})
    almacen.guardar_ciclo("a", {"estado": "abierta", "fecha_cierre": None})
    assert dict(almacen.ciclos()["a"]) == {"estado": "abierta", "fecha_cierre": None}


def test_un_almacen_por_repositorio() -> None:
    r1, r2 = RepositorioMemoria(), RepositorioMemoria()
    assert almacen_de(r1) is almacen_de(r1) and almacen_de(r1) is not almacen_de(r2)
