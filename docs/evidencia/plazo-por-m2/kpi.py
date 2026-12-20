"""KPI por obra y por m² desde datos abiertos de Mercado Público (2024-2025).

Uso: python -I kpi.py <dir_mp>
Lee raw/obras_*.csv, sii/PUB_EMPRESAS_PJ_2024.txt, uf2024.json, uf2025.json.
Escribe salida/obras_m2.csv y salida/resumen.txt
"""
import json, re, sys, pathlib, statistics as st
import duckdb

base = pathlib.Path(sys.argv[1])
out = base / "salida"; out.mkdir(exist_ok=True)
con = duckdb.connect()

# UF diaria
uf = {}
for f in ["uf2024.json", "uf2025.json"]:
    for p in json.load(open(base / f))["serie"]:
        uf[p["fecha"][:10]] = p["valor"]
con.execute("create table uf(fecha date, valor double)")
con.executemany("insert into uf values (?,?)", list(uf.items()))

con.sql(f"""
create table l as select * from read_parquet('{base}/raw/obras_*.parquet', union_by_name=true)

""")

# Una fila por licitación, con la oferta seleccionada
con.sql(r"""
create table lic as
select CodigoExterno codigo,
  any_value(Nombre) nombre, any_value(Descripcion) descr, any_value(Tipo) tipo,
  any_value(Obras) obras, any_value(Rubro1) rubro, any_value(Estado) estado,
  any_value(NombreOrganismo) organismo, any_value(RegionUnidad) region,
  any_value("Moneda Adquisicion") moneda,
  try_cast(any_value(NumeroOferentes) as int) oferentes,
  try_cast(any_value(FechaCierre) as timestamp) cierre,
  try_cast(any_value(FechaAdjudicacion) as timestamp) adjudicacion,
  try_cast(replace(any_value(MontoEstimado), ',', '.') as double) monto_estimado,
  sum(case when "Oferta seleccionada" ilike 'seleccionada'
      then try_cast(replace(MontoLineaAdjudica, ',', '.') as double)
         * coalesce(try_cast(replace(CantidadAdjudicada, ',', '.') as double), 1) end) monto_adj,
  string_agg(distinct case when "Oferta seleccionada" ilike 'seleccionada' then RutProveedor end, '|') ruts,
  string_agg(distinct case when "Oferta seleccionada" ilike 'seleccionada' then NombreProveedor end, '|') proveedores
from l
where Obras = '2' or Rubro1 ilike 'SERVICIOS DE CONSTRUCCI%'
group by 1
""")

# m² declarado en nombre o descripción
NUM = r"(\d{1,3}\.\d{3}\.\d{1,2}(?!\d)|\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)"
UNI = r"\s*(?:m2|mt2|mts2|m²|mts\.?\s?2|metros\s+cuadrados)\b"
PAT = re.compile(NUM + UNI)
PREF = re.compile(r"(superficie|total|edificaci|construida|construcci[oó]n de|recinto|programa|área)")
EXCL = re.compile(r"(por cada|no superando|máximo|hasta|terreno|predio|lote|paño)")

def num(s):
    if re.fullmatch(r"\d{1,3}\.\d{3}\.\d{1,2}", s):
        a, b, c = s.split("."); return float(a + b + "." + c)
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?", s):
        return float(s.replace(".", "").replace(",", "."))
    return float(s.replace(",", "."))

def m2_de(texto):
    t = texto.lower()
    cands = []
    for m in PAT.finditer(t):
        ctx = t[max(0, m.start() - 60):m.start()]
        if EXCL.search(ctx):
            continue
        cands.append((1 if PREF.search(ctx) else 0, num(m.group(1)), t[max(0, m.start() - 70):m.end() + 10]))
    if not cands:
        return None, None
    cands.sort(key=lambda c: (-c[0], -c[1]))
    return cands[0][1], cands[0][2]

EDIF = re.compile(r"\b(sede|edificio|centro|jard[ií]n infantil|sala cuna|escuela|liceo|colegio|cesfam|cecosf|posta|"
                  r"gimnasio|vivienda|sal[oó]n|cuartel|bomba|oficina|biblioteca|recinto|infraestructura|"
                  r"aula|internado|hogar|ba[nñ]os?|camarines|club|templo|capilla|museo|teatro|consultorio|hospital)")
URB = re.compile(r"\b(pavimento|pavimentaci|calzada|vereda|plaza|plazoleta|parque|cancha|multicancha|[áa]reas? verdes?|"
                 r"maicillo|paisaj|ciclov[ií]a|estacionamiento|explanada|patio|costanera|paseo|bandejón|carpeta)")
NUEVA = re.compile(r"\b(construcci[oó]n|nueva|nuevo|reposici[oó]n)\b")
MEJORA = re.compile(r"\b(mejoramiento|conservaci[oó]n|reparaci[oó]n|mantenci[oó]n|habilitaci[oó]n|normalizaci[oó]n|remodelaci[oó]n|ampliaci[oó]n)\b")

