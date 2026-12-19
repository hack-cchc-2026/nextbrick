"""Corre los casos borde y escribe `estudio/ejemplos/bordes/informe.md`.

  uv run python scripts/probar_bordes.py                      backend en memoria (TestClient),
                                                              sin modelo ni límite de subidas
  uv run python scripts/probar_bordes.py --api http://127.0.0.1:8765 --secreto <INGESTA_SECRETO>
                                                              un backend levantado por ti; ante
                                                              un 429 espera y reintenta (3
                                                              subidas por minuto)
  --solo <id> [<id> ...]   corre solo esos casos;  --rapidos   solo los que corre el test

Nunca lo apuntes a producción: crea y borra licitaciones.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[1]
for ruta in (RAIZ, RAIZ / "estudio" / "src"):
    sys.path.insert(0, str(ruta))

from scripts.bordes.corredor import BORDES, Contexto, ResultadoCaso, cargar_casos  # noqa: E402
from scripts.bordes.memoria import (SECRETO, cargar_memoria, cliente_memoria,  # noqa: E402
                                    preparar_entorno)
from scripts.bordes.revision import correr_caso  # noqa: E402

ESPERA_429_S = 61
MAX_REINTENTOS = 3


class ClienteReintento:
    """httpx.Client que, ante un 429, espera `Retry-After` y reintenta."""

    def __init__(self, api: str) -> None:
        import httpx  # noqa: PLC0415 - solo en modo --api

        self._http = httpx.Client(base_url=api.rstrip("/"), timeout=120)

    def _pedir(self, metodo: str, url: str, **kw: Any) -> Any:
        for _ in range(MAX_REINTENTOS):
            r = self._http.request(metodo, url, **kw)
            if r.status_code != 429:
                return r
            espera = int(r.headers.get("Retry-After") or ESPERA_429_S)
            print(f"  429 en {url}: espero {espera} s", flush=True)
            time.sleep(espera + 1)
        return r

    def get(self, url: str, **kw: Any) -> Any:
        return self._pedir("GET", url, **kw)

    def post(self, url: str, **kw: Any) -> Any:
        return self._pedir("POST", url, **kw)

    def put(self, url: str, **kw: Any) -> Any:
        return self._pedir("PUT", url, **kw)

    def delete(self, url: str, **kw: Any) -> Any:
        return self._pedir("DELETE", url, **kw)


def _esperado(caso: dict) -> str:
    partes = []
    for paso in caso["pasos"]:
        e = paso.get("esperado") or {}
        status = "/".join(str(s) for s in e.get("status", [])) or "<500"
        partes.append(f"{paso['accion']} {status}")
    texto = "; ".join(partes)
    return texto if len(texto) <= 90 else texto[:87] + "…"


def _obtenido(res: ResultadoCaso) -> str:
    total = sum(p.segundos for p in res.pasos)
    if len(res.pasos) > 4:
        estados = sorted({p.status for p in res.pasos})
        return f"{len(res.pasos)} pasos, HTTP {estados}, {total:.1f} s"
    partes = [f"{p.status} {p.resumen}".strip() for p in res.pasos]
    return f"{' · '.join(partes)} ({total:.1f} s)".replace("|", "/")


def informe(resultados: list[tuple[dict, ResultadoCaso]], modo: str) -> str:
    ok = sum(1 for _, r in resultados if r.ok)
    filas = [f"| `{c['id']}` | {_esperado(c)} | {_obtenido(r)} | {'✅' if r.ok else '❌'} |"
             for c, r in resultados]
    fallas = [f"- `{r.id}` — {r.deberia}\n" + "\n".join(f"  - {p}" for p in r.problemas)
              for _, r in resultados if not r.ok]
    return "\n".join([
        "# Informe de casos borde", "",
        f"Modo: {modo}. Casos: {len(resultados)} · pasan {ok} · fallan {len(resultados) - ok}.",
        "Regenerar: `uv run python scripts/probar_bordes.py`.", "",
        "| Caso | Esperado | Obtenido | |", "|---|---|---|---|", *filas, "",
        "## Qué falló", "", *(fallas or ["Nada."]), ""])


def main() -> int:
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("--api")
    args.add_argument("--secreto", default="")
    args.add_argument("--solo", nargs="*")
    args.add_argument("--rapidos", action="store_true")
    args.add_argument("--salida", default=str(BORDES / "informe.md"))
    opciones = args.parse_args()
    casos = cargar_casos()
    if opciones.api:
        cliente, secreto, modo = (ClienteReintento(opciones.api), opciones.secreto,
                                  f"API {opciones.api}")
    else:
        preparar_entorno(os.environ)
        cliente, secreto, modo = cliente_memoria(), SECRETO, "backend en memoria (TestClient)"
    cargar_memoria(cliente, BORDES, casos["memoria"])
    ctx = Contexto(cliente, secreto)
    elegidos = [c for c in casos["casos"] if (not opciones.solo or c["id"] in opciones.solo)
                and (not opciones.rapidos or c["rapido"])]
    resultados = []
    for caso in elegidos:
        res = correr_caso(ctx, BORDES, casos, caso)
        print(f"{'✅' if res.ok else '❌'} {caso['id']}", *res.problemas, sep="\n    ",
              flush=True)
        resultados.append((caso, res))
    Path(opciones.salida).write_text(informe(resultados, modo), encoding="utf-8")
    print(f"Informe: {opciones.salida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
