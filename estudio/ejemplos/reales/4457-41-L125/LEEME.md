# 4457-41-L125 · CONFECCION DE MUEBLES, REPOSICIÓN DE PUERTAS  E INSTALACIÓN DE LAVADERO CON GRIFERIA PROGRAMA PMI

Confección de muebles a medida, reposición de puertas e instalación de lavadero con grifería en la posta Quilacoya y el SAPU de Hualqui. 4 ofertas completas; la adjudicada en una línea casi duplica la mediana en total.

- **Organismo:** I MUNICIPALIDAD DE HUALQUI (Direccion de Salud), Hualqui, Región del Biobío.
- **Tipo:** L1 · moneda Peso Chileno · 5 líneas · monto estimado total $5.179.990 (publicado).
- **Fechas:** publicada 2025-08-08, cierre 2025-08-18, adjudicada 2025-09-01.
- **Adjudicado (suma de líneas, datos abiertos):** Empresa individual 1 $1.230.000; Sociedad Orion SpA $256.920.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=4457-41-L125

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-8.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-8.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas individuales (E.I.R.L. o razón social con nombre de persona) van anonimizados (2); los correos y teléfonos en textos libres se reemplazan.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion4.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-eirl-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 5/5 | $4.430.000 | sí | Total 1.03x la mediana de las completas; línea 4 a 0.30x la mediana de esa línea; adjudicada en 2 línea(s). | leyó 5 de 5; hallazgos al subir: ninguno |
| `cot-2-gp-ingenieria-limitada.csv` | GP INGENIERIA LIMITADA (77.755.364-K) | 5/5 | $4.000.000 | no | Total 0.93x la mediana de las completas. | leyó 5 de 5; hallazgos al subir: ninguno |
| `cot-3-persona-1.xlsx` | Oferente persona natural 1 (XX.XXX.XXX-X) | 5/5 | $4.200.000 | no | Total 0.97x la mediana de las completas; línea 5 a 0.44x la mediana de esa línea. | leyó 5 de 5; hallazgos al subir: ninguno |
| `cot-4-sociedad-orion-spa.csv` | Sociedad Orion SpA (76.456.654-8) | 5/5 | $8.174.040 | sí | Total 1.89x la mediana de las completas; línea 5 a 2.12x la mediana de esa línea; adjudicada en 1 línea(s). | leyó 5 de 5; hallazgos al subir: ninguno |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 5 partidas agregadas. Itemizado: 5 partidas, 0 dudosas. Hallazgos vigentes al final: 0 (ninguno). Detalle en `resultado.json`.
