# 1969-59-LE24 · MATERIALES PARA REPARACION DE MURO PERIMETRAL POR DAÑOS DE TEMPORAL GENDARMERIA DE CHILE- CDP LEBU - Readjudicada en Id 1969-59-R124



- **Organismo:** DIRECCION GENERAL DE GENDARMERIA DE CHIL (Región del Bio Bío), Santiago Centro, Región del Biobío.
- **Tipo:** LE · moneda Peso Chileno · 32 líneas · monto estimado total $28.900.000 (no visible en la ficha).
- **Fechas:** publicada 2024-10-29, cierre 2024-11-14, adjudicada 2024-12-06.
- **Adjudicado (suma de líneas, datos abiertos):** INVERSIONES IMFA SPA $17.657.015; INVERSIONES VIALPA LIMITADA $157.140.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1969-59-LE24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2024-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-10.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (2), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-electrocom-s-a.xlsx` | ELECTROCOM S A (96.355.000-6) | 16/32 | $10.358.914 | oferta 16 de 32 líneas (omite el resto); 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L17 0.2x) | no probada |
| `cot-2-empresa-individual-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 32/32 | $8.055.880 | total 0.38x la mediana de las ofertas completas; 4 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L1 0.1x, L4 0.1x, L11 3.7x) | no probada |
| `cot-3-ferreteria-coronel-spa.xlsx` | FERRETERIA CORONEL SPA (76.196.593-k) | 18/32 | $1.369.900 | oferta 18 de 32 líneas (omite el resto) | no probada |
| `cot-4-importadora-hevia-spa.csv` | IMPORTADORA HEVIA SPA (76.872.717-1) | 1/32 | $17.817.408 | oferta 1 de 32 líneas (omite el resto) | no probada |
| `cot-5-importadora-y-comercializado.xlsx` | IMPORTADORA Y COMERCIALIZADORA VOLCAN LIMITADA (77.603.168-2) | 32/32 | $25.302.520 | 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L23 0.3x) | no probada |
| `cot-6-inversiones-imfa-spa.csv` | INVERSIONES IMFA SPA (77.695.701-1) | 32/32 | $17.912.645 | 4 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L28 0.2x, L31 3.9x, L11 3.4x); adjudicada en 30 líneas | no probada |
| `cot-7-inversiones-vialpa-limitada.xlsx` | INVERSIONES VIALPA LIMITADA (77.429.657-3) | 8/32 | $23.327.210 | oferta 8 de 32 líneas (omite el resto); adjudicada en 2 líneas | no probada |
| `cot-8-mosil-limitada.csv` | MOSIL LIMITADA (76.722.635-7) | 32/32 | $24.282.180 | 3 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L31 0.2x, L14 0.3x, L28 0.3x) | no probada |
| `cot-9-oferente-persona-natural-1.xlsx` | Oferente persona natural 1 (XX.XXX.XXX-X) | 31/32 | $16.468.895 | oferta 31 de 32 líneas (omite el resto); 2 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L9 3.2x, L29 3.1x) | no probada |
| `cot-10-punto-constructor-spa.csv` | PUNTO CONSTRUCTOR SPA (77.976.547-4) | 32/32 | $15.893.800 | 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L31 0.2x) | no probada |
| `cot-11-sociedad-comercial-y-de-serv.xlsx` | SOCIEDAD COMERCIAL Y DE SERVICIOS YEVENES SPA (76.791.842-9) | 32/32 | $1.532.810.985 | total 72.65x la mediana de las ofertas completas; 24 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L9 99.2x, L4 93.2x, L20 55.1x) | no probada |
