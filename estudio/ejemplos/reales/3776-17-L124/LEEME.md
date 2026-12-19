# 3776-17-L124 · Adquisición de materiales construcción para juegos madera infantiles



- **Organismo:** I MUNICIPALIDAD DE HIJUELAS (UNIDAD DE ADMINISTRACIÓN Y FINANZAS), Hijuelas, Región de Valparaíso.
- **Tipo:** L1 · moneda Peso Chileno · 18 líneas · monto estimado total $4.147.080 (publicado).
- **Fechas:** publicada 2024-10-10, cierre 2024-10-17, adjudicada 2024-10-29.
- **Adjudicado (suma de líneas, datos abiertos):** DIPROMERC SPA $3.478.220.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=3776-17-L124

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-10.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (1).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-4med-spa.xlsx` | 4MED SPA (77.153.112-1) | 18/18 | $3.529.000 | no |  | leyó 18 de 18; hallazgos al subir: omision 5 |
| `cot-2-dipromerc-spa.csv` | DIPROMERC SPA (78.005.746-7) | 18/18 | $3.422.030 | sí |  | leyó 18 de 18; hallazgos al subir: omision 5 |
| `cot-3-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 18/18 | $3.460.544 | no |  | leyó 18 de 18; hallazgos al subir: omision 5 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 18 partidas agregadas. Itemizado: 18 partidas, 0 dudosas. Hallazgos vigentes al final: 15 (omision: 15). Detalle en `resultado.json`.
