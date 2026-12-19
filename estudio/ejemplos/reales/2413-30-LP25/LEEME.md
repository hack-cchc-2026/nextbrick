# 2413-30-LP25 · REPOSICIÓN Y REPARACIÓN DE VEREDAS DISTINTOS PUNTOS DE LA COMUNA - Readjudicada en Id 2413-30-R125

Reposición y reparación de veredas en Lo Prado: precio por m2 de vereda según espesor, cámaras, soleras por metro lineal. 12 precios unitarios con cantidad 1: el total no es el valor del contrato. Readjudicada después en 2413-30-R125.

- **Organismo:** I MUNICIPALIDAD DE LO PRADO (SECRETARIA PLANIFICACION COMUNAL), Lo Prado, Región Metropolitana de Santiago.
- **Tipo:** LP · moneda Peso Chileno · 12 líneas · monto estimado total $80.000.000 (publicado).
- **Fechas:** publicada 2025-05-23, cierre 2025-06-24, adjudicada 2025-08-07.
- **Adjudicado (suma de líneas, datos abiertos):** AFACO SPA $1.983.700.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2413-30-LP25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-5.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-5.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (3).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-afaco-spa.xlsx` | AFACO SPA (77.989.441-K) | 12/12 | $1.983.700 | sí | Adjudicada pese a ser la más cara (1,99x la mediana); líneas 11 y 12 a 7x y 12x. El portal no dice el motivo (otros criterios de evaluación). | leyó 12 de 12; hallazgos al subir: ninguno |
| `cot-2-constructora-hergonor-spa.csv` | CONSTRUCTORA HERGONOR SPA (77.053.227-2) | 12/12 | $893.500 | no | Línea 5 casi en cero respecto de los demás. | leyó 12 de 12; hallazgos al subir: ninguno |
| `cot-3-empresa-constructora-maturan.xlsx` | EMPRESA CONSTRUCTORA MATURANA LIMITADA (77.846.108-0) | 12/12 | $537.601 | no | La más barata (0,54x). | leyó 12 de 12; hallazgos al subir: ninguno |
| `cot-4-empresa-individual-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 12/12 | $881.632 | no |  | leyó 12 de 12; hallazgos al subir: ninguno |
| `cot-5-oferente-persona-natural-1.xlsx` | Oferente persona natural 1 (XX.XXX.XXX-X) | 12/12 | $1.364.128 | no |  | leyó 12 de 12; hallazgos al subir: ninguno |
| `cot-6-oferente-persona-natural-2.csv` | Oferente persona natural 2 (XX.XXX.XXX-X) | 12/12 | $1.104.345 | no |  | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 12 partidas agregadas. Itemizado: 12 partidas, 0 dudosas. Hallazgos vigentes al final: 0 (ninguno). Detalle en `resultado.json`.
