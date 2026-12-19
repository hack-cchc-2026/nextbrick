# 1260687-19-LE24 · SERVICIO DE REPARACIONES CESFAM POZO ALMONTE PMI

Reparaciones en el CESFAM de Pozo Almonte (corporación municipal): reparación de muros, tratamiento ácido, nivelación, pintura y otras 12 partidas con unidad física. Tres constructoras; dos omiten una partida cada una.

- **Organismo:** CORP MUNICIPAL DE DESARROLLO SOCIAL DE POZO ALMONTE (ADQUISICIONES SALUD), Pozo Almonte, Región de Tarapacá.
- **Tipo:** LE · moneda Peso Chileno · 12 líneas · monto estimado total $7.679.362 (publicado).
- **Fechas:** publicada 2024-11-04, cierre 2024-11-14, adjudicada 2024-12-05.
- **Adjudicado (suma de líneas, datos abiertos):** JMC CONSTRUCCIONES Y SERVICIOS SPA $5.400.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1260687-19-LE24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-11.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-11.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (0).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-constructora-aspez-spa.xlsx` | CONSTRUCTORA ASPEZ SPA (77.996.725-5) | 11/12 | $6.445.000 | no | Omite 1 de 12 partidas. Línea 8 al doble de la mediana de las otras y línea 5 a 0,4x. | leyó 11 de 11; hallazgos al subir: codigo_dudoso 2, omision 1 |
| `cot-2-jmc-construcciones-y-servici.csv` | JMC CONSTRUCCIONES Y SERVICIOS SPA (77.436.513-3) | 11/12 | $5.400.000 | sí | Adjudicada en sus 11 líneas pese a omitir una; la más barata en total ($5,4 millones). | leyó 11 de 11; hallazgos al subir: codigo_dudoso 2, omision 1 |
| `cot-3-sociedad-de-inversiones-dihe.xlsx` | SOCIEDAD DE INVERSIONES DIHER SPA (77.324.269-0) | 12/12 | $6.820.995 | no | La única completa (12/12). Línea 5 a 3,3x la mediana: reparte distinto el costo entre partidas. | leyó 12 de 12; hallazgos al subir: codigo_dudoso 2 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 0 partidas agregadas. Itemizado: 10 partidas, 2 dudosas. Hallazgos vigentes al final: 10 (codigo_dudoso: 8, omision: 2). Detalle en `resultado.json`.
