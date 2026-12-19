# 837-42-LP25 · SC212 SERV. MANTENCIÓN ClIMATIZACIÓN SEDES Z. SUR



- **Organismo:** SERVICIO MEDICO LEGAL (SERVICIO MEDICO LEGAL), , Región Metropolitana de Santiago.
- **Tipo:** LP · moneda Peso Chileno · 19 líneas · monto estimado total $190.711.824 (publicado).
- **Fechas:** publicada 2025-06-04, cierre 2025-06-25, adjudicada 2025-08-11.
- **Adjudicado (suma de líneas, datos abiertos):** NEANDERTHAL REFRIGERACION Y SERVICIOS INTEGRADOS LIMITADA $158.976.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=837-42-LP25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2025-6.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-6.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (1), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 19/19 | $19 | total 0.00x la mediana de las ofertas completas; 19 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L19 0.0x, L18 0.0x, L1 0.0x); P.U. de $1 (precio simbólico = no oferta esa línea) en 19 líneas | no probada |
| `cot-2-mundo-servi-ingenieria-y-man.csv` | MUNDO SERVI INGENIERÍA Y MANTENCIÓN LIMITADA (77.120.379-5) | 19/19 | $237.995.294 | total 2.29x la mediana de las ofertas completas; 13 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L4 19.4x, L17 18.7x, L16 14.0x) | no probada |
| `cot-3-neanderthal-refrigeracion-y-.xlsx` | NEANDERTHAL REFRIGERACION Y SERVICIOS INTEGRADOS LIMITADA (76.185.128-4) | 19/19 | $158.976.000 | total 1.53x la mediana de las ofertas completas; 6 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L17 11.8x, L4 10.3x, L16 9.4x); adjudicada en 19 líneas | no probada |
| `cot-4-nunez-spa.csv` | NUÑEZ SPA (77.581.133-1) | 19/19 | $49.100.000 | total 0.47x la mediana de las ofertas completas; 9 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L17 0.1x, L4 0.1x, L16 0.1x) | no probada |
| `cot-5-sociedad-comercial-mora-spa.xlsx` | SOCIEDAD COMERCIAL MORA SPA (76.751.352-6) | 5/19 | $138.282.000 | oferta 5 de 19 líneas (omite el resto) | no probada |
