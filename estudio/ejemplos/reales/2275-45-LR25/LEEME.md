# 2275-45-LR25 · REPAVIMENTACIÓN EN DISTINTAS CALLES DE LA COMUNA DE LA PINTANA



- **Organismo:** I MUNICIPALIDAD DE LA PINTANA (LICITACIONES SECPLAC), La Pintana, Región Metropolitana de Santiago.
- **Tipo:** LR · moneda Peso Chileno · 4 líneas · monto estimado total $1.405.000.000 (no visible en la ficha).
- **Fechas:** publicada 2025-09-10, cierre 2025-10-17, adjudicada 2025-11-21.
- **Adjudicado (suma de líneas, datos abiertos):** VIALCORP SPA $1.087.988.973.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2275-45-LR25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-9.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-9.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (0).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-constructora-hergonor-spa.xlsx` | CONSTRUCTORA HERGONOR SPA (77.053.227-2) | 4/4 | $1.070.591.371 | no |  | no probada |
| `cot-2-empresa-constructora-alto-vi.csv` | EMPRESA CONSTRUCTORA ALTO VIAL LIMITADA (76.196.314-7) | 1/4 | $518.463.260 | no |  | no probada |
| `cot-3-inversiones-g-v-g-limitada.xlsx` | INVERSIONES G V G LIMITADA (77.578.630-2) | 1/4 | $515.091.700 | no |  | no probada |
| `cot-4-inmobiliaria-y-constructora-.csv` | Inmobiliaria y Constructora Brinker S.A. (76.462.149-2) | 1/4 | $495.457.920 | no |  | no probada |
| `cot-5-obras-viales-codivial-spa.xlsx` | OBRAS VIALES CODIVIAL SPA (76.354.430-3) | 1/4 | $499.378.880 | no |  | no probada |
| `cot-6-vialcorp-spa.csv` | VIALCORP SPA (77.066.741-0) | 4/4 | $1.087.988.973 | sí |  | no probada |
