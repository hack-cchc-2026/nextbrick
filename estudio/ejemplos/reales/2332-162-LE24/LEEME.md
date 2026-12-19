# 2332-162-LE24 · RESTAURACION Y HABILITACION BOX VACUNATORIO ANGELM

Restauración y habilitación de un box vacunatorio en Puerto Montt: obras de infraestructura más muebles clínicos (escritorio, mueble con lavamanos, mueble con camilla). 3 ofertas completas y parejas (±2 %) y una de persona natural con $1 en todas las líneas (el precio real estaría en el anexo, que no es público sin reCAPTCHA).

- **Organismo:** I MUNICIPALIDAD DE PUERTO MONTT (Oficina de Adquisiciones del Departamento de Salud), Puerto Montt, Región de los Lagos.
- **Tipo:** LE · moneda Peso Chileno · 7 líneas · monto estimado total $13.100.000 (no visible en la ficha).
- **Fechas:** publicada 2024-10-03, cierre 2024-10-15, adjudicada 2024-11-12.
- **Adjudicado (suma de líneas, datos abiertos):** CONSTRUCTORA CAICAEN LIMITADA $10.500.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2332-162-LE24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-10.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas individuales (E.I.R.L. o razón social con nombre de persona) van anonimizados (1); los correos y teléfonos en textos libres se reemplazan.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion4.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-constructora-caicaen-limitad.xlsx` | CONSTRUCTORA CAICAEN LIMITADA (77.569.304-5) | 7/7 | $10.500.000 | sí | Total 1.02x la mediana de las completas; adjudicada en 7 línea(s). | leyó 7 de 7; hallazgos al subir: ninguno |
| `cot-2-inmobiliaria-cygnus-spa.csv` | INMOBILIARIA CYGNUS SPA (77.360.633-1) | 7/7 | $10.171.200 | no | Total 0.99x la mediana de las completas. | leyó 7 de 7; hallazgos al subir: ninguno |
| `cot-3-persona-1.xlsx` | Oferente persona natural 1 (XX.XXX.XXX-X) | 7/7 | $8 | no | Total 0.00x la mediana de las completas; línea 1 a 0.00x la mediana de esa línea. | leyó 7 de 7; hallazgos al subir: ninguno |
| `cot-4-risba-spa.csv` | RISBA SPA (77.129.671-8) | 7/7 | $10.373.461 | no | Total 1.01x la mediana de las completas. | leyó 7 de 7; hallazgos al subir: ninguno |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 7 partidas agregadas. Itemizado: 7 partidas, 0 dudosas. Hallazgos vigentes al final: 0 (ninguno). Detalle en `resultado.json`.
