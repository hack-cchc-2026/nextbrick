"""Busca licitaciones de obras adjudicadas con varias líneas y ≥3 oferentes por línea
en los CSV masivos de datos abiertos de ChileCompra (lic_AAAA-M.csv, separador ';', latin-1).

Uso: python -I buscar_candidatas.py [--min-oferentes N] lic_2025-6.csv [más csv...] > candidatas.tsv
"""
import csv
import sys
from collections import defaultdict

csv.field_size_limit(10**9)

PALABRAS_OBRA = ("construcci", "obra", "reposici", "mejoramiento", "habilitaci", "ampliaci",
                 "alcantarillado", "agua potable", "sede", "jardin", "jardín", "cesfam",
                 "sanitari", "pavimenta", "reparaci", "conservaci", "mantenci", "instalaci")


PREFIJOS_MATERIALES = {"30", "31", "39", "40", "41", "46"}


def es_obra(fila):
    nombre = (fila.get("Nombre") or "").lower()
    return any(p in nombre for p in PALABRAS_OBRA)


def main(rutas, min_oferentes=3):
    lic = {}
    lineas = defaultdict(lambda: defaultdict(set))
    for ruta in rutas:
        with open(ruta, encoding="latin-1", newline="") as fh:
            for fila in csv.DictReader(fh, delimiter=";"):
                if fila.get("Estado") != "Adjudicada":
                    continue
                onu = fila.get("CodigoProductoONU") or ""
                if not (onu.startswith("72") or (onu[:2] in PREFIJOS_MATERIALES and es_obra(fila))):
                    continue
                cod = fila["CodigoExterno"]
                lic.setdefault(cod, (fila["Nombre"], fila["NombreOrganismo"], fila["RegionUnidad"],
                                     fila["MontoEstimado"], fila["Tipo"], fila["Moneda Adquisicion"]))
                lineas[cod][fila["Correlativo"]].add(fila["RutProveedor"])
    for cod, ls in lineas.items():
        n_lin = len(ls)
        oferentes = set().union(*ls.values())
        con3 = sum(1 for s in ls.values() if len(s) >= min_oferentes)
        if n_lin >= 4 and con3 >= 4:
            n, org, reg, monto, tipo, mon = lic[cod]
            print("\t".join([cod, str(n_lin), str(con3), str(len(oferentes)), tipo, mon, monto, reg, org, n]))


if __name__ == "__main__":
    argumentos = sys.argv[1:]
    minimo = 3
    if argumentos[:1] == ["--min-oferentes"]:
        minimo, argumentos = int(argumentos[1]), argumentos[2:]
    main(argumentos, minimo)
