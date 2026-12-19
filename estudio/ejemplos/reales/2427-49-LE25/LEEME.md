# 2427-49-LE25 · ADQUISICIÓN MATERIALES DE CONSTRUCCIÓN



- **Organismo:** I MUNICIPALIDAD DE VALPARAISO (ABASTECIMIENTO), Valparaíso, Región de Valparaíso.
- **Tipo:** LE · moneda Peso Chileno · 48 líneas · monto estimado total $32.011.270 (publicado).
- **Fechas:** publicada 2025-05-29, cierre 2025-06-09, adjudicada 2025-08-13.
- **Adjudicado (suma de líneas, datos abiertos):** 4MED SPA $17.190.000; COMERCIAL CARTAGENA SPA $3.421.805.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2427-49-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-5.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-5.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (2).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-4med-spa.xlsx` | 4MED SPA (77.153.112-1) | 48/48 | $21.762.950 | sí |  | leyó 48 de 48; hallazgos al subir: ninguno |
| `cot-2-comercial-cartagena-spa.csv` | COMERCIAL CARTAGENA SPA (76.878.023-4) | 48/48 | $23.432.054 | sí |  | leyó 48 de 48; hallazgos al subir: ninguno |
| `cot-3-comercializadora-servicios-l.xlsx` | COMERCIALIZADORA SERVICIOS LYG SPA (77.619.825-0) | 41/48 | $33.711.500 | no |  | leyó 41 de 41; hallazgos al subir: omision 7 |
| `cot-4-em-co-spa.csv` | EM-CO SPA (76.579.017-4) | 48/48 | $24.599.870 | no |  | leyó 48 de 48; hallazgos al subir: ninguno |
| `cot-5-inversiones-sur-limitada.xlsx` | INVERSIONES SUR LIMITADA (78.043.535-6) | 48/48 | $24.804.928 | no |  | leyó 48 de 48; hallazgos al subir: ninguno |
| `cot-6-oferente-persona-natural-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 48/48 | $25.924.500 | no |  | no probada |
| `cot-7-oferente-persona-natural-2.xlsx` | Oferente persona natural 2 (XX.XXX.XXX-X) | 48/48 | $23.616.099 | no |  | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 48 partidas agregadas. Itemizado: 48 partidas, 0 dudosas. Hallazgos vigentes al final: 8 (iva_o_moneda: 1, omision: 7). Detalle en `resultado.json`.
