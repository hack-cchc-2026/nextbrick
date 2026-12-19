# 2381-89-LE24 · OBRAS DE MEJORAMIENTO PARA LA SEGURIDAD INTEGRAL DE LOS FUNCIONARIOS DEL CESFAM PEDRO LEON GALLO

Obras de mejoramiento para la seguridad de los funcionarios del CESFAM Pedro León Gallo (Copiapó): CCTV, alarmas, control de acceso y obras menores, 6 líneas.

- **Organismo:** I MUNICIPALIDAD DE COPIAPO (DEPARTAMENTO DE ADQUISICIONES DASM), Copiapó, Región de Atacama.
- **Tipo:** LE · moneda Peso Chileno · 6 líneas · monto estimado total $15.000.000 (no visible en la ficha).
- **Fechas:** publicada 2024-11-15, cierre 2024-11-29, adjudicada 2024-12-13.
- **Adjudicado (suma de líneas, datos abiertos):** OSSAVAL SPA $14.002.954.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2381-89-LE24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-11.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-11.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (1).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 6/6 | $13.575.520 | no | Empresa individual (anonimizada). Más barata en total pero no adjudicada. | leyó 6 de 6; hallazgos al subir: codigo_dudoso 1 |
| `cot-2-ossaval-spa.csv` | OSSAVAL SPA (77.361.091-6) | 6/6 | $14.002.954 | sí | Adjudicada en las 6 líneas. | leyó 6 de 6; hallazgos al subir: codigo_dudoso 1 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 5 partidas agregadas. Itemizado: 5 partidas, 1 dudosas. Hallazgos vigentes al final: 3 (codigo_dudoso: 3). Detalle en `resultado.json`.
