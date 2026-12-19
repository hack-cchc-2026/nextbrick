"""Genera el set de demo (sintético y reproducible): `uv run python estudio/demo/generar.py`.

Escribe dos licitaciones, cada una en su carpeta (itemizado + cotizaciones en varios formatos):
- «Mirador del Puerto · Sanitarias» (región 05, 5 oferentes) en `estudio/demo/mirador-sanitarias/`.
- «Alto Maule · Eléctricas» (región 07, 4 oferentes) en `estudio/demo/alto-maule-electricas/`.
Y la memoria de la empresa en `estudio/datos/` (catálogo, sinónimos, precios históricos en UF y
fichas de proveedores), común a las dos. Todo va marcado ficticio.
"""

from __future__ import annotations

import csv
import json
import random
import sys
import unicodedata
from pathlib import Path
from types import ModuleType

sys.path.insert(0, str(Path(__file__).resolve().parent))

import partidas as sanitarias  # noqa: E402
import partidas_electricas as electricas  # noqa: E402
from formatos import ESPECIALIDAD as ESPECIALIDAD_SANITARIAS  # noqa: E402
from formatos import Linea, escribir_itemizado, escritor_de  # noqa: E402
from proveedores_demo import PROVEEDORES  # noqa: E402

DEMO = Path(__file__).resolve().parent
DATOS = DEMO.parent / "datos"
SEMILLA = 2026
UF_RESPALDO = json.loads((DATOS / "config.json").read_text(encoding="utf-8"))["uf"]["respaldo"]["valor_clp"]
NOTA_FICTICIO = "Datos sintéticos para la demo del Hack CChC 2026; no son de ninguna empresa real."
MIRADOR = {"id": "mirador-sanitarias", "nombre": "Sanitarias", "obra": "Mirador del Puerto",
           "region": "05", "comuna": "Valparaíso", "ficticio": True,
           "plazo_dias": 120, "adjudicacion_probable": "2027-01-08"}
# (datos de la licitación, tabla, semilla de las cotizaciones). El orden importa: la memoria de
# la empresa se escribe en este orden y cada licitación usa su propia semilla.
LICITACIONES: tuple[tuple[dict, ModuleType, int], ...] = (
    (MIRADOR, sanitarias, SEMILLA),
    (electricas.LICITACION, electricas, SEMILLA + 10),
)


def _cantidad(rng: random.Random, tabla: ModuleType, codigo: str, clave: str, base: float) -> float:
    fija = tabla.CANTIDADES.get(codigo, {}).get(clave)
    return float(fija) if fija is not None else float(round(base * (1 + rng.uniform(-0.035, 0.035))))


def _precio(rng: random.Random, tabla: ModuleType, codigo: str, clave: str, base: float,
            factor: float) -> float:
    fijo = tabla.PRECIOS.get((codigo, clave))
    return float(fijo) if fijo is not None else float(round(base * factor * (1 + rng.uniform(-0.02, 0.02))))


def lineas_de(tabla: ModuleType, oferente: dict, rng: random.Random) -> list[Linea]:
    clave = oferente["clave"]
    i = [o["clave"] for o in tabla.OFERENTES].index(clave)
    unidades = tabla.UNIDADES[clave]
    lineas = []
    for codigo, _, unidad, cantidad, pu, _, textos in tabla.PARTIDAS:
        q = _cantidad(rng, tabla, codigo, clave, cantidad)
        p = _precio(rng, tabla, codigo, clave, pu, oferente["factor"])
        if textos[i] is None:  # el oferente no cotiza la partida (omisión)
            continue
        texto = tabla.TEXTOS_COTIZACION.get((codigo, clave), textos[i])
        if (codigo, clave) in tabla.GLOBALES:
            lineas.append(Linea(texto, unidades["gl"], 1.0, p, p))
        else:
            lineas.append(Linea(texto, unidades[unidad], q, p, round(q * p)))
    return lineas


def escribir_licitacion(lic: dict, tabla: ModuleType, semilla: int) -> Path:
    carpeta = DEMO / lic["id"]
    rng = random.Random(semilla)
    for o in tabla.OFERENTES:
        escritor_de(o)(carpeta / "cotizaciones" / o["archivo"], {**o, "uf_clp": UF_RESPALDO},
                       lineas_de(tabla, o, rng))
    extra = ({} if tabla is sanitarias else
             {"obra": lic["obra"], "especialidad": tabla.ESPECIALIDAD, "sin_codigo": tabla.SIN_CODIGO})
    escribir_itemizado(carpeta / "itemizado-estudio.xlsx", tabla.PARTIDAS, **extra)
    _json(carpeta / "licitacion.json", {
        "ficticio": True, "nota_ficticio": NOTA_FICTICIO,
        "licitacion": {**lic, "especialidad": getattr(tabla, "ESPECIALIDAD", ESPECIALIDAD_SANITARIAS)},
        "itemizado": "itemizado-estudio.xlsx",
        "cotizaciones": [{k: o[k] for k in ("oferente", "corto", "rut", "archivo", "recibido_en")}
                         for o in tabla.OFERENTES],
    })
    return carpeta


