# 5053-169-LP24 · Reparación de Chiller N°1 N°2 N°3 Nº4 y Nº5 de diferentes Central Térmica



- **Organismo:** SERVICIO DE SALUD DEL MAULE HOSPITAL DE TALCA (Operaciones), , Región del Maule.
- **Tipo:** LP · moneda Peso Chileno · 7 líneas · monto estimado total $83.862.893 (no visible en la ficha).
- **Fechas:** publicada 2024-11-05, cierre 2024-11-15, adjudicada 2024-12-06.
- **Adjudicado (suma de líneas, datos abiertos):** ENEVAL COMERCIAL SPA $77.140.284.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=5053-169-LP24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2024-11.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-11.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (1), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-eneval-comercial-spa.xlsx` | ENEVAL COMERCIAL SPA (76.008.854-4) | 7/7 | $77.140.284 | total 2.00x la mediana de las ofertas completas; 7 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L4 29509262.0x, L7 14919771.0x, L6 9330584.0x); adjudicada en 7 líneas | no probada |
| `cot-2-oferente-persona-natural-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 7/7 | $7 | total 0.00x la mediana de las ofertas completas; 7 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L4 0.0x, L7 0.0x, L6 0.0x); P.U. de $1 (precio simbólico = no oferta esa línea) en 7 líneas | no probada |
