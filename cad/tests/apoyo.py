"""Constantes y ayudas compartidas por los tests."""

from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures" / "data"
REALES = Path(__file__).resolve().parents[1] / "data"
VIT_REAL = "baumax-pequeno-condominio-3p"


def rect(w: float, h: float) -> list[tuple[float, float]]:
    return [(0.0, 0.0), (w, 0.0), (w, h), (0.0, h)]


def cajas_texto(svg: str, grupo: str = "planta"):
    """Cajas (shapely, en px) de cada <text> dentro de <g id=grupo>, reconstruidas con `estilo.caja_texto`."""
    import re
    import xml.etree.ElementTree as ET

    from nextbrick_cad.estilo import MONO, caja_texto

    ns = "{http://www.w3.org/2000/svg}"
    g = ET.fromstring(svg).find(f".//{ns}g[@id='{grupo}']")
    assert g is not None, grupo
    out = []
    for tx in g.iter(f"{ns}text"):
        s = "".join(tx.itertext())
        m = re.match(r"rotate\(([-\d.]+)", tx.get("transform") or "")
        fam = {"familia": MONO} if "JetBrains" in (tx.get("font-family") or "") else {}
        caja = caja_texto(float(tx.get("x")), float(tx.get("y")), s, float(tx.get("font-size")),
                          tx.get("text-anchor", "start"), tx.get("font-weight", "normal"), float(m.group(1)) if m else 0.0,
                          margen=0, **fam)
        out.append((s, caja))
    return out


def choques_texto(svg: str, grupo: str = "planta") -> list[tuple[str, str]]:
    from itertools import combinations

    return [(a, b) for (a, ca), (b, cb) in combinations(cajas_texto(svg, grupo), 2) if ca.intersection(cb).area > 0.5]
