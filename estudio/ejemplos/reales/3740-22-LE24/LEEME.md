# 3740-22-LE24 · CONSTRUCCION 3 BOX CLINICOS MULTIPROPOSITO Y EQUIP. PSR JEREMIAS CORTES

Construcción de 3 box clínicos y equipamiento en la posta rural Jeremías Cortés (Huasco): tabiquería, terminaciones, mobiliario a medida y equipos, 33 líneas. Dos ofertas completas.

- **Organismo:** I MUNICIPALIDAD DE HUASCO (Depto. Salud), Huasco, Región de Atacama.
- **Tipo:** LE · moneda Peso Chileno · 33 líneas · monto estimado total $33.000.000 (publicado).
- **Fechas:** publicada 2024-11-28, cierre 2024-12-09, adjudicada 2024-12-13.
- **Adjudicado (suma de líneas, datos abiertos):** SERVICIO Y MANTENCION INDUSTRIAL   MAXBORG SPA $27.925.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=3740-22-LE24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-11.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-11.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (0).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-obras-civiles-comercializado.xlsx` | OBRAS CIVILES COMERCIALIZADORA Y SERVICIOS JAMENOR LIMITADA (76.408.791-7) | 33/33 | $23.599.998 | no | Más barata en total ($23,6 millones) pero no adjudicada. Línea 25 a 0,22x de la otra y línea 6 a 1,85x. | leyó 33 de 33; hallazgos al subir: codigo_dudoso 2 |
| `cot-2-servicio-y-mantencion-indust.csv` | SERVICIO Y MANTENCION INDUSTRIAL MAXBORG SPA (77.556.583-7) | 33/33 | $27.925.000 | sí | Adjudicada en las 33 líneas ($27,9 millones). | leyó 33 de 33; hallazgos al subir: codigo_dudoso 2 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 31 partidas agregadas. Itemizado: 31 partidas, 2 dudosas. Hallazgos vigentes al final: 6 (codigo_dudoso: 6). Detalle en `resultado.json`.
