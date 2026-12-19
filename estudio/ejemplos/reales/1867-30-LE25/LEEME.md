# 1867-30-LE25 · Mant y rep de Cantones de Reclutamiento y VVFF



- **Organismo:** DIRECCION GENERAL DE MOVILIZACIONN NACIONAL (DIRECCION GENERAL DE MOVILIZACIONN NACIONAL), Santiago Centro, Región Metropolitana de Santiago.
- **Tipo:** LE · moneda Peso Chileno · 12 líneas · monto estimado total $28.336.900 (publicado).
- **Fechas:** publicada 2025-06-18, cierre 2025-07-07, adjudicada 2025-07-21.
- **Adjudicado (suma de líneas, datos abiertos):** THE ROCK SPA $7.812.000; Oferente persona natural 3 $3.397.500.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1867-30-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2025-6.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-6.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (4), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 1/12 | $1.785.000 | oferta 1 de 12 líneas (omite el resto); 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L10 1785000.0x) | no probada |
| `cot-2-oferente-persona-natural-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 12/12 | $6.174.310 | 6 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L12 0.0x, L10 0.0x, L1 0.0x) | no probada |
| `cot-3-oferente-persona-natural-2.xlsx` | Oferente persona natural 2 (XX.XXX.XXX-X) | 1/12 | $1.300.000 | oferta 1 de 12 líneas (omite el resto); 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L1 1300000.0x) | no probada |
| `cot-4-oferente-persona-natural-3.csv` | Oferente persona natural 3 (XX.XXX.XXX-X) | 1/12 | $3.397.500 | oferta 1 de 12 líneas (omite el resto); 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L12 3397500.0x); adjudicada en 1 líneas | no probada |
| `cot-5-ready-spa.xlsx` | READY SPA (78.081.319-9) | 5/12 | $7.112.377 | oferta 5 de 12 líneas (omite el resto) | no probada |
| `cot-6-the-rock-spa.csv` | THE ROCK SPA (76.990.134-5) | 5/12 | $7.812.000 | oferta 5 de 12 líneas (omite el resto); 2 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L9 5.1x, L5 4.7x); adjudicada en 5 líneas | no probada |
