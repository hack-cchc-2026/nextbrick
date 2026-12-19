# 1233619-25-LR24 · CONVENIO DE SUMINISTRO MANTENCIÓN Y REPARACIÓN



- **Organismo:** SERVICIO LOCAL DE EDUCACIÓN PÚBLICA MAULE COSTA (SERVICIO LOCAL DE EDUCACIÓN PÚBLICA MAULE COSTA), Cauquenes, Región del Maule.
- **Tipo:** LR · moneda Peso Chileno · 9 líneas · monto estimado total $520.000.000 (publicado).
- **Fechas:** publicada 2024-11-28, cierre 2024-12-30, adjudicada 2025-01-15.
- **Adjudicado (suma de líneas, datos abiertos):** INVERSIONES, EMPRESA CONSTRUCTORA E INMOBILIARIA SANTA TRINIDAD SPA $261.862.800.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1233619-25-LR24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2024-11.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-11.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (1), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-grupo-estudio-abierto-spa.xlsx` | GRUPO ESTUDIO ABIERTO SPA (78.078.137-8) | 3/9 | $315.862.827 | oferta 3 de 9 líneas (omite el resto); 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L9 3.2x) | no probada |
| `cot-2-innovatep-spa.csv` | INNOVATEP SPA (77.143.608-0) | 3/9 | $129.411.764 | oferta 3 de 9 líneas (omite el resto); 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L9 0.2x) | no probada |
| `cot-3-inversiones-empresa-construc.xlsx` | INVERSIONES, EMPRESA CONSTRUCTORA E INMOBILIARIA SANTA TRINIDAD SPA (77.031.656-1) | 9/9 | $294.595.650 | total 0.72x la mediana de las ofertas completas; adjudicada en 8 líneas | no probada |
| `cot-4-oferente-persona-natural-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 9/9 | $528.413.859 | total 1.28x la mediana de las ofertas completas | no probada |
