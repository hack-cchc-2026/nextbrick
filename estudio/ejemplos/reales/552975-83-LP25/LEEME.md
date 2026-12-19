# 552975-83-LP25 · EJECUCIÓN DE OBRAS VERANO 2026



- **Organismo:** CORP DE DESARROLLO SOCIAL DE PROVIDENCIA (CDSP), Providencia, Región Metropolitana de Santiago.
- **Tipo:** LP · moneda Peso Chileno · 10 líneas · monto estimado total $111.170.000 (no visible en la ficha).
- **Fechas:** publicada 2025-10-10, cierre 2025-11-10, adjudicada 2025-12-01.
- **Adjudicado (suma de líneas, datos abiertos):** Empresa individual 1 $31.121.263; Oferente persona natural 2 $26.575.855; PARCUM SPA $21.925.683.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=552975-83-LP25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-10.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (3).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-21k-corp-spa.xlsx` | 21K CORP SPA (78.145.846-5) | 2/10 | $14.084.875 | no |  | leyó 2 de 2; hallazgos al subir: omision 6 |
| `cot-2-az-spa.csv` | AZ SPA (76.784.938-9) | 10/10 | $103.796.794 | no |  | leyó 10 de 10; hallazgos al subir: codigo_dudoso 2 |
| `cot-3-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 10/10 | $89.220.013 | sí |  | leyó 10 de 10; hallazgos al subir: codigo_dudoso 2 |
| `cot-4-ingenieria-y-construccion-al.csv` | INGENIERIA Y CONSTRUCCION ALC SPA (77.679.785-5) | 10/10 | $92.709.018 | no |  | leyó 10 de 10; hallazgos al subir: codigo_dudoso 2 |
| `cot-5-oferente-persona-natural-1.xlsx` | Oferente persona natural 1 (XX.XXX.XXX-X) | 10/10 | $45.739.590 | no |  | leyó 10 de 10; hallazgos al subir: codigo_dudoso 2 |
| `cot-6-oferente-persona-natural-2.csv` | Oferente persona natural 2 (XX.XXX.XXX-X) | 10/10 | $91.624.680 | sí |  | no probada |
| `cot-7-parcum-spa.xlsx` | PARCUM SPA (77.659.056-8) | 8/10 | $52.480.808 | sí |  | no probada |
| `cot-8-proyectos-e-instalaciones-su.csv` | PROYECTOS E INSTALACIONES SUSTENTABLES SPA (76.769.252-8) | 5/10 | $49.242.468 | no |  | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 8 partidas agregadas. Itemizado: 8 partidas, 2 dudosas. Hallazgos vigentes al final: 16 (codigo_dudoso: 10, omision: 6). Detalle en `resultado.json`.
