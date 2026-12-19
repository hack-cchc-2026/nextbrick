# 2997-34-LE25 · Mantención Alumbrado Público Comuna Monte Patria

Materiales para mantención del alumbrado público de Monte Patria: conductores, luminarias, 6 líneas. Cuatro ofertas completas entre $6,3 y $9,5 millones.

- **Organismo:** I MUNICIPALIDAD DE MONTEPATRIA (Secpla), Monte Patria, Región de Coquimbo.
- **Tipo:** LE · moneda Peso Chileno · 6 líneas · monto estimado total $17.504.900 (no visible en la ficha).
- **Fechas:** publicada 2025-07-25, cierre 2025-08-04, adjudicada 2025-09-01.
- **Adjudicado (suma de líneas, datos abiertos):** COMERCIALIZADORA DE PRODUCTOS DE ILUMINACION ILUMINA LIMITADA $7.296.480.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2997-34-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-7.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-7.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (1).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-comercial-electrica-spa.xlsx` | COMERCIAL ELECTRICA SPA (77.039.868-1) | 6/6 | $9.459.100 | no | La más cara; línea 3 a 1,9x. | leyó 6 de 6; hallazgos al subir: ninguno |
| `cot-2-comercializadora-de-producto.csv` | COMERCIALIZADORA DE PRODUCTOS DE ILUMINACION ILUMINA LIMITADA (77.883.900-8) | 6/6 | $7.296.480 | sí | Adjudicada en las 6 líneas. | leyó 6 de 6; hallazgos al subir: ninguno |
| `cot-3-oferente-persona-natural-1.xlsx` | Oferente persona natural 1 (XX.XXX.XXX-X) | 6/6 | $6.277.180 | no | Persona natural (anonimizada). La más barata en todas las líneas, no adjudicada. | leyó 6 de 6; hallazgos al subir: ninguno |
| `cot-4-sociedad-comercial-rielec-li.csv` | SOCIEDAD COMERCIAL RIELEC LIMITADA (76.490.529-6) | 6/6 | $7.531.820 | no | Completa, en la mediana. | leyó 6 de 6; hallazgos al subir: ninguno |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 6 partidas agregadas. Itemizado: 6 partidas, 0 dudosas. Hallazgos vigentes al final: 0 (ninguno). Detalle en `resultado.json`.
