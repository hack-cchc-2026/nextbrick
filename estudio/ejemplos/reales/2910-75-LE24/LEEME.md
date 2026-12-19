# 2910-75-LE24 · SERVICIOS DE CONSTRUCCION

Cierre de hall de acceso, reparación de frontis y techo cortafuego para estanque de petróleo en el CESFAM de Futrono. Dos ofertas completas a ±4 %.

- **Organismo:** I MUNICIPALIDAD DE FUTRONO (Departamento de Salud), Futrono, Región de Los Ríos.
- **Tipo:** LE · moneda Peso Chileno · 3 líneas · monto estimado total $20.103.257 (no visible en la ficha).
- **Fechas:** publicada 2024-11-11, cierre 2024-11-21, adjudicada 2024-12-02.
- **Adjudicado (suma de líneas, datos abiertos):** CIMA SPA $15.212.600.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2910-75-LE24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-11.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-11.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas individuales (E.I.R.L. o razón social con nombre de persona) van anonimizados (0); los correos y teléfonos en textos libres se reemplazan.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion4.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-cima-spa.xlsx` | CIMA SPA (77.943.521-0) | 3/3 | $15.212.600 | sí | Total 0.96x la mediana de las completas; adjudicada en 3 línea(s). | leyó 3 de 3; hallazgos al subir: ninguno |
| `cot-2-construcciones-fegobra-spa.csv` | CONSTRUCCIONES FEGOBRA SPA (77.781.801-5) | 3/3 | $16.420.586 | no | Total 1.04x la mediana de las completas. | leyó 3 de 3; hallazgos al subir: ninguno |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 3 partidas agregadas. Itemizado: 3 partidas, 0 dudosas. Hallazgos vigentes al final: 0 (ninguno). Detalle en `resultado.json`.
