# 2684-1-LQ25 · P PUB 01-2025 SUMINISTRO DEMARCACIÓN VIAL



- **Organismo:** I MUNICIPALIDAD DE VILLA ALEMANA (SECPLA), Villa Alemana, Región de Valparaíso.
- **Tipo:** LQ · moneda Peso Chileno · 6 líneas · monto estimado total $330.000.000 (publicado).
- **Fechas:** publicada 2025-01-10, cierre 2025-01-27, adjudicada 2025-03-19.
- **Adjudicado (suma de líneas, datos abiertos):** SOCIEDAD  CONTRUCCIONES E INVERSIONES RUKAN LIMITADA $227.907.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2684-1-LQ25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-1.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-1.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (2).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-empresa-constructora-ecmovia.xlsx` | EMPRESA CONSTRUCTORA ECMOVIAL LIMITADA (76.089.160-6) | 6/6 | $384.420 | no |  | leyó 6 de 6; hallazgos al subir: codigo_dudoso 4 |
| `cot-2-empresa-individual-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 6/6 | $201.800 | no |  | leyó 6 de 6; hallazgos al subir: codigo_dudoso 4 |
| `cot-3-gestion-vial-limitada.xlsx` | GESTION VIAL LIMITADA (77.006.360-4) | 6/6 | $284.000 | no |  | leyó 6 de 6; hallazgos al subir: codigo_dudoso 4 |
| `cot-4-ingenieria-construcciones-y-.csv` | INGENIERIA CONSTRUCCIONES Y URBANIZACIONES CONCON SPA (76.483.754-1) | 6/6 | $209.722 | no |  | leyó 6 de 6; hallazgos al subir: codigo_dudoso 4 |
| `cot-5-obras-viales-codivial-spa.xlsx` | OBRAS VIALES CODIVIAL SPA (76.354.430-3) | 6/6 | $176.555 | no |  | leyó 6 de 6; hallazgos al subir: codigo_dudoso 4 |
| `cot-6-oferente-persona-natural-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 6/6 | $235.188 | no |  | no probada |
| `cot-7-sociedad-contrucciones-e-inv.xlsx` | SOCIEDAD CONTRUCCIONES E INVERSIONES RUKAN LIMITADA (76.421.996-1) | 6/6 | $227.907 | sí |  | no probada |
| `cot-8-sociedad-de-inversiones-y-se.csv` | SOCIEDAD DE INVERSIONES Y SERVICIOS ELECTROTEK SPA (76.490.816-3) | 6/6 | $208.602 | no |  | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 2 partidas agregadas. Itemizado: 2 partidas, 4 dudosas. Hallazgos vigentes al final: 24 (codigo_dudoso: 24). Detalle en `resultado.json`.
