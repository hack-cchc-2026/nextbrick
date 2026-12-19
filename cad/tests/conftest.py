"""Fixtures comunes: datos de prueba (tests/fixtures/data) y datos reales (cad/data, si están)."""

import os

import pytest
from apoyo import FIXTURES, REALES

# Los tests no dependen del módulo del estudio (pasos 01–06) ni de la red: el traspaso sale de los archivos.
# Los tests de tests/test_handoff_estudio.py prenden esas fuentes a mano.
os.environ["NEXTBRICK_CAD_HANDOFF_ESTUDIO"] = "0"
os.environ.pop("NEXTBRICK_CAD_HANDOFF_URL", None)

from nextbrick_cad.datos import Datos


@pytest.fixture(scope="session")
def datos() -> Datos:
    return Datos(FIXTURES)


@pytest.fixture(scope="session")
def reales() -> Datos:
    if not (REALES / "normativa" / "oguc.json").exists():
        pytest.skip("sin datos reales en cad/data")
    return Datos(REALES)
