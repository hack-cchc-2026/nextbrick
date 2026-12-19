"""Arma `solo-montos-3.csv` desde la salida de `solo_montos3_extraer.py`.

Uso: python -I solo_montos3_csv.py SALIDA.tsv [PATRONES_EMPRESA_INDIVIDUAL] > solo-montos-3.csv
PATRONES_EMPRESA_INDIVIDUAL: archivo fuera del repo con una regex de razones sociales que son
nombre de persona (se anonimizan como «Empresa individual N»).
"""
import csv, re, sys, datetime, html
csv.field_size_limit(10**9)
KW = re.compile(r"sanitari|alcantarill|agua potable|\bAPR\b|el[eé]ctric|climatiz|cesfam|cecosf|posta|\bbox|baño", re.I)
NO = re.compile(r"veh[ií]cul|plaza|multicancha|calzada|vereda|acera|puente|resalto|piscina|área verde|area verde|mobiliario", re.I)
EMPRESA = re.compile(r"\b(SPA|LTDA|LIMITADA|S\.?A\.?|SOCIEDAD|CONSTRUCTORA|CONSTRUCCION(ES)?|INGENIER[IÍ]A|COMERCIAL(IZADORA)?|SERVICIOS|EMPRESAS?|INVERSIONES|CIA|COMPA[NÑ][IÍ]A)\b", re.I)
EIRL = re.compile(r"E\.?\s?I\.?\s?R\.?\s?L|EMPRESA INDIVIDUAL|RESPONSABILIDAD LIMITADA", re.I)
NOMBRES = re.compile(r"\b(JUAN|JOS[EÉ]|LUIS|CARLOS|PEDRO|JORGE|MANUEL|FRANCISCO|MIGUEL|RODRIGO|CRISTI[AÁ]N|PATRICIO|SERGIO|RA[UÚ]L|V[IÍ]CTOR|HUGO|MARIO|H[EÉ]CTOR|RICARDO|ALEJANDRO|ANDR[EÉ]S|EDUARDO|FERNANDO|GONZALO|CLAUDIO|MAR[IÍ]A|ANA|ROSA|CAROLINA|PATRICIA|ROBERTO|OSCAR|SANTIAGO|PABLO|DANIEL|DAVID|JAIME|EMILIO|SEBASTI[AÁ]N|FELIPE|IGNACIO|NELSON|RUB[EÉ]N|ALEX|MARCELO|MAURICIO|GUILLERMO|ENRIQUE|ARTURO|JULIO|C[EÉ]SAR|ALBERTO|ANTONIO|RENE|REN[EÉ]|WALTER|ERWIN|BORIS|IV[AÁ]N|LEONARDO|ESTEBAN|HERN[AÁ]N|ROLANDO|ORLANDO|GABRIEL|RAFAEL|RAM[OÓ]N|SAMUEL|TOM[AÁ]S|VICENTE|BENJAM[IÍ]N|ELIAS|EL[IÍ]AS|FABI[AÁ]N|GUSTAVO|MARCOS|OMAR|JAVIER|DIEGO|ADOLFO|ALFREDO|ALVARO|[AÁ]LVARO|AGUST[IÍ]N|ARIEL|NICOL[AÁ]S|ENZO|MAT[IÍ]AS|LUCAS|MART[IÍ]N|MAXIMILIANO|JOAQU[IÍ]N|CAMILO|BASTI[AÁ]N|FRANCO|EMANUEL|ISAAC|ABRAHAM|LORENZO|OCTAVIO|RODOLFO|ERNESTO|LUCIANO|HORACIO|LEONEL|CATALINA|FRANCISCA|JAVIERA|CONSTANZA|DANIELA|VALENTINA|CAMILA|PAULA|ANDREA|MAR[IÍ]A|VER[OÓ]NICA|XIMENA|MARCELA|CLAUDIA|PAOLA|LORENA|ELIZABETH|JESSICA|KAREN|ISABEL|GLORIA|SOF[IÍ]A|LUC[IÍ]A|SILVIA|CECILIA|PAMELA|ALEJANDRA)\b", re.I)
def rutnum(r):
    c = re.sub(r"[^0-9kK-]", "", r).split("-")[0]
    return int(c) if c.isdigit() else 0
MANUAL_TXT = open(sys.argv[2], encoding="utf-8").read().strip() if len(sys.argv) > 2 else ""
MANUAL = re.compile(MANUAL_TXT, re.I) if MANUAL_TXT else re.compile(r"(?!x)x")
def clase(rut, rs):
    if MANUAL.search(rs): return "Empresa individual"
    if 0 < rutnum(rut) < 50_000_000: return "Oferente persona natural"
    if EIRL.search(rs) or NOMBRES.search(rs) or not EMPRESA.search(rs): return "Empresa individual"
    return ""
URL = "https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion={}"
hoy = datetime.date.today().isoformat()
rows = list(csv.reader(open(sys.argv[1], encoding="utf-8", newline=""), delimiter="\t"))
w = csv.writer(sys.stdout, delimiter=";", lineterminator="\n")
w.writerow(["id", "organismo", "oferente", "monto", "url", "fecha_acceso", "nombre", "seleccionada", "fuente"])
alias = {}; vistos = set()
for cod, org, nombre, mes, rut, rs, monto, sel, est in rows:
    if not KW.search(nombre) or NO.search(nombre): continue
    rs = html.unescape(" ".join(rs.split()))
    c = clase(rut, rs)
    if c:
        clave = (cod, rut)
        if clave not in alias:
            n = sum(1 for k, v in alias.items() if k[0] == cod and v.startswith(c)) + 1
            alias[clave] = f"{c} {n}"
        oferente = alias[clave]
    else:
        oferente = f"{rs} ({rut})"
    if (cod, oferente) in vistos: continue
    vistos.add((cod, oferente))
    w.writerow([cod, org, oferente, monto, URL.format(cod), hoy, " ".join(nombre.split()), sel, f"datos abiertos {mes}"])
