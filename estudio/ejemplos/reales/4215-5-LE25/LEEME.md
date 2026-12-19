# 4215-5-LE25 · Mejoramiento VV.FF. Pichi Pelluco en Puerto Montt



- **Organismo:** DIRECCION GENERAL DE AERONAUTICA CIVIL (UNIDAD DE COMPRA BIENESTAR SOCIAL PUERTO MONTT), Puerto Montt, Región de los Lagos.
- **Tipo:** LE · moneda Peso Chileno · 7 líneas · monto estimado total $8.650.000 (publicado).
- **Fechas:** publicada 2025-08-22, cierre 2025-09-03, adjudicada 2025-09-12.
- **Adjudicado (suma de líneas, datos abiertos):** SOCIEDAD DE INGENIERIA Y CONSTRUCCIÓN MARSUR SPA $7.105.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=4215-5-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2025-8.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-8.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (2), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 7/7 | $6.929.979 | sin nada llamativo frente a los demás | leyó 7 de 7; hallazgos al subir: ninguno |
| `cot-2-empresa-individual-2.csv` | Empresa individual 2 (XX.XXX.XXX-X) | 7/7 | $6.786.000 | sin nada llamativo frente a los demás | leyó 7 de 7; hallazgos al subir: ninguno |
| `cot-3-lyl-servicios-integrales-spa.xlsx` | LYL SERVICIOS INTEGRALES SPA (77.636.506-8) | 7/7 | $7.013.000 | sin nada llamativo frente a los demás | leyó 7 de 7; hallazgos al subir: ninguno |
| `cot-4-madecova-ingenieria-construc.csv` | MADECOVA INGENIERÍA & CONSTRUCCIÓN SPA (76.588.727-5) | 7/7 | $12.285.000 | total 1.75x la mediana de las ofertas completas; 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L6 4.2x) | leyó 7 de 7; hallazgos al subir: ninguno |
| `cot-5-sociedad-de-ingenieria-y-con.xlsx` | SOCIEDAD DE INGENIERIA Y CONSTRUCCIÓN MARSUR SPA (76.357.377-k) | 7/7 | $7.105.000 | adjudicada en 7 líneas | leyó 7 de 7; hallazgos al subir: ninguno |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico, el 2026-12-19. Catálogo: 7 partidas agregadas. Itemizado: 7 partidas, 0 dudosas. Hallazgos vigentes al final: 0 (ninguno). Detalle en `resultado.json`.
