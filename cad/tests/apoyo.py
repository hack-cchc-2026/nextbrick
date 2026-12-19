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


# --------------------------------------------------------------------------- estudio (pasos 01–06) de mentira

PRODUCCION = Path(__file__).parent / "fixtures" / "estudio" / "produccion"
MIRADOR, MAULE = "mirador-sanitarias", "alto-maule-electricas"


def leer_produccion(nombre: str):
    """Una respuesta real del estudio, capturada de producción el 19-12-2026 (GET de solo lectura)."""
    import json

    return json.loads((PRODUCCION / nombre).read_text(encoding="utf-8"))


class NoEncontradoFalso(LookupError):
    """Como `nextbrick_estudio.servicio.NoEncontrado`."""


class EstudioFalso:
    """Lo que Cady usa del `Servicio` del estudio, con las respuestas reales de producción.

    `contexto_cad` lanza `NoEncontradoFalso` para una licitación desconocida y `KeyError(preset)` para un
    preset desconocido, como el de verdad. `llamadas` registra cada (licitación, preset) pedido."""

    PRESETS = ("equilibrado", "precio", "cumplimiento")

    def __init__(self, contextos: dict | None = None, detalles: dict | None = None, listado: list | None = None):
        import copy

        precio = leer_produccion(f"contexto-cad-{MAULE}-precio.json")
        mirador = leer_produccion(f"contexto-cad-{MIRADOR}-equilibrado.json")
        self.contextos = contextos if contextos is not None else {
            (MIRADOR, "equilibrado"): mirador,
            (MAULE, "equilibrado"): leer_produccion(f"contexto-cad-{MAULE}-equilibrado.json"),
            (MAULE, "precio"): precio,
            # los pesos dependen solo del preset (en el estudio, iguales para todas las licitaciones)
            (MIRADOR, "precio"): {**copy.deepcopy(mirador), "pesos_mandante": dict(precio["pesos_mandante"])},
        }
        self.detalles = detalles if detalles is not None else {
            MIRADOR: leer_produccion(f"licitacion-{MIRADOR}.json"), MAULE: leer_produccion(f"licitacion-{MAULE}.json")}
        self.listado = listado if listado is not None else leer_produccion("licitaciones.json")
        self.llamadas: list[tuple[str, str]] = []

    def presets(self):
        return list(self.PRESETS)

    def contexto_cad(self, licitacion: str, preset: str):
        import copy

        self.llamadas.append((licitacion, preset))
        if preset not in self.PRESETS:
            raise KeyError(preset)
        if licitacion not in self.detalles:
            raise NoEncontradoFalso(f"No existe la licitación {licitacion}")
        return copy.deepcopy(self.contextos[(licitacion, preset)])

    def licitacion(self, licitacion: str):
        import copy

        if licitacion not in self.detalles:
            raise NoEncontradoFalso(f"No existe la licitación {licitacion}")
        return copy.deepcopy(self.detalles[licitacion])

    def licitaciones(self):
        import copy

        return copy.deepcopy(self.listado)


def instalar_estudio(monkeypatch, servicio) -> None:
    """Pone `servicio` como el estudio «en este mismo proceso» (`nextbrick_estudio.api.servicio_por_defecto`)."""
    import importlib.machinery
    import sys
    import types

    paquete = types.ModuleType("nextbrick_estudio")
    paquete.__path__ = []
    paquete.__spec__ = importlib.machinery.ModuleSpec("nextbrick_estudio", loader=None, is_package=True)
    api = types.ModuleType("nextbrick_estudio.api")
    api.servicio_por_defecto = lambda: servicio
    config = types.ModuleType("nextbrick_estudio.config")
    config.LICITACION_DEMO = Path("/demo") / MIRADOR
    monkeypatch.setitem(sys.modules, "nextbrick_estudio", paquete)
    monkeypatch.setitem(sys.modules, "nextbrick_estudio.api", api)
    monkeypatch.setitem(sys.modules, "nextbrick_estudio.config", config)
    monkeypatch.setenv("NEXTBRICK_CAD_HANDOFF_ESTUDIO", "1")
    monkeypatch.delenv("NEXTBRICK_CAD_HANDOFF_URL", raising=False)
