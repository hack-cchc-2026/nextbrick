# 1213005-1-LE25 · Servicios de Mantención reparación obra vendida

Mantención y reparación de obra vendida en escuelas de Pozo Almonte (corporación municipal), 9 partidas de unos $67 millones estimados. Dos ofertas completas que difieren menos de 8 %.

- **Organismo:** CORP MUNICIPAL DE DESARROLLO SOCIAL DE POZO ALMONTE (ADMINISTRACION CENTRAL), Pozo Almonte, Región de Tarapacá.
- **Tipo:** LE · moneda Peso Chileno · 9 líneas · monto estimado total $67.400.000 (no visible en la ficha).
- **Fechas:** publicada 2025-01-24, cierre 2025-02-03, adjudicada 2025-02-06.
- **Adjudicado (suma de líneas, datos abiertos):** SERVICIOS INDUSTRIALES MOSCOSO LIMITADA $52.656.345.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1213005-1-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-1.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-1.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (1).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 9/9 | $56.506.247 | no | Empresa individual (anonimizada). Todas sus líneas 3 % a 19 % sobre la otra. | leyó 9 de 9; hallazgos al subir: codigo_dudoso 1 |
| `cot-2-servicios-industriales-mosco.csv` | SERVICIOS INDUSTRIALES MOSCOSO LIMITADA (76.608.750-7) | 9/9 | $52.656.345 | sí | Adjudicada en las 9 líneas. | leyó 9 de 9; hallazgos al subir: codigo_dudoso 1 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 8 partidas agregadas. Itemizado: 8 partidas, 1 dudosas. Hallazgos vigentes al final: 3 (codigo_dudoso: 3). Detalle en `resultado.json`.
