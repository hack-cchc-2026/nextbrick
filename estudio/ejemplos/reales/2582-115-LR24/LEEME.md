# 2582-115-LR24 · MEJORAMIENTO ZONAS JUEGOS INFANTILES COMUNA SANTIA



- **Organismo:** I MUNICIPALIDAD DE SANTIAGO (SECPLAN), Santiago, Región Metropolitana de Santiago.
- **Tipo:** LR · moneda Peso Chileno · 6 líneas · monto estimado total $901.020.000 (no visible en la ficha).
- **Fechas:** publicada 2024-11-19, cierre 2024-12-20, adjudicada 2025-07-25.
- **Adjudicado (suma de líneas, datos abiertos):** INFRAESTRUCTURAS DEPORTIVAS Y RECREACIONALES CHILE SPA $614.828.350; Empresa individual 1 $108.371.621.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2582-115-LR24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-11.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-11.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (1).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 6/6 | $709.880.798 | sí |  | leyó 6 de 6; hallazgos al subir: ninguno |
| `cot-2-infraestructuras-deportivas-.csv` | INFRAESTRUCTURAS DEPORTIVAS Y RECREACIONALES CHILE SPA (76.176.585-k) | 5/6 | $614.828.350 | sí |  | leyó 5 de 5; hallazgos al subir: omision 1 |
| `cot-3-inversiones-ocat-chile-spa.xlsx` | INVERSIONES OCAT CHILE SPA (77.062.534-3) | 6/6 | $608.656.946 | no |  | leyó 6 de 6; hallazgos al subir: ninguno |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 6 partidas agregadas. Itemizado: 6 partidas, 0 dudosas. Hallazgos vigentes al final: 1 (omision: 1). Detalle en `resultado.json`.
