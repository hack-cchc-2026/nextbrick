# 2674-87-LE25 · ADQUIRIR MATERIALES DE CONSTRUCCIÓN Y REPARACIÓN



- **Organismo:** ILUSTRE MUNICIPALIDAD DE MELIPILLA (ILUSTRE MUNICIPALIDAD DE MELIPILLA), Melipilla, Región Metropolitana de Santiago.
- **Tipo:** LE · moneda Peso Chileno · 5 líneas · monto estimado total $21.281.824 (publicado).
- **Fechas:** publicada 2025-09-25, cierre 2025-10-01, adjudicada 2025-10-20.
- **Adjudicado (suma de líneas, datos abiertos):** FERRETERIA MANQUEHUE SPA $3.986.000; SIEE SPA $3.648.070; Oferente persona natural 3 $2.010.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2674-87-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-9.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-9.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (4).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 4/5 | $14.367.395 | no |  | leyó 4 de 4; hallazgos al subir: omision 1 |
| `cot-2-ferreteria-manquehue-spa.csv` | FERRETERIA MANQUEHUE SPA (76.171.462-7) | 5/5 | $17.593.900 | sí |  | leyó 5 de 5; hallazgos al subir: ninguno |
| `cot-3-ingenieria-maitenes-spa.xlsx` | INGENIERIA MAITENES SPA (76.747.066-5) | 2/5 | $6.485.005 | no |  | leyó 2 de 2; hallazgos al subir: omision 3 |
| `cot-4-inversiones-sur-limitada.csv` | INVERSIONES SUR LIMITADA (78.043.535-6) | 1/5 | $5.253.800 | no |  | leyó 1 de 1; hallazgos al subir: omision 4 |
| `cot-5-oferente-persona-natural-1.xlsx` | Oferente persona natural 1 (XX.XXX.XXX-X) | 2/5 | $7.013.000 | no |  | leyó 2 de 2; hallazgos al subir: omision 3 |
| `cot-6-oferente-persona-natural-2.csv` | Oferente persona natural 2 (XX.XXX.XXX-X) | 1/5 | $4.088.762 | no |  | no probada |
| `cot-7-oferente-persona-natural-3.xlsx` | Oferente persona natural 3 (XX.XXX.XXX-X) | 3/5 | $7.020.560 | sí |  | no probada |
| `cot-8-siee-spa.csv` | SIEE SPA (77.059.383-2) | 1/5 | $3.648.070 | sí |  | no probada |
| `cot-9-sociedad-comercial-m-t-spa.xlsx` | SOCIEDAD COMERCIAL M&T SPA (77.540.301-2) | 5/5 | $23.178.450 | no |  | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 5 partidas agregadas. Itemizado: 5 partidas, 0 dudosas. Hallazgos vigentes al final: 11 (omision: 11). Detalle en `resultado.json`.
