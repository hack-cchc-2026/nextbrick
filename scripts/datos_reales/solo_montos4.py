"""Arma `solo-montos-4.csv`: licitaciones municipales de obras del sur con una o dos líneas (el portal
solo trae el total por oferente), al menos 3 oferentes y monto estimado de $50 millones o más.
Anonimiza igual que `armar_licitacion4.py`.

Uso: python -I solo_montos4.py DIR_SCRIPTS LISTA_DETALLE.txt CANDIDATOS.csv lic_AAAA-M.csv [...] > solo-montos-4.csv
"""
import csv, sys, re
sys.path.insert(0, sys.argv[1]); import armar_licitacion4 as a
csv.field_size_limit(10**9)
REG = ("ñuble","biob","araucan","los ríos","los rios","los lagos","aysén","aysen","magallanes")
KW = ("construcci","obra","reposici","mejoramiento","habilitaci","ampliaci","alcantarillado","agua potable",
      "sanitari","pavimenta","reparaci","conservaci","eléctric","electric","climatiz","calefacc","techumbre",
      "cubierta","baño","posta","escuela","liceo","gimnasio","multicancha","vereda","sede")
NO = ("plaga","desratiz","fumig","aseo","vehícul","vehicul","alimenta","transporte")
excluir = set(l.split()[0] for l in open(sys.argv[2]))
tomados = {r['id'] for r in csv.DictReader(open(sys.argv[3], encoding='utf-8')) if r.get('tomado_por')}
lic = {}
for ruta in sys.argv[4:]:
    with open(ruta, encoding='latin-1', newline='') as fh:
        for f in csv.DictReader(fh, delimiter=';'):
            if f.get('Estado') != 'Adjudicada': continue
            reg = (f.get('RegionUnidad') or '').lower(); org = (f.get('NombreOrganismo') or '').lower()
            if not any(r in reg for r in REG) or 'municipal' not in org: continue
            nom = (f.get('Nombre') or '').lower(); onu = f.get('CodigoProductoONU') or ''
            if not onu.startswith('72') or not any(k in nom for k in KW) or any(k in nom for k in NO): continue
            cod = f['CodigoExterno']
            if cod in excluir or cod in tomados: continue
            d = lic.setdefault(cod, {'org': f['NombreOrganismo'].strip(), 'lineas': set(), 'of': {}, 'est': f['MontoEstimado'], 'nombre': f['Nombre'].strip()})
            d['lineas'].add(f['Correlativo'])
            rut = f.get('RutProveedor')
            if rut:
                v = a.a_numero(f.get('Valor Total Ofertado')) or 0
                o = d['of'].setdefault(rut, [f.get('RazonSocialProveedor') or '', 0, False])
                o[1] += v; o[2] = o[2] or f.get('Oferta seleccionada') == 'Seleccionada'
w = csv.writer(sys.stdout)
w.writerow(['id', 'organismo', 'nombre', 'oferente', 'monto', 'adjudicada', 'url', 'fecha_acceso'])
n = 0
for cod, d in sorted(lic.items()):
    if len(d['lineas']) > 2 or len(d['of']) < 3: continue
    if (a.a_numero(d['est']) or 0) < 50_000_000: continue
    n += 1; alias = {}
    for rut, (nombre, monto, sel) in sorted(d['of'].items(), key=lambda x: x[1][1]):
        if a.es_persona_natural(rut):
            nombre = f"Oferente persona natural {sum(1 for v in alias.values() if v.startswith('Oferente')) + 1}"; alias[rut] = nombre
        elif rut in a.RUT_NOMBRE_DE_PERSONA or a.es_eirl(nombre or ''):
            nombre = f"Empresa individual {sum(1 for v in alias.values() if v.startswith('Empresa')) + 1}"; alias[rut] = nombre
        w.writerow([cod, d['org'], a.limpio(d['nombre'], 120), nombre, round(monto), 'sí' if sel else 'no',
                    a.URL_FICHA.format(cod), '2026-12-19'])
print(n, file=sys.stderr)
