# 2595-72-LE25 · MATERIALES PARA MANTENCION Y REPARACION

Materiales para mantención y reparación de Parral en 5 lotes (eléctricos, gasfitería, etc.), una línea por lote. Ocho oferentes, la mitad personas naturales, muchas ofertas parciales.

- **Organismo:** I MUNICIPALIDAD DE PARRAL (I MUNICIPALIDAD DE PARRAL), Parral, Región del Maule.
- **Tipo:** LE · moneda Peso Chileno · 5 líneas · monto estimado total $11.950.000 (no visible en la ficha).
- **Fechas:** publicada 2025-09-05, cierre 2025-09-15, adjudicada 2025-10-02.
- **Adjudicado (suma de líneas, datos abiertos):** DIMACO CONSTITUCION LTDA $6.963.763; Oferente persona natural 3 $1.355.963.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2595-72-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-9.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-9.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (4).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-comercial-castro-y-castro-li.xlsx` | COMERCIAL CASTRO Y CASTRO LIMITADA (78.456.070-8) | 5/5 | $9.422.817 | no | Completa. | leyó 5 de 5; hallazgos al subir: ninguno |
| `cot-2-dimaco-constitucion-ltda.csv` | DIMACO CONSTITUCION LTDA (85.067.500-7) | 4/5 | $6.963.763 | sí | 4 de 5 lotes; adjudicada en los 4. | leyó 4 de 4; hallazgos al subir: omision 1 |
| `cot-3-em-co-spa.xlsx` | EM-CO SPA (76.579.017-4) | 5/5 | $7.365.035 | no | Lote 1 a $1 con el texto «se adjunta PDF»: el precio real está en un anexo que no es público. | leyó 5 de 5; hallazgos al subir: ninguno |
| `cot-4-oferente-persona-natural-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 5/5 | $11.739.450 | no | Persona natural (anonimizada). La más cara. | leyó 5 de 5; hallazgos al subir: ninguno |
| `cot-5-oferente-persona-natural-2.xlsx` | Oferente persona natural 2 (XX.XXX.XXX-X) | 4/5 | $8.952.563 | no | Persona natural (anonimizada). 4 de 5 lotes. | leyó 4 de 4; hallazgos al subir: omision 1 |
| `cot-6-oferente-persona-natural-3.csv` | Oferente persona natural 3 (XX.XXX.XXX-X) | 1/5 | $1.355.963 | sí | Persona natural (anonimizada). 1 lote, adjudicada. | leyó 1 de 1; hallazgos al subir: omision 4 |
| `cot-7-oferente-persona-natural-4.xlsx` | Oferente persona natural 4 (XX.XXX.XXX-X) | 1/5 | $3.359.089 | no | Persona natural (anonimizada). 1 lote. | leyó 1 de 1; hallazgos al subir: omision 4 |
| `cot-8-siee-spa.csv` | SIEE SPA (77.059.383-2) | 1/5 | $2.243.500 | no | 1 lote. | leyó 1 de 1; hallazgos al subir: omision 4 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 5 partidas agregadas. Itemizado: 5 partidas, 0 dudosas. Hallazgos vigentes al final: 14 (omision: 14). Detalle en `resultado.json`.
