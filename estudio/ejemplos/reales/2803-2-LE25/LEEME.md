# 2803-2-LE25 · MANTENCION AIRES ACONDICIONADOS Y REFRIG. CLINICOS



- **Organismo:** MUNICIPALIDAD DE LOS ANDES (Departamento de Salud Municipal), Los Andes, Región de Valparaíso.
- **Tipo:** LE · moneda Peso Chileno · 16 líneas · monto estimado total $25.000.000 (no visible en la ficha).
- **Fechas:** publicada 2025-03-27, cierre 2025-04-07, adjudicada 2025-06-05.
- **Adjudicado (suma de líneas, datos abiertos):** Empresa individual 3 $25.005; AIR COLD SPA $10.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2803-2-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-3.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-3.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (3).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-air-cold-spa.xlsx` | AIR COLD SPA (76.583.192-K) | 16/16 | $16 | sí |  | leyó 16 de 16; hallazgos al subir: ninguno |
| `cot-2-enauta-spa.csv` | ENAUTA SPA (77.555.194-1) | 3/16 | $2.721.000 | no |  | leyó 3 de 3; hallazgos al subir: omision 13 |
| `cot-3-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 16/16 | $16 | no |  | leyó 16 de 16; hallazgos al subir: ninguno |
| `cot-4-empresa-individual-2.csv` | Empresa individual 2 (XX.XXX.XXX-X) | 16/16 | $16 | no |  | leyó 16 de 16; hallazgos al subir: ninguno |
| `cot-5-empresa-individual-3.xlsx` | Empresa individual 3 (XX.XXX.XXX-X) | 16/16 | $25.015 | sí |  | leyó 16 de 16; hallazgos al subir: ninguno |
| `cot-6-mundo-servi-ingenieria-y-man.csv` | MUNDO SERVI INGENIERÍA Y MANTENCIÓN LIMITADA (77.120.379-5) | 16/16 | $7.950.000 | no |  | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 16 partidas agregadas. Itemizado: 16 partidas, 0 dudosas. Hallazgos vigentes al final: 13 (omision: 13). Detalle en `resultado.json`.
