# 4282-1-LE25 · MEJORAMIENTOS ESTABLECIMIENTOS EDUCACIONALES



- **Organismo:** I MUNICIPALIDAD DE CATEMU (Daem), Catemu, Región de Valparaíso.
- **Tipo:** LE · moneda Peso Chileno · 4 líneas · monto estimado total $24.369.360 (publicado).
- **Fechas:** publicada 2025-01-14, cierre 2025-01-23, adjudicada 2025-01-28.
- **Adjudicado (suma de líneas, datos abiertos):** Oferente persona natural 2 $7.444.075; WOLF'S SOLUCIONES INTEGRALES SPA $7.187.808; PROELEC SPA $2.438.957.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=4282-1-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-1.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-1.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (2).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-c-y-c-gestion-inmobiliaria-y.xlsx` | C Y C GESTION INMOBILIARIA Y OBRAS CIVILES SPA (77.424.454-9) | 4/4 | $23.299.866 | no |  | leyó 4 de 4; hallazgos al subir: codigo_dudoso 4 |
| `cot-2-construcciones-y-reparacione.csv` | CONSTRUCCIONES Y REPARACIONES TRINIDAD SPA (77.127.614-8) | 4/4 | $18.545.804 | no |  | leyó 4 de 4; hallazgos al subir: codigo_dudoso 4 |
| `cot-3-constructora-manantial-spa.xlsx` | CONSTRUCTORA MANANTIAL SPA (78.079.305-8) | 4/4 | $22.600.397 | no |  | leyó 4 de 4; hallazgos al subir: codigo_dudoso 4 |
| `cot-4-grupo-lmr-spa.csv` | GRUPO LMR SPA (77.691.451-7) | 4/4 | $20.474.955 | no |  | leyó 4 de 4; hallazgos al subir: codigo_dudoso 4 |
| `cot-5-ingenieria-y-construccion-vi.xlsx` | INGENIERIA Y CONSTRUCCION VILLALEN LIMITADA (76.710.194-5) | 4/4 | $29.472.027 | no |  | leyó 4 de 4; hallazgos al subir: codigo_dudoso 4 |
| `cot-6-oferente-persona-natural-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 4/4 | $18.313.363 | no |  | no probada |
| `cot-7-oferente-persona-natural-2.xlsx` | Oferente persona natural 2 (XX.XXX.XXX-X) | 4/4 | $18.021.795 | sí |  | no probada |
| `cot-8-proelec-spa.csv` | PROELEC SPA (76.929.993-9) | 4/4 | $20.135.608 | sí |  | no probada |
| `cot-9-valle-central-spa.xlsx` | VALLE CENTRAL SPA (77.550.952-K) | 4/4 | $19.213.688 | no |  | no probada |
| `cot-10-wolf-s-soluciones-integrales.csv` | WOLF'S SOLUCIONES INTEGRALES SPA (77.722.493-K) | 4/4 | $20.420.192 | sí |  | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 0 partidas agregadas. Itemizado: 0 partidas, 4 dudosas. Hallazgos vigentes al final: 24 (codigo_dudoso: 24). Detalle en `resultado.json`.
