# 1210674-33-LQ24 · MEJORAMIENTO DE ESPACIOS CENTROS AADD



- **Organismo:** SERVICIO NACIONAL DE PROTECCIÓN ESPECIALIZADA A LA NIÑEZ Y ADOLESCENCI (ADMINISTRACIÓN DIRECTA REGIÓN METROPOLITANA), Santiago, Región Metropolitana de Santiago.
- **Tipo:** LQ · moneda Peso Chileno · 8 líneas · monto estimado total $219.000.000 (publicado).
- **Fechas:** publicada 2024-10-28, cierre 2024-11-08, adjudicada 2024-11-14.
- **Adjudicado (suma de líneas, datos abiertos):** INMOBILIARIA Y CONSTRUCTORA SANTA ANA LIMITADA $83.725.068; TERRANOVAC ARQUITECTOS E INGENIEROS CONSTRUCTORES LIMITADA $74.395.729.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1210674-33-LQ24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2024-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-10.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (0), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-constanzo-spa.xlsx` | CONSTANZO SPA (77.805.011-0) | 8/8 | $152.042.678 | sin nada llamativo frente a los demás | leyó 8 de 8; hallazgos al subir: ninguno |
| `cot-2-inmobiliaria-y-constructora-.csv` | INMOBILIARIA Y CONSTRUCTORA SANTA ANA LIMITADA (76.062.452-7) | 3/8 | $83.725.068 | oferta 3 de 8 líneas (omite el resto); adjudicada en 3 líneas | leyó 3 de 3; hallazgos al subir: iva_o_moneda 1, omision 5 |
| `cot-3-terranovac-arquitectos-e-ing.xlsx` | TERRANOVAC ARQUITECTOS E INGENIEROS CONSTRUCTORES LIMITADA (77.165.921-7) | 7/8 | $142.781.712 | oferta 7 de 8 líneas (omite el resto); adjudicada en 4 líneas | leyó 7 de 7; hallazgos al subir: omision 1 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico, el 2026-12-19. Catálogo: 8 partidas agregadas. Itemizado: 8 partidas, 0 dudosas. Hallazgos vigentes al final: 6 (omision: 6). Detalle en `resultado.json`.
