# 2179-32-LE24 · SUMINISTRO E INSTALACION EQUIPOS AIRE ACONDICIONAD



- **Organismo:** CORP ADMINISTRATIVA DEL PODER JUDICIAL (Corp. Adm. del Poder Judicial - Temuco), Temuco, Región de la Araucanía.
- **Tipo:** LE · moneda Peso Chileno · 9 líneas · monto estimado total $17.200.000 (no visible en la ficha).
- **Fechas:** publicada 2024-10-08, cierre 2024-10-18, adjudicada 2024-10-30.
- **Adjudicado (suma de líneas, datos abiertos):** BIKE RED MACHINE SPA $10.873.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2179-32-LE24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2024-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-10.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (2), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-bike-red-machine-spa.xlsx` | BIKE RED MACHINE SPA (76.856.309-8) | 9/9 | $10.873.000 | total 0.56x la mediana de las ofertas completas; adjudicada en 9 líneas | no probada |
| `cot-2-cafas-spa.csv` | CAFAS SPA (76.591.835-9) | 9/9 | $17.119.620 | sin nada llamativo frente a los demás | no probada |
| `cot-3-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 9/9 | $22.716.000 | sin nada llamativo frente a los demás | no probada |
| `cot-4-empresa-individual-2.csv` | Empresa individual 2 (XX.XXX.XXX-X) | 9/9 | $19.442.775 | sin nada llamativo frente a los demás | no probada |
| `cot-5-ingenieria-en-gas-y-electric.xlsx` | INGENIERIA EN GAS Y ELECTRICIDAD LIMITADA (76.041.149-3) | 9/9 | $25.200.000 | total 1.30x la mediana de las ofertas completas | no probada |
| `cot-6-sociedad-procesadora-de-part.csv` | SOCIEDAD PROCESADORA DE PARTES Y PIEZAS LIMITADA (76.178.855-8) | 9/9 | $20.613.020 | sin nada llamativo frente a los demás | no probada |
| `cot-7-climatizacion-atmosfera-zero.xlsx` | climatizacion atmosfera zero (76.406.777-0) | 9/9 | $16.942.030 | sin nada llamativo frente a los demás | no probada |
