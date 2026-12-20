import duckdb,sys
src,dst=sys.argv[1],sys.argv[2]
duckdb.sql(f"""copy (select * from read_csv('{src}', delim=';', header=true, all_varchar=true, quote='"', escape='"',
  ignore_errors=true, strict_mode=false, max_line_size=20000000)
  where Obras='2' or Rubro1 ilike 'SERVICIOS DE CONSTRUCCI%') to '{dst}' (format parquet)""")
print(duckdb.sql(f"select count(*), count(distinct CodigoExterno) from '{dst}'").fetchall())
