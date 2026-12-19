# 3143-10-LE25 · CONTRATO DE SUMINISTRO DE OBRAS MENORES AÑO 2025 MUNICIPALIDAD DE LAGO RANCO

Contrato de suministro de obras menores 2025 de Lago Ranco (DAEM, municipalidad, salud). La línea es «1 unidad» pero unos cotizan el valor hora (~$13.000) y otros el contrato completo (hasta $89 millones): totales de 0,7x a 2.000x la mediana. Caso extremo para unidad mal interpretada.

- **Organismo:** I MUNICIPALIDAD DE LAGO RANCO (Departamento de Secplan), Lago Ranco, Región de Los Ríos.
- **Tipo:** LE · moneda Peso Chileno · 3 líneas · monto estimado total $68.034.000 (no visible en la ficha).
- **Fechas:** publicada 2025-03-24, cierre 2025-04-04, adjudicada 2025-05-29.
- **Adjudicado (suma de líneas, datos abiertos):** Empresa individual 1 $3.000.000; Oferente persona natural 1 $1.150.040; Oferente persona natural 2 $64.500; Oferente persona natural 5 $45.000; CONSTRUCTORA E INMOBILIARIA CONAM SPA $39.300; Empresa individual 2 $39.000; CONSTRUCTORA DEL CAULLE SPA $37.500; FELEC SPA $33.300.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=3143-10-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-3.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-3.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas individuales (E.I.R.L. o razón social con nombre de persona) van anonimizados (12); los correos y teléfonos en textos libres se reemplazan.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion4.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-2p-ingenieria-y-construccion.xlsx` | 2P INGENIERIA Y CONSTRUCCION SPA (78.014.295-2) | 1/3 | $89.460.265 | no | Oferta 1 de 3 líneas; línea 1 a 4160.94x la mediana de esa línea. | leyó 1 de 1; hallazgos al subir: codigo_dudoso 1 |
| `cot-2-constructora-del-caulle-spa.csv` | CONSTRUCTORA DEL CAULLE SPA (77.535.748-7) | 3/3 | $37.500 | sí | Total 0.83x la mediana de las completas; adjudicada en 3 línea(s). | leyó 3 de 3; hallazgos al subir: codigo_dudoso 3 |
| `cot-3-constructora-e-inmobiliaria-.xlsx` | CONSTRUCTORA E INMOBILIARIA CONAM SPA (77.285.937-6) | 3/3 | $39.300 | sí | Total 0.87x la mediana de las completas; adjudicada en 3 línea(s). | leyó 3 de 3; hallazgos al subir: codigo_dudoso 3 |
| `cot-4-control-de-plagas-kako-rat-s.csv` | CONTROL DE PLAGAS KAKO RAT SPA (77.327.635-8) | 1/3 | $670.000 | no | Oferta 1 de 3 líneas; línea 3 a 36.71x la mediana de esa línea. | leyó 1 de 1; hallazgos al subir: codigo_dudoso 1 |
| `cot-5-eirl-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 3/3 | $3.000.000 | sí | Total 66.67x la mediana de las completas; línea 2 a 54.79x la mediana de esa línea; adjudicada en 3 línea(s). | leyó 3 de 3; hallazgos al subir: codigo_dudoso 3 |
| `cot-6-eirl-2.csv` | Empresa individual 2 (XX.XXX.XXX-X) | 3/3 | $39.000 | sí | Total 0.87x la mediana de las completas; adjudicada en 3 línea(s). | leyó 3 de 3; hallazgos al subir: codigo_dudoso 3 |
| `cot-7-eirl-3.xlsx` | Empresa individual 3 (XX.XXX.XXX-X) | 3/3 | $1.450.800 | no | Total 32.24x la mediana de las completas; línea 2 a 26.50x la mediana de esa línea. | leyó 3 de 3; hallazgos al subir: codigo_dudoso 3 |
| `cot-8-eirl-4.csv` | Empresa individual 4 (XX.XXX.XXX-X) | 3/3 | $46.534.080 | no | Total 1034.09x la mediana de las completas; línea 2 a 849.94x la mediana de esa línea. | leyó 3 de 3; hallazgos al subir: codigo_dudoso 3 |
| `cot-9-eirl-5.xlsx` | Empresa individual 5 (XX.XXX.XXX-X) | 3/3 | $90.092.460 | no | Total 2002.05x la mediana de las completas; línea 2 a 1883.31x la mediana de esa línea. | leyó 3 de 3; hallazgos al subir: codigo_dudoso 3 |
| `cot-10-felec-spa.csv` | FELEC SPA (77.507.516-3) | 3/3 | $33.300 | sí | Total 0.74x la mediana de las completas; adjudicada en 3 línea(s). | leyó 3 de 3; hallazgos al subir: codigo_dudoso 3 |
| `cot-11-persona-1.xlsx` | Oferente persona natural 1 (XX.XXX.XXX-X) | 2/3 | $1.150.040 | sí | Oferta 2 de 3 líneas; línea 2 a 36.16x la mediana de esa línea; adjudicada en 2 línea(s). | leyó 2 de 2; hallazgos al subir: codigo_dudoso 2 |
| `cot-12-persona-2.csv` | Oferente persona natural 2 (XX.XXX.XXX-X) | 3/3 | $64.500 | sí | Total 1.43x la mediana de las completas; adjudicada en 3 línea(s). | leyó 3 de 3; hallazgos al subir: codigo_dudoso 3 |
| `cot-13-persona-3.xlsx` | Oferente persona natural 3 (XX.XXX.XXX-X) | 3/3 | $40.500 | no | Total 0.90x la mediana de las completas. | leyó 3 de 3; hallazgos al subir: codigo_dudoso 3 |
| `cot-14-persona-4.csv` | Oferente persona natural 4 (XX.XXX.XXX-X) | 1/3 | $51.410.542 | no | Oferta 1 de 3 líneas; línea 1 a 2391.19x la mediana de esa línea. | leyó 1 de 1; hallazgos al subir: codigo_dudoso 1 |
| `cot-15-persona-5.xlsx` | Oferente persona natural 5 (XX.XXX.XXX-X) | 3/3 | $45.000 | sí | Total 1.00x la mediana de las completas; adjudicada en 3 línea(s). | leyó 3 de 3; hallazgos al subir: codigo_dudoso 3 |
| `cot-16-persona-6.csv` | Oferente persona natural 6 (XX.XXX.XXX-X) | 3/3 | $45.000 | no | Total 1.00x la mediana de las completas. | leyó 3 de 3; hallazgos al subir: codigo_dudoso 3 |
| `cot-17-persona-7.xlsx` | Oferente persona natural 7 (XX.XXX.XXX-X) | 3/3 | $105.000 | no | Total 2.33x la mediana de las completas. | leyó 3 de 3; hallazgos al subir: codigo_dudoso 3 |
| `cot-18-servi-lafquen-spa.csv` | SERVI LAFQUEN SPA (77.210.734-K) | 1/3 | $1 | no | Oferta 1 de 3 líneas; línea 1 a 0.00x la mediana de esa línea. | leyó 1 de 1; hallazgos al subir: codigo_dudoso 1 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 0 partidas agregadas. Itemizado: 0 partidas, 3 dudosas. Hallazgos vigentes al final: 48 (codigo_dudoso: 48). Detalle en `resultado.json`.
