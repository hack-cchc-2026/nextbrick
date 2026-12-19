"""Proyectos con juego de planos y presupuesto (`cad/data/proyectos/<id>/`): la ficha y el presupuesto de
`proyecto.json` y los DXF de `planos/`. Los escribe `scripts/importar_proyecto.py`.

Hoy son los dos proyectos del paquete «Documentación tipo» de la Hack 2026 CChC, que es FICTICIO.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cached_property, lru_cache
from pathlib import Path
from typing import Any

from .datos import directorio_datos
from .planos import Planos, leer_planos


@dataclass(frozen=True)
class Proyecto:
    id: str
    carpeta: Path
    datos: dict[str, Any]

    @property
    def nombre(self) -> str:
        return self.datos["nombre"]

    @property
    def parametros(self) -> dict[str, dict[str, Any]]:
        return self.datos.get("parametros", {})

    @property
    def partidas(self) -> list[dict[str, Any]]:
        return self.datos.get("partidas", [])

    @property
    def totales(self) -> dict[str, float]:
        return self.datos.get("totales", {})

    @cached_property
    def planos(self) -> Planos:
        return leer_planos(self.carpeta / "planos")

    def ficha(self) -> dict[str, Any]:
        d = self.datos
        return {"id": self.id, "nombre": d["nombre"], "comuna": d.get("comuna"), "region": d.get("region"),
                "tipologia": d.get("tipologia"), "estructura": d.get("estructura"), "ficticio": bool(d.get("ficticio")),
                "fuente": (d.get("fuente") or {}).get("titulo"), "planos": d.get("planos", []),
                "total_con_iva_uf": d.get("totales", {}).get("TOTAL PRESUPUESTO (IVA incluido)"),
                "superficie_m2": d.get("totales", {}).get("Superficie construida total (m2)")}


def _raiz(raiz: str | Path | None = None) -> Path:
    return directorio_datos(raiz) / "proyectos"


def listar_proyectos(raiz: str | Path | None = None) -> list[str]:
    r = _raiz(raiz)
    return sorted(p.parent.name for p in r.glob("*/proyecto.json")) if r.is_dir() else []


@lru_cache(maxsize=8)
def _cargar(ruta: str) -> Proyecto:
    carpeta = Path(ruta)
    datos = json.loads((carpeta / "proyecto.json").read_text(encoding="utf-8"))
    return Proyecto(id=carpeta.name, carpeta=carpeta, datos=datos)


def cargar_proyecto(proyecto_id: str, raiz: str | Path | None = None) -> Proyecto:
    ids = listar_proyectos(raiz)
    if proyecto_id not in ids:
        raise KeyError(f"No existe el proyecto «{proyecto_id}». Los que hay: {', '.join(ids) or 'ninguno'}.")
    return _cargar(str(_raiz(raiz) / proyecto_id))
