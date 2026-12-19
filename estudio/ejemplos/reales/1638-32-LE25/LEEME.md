# 1638-32-LE25 · ADQUISICION DE MATERIALES PARA PROGRAMA  MEJORAMIENTO QUINTA LOS CHAÑARES SM 1112

Materiales para el mejoramiento de la Quinta Los Chañares (Diego de Almagro): maderas, fijaciones, cintas, 32 líneas. Tres ofertas con totales de $2,3 a $19 millones por confusiones de unidad.

- **Organismo:** ILUSTRE MUNICIPALIDAD DE DIEGO DE ALMAGRO (Municipio), Diego De Almagro, Región de Atacama.
- **Tipo:** LE · moneda Peso Chileno · 32 líneas · monto estimado total $11.645.640 (publicado).
- **Fechas:** publicada 2025-04-22, cierre 2025-05-05, adjudicada 2025-05-09.
- **Adjudicado (suma de líneas, datos abiertos):** SOCIEDAD EDOMAC SPA $9.783.907.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1638-32-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-4.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-4.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (0).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-construcciones-y-servicios-l.xlsx` | CONSTRUCCIONES Y SERVICIOS LYG SPA (77.290.971-3) | 31/32 | $2.266.120 | no | Omite 1 línea. Cinta aisladora a $15.300 la unidad (65x la más barata). | leyó 31 de 31; hallazgos al subir: iva_o_moneda 1, codigo_dudoso 1, omision 1 |
| `cot-2-ivial-servicios-y-desarrollo.csv` | IVIAL SERVICIOS Y DESARROLLO SPA (76.623.919-6) | 32/32 | $19.005.231 | no | Total $19 millones, el doble de la adjudicada: en la línea 10 (tornillos) cobra $2.750 cuando los demás cobran ~$45; su texto dice «precio por» caja. Caso de unidad mal interpretada. | leyó 32 de 32; hallazgos al subir: iva_o_moneda 1, codigo_dudoso 1 |
| `cot-3-sociedad-edomac-spa.xlsx` | SOCIEDAD EDOMAC SPA (77.210.145-7) | 32/32 | $9.783.907 | sí | Adjudicada en las 32 líneas. | leyó 32 de 32; hallazgos al subir: iva_o_moneda 1, codigo_dudoso 1 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 31 partidas agregadas. Itemizado: 31 partidas, 1 dudosas. Hallazgos vigentes al final: 8 (iva_o_moneda: 3, codigo_dudoso: 4, omision: 1). Detalle en `resultado.json`.
