# 48-50-LE25 · Adquisición de materiales para la Sección de Mantención de SERVIU Metropolitano



- **Organismo:** SERVICIO DE VIVIENDA Y URBANIZACION AREA METROPOLITANA (SERVIU Metropolitano), , Región Metropolitana de Santiago.
- **Tipo:** LE · moneda Peso Chileno · 5 líneas · monto estimado total $9.993.930 (publicado).
- **Fechas:** publicada 2025-10-08, cierre 2025-10-15, adjudicada 2025-11-25.
- **Adjudicado (suma de líneas, datos abiertos):** EM-CO SPA $4.696.169.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=48-50-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-10.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (2).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-comercializadora-de-producto.xlsx` | COMERCIALIZADORA DE PRODUCTOS DE ILUMINACION ILUMINA LIMITADA (77.883.900-8) | 1/5 | $3.161.631 | no |  | leyó 1 de 1; hallazgos al subir: omision 4 |
| `cot-2-em-co-spa.csv` | EM-CO SPA (76.579.017-4) | 5/5 | $4.696.170 | sí |  | leyó 5 de 5; hallazgos al subir: ninguno |
| `cot-3-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 5/5 | $6.368.444 | no |  | leyó 5 de 5; hallazgos al subir: ninguno |
| `cot-4-herramientas-integrales-limi.csv` | HERRAMIENTAS INTEGRALES LIMITADA (76.325.067-9) | 3/5 | $2.804.969 | no |  | leyó 3 de 3; hallazgos al subir: omision 2 |
| `cot-5-oferente-persona-natural-1.xlsx` | Oferente persona natural 1 (XX.XXX.XXX-X) | 4/5 | $6.213.500 | no |  | leyó 4 de 4; hallazgos al subir: omision 1 |
| `cot-6-sercatools-spa.csv` | SERCATOOLS SPA (77.567.313-3) | 3/5 | $7.349.822 | no |  | no probada |
| `cot-7-sociedad-comercial-m-t-spa.xlsx` | SOCIEDAD COMERCIAL M&T SPA (77.540.301-2) | 3/5 | $9.451.249 | no |  | no probada |
| `cot-8-sodimac-s-a.csv` | SODIMAC S.A. (96.792.430-K) | 5/5 | $8.574.039 | no |  | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 5 partidas agregadas. Itemizado: 5 partidas, 0 dudosas. Hallazgos vigentes al final: 7 (omision: 7). Detalle en `resultado.json`.
