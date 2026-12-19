# 1392-56-LE24 · Servicio reparaciones y remodelaciones en baño de varones de pabellón 3 de la DMC.



- **Organismo:** DIRECCION GENERAL DE AERONAUTICA CIVIL (UNIDAD DE COMPRA DMC), Quinta Normal, Región Metropolitana de Santiago.
- **Tipo:** LE · moneda Peso Chileno · 20 líneas · monto estimado total $18.000.000 (publicado).
- **Fechas:** publicada 2024-11-15, cierre 2024-11-28, adjudicada 2024-12-18.
- **Adjudicado (suma de líneas, datos abiertos):** BEPLAN SPA $17.119.500.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1392-56-LE24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2024-11.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-11.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (0), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-beplan-spa.xlsx` | BEPLAN SPA (77.704.593-8) | 20/20 | $21.219.500 | 3 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L19 6.9x, L5 0.2x, L3 3.2x); adjudicada en 17 líneas | leyó 20 de 20; hallazgos al subir: codigo_dudoso 9 |
| `cot-2-renovak-spa.csv` | RENOVAK SPA (77.967.353-7) | 20/20 | $17.187.640 | 3 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L19 0.1x, L5 6.2x, L3 0.3x) | leyó 20 de 20; hallazgos al subir: codigo_dudoso 9 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico, el 2026-12-19. Catálogo: 11 partidas agregadas. Itemizado: 11 partidas, 9 dudosas. Hallazgos vigentes al final: 27 (codigo_dudoso: 27). Detalle en `resultado.json`.

**Catálogo:** 9 filas quedaron dudosas al importar (el importador no acepta nombres de más de 120 caracteres y estas descripciones reales son más largas); sus partidas no quedan en el catálogo y las ofertas las marcan como «código dudoso».
