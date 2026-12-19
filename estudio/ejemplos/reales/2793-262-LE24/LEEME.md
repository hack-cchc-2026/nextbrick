# 2793-262-LE24 · MATERIALES DE CONSTRUCCIÓN PARA OMIL Y PLANETARIO



- **Organismo:** Municipalidad de Huechuraba (Municipalidad de Huechuraba), Huechuraba, Región Metropolitana de Santiago.
- **Tipo:** LE · moneda Peso Chileno · 29 líneas · monto estimado total $5.500.000 (no visible en la ficha).
- **Fechas:** publicada 2024-10-10, cierre 2024-10-18, adjudicada 2024-11-12.
- **Adjudicado (suma de líneas, datos abiertos):** COMERCIAL  E  INVERSIONES  EL PINTOR  SPA $3.553.227.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2793-262-LE24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-10.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (4).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-alma-inversiones-spa.xlsx` | ALMA INVERSIONES SPA (77.804.752-7) | 29/29 | $7.766.707 | no |  | leyó 29 de 29; hallazgos al subir: omision 1 |
| `cot-2-autoservicio-ferretero-san-m.csv` | AUTOSERVICIO FERRETERO SAN MIGUEL LTDA (78.069.140-9) | 29/29 | $4.421.436 | no |  | leyó 29 de 29; hallazgos al subir: omision 1 |
| `cot-3-centro-comercial-vicuna-mack.xlsx` | CENTRO COMERCIAL VICUNA MACKENNA LTDA (79.862.000-2) | 29/29 | $4.081.612 | no |  | leyó 29 de 29; hallazgos al subir: omision 1 |
| `cot-4-comercial-e-inversiones-el-p.csv` | COMERCIAL E INVERSIONES EL PINTOR SPA (76.012.817-1) | 29/29 | $3.553.227 | sí |  | leyó 29 de 29; hallazgos al subir: omision 1 |
| `cot-5-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 29/29 | $4.012.469 | no |  | leyó 29 de 29; hallazgos al subir: omision 1 |
| `cot-6-empresa-individual-2.csv` | Empresa individual 2 (XX.XXX.XXX-X) | 29/29 | $3.810.225 | no |  | no probada |
| `cot-7-empresa-individual-3.xlsx` | Empresa individual 3 (XX.XXX.XXX-X) | 29/29 | $5.166.463 | no |  | no probada |
| `cot-8-ferreteria-manquehue-spa.csv` | FERRETERIA MANQUEHUE SPA (76.171.462-7) | 29/29 | $4.974.950 | no |  | no probada |
| `cot-9-inversiones-vialpa-limitada.xlsx` | INVERSIONES VIALPA LIMITADA (77.429.657-3) | 29/29 | $5.619.939 | no |  | no probada |
| `cot-10-oferente-persona-natural-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 29/29 | $4.586.200 | no |  | no probada |
| `cot-11-sociedad-comercial-m-t-spa.xlsx` | SOCIEDAD COMERCIAL M&T SPA (77.540.301-2) | 29/29 | $5.816.765 | no |  | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 29 partidas agregadas. Itemizado: 29 partidas, 0 dudosas. Hallazgos vigentes al final: 5 (omision: 5). Detalle en `resultado.json`.
