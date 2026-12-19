# 822-15-L124 · OBRAS DE HABILITACIÓN DIRECCIÓN ARQUITECTURA VALPARAISO



- **Organismo:** MINISTERIO DE OBRAS PUBLICAS DIREC CION GRAL DE OO PP DCYF (Dirección de Arquitectura - V Región), Santiago, Región Metropolitana de Santiago.
- **Tipo:** L1 · moneda Peso Chileno · 8 líneas · monto estimado total $3.500.000 (publicado).
- **Fechas:** publicada 2024-11-23, cierre 2024-11-28, adjudicada 2024-12-04.
- **Adjudicado (suma de líneas, datos abiertos):** ATAC CONSULTING SPA $2.544.295.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=822-15-L124

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2024-11.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-11.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (0), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-atac-consulting-spa.xlsx` | ATAC CONSULTING SPA (76.841.391-6) | 8/8 | $2.544.295 | 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L5 0.1x); adjudicada en 8 líneas | leyó 8 de 8; hallazgos al subir: ninguno |
| `cot-2-gescom-ingenieria-y-gestion-.csv` | GESCOM INGENIERÍA Y GESTIÓN LOGÍSTICA LIMITADA (77.994.821-8) | 8/8 | $3.499.907 | 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L5 8.0x) | leyó 8 de 8; hallazgos al subir: ninguno |
| `cot-3-transportes-ramirez-limitada.xlsx` | TRANSPORTES RAMIREZ LIMITADA (76.227.571-6) | 8/8 | $2.700.000 | 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L5 5.5x) | leyó 8 de 8; hallazgos al subir: ninguno |
| `cot-4-tecnica-constructora-spa.csv` | TÉCNICA CONSTRUCTORA SPA (78.052.253-4) | 8/8 | $3.353.143 | 2 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L5 0.2x, L7 0.2x) | leyó 8 de 8; hallazgos al subir: iva_o_moneda 1 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico, el 2026-12-19. Catálogo: 8 partidas agregadas. Itemizado: 8 partidas, 0 dudosas. Hallazgos vigentes al final: 2 (iva_o_moneda: 2). Detalle en `resultado.json`.
