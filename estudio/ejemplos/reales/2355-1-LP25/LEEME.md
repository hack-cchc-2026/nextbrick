# 2355-1-LP25 · Conservación Pintura Muros y Otros Cementerio Municipal Punta Arenas

Conservación de pintura de muros del Cementerio Municipal de Punta Arenas: pinturas, membrana, diluyente, herramientas y letrero de obra. 47 líneas; ningún oferente las cotiza todas (de 11 a 40), así que todas tienen omisiones. Adjudicación repartida entre 4 empresas.

- **Organismo:** I MUNICIPALIDAD DE PUNTA ARENAS (DIRECCIÓN MEDIO AMBIENTE ASEO Y ORNATO), Punta Arenas, Región de Magallanes y de la Antártica.
- **Tipo:** LP · moneda Peso Chileno · 47 líneas · monto estimado total $74.539.610 (no visible en la ficha).
- **Fechas:** publicada 2025-02-18, cierre 2025-03-11, adjudicada 2025-04-08.
- **Adjudicado (suma de líneas, datos abiertos):** RAKAHUE CONSTRUCCIONES SPA $25.218.800; FERRETERIA EL AGUILA SPA $14.409.338; COMERCIALIZADORA DE ART DE PROTECCION Y SEGURIDAD INDUSTRIAL MANQUEHUE $5.212.376; Empresa individual 1 $1.376.980.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2355-1-LP25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-2.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-2.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (1).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-comercial-e-inversiones-cros.xlsx` | COMERCIAL E INVERSIONES CROSUR LTDA (78.197.550-8) | 35/47 | $36.524.118 | no |  | leyó 35 de 35; hallazgos al subir: codigo_dudoso 9, omision 8 |
| `cot-2-comercializadora-de-art-de-p.csv` | COMERCIALIZADORA DE ART DE PROTECCION Y SEGURIDAD INDUSTRIAL MANQUEHUE (86.887.200-4) | 11/47 | $6.208.686 | sí | Solo 11 líneas (elementos de protección). | leyó 11 de 11; hallazgos al subir: codigo_dudoso 6, omision 29 |
| `cot-3-consultora-servicios-e-inver.xlsx` | CONSULTORA SERVICIOS E INVERSIONES QUANTICA SPA (77.609.870-1) | 14/47 | $15.572.560 | no | 14 líneas; la 33 a 13,5x la mediana. | leyó 14 de 14; hallazgos al subir: codigo_dudoso 3, omision 23 |
| `cot-4-empresa-individual-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 15/47 | $10.574.119 | sí |  | leyó 15 de 15; hallazgos al subir: codigo_dudoso 5, omision 24 |
| `cot-5-ferreteria-el-aguila-spa.xlsx` | FERRETERIA EL AGUILA SPA (83.957.900-4) | 34/47 | $32.234.077 | sí |  | leyó 34 de 34; hallazgos al subir: codigo_dudoso 9, omision 9 |
| `cot-6-rakahue-construcciones-spa.csv` | RAKAHUE CONSTRUCCIONES SPA (77.621.943-6) | 40/47 | $55.422.750 | sí | La más completa (40 de 47), con una línea a $1 o menos. | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 34 partidas agregadas. Itemizado: 34 partidas, 13 dudosas. Hallazgos vigentes al final: 138 (codigo_dudoso: 45, omision: 93). Detalle en `resultado.json`.
