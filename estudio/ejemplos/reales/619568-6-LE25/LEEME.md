# 619568-6-LE25 · SERVICIO MANTENCION DE AIRES ACONDICIONADO NP708



- **Organismo:** I MUNICIPALIDAD DE SAN FELIPE (Direccion De Salud), San Felipe, Región de Valparaíso.
- **Tipo:** LE · moneda Peso Chileno · 4 líneas · monto estimado total $10.400.000 (no visible en la ficha).
- **Fechas:** publicada 2025-09-11, cierre 2025-09-22, adjudicada 2025-10-17.
- **Adjudicado (suma de líneas, datos abiertos):** ENAUTA SPA $1.560.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=619568-6-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-9.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-9.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (0).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-enauta-spa.xlsx` | ENAUTA SPA (77.555.194-1) | 4/4 | $1.560.000 | sí |  | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-2-mundo-servi-ingenieria-y-man.csv` | MUNDO SERVI INGENIERÍA Y MANTENCIÓN LIMITADA (77.120.379-5) | 4/4 | $6.110.000 | no |  | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-3-sociedad-de-3-mantencion-y-s.xlsx` | SOCIEDAD DE 3 MANTENCION Y SEGURIDAD LIMITADA (76.211.519-0) | 4/4 | $9.880.000 | no |  | leyó 4 de 4; hallazgos al subir: ninguno |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 4 partidas agregadas. Itemizado: 4 partidas, 0 dudosas. Hallazgos vigentes al final: 0 (ninguno). Detalle en `resultado.json`.
