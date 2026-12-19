# 1024-29-LE25 · SERV. SISTEMA LUMINARIAS PESAJE HUARA DRV-TARAPACA



- **Organismo:** MINISTERIO DE OBRAS PUBLICAS DIREC CION GRAL DE OO PP DCYF (Dirección de Vialidad - I Región - Dirección Regional), Iquique, Región de Tarapacá.
- **Tipo:** LE · moneda Peso Chileno · 7 líneas · monto estimado total $55.000.000 (no visible en la ficha).
- **Fechas:** publicada 2025-09-25, cierre 2025-09-30, adjudicada 2025-10-10.
- **Adjudicado (suma de líneas, datos abiertos):** S&S INGENIERÍA SPA $43.200.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1024-29-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2025-9.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-9.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (0), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-general-service-brain.xlsx` | GENERAL SERVICE BRAIN (76.946.577-4) | 7/7 | $38.000.000 | sin nada llamativo frente a los demás | leyó 7 de 7; hallazgos al subir: ninguno |
| `cot-2-s-s-ingenieria-spa.csv` | S&S INGENIERÍA SPA (77.921.484-2) | 7/7 | $43.200.000 | adjudicada en 7 líneas | leyó 7 de 7; hallazgos al subir: ninguno |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico, el 2026-12-19. Catálogo: 7 partidas agregadas. Itemizado: 7 partidas, 0 dudosas. Hallazgos vigentes al final: 0 (ninguno). Detalle en `resultado.json`.
