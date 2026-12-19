# 892-2-LE25 · CONSERVACION DE ESTACIONES HIDROMETRICAS.

Conservación de estaciones hidrométricas de la Dirección General de Aguas en el Maule: reparar puertas, tuberías, escaleras, reglas limnimétricas, letreros, roce y pintura. 21 partidas globales; dos aparecen duplicadas con la misma descripción («1.6 Roce y despeje…»).

- **Organismo:** MINISTERIO DE OBRAS PUBLICAS DIREC CION GRAL DE OO PP DCYF (Dirección General de Aguas - VII Región), Talca, Región del Maule.
- **Tipo:** LE · moneda Peso Chileno · 21 líneas · monto estimado total $46.000.000 (publicado).
- **Fechas:** publicada 2025-04-14, cierre 2025-05-05, adjudicada 2025-05-29.
- **Adjudicado (suma de líneas, datos abiertos):** SERVIMANT   CYA    SPA $25.900.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=892-2-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-4.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-4.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (3).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 21/21 | $32.531.500 | no | Completa. Tiene una línea con P.U. de $1 o menos (marcador en vez de precio). Línea 8 a 3,5x la mediana. | leyó 21 de 21; hallazgos al subir: codigo_dudoso 21 |
| `cot-2-oferente-persona-natural-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 20/21 | $28.156.000 | no | Oferta 20 de 21 líneas. | **HTTP 422**: {'detail': 'No se pudo leer cot-2-oferente-persona-natural-1.csv: revisa que sea un Excel, CSV (UTF-8, separado por ; o ,) o PDF válido.'} |
| `cot-3-oferente-persona-natural-2.xlsx` | Oferente persona natural 2 (XX.XXX.XXX-X) | 20/21 | $37.685.733 | no | 20 de 21 líneas; líneas 6 y 14 a más de 3x la mediana. La más cara. | leyó 20 de 20; hallazgos al subir: codigo_dudoso 20 |
| `cot-4-servimant-cya-spa.csv` | SERVIMANT CYA SPA (76.741.565-6) | 21/21 | $25.900.000 | sí | Adjudicada en todo; 20 % bajo la mediana, con la línea 1 a 0,1x. | **HTTP 422**: {'detail': 'No se pudo leer cot-4-servimant-cya-spa.csv: revisa que sea un Excel, CSV (UTF-8, separado por ; o ,) o PDF válido.'} |
| `cot-5-simetria-construccion-y-dise.xlsx` | SIMETRIA CONSTRUCCION Y DISEÑO SPA (77.161.774-3) | 21/21 | $33.570.245 | no | Completa. Una línea con P.U. de $1 o menos. | leyó 21 de 21; hallazgos al subir: codigo_dudoso 21 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 0 partidas agregadas. Itemizado: 0 partidas, 21 dudosas. Hallazgos vigentes al final: 83 (codigo_dudoso: 83). Detalle en `resultado.json`.
