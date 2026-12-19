# 1398-168-LE24 · MEJORAMIENTO BASE SAMU O HIGGINS

Materiales para el mejoramiento de la base SAMU de O'Higgins: cerraduras, piso flotante, pintura, yeso, rodillos. 38 líneas con unidades variadas (caja, tineta, unidad). Se parece a una cotización de proveedor de materiales a constructora.

- **Organismo:** SERVICIO DE SALUD LIBERTADOR BDO OHIGGINS (Servicio de Salud Ohiggins), Rancagua, Región del Libertador General Bernardo O´Higgins.
- **Tipo:** LE · moneda Peso Chileno · 38 líneas · monto estimado total $40.000.000 (no visible en la ficha).
- **Fechas:** publicada 2024-10-11, cierre 2024-10-18, adjudicada 2024-11-21.
- **Adjudicado (suma de líneas, datos abiertos):** COMERCIALIZADORA Y DISTRIBUIDORA CIPRESES LIMITADA $14.453.860; INVERSIONES VIALPA LIMITADA $14.404.870; DIPROMERC SPA $4.196.388.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1398-168-LE24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-10.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (0).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-comercializadora-y-distribui.xlsx` | COMERCIALIZADORA Y DISTRIBUIDORA CIPRESES LIMITADA (76.873.783-5) | 38/38 | $31.631.360 | sí |  | leyó 38 de 38; hallazgos al subir: ninguno |
| `cot-2-consultora-servicios-e-inver.csv` | CONSULTORA SERVICIOS E INVERSIONES QUANTICA SPA (77.609.870-1) | 1/38 | $981.814 | no | Oferta una sola línea de 38. | leyó 1 de 1; hallazgos al subir: omision 37 |
| `cot-3-dipromerc-spa.xlsx` | DIPROMERC SPA (78.005.746-7) | 38/38 | $38.048.619 | sí | Línea 9 a 0,2x la mediana. | leyó 38 de 38; hallazgos al subir: ninguno |
| `cot-4-inversiones-vialpa-limitada.csv` | INVERSIONES VIALPA LIMITADA (77.429.657-3) | 38/38 | $39.769.380 | sí |  | leyó 38 de 38; hallazgos al subir: iva_o_moneda 1 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 38 partidas agregadas. Itemizado: 38 partidas, 0 dudosas. Hallazgos vigentes al final: 38 (iva_o_moneda: 1, omision: 37). Detalle en `resultado.json`.
