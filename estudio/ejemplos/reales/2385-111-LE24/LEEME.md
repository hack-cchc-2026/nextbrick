# 2385-111-LE24 · MATERIALES DE CONSTRUCCIÓN DIMAO

Materiales de construcción para la Dirección de Medio Ambiente, Aseo y Ornato de Calama: pinturas, cementos, fijaciones, 45 líneas. Cuatro ofertas completas y una parcial.

- **Organismo:** I MUNICIPALIDAD DE CALAMA (ADQUISICIONES), , Región de Antofagasta.
- **Tipo:** LE · moneda Peso Chileno · 45 líneas · monto estimado total $12.485.000 (no visible en la ficha).
- **Fechas:** publicada 2024-11-29, cierre 2024-12-10, adjudicada 2025-01-08.
- **Adjudicado (suma de líneas, datos abiertos):** ALTO LOA FERRETERIA SPA $8.732.057.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2385-111-LE24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-11.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-11.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (0).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-abastecedora-debernardi-spa.xlsx` | ABASTECEDORA DEBERNARDI SPA (77.222.225-4) | 45/45 | $9.168.783 | no | Completa, la segunda más barata. | leyó 45 de 45; hallazgos al subir: ninguno |
| `cot-2-alto-loa-ferreteria-spa.csv` | ALTO LOA FERRETERIA SPA (77.817.386-7) | 45/45 | $8.732.057 | sí | Adjudicada en las 45 líneas (la más barata). Línea 26 a 3,2x la mediana. | leyó 45 de 45; hallazgos al subir: ninguno |
| `cot-3-fast-efficiency-spa.xlsx` | FAST EFFICIENCY SPA (77.219.092-1) | 45/45 | $10.960.341 | no | La más cara; línea 24 a 2,9x. | leyó 45 de 45; hallazgos al subir: iva_o_moneda 1 |
| `cot-4-gatica-hermanos-spa.csv` | GATICA HERMANOS SPA (76.797.702-6) | 45/45 | $10.084.478 | no | Completa; línea 45 a 2,5x. | leyó 45 de 45; hallazgos al subir: ninguno |
| `cot-5-sociedad-industrial-y-comerc.xlsx` | SOCIEDAD INDUSTRIAL Y COMERCIAL UCAM SPA (77.925.829-7) | 14/45 | $2.260.100 | no | Parcial: solo 14 de 45 líneas (omisiones). | leyó 14 de 14; hallazgos al subir: omision 31 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 45 partidas agregadas. Itemizado: 45 partidas, 0 dudosas. Hallazgos vigentes al final: 31 (omision: 31). Detalle en `resultado.json`.
