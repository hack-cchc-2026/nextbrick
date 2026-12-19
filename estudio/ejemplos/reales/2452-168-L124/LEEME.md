# 2452-168-L124 · MANTENCIÓN  E INSTALACIÓN Y PUESTA EN MARCHA DE GABINETES DE RED HÚMEDA



- **Organismo:** I MUNICIPALIDAD DE SANTIAGO (DIRECCION DE SALUD), Santiago, Región Metropolitana de Santiago.
- **Tipo:** L1 · moneda Peso Chileno · 4 líneas · monto estimado total $3.100.000 (no visible en la ficha).
- **Fechas:** publicada 2024-10-17, cierre 2024-10-24, adjudicada 2024-12-06.
- **Adjudicado (suma de líneas, datos abiertos):** VMECH LIMITADA $1.475.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2452-168-L124

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-10.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (1).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-construfire-soluciones-integ.xlsx` | CONSTRUFIRE SOLUCIONES INTEGRALES SPA (77.942.737-4) | 4/4 | $2.915.000 | no |  | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-2-dimeca-solutions-spa.csv` | DIMECA SOLUTIONS SPA (77.755.514-6) | 4/4 | $4.708.831 | no |  | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-3-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 4/4 | $4.870.000 | no |  | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-4-ingenieria-pumps-spa.csv` | INGENIERIA PUMPS SPA (76.324.613-2) | 4/4 | $3.400.000 | no |  | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-5-sistemas-automaticos-contra-.xlsx` | SISTEMAS AUTOMATICOS CONTRA INCENDIO LIMITADA (76.963.640-4) | 4/4 | $3.836.156 | no |  | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-6-vmech-limitada.csv` | VMECH LIMITADA (76.995.006-0) | 4/4 | $1.475.000 | sí |  | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 4 partidas agregadas. Itemizado: 4 partidas, 0 dudosas. Hallazgos vigentes al final: 0 (ninguno). Detalle en `resultado.json`.
