# 3385-14-L125 · ADQUISICIÓN DE MATERIALES PARA MANT. Y REPARACIÓN DEL SISTEMA DE GAS DEL CASINO DE OFICIALES Y DE BAÑOS DE LA SECC. VETERINARIA, SERV. GENERALES Y TRANSPORTE DE ESTE INSTITUTO.

Materiales para mantención del sistema de gas y baños de un casino del Ejército en el Maule: cerámica, adhesivo, fragüe, set de ducha, mampara, monomandos. 31 líneas, cinco ofertas completas.

- **Organismo:** DIVISION LOGISTICA DEL EJERCITO (Escuela de Artillería - ESCART), Linares, Región del Maule.
- **Tipo:** L1 · moneda Peso Chileno · 31 líneas · monto estimado total $3.724.308 (publicado).
- **Fechas:** publicada 2025-08-01, cierre 2025-08-08, adjudicada 2025-08-18.
- **Adjudicado (suma de líneas, datos abiertos):** Empresa individual 1 $2.558.872.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=3385-14-L125

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-8.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-8.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (2).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-comercial-musan-spa.xlsx` | COMERCIAL MUSAN SPA (77.640.582-5) | 31/31 | $2.993.271 | no | Líneas 9 y 17 a 0,2x y la 28 a 3,7x. | leyó 31 de 31; hallazgos al subir: ninguno |
| `cot-2-empresa-individual-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 31/31 | $2.558.872 | sí | Adjudicada en todo, 14 % bajo la mediana. | leyó 31 de 31; hallazgos al subir: ninguno |
| `cot-3-empresa-individual-2.xlsx` | Empresa individual 2 (XX.XXX.XXX-X) | 31/31 | $4.266.845 | no | 43 % sobre la mediana. | leyó 31 de 31; hallazgos al subir: ninguno |
| `cot-4-proac-spa.csv` | PROAC SPA (77.451.251-9) | 31/31 | $2.977.600 | no |  | leyó 31 de 31; hallazgos al subir: ninguno |
| `cot-5-tactics-inversiones-spa.xlsx` | Táctics inversiones spa. (76.999.682-6) | 31/31 | $2.960.400 | no |  | leyó 31 de 31; hallazgos al subir: ninguno |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 31 partidas agregadas. Itemizado: 31 partidas, 0 dudosas. Hallazgos vigentes al final: 0 (ninguno). Detalle en `resultado.json`.
