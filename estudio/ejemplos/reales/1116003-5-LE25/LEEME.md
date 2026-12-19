# 1116003-5-LE25 · MANTENIMIENTO DE INFRAESTRUCTURA Y NORMALIZACION ELECTRICA



- **Organismo:** DIRECCION GENERAL DE AERONAUTICA CIVIL (RED SECUNDARIA Y PEQUEÑOS AD Z NORTE), Antofagasta, Región de Antofagasta.
- **Tipo:** LE · moneda Peso Chileno · 15 líneas · monto estimado total $14.500.000 (publicado).
- **Fechas:** publicada 2025-06-04, cierre 2025-06-19, adjudicada 2025-07-04.
- **Adjudicado (suma de líneas, datos abiertos):** ISCIMAX LIMITADA $12.150.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1116003-5-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2025-6.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-6.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (0), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-iscimax-limitada.xlsx` | ISCIMAX LIMITADA (76.323.214-k) | 15/15 | $13.750.000 | 2 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L9 0.2x, L12 0.3x); adjudicada en 10 líneas | leyó 15 de 15; hallazgos al subir: codigo_dudoso 2 |
| `cot-2-semitec-industrial-spa.csv` | SEMITEC INDUSTRIAL SPA (77.910.604-7) | 15/15 | $18.684.717 | 2 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L9 6.4x, L12 3.0x) | leyó 15 de 15; hallazgos al subir: codigo_dudoso 2 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico, el 2026-12-19. Catálogo: 13 partidas agregadas. Itemizado: 13 partidas, 2 dudosas. Hallazgos vigentes al final: 6 (codigo_dudoso: 6). Detalle en `resultado.json`.

**Catálogo:** 2 filas quedaron dudosas al importar (el importador no acepta nombres de más de 120 caracteres y estas descripciones reales son más largas); sus partidas no quedan en el catálogo y las ofertas las marcan como «código dudoso».
