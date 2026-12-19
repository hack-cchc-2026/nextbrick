# 2332-192-LE24 · ADQ. DE RESTAURACION BOX CLINICO POSTA SALUD RURAL

Restauración de un box clínico de posta de salud rural (Puerto Montt): obras interiores, muebles, silla, jabonera, toallero. Dos constructoras completas y un distribuidor ortopédico que solo cotiza 3 muebles.

- **Organismo:** I MUNICIPALIDAD DE PUERTO MONTT (Oficina de Adquisiciones del Departamento de Salud), Puerto Montt, Región de los Lagos.
- **Tipo:** LE · moneda Peso Chileno · 6 líneas · monto estimado total $10.656.916 (no visible en la ficha).
- **Fechas:** publicada 2024-10-21, cierre 2024-11-04, adjudicada 2024-12-12.
- **Adjudicado (suma de líneas, datos abiertos):** CONSTRUCTORA CAICAEN LIMITADA $7.600.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2332-192-LE24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-10.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas individuales (E.I.R.L. o razón social con nombre de persona) van anonimizados (0); los correos y teléfonos en textos libres se reemplazan.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion4.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-comercial-y-distribuidora-or.xlsx` | COMERCIAL Y DISTRIBUIDORA ORTOPEDIC SPA (77.765.630-9) | 3/6 | $1.014.970 | no | Oferta 3 de 6 líneas; línea 3 a 0.43x la mediana de esa línea. | leyó 3 de 3; hallazgos al subir: omision 3 |
| `cot-2-constructora-caicaen-limitad.csv` | CONSTRUCTORA CAICAEN LIMITADA (77.569.304-5) | 6/6 | $7.600.000 | sí | Total 0.92x la mediana de las completas; adjudicada en 6 línea(s). | leyó 6 de 6; hallazgos al subir: iva_o_moneda 1 |
| `cot-3-volcano-construcciones-spa.xlsx` | VOLCANO CONSTRUCCIONES SPA (76.645.552-2) | 6/6 | $8.918.340 | no | Total 1.08x la mediana de las completas. | leyó 6 de 6; hallazgos al subir: iva_o_moneda 1 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 6 partidas agregadas. Itemizado: 6 partidas, 0 dudosas. Hallazgos vigentes al final: 4 (iva_o_moneda: 1, omision: 3). Detalle en `resultado.json`.
