# 1013609-3-LE25 · Servicio instalación y cambio de ventanas cas OF



- **Organismo:** DIVISION LOGISTICA DEL EJERCITO (Jef Adm. y Logistica - Campo Militar "Antofagasta"), Antofagasta, Región de Antofagasta.
- **Tipo:** LE · moneda Peso Chileno · 6 líneas · monto estimado total $31.092.436 (no visible en la ficha).
- **Fechas:** publicada 2025-07-09, cierre 2025-07-21, adjudicada 2025-08-11.
- **Adjudicado (suma de líneas, datos abiertos):** JSL INGENIERIA SPA $27.720.916.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1013609-3-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2025-7.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-7.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (0), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-jsl-ingenieria-spa.xlsx` | JSL INGENIERIA SPA (77.117.311-K) | 6/6 | $27.720.916 | adjudicada en 6 líneas | leyó 6 de 6; hallazgos al subir: codigo_dudoso 6 |
| `cot-2-servicios-ventas-y-tecnologi.csv` | SERVICIOS, VENTAS Y TECNOLOGÍA CMP LIMITADA (76.372.879-k) | 6/6 | $30.315.875 | sin nada llamativo frente a los demás | leyó 6 de 6; hallazgos al subir: codigo_dudoso 6 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico, el 2026-12-19. Catálogo: 0 partidas agregadas. Itemizado: 0 partidas, 6 dudosas. Hallazgos vigentes al final: 18 (codigo_dudoso: 18). Detalle en `resultado.json`.

**Catálogo:** 6 filas quedaron dudosas al importar (el importador no acepta nombres de más de 120 caracteres y estas descripciones reales son más largas); sus partidas no quedan en el catálogo y las ofertas las marcan como «código dudoso».
