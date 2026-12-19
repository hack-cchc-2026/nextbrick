# 2711-42-LP25 · NORMALIZACIÓN DE REDES DE GAS ESCUELAS DEM OVALLE

Normalización de redes de gas de escuelas del DEM de Ovalle, en 4 sectores (una línea por sector), unos $100 millones.

- **Organismo:** MUNICIPALIDAD DE OVALLE (Municipalidad de Ovalle - Educación), Ovalle, Región de Coquimbo.
- **Tipo:** LP · moneda Peso Chileno · 4 líneas · monto estimado total $102.650.891 (no visible en la ficha).
- **Fechas:** publicada 2025-07-25, cierre 2025-08-27, adjudicada 2025-10-20.
- **Adjudicado (suma de líneas, datos abiertos):** INGENIERIA Y SERVICIOS PROPANO LIMITADA $70.097.625.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2711-42-LP25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-7.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-7.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (0).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-four-service-spa.xlsx` | FOUR SERVICE SPA (77.508.217-8) | 4/4 | $99.571.364 | no | La más cara: 1,3x a 1,4x en las 4 líneas. | leyó 4 de 4; hallazgos al subir: iva_o_moneda 1 |
| `cot-2-ingenieria-en-gas-y-electric.csv` | INGENIERIA EN GAS Y ELECTRICIDAD LIMITADA (76.041.149-3) | 4/4 | $74.354.541 | no | Completa, en la mediana. | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-3-ingenieria-y-servicios-propa.xlsx` | INGENIERIA Y SERVICIOS PROPANO LIMITADA (76.355.751-0) | 4/4 | $70.097.625 | sí | Adjudicada en las 4 líneas (la más barata). | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-4-r-y-m-instalaciones-spa.csv` | R Y M INSTALACIONES SPA (76.905.299-2) | 4/4 | $76.335.750 | no | Completa, en la mediana. | leyó 4 de 4; hallazgos al subir: ninguno |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 4 partidas agregadas. Itemizado: 4 partidas, 0 dudosas. Hallazgos vigentes al final: 1 (iva_o_moneda: 1). Detalle en `resultado.json`.
