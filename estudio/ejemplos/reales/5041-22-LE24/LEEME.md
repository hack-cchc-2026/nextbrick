# 5041-22-LE24 · ADQUISICIÓN MATERIALES DE CONSTRUCCIÓN PMHM 2024

Materiales de construcción del programa de mejoramiento de viviendas (PMHM) de Quillón: cemento, áridos, alambre, electrodos, maderas… 99 líneas con cantidades reales; 5 ofertas completas muy parejas en total, con líneas a 9x la mediana.

- **Organismo:** ILUSTRE MUNICIPALIDAD DE QUILLON (DOM), Quillón, Región del Ñuble.
- **Tipo:** LE · moneda Peso Chileno · 99 líneas · monto estimado total $32.200.000 (publicado).
- **Fechas:** publicada 2024-10-03, cierre 2024-10-14, adjudicada 2024-10-30.
- **Adjudicado (suma de líneas, datos abiertos):** MOSIL LIMITADA $26.626.873.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=5041-22-LE24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-10.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas individuales (E.I.R.L. o razón social con nombre de persona) van anonimizados (2); los correos y teléfonos en textos libres se reemplazan.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion4.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-em-co-spa.xlsx` | EM-CO SPA (76.579.017-4) | 99/99 | $26.999.555 | no | Total 1.01x la mediana de las completas; línea 24 a 4.07x la mediana de esa línea. | leyó 99 de 99; hallazgos al subir: iva_o_moneda 1 |
| `cot-2-eirl-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 99/99 | $31.666.310 | no | Total 1.18x la mediana de las completas; línea 83 a 9.55x la mediana de esa línea. | leyó 99 de 99; hallazgos al subir: iva_o_moneda 1 |
| `cot-3-ferreteria-el-maestro-constr.xlsx` | FERRETERIA EL MAESTRO CONSTRUCTOR LIMITADA (77.033.251-6) | 1/99 | $200 | no | Oferta 1 de 99 líneas; línea 1 a 0.00x la mediana de esa línea. | leyó 1 de 1; hallazgos al subir: omision 98 |
| `cot-4-ferreteria-multicomercial-lt.csv` | FERRETERIA MULTICOMERCIAL LTDA (76.313.257-9) | 99/99 | $26.862.049 | no | Total 1.00x la mediana de las completas; línea 55 a 2.37x la mediana de esa línea. | leyó 99 de 99; hallazgos al subir: iva_o_moneda 1 |
| `cot-5-mosil-limitada.xlsx` | MOSIL LIMITADA (76.722.635-7) | 99/99 | $26.626.873 | sí | Total 0.99x la mediana de las completas; línea 2 a 2.38x la mediana de esa línea; adjudicada en 99 línea(s). | leyó 99 de 99; hallazgos al subir: iva_o_moneda 1 |
| `cot-6-persona-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 99/99 | $26.772.495 | no | Total 1.00x la mediana de las completas; línea 83 a 9.37x la mediana de esa línea. | leyó 99 de 99; hallazgos al subir: iva_o_moneda 1 |
| `cot-7-punto-constructor-spa.xlsx` | PUNTO CONSTRUCTOR SPA (77.976.547-4) | 1/99 | $200 | no | Oferta 1 de 99 líneas; línea 1 a 0.00x la mediana de esa línea. | leyó 1 de 1; hallazgos al subir: omision 98 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 99 partidas agregadas. Itemizado: 99 partidas, 0 dudosas. Hallazgos vigentes al final: 201 (iva_o_moneda: 5, omision: 196). Detalle en `resultado.json`.
