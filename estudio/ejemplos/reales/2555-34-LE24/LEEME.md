# 2555-34-LE24 · MATERIALES PARA CONSTRUCCION DE TECHOS COLECTORES



- **Organismo:** CORP NACIONAL FORESTAL (IV Región - Oficina Regional de Coquimbo), Coquimbo, Región de Coquimbo.
- **Tipo:** LE · moneda Peso Chileno · 23 líneas · monto estimado total $23.000.000 (no visible en la ficha).
- **Fechas:** publicada 2024-10-24, cierre 2024-11-04, adjudicada 2024-11-26.
- **Adjudicado (suma de líneas, datos abiertos):** SOCIEDAD IMPORTADORA, EXPORTADORA, COMERCIALIZADORA Y DISTRIBUIDORA DE $17.062.730.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2555-34-LE24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2024-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-10.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (3), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-comercial-musan-spa.xlsx` | COMERCIAL MUSAN SPA (77.640.582-5) | 23/23 | $17.308.773 | sin nada llamativo frente a los demás | no probada |
| `cot-2-constructora-y-aluminios-dia.csv` | CONSTRUCTORA Y ALUMINIOS DIAZ SPA (76.545.857-9) | 23/23 | $18.867.850 | sin nada llamativo frente a los demás | no probada |
| `cot-3-dipromerc-spa.xlsx` | DIPROMERC SPA (78.005.746-7) | 23/23 | $17.870.921 | sin nada llamativo frente a los demás | no probada |
| `cot-4-distribuidora-e-importadora-.csv` | DISTRIBUIDORA E IMPORTADORA DE MATERIALES DE FERRETERIA Y CONSTRUCCION (77.454.264-7) | 23/23 | $14.774.682 | 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L13 0.3x) | no probada |
| `cot-5-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 23/23 | $18.608.446 | sin nada llamativo frente a los demás | no probada |
| `cot-6-fabricacion-construccion-y-c.csv` | FABRICACION, CONSTRUCCION Y COMERCIALIZACION VASAL SPA (77.081.473-1) | 23/23 | $17.487.418 | sin nada llamativo frente a los demás | no probada |
| `cot-7-ferreaceros-spa.xlsx` | FERREACEROS SPA (77.201.245-4) | 23/23 | $17.902.043 | sin nada llamativo frente a los demás | no probada |
| `cot-8-harro-ingenieria-consultores.csv` | HARRO INGENIERIA & CONSULTORES LIMITADA (76.223.013-5) | 23/23 | $20.026.750 | sin nada llamativo frente a los demás | no probada |
| `cot-9-importadora-hevia-spa.xlsx` | IMPORTADORA HEVIA SPA (76.872.717-1) | 23/23 | $17.571.439 | 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L9 0.1x) | no probada |
| `cot-10-inversiones-santa-amanda-lim.csv` | INVERSIONES SANTA AMANDA LIMITADA (76.295.851-1) | 23/23 | $19.324.380 | 2 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L3 5.5x, L20 4.2x) | no probada |
| `cot-11-inversiones-vialpa-limitada.xlsx` | INVERSIONES VIALPA LIMITADA (77.429.657-3) | 23/23 | $19.256.876 | sin nada llamativo frente a los demás | no probada |
| `cot-12-jsconsultores-spa.csv` | JSCONSULTORES SPA (76.628.223-7) | 23/23 | $17.963.457 | 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L20 4.6x) | no probada |
| `cot-13-oferente-persona-natural-1.xlsx` | Oferente persona natural 1 (XX.XXX.XXX-X) | 23/23 | $19.327.729 | sin nada llamativo frente a los demás | no probada |
| `cot-14-oferente-persona-natural-2.csv` | Oferente persona natural 2 (XX.XXX.XXX-X) | 23/23 | $14.062.165 | 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L3 0.3x) | no probada |
| `cot-15-sociedad-comercial-m-t-spa.xlsx` | SOCIEDAD COMERCIAL M&T SPA (77.540.301-2) | 9/23 | $13.999.349 | oferta 9 de 23 líneas (omite el resto) | no probada |
| `cot-16-sociedad-importadora-exporta.csv` | SOCIEDAD IMPORTADORA, EXPORTADORA, COMERCIALIZADORA Y DISTRIBUIDORA DE (76.124.639-9) | 23/23 | $17.062.730 | adjudicada en 23 líneas | no probada |
