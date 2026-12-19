# 951405-10-LE25 · ADQ. MATERIALES CONSTRUCCION CASINO SUBOF CMC. - Readjudicada en Id 951405-10-R125



- **Organismo:** DIVISION LOGISTICA DEL EJERCITO (JAL - Guarnición "Coyhaique"), Coyhaique, Región Aysén del General Carlos Ibáñez del Campo.
- **Tipo:** LE · moneda Peso Chileno · 258 líneas · monto estimado total $17.000.334 (publicado).
- **Fechas:** publicada 2025-03-07, cierre 2025-03-18, adjudicada 2025-04-17.
- **Adjudicado (suma de líneas, datos abiertos):** Empresa individual 1 $6.235.460.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=951405-10-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2025-3.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-3.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (1), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 258/258 | $19.240.153 | 12 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L194 41.7x, L217 21.3x, L196 12.8x); adjudicada en 98 líneas | no probada |
| `cot-2-sodimac-s-a.csv` | SODIMAC S.A. (96.792.430-K) | 209/258 | $9.198.526 | oferta 209 de 258 líneas (omite el resto); 12 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L194 0.0x, L217 0.0x, L196 0.1x) | no probada |
