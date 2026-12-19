# 3520-3-LE25 · CONVENIO SUMINISTRO MANO DE OBRA Y PROYECTOS DE AGUA 2025

Convenio de suministro de mano de obra para proyectos de agua potable rural en Dalcahue (Chiloé): excavación de zanjas, tendido de PVC hidráulico, instalación hidráulica y eléctrica de bombas, casetas. 31 partidas con unidad (ml, m2, un) y cantidad 1: son precios unitarios. Adjudicación repartida por línea entre 5 oferentes; dos ofertas parciales.

- **Organismo:** I MUNICIPALIDAD DE DALCAHUE (Secpla), , Región de los Lagos.
- **Tipo:** LE · moneda Peso Chileno · 31 líneas · monto estimado total $48.000.000 (no visible en la ficha).
- **Fechas:** publicada 2025-01-29, cierre 2025-02-10, adjudicada 2025-02-28.
- **Adjudicado (suma de líneas, datos abiertos):** Oferente persona natural 1 $1.827.000; SERVICIOS NAZARENO SPA $575.000; COMERCIALIZADORA, INMOBILIARIA Y ASESORÍAS PUERTO NUEVO SPA $76.000; HORIZONTE INTEGRAL SPA $38.000; RAKAHUE CONSTRUCCIONES SPA $25.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=3520-3-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-1.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-1.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas individuales (E.I.R.L. o razón social con nombre de persona) van anonimizados (1); los correos y teléfonos en textos libres se reemplazan.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion4.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-comercializadora-inmobiliari.xlsx` | COMERCIALIZADORA, INMOBILIARIA Y ASESORÍAS PUERTO NUEVO SPA (77.627.425-9) | 31/31 | $3.022.500 | sí | Total 0.80x la mediana de las completas; línea 22 a 3.00x la mediana de esa línea; adjudicada en 6 línea(s). | leyó 31 de 31; hallazgos al subir: codigo_dudoso 5 |
| `cot-2-horizonte-integral-spa.csv` | HORIZONTE INTEGRAL SPA (77.551.424-8) | 9/31 | $268.000 | sí | Oferta 9 de 31 líneas; línea 23 a 0.28x la mediana de esa línea; adjudicada en 2 línea(s). | leyó 9 de 9; hallazgos al subir: omision 17 |
| `cot-3-persona-1.xlsx` | Oferente persona natural 1 (XX.XXX.XXX-X) | 31/31 | $3.788.000 | sí | Total 1.00x la mediana de las completas; línea 11 a 8.33x la mediana de esa línea; adjudicada en 10 línea(s). | leyó 31 de 31; hallazgos al subir: codigo_dudoso 5 |
| `cot-4-rakahue-construcciones-spa.csv` | RAKAHUE CONSTRUCCIONES SPA (77.621.943-6) | 31/31 | $6.525.000 | sí | Total 1.72x la mediana de las completas; línea 17 a 5.45x la mediana de esa línea; adjudicada en 2 línea(s). | leyó 31 de 31; hallazgos al subir: codigo_dudoso 5 |
| `cot-5-servicios-nazareno-spa.xlsx` | SERVICIOS NAZARENO SPA (77.757.274-1) | 24/31 | $1.023.000 | sí | Oferta 24 de 31 líneas; línea 27 a 0.11x la mediana de esa línea; adjudicada en 11 línea(s). | leyó 24 de 24; hallazgos al subir: codigo_dudoso 3, omision 5 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 0 partidas agregadas. Itemizado: 26 partidas, 5 dudosas. Hallazgos vigentes al final: 46 (iva_o_moneda: 1, codigo_dudoso: 23, omision: 22). Detalle en `resultado.json`.
