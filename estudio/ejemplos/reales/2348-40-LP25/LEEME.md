# 2348-40-LP25 · CONTRATACION DIVERSOS SERVICIOS Y SUMINISTROS

Contratación de servicios y suministros diversos (luminarias, circuitos eléctricos, cerrajería, aire acondicionado, bajadas de agua) en Punta Arenas. Cantidades reales (13, 56, 22…). Dos oferentes ponen $1 de P.U.: el precio está en el anexo; el tercero sí declara P.U. pero solo en 2 líneas.

- **Organismo:** I MUNICIPALIDAD DE PUNTA ARENAS (Dirección de Administración y Finanzas), Punta Arenas, Región de Magallanes y de la Antártica.
- **Tipo:** LP · moneda Peso Chileno · 6 líneas · monto estimado total $150.000.000 (publicado).
- **Fechas:** publicada 2025-09-25, cierre 2025-10-17, adjudicada 2025-12-11.
- **Adjudicado (suma de líneas, datos abiertos):** HYC PATAGONIA GROUP SPA $162.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2348-40-LP25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-9.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-9.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas individuales (E.I.R.L. o razón social con nombre de persona) van anonimizados (1); los correos y teléfonos en textos libres se reemplazan.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion4.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-eirl-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 6/6 | $162 | no | Total 1.00x la mediana de las completas. | leyó 6 de 6; hallazgos al subir: ninguno |
| `cot-2-hyc-patagonia-group-spa.csv` | HYC PATAGONIA GROUP SPA (77.994.559-6) | 6/6 | $162 | sí | Total 1.00x la mediana de las completas; adjudicada en 6 línea(s). | leyó 6 de 6; hallazgos al subir: ninguno |
| `cot-3-soluciones-integrales-spynet.xlsx` | SOLUCIONES INTEGRALES SPYNET SPA (76.998.306-6) | 2/6 | $5.094.691 | no | Oferta 2 de 6 líneas; línea 2 a 79691.00x la mediana de esa línea. | leyó 2 de 2; hallazgos al subir: omision 4 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 6 partidas agregadas. Itemizado: 6 partidas, 0 dudosas. Hallazgos vigentes al final: 4 (omision: 4). Detalle en `resultado.json`.
