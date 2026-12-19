"""Segunda pasada para las licitaciones cuyo catálogo tiene nombres de más de 120 caracteres
(el importador de catálogo los deja «dudosos» y sus partidas no quedan en el catálogo).

Por cada id: copia la carpeta a un directorio temporal, recorta a 120 caracteres el nombre de cada
fila de `catalogo.csv` (el itemizado y las ofertas quedan iguales, con la descripción real completa),
corre la misma prueba de `probar_contra_backend.py` y guarda `resultado-catalogo-120.json` en la
carpeta original. Sirve para ver qué hace el resto de la app cuando el catálogo sí entra.

Uso: uv run python scripts/datos_reales/probar_catalogo_recortado.py http://127.0.0.1:18780 ID [ID ...]
"""
import csv
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))
import probar_contra_backend as prueba  # noqa: E402

MAX_NOMBRE = 120


def recortar_catalogo(ruta: Path) -> int:
    with open(ruta, encoding="utf-8", newline="") as fh:
        filas = list(csv.reader(fh, delimiter=";"))
    recortadas = sum(1 for f in filas[1:] if len(f[1]) > MAX_NOMBRE)
    nuevas = [filas[0]] + [[f[0], f[1][:MAX_NOMBRE].rstrip(), *f[2:]] for f in filas[1:]]
    with open(ruta, "w", encoding="utf-8", newline="") as fh:
        csv.writer(fh, delimiter=";").writerows(nuevas)
    return recortadas


def main(api_base: str, ids: list[str]) -> None:
    api = api_base.rstrip("/") + "/api/estudio"
    with httpx.Client(timeout=prueba.TIMEOUT) as cliente, tempfile.TemporaryDirectory(prefix="nb-rl-") as tmp:
        for n, i in enumerate(ids):
            if n:
                time.sleep(prueba.PAUSA_COTIZACIONES)
            origen = prueba.RAIZ / i
            copia = Path(tmp) / i
            shutil.copytree(origen, copia)
            recortadas = recortar_catalogo(copia / "catalogo.csv")
            print(i, f"({recortadas} nombres recortados)", flush=True)
            res = {"variante": f"catalogo.csv con nombres recortados a {MAX_NOMBRE} caracteres "
                               f"({recortadas} filas); itemizado y ofertas sin cambios",
                   **prueba.probar(cliente, api, copia)}
            (origen / "resultado-catalogo-120.json").write_text(
                json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
