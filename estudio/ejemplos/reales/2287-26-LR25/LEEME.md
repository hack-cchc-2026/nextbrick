# 2287-26-LR25 · EJ.DE OBRAS DE PROYECTOS FRIL-GORE COMUNA MACUL



- **Organismo:** ILUSTRE MUNICIPALIDAD DE MACUL (ILUSTRE MUNICIPALIDAD DE MACUL), Macul, Región Metropolitana de Santiago.
- **Tipo:** LR · moneda Peso Chileno · 4 líneas · monto estimado total $773.054.000 (publicado).
- **Fechas:** publicada 2025-08-22, cierre 2025-09-22, adjudicada 2026-02-20.
- **Adjudicado (suma de líneas, datos abiertos):** SUIZCORP SPA $292.803.472; Empresa individual 1 $289.918.307.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2287-26-LR25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-8.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-8.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (1).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-construcciones-exal-limitada.xlsx` | CONSTRUCCIONES EXAL LIMITADA (76.515.413-8) | 2/4 | $312.537.625 | no |  | leyó 2 de 2; hallazgos al subir: omision 2 |
| `cot-2-empresa-individual-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 2/4 | $289.918.307 | sí |  | leyó 2 de 2; hallazgos al subir: omision 2 |
| `cot-3-iluminacion-y-paisaje-limita.xlsx` | ILUMINACION Y PAISAJE LIMITADA (77.888.560-3) | 1/4 | $147.270.342 | no |  | leyó 1 de 1; hallazgos al subir: omision 3 |
| `cot-4-ingenieria-construccion-y-se.csv` | INGENIERIA CONSTRUCCION Y SERVICIOS BMP ASOCIADOS SPA (77.467.166-8) | 3/4 | $450.948.665 | no |  | leyó 3 de 3; hallazgos al subir: omision 1 |
| `cot-5-ingenieria-y-construccion-al.xlsx` | INGENIERIA Y CONSTRUCCION ALC SPA (77.679.785-5) | 4/4 | $645.365.882 | no |  | leyó 4 de 4; hallazgos al subir: ninguno |
| `cot-6-suizcorp-spa.csv` | SUIZCORP SPA (76.412.413-8) | 4/4 | $600.016.252 | sí |  | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 4 partidas agregadas. Itemizado: 4 partidas, 0 dudosas. Hallazgos vigentes al final: 8 (omision: 8). Detalle en `resultado.json`.
