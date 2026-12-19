# 630424-8-LE25 · SUMINISTRO REPARACION Y MATENCION DE CALDERAS

Reparación y mantención de calderas (leña y petróleo) con red de radiadores en escuelas de Lago Ranco. Una empresa pone $1 en todas las líneas y otra en varias: en el portal el precio real va en el formulario adjunto. Buen caso para «precio simbólico o no informado». Las tres quedaron adjudicadas (contrato de suministro).

- **Organismo:** I MUNICIPALIDAD DE LAGO RANCO (adquisiciones daem II), Lago Ranco, Región de Los Ríos.
- **Tipo:** LE · moneda Peso Chileno · 7 líneas · monto estimado total $62.000.000 (no visible en la ficha).
- **Fechas:** publicada 2025-02-04, cierre 2025-02-14, adjudicada 2025-03-04.
- **Adjudicado (suma de líneas, datos abiertos):** Oferente persona natural 1 $9.705.885; INVERSIONES 2EM SPA $4.915.967; SURCLIMA SPA $7.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=630424-8-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-2.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-2.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas individuales (E.I.R.L. o razón social con nombre de persona) van anonimizados (1); los correos y teléfonos en textos libres se reemplazan.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion4.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-inversiones-2em-spa.xlsx` | INVERSIONES 2EM SPA (77.325.183-5) | 7/7 | $4.915.967 | sí | Total 1.00x la mediana de las completas; adjudicada en 7 línea(s). | leyó 7 de 7; hallazgos al subir: codigo_dudoso 2 |
| `cot-2-persona-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 7/7 | $9.705.885 | sí | Total 1.97x la mediana de las completas; línea 1 a 1386555.00x la mediana de esa línea; adjudicada en 7 línea(s). | leyó 7 de 7; hallazgos al subir: codigo_dudoso 2 |
| `cot-3-surclima-spa.xlsx` | SURCLIMA SPA (76.599.177-3) | 7/7 | $7 | sí | Total 0.00x la mediana de las completas; línea 3 a 0.00x la mediana de esa línea; adjudicada en 7 línea(s). | leyó 7 de 7; hallazgos al subir: codigo_dudoso 2 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 5 partidas agregadas. Itemizado: 5 partidas, 2 dudosas. Hallazgos vigentes al final: 8 (codigo_dudoso: 8). Detalle en `resultado.json`.
