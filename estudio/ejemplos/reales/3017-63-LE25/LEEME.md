# 3017-63-LE25 · MATERIALES DE CONSTRUCCION Y ARRIENDO DE MAQUINARIAS PROYECTO 789 PMU-E

Materiales de construcción y arriendo de maquinaria para un proyecto PMU-E de Lota. 161 líneas y 6 ofertas completas. Una oferta (MACOV) suma solo 8 % de la mediana: líneas con P.U. absurdamente bajos o cantidades distintas. Adjudicada completa a una sola empresa.

- **Organismo:** I MUNICIPALIDAD DE LOTA (Departamento de Adquisiciones), Lota, Región del Biobío.
- **Tipo:** LE · moneda Peso Chileno · 161 líneas · monto estimado total $18.307.835 (publicado).
- **Fechas:** publicada 2025-09-02, cierre 2025-09-12, adjudicada 2025-10-23.
- **Adjudicado (suma de líneas, datos abiertos):** OSAN SPA $10.962.095.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=3017-63-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-9.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-9.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas individuales (E.I.R.L. o razón social con nombre de persona) van anonimizados (2); los correos y teléfonos en textos libres se reemplazan.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion4.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-comercializadora-nuevo-dia-s.xlsx` | COMERCIALIZADORA NUEVO DÍA SPA (78.224.736-0) | 161/161 | $13.042.153 | no | Total 1.25x la mediana de las completas; línea 66 a 8.01x la mediana de esa línea. | leyó 161 de 161; hallazgos al subir: iva_o_moneda 1, codigo_dudoso 1, omision 11 |
| `cot-2-eirl-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 1/161 | $59.700 | no | Oferta 1 de 161 líneas. | leyó 1 de 1; hallazgos al subir: omision 159 |
| `cot-3-macov-spa.xlsx` | MACOV SPA (78.209.294-4) | 161/161 | $836.423 | no | Total 0.08x la mediana de las completas; línea 119 a 2.82x la mediana de esa línea. | leyó 161 de 161; hallazgos al subir: iva_o_moneda 1, codigo_dudoso 1, omision 11 |
| `cot-4-mosil-limitada.csv` | MOSIL LIMITADA (76.722.635-7) | 161/161 | $9.920.674 | no | Total 0.95x la mediana de las completas; línea 57 a 3.32x la mediana de esa línea. | leyó 161 de 161; hallazgos al subir: iva_o_moneda 1, codigo_dudoso 1, omision 11 |
| `cot-5-multicomercial-chillan-limit.xlsx` | MULTICOMERCIAL CHILLÁN LIMITADA (76.465.237-1) | 161/161 | $13.578.088 | no | Total 1.30x la mediana de las completas; línea 71 a 9.24x la mediana de esa línea. | leyó 161 de 161; hallazgos al subir: iva_o_moneda 1, codigo_dudoso 1, omision 11 |
| `cot-6-osan-spa.csv` | OSAN SPA (78.105.248-5) | 161/161 | $10.962.095 | sí | Total 1.05x la mediana de las completas; línea 71 a 6.25x la mediana de esa línea; adjudicada en 161 línea(s). | leyó 161 de 161; hallazgos al subir: iva_o_moneda 1, codigo_dudoso 1, omision 11 |
| `cot-7-persona-1.xlsx` | Oferente persona natural 1 (XX.XXX.XXX-X) | 161/161 | $9.937.763 | no | Total 0.95x la mediana de las completas; línea 132 a 5.94x la mediana de esa línea. | leyó 161 de 161; hallazgos al subir: iva_o_moneda 1, codigo_dudoso 1, omision 11 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 160 partidas agregadas. Itemizado: 160 partidas, 1 dudosas. Hallazgos vigentes al final: 238 (iva_o_moneda: 6, codigo_dudoso: 7, omision: 225). Detalle en `resultado.json`.
