# 1409-12-LE25 · Servicio mejoramientos varios Aeropuerto El Tepual

Mejoramientos varios en el Aeropuerto El Tepual (DGAC): instalación de faenas, ventanas termopanel, puertas, bombas de condensado, impulsión de agua. 30 partidas, la mayoría globales, y 5 constructoras que ofertan todas las líneas.

- **Organismo:** DIRECCION GENERAL DE AERONAUTICA CIVIL (UNIDAD DE COMPRA PUERTO MONTT), Puerto Montt, Región de los Lagos.
- **Tipo:** LE · moneda Peso Chileno · 30 líneas · monto estimado total $50.180.000 (no visible en la ficha).
- **Fechas:** publicada 2025-09-26, cierre 2025-10-16, adjudicada 2025-10-29.
- **Adjudicado (suma de líneas, datos abiertos):** Empresa individual 1 $40.032.500.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1409-12-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-9.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-9.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (1).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-construcciones-benmarti-spa.xlsx` | CONSTRUCCIONES BENMARTI SPA (77.610.092-7) | 30/30 | $416.015.000 | no | **Error grueso:** total $416 millones contra ~$40 millones de los demás (10,2x). La línea 21 está 186 veces sobre la mediana y la 23, 25 veces: parece un error de digitación (ceros de más). Caso ideal para «precio fuera de rango» entre oferentes. | leyó 30 de 30; hallazgos al subir: ninguno |
| `cot-2-constructora-c-vigal-spa.csv` | CONSTRUCTORA C.VIGAL SPA (77.660.578-6) | 30/30 | $41.244.724 | no | Total parejo con el resto, pero línea 13 a 0,1x y líneas 1, 5 y 22 a ~4x: compensa entre partidas. | leyó 30 de 30; hallazgos al subir: ninguno |
| `cot-3-constructora-e-inmobiliaria-.xlsx` | CONSTRUCTORA E INMOBILIARIA EGC SPA (76.813.784-6) | 30/30 | $40.890.000 | no | Total en la mediana; líneas 22 y 24 muy bajas (0,1-0,2x). | leyó 30 de 30; hallazgos al subir: ninguno |
| `cot-4-empresa-individual-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 30/30 | $40.032.500 | sí | Adjudicada en las 30 líneas. Varias líneas a 0,2x la mediana y la 6 a 3x: reparte distinto los costos. | leyó 30 de 30; hallazgos al subir: ninguno |
| `cot-5-soluciones-origen-austral-sp.xlsx` | SOLUCIONES ORIGEN AUSTRAL SPA (78.229.493-8) | 30/30 | $40.200.750 | no | Total parejo; línea 13 a 4x, líneas 22 y 24 a 0,1x. | leyó 30 de 30; hallazgos al subir: ninguno |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 30 partidas agregadas. Itemizado: 30 partidas, 0 dudosas. Hallazgos vigentes al final: 0 (ninguno). Detalle en `resultado.json`.
