# 3992-28-L125 · Cambio de Cerámica Reparación Eléctrica protección

Cambio de cerámica, renovación de interruptores y protecciones en una escuela de Coltauco, 4 partidas. Dos ofertas parejas en total que reparten el costo muy distinto.

- **Organismo:** I MUNICIPALIDAD DE COLTAUCO (Departamento de Educación), Coltauco, Región del Libertador General Bernardo O´Higgins.
- **Tipo:** L1 · moneda Peso Chileno · 4 líneas · monto estimado total $5.301.370 (publicado).
- **Fechas:** publicada 2025-07-01, cierre 2025-07-08, adjudicada 2025-08-13.
- **Adjudicado (suma de líneas, datos abiertos):** INGENIERIA Y SERVICIOS AH SPA $4.201.681.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=3992-28-L125

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-7.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-7.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (0).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-contrucciones-y-servicios-el.xlsx` | CONTRUCCIONES Y SERVICIOS ELÉCTRICOS SPA (78.117.914-0) | 4/4 | $3.973.798 | no | Línea 2 al doble de la otra, línea 4 a 0,3x. Más barata en total. | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-2-ingenieria-y-servicios-ah-sp.csv` | INGENIERIA Y SERVICIOS AH SPA (77.100.037-1) | 4/4 | $4.201.681 | sí | Adjudicada. Línea 4 a 3x de la otra. | leyó 4 de 4; hallazgos al subir: ninguno |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 4 partidas agregadas. Itemizado: 4 partidas, 0 dudosas. Hallazgos vigentes al final: 0 (ninguno). Detalle en `resultado.json`.
