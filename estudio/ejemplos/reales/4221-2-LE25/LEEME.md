# 4221-2-LE25 · MANTENIMIENTO DE VIVIENDAS FISCALES



- **Organismo:** DIRECCION GENERAL DE AERONAUTICA CIVIL (UNIDAD DE COMPRA BIENESTAR SOCIAL ANTOFAGASTA), Antofagasta, Región de Antofagasta.
- **Tipo:** LE · moneda Peso Chileno · 11 líneas · monto estimado total $17.340.666 (publicado).
- **Fechas:** publicada 2025-08-26, cierre 2025-09-11, adjudicada 2025-10-01.
- **Adjudicado (suma de líneas, datos abiertos):** Empresa individual 1 $12.640.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=4221-2-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2025-8.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-8.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (2), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 11/11 | $12.640.000 | adjudicada en 11 líneas | leyó 11 de 11; hallazgos al subir: codigo_dudoso 3 |
| `cot-2-oferente-persona-natural-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 11/11 | $13.780.000 | sin nada llamativo frente a los demás | leyó 11 de 11; hallazgos al subir: codigo_dudoso 3 |
| `cot-3-servicios-ingenieria-obras-c.xlsx` | SERVICIOS, INGENIERIA, OBRAS CIVILES Y MENORES EN CONSTRUCCION RECARVAL LIMITADA (77.779.735-2) | 11/11 | $13.084.800 | sin nada llamativo frente a los demás | leyó 11 de 11; hallazgos al subir: codigo_dudoso 3 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico, el 2026-12-19. Catálogo: 8 partidas agregadas. Itemizado: 8 partidas, 3 dudosas. Hallazgos vigentes al final: 12 (codigo_dudoso: 12). Detalle en `resultado.json`.

**Catálogo:** 3 filas quedaron dudosas al importar (el importador no acepta nombres de más de 120 caracteres y estas descripciones reales son más largas); sus partidas no quedan en el catálogo y las ofertas las marcan como «código dudoso».
