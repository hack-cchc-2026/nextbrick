"""Extrae, tal cual, las filas de los CSV masivos de ChileCompra para una lista de licitaciones.

Escribe <salida>/<codigo>/fuente-datos-abiertos.csv (mismas columnas, UTF-8, ';') y anota de
qué archivo mensual salió cada una en <salida>/<codigo>/.origen.

Uso: python -I extraer_licitaciones.py SALIDA COD1,COD2,... lic_2025-6.csv [...]
"""
import csv
import sys
from pathlib import Path

csv.field_size_limit(10**9)


def main(salida, codigos, rutas):
    buscados = set(codigos.split(","))
    escritores = {}
    try:
        for ruta in rutas:
            with open(ruta, encoding="latin-1", newline="") as fh:
                lector = csv.DictReader(fh, delimiter=";")
                for fila in lector:
                    cod = fila.get("CodigoExterno")
                    if cod not in buscados:
                        continue
                    if cod not in escritores:
                        carpeta = Path(salida) / cod
                        carpeta.mkdir(parents=True, exist_ok=True)
                        (carpeta / ".origen").write_text(Path(ruta).name + "\n", encoding="utf-8")
                        fh_out = open(carpeta / "fuente-datos-abiertos.csv", "w", encoding="utf-8", newline="")
                        w = csv.DictWriter(fh_out, fieldnames=lector.fieldnames, delimiter=";")
                        w.writeheader()
                        escritores[cod] = (fh_out, w, Path(ruta).name)
                    if escritores[cod][2] == Path(ruta).name:
                        escritores[cod][1].writerow(fila)
    finally:
        for fh_out, _, _ in escritores.values():
            fh_out.close()
    faltan = buscados - set(escritores)
    if faltan:
        print("no encontradas:", ",".join(sorted(faltan)), file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
