# 1237849-9-LR25 · CONSTRUCCIÓN Y HABILITACIÓN DE CENTROS COMUNITARIO



- **Organismo:** CORPORACION MUNICIPAL DE FOMENTO AL DESARROLLO COMUNAL Y PRODUCTIVO DE LA FLORIDA (CORPORACION MUNICIPAL DE FOMENTO AL DESARROLLO COMUNAL Y PRODUCTIVO DE LA FLORIDA), La Florida, Región Metropolitana de Santiago.
- **Tipo:** LR · moneda Peso Chileno · 6 líneas · monto estimado total $835.016.175 (no visible en la ficha).
- **Fechas:** publicada 2025-07-30, cierre 2025-09-01, adjudicada 2025-09-10.
- **Adjudicado (suma de líneas, datos abiertos):** CVC APLICACIONES TECNOLÓGICAS S.A. $700.800.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1237849-9-LR25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-7.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-7.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (0).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-cvc-aplicaciones-tecnologica.xlsx` | CVC APLICACIONES TECNOLÓGICAS S.A. (76.142.619-2) | 6/6 | $700.800.000 | sí |  | leyó 6 de 6; hallazgos al subir: codigo_dudoso 6 |
| `cot-2-landspace-spa.csv` | LANDSPACE SPA (76.347.859-9) | 6/6 | $676.576.008 | no |  | leyó 6 de 6; hallazgos al subir: codigo_dudoso 6 |
| `cot-3-lexa-maestranza-spa.xlsx` | LEXA MAESTRANZA SPA (77.024.268-1) | 6/6 | $701.694.265 | no |  | leyó 6 de 6; hallazgos al subir: codigo_dudoso 6 |
| `cot-4-simati-ingenieria-y-construc.csv` | SIMATI INGENIERÍA Y CONSTRUCCIÓN SPA (77.822.818-1) | 6/6 | $690.000.000 | no |  | leyó 6 de 6; hallazgos al subir: codigo_dudoso 6 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: no se pudo importar (HTTP 422). Itemizado: 0 partidas, 6 dudosas. Hallazgos vigentes al final: 30 (codigo_dudoso: 30). Detalle en `resultado.json`.
