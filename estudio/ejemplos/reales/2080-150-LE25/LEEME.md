# 2080-150-LE25 · COMPRA INSUMOS TABLEROS DE FUERZA Y DIST.ELECTRICA



- **Organismo:** SERVICIO DE SALUD DEL LIBERTADOR B O'HIGGINS HOSPITAL REG RANCAGUA (Hospital Regional Rancagua - HRR), Rancagua, Región del Libertador General Bernardo O´Higgins.
- **Tipo:** LE · moneda Peso Chileno · 23 líneas · monto estimado total $11.466.269 (no visible en la ficha).
- **Fechas:** publicada 2025-04-08, cierre 2025-04-17, adjudicada 2025-06-03.
- **Adjudicado (suma de líneas, datos abiertos):** SOCIEDAD COMERCIAL M&T SPA $2.821.265; Empresa individual 3 $1.543.520; Empresa individual 2 $193.800; Oferente persona natural 1 $66.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2080-150-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2025-4.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-4.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (4), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 23/23 | $10.576.550 | 10 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L2 6.6x, L17 4.4x, L20 3.8x) | no probada |
| `cot-2-empresa-individual-2.csv` | Empresa individual 2 (XX.XXX.XXX-X) | 23/23 | $13.857.900 | total 1.31x la mediana de las ofertas completas; 7 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L3 0.2x, L23 4.2x, L21 4.2x); adjudicada en 2 líneas | no probada |
| `cot-3-empresa-individual-3.xlsx` | Empresa individual 3 (XX.XXX.XXX-X) | 23/23 | $6.957.240 | total 0.66x la mediana de las ofertas completas; 5 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L8 0.1x, L17 0.3x, L16 0.3x); adjudicada en 6 líneas | no probada |
| `cot-4-oferente-persona-natural-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 23/23 | $13.603.000 | total 1.29x la mediana de las ofertas completas; 6 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L2 6.0x, L5 4.5x, L7 4.1x); adjudicada en 1 líneas | no probada |
| `cot-5-sociedad-comercial-m-t-spa.xlsx` | SOCIEDAD COMERCIAL M&T SPA (77.540.301-2) | 23/23 | $8.069.693 | 5 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L3 0.1x, L14 0.1x, L2 0.1x); adjudicada en 14 líneas | no probada |
