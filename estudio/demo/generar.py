"""Genera el set de demo (sintético y reproducible): `uv run python estudio/demo/generar.py`.

Escribe la licitación «Mirador del Puerto · Sanitarias» en `estudio/demo/mirador-sanitarias/`
(itemizado + 5 cotizaciones en 4 formatos) y la memoria de la empresa en `estudio/datos/`
(catálogo, sinónimos, precios históricos en UF y fichas de proveedores). Todo va marcado ficticio.
"""

from __future__ import annotations

import csv
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from formatos import ESCRITORES, Linea, escribir_itemizado  # noqa: E402
from partidas import (  # noqa: E402
    ACERO_100_FACTORES, CANTIDADES, GLOBALES, OBRAS_HISTORIA, OFERENTES, PARTIDAS, PRECIOS, UNIDADES,
)
from proveedores_demo import PROVEEDORES  # noqa: E402

DEMO = Path(__file__).resolve().parent
CARPETA = DEMO / "mirador-sanitarias"
DATOS = DEMO.parent / "datos"
SEMILLA = 2026
UF_RESPALDO = json.loads((DATOS / "config.json").read_text(encoding="utf-8"))["uf"]["respaldo"]["valor_clp"]
NOTA_FICTICIO = "Datos sintéticos para la demo del Hack CChC 2026; no son de ninguna empresa real."


def _cantidad(rng: random.Random, codigo: str, clave: str, base: float) -> float:
    fija = CANTIDADES.get(codigo, {}).get(clave)
    return float(fija) if fija is not None else float(round(base * (1 + rng.uniform(-0.035, 0.035))))


def _precio(rng: random.Random, codigo: str, clave: str, base: float, factor: float) -> float:
    fijo = PRECIOS.get((codigo, clave))
    return float(fijo) if fijo is not None else float(round(base * factor * (1 + rng.uniform(-0.02, 0.02))))


def lineas_de(oferente: dict, rng: random.Random) -> list[Linea]:
    clave, i = oferente["clave"], [o["clave"] for o in OFERENTES].index(oferente["clave"])
    lineas = []
    for codigo, _, unidad, cantidad, pu, _, textos in PARTIDAS:
        q, p = _cantidad(rng, codigo, clave, cantidad), _precio(rng, codigo, clave, pu, oferente["factor"])
        if textos[i] is None:  # Redes del Pacífico no cotiza el retiro de residuos
            continue
        if (codigo, clave) in GLOBALES:
            lineas.append(Linea(textos[i], UNIDADES[clave]["gl"], 1.0, p, p))
        else:
            lineas.append(Linea(textos[i], UNIDADES[clave][unidad], q, p, round(q * p)))
    return lineas


def escribir_cotizaciones(rng: random.Random) -> None:
    (CARPETA / "cotizaciones").mkdir(parents=True, exist_ok=True)
    for o in OFERENTES:
        ESCRITORES[o["clave"]](CARPETA / "cotizaciones" / o["archivo"], o, lineas_de(o, rng))


def escribir_licitacion() -> None:
    datos = {
        "ficticio": True, "nota_ficticio": NOTA_FICTICIO,
        "licitacion": {"id": "mirador-sanitarias", "nombre": "Sanitarias",
                       "obra": "Mirador del Puerto", "region": "05", "comuna": "Valparaíso",
                       "ficticio": True},
        "itemizado": "itemizado-estudio.xlsx",
        "cotizaciones": [{k: o[k] for k in ("oferente", "corto", "rut", "archivo", "recibido_en")}
                         for o in OFERENTES],
    }
    _json(CARPETA / "licitacion.json", datos)


def escribir_catalogo_y_sinonimos() -> None:
    catalogo = [{"codigo": c, "nombre": n, "unidad": u, "pilar": p}
                for c, n, u, _, _, p, _ in PARTIDAS]
    _json(DATOS / "catalogo.json", {"formato": "NB-SISTEMA-MATERIAL-DIMENSION", "codigos": catalogo})
    sinonimos = {n: c for c, n, *_ in PARTIDAS}
    sinonimos.update({t: c for c, *_, textos in PARTIDAS for t in textos if t})
    _json(DATOS / "sinonimos.json", {"nota": "Semilla del diccionario (paso 09 lo hace crecer).",
                                     "sinonimos": dict(sorted(sinonimos.items()))})


def _registros(rng: random.Random, codigo: str, unidad: str, base: float) -> list[dict]:
    factores = ACERO_100_FACTORES if codigo == "NB-RSE-ACE-100" else tuple(
        rng.uniform(0.94, 1.06) for _ in OBRAS_HISTORIA)
    valores = tuple(round(base / UF_RESPALDO * f, 4) for f in factores)
    filas = [{"codigo": codigo, "region": "05", "fecha": f"202{4 + j % 3}-0{3 + j}-15",
              "precio_uf": v, "unidad": unidad, "obra": OBRAS_HISTORIA[j],
              "fuente": "Contrato de subcontrato cerrado", "ficticio": "true"}
             for j, v in enumerate(valores)]
    filas.append({"codigo": codigo, "region": "13", "fecha": "2025-08-20",
                  "precio_uf": round(base / UF_RESPALDO * 1.12, 4), "unidad": unidad,
                  "obra": "Edificio Ñuñoa Centro", "fuente": "Contrato de subcontrato cerrado",
                  "ficticio": "true"})
    return filas


def escribir_historicos(rng: random.Random) -> None:
    filas = [f for c, _, u, _, pu, _, _ in PARTIDAS for f in _registros(rng, c, u, pu)]
    with (DATOS / "precios_historicos.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)


def _json(ruta: Path, datos: object) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    rng = random.Random(SEMILLA)
    escribir_licitacion()
    escribir_itemizado(CARPETA / "itemizado-estudio.xlsx", PARTIDAS)
    escribir_cotizaciones(rng)
    escribir_catalogo_y_sinonimos()
    escribir_historicos(random.Random(SEMILLA + 1))
    _json(DATOS / "proveedores.json", {"ficticio": True, "nota_ficticio": NOTA_FICTICIO,
                                       "proveedores": PROVEEDORES})
    print(f"Demo escrita en {CARPETA} y {DATOS}")


if __name__ == "__main__":
    main()
