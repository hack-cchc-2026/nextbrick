# 1392-47-LE24 · Servicio de Habilitación de Baños y Remodelaciones



- **Organismo:** DIRECCION GENERAL DE AERONAUTICA CIVIL (UNIDAD DE COMPRA DMC), Quinta Normal, Región Metropolitana de Santiago.
- **Tipo:** LE · moneda Peso Chileno · 22 líneas · monto estimado total $27.000.000 (publicado).
- **Fechas:** publicada 2024-10-11, cierre 2024-10-25, adjudicada 2024-11-15.
- **Adjudicado (suma de líneas, datos abiertos):** CONSTRUCTORA ALFA Y OMEGA SPA $22.113.049.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1392-47-LE24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2024-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-10.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (0), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-constructora-alfa-y-omega-sp.xlsx` | CONSTRUCTORA ALFA Y OMEGA SPA (77.209.755-7) | 22/22 | $22.113.049 | 3 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L12 4.5x, L1 0.3x, L15 3.2x); adjudicada en 22 líneas | leyó 22 de 22; hallazgos al subir: codigo_dudoso 4 |
| `cot-2-soneka-spa.csv` | SONEKA SPA (77.492.381-0) | 22/22 | $19.314.057 | 3 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L12 0.2x, L1 3.3x, L15 0.3x) | leyó 22 de 22; hallazgos al subir: codigo_dudoso 4 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico, el 2026-12-19. Catálogo: 18 partidas agregadas. Itemizado: 18 partidas, 4 dudosas. Hallazgos vigentes al final: 12 (codigo_dudoso: 12). Detalle en `resultado.json`.

**Catálogo:** 4 filas quedaron dudosas al importar (el importador no acepta nombres de más de 120 caracteres y estas descripciones reales son más largas); sus partidas no quedan en el catálogo y las ofertas las marcan como «código dudoso».
