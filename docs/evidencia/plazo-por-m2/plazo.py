"""Días de plazo por cada 100 m², desde la salida de kpi.py.

Uso: python -I plazo.py <dir_mp>
Lee raw/obras_*.parquet (plazo del contrato) y salida/obras_m2_validas.csv (m², tipo de obra, tamaño SII).
Escribe dias-por-m2-mercado-publico-2024-2025.csv (sin RUT ni nombres de proveedores).
"""
import sys, pathlib
import duckdb

base = pathlib.Path(sys.argv[1])
duckdb.sql(f"""create table r as select distinct on (CodigoExterno) CodigoExterno codigo,
  try_cast(TiempoDuracionContrato as double) t, UnidadTiempoDuracionContrato u
  from read_parquet('{base}/raw/obras_*.parquet', union_by_name=true)""")
duckdb.sql(f"create table k as select * from read_csv('{base}/salida/obras_m2_validas.csv', delim=';', header=true)")
# Unidad 2 = días, 4 = meses (×30)
duckdb.sql("""create table v as select k.*, case when u='2' then t when u='4' then t*30 end dias
  from k join r using (codigo)""")
duckdb.sql("create table w as select *, dias/m2*100 d100 from v where dias between 7 and 730 and m2 > 0")
print(duckdb.sql("""select tipo_obra, grupo, count(*) n, round(median(d100),1) dias_por_100m2,
  median(dias) plazo_dias, median(m2) m2 from w group by all order by all"""))
duckdb.sql(f"""copy (select codigo, link,
  nombre, tipo_obra, alcance, grupo, tamano, m2, dias plazo_dias, round(d100,2) dias_por_100m2,
  round(m2/dias,2) m2_por_dia, uf_m2 from w order by tipo_obra, alcance)
  to '{base}/dias-por-m2-mercado-publico-2024-2025.csv' (header, delimiter ';')""")
