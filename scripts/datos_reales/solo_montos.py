"""Lista licitaciones de obras adjudicadas con UNA sola línea (suma alzada) y 2 o más oferentes,
de organismos que no son municipalidades ni SERVIU, desde los CSV masivos de ChileCompra.

Solo hay monto total por oferente (no hay detalle por partida), así que no se arma carpeta: cada
oferta va como una fila. Escribe TSV a stdout con:
id, organismo, región, nombre, rut, oferente, monto, adjudicada, fecha adjudicación, archivo mensual.
La anonimización (personas naturales y empresas individuales) se hace después, al escribir el CSV
del repo (`escribir_solo_montos.py`).

Uso: python -I solo_montos.py lic_2025-6.csv > solo-montos-2025-6.tsv
"""
import csv
import sys
from collections import defaultdict
from pathlib import Path

csv.field_size_limit(10**9)

EXCLUIR_ORGANISMO = ("munic", "corporacion de desarrollo social", "serviu", "servicio de vivienda")
PALABRAS_OBRA = ("construcci", "obra", "reposici", "mejoramiento", "habilitaci", "ampliaci",
                 "alcantarillado", "agua potable", "sanitari", "eléctric", "electric", "climatiza",
                 "reparaci", "conservaci", "normaliza", "remodela", "jardin", "jardín", "cesfam")


def main(rutas: list[str]) -> None:
    lic: dict[str, tuple] = {}
    lineas: dict[str, set] = defaultdict(set)
    ofertas: dict[str, dict[str, tuple]] = defaultdict(dict)
    for ruta in rutas:
        with open(ruta, encoding="latin-1", newline="") as fh:
            for f in csv.DictReader(fh, delimiter=";"):
                org = (f.get("NombreOrganismo") or "").lower()
                nombre = (f.get("Nombre") or "").replace("\t", " ").replace("\n", " ")
                if (f.get("Estado") != "Adjudicada" or f.get("sector") == "Municipalidades"
                        or any(x in org for x in EXCLUIR_ORGANISMO)
                        or not (f.get("CodigoProductoONU") or "").startswith("72")
                        or not any(p in nombre.lower() for p in PALABRAS_OBRA)):
                    continue
                cod = f["CodigoExterno"]
                lic.setdefault(cod, (f["NombreOrganismo"].strip(), f["RegionUnidad"].strip(), nombre.strip(),
                                     f["FechaAdjudicacion"], Path(ruta).name))
                lineas[cod].add(f["Correlativo"])
                rut = f.get("RutProveedor") or ""
                if rut and rut != "NA":
                    razon = " ".join((f["RazonSocialProveedor"] or f["NombreProveedor"]).split())
                    ofertas[cod][rut] = (razon,
                                         f["Valor Total Ofertado"], f["Oferta seleccionada"])
    for cod, ls in lineas.items():
        if len(ls) != 1 or len(ofertas[cod]) < 2:
            continue
        org, reg, nombre, fecha, mes = lic[cod]
        for rut, (oferente, monto, sel) in ofertas[cod].items():
            print("\t".join([cod, org, reg, nombre, rut, oferente, monto,
                             "si" if sel == "Seleccionada" else "no", fecha, mes]))


if __name__ == "__main__":
    main(sys.argv[1:])
