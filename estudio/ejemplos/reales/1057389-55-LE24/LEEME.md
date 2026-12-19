# 1057389-55-LE24 · Arriendo e instalación de conteiner



- **Organismo:** SERVICIO SALUD ARAUCANIA NORTE HOSPITAL VICTORIA (Bienes y Servicios), Victoria, Región de la Araucanía.
- **Tipo:** LE · moneda Peso Chileno · 7 líneas · monto estimado total $55.932.000 (no visible en la ficha).
- **Fechas:** publicada 2024-10-08, cierre 2024-10-18, adjudicada 2025-10-22.
- **Adjudicado (suma de líneas, datos abiertos):** SOLUCIONES MODULARES Y ESTRUCTURALES LTDA $844.860; INDUSTRIAL Y COMERCIAL ROMER HERMA NOS LIMITADA $405.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1057389-55-LE24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2024-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-10.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (0), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-co-ol-rental-spa.xlsx` | CO-OL RENTAL SPA (77.120.376-0) | 7/7 | $33.938.976 | total 1.63x la mediana de las ofertas completas; 7 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L4 8.9x, L3 8.2x, L1 7.3x) | no probada |
| `cot-2-industrial-y-comercial-romer.csv` | INDUSTRIAL Y COMERCIAL ROMER HERMA NOS LIMITADA (78.455.690-5) | 4/7 | $585.000 | oferta 4 de 7 líneas (omite el resto); 4 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L2 0.0x, L4 0.1x, L3 0.1x); adjudicada en 3 líneas | no probada |
| `cot-3-soluciones-modulares-y-estru.xlsx` | SOLUCIONES MODULARES Y ESTRUCTURALES LTDA (77.003.950-9) | 7/7 | $7.632.762 | total 0.37x la mediana de las ofertas completas; 3 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L5 0.2x, L7 0.2x, L6 0.2x); adjudicada en 1 líneas | no probada |
