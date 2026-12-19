# 2413-7-LR25 · PROVISIÓN Y MANTENCIÓN DE LA SEÑALIZACIÓN VIAL DEMARCACIONES Y OTROS SERVICIOS 2025



- **Organismo:** I MUNICIPALIDAD DE LO PRADO (SECRETARIA PLANIFICACION COMUNAL), Lo Prado, Región Metropolitana de Santiago.
- **Tipo:** LR · moneda Peso Chileno · 23 líneas · monto estimado total $792.000.000 (publicado).
- **Fechas:** publicada 2025-02-07, cierre 2025-03-11, adjudicada 2025-05-07.
- **Adjudicado (suma de líneas, datos abiertos):** MAS VIAL INGENIERÍA EN TRANSITO Y OBRAS CIVILES SPA $1.340.500.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2413-7-LR25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-2.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-2.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (1).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 23/23 | $1.642.080 | no |  | leyó 23 de 23; hallazgos al subir: ninguno |
| `cot-2-gestion-vial-limitada.csv` | GESTION VIAL LIMITADA (77.006.360-4) | 23/23 | $2.614.400 | no |  | leyó 23 de 23; hallazgos al subir: ninguno |
| `cot-3-impacto-vial-spa.xlsx` | IMPACTO VIAL SPA (76.327.338-5) | 23/23 | $2.026.240 | no |  | leyó 23 de 23; hallazgos al subir: ninguno |
| `cot-4-inversiones-construccion-y-s.csv` | INVERSIONES CONSTRUCCION Y SERVICIOS RENAYCO LIMITADA (76.262.715-9) | 23/23 | $1.537.860 | no |  | leyó 23 de 23; hallazgos al subir: ninguno |
| `cot-5-mas-vial-ingenieria-en-trans.xlsx` | MAS VIAL INGENIERÍA EN TRANSITO Y OBRAS CIVILES SPA (76.819.062-3) | 23/23 | $1.340.500 | sí |  | leyó 23 de 23; hallazgos al subir: ninguno |
| `cot-6-senalizaciones-viales-s-a.csv` | SENALIZACIONES VIALES S A (96.995.910-0) | 23/23 | $1.284.600 | no |  | no probada |
| `cot-7-serviplott-servicios-grafico.xlsx` | SERVIPLOTT SERVICIOS GRAFICOS Y SENALIZACION VIAL LIMITADA (76.291.740-8) | 23/23 | $1.927.900 | no |  | no probada |
| `cot-8-sociedad-contrucciones-e-inv.csv` | SOCIEDAD CONTRUCCIONES E INVERSIONES RUKAN LIMITADA (76.421.996-1) | 23/23 | $1.660.800 | no |  | no probada |
| `cot-9-sociedad-de-inversiones-y-se.xlsx` | SOCIEDAD DE INVERSIONES Y SERVICIOS ELECTROTEK SPA (76.490.816-3) | 23/23 | $3.002.000 | no |  | no probada |
| `cot-10-sociedad-ingenieria-y-constr.csv` | SOCIEDAD INGENIERIA Y CONSTRUCCION SPA (76.383.799-8) | 23/23 | $1.503.500 | no |  | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 23 partidas agregadas. Itemizado: 23 partidas, 0 dudosas. Hallazgos vigentes al final: 0 (ninguno). Detalle en `resultado.json`.
