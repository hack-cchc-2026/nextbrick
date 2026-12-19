# 2409-164-LE25 · SERVICIO DE SUMINISTRO E INSTALACIÓN DE AIRES ACONDICIONADOS PARA ESTABLECIMIENTOS EDUCACIONALES LOS ÁNGELES

Suministro e instalación de equipos de aire acondicionado en 9 escuelas de Los Ángeles, una línea global por escuela. 11 oferentes, 9 con oferta completa y totales parejos (0,6x a 1,3x la mediana). En la línea 8 tres ofertas cobran ~5 % de la mediana: sospecha de partida mal entendida.

- **Organismo:** I MUNICIPALIDAD DE LOS ANGELES (MUNICIPALIDAD DE LOS ANGELES - EDUCACION), Los Angeles, Región del Biobío.
- **Tipo:** LE · moneda Peso Chileno · 9 líneas · monto estimado total $55.000.000 (publicado).
- **Fechas:** publicada 2025-10-28, cierre 2025-11-07, adjudicada 2026-01-16.
- **Adjudicado (suma de líneas, datos abiertos):** COMERCIAL JBM SPA $20.100.000; Empresa individual 2 $9.944.000; GROUP ESPACIO CLIMA SPA $4.972.400.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2409-164-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-10.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas individuales (E.I.R.L. o razón social con nombre de persona) van anonimizados (3); los correos y teléfonos en textos libres se reemplazan.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion4.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-comercial-jbm-spa.xlsx` | COMERCIAL JBM SPA (77.703.393-K) | 9/9 | $38.285.000 | sí | Total 0.99x la mediana de las completas; adjudicada en 2 línea(s). | leyó 9 de 9; hallazgos al subir: ninguno |
| `cot-2-eirl-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 9/9 | $27.139.140 | no | Total 0.70x la mediana de las completas; línea 8 a 0.06x la mediana de esa línea. | leyó 9 de 9; hallazgos al subir: ninguno |
| `cot-3-eirl-2.xlsx` | Empresa individual 2 (XX.XXX.XXX-X) | 9/9 | $38.684.000 | sí | Total 1.00x la mediana de las completas; adjudicada en 5 línea(s). | leyó 9 de 9; hallazgos al subir: ninguno |
| `cot-4-group-espacio-clima-spa.csv` | GROUP ESPACIO CLIMA SPA (77.892.447-1) | 8/9 | $36.018.676 | sí | Oferta 8 de 9 líneas; adjudicada en 2 línea(s). | leyó 8 de 8; hallazgos al subir: omision 1 |
| `cot-5-h-y-p-refrigeracion-spa.xlsx` | H Y P REFRIGERACIÓN SPA (77.828.474-K) | 9/9 | $27.055.840 | no | Total 0.70x la mediana de las completas; línea 8 a 0.06x la mediana de esa línea. | leyó 9 de 9; hallazgos al subir: ninguno |
| `cot-6-ingenieria-y-construccion-pa.csv` | INGENIERIA Y CONSTRUCCION PASO DE PIEDRA LIMITADA (76.396.564-3) | 9/9 | $45.109.000 | no | Total 1.17x la mediana de las completas. | leyó 9 de 9; hallazgos al subir: ninguno |
| `cot-7-persona-1.xlsx` | Oferente persona natural 1 (XX.XXX.XXX-X) | 9/9 | $40.400.000 | no | Total 1.04x la mediana de las completas. | leyó 9 de 9; hallazgos al subir: ninguno |
| `cot-8-pellet-energy-spa.csv` | PELLET ENERGY SPA (76.838.249-2) | 8/9 | $39.522.000 | no | Oferta 8 de 9 líneas. | leyó 8 de 8; hallazgos al subir: omision 1 |
| `cot-9-servicios-industriales-integ.xlsx` | SERVICIOS INDUSTRIALES INTEGRA LTDA. (76.458.900-9) | 9/9 | $44.560.000 | no | Total 1.15x la mediana de las completas. | leyó 9 de 9; hallazgos al subir: ninguno |
| `cot-10-sociedad-ingenieria-y-manten.csv` | SOCIEDAD INGENIERIA Y MANTENCION VPP LIMITADA (76.026.794-5) | 9/9 | $22.700.392 | no | Total 0.59x la mediana de las completas; línea 8 a 0.05x la mediana de esa línea. | leyó 9 de 9; hallazgos al subir: ninguno |
| `cot-11-tb-servicios-integrales-spa.xlsx` | TB SERVICIOS INTEGRALES SPA (76.759.952-8) | 9/9 | $50.448.860 | no | Total 1.30x la mediana de las completas. | leyó 9 de 9; hallazgos al subir: iva_o_moneda 1 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 9 partidas agregadas. Itemizado: 9 partidas, 0 dudosas. Hallazgos vigentes al final: 3 (iva_o_moneda: 1, omision: 2). Detalle en `resultado.json`.
