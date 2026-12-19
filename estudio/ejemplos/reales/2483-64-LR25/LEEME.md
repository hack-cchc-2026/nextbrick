# 2483-64-LR25 · SUMINISTRO DE RETIRO E INSTALACIÓN DE EQUIPAMIENTO URBANO MUNICIPALIDAD DE QUILICURA



- **Organismo:** I MUNICIPALIDAD DE QUILICURA (DEPARTAMENTO COMPRAS PÚBLICAS), , Región Metropolitana de Santiago.
- **Tipo:** LR · moneda Peso Chileno · 6 líneas · monto estimado total $1.000.000.000 (no visible en la ficha).
- **Fechas:** publicada 2025-04-15, cierre 2025-05-19, adjudicada 2025-07-11.
- **Adjudicado (suma de líneas, datos abiertos):** EBT S.A. $131.150.254; Empresa individual 1 $50.052.317; INFRAESTRUCTURAS DEPORTIVAS Y RECREACIONALES CHILE SPA $8.740.000; BOREAS ARQTEX SPA $1.921.800.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2483-64-LR25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-4.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-4.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (4).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-boreas-arqtex-spa.xlsx` | BOREAS ARQTEX SPA (77.954.446-K) | 1/6 | $1.921.800 | sí |  | leyó 1 de 1; hallazgos al subir: omision 5 |
| `cot-2-comercial-felp-spa.csv` | COMERCIAL FELP SPA (76.427.199-8) | 4/6 | $249.944.445 | no |  | leyó 4 de 4; hallazgos al subir: omision 2 |
| `cot-3-diseno-y-construccion-lugar-.xlsx` | DISENO Y CONSTRUCCION LUGAR COMUN SPA (76.903.400-5) | 5/6 | $231.117.082 | no |  | leyó 5 de 5; hallazgos al subir: omision 1 |
| `cot-4-ebt-s-a.csv` | EBT S.A. (76.105.493-7) | 5/6 | $172.212.743 | sí |  | leyó 5 de 5; hallazgos al subir: omision 1 |
| `cot-5-equipamiento-urbano-eto-chil.xlsx` | EQUIPAMIENTO URBANO ETO CHILE LIMITADA (76.181.036-7) | 3/6 | $173.148.482 | no |  | leyó 3 de 3; hallazgos al subir: omision 3 |
| `cot-6-empresa-individual-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 6/6 | $344.964.019 | sí |  | no probada |
| `cot-7-empresa-individual-2.xlsx` | Empresa individual 2 (XX.XXX.XXX-X) | 5/6 | $207.350.000 | no |  | no probada |
| `cot-8-empresa-individual-3.csv` | Empresa individual 3 (XX.XXX.XXX-X) | 1/6 | $3.083.000 | no |  | no probada |
| `cot-9-empresa-individual-4.xlsx` | Empresa individual 4 (XX.XXX.XXX-X) | 1/6 | $5.201.400 | no |  | no probada |
| `cot-10-infraestructuras-deportivas-.csv` | INFRAESTRUCTURAS DEPORTIVAS Y RECREACIONALES CHILE SPA (76.176.585-k) | 6/6 | $276.467.324 | sí |  | no probada |
| `cot-11-ritter-spa.xlsx` | RITTER SPA (76.988.456-4) | 1/6 | $4.467.700 | no |  | no probada |
| `cot-12-sociedad-comercial-e-industr.csv` | SOCIEDAD COMERCIAL E INDUSTRIAL DOUGLAS Y ASOCIADOS SAC (76.401.589-4) | 2/6 | $233.900.000 | no |  | no probada |
| `cot-13-sociedad-piazza-spa.xlsx` | SOCIEDAD PIAZZA SPA (76.857.946-6) | 6/6 | $150.695.000 | no |  | no probada |
| `cot-14-titan-ingenieria-y-construcc.csv` | TITAN INGENIERIA Y CONSTRUCCION SPA (77.891.035-7) | 6/6 | $408.467.600 | no |  | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 6 partidas agregadas. Itemizado: 6 partidas, 0 dudosas. Hallazgos vigentes al final: 12 (omision: 12). Detalle en `resultado.json`.
