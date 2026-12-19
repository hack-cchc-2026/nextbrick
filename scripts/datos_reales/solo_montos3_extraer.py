"""Obras municipales de 1 línea (suma alzada) en 7 regiones, con >=2 ofertas: un monto por oferente."""
import csv, sys, re, collections
csv.field_size_limit(10**9)
REG = re.compile(r"Arica|Tarapac|Antofagasta|Atacama|Coquimbo|Higgins|Maule")
KW = re.compile(r"construcci|mejoramiento|reposici|sanitari|el[eé]ctric|alcantarill|agua potable|habilitaci|ampliaci|pavimenta|conservaci|normalizaci|climatiz|remodelaci|reparaci|cubierta|techumbre|cierre perimetral", re.I)
lic = collections.defaultdict(list)
meta = {}
for ruta in sys.argv[1:]:
    with open(ruta, encoding="latin-1", newline="") as fh:
        for f in csv.DictReader(fh, delimiter=";"):
            if f.get("Estado") != "Adjudicada" or not REG.search(f.get("RegionUnidad", "")):
                continue
            if "MUNIC" not in (f.get("NombreOrganismo") or "").upper():
                continue
            onu = f.get("CodigoProductoONU") or ""
            if not (onu.startswith("72") or f.get("Obras") not in ("", "0", None)) or not KW.search(f.get("Nombre", "")):
                continue
            cod = f["CodigoExterno"]
            meta[cod] = (f["NombreOrganismo"].strip(), f["Nombre"].strip(), ruta.split("/")[-1])
            lic[cod].append(f)
w = csv.writer(sys.stdout, delimiter="\t")
for cod, filas in lic.items():
    lineas = {f["Correlativo"] for f in filas}
    ofer = {f["RutProveedor"] for f in filas if f["RutProveedor"] not in ("", "NA")}
    if len(lineas) != 1 or len(ofer) < 2:
        continue
    for f in filas:
        w.writerow([cod, *meta[cod], f["RutProveedor"], (f["RazonSocialProveedor"] or "").strip(),
                    f["Valor Total Ofertado"], f["Oferta seleccionada"], f["MontoEstimado"]])
