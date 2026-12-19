# Obra base REAL · Materiales de construcción CET · Copiapó (1173453-11-L124)

Obra base de la demo (id fijo `base-materiales-cet-copiapo`, `origen: ejemplo`). «Limpiar demo» la
deja con sus 5 cotizaciones, sin decisiones ni adjudicación, y nunca la borra.

## Qué es real (con fuente)

- Licitación **1173453-11-L124**, «Adquisición de materiales de construcción para el C.E.T. del
  C.C.P. de Copiapó», Gendarmería de Chile (CET Cerrado CCP Copiapó), Región de Atacama.
  Publicada el 08-11-2024 y adjudicada el 23-12-2024. Monto estimado $4.473.337 (publicado).
- Ficha: <https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1173453-11-L124>
- Datos abiertos de ChileCompra, archivo `lic_2024-11.csv` de
  <https://transparenciachc.blob.core.windows.net/lic-da/2024-11.zip>, **accedido el 19-12-2026**.
- Las 38 líneas (descripción, unidad, cantidad) y, por oferente, la cantidad y el precio
  unitario de cada línea. Ningún número cambiado.
- 5 oferentes: Alma Inversiones SpA (38/38, $3.583.184), Delmar Chile SpA (38/38, $2.973.348,
  adjudicada en 17 líneas), «Empresa individual 1» (38/38, adjudicada en 6), «Empresa individual
  2» (38/38) y Harro Ingeniería & Consultores Ltda. (28/38, adjudicada en 15).

## Qué es nuestro

- El nombre corto de la obra y el formato de los archivos de oferta (xlsx/csv alternados). Los
  archivos están en [`../../reales/1173453-11-L124/`](../../reales/1173453-11-L124/) (con su LEEME).
- Anonimizado: las 2 empresas individuales van como «Empresa individual N», sin RUT ni texto
  libre. No hay correos ni teléfonos.

## Lo que dicen los Brickies (backend en memoria, después de restaurar el respaldo)

| Brickie | Hallazgos | Qué |
|---|---|---|
| Compi | 10 | Omisiones reales: Harro no oferta 10 de las 38 líneas. |
| Billi | 11 | Precios a 3 veces o más (o un tercio o menos) de la mediana de los demás: las empresas individuales en las líneas 18, 24, 25, 32 y 33; Alma y Delmar en la 7; Harro en la 34. |
| Uni, Archi | 0 | Todas las líneas se emparejan por ítem; no hay historial de proveedores. |
| Dell | recomienda | Primero Delmar Chile, la que más líneas se adjudicó. |

Se regenera con `uv run python scripts/generar_obras_base.py`.
