# 2721-64-L124 · Materiales Cierre Perimetral Sede Social 14 Febr.



- **Organismo:** I MUNICIPALIDAD DE BUIN (MUNICIPALIDAD DE BUIN- ADQUISICIONES), Buin, Región Metropolitana de Santiago.
- **Tipo:** L1 · moneda Peso Chileno · 20 líneas · monto estimado total $4.400.000 (publicado).
- **Fechas:** publicada 2024-10-22, cierre 2024-10-28, adjudicada 2025-01-09.
- **Adjudicado (suma de líneas, datos abiertos):** Empresa individual 1 $3.338.331.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2721-64-L124

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-10.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (5).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-autoservicio-ferretero-san-m.xlsx` | AUTOSERVICIO FERRETERO SAN MIGUEL LTDA (78.069.140-9) | 20/20 | $3.455.992 | no |  | leyó 20 de 20; hallazgos al subir: omision 4 |
| `cot-2-centro-comercial-vicuna-mack.csv` | CENTRO COMERCIAL VICUNA MACKENNA LTDA (79.862.000-2) | 20/20 | $3.449.440 | no |  | leyó 20 de 20; hallazgos al subir: omision 4 |
| `cot-3-dipromerc-spa.xlsx` | DIPROMERC SPA (78.005.746-7) | 20/20 | $3.744.106 | no |  | leyó 20 de 20; hallazgos al subir: omision 4 |
| `cot-4-empresa-individual-1.csv` | Empresa individual 1 (XX.XXX.XXX-X) | 20/20 | $3.338.331 | sí |  | leyó 20 de 20; hallazgos al subir: omision 4 |
| `cot-5-empresa-individual-2.xlsx` | Empresa individual 2 (XX.XXX.XXX-X) | 20/20 | $5.720.316 | no |  | leyó 20 de 20; hallazgos al subir: omision 4 |
| `cot-6-empresa-individual-3.csv` | Empresa individual 3 (XX.XXX.XXX-X) | 20/20 | $3.686.704 | no |  | no probada |
| `cot-7-oferente-persona-natural-1.xlsx` | Oferente persona natural 1 (XX.XXX.XXX-X) | 20/20 | $2.719.940 | no |  | no probada |
| `cot-8-oferente-persona-natural-2.csv` | Oferente persona natural 2 (XX.XXX.XXX-X) | 20/20 | $3.298.279 | no |  | no probada |
| `cot-9-sociedad-comercial-m-t-spa.xlsx` | SOCIEDAD COMERCIAL M&T SPA (77.540.301-2) | 20/20 | $3.693.154 | no |  | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 20 partidas agregadas. Itemizado: 20 partidas, 0 dudosas. Hallazgos vigentes al final: 20 (omision: 20). Detalle en `resultado.json`.
