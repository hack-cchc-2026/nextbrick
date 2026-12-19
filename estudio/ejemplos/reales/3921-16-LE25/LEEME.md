# 3921-16-LE25 · MEJORAMIENTO INFRAESTRUCTURA CENTRO DE SALUD DSM V

Mejoramiento de infraestructura en tres centros de salud de Villarrica (esterilización, puertas, ventanas, baños, luminarias), una línea global por centro. 4 ofertas completas a ±10 % de la mediana.

- **Organismo:** I MUNICIPALIDAD DE VILLARRICA (salud), Villarrica, Región de la Araucanía.
- **Tipo:** LE · moneda Peso Chileno · 3 líneas · monto estimado total $45.367.209 (publicado).
- **Fechas:** publicada 2025-05-23, cierre 2025-06-06, adjudicada 2025-06-24.
- **Adjudicado (suma de líneas, datos abiertos):** CONSTRUCTORA MENDOZA SPA $18.436.938; Oferente persona natural 1 $18.294.662.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=3921-16-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-5.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-5.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas individuales (E.I.R.L. o razón social con nombre de persona) van anonimizados (1); los correos y teléfonos en textos libres se reemplazan.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion4.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-constructora-mendoza-spa.xlsx` | CONSTRUCTORA MENDOZA SPA (77.984.358-0) | 3/3 | $34.455.198 | sí | Total 1.01x la mediana de las completas; adjudicada en 1 línea(s). | leyó 3 de 3; hallazgos al subir: ninguno |
| `cot-2-persona-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 3/3 | $37.701.898 | sí | Total 1.10x la mediana de las completas; adjudicada en 2 línea(s). | leyó 3 de 3; hallazgos al subir: ninguno |
| `cot-3-sau-construcciones-spa.xlsx` | SAU CONSTRUCCIONES SPA (76.713.982-9) | 3/3 | $34.053.540 | no | Total 0.99x la mediana de las completas. | leyó 3 de 3; hallazgos al subir: ninguno |
| `cot-4-zconstrucciones-spa.csv` | ZCONSTRUCCIONES SPA (77.810.196-3) | 3/3 | $33.743.040 | no | Total 0.99x la mediana de las completas. | leyó 3 de 3; hallazgos al subir: ninguno |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 3 partidas agregadas. Itemizado: 3 partidas, 0 dudosas. Hallazgos vigentes al final: 0 (ninguno). Detalle en `resultado.json`.
