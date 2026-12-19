# 2018-52-LE25 · PROVISIÓN E INSTALACIÓN DE CONTENEDORES MODULARES



- **Organismo:** DIRECCION GENERAL DE AERONAUTICA CIVIL (UNIDAD DE COMPRA DASA), Pudahuel, Región Metropolitana de Santiago.
- **Tipo:** LE · moneda Peso Chileno · 10 líneas · monto estimado total $56.000.000 (publicado).
- **Fechas:** publicada 2025-10-15, cierre 2025-10-30, adjudicada 2025-11-20.
- **Adjudicado (suma de líneas, datos abiertos):** SPACEWISE SOLUCIONES CREATIVAS SPA $39.897.250.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2018-52-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2025-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-10.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (0), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-mt-servicios-spa.xlsx` | MT SERVICIOS SPA (77.353.029-7) | 10/10 | $39.830.000 | 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L3 0.2x) | no probada |
| `cot-2-spacewise-soluciones-creativ.csv` | SPACEWISE SOLUCIONES CREATIVAS SPA (76.306.874-9) | 10/10 | $39.897.250 | 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L3 4.5x); adjudicada en 10 líneas | no probada |
