#!/usr/bin/env python3
"""Descarga el entorno de cada proyecto (cad/data/proyectos/<id>/) desde OpenStreetMap y lo guarda en metros
del terreno, en `contexto.json`, para dibujar el edificio con sus calles y sus vecinos.

    cd cad
    uv run python scripts/descargar_contexto_proyecto.py              # todos los proyectos
    uv run python scripts/descargar_contexto_proyecto.py --sin-red    # solo lo que ya está en la caché

Los proyectos del paquete de la Hack son FICTICIOS: su dirección no existe. Por eso la ubicación es
**ilustrativa**: se toma un punto de referencia dentro de la comuna del proyecto (abajo, `REFERENCIA`) y se busca
cerca un lugar real donde el terreno quede con su frente sobre una calle, sin cruzar otras y con la menor
superficie de edificios encima. El entorno es real; el predio no. El archivo lo dice y el dibujo también.

El terreno es un rectángulo con la superficie y el perímetro del presupuesto (`a_terreno`, `p_terreno`): el
paquete no trae plano del terreno. Reutiliza la descarga, la caché y la búsqueda de `descargar_contexto.py`.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import sys
from pathlib import Path

from shapely.geometry import Point

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(AQUI.parent / "src"))

import descargar_contexto as D  # noqa: E402
from nextbrick_cad.modelo3d import terreno_de  # noqa: E402
from nextbrick_cad.proyectos import cargar_proyecto, listar_proyectos  # noqa: E402

# Punto de referencia en la comuna de cada proyecto (lon, lat). No es la dirección del proyecto, que es ficticia.
REFERENCIA = {
    "mirador-los-aromos": (-70.5985, -33.4565, "sector central de Ñuñoa"),
    "parque-los-boldos": (-73.1065, -36.8395, "sector central de San Pedro de la Paz"),
}
RADIO_BUSQUEDA = 260.0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--proyecto")
    ap.add_argument("--sin-red", action="store_true")
    ap.add_argument("--forzar", action="store_true")
    a = ap.parse_args(argv)
    hoy = dt.date.today().isoformat()
    for pid in ([a.proyecto] if a.proyecto else listar_proyectos()):
        if pid not in REFERENCIA:
            print(f"{pid}: sin punto de referencia; no se descarga")
            continue
        proyecto = cargar_proyecto(pid)
        t = terreno_de(proyecto)
        if t is None:
            print(f"{pid}: el presupuesto no trae superficie y perímetro del terreno")
            continue
        lon, lat, donde = REFERENCIA[pid]
        pr = D.Proyeccion(lon, lat)
        osm = D.pedir_overpass(D._consulta(lon, lat, RADIO_BUSQUEDA, None), f"proyecto-{pid}", sin_red=a.sin_red, forzar=a.forzar)
        el = D.elementos(osm, pr)
        lote = {"id": pid, "poligono": [[0, 0], [t["ancho"], 0], [t["ancho"], t["fondo"]], [0, t["fondo"]]], "ancho_calle_m": 10.0}
        zona = Point(0, 0).buffer(RADIO_BUSQUEDA - D.RADIO_M - max(t["ancho"], t["fondo"]))
        u = None
        for frentes in (D.CALLES_FRENTE, D.CALLES_FRENTE | {"service"}):
            u = D._buscar_ubicacion(lote, el, zona, 1.0, frentes)
            if u:
                break
        if u is None:
            print(f"{pid}: no encontré un lugar para el terreno cerca del punto de referencia")
            continue
        glon, glat = pr.a_geo(u["x0"], u["y0"])
        meta = {
            "ubicacion_ilustrativa": True,
            "origen": {"lon": round(glon, 7), "lat": round(glat, 7), "rotacion_grados": round(u["rotacion_grados"], 3)},
            "descargado": hoy,
            "calle_frente": u["calle"],
            "terreno": {"ancho_m": t["ancho"], "fondo_m": t["fondo"]},
            "notas": [f"Ubicación ilustrativa en el {donde}: el proyecto es ficticio y su dirección no existe. "
                      "El entorno es real; el predio no es un predio real."],
        }
        ctx = D.armar_contexto(lote, el, u["x0"], u["y0"], u["rotacion_grados"], meta)
        ctx["proyecto"] = ctx.pop("lote")
        ctx["coordenadas"] = "metros del terreno: (0,0) en la esquina del frente, x a lo largo de la calle, y hacia el fondo"
        ruta = proyecto.carpeta / "contexto.json"
        ruta.write_text(json.dumps(D._redondear(ctx), ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        tipos = [f["properties"]["tipo"] for f in ctx["features"]]
        print(f"{pid}: frente a «{u['calle']}», {u['sobre_edificios_m2']} m² de edificios bajo el terreno · "
              f"{tipos.count('calle')} calles, {tipos.count('edificio')} edificios, {tipos.count('verde')} áreas verdes → {ruta.name} "
              f"({ruta.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
