# 2271-43-LE25 · Trabajos de regularización de la oficina de Transporte y otros trabajos en la Zona Aeroportuaria Central



- **Organismo:** DIRECCION GENERAL DE AERONAUTICA CIVIL (UNIDAD DE COMPRA ZONAL CENTRAL), , Región Metropolitana de Santiago.
- **Tipo:** LE · moneda Peso Chileno · 8 líneas · monto estimado total $7.480.000 (publicado).
- **Fechas:** publicada 2025-08-01, cierre 2025-08-13, adjudicada 2025-08-18.
- **Adjudicado (suma de líneas, datos abiertos):** KOCH INGENIERIA Y CONSTRUCCION LTDA $5.879.500.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2271-43-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2025-8.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-8.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (1), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-inmobiliaria-y-constructora-.xlsx` | INMOBILIARIA Y CONSTRUCTORA ARQCONS SPA (77.312.375-6) | 8/8 | $4.770.686 | sin nada llamativo frente a los demás | leyó 8 de 8; hallazgos al subir: ninguno |
| `cot-2-koch-ingenieria-y-construcci.csv` | KOCH INGENIERIA Y CONSTRUCCION LTDA (76.826.890-8) | 8/8 | $5.879.500 | adjudicada en 8 líneas | leyó 8 de 8; hallazgos al subir: ninguno |
| `cot-3-nyj-servicios-y-proyectos-li.xlsx` | NYJ SERVICIOS Y PROYECTOS LIMITADA (77.305.719-2) | 8/8 | $4.913.582 | 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L4 0.3x) | leyó 8 de 8; hallazgos al subir: ninguno |
| `cot-4-oferente-persona-natural-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 8/8 | $5.970.000 | 2 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L8 0.2x, L5 0.3x) | leyó 8 de 8; hallazgos al subir: ninguno |
| `cot-5-zona-norte-servicios-spa.xlsx` | ZONA NORTE SERVICIOS SPA (76.953.023-1) | 8/8 | $5.443.179 | sin nada llamativo frente a los demás | leyó 8 de 8; hallazgos al subir: ninguno |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico, el 2026-12-19. Catálogo: 8 partidas agregadas. Itemizado: 8 partidas, 0 dudosas. Hallazgos vigentes al final: 0 (ninguno). Detalle en `resultado.json`.
