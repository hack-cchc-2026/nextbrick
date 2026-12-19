# 2409-125-LP25 · MEJORAMIENTO DE SISTEMA DE CLIMATIZACIÓN PARA ESTABLECIMIENTOS EDUCACIONALES

Mejoramiento del sistema de climatización en tres establecimientos educacionales de Los Ángeles, una línea global por establecimiento. Dos ofertas completas casi idénticas en total y una empresa individual que solo oferta una línea.

- **Organismo:** I MUNICIPALIDAD DE LOS ANGELES (MUNICIPALIDAD DE LOS ANGELES - EDUCACION), Los Angeles, Región del Biobío.
- **Tipo:** LP · moneda Peso Chileno · 3 líneas · monto estimado total $289.000.000 (publicado).
- **Fechas:** publicada 2025-09-08, cierre 2025-09-29, adjudicada 2025-11-27.
- **Adjudicado (suma de líneas, datos abiertos):** SOCIEDAD DE VENTAS Y SERVICIOS HIDRÁULICOS E INDUS $172.522.561; INGENIERIA Y CONSTRUCCION PASO DE PIEDRA LIMITADA $58.471.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2409-125-LP25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-9.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-9.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas individuales (E.I.R.L. o razón social con nombre de persona) van anonimizados (1); los correos y teléfonos en textos libres se reemplazan.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion4.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-eirl-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 1/3 | $129.966.709 | no | Oferta 1 de 3 líneas. | leyó 1 de 1; hallazgos al subir: omision 2 |
| `cot-2-ingenieria-y-construccion-pa.csv` | INGENIERIA Y CONSTRUCCION PASO DE PIEDRA LIMITADA (76.396.564-3) | 3/3 | $233.171.501 | sí | Total 1.00x la mediana de las completas; adjudicada en 1 línea(s). | leyó 3 de 3; hallazgos al subir: ninguno |
| `cot-3-sociedad-de-ventas-y-servici.xlsx` | SOCIEDAD DE VENTAS Y SERVICIOS HIDRÁULICOS E INDUS (76.641.034-0) | 3/3 | $231.069.177 | sí | Total 1.00x la mediana de las completas; adjudicada en 2 línea(s). | leyó 3 de 3; hallazgos al subir: ninguno |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 3 partidas agregadas. Itemizado: 3 partidas, 0 dudosas. Hallazgos vigentes al final: 2 (omision: 2). Detalle en `resultado.json`.
