# 2413-29-LP25 · PAVIMENTACIÓN CALLES Y PASAJES COMUNA DE LO PRADO



- **Organismo:** I MUNICIPALIDAD DE LO PRADO (SECRETARIA PLANIFICACION COMUNAL), Lo Prado, Región Metropolitana de Santiago.
- **Tipo:** LP · moneda Peso Chileno · 4 líneas · monto estimado total $130.000.000 (publicado).
- **Fechas:** publicada 2025-05-19, cierre 2025-06-19, adjudicada 2025-08-07.
- **Adjudicado (suma de líneas, datos abiertos):** Empresa individual 1 $673.500.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2413-29-LP25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-5.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-5.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (2).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-afaco-spa.xlsx` | AFACO SPA (77.989.441-K) | 4/4 | $1.537.390 | no |  | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-2-constructora-del-pozo-spa.csv` | CONSTRUCTORA DEL POZO SPA (76.745.662-K) | 4/4 | $1.057.280 | no |  | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-3-constructora-hergonor-spa.xlsx` | CONSTRUCTORA HERGONOR SPA (77.053.227-2) | 4/4 | $883.600 | no |  | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-4-constructora-siroz-limitada.csv` | CONSTRUCTORA SIROZ LIMITADA (76.708.072-7) | 4/4 | $1.605.000 | no |  | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-5-empresa-constructora-mavimix.xlsx` | EMPRESA CONSTRUCTORA MAVIMIX LTDA (78.136.530-0) | 4/4 | $1.735.081 | no |  | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-6-empresa-individual-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 4/4 | $673.500 | sí |  | no probada |
| `cot-7-oferente-persona-natural-1.xlsx` | Oferente persona natural 1 (XX.XXX.XXX-X) | 4/4 | $972.243 | no |  | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 4 partidas agregadas. Itemizado: 4 partidas, 0 dudosas. Hallazgos vigentes al final: 0 (ninguno). Detalle en `resultado.json`.
