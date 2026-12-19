# 3212-9-LQ25 · CONTRATO SUMINISTRO SERVICIO DE MANTENCIÓN Y REPARACIÓN BIENES INMUEBLES DE LA MUNICIPALIDAD DE COLLIPULLI

Contrato de suministro de mantención y reparación de inmuebles municipales de Collipulli, una línea por especialidad (gasfitería, hojalatería, carpintería, hormigones, pintura, estructuras metálicas…). 3 oferentes, solo 1 completo; adjudicación repartida.

- **Organismo:** I MUNICIPALIDAD DE COLLIPULLI (Departamento de Educación), , Región de la Araucanía.
- **Tipo:** LQ · moneda Peso Chileno · 9 líneas · monto estimado total $208.632.700 (publicado).
- **Fechas:** publicada 2025-05-08, cierre 2025-05-28, adjudicada 2025-08-22.
- **Adjudicado (suma de líneas, datos abiertos):** CONSTRUCTORA INGECONST LIMITADA $5; Oferente persona natural 1 $1.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=3212-9-LQ25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-5.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-5.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas individuales (E.I.R.L. o razón social con nombre de persona) van anonimizados (1); los correos y teléfonos en textos libres se reemplazan.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion4.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-constructora-feval-spa.xlsx` | CONSTRUCTORA FEVAL SPA (77.503.848-9) | 9/9 | $9 | no | Total 1.00x la mediana de las completas. | leyó 9 de 9; hallazgos al subir: codigo_dudoso 2 |
| `cot-2-constructora-ingeconst-limit.csv` | CONSTRUCTORA INGECONST LIMITADA (76.199.751-3) | 6/9 | $6 | sí | Oferta 6 de 9 líneas; adjudicada en 5 línea(s). | leyó 6 de 6; hallazgos al subir: codigo_dudoso 1, omision 2 |
| `cot-3-persona-1.xlsx` | Oferente persona natural 1 (XX.XXX.XXX-X) | 1/9 | $1 | sí | Oferta 1 de 9 líneas; adjudicada en 1 línea(s). | leyó 1 de 1; hallazgos al subir: omision 6 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 7 partidas agregadas. Itemizado: 7 partidas, 2 dudosas. Hallazgos vigentes al final: 13 (codigo_dudoso: 5, omision: 8). Detalle en `resultado.json`.
