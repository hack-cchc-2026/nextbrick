# 3351-3-LE25 · SERVICIO DE MANTENIMIENTO Y REPARACIÓN LABORATORIO



- **Organismo:** DIVISION LOGISTICA DEL EJERCITO (Academia Politécnica Militar - ACAPOMIL), La Reina, Región Metropolitana de Santiago.
- **Tipo:** LE · moneda Peso Chileno · 40 líneas · monto estimado total $29.310.224 (publicado).
- **Fechas:** publicada 2025-09-22, cierre 2025-10-06, adjudicada 2025-10-20.
- **Adjudicado (suma de líneas, datos abiertos):** MOVAL PLUSS SERVICIOS DE INGENIERIA SPA $22.800.440.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=3351-3-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2025-9.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-9.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (0), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-mmora-ingenieria-y-construcc.xlsx` | MMORA INGENIERIA Y CONSTRUCCION SPA (78.154.108-7) | 40/40 | $17.695.001 | 19 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L33 0.0x, L10 10.5x, L40 0.1x); P.U. de $1 (precio simbólico = no oferta esa línea) en 1 líneas | leyó 40 de 40; hallazgos al subir: codigo_dudoso 4 |
| `cot-2-moval-pluss-servicios-de-ing.csv` | MOVAL PLUSS SERVICIOS DE INGENIERIA SPA (76.954.503-4) | 40/40 | $22.800.440 | 19 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L33 1300000.0x, L10 0.1x, L40 10.0x); adjudicada en 40 líneas | leyó 40 de 40; hallazgos al subir: codigo_dudoso 4 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico, el 2026-12-19. Catálogo: 36 partidas agregadas. Itemizado: 36 partidas, 4 dudosas. Hallazgos vigentes al final: 12 (codigo_dudoso: 12). Detalle en `resultado.json`.

**Catálogo:** 4 filas quedaron dudosas al importar (el importador no acepta nombres de más de 120 caracteres y estas descripciones reales son más largas); sus partidas no quedan en el catálogo y las ofertas las marcan como «código dudoso».
