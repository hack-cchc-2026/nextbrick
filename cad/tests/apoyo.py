"""Constantes y ayudas compartidas por los tests."""

from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures" / "data"
REALES = Path(__file__).resolve().parents[1] / "data"
VIT_REAL = "baumax-pequeno-condominio-3p"


def rect(w: float, h: float) -> list[tuple[float, float]]:
    return [(0.0, 0.0), (w, 0.0), (w, h), (0.0, h)]
