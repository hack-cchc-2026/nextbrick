# 3740-6-LE25 · Mejoramiento Y Reparaciones de la Posta Rural Carrizal Bajo

Mejoramiento de una posta rural en Carrizal Bajo (Huasco): ventanas y mamparas de aluminio, puertas, luces de emergencia, sensores. Tres ofertas completas que difieren menos de 7 % en total: buen caso «limpio» con datos reales.

- **Organismo:** I MUNICIPALIDAD DE HUASCO (Depto. Salud), Huasco, Región de Atacama.
- **Tipo:** LE · moneda Peso Chileno · 19 líneas · monto estimado total $33.000.000 (no visible en la ficha).
- **Fechas:** publicada 2025-04-30, cierre 2025-05-14, adjudicada 2025-05-27.
- **Adjudicado (suma de líneas, datos abiertos):** CONSTRUCCIÓN Y DISEÑOS MAEILE SPA $27.706.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=3740-6-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-4.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-4.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (1).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-cam-obras-de-ingenieria-y-tr.xlsx` | CAM OBRAS DE INGENIERIA Y TRANSPORTES SPA (77.275.366-7) | 19/19 | $26.073.032 | no | La más barata en total, pero no fue la adjudicada (el portal no dice por qué: hay otros criterios). Describe cada línea con sus palabras. | leyó 19 de 19; hallazgos al subir: ninguno |
| `cot-2-construccion-y-disenos-maeil.csv` | CONSTRUCCIÓN Y DISEÑOS MAEILE SPA (78.149.617-0) | 19/19 | $27.706.000 | sí | Adjudicada en las 19 líneas. Copió la descripción del mandante. | leyó 19 de 19; hallazgos al subir: iva_o_moneda 1 |
| `cot-3-oferente-persona-natural-1.xlsx` | Oferente persona natural 1 (XX.XXX.XXX-X) | 19/19 | $26.913.690 | no | En la línea 7 cobra ~4 veces la mediana de los otros dos. | leyó 19 de 19; hallazgos al subir: ninguno |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 19 partidas agregadas. Itemizado: 19 partidas, 0 dudosas. Hallazgos vigentes al final: 0 (ninguno). Detalle en `resultado.json`.
