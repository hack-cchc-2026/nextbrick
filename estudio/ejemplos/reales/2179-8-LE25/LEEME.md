# 2179-8-LE25 · SUMINISTRO E INSTALACION EQUIPOS AIRE ACONDICIONAD



- **Organismo:** CORP ADMINISTRATIVA DEL PODER JUDICIAL (Corp. Adm. del Poder Judicial - Temuco), Temuco, Región de la Araucanía.
- **Tipo:** LE · moneda Peso Chileno · 7 líneas · monto estimado total $12.300.000 (no visible en la ficha).
- **Fechas:** publicada 2025-05-15, cierre 2025-05-28, adjudicada 2025-06-18.
- **Adjudicado (suma de líneas, datos abiertos):** CAFAS SPA $13.546.928.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2179-8-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2025-5.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-5.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (1), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-cafas-spa.xlsx` | CAFAS SPA (76.591.835-9) | 7/7 | $13.546.928 | adjudicada en 7 líneas | no probada |
| `cot-2-construccion-servicios-integ.csv` | CONSTRUCCIÓN, SERVICIOS INTEGRALES, INGENIERÍA Y CONSULTORÍA OPPORTUNI (76.891.489-3) | 7/7 | $19.500.000 | total 1.36x la mediana de las ofertas completas | no probada |
| `cot-3-constructora-socomel-spa.xlsx` | CONSTRUCTORA SOCOMEL SPA (76.915.810-3) | 7/7 | $17.651.868 | sin nada llamativo frente a los demás | no probada |
| `cot-4-mundo-servi-ingenieria-y-man.csv` | MUNDO SERVI INGENIERÍA Y MANTENCIÓN LIMITADA (77.120.379-5) | 7/7 | $14.797.000 | sin nada llamativo frente a los demás | no probada |
| `cot-5-oferente-persona-natural-1.xlsx` | Oferente persona natural 1 (XX.XXX.XXX-X) | 7/7 | $11.937.000 | sin nada llamativo frente a los demás | no probada |
| `cot-6-servicios-industriales-spa.csv` | SERVICIOS INDUSTRIALES SPA (76.536.974-6) | 7/7 | $13.894.220 | sin nada llamativo frente a los demás | no probada |
