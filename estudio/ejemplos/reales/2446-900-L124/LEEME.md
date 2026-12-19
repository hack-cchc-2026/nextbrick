# 2446-900-L124 · ADQUISICIÓN DE MATERIALES PARA REPARACIÓN  DE LA DEPENDENCIA DE LA CRUZ DEL III MILENIO

Materiales para la reparación de la Cruz del III Milenio (Coquimbo): proyectores LED, cables, fijaciones, 31 líneas. Totales muy parejos pero líneas sueltas a 8x y 0,05x.

- **Organismo:** I MUNICIPALIDAD DE COQUIMBO (IMUNI_COQUIMBO), Coquimbo, Región de Coquimbo.
- **Tipo:** L1 · moneda Peso Chileno · 31 líneas · monto estimado total $4.920.241 (publicado).
- **Fechas:** publicada 2024-12-02, cierre 2024-12-09, adjudicada 2025-02-14.
- **Adjudicado (suma de líneas, datos abiertos):** Empresa individual 1 $3.733.544.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2446-900-L124

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-12.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-12.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (2).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-alma-inversiones-spa.xlsx` | ALMA INVERSIONES SPA (77.804.752-7) | 31/31 | $3.980.723 | no | Línea 11 a 8,3x la mediana. | leyó 31 de 31; hallazgos al subir: codigo_dudoso 3 |
| `cot-2-comercializadora-herrera-spa.csv` | COMERCIALIZADORA HERRERA SPA (77.929.447-1) | 31/31 | $3.978.043 | no | Línea 5 a 0,05x: probable error de digitación o unidad distinta. | leyó 31 de 31; hallazgos al subir: codigo_dudoso 3 |
| `cot-3-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 31/31 | $3.621.734 | sí | Empresa individual (anonimizada). Adjudicada en las 31 líneas. | leyó 31 de 31; hallazgos al subir: codigo_dudoso 3 |
| `cot-4-oferente-persona-natural-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 31/31 | $4.002.912 | no | Persona natural (anonimizada). | leyó 31 de 31; hallazgos al subir: codigo_dudoso 3 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 28 partidas agregadas. Itemizado: 28 partidas, 3 dudosas. Hallazgos vigentes al final: 15 (codigo_dudoso: 15). Detalle en `resultado.json`.
