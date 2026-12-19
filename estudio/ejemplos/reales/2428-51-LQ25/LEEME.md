# 2428-51-LQ25 · ADQUISICIÓN DE MATERIALES KIT REPARACIONES Y FALLAS EN VIVIENDAS DE EMERGENCIA



- **Organismo:** I. MUNICIPALIDAD DE QUILPUE (I. MUNICIPALIDAD DE QUILPUE), Quilpué, Región de Valparaíso.
- **Tipo:** LQ · moneda Peso Chileno · 12 líneas · monto estimado total $341.000.000 (publicado).
- **Fechas:** publicada 2025-05-16, cierre 2025-05-26, adjudicada 2025-06-11.
- **Adjudicado (suma de líneas, datos abiertos):** IMPORTADORA HEVIA SPA $111.360.401; Empresa individual 1 $71.718.182.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2428-51-LQ25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-5.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-5.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (2).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-constructora-sibesa-spa.xlsx` | CONSTRUCTORA SIBESA SPA (76.126.547-4) | 12/12 | $281.810.666 | no |  | leyó 12 de 12; hallazgos al subir: ninguno |
| `cot-2-empresa-individual-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 12/12 | $227.254.582 | sí |  | leyó 12 de 12; hallazgos al subir: ninguno |
| `cot-3-herramientas-integrales-limi.xlsx` | HERRAMIENTAS INTEGRALES LIMITADA (76.325.067-9) | 1/12 | $34.207.908 | no |  | leyó 1 de 1; hallazgos al subir: omision 11 |
| `cot-4-importadora-hevia-spa.csv` | IMPORTADORA HEVIA SPA (76.872.717-1) | 5/12 | $158.175.854 | sí |  | leyó 5 de 5; hallazgos al subir: omision 7 |
| `cot-5-oferente-persona-natural-1.xlsx` | Oferente persona natural 1 (XX.XXX.XXX-X) | 2/12 | $131.320.807 | no |  | leyó 2 de 2; hallazgos al subir: omision 10 |
| `cot-6-polietilenos-bioplastic-chil.csv` | POLIETILENOS BIOPLASTIC CHILE SPA (77.704.270-k) | 1/12 | $22.552.335 | no |  | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 12 partidas agregadas. Itemizado: 12 partidas, 0 dudosas. Hallazgos vigentes al final: 28 (omision: 28). Detalle en `resultado.json`.
