# 1943-23-LP25 · CONV SUMIN MANTENCIONES Y REPARACIONES INMUEBLES



- **Organismo:** CORP NACIONAL FORESTAL (V Región - Oficina Regional  de Valparaiso), Valparaíso, Región de Valparaíso.
- **Tipo:** LP · moneda Peso Chileno · 132 líneas · monto estimado total $120.000.000 (publicado).
- **Fechas:** publicada 2025-07-03, cierre 2025-07-21, adjudicada 2025-08-01.
- **Adjudicado (suma de líneas, datos abiertos):** Oferente persona natural 1 $7.064.200.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1943-23-LP25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2025-7.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-7.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (1), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-ingenieria-construccion-volx.xlsx` | INGENIERÍA & CONSTRUCCIÓN VOLX SPA (77.272.436-5) | 132/132 | $35.165.000 | total 3.82x la mediana de las ofertas completas; 77 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L128 31.3x, L39 16.2x, L121 14.0x) | no probada |
| `cot-2-oferente-persona-natural-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 132/132 | $7.064.200 | 61 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L128 0.0x, L129 0.0x, L39 0.0x); adjudicada en 132 líneas | no probada |
| `cot-3-sonimarsi-ingenieria-y-const.xlsx` | SONIMARSI INGENIERIA Y CONSTRUCCIÓN LIMITADA (77.658.078-3) | 132/132 | $9.206.240 | 37 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L128 0.1x, L121 0.1x, L26 0.1x) | no probada |
