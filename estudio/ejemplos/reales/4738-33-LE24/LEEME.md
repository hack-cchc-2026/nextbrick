# 4738-33-LE24 · ADQUISICIÓN Y REPOSICIÓN DE VENTANAS PARA LAS DEPENDENCIAS DEL CESFAM DE CODEGUA

Reposición de ventanas del CESFAM de Codegua: 13 líneas, una por recinto con sus medidas. Dos ofertas con totales a 3 % pero partidas que se cruzan entre 0,7x y 1,5x.

- **Organismo:** I MUNICIPALIDAD DE CODEGUA (Salud), Codegua, Región del Libertador General Bernardo O´Higgins.
- **Tipo:** LE · moneda Peso Chileno · 13 líneas · monto estimado total $10.000.000 (publicado).
- **Fechas:** publicada 2024-11-12, cierre 2024-11-18, adjudicada 2024-12-13.
- **Adjudicado (suma de líneas, datos abiertos):** FABRICACION E INSTALACION DE CRISTALES DECODIS CRISTALES LIMITADA $8.240.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=4738-33-LE24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-11.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-11.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (0).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-cristaltec-spa.xlsx` | CRISTALTEC SPA (77.013.712-8) | 13/13 | $7.980.000 | no | Más barata en total, no adjudicada. Línea 8 a 1,5x, línea 1 a 0,7x. | leyó 13 de 13; hallazgos al subir: ninguno |
| `cot-2-fabricacion-e-instalacion-de.csv` | FABRICACION E INSTALACION DE CRISTALES DECODIS CRISTALES LIMITADA (76.733.276-9) | 13/13 | $8.240.000 | sí | Adjudicada en las 13 líneas. | leyó 13 de 13; hallazgos al subir: ninguno |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 13 partidas agregadas. Itemizado: 13 partidas, 0 dudosas. Hallazgos vigentes al final: 0 (ninguno). Detalle en `resultado.json`.
