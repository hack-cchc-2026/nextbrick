# 3827-77-L124 · Artículos eléctricos y de mantención



- **Organismo:** I MUNICIPALIDAD DE PADRE HURTADO (Direccion De Salud), Padre Hurtado, Región Metropolitana de Santiago.
- **Tipo:** L1 · moneda Peso Chileno · 42 líneas · monto estimado total $3.592.600 (publicado).
- **Fechas:** publicada 2024-10-23, cierre 2024-10-29, adjudicada 2024-11-21.
- **Adjudicado (suma de líneas, datos abiertos):** SOCIEDAD COMERCIAL M&T SPA $2.029.082; FERRETERIA MANQUEHUE SPA $1.419.800; COMERCIAL ASIRUTEK LIMITADA $144.140.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=3827-77-L124

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-10.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (0).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-comercial-asirutek-limitada.xlsx` | COMERCIAL ASIRUTEK LIMITADA (77.062.099-6) | 12/42 | $429.910 | sí |  | leyó 12 de 12; hallazgos al subir: omision 30 |
| `cot-2-ferreteria-manquehue-spa.csv` | FERRETERIA MANQUEHUE SPA (76.171.462-7) | 42/42 | $4.767.450 | sí |  | leyó 42 de 42; hallazgos al subir: iva_o_moneda 1 |
| `cot-3-sociedad-comercial-m-t-spa.xlsx` | SOCIEDAD COMERCIAL M&T SPA (77.540.301-2) | 41/42 | $2.914.273 | sí |  | leyó 41 de 41; hallazgos al subir: iva_o_moneda 1, omision 1 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 42 partidas agregadas. Itemizado: 42 partidas, 0 dudosas. Hallazgos vigentes al final: 33 (iva_o_moneda: 2, omision: 31). Detalle en `resultado.json`.
