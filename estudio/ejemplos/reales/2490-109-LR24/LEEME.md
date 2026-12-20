# 2490-109-LR24 · REPARACIÓN DE VEREDAS EN DISTINTAS UNIDADES VECINALES 2024 COMUNA DE PROVIDENCIA



- **Organismo:** I MUNICIPALIDAD DE PROVIDENCIA (Dirección de Secpla), Providencia, Región Metropolitana de Santiago.
- **Tipo:** LR · moneda Peso Chileno · 4 líneas · monto estimado total $1.275.000.000 (no visible en la ficha).
- **Fechas:** publicada 2024-10-11, cierre 2024-11-25, adjudicada 2025-01-08.
- **Adjudicado (suma de líneas, datos abiertos):** SERCOM SERVICIOS DE CONSTRUCCION Y MANTENCION SPA $950.964.132.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2490-109-LR24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-10.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (0).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-constructora-asfalcura-spa.xlsx` | CONSTRUCTORA ASFALCURA SPA (76.298.660-4) | 4/4 | $1.287.480.775 | no |  | no probada |
| `cot-2-constructora-crea-s-a.csv` | CONSTRUCTORA CREA S.A. (76.065.557-0) | 4/4 | $997.610.320 | no |  | no probada |
| `cot-3-constructora-millancura-spa.xlsx` | CONSTRUCTORA MILLANCURA SPA (76.228.799-4) | 4/4 | $1.017.826.594 | no |  | no probada |
| `cot-4-constructora-ric-spa.csv` | CONSTRUCTORA RIC SPA (76.340.663-6) | 1/4 | $272.609.381 | no |  | no probada |
| `cot-5-inmobiliaria-y-constructora-.xlsx` | Inmobiliaria y Constructora Brinker S.A. (76.462.149-2) | 4/4 | $825.840.484 | no |  | no probada |
| `cot-6-sercom-servicios-de-construc.csv` | SERCOM SERVICIOS DE CONSTRUCCION Y MANTENCION SPA (76.774.900-7) | 4/4 | $950.964.132 | sí |  | no probada |
| `cot-7-vialcorp-spa.xlsx` | VIALCORP SPA (77.066.741-0) | 4/4 | $1.062.502.816 | no |  | no probada |
| `cot-8-ymt-ingenieria-y-construccio.csv` | YMT INGENIERIA Y CONSTRUCCION LIMITADA (76.085.148-5) | 4/4 | $1.136.260.000 | no |  | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 4 partidas agregadas. Itemizado: no se pudo crear (la carga falló). Hallazgos vigentes al final: 0 (ninguno). Detalle en `resultado.json`.
