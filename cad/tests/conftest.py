"""Fixtures comunes: datos de prueba (tests/fixtures/data) y datos reales (cad/data, si están)."""

import pytest
from apoyo import FIXTURES, REALES

from nextbrick_cad.datos import Datos


@pytest.fixture(scope="session")
def datos() -> Datos:
    return Datos(FIXTURES)


@pytest.fixture(scope="session")
def reales() -> Datos:
    if not (REALES / "normativa" / "oguc.json").exists():
        pytest.skip("sin datos reales en cad/data")
    return Datos(REALES)
