# 2766-201-L124 · TRABAJOS VARIOS CESFAM COMUNA DE LA CISTERNA



- **Organismo:** I MUNICIPALIDAD DE LA CISTERNA (SALUD), La Cisterna, Región Metropolitana de Santiago.
- **Tipo:** L1 · moneda Peso Chileno · 4 líneas · monto estimado total $6.729.400 (publicado).
- **Fechas:** publicada 2024-12-04, cierre 2024-12-13, adjudicada 2024-12-19.
- **Adjudicado (suma de líneas, datos abiertos):** CRISTALTEC SPA $5.641.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2766-201-L124

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-12.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-12.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (1).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-cristaltec-spa.xlsx` | CRISTALTEC SPA (77.013.712-8) | 4/4 | $5.641.000 | sí |  | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-2-eme-al-cubo-spa.csv` | EME AL CUBO SPA (77.761.542-4) | 4/4 | $4.650.000 | no |  | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-3-oferente-persona-natural-1.xlsx` | Oferente persona natural 1 (XX.XXX.XXX-X) | 4/4 | $6.340.000 | no |  | leyó 4 de 4; hallazgos al subir: ninguno |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 4 partidas agregadas. Itemizado: 4 partidas, 0 dudosas. Hallazgos vigentes al final: 0 (ninguno). Detalle en `resultado.json`.
