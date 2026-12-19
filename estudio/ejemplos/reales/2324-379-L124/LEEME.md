# 2324-379-L124 · ADQUISICION MATERIALES PARA REPARACION SEDE SOCIAL PUERTO AYSEN DPTO OBRAS MENORES- DIRECCION DE OPERACIONES- MUNICIPALIDAD DE PUERTO MONTT

Materiales para la reparación de una sede social (Puerto Montt): canaletas, puertas, marcos, bisagras, herramientas. 62 líneas; dos ferreterías omiten 4 a 12 líneas y una cotiza todo; adjudicación repartida.

- **Organismo:** I MUNICIPALIDAD DE PUERTO MONTT (Departamento de Licitaciones y gestión de Abastecimiento), Puerto Montt, Región de los Lagos.
- **Tipo:** L1 · moneda Peso Chileno · 62 líneas · monto estimado total $3.371.009 (no visible en la ficha).
- **Fechas:** publicada 2024-10-30, cierre 2024-11-11, adjudicada 2024-12-03.
- **Adjudicado (suma de líneas, datos abiertos):** HARRO INGENIERIA & CONSULTORES LIMITADA $2.012.653; FERRETERIAS WEITZLER S A $1.342.087.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2324-379-L124

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-10.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas individuales (E.I.R.L. o razón social con nombre de persona) van anonimizados (0); los correos y teléfonos en textos libres se reemplazan.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion4.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-ferreterias-weitzler-s-a.xlsx` | FERRETERIAS WEITZLER S A (92.874.000-5) | 50/62 | $1.892.168 | sí | Oferta 50 de 62 líneas; línea 48 a 2.13x la mediana de esa línea; adjudicada en 37 línea(s). | leyó 50 de 50; hallazgos al subir: omision 10 |
| `cot-2-harro-ingenieria-consultores.csv` | HARRO INGENIERIA & CONSULTORES LIMITADA (76.223.013-5) | 58/62 | $3.572.508 | sí | Oferta 58 de 62 líneas; línea 19 a 2.15x la mediana de esa línea; adjudicada en 25 línea(s). | leyó 58 de 58; hallazgos al subir: iva_o_moneda 1, codigo_dudoso 2, omision 4 |
| `cot-3-issocom-spa.xlsx` | ISSOCOM SPA (77.331.851-4) | 62/62 | $4.262.592 | no | Total 1.00x la mediana de las completas; línea 61 a 15.54x la mediana de esa línea. | leyó 62 de 62; hallazgos al subir: codigo_dudoso 2 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 60 partidas agregadas. Itemizado: 60 partidas, 2 dudosas. Hallazgos vigentes al final: 20 (codigo_dudoso: 6, omision: 14). Detalle en `resultado.json`.
