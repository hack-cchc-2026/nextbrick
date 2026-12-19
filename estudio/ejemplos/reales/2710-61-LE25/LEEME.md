# 2710-61-LE25 · MANTENCIÓN PREVENTIVA Y REPARATIVA TECHUMBRES APS

Mantención de techumbres de centros APS de Ovalle: una línea por recinto. Tres constructoras.

- **Organismo:** MUNICIPALIDAD DE OVALLE (Depto. de Salud e Higiene Ambiental), Ovalle, Región de Coquimbo.
- **Tipo:** LE · moneda Peso Chileno · 6 líneas · monto estimado total $41.307.553 (publicado).
- **Fechas:** publicada 2025-06-26, cierre 2025-07-07, adjudicada 2025-09-02.
- **Adjudicado (suma de líneas, datos abiertos):** CONSTRUCTORA GARCÍA ASOCIADOS SPA $16.168.196.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2710-61-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-6.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-6.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (0).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-constructora-garcia-asociado.xlsx` | CONSTRUCTORA GARCÍA ASOCIADOS SPA (77.785.587-5) | 2/6 | $16.168.196 | sí | Solo 2 de 6 líneas, y le adjudicaron esas 2. | leyó 2 de 2; hallazgos al subir: omision 4 |
| `cot-2-constructora-guayacan-spa.csv` | CONSTRUCTORA GUAYACÁN SPA (76.552.684-1) | 6/6 | $28.997.301 | no | Completa, la más barata (0,86x). | leyó 6 de 6; hallazgos al subir: ninguno |
| `cot-3-sociedad-comercial-e-ingenie.xlsx` | SOCIEDAD COMERCIAL E INGENIERÍA ENTRE CORDILLERA SPA (77.791.605-K) | 6/6 | $33.822.451 | no | Completa, la más cara. | leyó 6 de 6; hallazgos al subir: iva_o_moneda 1 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 6 partidas agregadas. Itemizado: 6 partidas, 0 dudosas. Hallazgos vigentes al final: 5 (iva_o_moneda: 1, omision: 4). Detalle en `resultado.json`.
