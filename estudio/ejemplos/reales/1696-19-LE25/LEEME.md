# 1696-19-LE25 · Mejoramientos y reparaciones menores en diferentes unidades Judiares de la Jurisdicción de Arica

Mejoramientos y reparaciones menores en unidades judiciales de Arica (Corporación Administrativa del Poder Judicial): rejillas de acero, rejas de calabozos, cierre perimetral, cubierta de techo, cielo falso e iluminación. 12 partidas globales.

- **Organismo:** CORP ADMINISTRATIVA DEL PODER JUDICIAL (Corp. Adm. del Poder Judicial - Arica), Arica, Región de Arica y Parinacota.
- **Tipo:** LE · moneda Peso Chileno · 12 líneas · monto estimado total $30.000.000 (no visible en la ficha).
- **Fechas:** publicada 2025-06-24, cierre 2025-07-04, adjudicada 2025-08-11.
- **Adjudicado (suma de líneas, datos abiertos):** Empresa individual 1 $20.883.500; CONSTRUCTORA BRACA SPA $1.290.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1696-19-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-6.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-6.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (1).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-constructora-braca-spa.xlsx` | CONSTRUCTORA BRACA SPA (78.044.245-K) | 10/12 | $18.554.425 | sí | Oferta solo 10 de 12 partidas (omite 2) y aun así le adjudicaron 2 líneas. Caso real de omisión. | leyó 10 de 10; hallazgos al subir: codigo_dudoso 1, omision 2 |
| `cot-2-empresa-individual-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 12/12 | $22.773.500 | sí | Adjudicada en 10 líneas. Completa. | leyó 12 de 12; hallazgos al subir: codigo_dudoso 1 |
| `cot-3-ingenieria-y-construccion-co.xlsx` | INGENIERIA Y CONSTRUCCION CONTEC SPA (76.101.526-5) | 12/12 | $25.199.900 | no | Completa, la más cara (5 % sobre la mediana). | leyó 12 de 12; hallazgos al subir: codigo_dudoso 1 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 11 partidas agregadas. Itemizado: 11 partidas, 1 dudosas. Hallazgos vigentes al final: 6 (codigo_dudoso: 4, omision: 2). Detalle en `resultado.json`.
