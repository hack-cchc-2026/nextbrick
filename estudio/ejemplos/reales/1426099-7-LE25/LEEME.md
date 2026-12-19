# 1426099-7-LE25 · MANTENIMIENTO Y REPARACION DE INFRAESTRUCTURA



- **Organismo:** SERVICIO NACIONAL DE REINSERCION SOCIAL JUVENIL (DIRECCIÓN REGIONAL DE LA ARAUCANIA), Temuco, Región de la Araucanía.
- **Tipo:** LE · moneda Peso Chileno · 10 líneas · monto estimado total $17.891.237 (publicado).
- **Fechas:** publicada 2025-08-22, cierre 2025-09-01, adjudicada 2025-10-08.
- **Adjudicado (suma de líneas, datos abiertos):** Pehoe construcciones y otros spa $10.155.462; Oferente persona natural 1 $2.340.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1426099-7-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2025-8.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-8.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (2), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 2/10 | $2.804.000 | oferta 2 de 10 líneas (omite el resto) | no probada |
| `cot-2-oferente-persona-natural-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 8/10 | $7.098.000 | oferta 8 de 10 líneas (omite el resto); adjudicada en 3 líneas | no probada |
| `cot-3-pehoe-construcciones-y-otros.xlsx` | Pehoe construcciones y otros spa (76.383.082-9) | 10/10 | $12.348.739 | adjudicada en 7 líneas | no probada |
