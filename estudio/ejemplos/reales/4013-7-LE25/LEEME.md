# 4013-7-LE25 · Compra de Servicio de mantención y reparaciones eléctricas

Servicio de mantención y reparaciones eléctricas para la Municipalidad de Puchuncaví: luminarias, tubos LED, protecciones termomagnéticas y diferenciales, mantención de tableros, atenciones de emergencia. 24 precios unitarios (cantidad 1 cada uno): contrato de suministro.

- **Organismo:** I MUNICIPALIDAD DE PUCHUNCAVI (Departamento De Salud), Puchuncaví, Región de Valparaíso.
- **Tipo:** LE · moneda Peso Chileno · 24 líneas · monto estimado total $12.000.000 (no visible en la ficha).
- **Fechas:** publicada 2025-06-05, cierre 2025-06-18, adjudicada 2025-09-09.
- **Adjudicado (suma de líneas, datos abiertos):** ACCIÓN ELÉCTRICA SPA $3.470.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=4013-7-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-6.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-6.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (2).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-a-d-electricidad-spa.xlsx` | A&D ELECTRICIDAD SPA (77.904.904-3) | 24/24 | $9.460.000 | no | 27 % sobre la mediana; líneas 23 y 24 a 5x. | leyó 24 de 24; hallazgos al subir: codigo_dudoso 3 |
| `cot-2-accion-electrica-spa.csv` | ACCIÓN ELÉCTRICA SPA (77.822.822-K) | 24/24 | $3.470.000 | sí | Adjudicada: menos de la mitad de la mediana (0,46x). Varias líneas a 0,1-0,2x: ¿precio temerario o error? | leyó 24 de 24; hallazgos al subir: codigo_dudoso 3 |
| `cot-3-c-m-ingenieria-electrica-spa.xlsx` | C & M INGENIERIA ELECTRICA SPA (78.123.697-7) | 24/24 | $9.358.373 | no | Seis o más líneas entre 3x y 5,4x la mediana. | leyó 24 de 24; hallazgos al subir: codigo_dudoso 3 |
| `cot-4-empresa-individual-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 24/24 | $10.045.000 | no | Líneas 7 y 8 a 7x la mediana. | leyó 24 de 24; hallazgos al subir: codigo_dudoso 3 |
| `cot-5-empresa-individual-2.xlsx` | Empresa individual 2 (XX.XXX.XXX-X) | 24/24 | $5.588.366 | no | Sin extremos claros; 25 % bajo la mediana. | leyó 24 de 24; hallazgos al subir: codigo_dudoso 3 |
| `cot-6-ingenieria-electrica-y-redes.csv` | INGENIERIA ELECTRICA Y REDES SPA (77.224.158-5) | 24/24 | $5.382.500 | no | La línea 13 está a 10,8x la mediana y otras a 0,1-0,2x. Copió la descripción del mandante. | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 21 partidas agregadas. Itemizado: 21 partidas, 3 dudosas. Hallazgos vigentes al final: 18 (codigo_dudoso: 18). Detalle en `resultado.json`.
