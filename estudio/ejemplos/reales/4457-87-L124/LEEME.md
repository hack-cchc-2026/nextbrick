# 4457-87-L124 · ADQUISICION, FABRICACION E INSTALACION DE ALEROS PARA EXTERIOR, VIDRIOS PARA MÓDULOS DE TRABAJO Y TECHUMBRE PARA EXTERIOR.

Fabricación e instalación de aleros, vidrios de protección y techumbre para módulos clínicos en Hualqui. Dos oferentes; uno omite la techumbre.

- **Organismo:** I MUNICIPALIDAD DE HUALQUI (Direccion de Salud), Hualqui, Región del Biobío.
- **Tipo:** L1 · moneda Peso Chileno · 3 líneas · monto estimado total $5.300.000 (publicado).
- **Fechas:** publicada 2024-10-07, cierre 2024-10-14, adjudicada 2024-10-18.
- **Adjudicado (suma de líneas, datos abiertos):** Empresa individual 1 $4.258.938.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=4457-87-L124

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-10.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas individuales (E.I.R.L. o razón social con nombre de persona) van anonimizados (1); los correos y teléfonos en textos libres se reemplazan.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion4.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-arcaya-spa.xlsx` | ARCAYA SPA (76.988.781-4) | 2/3 | $3.069.790 | no | Oferta 2 de 3 líneas. | leyó 2 de 2; hallazgos al subir: omision 1 |
| `cot-2-eirl-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 3/3 | $4.258.938 | sí | Total 1.00x la mediana de las completas; adjudicada en 3 línea(s). | leyó 3 de 3; hallazgos al subir: ninguno |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 3 partidas agregadas. Itemizado: 3 partidas, 0 dudosas. Hallazgos vigentes al final: 1 (omision: 1). Detalle en `resultado.json`.
