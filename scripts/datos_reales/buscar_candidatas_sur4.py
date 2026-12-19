import csv, sys
from collections import defaultdict
csv.field_size_limit(10**9)
REG = ("ñuble","biob","araucan","los ríos","los rios","los lagos","aysén","aysen","magallanes")
ORG = ("municipalidad","corporaci")
KW = ("construcci","obra","reposici","mejoramiento","habilitaci","ampliaci","alcantarillado","agua potable",
      "sede","jardin","jardín","cesfam","sanitari","pavimenta","reparaci","conservaci","mantenci","instalaci",
      "eléctric","electric","climatiz","calefacc","techumbre","cubierta","baño","posta","escuela","liceo","gimnasio","multicancha","veredas")
lic = {}; lineas = defaultdict(lambda: defaultdict(dict))
for ruta in sys.argv[1:]:
    with open(ruta, encoding="latin-1", newline="") as fh:
        for f in csv.DictReader(fh, delimiter=";"):
            if f.get("Estado") != "Adjudicada": continue
            reg = (f.get("RegionUnidad") or "").lower()
            org = (f.get("NombreOrganismo") or "").lower()
            if not any(r in reg for r in REG) or not any(o in org for o in ORG): continue
            if "corporaci" in org and "municip" not in org and "educaci" not in org and "salud" not in org and "desarrollo social" not in org: continue
            nom = (f.get("Nombre") or "").lower(); onu = f.get("CodigoProductoONU") or ""
            if not (onu.startswith("72") or any(k in nom for k in KW)): continue
            cod = f["CodigoExterno"]
            lic.setdefault(cod, (f["Nombre"], f["NombreOrganismo"], f["RegionUnidad"].strip(), f["MontoEstimado"], f["Tipo"], ruta.split("/")[-1], onu[:2]))
            if f.get("RutProveedor"):
                lineas[cod][f["Correlativo"]][f["RutProveedor"]] = f.get("Valor Total Ofertado")
for cod, ls in lineas.items():
    ofs = set().union(*[set(v) for v in ls.values()]) if ls else set()
    con2 = sum(1 for s in ls.values() if len(s) >= 2)
    n, org, reg, monto, tipo, mes, onu = lic[cod]
    print("\t".join([cod, str(len(ls)), str(con2), str(len(ofs)), onu, tipo, monto, reg, org, n, mes]))
