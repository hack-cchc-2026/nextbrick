# 1237849-43-LE24 · ADQUISICIÓN E INSTALACIÓN DE VENTANAS TERMOPANEL



- **Organismo:** CORPORACION MUNICIPAL DE FOMENTO AL DESARROLLO COMUNAL Y PRODUCTIVO DE LA FLORIDA (CORPORACION MUNICIPAL DE FOMENTO AL DESARROLLO COMUNAL Y PRODUCTIVO DE LA FLORIDA), La Florida, Región Metropolitana de Santiago.
- **Tipo:** LE · moneda Peso Chileno · 4 líneas · monto estimado total $4.000.000 (no visible en la ficha).
- **Fechas:** publicada 2024-10-23, cierre 2024-11-04, adjudicada 2024-11-07.
- **Adjudicado (suma de líneas, datos abiertos):** DERCOGLASS SPA $2.938.200.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1237849-43-LE24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-10.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (2).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-comercial-valjos-spa.xlsx` | COMERCIAL VALJOS SPA (76.865.869-2) | 4/4 | $5.197.920 | no |  | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-2-cristaltec-spa.csv` | CRISTALTEC SPA (77.013.712-8) | 4/4 | $2.975.000 | no |  | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-3-dercoglass-spa.xlsx` | DERCOGLASS SPA (77.272.906-5) | 4/4 | $2.938.200 | sí |  | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-4-empresa-individual-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 4/4 | $3.474.689 | no |  | leyó 4 de 4; hallazgos al subir: iva_o_moneda 1 |
| `cot-5-empresa-individual-2.xlsx` | Empresa individual 2 (XX.XXX.XXX-X) | 4/4 | $3.031.893 | no |  | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-6-fabricacion-e-instalacion-de.csv` | FABRICACION E INSTALACION DE CRISTALES DECODIS CRISTALES LIMITADA (76.733.276-9) | 4/4 | $3.256.200 | no |  | no probada |
| `cot-7-interges-spa.xlsx` | INTERGES SPA (77.515.206-0) | 4/4 | $3.341.013 | no |  | no probada |
| `cot-8-ventanas-panul-spa.csv` | VENTANAS PANUL SPA (77.758.921-0) | 4/4 | $3.479.076 | no |  | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 4 partidas agregadas. Itemizado: 4 partidas, 0 dudosas. Hallazgos vigentes al final: 0 (ninguno). Detalle en `resultado.json`.
