# 2271-17-LE25 · Mantenimiento general de cámaras eléctricas en Aeropuerto Arturo Merino Benitez



- **Organismo:** DIRECCION GENERAL DE AERONAUTICA CIVIL (UNIDAD DE COMPRA ZONAL CENTRAL), , Región Metropolitana de Santiago.
- **Tipo:** LE · moneda Peso Chileno · 11 líneas · monto estimado total $11.999.960 (publicado).
- **Fechas:** publicada 2025-03-24, cierre 2025-04-07, adjudicada 2025-04-09.
- **Adjudicado (suma de líneas, datos abiertos):** KOCH INGENIERIA Y CONSTRUCCION LTDA $9.160.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2271-17-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2025-3.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-3.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (1), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-acrilicos-acrilandia-spa.xlsx` | ACRÍLICOS ACRILANDIA SPA (76.700.764-7) | 11/11 | $11.000.000 | sin nada llamativo frente a los demás | leyó 11 de 11; hallazgos al subir: ninguno |
| `cot-2-iscimax-limitada.csv` | ISCIMAX LIMITADA (76.323.214-k) | 11/11 | $9.600.000 | sin nada llamativo frente a los demás | leyó 11 de 11; hallazgos al subir: ninguno |
| `cot-3-koch-ingenieria-y-construcci.xlsx` | KOCH INGENIERIA Y CONSTRUCCION LTDA (76.826.890-8) | 11/11 | $9.160.000 | adjudicada en 11 líneas | leyó 11 de 11; hallazgos al subir: ninguno |
| `cot-4-oferente-persona-natural-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 11/11 | $9.770.000 | sin nada llamativo frente a los demás | leyó 11 de 11; hallazgos al subir: ninguno |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico, el 2026-12-19. Catálogo: 11 partidas agregadas. Itemizado: 11 partidas, 0 dudosas. Hallazgos vigentes al final: 0 (ninguno). Detalle en `resultado.json`.
