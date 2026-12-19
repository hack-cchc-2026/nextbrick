# 434-52-LE25 · MATERIALES PARA REPARACION DE INMUEBLES SEGUN MEMO 54 DAF

Materiales para reparación de inmuebles municipales de Cauquenes: pisos, pinturas, fijaciones, 106 líneas. Tres ofertas completas y una de una sola línea.

- **Organismo:** I MUNICIPALIDAD DE CAUQUENES (Adquisiciones), Cauquenes, Región del Maule.
- **Tipo:** LE · moneda Peso Chileno · 106 líneas · monto estimado total $7.532.514 (publicado).
- **Fechas:** publicada 2025-06-02, cierre 2025-06-12, adjudicada 2025-07-08.
- **Adjudicado (suma de líneas, datos abiertos):** FERRETERÍA SAN FERNANDO SPA $5.582.596.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=434-52-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-6.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-6.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (0).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-constructora-pilares-del-fut.xlsx` | CONSTRUCTORA PILARES DEL FUTURO SPA (78.174.969-9) | 106/106 | $5.846.534 | no | Completa. Línea 5 a 0,01x y línea 55 a 11x. | leyó 106 de 106; hallazgos al subir: omision 2 |
| `cot-2-ferreteria-san-fernando-spa.csv` | FERRETERÍA SAN FERNANDO SPA (77.519.429-4) | 106/106 | $5.582.596 | sí | Adjudicada en las 106 líneas. En la línea 90 (200 tarugos) cobra $2.941 por unidad contra $23-29 de los demás: su texto dice «caja de 100». Precio por caja contra cantidad en unidades. | leyó 106 de 106; hallazgos al subir: omision 2 |
| `cot-3-sociedad-comercial-m-t-spa.xlsx` | SOCIEDAD COMERCIAL M&T SPA (77.540.301-2) | 106/106 | $4.595.472 | no | La más barata en total. Línea 87 a 0,01x y 105 a 16x. | leyó 106 de 106; hallazgos al subir: omision 2 |
| `cot-4-sociedad-importadora-y-comer.csv` | SOCIEDAD IMPORTADORA Y COMERCIALIZADORA R&A SPA (77.986.908-3) | 1/106 | $682.220 | no | Oferta de una sola línea: 105 omisiones. | leyó 1 de 1; hallazgos al subir: omision 105 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 106 partidas agregadas. Itemizado: 106 partidas, 0 dudosas. Hallazgos vigentes al final: 111 (omision: 111). Detalle en `resultado.json`.
