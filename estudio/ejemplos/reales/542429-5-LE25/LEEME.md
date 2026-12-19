# 542429-5-LE25 · Servicios mantenimiento equipos de climatización



- **Organismo:** UNIDAD ADMINISTRADORA DE LOS TRIBUNALES TRIBUTARIOS Y ADUANEROS (UNIDAD ADMINISTRADORA DE LOS TRIBUNALES TRIBUTARIOS Y ADUANEROS), Arica, Región Metropolitana de Santiago.
- **Tipo:** LE · moneda Peso Chileno · 16 líneas · monto estimado total $31.340.000 (publicado).
- **Fechas:** publicada 2025-04-25, cierre 2025-05-09, adjudicada 2025-06-04.
- **Adjudicado (suma de líneas, datos abiertos):** MUNDO SERVI INGENIERÍA Y MANTENCIÓN LIMITADA $9.769.444; ENAUTA SPA $5.340.000; MCN REFRIGERACION LIMITADA $3.680.000; Oferente persona natural 2 $2.991.596; Empresa individual 2 $2.884.800; Oferente persona natural 1 $960.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=542429-5-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2025-4.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-4.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (4), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-enauta-spa.xlsx` | ENAUTA SPA (77.555.194-1) | 7/16 | $11.140.000 | oferta 7 de 16 líneas (omite el resto); 4 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L5 2040000.0x, L6 1100000.0x, L10 1100000.0x); adjudicada en 4 líneas | no probada |
| `cot-2-empresa-individual-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 16/16 | $16 | total 0.00x la mediana de las ofertas completas; 16 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L16 0.0x, L12 0.0x, L5 0.0x); P.U. de $1 (precio simbólico = no oferta esa línea) en 16 líneas | no probada |
| `cot-3-empresa-individual-2.xlsx` | Empresa individual 2 (XX.XXX.XXX-X) | 16/16 | $4.069.214 | 14 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L16 0.0x, L5 0.0x, L15 0.0x); P.U. de $1 (precio simbólico = no oferta esa línea) en 14 líneas; adjudicada en 1 líneas | no probada |
| `cot-4-mcn-refrigeracion-limitada.csv` | MCN REFRIGERACION LIMITADA (76.294.727-7) | 2/16 | $3.680.000 | oferta 2 de 16 líneas (omite el resto); 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L14 1680000.0x); adjudicada en 2 líneas | no probada |
| `cot-5-mundo-servi-ingenieria-y-man.xlsx` | MUNDO SERVI INGENIERÍA Y MANTENCIÓN LIMITADA (77.120.379-5) | 16/16 | $27.157.864 | total 6.67x la mediana de las ofertas completas; 13 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L16 2987000.0x, L5 2713612.0x, L14 1680000.0x); adjudicada en 7 líneas | no probada |
| `cot-6-oferente-persona-natural-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 1/16 | $960.000 | oferta 1 de 16 líneas (omite el resto); adjudicada en 1 líneas | no probada |
| `cot-7-oferente-persona-natural-2.xlsx` | Oferente persona natural 2 (XX.XXX.XXX-X) | 1/16 | $2.991.596 | oferta 1 de 16 líneas (omite el resto); 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L16 2991596.0x); adjudicada en 1 líneas | no probada |
