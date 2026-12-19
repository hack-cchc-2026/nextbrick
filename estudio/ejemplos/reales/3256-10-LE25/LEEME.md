# 3256-10-LE25 · MANTENCION MATRIZ AGUA POTABLE POBLACION NAVAL



- **Organismo:** DIRECCION DE ABASTECIMIENTO DE LA ARMADA (DEPTO. DE OBRAS Y CONSTRUCCIONES DE LA IIa Z.N.), Talcahuano, Región del Biobío.
- **Tipo:** LE · moneda Peso Chileno · 26 líneas · monto estimado total $66.000.000 (publicado).
- **Fechas:** publicada 2025-08-18, cierre 2025-08-28, adjudicada 2025-09-02.
- **Adjudicado (suma de líneas, datos abiertos):** COMERCIAL INTEGRAL JERUT LIMITADA $19.628.800.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=3256-10-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2025-8.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-8.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (0), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-comercial-integral-jerut-lim.xlsx` | COMERCIAL INTEGRAL JERUT LIMITADA (77.748.757-4) | 26/26 | $23.001.526 | adjudicada en 25 líneas | leyó 26 de 26; hallazgos al subir: ninguno |
| `cot-2-krah-america-latina-s-a.csv` | KRAH AMERICA LATINA S.A. (76.014.035-K) | 12/26 | $15.533.892 | oferta 12 de 26 líneas (omite el resto) | leyó 12 de 12; hallazgos al subir: iva_o_moneda 1, omision 14 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico, el 2026-12-19. Catálogo: 26 partidas agregadas. Itemizado: 26 partidas, 0 dudosas. Hallazgos vigentes al final: 15 (iva_o_moneda: 1, omision: 14). Detalle en `resultado.json`.
