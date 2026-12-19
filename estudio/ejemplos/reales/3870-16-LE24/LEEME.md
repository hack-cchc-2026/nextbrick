# 3870-16-LE24 · Mantención reparación y mejoramiento de infraestructura en distintos tres establecimientos educacionales

Mejoramiento de sistema eléctrico y climatización en tres escuelas de Pemuco, una línea global por escuela. Dos ofertas a ±1 %.

- **Organismo:** I MUNICIPALIDAD DE PEMUCO (Educación), Pemuco, Región del Ñuble.
- **Tipo:** LE · moneda Peso Chileno · 3 líneas · monto estimado total $11.108.580 (publicado).
- **Fechas:** publicada 2024-10-04, cierre 2024-10-14, adjudicada 2024-12-31.
- **Adjudicado (suma de líneas, datos abiertos):** CONSTRUCTORA MACRID SPA $9.328.944.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=3870-16-LE24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-10.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas individuales (E.I.R.L. o razón social con nombre de persona) van anonimizados (0); los correos y teléfonos en textos libres se reemplazan.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion4.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-constructora-macrid-spa.xlsx` | CONSTRUCTORA MACRID SPA (77.056.293-7) | 3/3 | $9.328.944 | sí | Total 1.01x la mediana de las completas; adjudicada en 3 línea(s). | leyó 3 de 3; hallazgos al subir: ninguno |
| `cot-2-ingenieria-y-construcciones-.csv` | INGENIERÍA Y CONSTRUCCIONES LZ SPA (76.954.972-2) | 3/3 | $9.180.000 | no | Total 0.99x la mediana de las completas. | leyó 3 de 3; hallazgos al subir: ninguno |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 3 partidas agregadas. Itemizado: 3 partidas, 0 dudosas. Hallazgos vigentes al final: 0 (ninguno). Detalle en `resultado.json`.
