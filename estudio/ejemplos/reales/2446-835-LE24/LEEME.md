# 2446-835-LE24 · ADQ DE MATERIALES DE CONSTRUCCION TONGOY

Materiales de construcción para Tongoy (Municipalidad de Coquimbo), 37 líneas, 4 ofertas completas.

- **Organismo:** I MUNICIPALIDAD DE COQUIMBO (IMUNI_COQUIMBO), Coquimbo, Región de Coquimbo.
- **Tipo:** LE · moneda Peso Chileno · 37 líneas · monto estimado total $9.923.200 (publicado).
- **Fechas:** publicada 2024-11-13, cierre 2024-11-25, adjudicada 2024-12-26.
- **Adjudicado (suma de líneas, datos abiertos):** DIPROMERC SPA $8.294.717.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2446-835-LE24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-11.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-11.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (2).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-dipromerc-spa.xlsx` | DIPROMERC SPA (78.005.746-7) | 37/37 | $8.294.717 | sí | Adjudicada en las 37 líneas. | leyó 37 de 37; hallazgos al subir: codigo_dudoso 2 |
| `cot-2-empresa-individual-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 37/37 | $11.331.839 | no | Empresa individual (anonimizada). Línea 23 a 6,9x la mediana. | leyó 37 de 37; hallazgos al subir: codigo_dudoso 2 |
| `cot-3-oferente-persona-natural-1.xlsx` | Oferente persona natural 1 (XX.XXX.XXX-X) | 37/37 | $8.337.914 | no | Persona natural (anonimizada). Línea 17 a 0,06x: probable error de digitación. | leyó 37 de 37; hallazgos al subir: codigo_dudoso 2 |
| `cot-4-sociedad-comercial-calu-spa.csv` | SOCIEDAD COMERCIAL CALU SPA (77.880.117-5) | 37/37 | $15.431.000 | no | La más cara ($15,4 millones): en la línea 12 cobra $300 por clavo (10.000 clavos = $3 millones) cuando los demás cobran $2 a $5. Caso claro de precio fuera de rango. | leyó 37 de 37; hallazgos al subir: codigo_dudoso 2 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 35 partidas agregadas. Itemizado: 35 partidas, 2 dudosas. Hallazgos vigentes al final: 10 (codigo_dudoso: 10). Detalle en `resultado.json`.
