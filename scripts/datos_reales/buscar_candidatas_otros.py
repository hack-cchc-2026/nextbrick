"""Busca licitaciones de obras adjudicadas de organismos que NO son municipalidades ni SERVIU
(MOP, gobiernos regionales, universidades, salud, JUNJI, Integra, FF.AA., Gendarmería, etc.)
en los CSV masivos de datos abiertos de ChileCompra (lic_AAAA-M.csv, ';', latin-1).

Criterio: estado Adjudicada, código ONU 72… (servicios de construcción) o materiales de
construcción con nombre de obra, al menos 3 líneas y al menos 3 líneas con 2 o más oferentes.

Uso: python -I buscar_candidatas_otros.py lic_2025-6.csv [más csv...] > candidatas.tsv
Columnas: código, líneas, líneas con ≥2 oferentes, oferentes, tipo, moneda, monto estimado,
región, sector, organismo, nombre, archivo mensual.
"""
import csv
import sys
from collections import defaultdict
from pathlib import Path

csv.field_size_limit(10**9)

PALABRAS_OBRA = ("construcci", "obra", "reposici", "mejoramiento", "habilitaci", "ampliaci",
                 "alcantarillado", "agua potable", "sede", "jardin", "jardín", "cesfam",
                 "sanitari", "eléctric", "electric", "climatiza", "reparaci", "conservaci",
                 "normaliza", "instalaci", "remodela")
PREFIJOS_MATERIALES = {"30", "31", "39", "40", "41", "46"}
EXCLUIR_ORGANISMO = ("munic", "corporacion de desarrollo social", "serviu", "servicio de vivienda")
MIN_LINEAS = 3
MIN_OFERENTES_LINEA = 2


def es_obra(nombre: str) -> bool:
    n = nombre.lower()
    return any(p in n for p in PALABRAS_OBRA)


def fuera_de_alcance(fila: dict) -> bool:
    org = (fila.get("NombreOrganismo") or "").lower()
    return fila.get("sector") == "Municipalidades" or any(x in org for x in EXCLUIR_ORGANISMO)


def main(rutas: list[str]) -> None:
    lic: dict[str, tuple] = {}
    lineas: dict[str, dict[str, set]] = defaultdict(lambda: defaultdict(set))
    for ruta in rutas:
        with open(ruta, encoding="latin-1", newline="") as fh:
            for fila in csv.DictReader(fh, delimiter=";"):
                if fila.get("Estado") != "Adjudicada" or fuera_de_alcance(fila):
                    continue
                onu = fila.get("CodigoProductoONU") or ""
                nombre = fila.get("Nombre") or ""
                if not (onu.startswith("72") or (onu[:2] in PREFIJOS_MATERIALES and es_obra(nombre))):
                    continue
                cod = fila["CodigoExterno"]
                lic.setdefault(cod, (fila["Tipo"], fila["Moneda Adquisicion"], fila["MontoEstimado"],
                                     fila["RegionUnidad"], fila["sector"], fila["NombreOrganismo"],
                                     nombre.replace("\t", " ").replace("\n", " "), Path(ruta).name))
                rut = fila.get("RutProveedor") or ""
                if rut and rut != "NA":
                    lineas[cod][fila["Correlativo"]].add(rut)
    for cod, ls in lineas.items():
        con_varios = sum(1 for s in ls.values() if len(s) >= MIN_OFERENTES_LINEA)
        if len(ls) >= MIN_LINEAS and con_varios >= MIN_LINEAS:
            oferentes = set().union(*ls.values())
            print("\t".join([cod, str(len(ls)), str(con_varios), str(len(oferentes)), *lic[cod]]))


if __name__ == "__main__":
    main(sys.argv[1:])