def tipo_obra(texto):
    t = texto.lower()
    if re.search(r"demolici|ventana|rampa|vereda", t[:120]):
        return ("espacio público" if "vereda" in t[:120] else "otra"), "sin precisar"
    nombre_tipo = "edificación" if EDIF.search(t) and not (URB.search(t) and not EDIF.search(t[:200])) else ("espacio público" if URB.search(t) else "otra")
    alcance = "obra nueva" if NUEVA.search(t[:250]) and not MEJORA.search(t[:120]) else ("mejoramiento" if MEJORA.search(t) else "sin precisar")
    return nombre_tipo, alcance

filas = con.sql("select * from lic").fetchall()
cols = [d[0] for d in con.sql("select * from lic").description]
regs = []
for f in filas:
    r = dict(zip(cols, f))
    texto = f"{r['nombre'] or ''}. {r['descr'] or ''}"
    m2, ctx = m2_de(texto)
    if m2 is None:
        continue
    r["m2"], r["m2_contexto"] = m2, ctx
    r["tipo_obra"], r["alcance"] = tipo_obra(texto)
    regs.append(r)

con.execute("create table m(codigo varchar, m2 double, m2_contexto varchar, tipo_obra varchar, alcance varchar)")
con.executemany("insert into m values (?,?,?,?,?)", [(r["codigo"], r["m2"], r["m2_contexto"], r["tipo_obra"], r["alcance"]) for r in regs])

# SII: tamaño por RUT (personas jurídicas, año comercial 2024)
con.sql(f"""
create table sii as select cast(RUT as varchar) rut, try_cast("Tramo según ventas" as int) tramo
from read_csv('{base}/sii/PUB_EMPRESAS_PJ_2024.txt', delim='\t', header=true, all_varchar=true,
  ignore_errors=true, quote='')
""")

con.sql(r"""
create table obras as
select lic.*, m.m2, m.m2_contexto, m.tipo_obra, m.alcance,
  date_diff('day', cierre, adjudicacion) dias_cierre_adj,
  uf.valor uf_dia,
  monto_adj / uf.valor uf_total,
  monto_adj / uf.valor / m.m2 uf_m2,
  regexp_replace(split_part(ruts, '|', 1), '[^0-9kK-]', '', 'g') rut_limpio,
  sii.tramo,
  case when sii.tramo between 2 and 4 then 'micro' when sii.tramo between 5 and 7 then 'pequeña'
       when sii.tramo between 8 and 9 then 'mediana' when sii.tramo between 10 and 13 then 'grande'
       when sii.tramo = 1 then 'sin ventas informadas' else 'sin dato SII' end tamano
from lic join m using (codigo)
left join uf on uf.fecha = cast(lic.adjudicacion as date)
left join sii on sii.rut = split_part(regexp_replace(split_part(ruts, '|', 1), '[^0-9kK-]', '', 'g'), '-', 1)
""")
con.sql(f"copy obras to '{out}/obras_m2_todas.csv' (header, delimiter ';')")

# Muestra válida para KPI: adjudicadas en CLP, un proveedor, fechas y montos coherentes
con.sql("""
create table val as select *, case when tamano in ('micro','pequeña','mediana') then 'pyme'
  when tamano='grande' then 'grande' else 'sin dato' end grupo
from obras
where estado ilike 'adjudicada' and moneda ilike '%peso%' and ruts not like '%|%'
  and monto_adj > 0 and m2 between 15 and 60000 and uf_m2 between 0.5 and 300
  and dias_cierre_adj between 0 and 365 and year(adjudicacion) in (2024, 2025)
""")
con.sql(f"copy val to '{out}/obras_m2_validas.csv' (header, delimiter ';')")

for dim in ["tipo_obra, alcance", "tipo_obra, grupo", "tipo_obra, alcance, grupo", "tipo_obra, tamano"]:
    print("\n##", dim)
    con.sql(f"""select {dim}, count(*) n,
      round(median(uf_m2),1) uf_m2_med, round(quantile_cont(uf_m2,0.25),1) uf_p25, round(quantile_cont(uf_m2,0.75),1) uf_p75,
      round(median(dias_cierre_adj),0) dias_med, round(quantile_cont(dias_cierre_adj,0.25),0) d_p25, round(quantile_cont(dias_cierre_adj,0.75),0) d_p75,
      round(median(dias_cierre_adj*1000.0/m2),1) dias_x1000m2_med,
      round(median(oferentes),0) ofer_med, round(median(m2),0) m2_med, round(median(uf_total),0) uf_total_med
      from val group by all order by all""").show(max_width=400, max_rows=100)
print(con.sql("select count(*) from lic").fetchall(), con.sql("select count(*) from m").fetchall(), con.sql("select count(*) from val").fetchall())
