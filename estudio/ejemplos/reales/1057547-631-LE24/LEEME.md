# 1057547-631-LE24 · CON. MATERIALES PARA UNIDAD REDES ELECTRICAS II



- **Organismo:** SERVICIO DE SALUD VALDIVIA HOSPITAL BASE (Bienes y Servicios), Valdivia, Región de Los Ríos.
- **Tipo:** LE · moneda Peso Chileno · 29 líneas · monto estimado total $44.000.000 (publicado).
- **Fechas:** publicada 2024-12-06, cierre 2024-12-16, adjudicada 2025-03-07.
- **Adjudicado (suma de líneas, datos abiertos):** ELECTROCOM S A $5.014.518.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1057547-631-LE24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2024-12.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-12.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (2), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-electrocom-s-a.xlsx` | ELECTROCOM S A (96.355.000-6) | 29/29 | $5.014.518 | adjudicada en 29 líneas | no probada |
| `cot-2-empresa-individual-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 1/29 | $57.000 | oferta 1 de 29 líneas (omite el resto) | no probada |
| `cot-3-la-solucion-spa.xlsx` | LA SOLUCIÓN SPA (77.388.594-K) | 29/29 | $5.944.025 | 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L19 0.0x) | no probada |
| `cot-4-oferente-persona-natural-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 29/29 | $5.577.550 | sin nada llamativo frente a los demás | no probada |
