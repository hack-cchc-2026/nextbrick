# 2423-13-LQ25 · SUMINISTRO PROV. E INST. DE JUEGOS INFANTILES MOB



- **Organismo:** I MUNICIPALIDAD DE PUENTE ALTO (SECPLAC), Puente Alto, Región Metropolitana de Santiago.
- **Tipo:** LQ · moneda Peso Chileno · 4 líneas · monto estimado total $300.000.000 (publicado).
- **Fechas:** publicada 2025-04-23, cierre 2025-05-15, adjudicada 2025-09-10.
- **Adjudicado (suma de líneas, datos abiertos):** COMERCIAL FELP SPA $267.368.278.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2423-13-LQ25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-4.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-4.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (0).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-citta-urbana-spa.xlsx` | CITTA URBANA SPA (76.348.887-k) | 4/4 | $65.197.489 | no |  | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-2-comercial-felp-spa.csv` | COMERCIAL FELP SPA (76.427.199-8) | 3/4 | $267.368.278 | sí |  | leyó 3 de 3; hallazgos al subir: omision 1 |
| `cot-3-constructora-sys-ltda.xlsx` | CONSTRUCTORA SYS LTDA. (76.903.132-4) | 3/4 | $235.030.084 | no |  | leyó 3 de 3; hallazgos al subir: omision 1 |
| `cot-4-diseno-y-construccion-lugar-.csv` | DISENO Y CONSTRUCCION LUGAR COMUN SPA (76.903.400-5) | 1/4 | $83.891.655 | no |  | leyó 1 de 1; hallazgos al subir: omision 3 |
| `cot-5-importadora-y-distribuidora-.xlsx` | IMPORTADORA Y DISTRIBUIDORA LOBO SPA (76.508.595-0) | 4/4 | $145.562.915 | no |  | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-6-mbm-market-spa.csv` | MBM MARKET SPA (77.922.898-3) | 2/4 | $244.714.519 | no |  | no probada |
| `cot-7-sociedad-comercial-e-industr.xlsx` | SOCIEDAD COMERCIAL E INDUSTRIAL DOUGLAS Y ASOCIADOS SAC (76.401.589-4) | 3/4 | $254.147.000 | no |  | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 4 partidas agregadas. Itemizado: 4 partidas, 0 dudosas. Hallazgos vigentes al final: 5 (omision: 5). Detalle en `resultado.json`.
