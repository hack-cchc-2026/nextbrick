# 552975-35-LE25 · EJECUCIÓN OBRAS DE INVIERNO 2025 - Readjudicada en Id 552975-35-R125

Obras de invierno 2025 de la Corporación de Desarrollo Social de Providencia: reparación y pintura de cielos de salas, instalación eléctrica de aires acondicionados, habilitación de oficinas y división de una sala. 5 líneas globales y 17 oferentes: el caso con más ofertas por partida.

- **Organismo:** CORP DE DESARROLLO SOCIAL DE PROVIDENCIA (CDSP), Providencia, Región Metropolitana de Santiago.
- **Tipo:** LE · moneda Peso Chileno · 5 líneas · monto estimado total $68.100.000 (no visible en la ficha).
- **Fechas:** publicada 2025-05-26, cierre 2025-06-10, adjudicada 2025-06-18.
- **Adjudicado (suma de líneas, datos abiertos):** Empresa individual 1 $23.863.625; ECUACLIMA CLIMATIZACIONES SPA $12.752.922; RNB INGENIEROS SPA $5.387.500; PARCUM SPA $2.503.516.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=552975-35-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-5.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-5.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (4).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-az-spa.xlsx` | AZ SPA (76.784.938-9) | 5/5 | $63.552.790 | no |  | leyó 5 de 5; hallazgos al subir: ninguno |
| `cot-2-beplan-spa.csv` | BEPLAN SPA (77.704.593-8) | 3/5 | $28.209.367 | no |  | leyó 3 de 3; hallazgos al subir: omision 2 |
| `cot-3-constructora-san-alfonso-spa.xlsx` | CONSTRUCTORA SAN ALFONSO SPA (76.613.939-6) | 5/5 | $104.951.490 | no | Casi el doble de la mediana (1,88x) con las 5 líneas. | leyó 5 de 5; hallazgos al subir: ninguno |
| `cot-4-ecuaclima-climatizaciones-sp.csv` | ECUACLIMA CLIMATIZACIONES SPA (76.602.609-5) | 1/5 | $12.752.922 | sí | Especialista: oferta solo la línea de climatización y se la adjudican. | leyó 1 de 1; hallazgos al subir: omision 4 |
| `cot-5-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 5/5 | $50.372.000 | sí | La más barata con las 5 líneas; adjudicada en 2. | leyó 5 de 5; hallazgos al subir: ninguno |
| `cot-6-empresa-individual-2.csv` | Empresa individual 2 (XX.XXX.XXX-X) | 4/5 | $38.058.480 | no |  | no probada |
| `cot-7-empresa-individual-3.xlsx` | Empresa individual 3 (XX.XXX.XXX-X) | 5/5 | $55.749.535 | no |  | no probada |
| `cot-8-grupo-koyam-construcciones-s.csv` | GRUPO KOYAM CONSTRUCCIONES SPA (77.867.537-4) | 5/5 | $64.865.344 | no |  | no probada |
| `cot-9-ingenieria-construccion-y-se.xlsx` | INGENIERIA CONSTRUCCION Y SERVICIOS BALOC SPA (77.546.398-8) | 5/5 | $53.117.870 | no |  | no probada |
| `cot-10-ingenieria-nfl-spa.csv` | INGENIERÍA NFL SPA (77.569.866-7) | 1/5 | $2.646.000 | no | Oferta una sola línea. | no probada |
| `cot-11-ingenieria-y-construccion-di.xlsx` | INGENIERÍA Y CONSTRUCCIÓN DIVERSA LIMITADA (77.913.341-9) | 2/5 | $20.502.892 | no |  | no probada |
| `cot-12-innicia-group-spa.csv` | INNICIA GROUP SPA (76.844.003-4) | 5/5 | $53.015.084 | no |  | no probada |
| `cot-13-luxarq-spa.xlsx` | LUXARQ SPA (76.345.341-3) | 3/5 | $39.921.771 | no |  | no probada |
| `cot-14-oferente-persona-natural-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 5/5 | $52.858.836 | no |  | no probada |
| `cot-15-parcum-spa.xlsx` | PARCUM SPA (77.659.056-8) | 4/5 | $33.558.598 | sí |  | no probada |
| `cot-16-rnb-ingenieros-spa.csv` | RNB INGENIEROS SPA (78.150.974-4) | 3/5 | $29.607.563 | sí |  | no probada |
| `cot-17-servicios-de-ingenieria-y-ma.xlsx` | SERVICIOS DE INGENIERÍA Y MANTENIMIENTOS GENERALES SPA (77.973.773-K) | 5/5 | $56.710.478 | no |  | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 5 partidas agregadas. Itemizado: 5 partidas, 0 dudosas. Hallazgos vigentes al final: 6 (omision: 6). Detalle en `resultado.json`.
