# 4451-10-LE25 · MATERIALES CONSTRUCCION GASFITERIA Y ELECTRICOS

Materiales de construcción, gasfitería y eléctricos para la Municipalidad de San Clemente: llaves de paso, codos, tees, alambre, cinta. 42 líneas y 17 oferentes: el caso más grande en ofertas.

- **Organismo:** I MUNICIPALIDAD DE SAN CLEMENTE (UNIDAD DE COMPRAS MUNICIPALES), San Clemente, Región del Maule.
- **Tipo:** LE · moneda Peso Chileno · 42 líneas · monto estimado total $7.500.000 (publicado).
- **Fechas:** publicada 2025-01-14, cierre 2025-01-20, adjudicada 2025-01-24.
- **Adjudicado (suma de líneas, datos abiertos):** Oferente persona natural 2 $5.260.748.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=4451-10-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-1.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-1.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (7).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-comercial-acoplas-limitada.xlsx` | COMERCIAL ACOPLAS LIMITADA (76.407.127-1) | 10/42 | $164.420 | no | Oferta solo 10 de 42 líneas. | leyó 10 de 10; hallazgos al subir: omision 32 |
| `cot-2-comercial-musan-spa.csv` | COMERCIAL MUSAN SPA (77.640.582-5) | 42/42 | $6.210.059 | no |  | leyó 42 de 42; hallazgos al subir: ninguno |
| `cot-3-constructora-construmad-limi.xlsx` | CONSTRUCTORA CONSTRUMAD LIMITADA (76.887.800-5) | 42/42 | $8.875.500 | no | Línea 8 a 23x la mediana y varias entre 3x y 10x. | leyó 42 de 42; hallazgos al subir: ninguno |
| `cot-4-delmar-chile-spa.csv` | DELMAR CHILE SPA (77.879.905-7) | 40/42 | $5.460.595 | no | 40 de 42 líneas. | leyó 40 de 40; hallazgos al subir: omision 2 |
| `cot-5-esp-ingenieria-y-arquitectur.xlsx` | ESP INGENIERÍA Y ARQUITECTURA SPA (77.627.676-6) | 42/42 | $5.851.372 | no |  | leyó 42 de 42; hallazgos al subir: ninguno |
| `cot-6-empresa-individual-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 42/42 | $9.140.000 | no | 49 % sobre la mediana; cinco líneas entre 3x y 5x. | no probada |
| `cot-7-empresa-individual-2.xlsx` | Empresa individual 2 (XX.XXX.XXX-X) | 42/42 | $5.983.184 | no |  | no probada |
| `cot-8-empresa-individual-3.csv` | Empresa individual 3 (XX.XXX.XXX-X) | 42/42 | $6.244.406 | no |  | no probada |
| `cot-9-ferreteria-trueno-spa.xlsx` | FERRETERIA TRUENO SPA (76.904.313-6) | 42/42 | $5.585.000 | no |  | no probada |
| `cot-10-ferreteria-y-comercializador.csv` | FERRETERIA Y COMERCIALIZADORA SANTA MONICA SPA (77.205.925-6) | 42/42 | $6.076.617 | no |  | no probada |
| `cot-11-inversiones-sur-limitada.xlsx` | INVERSIONES SUR LIMITADA (78.043.535-6) | 42/42 | $6.293.397 | no |  | no probada |
| `cot-12-multicomercial-chillan-limit.csv` | MULTICOMERCIAL CHILLÁN LIMITADA (76.465.237-1) | 42/42 | $9.219.350 | no |  | no probada |
| `cot-13-oferente-persona-natural-1.xlsx` | Oferente persona natural 1 (XX.XXX.XXX-X) | 42/42 | $6.301.900 | no |  | no probada |
| `cot-14-oferente-persona-natural-2.csv` | Oferente persona natural 2 (XX.XXX.XXX-X) | 42/42 | $5.260.748 | sí | Adjudicada en las 42 líneas. | no probada |
| `cot-15-oferente-persona-natural-3.xlsx` | Oferente persona natural 3 (XX.XXX.XXX-X) | 42/42 | $5.312.629 | no |  | no probada |
| `cot-16-oferente-persona-natural-4.csv` | Oferente persona natural 4 (XX.XXX.XXX-X) | 21/42 | $2.854.810 | no | Oferta la mitad de las líneas. | no probada |
| `cot-17-sociedad-edomac-spa.xlsx` | SOCIEDAD EDOMAC SPA (77.210.145-7) | 42/42 | $5.655.998 | no |  | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 42 partidas agregadas. Itemizado: 42 partidas, 0 dudosas. Hallazgos vigentes al final: 35 (iva_o_moneda: 1, omision: 34). Detalle en `resultado.json`.
