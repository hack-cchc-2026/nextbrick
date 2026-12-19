# 1079563-15-LE25 · ADQ. MAT. CONSTRUCCIÓN GASFITERÍA Y ELÉCTRICOS.



- **Organismo:** DIRECCION DE LOGISTICA DE CARABINEROS (SEC DE COMPRAS ZONA DE CARAB LIB BERNARDO OHIGGINS), Rancagua, Región del Libertador General Bernardo O´Higgins.
- **Tipo:** LE · moneda Peso Chileno · 31 líneas · monto estimado total $59.029.850 (publicado).
- **Fechas:** publicada 2025-07-28, cierre 2025-08-07, adjudicada 2025-09-09.
- **Adjudicado (suma de líneas, datos abiertos):** Empresa individual 1 $11.955.504; INVERSIONES SUR LIMITADA $5.345.747; Oferente persona natural 1 $4.293.050; SODIMAC S.A. $312.401.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1079563-15-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2025-7.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-7.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (2), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 30/31 | $36.654.243 | oferta 30 de 31 líneas (omite el resto); adjudicada en 10 líneas | no probada |
| `cot-2-inversiones-coes-spa.csv` | INVERSIONES COES SPA (77.707.976-K) | 1/31 | $5.113.060 | oferta 1 de 31 líneas (omite el resto) | no probada |
| `cot-3-inversiones-sur-limitada.xlsx` | INVERSIONES SUR LIMITADA (78.043.535-6) | 2/31 | $9.579.697 | oferta 2 de 31 líneas (omite el resto); adjudicada en 1 líneas | no probada |
| `cot-4-oferente-persona-natural-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 5/31 | $12.962.700 | oferta 5 de 31 líneas (omite el resto); adjudicada en 2 líneas | no probada |
| `cot-5-sodimac-s-a.xlsx` | SODIMAC S.A. (96.792.430-K) | 21/31 | $29.716.045 | oferta 21 de 31 líneas (omite el resto); adjudicada en 1 líneas | no probada |
