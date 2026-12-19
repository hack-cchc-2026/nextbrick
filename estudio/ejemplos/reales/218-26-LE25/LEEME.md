# 218-26-LE25 · Contrato de Suministro Materiales de Construcción



- **Organismo:** I MUNICIPALIDAD SAN JOAQUIN (Ilustre Municipalidad de San Joaquin), San Joaquín, Región Metropolitana de Santiago.
- **Tipo:** LE · moneda Peso Chileno · 4 líneas · monto estimado total $10.000.000 (no visible en la ficha).
- **Fechas:** publicada 2025-06-12, cierre 2025-06-23, adjudicada 2025-09-09.
- **Adjudicado (suma de líneas, datos abiertos):** FERROBAL LTDA $5.874.200.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=218-26-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-6.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-6.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (3).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-alma-inversiones-spa.xlsx` | ALMA INVERSIONES SPA (77.804.752-7) | 4/4 | $8.254.890 | no |  | leyó 4 de 4; hallazgos al subir: iva_o_moneda 1 |
| `cot-2-autoservicio-ferretero-san-m.csv` | AUTOSERVICIO FERRETERO SAN MIGUEL LTDA (78.069.140-9) | 4/4 | $7.069.040 | no |  | leyó 4 de 4; hallazgos al subir: iva_o_moneda 1 |
| `cot-3-centro-comercial-vicuna-mack.xlsx` | CENTRO COMERCIAL VICUNA MACKENNA LTDA (79.862.000-2) | 4/4 | $5.644.840 | no |  | leyó 4 de 4; hallazgos al subir: iva_o_moneda 1 |
| `cot-4-comercial-df-spa.csv` | COMERCIAL DF SPA (76.825.223-8) | 4/4 | $7.243.000 | no |  | leyó 4 de 4; hallazgos al subir: iva_o_moneda 1 |
| `cot-5-comercial-idea-spa.xlsx` | COMERCIAL IDEA SPA (77.867.738-5) | 4/4 | $8.374.040 | no |  | leyó 4 de 4; hallazgos al subir: iva_o_moneda 1 |
| `cot-6-empresa-individual-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 4/4 | $6.094.800 | no |  | no probada |
| `cot-7-empresa-individual-2.xlsx` | Empresa individual 2 (XX.XXX.XXX-X) | 4/4 | $7.518.500 | no |  | no probada |
| `cot-8-ferreaceros-spa.csv` | FERREACEROS SPA (77.201.245-4) | 4/4 | $6.503.080 | no |  | no probada |
| `cot-9-ferreteria-manquehue-spa.xlsx` | FERRETERIA MANQUEHUE SPA (76.171.462-7) | 4/4 | $7.041.900 | no |  | no probada |
| `cot-10-ferrobal-ltda.csv` | FERROBAL LTDA (86.211.800-6) | 4/4 | $5.874.200 | sí |  | no probada |
| `cot-11-oferente-persona-natural-1.xlsx` | Oferente persona natural 1 (XX.XXX.XXX-X) | 4/4 | $7.896.970 | no |  | no probada |
| `cot-12-sociedad-de-inversiones-jach.csv` | SOCIEDAD DE INVERSIONES JACH LIMITADA (77.544.792-3) | 4/4 | $7.562.900 | no |  | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 4 partidas agregadas. Itemizado: 4 partidas, 0 dudosas. Hallazgos vigentes al final: 5 (iva_o_moneda: 5). Detalle en `resultado.json`.
