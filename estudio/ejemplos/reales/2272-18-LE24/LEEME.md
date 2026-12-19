# 2272-18-LE24 · TRABAJOS DE MEJORAMIENTO DE DEPENDENCIAS SECCIÓN PLANIFICACIÓN Y CONTROL



- **Organismo:** DIRECCION GENERAL DE AERONAUTICA CIVIL (UNIDAD DE COMPRA SUBDIRECCION DE INSPECCION DE AYUDA A LA AERONAVEGACION), Providencia, Región Metropolitana de Santiago.
- **Tipo:** LE · moneda Peso Chileno · 12 líneas · monto estimado total $8.000.000 (no visible en la ficha).
- **Fechas:** publicada 2024-10-23, cierre 2024-11-05, adjudicada 2024-11-08.
- **Adjudicado (suma de líneas, datos abiertos):** CONSTRUCCIONES CROM SPA $5.210.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2272-18-LE24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2024-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-10.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (2), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-construcciones-crom-spa.xlsx` | CONSTRUCCIONES CROM SPA (77.535.221-3) | 12/12 | $5.210.000 | 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L3 3.1x); adjudicada en 12 líneas | leyó 12 de 12; hallazgos al subir: codigo_dudoso 9 |
| `cot-2-empresa-individual-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 12/12 | $5.740.000 | 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L1 3.2x) | leyó 12 de 12; hallazgos al subir: codigo_dudoso 9 |
| `cot-3-oferente-persona-natural-1.xlsx` | Oferente persona natural 1 (XX.XXX.XXX-X) | 12/12 | $6.335.000 | 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L1 0.3x) | leyó 12 de 12; hallazgos al subir: iva_o_moneda 1, codigo_dudoso 9 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico, el 2026-12-19. Catálogo: 3 partidas agregadas. Itemizado: 3 partidas, 9 dudosas. Hallazgos vigentes al final: 37 (iva_o_moneda: 1, codigo_dudoso: 36). Detalle en `resultado.json`.

**Catálogo:** 9 filas quedaron dudosas al importar (el importador no acepta nombres de más de 120 caracteres y estas descripciones reales son más largas); sus partidas no quedan en el catálogo y las ofertas las marcan como «código dudoso».
