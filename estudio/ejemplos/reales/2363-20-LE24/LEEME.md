# 2363-20-LE24 · SERVICIO DE REPARACIONES  MANTENIMIENTOS Y MEJORA

Reparaciones y mantenimiento de edificios municipales de Punta Arenas en 4 líneas por especialidad (agua y gas, revestimientos y pintura, electricidad, cerrajería). Una oferta a $1 por línea y otra casi 3 veces la mediana.

- **Organismo:** I MUNICIPALIDAD DE PUNTA ARENAS (CEMENTERIO MUNICIPAL), Punta Arenas, Región de Magallanes y de la Antártica.
- **Tipo:** LE · moneda Peso Chileno · 4 líneas · monto estimado total $20.000.000 (no visible en la ficha).
- **Fechas:** publicada 2024-10-10, cierre 2024-10-21, adjudicada 2024-11-15.
- **Adjudicado (suma de líneas, datos abiertos):** CONSTRUCTORA IMPERIO SPA $4.584.450.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2363-20-LE24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-10.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas individuales (E.I.R.L. o razón social con nombre de persona) van anonimizados (2); los correos y teléfonos en textos libres se reemplazan.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion4.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-constructora-imperio-spa.xlsx` | CONSTRUCTORA IMPERIO SPA (77.722.383-6) | 4/4 | $4.584.450 | sí | Total 0.96x la mediana de las completas; adjudicada en 4 línea(s). | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-2-persona-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 4/4 | $13.532.270 | no | Total 2.83x la mediana de las completas; línea 3 a 4.12x la mediana de esa línea. | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-3-persona-2.xlsx` | Oferente persona natural 2 (XX.XXX.XXX-X) | 4/4 | $4.995.000 | no | Total 1.04x la mediana de las completas. | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-4-r-a-ingenieria-spa.csv` | R A INGENIERIA SPA (76.803.242-4) | 4/4 | $4 | no | Total 0.00x la mediana de las completas; línea 4 a 0.00x la mediana de esa línea. | leyó 4 de 4; hallazgos al subir: ninguno |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 4 partidas agregadas. Itemizado: 4 partidas, 0 dudosas. Hallazgos vigentes al final: 0 (ninguno). Detalle en `resultado.json`.
