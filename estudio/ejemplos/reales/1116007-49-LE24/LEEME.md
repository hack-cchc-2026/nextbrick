# 1116007-49-LE24 · Servicio mantenimiento y reparación casas fiscales



- **Organismo:** DIRECCION GENERAL DE AERONAUTICA CIVIL (RED SECUNDARIA Y PEQUEÑOS AD Z AUSTRAL), Punta Arenas, Región de Magallanes y de la Antártica.
- **Tipo:** LE · moneda Peso Chileno · 9 líneas · monto estimado total $49.000.000 (publicado).
- **Fechas:** publicada 2024-10-09, cierre 2024-10-21, adjudicada 2024-10-30.
- **Adjudicado (suma de líneas, datos abiertos):** VENEGAS CONSTRUCCIONES SPA $46.000.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1116007-49-LE24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2024-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-10.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (2), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 9/9 | $47.500.000 | 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L9 4.5x) | leyó 9 de 9; hallazgos al subir: ninguno |
| `cot-2-oferente-persona-natural-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 9/9 | $46.810.000 | sin nada llamativo frente a los demás | leyó 9 de 9; hallazgos al subir: iva_o_moneda 1 |
| `cot-3-servicios-de-construccion-y-.xlsx` | SERVICIOS DE CONSTRUCCIÓN Y MANTENIMIENTO BAEZ E HIJOS LIMITADA (76.386.104-k) | 9/9 | $33.100.000 | total 0.72x la mediana de las ofertas completas | leyó 9 de 9; hallazgos al subir: ninguno |
| `cot-4-tiempo-de-soluciones-spa.csv` | TIEMPO DE SOLUCIONES SPA (76.932.933-1) | 9/9 | $38.019.600 | 2 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L3 0.2x, L1 0.2x) | leyó 9 de 9; hallazgos al subir: iva_o_moneda 1 |
| `cot-5-venegas-construcciones-spa.xlsx` | VENEGAS CONSTRUCCIONES SPA (77.889.939-6) | 9/9 | $46.000.000 | adjudicada en 9 líneas | leyó 9 de 9; hallazgos al subir: ninguno |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico, el 2026-12-19. Catálogo: 9 partidas agregadas. Itemizado: 9 partidas, 0 dudosas. Hallazgos vigentes al final: 0 (ninguno). Detalle en `resultado.json`.
