# 1213444-22-LP25 · SERVICIOS DE REMODELACIÓN DE CENTROS DE SALUD

Remodelación de baños y recintos en centros de salud de San Fernando (corporación municipal), 4 líneas de $48 a $80 millones en total.

- **Organismo:** CORP MUNICIPAL SAN FERNANDO PARA LA ATENCION MENORES Y LAS A DE E Y S (Adquisiciones), San Fernando, Región del Libertador General Bernardo O´Higgins.
- **Tipo:** LP · moneda Peso Chileno · 4 líneas · monto estimado total $80.300.000 (no visible en la ficha).
- **Fechas:** publicada 2025-07-22, cierre 2025-08-06, adjudicada 2025-08-19.
- **Adjudicado (suma de líneas, datos abiertos):** CONSTRUCCIONES MAGRACATA SPA $60.491.608.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1213444-22-LP25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-7.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-7.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (0).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-construcciones-magracata-spa.xlsx` | CONSTRUCCIONES MAGRACATA SPA (78.079.953-6) | 4/4 | $60.491.608 | sí | Adjudicada en las 4 líneas. | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-2-gonzalez-y-h-construcciones-.csv` | GONZÁLEZ Y H. CONSTRUCCIONES SPA (77.937.536-6) | 4/4 | $66.008.348 | no | Completa, 9 % sobre la adjudicada. | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-3-ingenieria-y-construccion-vi.xlsx` | INGENIERIA Y CONSTRUCCION VILLALEN LIMITADA (76.710.194-5) | 2/4 | $48.927.026 | no | Solo 2 de 4 líneas. | leyó 2 de 2; hallazgos al subir: omision 2 |
| `cot-4-tbr-construciones-spa.csv` | TBR CONSTRUCIONES SPA (78.040.474-4) | 4/4 | $79.813.396 | no | La más cara: 1,2x a 1,35x en todas las líneas. | leyó 4 de 4; hallazgos al subir: ninguno |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 4 partidas agregadas. Itemizado: 4 partidas, 0 dudosas. Hallazgos vigentes al final: 2 (omision: 2). Detalle en `resultado.json`.
