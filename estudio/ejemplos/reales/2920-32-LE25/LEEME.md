# 2920-32-LE25 · INSTALACIÓN DE ESTACIÓN MÉDICA RURAL INSULAR



- **Organismo:** I MUNICIPALIDAD DE JUAN FERNANDEZ (I MUNICIPALIDAD DE JUAN FERNANDEZ), Juan Fernández, Región de Valparaíso.
- **Tipo:** LE · moneda Peso Chileno · 47 líneas · monto estimado total $18.319.918 (publicado).
- **Fechas:** publicada 2025-06-13, cierre 2025-07-14, adjudicada 2025-08-05.
- **Adjudicado (suma de líneas, datos abiertos):** SERVICIOS TECNICOS URBANOS LIMITADA $2.374.970; ZEBRA GENETICS SPA $1.200.000; EQUIPAMED EQUIPAMIENTO MÉDICO SPA $1.138.990; COMERCIAL AUSTIN SPA $941.158; SINERGIA TRADE CHILE SPA $863.900; Empresa individual 1 $848.210; SOCIEDAD DE INVERSIONES DASSEN SPA $294.882; COMERCIALIZADORA DE EQUIPAMIENTO MÉDICO TREMIQ LIMITADA $273.000; DISTRIBUIDORA DE PRODUCTOS MEDICOS MEGAMED CHILE LIMITADA $257.867; EKIPOMED SPA $165.000; DISTRIBUIDORA DE PRODUCTOS DE LABORATORIO DIPROLAB LIMITADA $126.319; IMPORTACION DE IMPLEMENTOS MEDICOS LIMITADA $97.890; SIMMEDICAL SPA $5.533.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2920-32-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-6.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-6.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (1).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-allmedica-sociedad-anonima.xlsx` | ALLMEDICA SOCIEDAD ANONIMA (96.636.310-k) | 12/47 | $4.980.146 | no |  | leyó 12 de 12; hallazgos al subir: codigo_dudoso 12 |
| `cot-2-comercial-austin-spa.csv` | COMERCIAL AUSTIN SPA (77.624.823-1) | 2/47 | $941.158 | sí |  | leyó 2 de 2; hallazgos al subir: codigo_dudoso 2 |
| `cot-3-comercial-maletek-limitada.xlsx` | COMERCIAL MALETEK LIMITADA (96.651.900-2) | 5/47 | $1.117.469 | no |  | leyó 5 de 5; hallazgos al subir: codigo_dudoso 5 |
| `cot-4-comercial-msm-limitada.csv` | COMERCIAL MSM LIMITADA (76.403.662-k) | 4/47 | $710.951 | no |  | leyó 4 de 4; hallazgos al subir: codigo_dudoso 4 |
| `cot-5-comercializadora-de-equipami.xlsx` | COMERCIALIZADORA DE EQUIPAMIENTO MÉDICO TREMIQ LIMITADA (76.810.275-9) | 23/47 | $3.726.500 | sí |  | leyó 23 de 23; hallazgos al subir: codigo_dudoso 23 |
| `cot-6-comercializadora-de-producto.csv` | COMERCIALIZADORA DE PRODUCTOS MEDICOS Y DEPORTIVOS PTM CHILE SPA (77.749.210-1) | 11/47 | $3.493.794 | no |  | no probada |
| `cot-7-comercializadora-health-equi.xlsx` | COMERCIALIZADORA HEALTH EQUIPMENT SUPPLY SPA (76.800.750-0) | 1/47 | $1.479.720 | no |  | no probada |
| `cot-8-dipromed-s-a.csv` | DIPROMED S A (86.397.000-8) | 12/47 | $1.317.871 | no |  | no probada |
| `cot-9-distribuidora-de-productos-d.xlsx` | DISTRIBUIDORA DE PRODUCTOS DE LABORATORIO DIPROLAB LIMITADA (78.027.120-5) | 32/47 | $10.557.120 | sí |  | no probada |
| `cot-10-distribuidora-de-productos-m.csv` | DISTRIBUIDORA DE PRODUCTOS MEDICOS MEGAMED CHILE LIMITADA (76.032.980-0) | 20/47 | $2.682.141 | sí |  | no probada |
| `cot-11-ekipomed-spa.xlsx` | EKIPOMED SPA (77.214.214-5) | 4/47 | $1.796.626 | sí |  | no probada |
| `cot-12-equipamed-equipamiento-medic.csv` | EQUIPAMED EQUIPAMIENTO MÉDICO SPA (78.195.329-6) | 11/47 | $2.473.910 | sí |  | no probada |
| `cot-13-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 23/47 | $3.725.630 | sí |  | no probada |
| `cot-14-importacion-de-implementos-m.csv` | IMPORTACION DE IMPLEMENTOS MEDICOS LIMITADA (76.038.974-9) | 10/47 | $1.010.150 | sí |  | no probada |
| `cot-15-importadora-bioscom-chile-sp.xlsx` | IMPORTADORA BIOSCOM CHILE SPA (76.919.840-7) | 2/47 | $1.488.000 | no |  | no probada |
| `cot-16-importadora-y-distribuidora-.csv` | IMPORTADORA Y DISTRIBUIDORA ARQUIMED LTDA (92.999.000-5) | 1/47 | $1.819.900 | no |  | no probada |
| `cot-17-lortech-spa.xlsx` | LORTECH SPA (76.630.573-3) | 1/47 | $1.515.000 | no |  | no probada |
| `cot-18-mci-spa.csv` | MCI SPA (77.696.498-0) | 2/47 | $954.500 | no |  | no probada |
| `cot-19-servicios-tecnicos-urbanos-l.xlsx` | SERVICIOS TECNICOS URBANOS LIMITADA (77.462.400-7) | 1/47 | $2.374.970 | sí |  | no probada |
| `cot-20-simmedical-spa.csv` | SIMMEDICAL SPA (76.590.071-9) | 15/47 | $4.350.162 | sí |  | no probada |
| `cot-21-sinergia-trade-chile-spa.xlsx` | SINERGIA TRADE CHILE SPA (76.576.352-5) | 31/47 | $3.204.600 | sí |  | no probada |
| `cot-22-sociedad-de-inversiones-dass.csv` | SOCIEDAD DE INVERSIONES DASSEN SPA (77.537.871-9) | 31/47 | $4.512.772 | sí |  | no probada |
| `cot-23-zebra-genetics-spa.xlsx` | ZEBRA GENETICS SPA (77.563.516-9) | 1/47 | $1.200.000 | sí |  | no probada |
| `cot-24-cardiomedics.csv` | cardiomedics (76.631.549-6) | 1/47 | $1.350.000 | no |  | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 0 partidas agregadas. Itemizado: 0 partidas, 47 dudosas. Hallazgos vigentes al final: 93 (codigo_dudoso: 93). Detalle en `resultado.json`.
