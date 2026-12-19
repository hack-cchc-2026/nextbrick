# 1070620-50-LQ25 · rfm Servicio de Mantenimiento de Infraestructura



- **Organismo:** HOSPITAL DOCTOR ERNESTO TORRES GALDAMES (Hospital Dr. Ernesto Torres Galdames), Iquique, Región de Tarapacá.
- **Tipo:** LQ · moneda Peso Chileno · 9 líneas · monto estimado total $340.170.000 (no visible en la ficha).
- **Fechas:** publicada 2025-03-26, cierre 2025-04-07, adjudicada 2025-05-20.
- **Adjudicado (suma de líneas, datos abiertos):** SERVICIOS INDUSTRIALES MOSCOSO LIMITADA $9.268.018.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1070620-50-LQ25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2025-3.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-3.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (0), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-constructora-aspez-spa.xlsx` | CONSTRUCTORA ASPEZ SPA (77.996.725-5) | 9/9 | $4.382.800 | total 0.44x la mediana de las ofertas completas; 2 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L6 0.3x, L8 0.3x) | no probada |
| `cot-2-k-group-ingenieria-y-solucio.csv` | K GROUP INGENIERIA Y SOLUCIONES SPA (77.676.163-K) | 9/9 | $13.395.466 | total 1.34x la mediana de las ofertas completas; 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L1 6.0x) | no probada |
| `cot-3-servicios-industriales-mosco.xlsx` | SERVICIOS INDUSTRIALES MOSCOSO LIMITADA (76.608.750-7) | 9/9 | $9.268.018 | adjudicada en 9 líneas | no probada |
| `cot-4-servicio-de-ingenieria-y-com.csv` | Servicio de ingenieria y comercialización polipipi (76.253.731-1) | 9/9 | $10.657.860 | 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L9 0.3x) | no probada |