def _todas_las_partidas() -> list[tuple]:
    """Las partidas de todas las licitaciones, sin repetir código (manda la primera)."""
    vistas: dict[str, tuple] = {}
    for _, tabla, _ in LICITACIONES:
        for p in tabla.PARTIDAS:
            vistas.setdefault(p[0], p)
    return list(vistas.values())


def _slug(texto: str) -> str:
    """«Eléctricas» → «electricas» (igual que `nextbrick_estudio.catalogo.slug_especialidad`)."""
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return "-".join(sin_tildes.lower().split())


def _especialidades() -> dict[str, str]:
    """Especialidad de cada código: la de su licitación, o «general» si la usan varias."""
    usos: dict[str, set[str]] = {}
    for lic, tabla, _ in LICITACIONES:
        especialidad = _slug(lic["nombre"])
        for p in tabla.PARTIDAS:
            usos = {**usos, p[0]: usos.get(p[0], set()) | {especialidad}}
    return {c: next(iter(e)) if len(e) == 1 else "general" for c, e in usos.items()}


def escribir_catalogo_y_sinonimos() -> None:
    especialidades = _especialidades()
    catalogo = [{"codigo": c, "nombre": n, "unidad": u, "pilar": p,
                 "especialidad": especialidades[c]}
                for c, n, u, _, _, p, _ in _todas_las_partidas()]
    _json(DATOS / "catalogo.json", {"formato": "NB-SISTEMA-MATERIAL-DIMENSION", "codigos": catalogo})
    sinonimos: dict[str, str] = {}
    for _, tabla, _ in LICITACIONES:
        sinonimos.update({n: c for c, n, *_ in tabla.PARTIDAS})
        sinonimos.update({t: c for c, *_, textos in tabla.PARTIDAS for t in textos if t})
    _json(DATOS / "sinonimos.json", {"nota": "Semilla del diccionario (paso 09 lo hace crecer).",
                                     "sinonimos": dict(sorted(sinonimos.items()))})


def _registros(rng: random.Random, codigo: str, unidad: str, base: float, region: str,
               obras: tuple[str, ...]) -> list[dict]:
    factores = sanitarias.ACERO_100_FACTORES if codigo == "NB-RSE-ACE-100" else tuple(
        rng.uniform(0.94, 1.06) for _ in obras)
    valores = tuple(round(base / UF_RESPALDO * f, 6) for f in factores)
    filas = [{"codigo": codigo, "region": region, "fecha": f"202{4 + j % 3}-0{3 + j}-15",
              "precio_uf": v, "unidad": unidad, "obra": obras[j],
              "fuente": "Contrato de subcontrato cerrado", "ficticio": "true"}
             for j, v in enumerate(valores)]
    filas.append({"codigo": codigo, "region": "13", "fecha": "2025-08-20",
                  "precio_uf": round(base / UF_RESPALDO * 1.12, 4), "unidad": unidad,
                  "obra": "Edificio Ñuñoa Centro", "fuente": "Contrato de subcontrato cerrado",
                  "ficticio": "true"})
    return filas


def escribir_historicos() -> None:
    """Lo ya pagado, por región de cada licitación. Cada licitación con su propia semilla."""
    filas: list[dict] = []
    for n, (lic, tabla, _) in enumerate(LICITACIONES):
        rng = random.Random(SEMILLA + 1 + n * 10)
        filas += [f for c, _, u, _, pu, _, _ in tabla.PARTIDAS
                  for f in _registros(rng, c, u, pu, lic["region"], tabla.OBRAS_HISTORIA)]
    with (DATOS / "precios_historicos.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)


def _json(ruta: Path, datos: object) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    carpetas = [escribir_licitacion(lic, tabla, semilla) for lic, tabla, semilla in LICITACIONES]
    escribir_catalogo_y_sinonimos()
    escribir_historicos()
    _json(DATOS / "proveedores.json", {"ficticio": True, "nota_ficticio": NOTA_FICTICIO,
                                       "proveedores": PROVEEDORES})
    print(f"Demo escrita en {', '.join(str(c) for c in carpetas)} y {DATOS}")


if __name__ == "__main__":
    main()
