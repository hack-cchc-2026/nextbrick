# 557639-44-LE25 · MANTENCIÓN DE CUBIERTAS PARA EST. EDUCACIONALES

Mantención de cubiertas en 6 establecimientos educacionales de Rancagua (corporación municipal): una línea por grupo de colegios. Adjudicación repartida entre 3 oferentes.

- **Organismo:** CORP MUNICIPAL DE SERVICIOS PUBLICOS TRASPASADOS DE RANCAGUA (CORMUN RANCAGUA - ADMINISTRACIÓN CENTRAL), Rancagua, Región del Libertador General Bernardo O´Higgins.
- **Tipo:** LE · moneda Peso Chileno · 6 líneas · monto estimado total $68.433.472 (publicado).
- **Fechas:** publicada 2025-05-30, cierre 2025-06-16, adjudicada 2025-07-04.
- **Adjudicado (suma de líneas, datos abiertos):** MT SERVICIOS SPA $24.813.376; N&N SERVICIOS INDUSTRIAL SPA $16.519.982; Oferente persona natural 1 $14.456.678.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=557639-44-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-5.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-5.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (2).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-comercial-e-inversiones-jana.xlsx` | COMERCIAL E INVERSIONES JAÑA SPA (77.064.942-0) | 6/6 | $66.402.268 | no | Completa y la más cara (línea 4 a 1,6x). | leyó 6 de 6; hallazgos al subir: codigo_dudoso 1 |
| `cot-2-empresa-individual-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 1/6 | $14.194.337 | no | Empresa individual (anonimizada). Solo 1 línea. | leyó 1 de 1; hallazgos al subir: codigo_dudoso 1, omision 5 |
| `cot-3-mt-servicios-spa.xlsx` | MT SERVICIOS SPA (77.353.029-7) | 6/6 | $57.337.963 | sí | Línea 1 a $1 con el texto «No postulo en esta línea»: el portal obliga a poner un precio. Debe leerse como omisión, no como precio. | leyó 6 de 6; hallazgos al subir: codigo_dudoso 1 |
| `cot-4-n-n-servicios-industrial-spa.csv` | N&N SERVICIOS INDUSTRIAL SPA (78.165.608-9) | 6/6 | $48.445.954 | sí | La más barata; adjudicada en 3 líneas. | leyó 6 de 6; hallazgos al subir: codigo_dudoso 1 |
| `cot-5-oferente-persona-natural-1.xlsx` | Oferente persona natural 1 (XX.XXX.XXX-X) | 6/6 | $54.764.072 | sí | Persona natural (anonimizada). Adjudicada en 1 línea. | leyó 6 de 6; hallazgos al subir: codigo_dudoso 1 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 5 partidas agregadas. Itemizado: 5 partidas, 1 dudosas. Hallazgos vigentes al final: 12 (iva_o_moneda: 1, codigo_dudoso: 6, omision: 5). Detalle en `resultado.json`.
