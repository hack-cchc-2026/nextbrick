# 697055-2-LE25 · Obras de Habilitación y Mantención de Fiscalías



- **Organismo:** MINISTERIO PUBLICO (FR COQUIMBO), Combarbalá, Región de Coquimbo.
- **Tipo:** LE · moneda Peso Chileno · 7 líneas · monto estimado total $49.700.000 (publicado).
- **Fechas:** publicada 2025-07-14, cierre 2025-07-29, adjudicada 2025-08-08.
- **Adjudicado (suma de líneas, datos abiertos):** E.K. PROTECCION Y CONSTRUCCION LIMITADA $28.491.174; GRUPO INTEGRAL V&P LIMITADA $9.328.352.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=697055-2-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2025-7.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-7.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (0), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-e-k-proteccion-y-construccio.xlsx` | E.K. PROTECCION Y CONSTRUCCION LIMITADA (76.754.792-7) | 7/7 | $36.826.174 | adjudicada en 5 líneas | leyó 7 de 7; hallazgos al subir: ninguno |
| `cot-2-eco-construccion-limitada.csv` | ECO CONSTRUCCION LIMITADA (78.044.502-5) | 7/7 | $46.379.000 | sin nada llamativo frente a los demás | leyó 7 de 7; hallazgos al subir: ninguno |
| `cot-3-grupo-integral-v-p-limitada.xlsx` | GRUPO INTEGRAL V&P LIMITADA (76.774.092-1) | 7/7 | $46.602.320 | adjudicada en 2 líneas | leyó 7 de 7; hallazgos al subir: ninguno |
| `cot-4-servicios-electromecanicos-y.csv` | SERVICIOS ELECTROMECÁNICOS Y CONSTRUCCIÓN SPA (77.283.314-8) | 2/7 | $13.209.000 | oferta 2 de 7 líneas (omite el resto) | leyó 2 de 2; hallazgos al subir: omision 5 |
| `cot-5-sociedad-comercial-e-ingenie.xlsx` | SOCIEDAD COMERCIAL E INGENIERÍA ENTRE CORDILLERA SPA (77.791.605-K) | 3/7 | $11.760.000 | oferta 3 de 7 líneas (omite el resto) | leyó 3 de 3; hallazgos al subir: omision 4 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico, el 2026-12-19. Catálogo: 7 partidas agregadas. Itemizado: 7 partidas, 0 dudosas. Hallazgos vigentes al final: 9 (omision: 9). Detalle en `resultado.json`.
