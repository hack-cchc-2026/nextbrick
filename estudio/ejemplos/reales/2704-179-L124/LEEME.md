# 2704-179-L124 · (SC 5369) Adquisición Materiales Eléctricos de Iluminación



- **Organismo:** UNIVERSIDAD DEL BIO BIO (Universidad del Bío-Bío - Campus Concepción), Las Condes, Región Metropolitana de Santiago.
- **Tipo:** L1 · moneda Peso Chileno · 11 líneas · monto estimado total $6.600.000 (publicado).
- **Fechas:** publicada 2024-11-14, cierre 2024-11-21, adjudicada 2024-12-13.
- **Adjudicado (suma de líneas, datos abiertos):** Oferente persona natural 2 $3.680.225.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2704-179-L124

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2024-11.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-11.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (2), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-comercial-electrica-spa.xlsx` | COMERCIAL ELECTRICA SPA (77.039.868-1) | 11/11 | $5.038.750 | sin nada llamativo frente a los demás | no probada |
| `cot-2-comercializadora-de-producto.csv` | COMERCIALIZADORA DE PRODUCTOS DE ILUMINACION ILUMINA LIMITADA (77.883.900-8) | 11/11 | $3.993.550 | sin nada llamativo frente a los demás | no probada |
| `cot-3-energon-spa.xlsx` | ENERGON SPA (76.651.965-2) | 11/11 | $4.046.480 | sin nada llamativo frente a los demás | no probada |
| `cot-4-importadora-cyl-limitada.csv` | IMPORTADORA CYL LIMITADA (77.556.038-K) | 11/11 | $5.921.000 | sin nada llamativo frente a los demás | no probada |
| `cot-5-la-solucion-spa.xlsx` | LA SOLUCIÓN SPA (77.388.594-K) | 11/11 | $5.935.375 | sin nada llamativo frente a los demás | no probada |
| `cot-6-oferente-persona-natural-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 11/11 | $5.533.075 | sin nada llamativo frente a los demás | no probada |
| `cot-7-oferente-persona-natural-2.xlsx` | Oferente persona natural 2 (XX.XXX.XXX-X) | 11/11 | $3.680.225 | total 0.71x la mediana de las ofertas completas; adjudicada en 11 líneas | no probada |
| `cot-8-siee-spa.csv` | SIEE SPA (77.059.383-2) | 11/11 | $5.343.950 | sin nada llamativo frente a los demás | no probada |
