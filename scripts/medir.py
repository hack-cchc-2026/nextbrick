"""Mide p50/p95 de los GET principales de NextBrick y el arranque en frío local.

Solo hace GET (sirve contra producción en solo lectura). Uso:

    uv run python scripts/medir.py                         # local, http://127.0.0.1:8000
    uv run python scripts/medir.py --url https://... -n 3  # producción, pocas repeticiones
    uv run python scripts/medir.py --frio                  # + arranque en frío local
    uv run python scripts/medir.py --json salida.json      # además guarda los números

El arranque en frío se mide en un proceso aparte: importar `api.index` (arma la app) y el
primer GET del listado y de una licitación con `TestClient` (sin red). Usa el entorno tal
cual: con `DATABASE_URL` mide contra esa base, sin ella contra memoria.
"""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

URL_LOCAL = "http://127.0.0.1:8000"
REPETICIONES = 10
TIEMPO_ESPERA_S = 60
RAIZ = Path(__file__).resolve().parent.parent
PRESETS = ("equilibrado", "precio", "cumplimiento")


@dataclass(frozen=True)
class Medicion:
    ruta: str
    estado: int
    tiempos_ms: tuple[float, ...]

    @property
    def p50(self) -> float:
        return statistics.median(self.tiempos_ms)

    @property
    def p95(self) -> float:
        orden = sorted(self.tiempos_ms)
        return orden[min(len(orden) - 1, round(0.95 * (len(orden) - 1)))]


def _get(url: str) -> tuple[int, bytes, float]:
    inicio = time.perf_counter()
    try:
        with urllib.request.urlopen(url, timeout=TIEMPO_ESPERA_S) as resp:  # noqa: S310
            cuerpo, estado = resp.read(), resp.status
    except urllib.error.HTTPError as error:
        cuerpo, estado = error.read(), error.code
    return estado, cuerpo, (time.perf_counter() - inicio) * 1000


def _json(base: str, ruta: str) -> object:
    estado, cuerpo, _ = _get(base + ruta)
    if estado != 200:
        raise SystemExit(f"GET {ruta} respondió {estado}: no se puede seguir midiendo")
    return json.loads(cuerpo)


def rutas(base: str) -> list[str]:
    """Las rutas a medir, armadas con la primera licitación y su primer hallazgo."""
    licitaciones = _json(base, "/api/estudio/licitaciones")
    lic = licitaciones[0]["id"]  # type: ignore[index]
    p = f"/api/estudio/licitaciones/{lic}"
    return ["/api/salud", "/api/estudio/licitaciones", p, f"{p}/hallazgos",
            *(f"{p}/ranking?preset={preset}" for preset in PRESETS),
            f"{p}/contexto-cad", f"{p}/cuadro.xlsx", f"{p}/informe.pdf", f"{p}/consultas",
            "/api/estudio/historico", "/api/estudio/precios-publicos"]


def medir(base: str, n: int) -> list[Medicion]:
    salida = []
    for ruta in rutas(base):
        estados, tiempos = set(), []
        for _ in range(n):
            estado, _, ms = _get(base + ruta)
            estados.add(estado)
            tiempos.append(ms)
        salida.append(Medicion(ruta, max(estados), tuple(tiempos)))
    return salida


_CODIGO_FRIO = """
import time, json
t0 = time.perf_counter()
from fastapi.testclient import TestClient
import api.index as index
t1 = time.perf_counter()
c = TestClient(index.app)
r1 = c.get('/api/estudio/licitaciones'); t2 = time.perf_counter()
lic = r1.json()[0]['id']
r2 = c.get(f'/api/estudio/licitaciones/{lic}'); t3 = time.perf_counter()
r3 = c.get(f'/api/estudio/licitaciones/{lic}'); t4 = time.perf_counter()
print(json.dumps({'importar_app_ms': (t1-t0)*1000, 'primer_listado_ms': (t2-t1)*1000,
                  'primera_licitacion_ms': (t3-t2)*1000, 'segunda_licitacion_ms': (t4-t3)*1000,
                  'estados': [r1.status_code, r2.status_code, r3.status_code]}))
"""


def arranque_frio() -> dict:
    proc = subprocess.run([sys.executable, "-c", _CODIGO_FRIO], cwd=RAIZ, capture_output=True,
                          text=True, check=False, timeout=300)
    if proc.returncode != 0:
        raise SystemExit(f"El arranque en frío falló:\n{proc.stderr[-2000:]}")
    return json.loads(proc.stdout.strip().splitlines()[-1])


def _tabla(mediciones: list[Medicion]) -> str:
    filas = [f"{'ruta':<64} {'estado':>6} {'p50 ms':>8} {'p95 ms':>8}"]
    filas += [f"{m.ruta:<64} {m.estado:>6} {m.p50:>8.0f} {m.p95:>8.0f}" for m in mediciones]
    return "\n".join(filas)


def main() -> None:
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("--url", default=URL_LOCAL)
    args.add_argument("-n", type=int, default=REPETICIONES, help="repeticiones por ruta")
    args.add_argument("--frio", action="store_true", help="mide el arranque en frío local")
    args.add_argument("--json", type=Path, help="guarda los números en este archivo")
    opciones = args.parse_args()
    if opciones.n < 1:
        raise SystemExit("-n debe ser al menos 1")
    base = opciones.url.rstrip("/")
    mediciones = medir(base, opciones.n)
    print(f"{base} — {opciones.n} repeticiones por ruta\n{_tabla(mediciones)}")
    frio = arranque_frio() if opciones.frio else None
    if frio is not None:
        print("\nArranque en frío local:", json.dumps(frio, indent=2))
    if opciones.json:
        opciones.json.write_text(json.dumps({
            "url": base, "n": opciones.n, "frio": frio,
            "rutas": [{"ruta": m.ruta, "estado": m.estado, "p50_ms": m.p50, "p95_ms": m.p95}
                      for m in mediciones]}, indent=2))


if __name__ == "__main__":
    main()
