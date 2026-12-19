# 2684-64-LP24 · P. PUB. N°78-2024 DEMARCACIÓN VIAL 2025



- **Organismo:** I MUNICIPALIDAD DE VILLA ALEMANA (SECPLA), Villa Alemana, Región de Valparaíso.
- **Tipo:** LP · moneda Peso Chileno · 4 líneas · monto estimado total $100.000.000 (publicado).
- **Fechas:** publicada 2024-11-14, cierre 2024-11-29, adjudicada 2025-02-03.
- **Adjudicado (suma de líneas, datos abiertos):** SOCIEDAD DE INVERSIONES Y SERVICIOS ELECTROTEK  SPA $28.970.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2684-64-LP24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-11.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-11.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (1).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 4/4 | $24.777 | no |  | leyó 4 de 4; hallazgos al subir: codigo_dudoso 4 |
| `cot-2-ingenieria-construcciones-y-.csv` | INGENIERIA CONSTRUCCIONES Y URBANIZACIONES CONCON SPA (76.483.754-1) | 4/4 | $33.800 | no |  | leyó 4 de 4; hallazgos al subir: codigo_dudoso 4 |
| `cot-3-sociedad-de-inversiones-y-se.xlsx` | SOCIEDAD DE INVERSIONES Y SERVICIOS ELECTROTEK SPA (76.490.816-3) | 4/4 | $28.970 | sí |  | leyó 4 de 4; hallazgos al subir: codigo_dudoso 4 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 0 partidas agregadas. Itemizado: 0 partidas, 4 dudosas. Hallazgos vigentes al final: 16 (codigo_dudoso: 16). Detalle en `resultado.json`.
