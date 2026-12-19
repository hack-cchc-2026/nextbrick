# 1057547-159-LE25 · CONVENIO DE CONFECCIÓN E INSTALACION DE VENTANAS



- **Organismo:** SERVICIO DE SALUD VALDIVIA HOSPITAL BASE (Bienes y Servicios), Valdivia, Región de Los Ríos.
- **Tipo:** LE · moneda Peso Chileno · 11 líneas · monto estimado total $50.000.000 (publicado).
- **Fechas:** publicada 2025-03-31, cierre 2025-04-10, adjudicada 2025-05-26.
- **Adjudicado (suma de líneas, datos abiertos):** COMERCIAL GODOY SPA $1.008.015.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1057547-159-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2025-3.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-3.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (1), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-aislatech-spa.xlsx` | AISLATECH SPA (77.196.472-9) | 11/11 | $1.111.000 | 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L11 8.6x) | no probada |
| `cot-2-comercial-godoy-spa.csv` | COMERCIAL GODOY SPA (77.103.602-3) | 11/11 | $1.008.015 | 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L11 0.0x); adjudicada en 11 líneas | no probada |
| `cot-3-constructora-mc-spa.xlsx` | CONSTRUCTORA MC SPA (77.101.135-7) | 11/11 | $1.666.000 | total 1.57x la mediana de las ofertas completas | no probada |
| `cot-4-empresa-individual-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 11/11 | $759.000 | total 0.72x la mediana de las ofertas completas; 2 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L8 0.3x, L7 0.3x) | no probada |
