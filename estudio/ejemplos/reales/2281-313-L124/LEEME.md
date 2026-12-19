# 2281-313-L124 · SERVICIO INSTALACIÓN LUCES ORNAMENTALES, ALCALDIA

Instalación de luces ornamentales en 6 espacios públicos de Valdivia. 5 ofertas completas con totales entre 0,74x y 1,34x la mediana: caso limpio de comparación entre oferentes.

- **Organismo:** I MUNICIPALIDAD VALDIVIA (UNIDAD ADQUISICIONES MUNICIPAL VALDIVIA), Valdivia, Región de Los Ríos.
- **Tipo:** L1 · moneda Peso Chileno · 6 líneas · monto estimado total $6.307.000 (publicado).
- **Fechas:** publicada 2024-11-11, cierre 2024-11-18, adjudicada 2024-11-21.
- **Adjudicado (suma de líneas, datos abiertos):** CICLO CONSTRUCCION SPA $4.710.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2281-313-L124

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-11.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-11.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas individuales (E.I.R.L. o razón social con nombre de persona) van anonimizados (2); los correos y teléfonos en textos libres se reemplazan.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion4.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-anmani-servicios-spa.xlsx` | ANMANI SERVICIOS SPA (76.811.425-0) | 6/6 | $4.500.000 | no | Total 0.96x la mediana de las completas. | leyó 6 de 6; hallazgos al subir: codigo_dudoso 6 |
| `cot-2-ciclo-construccion-spa.csv` | CICLO CONSTRUCCION SPA (77.499.763-6) | 6/6 | $4.710.000 | sí | Total 1.00x la mediana de las completas; adjudicada en 6 línea(s). | leyó 6 de 6; hallazgos al subir: codigo_dudoso 6 |
| `cot-3-eirl-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 6/6 | $4.870.000 | no | Total 1.03x la mediana de las completas. | leyó 6 de 6; hallazgos al subir: codigo_dudoso 6 |
| `cot-4-gescom-ingenieria-y-gestion-.csv` | GESCOM INGENIERÍA Y GESTIÓN LOGÍSTICA LIMITADA (77.994.821-8) | 6/6 | $6.306.996 | no | Total 1.34x la mediana de las completas. | leyó 6 de 6; hallazgos al subir: codigo_dudoso 6 |
| `cot-5-persona-1.xlsx` | Oferente persona natural 1 (XX.XXX.XXX-X) | 6/6 | $3.500.400 | no | Total 0.74x la mediana de las completas. | leyó 6 de 6; hallazgos al subir: codigo_dudoso 6 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 0 partidas agregadas. Itemizado: 0 partidas, 6 dudosas. Hallazgos vigentes al final: 36 (codigo_dudoso: 36). Detalle en `resultado.json`.
