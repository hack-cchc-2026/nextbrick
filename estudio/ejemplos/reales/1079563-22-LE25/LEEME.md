# 1079563-22-LE25 · ADQ. MAT. CONSTRUCCIÓN GASFITERÍA Y ELÉCTRICOS.



- **Organismo:** DIRECCION DE LOGISTICA DE CARABINEROS (SEC DE COMPRAS ZONA DE CARAB LIB BERNARDO OHIGGINS), Rancagua, Región del Libertador General Bernardo O´Higgins.
- **Tipo:** LE · moneda Peso Chileno · 20 líneas · monto estimado total $28.563.850 (publicado).
- **Fechas:** publicada 2025-10-01, cierre 2025-10-13, adjudicada 2025-10-28.
- **Adjudicado (suma de líneas, datos abiertos):** Empresa individual 1 $13.465.851.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1079563-22-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2025-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-10.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (3), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-comercializadora-rb-spa.xlsx` | COMERCIALIZADORA RB SPA (77.267.947-5) | 1/20 | $1.454.212 | oferta 1 de 20 líneas (omite el resto) | no probada |
| `cot-2-empresa-individual-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 18/20 | $18.104.219 | oferta 18 de 20 líneas (omite el resto); adjudicada en 14 líneas | no probada |
| `cot-3-inversiones-sur-limitada.xlsx` | INVERSIONES SUR LIMITADA (78.043.535-6) | 12/20 | $27.546.200 | oferta 12 de 20 líneas (omite el resto) | no probada |
| `cot-4-oferente-persona-natural-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 20/20 | $20 | total 0.00x la mediana de las ofertas completas; 20 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L20 0.0x, L19 0.0x, L15 0.0x); P.U. de $1 (precio simbólico = no oferta esa línea) en 20 líneas | no probada |
| `cot-5-oferente-persona-natural-2.xlsx` | Oferente persona natural 2 (XX.XXX.XXX-X) | 20/20 | $31.760.880 | total 2.00x la mediana de las ofertas completas; 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L20 8133000.0x) | no probada |
| `cot-6-sociedad-comercial-m-t-spa.csv` | SOCIEDAD COMERCIAL M&T SPA (77.540.301-2) | 3/20 | $7.803.562 | oferta 3 de 20 líneas (omite el resto) | no probada |
| `cot-7-sodimac-s-a.xlsx` | SODIMAC S.A. (96.792.430-k) | 9/20 | $8.526.203 | oferta 9 de 20 líneas (omite el resto) | no probada |
