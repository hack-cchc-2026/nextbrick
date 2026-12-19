# 3519-3-LE25 · CONVENIO SUMINISTRO PARA TRABAJOS DE MANO OBRA

Convenio de suministro de trabajos de mano de obra (Dalcahue): carpintería, ventanas de aluminio, sala de baño, tableros eléctricos, conexión de agua. 127 partidas a precio unitario. Solo un oferente cotiza todo; los demás cotizan entre 18 y 115 líneas, y hay P.U. hasta 75 veces la mediana. Mucha persona natural (maestros), anonimizados.

- **Organismo:** I MUNICIPALIDAD DE DALCAHUE (Obras), Dalcahue, Región de los Lagos.
- **Tipo:** LE · moneda Peso Chileno · 127 líneas · monto estimado total $10.000.000 (no visible en la ficha).
- **Fechas:** publicada 2025-02-21, cierre 2025-02-27, adjudicada 2025-03-11.
- **Adjudicado (suma de líneas, datos abiertos):** Oferente persona natural 5 $3.508.000; Oferente persona natural 1 $2.960.500; Oferente persona natural 2 $1.205.500; Oferente persona natural 3 $676.000; Oferente persona natural 4 $646.700; HORIZONTE INTEGRAL SPA $307.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=3519-3-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-2.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-2.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas individuales (E.I.R.L. o razón social con nombre de persona) van anonimizados (5); los correos y teléfonos en textos libres se reemplazan.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion4.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-horizonte-integral-spa.xlsx` | HORIZONTE INTEGRAL SPA (77.551.424-8) | 53/127 | $2.651.500 | sí | Oferta 53 de 127 líneas; adjudicada en 10 línea(s). | leyó 53 de 53; hallazgos al subir: codigo_dudoso 4, omision 71 |
| `cot-2-persona-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 127/127 | $13.306.500 | sí | Total 1.00x la mediana de las completas; adjudicada en 48 línea(s). | leyó 127 de 127; hallazgos al subir: codigo_dudoso 7 |
| `cot-3-persona-2.xlsx` | Oferente persona natural 2 (XX.XXX.XXX-X) | 78/127 | $4.637.004 | sí | Oferta 78 de 127 líneas; línea 69 a 75.00x la mediana de esa línea; adjudicada en 36 línea(s). | leyó 78 de 78; hallazgos al subir: codigo_dudoso 6, omision 48 |
| `cot-4-persona-3.csv` | Oferente persona natural 3 (XX.XXX.XXX-X) | 85/127 | $6.476.500 | sí | Oferta 85 de 127 líneas; línea 36 a 8.00x la mediana de esa línea; adjudicada en 14 línea(s). | leyó 85 de 85; hallazgos al subir: codigo_dudoso 6, omision 41 |
| `cot-5-persona-4.xlsx` | Oferente persona natural 4 (XX.XXX.XXX-X) | 18/127 | $1.445.370 | sí | Oferta 18 de 127 líneas; línea 104 a 0.36x la mediana de esa línea; adjudicada en 7 línea(s). | leyó 18 de 18; hallazgos al subir: omision 102 |
| `cot-6-persona-5.csv` | Oferente persona natural 5 (XX.XXX.XXX-X) | 37/127 | $5.484.000 | sí | Oferta 37 de 127 líneas; línea 107 a 0.30x la mediana de esa línea; adjudicada en 12 línea(s). | leyó 37 de 37; hallazgos al subir: omision 83 |
| `cot-7-servicios-y-construcciones-u.xlsx` | SERVICIOS Y CONSTRUCCIONES URMAH SPA (77.585.531-2) | 115/127 | $26.173.855 | no | Oferta 115 de 127 líneas; línea 54 a 24.00x la mediana de esa línea. | leyó 115 de 115; hallazgos al subir: codigo_dudoso 6, omision 11 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 0 partidas agregadas. Itemizado: 120 partidas, 7 dudosas. Hallazgos vigentes al final: 393 (iva_o_moneda: 1, codigo_dudoso: 36, omision: 356). Detalle en `resultado.json`.
