# 691944-1-LE25 · Adquisición insumos eléctricos

Adquisición de insumos eléctricos (tubería EMT, cajas, barras de cobre, cables) de la Municipalidad de Curanilahue. 6 ofertas completas con dispersión de P.U. enorme (0,03x a 55x la mediana en alguna línea): bueno para precio fuera de rango entre oferentes.

- **Organismo:** I MUNICIPALIDAD DE CURANILAHUE (OBRAS), , Región del Biobío.
- **Tipo:** LE · moneda Peso Chileno · 68 líneas · monto estimado total $10.749.200 (publicado).
- **Fechas:** publicada 2025-01-27, cierre 2025-02-03, adjudicada 2025-02-07.
- **Adjudicado (suma de líneas, datos abiertos):** Oferente persona natural 1 $4.755.169.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=691944-1-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-1.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-1.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas individuales (E.I.R.L. o razón social con nombre de persona) van anonimizados (2); los correos y teléfonos en textos libres se reemplazan.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion4.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-construcciones-y-servicios-l.xlsx` | CONSTRUCCIONES Y SERVICIOS LYG SPA (77.290.971-3) | 68/68 | $10.679.045 | no | Total 1.51x la mediana de las completas; línea 25 a 42.67x la mediana de esa línea. | leyó 68 de 68; hallazgos al subir: omision 1 |
| `cot-2-eirl-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 68/68 | $8.335.371 | no | Total 1.17x la mediana de las completas; línea 24 a 2.24x la mediana de esa línea. | leyó 68 de 68; hallazgos al subir: omision 1 |
| `cot-3-inversiones-sur-limitada.xlsx` | INVERSIONES SUR LIMITADA (78.043.535-6) | 68/68 | $6.999.676 | no | Total 0.99x la mediana de las completas; línea 25 a 55.77x la mediana de esa línea. | leyó 68 de 68; hallazgos al subir: omision 1 |
| `cot-4-la-solucion-spa.csv` | LA SOLUCIÓN SPA (77.388.594-K) | 68/68 | $7.188.860 | no | Total 1.01x la mediana de las completas; línea 7 a 16.78x la mediana de esa línea. | leyó 68 de 68; hallazgos al subir: omision 1 |
| `cot-5-mosil-limitada.xlsx` | MOSIL LIMITADA (76.722.635-7) | 68/68 | $5.082.516 | no | Total 0.72x la mediana de las completas; línea 30 a 0.03x la mediana de esa línea. | leyó 68 de 68; hallazgos al subir: omision 1 |
| `cot-6-persona-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 68/68 | $4.755.169 | sí | Total 0.67x la mediana de las completas; línea 54 a 26.63x la mediana de esa línea; adjudicada en 68 línea(s). | leyó 68 de 68; hallazgos al subir: omision 1 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 68 partidas agregadas. Itemizado: 68 partidas, 0 dudosas. Hallazgos vigentes al final: 7 (iva_o_moneda: 1, omision: 6). Detalle en `resultado.json`.
