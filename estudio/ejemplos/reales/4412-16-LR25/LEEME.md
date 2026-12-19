# 4412-16-LR25 · SUMINISTRO DEL SERVICIO DE DEMARCACIÓN VIAL 2025



- **Organismo:** I. MUNICIPALIDAD DE QUILPUE (Secretaria Comunal de Planificación), Quilpué, Región de Valparaíso.
- **Tipo:** LR · moneda Peso Chileno · 4 líneas · monto estimado total $400.000.000 (no visible en la ficha).
- **Fechas:** publicada 2025-05-22, cierre 2025-06-30, adjudicada 2025-08-21.
- **Adjudicado (suma de líneas, datos abiertos):** GESTION VIAL LIMITADA $21.300.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=4412-16-LR25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-5.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-5.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (1).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-apia-spa.xlsx` | APIA SPA (99.537.890-6) | 4/4 | $18.480 | no |  | leyó 4 de 4; hallazgos al subir: codigo_dudoso 2 |
| `cot-2-constructora-ingeatop-spa.csv` | CONSTRUCTORA INGEATOP SPA (76.304.074-7) | 4/4 | $30.510 | no |  | leyó 4 de 4; hallazgos al subir: codigo_dudoso 2 |
| `cot-3-electric-vial-spa.xlsx` | ELECTRIC VIAL SPA (77.890.808-5) | 4/4 | $16.871 | no |  | leyó 4 de 4; hallazgos al subir: codigo_dudoso 2 |
| `cot-4-gestion-vial-limitada.csv` | GESTION VIAL LIMITADA (77.006.360-4) | 4/4 | $21.300 | sí |  | leyó 4 de 4; hallazgos al subir: codigo_dudoso 2 |
| `cot-5-ingenieria-construcciones-y-.xlsx` | INGENIERIA CONSTRUCCIONES Y URBANIZACIONES CONCON SPA (76.483.754-1) | 4/4 | $32.010 | no |  | leyó 4 de 4; hallazgos al subir: iva_o_moneda 1, codigo_dudoso 2 |
| `cot-6-mas-vial-ingenieria-en-trans.csv` | MAS VIAL INGENIERÍA EN TRANSITO Y OBRAS CIVILES SPA (76.819.062-3) | 4/4 | $24.871 | no |  | no probada |
| `cot-7-oferente-persona-natural-1.xlsx` | Oferente persona natural 1 (XX.XXX.XXX-X) | 4/4 | $20.880 | no |  | no probada |
| `cot-8-pinturas-viales-y-parqueos-s.csv` | PINTURAS VIALES Y PARQUEOS SPA (76.414.250-0) | 4/4 | $24.080 | no |  | no probada |
| `cot-9-soc-comercial-mega-color-ltd.xlsx` | SOC COMERCIAL MEGA COLOR LTDA (77.886.990-k) | 4/4 | $20.000 | no |  | no probada |
| `cot-10-sociedad-de-inversiones-y-se.csv` | SOCIEDAD DE INVERSIONES Y SERVICIOS ELECTROTEK SPA (76.490.816-3) | 4/4 | $24.774 | no |  | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 2 partidas agregadas. Itemizado: 2 partidas, 2 dudosas. Hallazgos vigentes al final: 13 (iva_o_moneda: 1, codigo_dudoso: 12). Detalle en `resultado.json`.
