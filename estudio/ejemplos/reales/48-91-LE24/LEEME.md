# 48-91-LE24 · Materiales para la Sección de Mantención



- **Organismo:** SERVICIO DE VIVIENDA Y URBANIZACION AREA METROPOLITANA (SERVIU Metropolitano), Santiago, Región Metropolitana de Santiago.
- **Tipo:** LE · moneda Peso Chileno · 5 líneas · monto estimado total $9.400.000 (publicado).
- **Fechas:** publicada 2024-12-20, cierre 2024-12-27, adjudicada 2024-12-30.
- **Adjudicado (suma de líneas, datos abiertos):** DIPROMERC SPA $3.218.246; ESP INGENIERÍA Y ARQUITECTURA SPA $1.238.157; COMERCIAL ASIRUTEK LIMITADA $198.100.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=48-91-LE24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-12.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-12.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (7).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-autoservicio-ferretero-san-m.xlsx` | AUTOSERVICIO FERRETERO SAN MIGUEL LTDA (78.069.140-9) | 5/5 | $6.030.891 | no |  | leyó 5 de 5; hallazgos al subir: ninguno |
| `cot-2-barotech-spa.csv` | BAROTECH SPA (76.772.598-1) | 1/5 | $1.473.000 | no |  | leyó 1 de 1; hallazgos al subir: omision 4 |
| `cot-3-comercial-asirutek-limitada.xlsx` | COMERCIAL ASIRUTEK LIMITADA (77.062.099-6) | 5/5 | $7.386.500 | sí |  | leyó 5 de 5; hallazgos al subir: ninguno |
| `cot-4-dipromerc-spa.csv` | DIPROMERC SPA (78.005.746-7) | 5/5 | $5.012.163 | sí |  | leyó 5 de 5; hallazgos al subir: ninguno |
| `cot-5-esp-ingenieria-y-arquitectur.xlsx` | ESP INGENIERÍA Y ARQUITECTURA SPA (77.627.676-6) | 5/5 | $5.630.048 | sí |  | leyó 5 de 5; hallazgos al subir: ninguno |
| `cot-6-empresa-individual-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 3/5 | $4.439.711 | no |  | no probada |
| `cot-7-empresa-individual-2.xlsx` | Empresa individual 2 (XX.XXX.XXX-X) | 4/5 | $6.449.300 | no |  | no probada |
| `cot-8-empresa-individual-3.csv` | Empresa individual 3 (XX.XXX.XXX-X) | 5/5 | $7.725.000 | no |  | no probada |
| `cot-9-empresa-individual-4.xlsx` | Empresa individual 4 (XX.XXX.XXX-X) | 5/5 | $5.641.341 | no |  | no probada |
| `cot-10-empresa-individual-5.csv` | Empresa individual 5 (XX.XXX.XXX-X) | 5/5 | $6.629.330 | no |  | no probada |
| `cot-11-empresa-individual-6.xlsx` | Empresa individual 6 (XX.XXX.XXX-X) | 1/5 | $4.215.158 | no |  | no probada |
| `cot-12-ferrexpress-spa.csv` | FERREXPRESS SPA (77.356.106-0) | 5/5 | $5.180.609 | no |  | no probada |
| `cot-13-ingenieria-maitenes-spa.xlsx` | INGENIERIA MAITENES SPA (76.747.066-5) | 4/5 | $5.968.700 | no |  | no probada |
| `cot-14-inmobiliaria-innova-spa.csv` | INMOBILIARIA INNOVA SPA (76.924.082-9) | 5/5 | $11.594.190 | no |  | no probada |
| `cot-15-mosil-limitada.xlsx` | MOSIL LIMITADA (76.722.635-7) | 5/5 | $5.918.950 | no |  | no probada |
| `cot-16-oferente-persona-natural-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 5/5 | $7.450.645 | no |  | no probada |
| `cot-17-siee-spa.xlsx` | SIEE SPA (77.059.383-2) | 1/5 | $766.430 | no |  | no probada |
| `cot-18-sociedad-comercial-m-t-spa.csv` | SOCIEDAD COMERCIAL M&T SPA (77.540.301-2) | 5/5 | $6.271.178 | no |  | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 5 partidas agregadas. Itemizado: 5 partidas, 0 dudosas. Hallazgos vigentes al final: 4 (omision: 4). Detalle en `resultado.json`.
