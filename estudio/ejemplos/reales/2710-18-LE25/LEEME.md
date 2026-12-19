# 2710-18-LE25 · MEJORAMIENTO DE CIERRE PERIMETRAL PARA CENTROS APS

Construcción de cierres perimetrales en 4 centros APS de Ovalle (una línea por recinto). Cinco oferentes, dos de ellos personas naturales que ofertan solo 2 líneas.

- **Organismo:** MUNICIPALIDAD DE OVALLE (Depto. de Salud e Higiene Ambiental), Ovalle, Región de Coquimbo.
- **Tipo:** LE · moneda Peso Chileno · 4 líneas · monto estimado total $57.178.548 (publicado).
- **Fechas:** publicada 2025-02-25, cierre 2025-03-07, adjudicada 2025-04-01.
- **Adjudicado (suma de líneas, datos abiertos):** Empresa individual 1 $46.821.150.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2710-18-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-2.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-2.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (3).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-eleva-360-spa.xlsx` | ELEVA 360 SPA (77.803.533-2) | 4/4 | $45.518.780 | no | Completa y la más barata en total, no adjudicada. | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-2-empresa-individual-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 4/4 | $46.821.150 | sí | Empresa individual (anonimizada). Adjudicada en las 4 líneas. | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-3-ingenieria-en-gas-y-electric.xlsx` | INGENIERIA EN GAS Y ELECTRICIDAD LIMITADA (76.041.149-3) | 4/4 | $58.000.000 | no | La más cara: 1,2x a 1,3x. | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-4-oferente-persona-natural-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 2/4 | $25.286.460 | no | Persona natural (anonimizada). Solo 2 líneas. | leyó 2 de 2; hallazgos al subir: omision 2 |
| `cot-5-oferente-persona-natural-2.xlsx` | Oferente persona natural 2 (XX.XXX.XXX-X) | 2/4 | $21.915.000 | no | Persona natural (anonimizada). Solo 2 líneas. | leyó 2 de 2; hallazgos al subir: omision 2 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 4 partidas agregadas. Itemizado: 4 partidas, 0 dudosas. Hallazgos vigentes al final: 4 (omision: 4). Detalle en `resultado.json`.
