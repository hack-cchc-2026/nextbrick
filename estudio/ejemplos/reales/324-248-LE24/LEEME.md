# 324-248-LE24 · ADQUISICION DE MATERIALES DE MANTENCION



- **Organismo:** I MUNICIPALIDAD DE CERRILLOS (Administración y Finanzas - Abastecimiento), Cerrillos, Región Metropolitana de Santiago.
- **Tipo:** LE · moneda Peso Chileno · 20 líneas · monto estimado total $7.278.750 (publicado).
- **Fechas:** publicada 2024-10-02, cierre 2024-10-09, adjudicada 2024-12-13.
- **Adjudicado (suma de líneas, datos abiertos):** DISTRIBUIDORA DE MATERIALES DE CONSTRUCCION RAPEL LIMITADA $2.210.400; Empresa individual 3 $1.725.020; COMERCIAL ASIRUTEK LIMITADA $495.000; Empresa individual 2 $93.828.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=324-248-LE24

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2024-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-10.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (3).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-comercial-asirutek-limitada.xlsx` | COMERCIAL ASIRUTEK LIMITADA (77.062.099-6) | 19/20 | $5.904.630 | sí |  | leyó 19 de 19; hallazgos al subir: omision 1 |
| `cot-2-distribuidora-de-materiales-.csv` | DISTRIBUIDORA DE MATERIALES DE CONSTRUCCION RAPEL LIMITADA (77.291.503-9) | 20/20 | $5.866.400 | sí |  | leyó 20 de 20; hallazgos al subir: ninguno |
| `cot-3-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 20/20 | $7.608.770 | no |  | leyó 20 de 20; hallazgos al subir: iva_o_moneda 1 |
| `cot-4-empresa-individual-2.csv` | Empresa individual 2 (XX.XXX.XXX-X) | 16/20 | $5.219.212 | sí |  | leyó 16 de 16; hallazgos al subir: omision 4 |
| `cot-5-empresa-individual-3.xlsx` | Empresa individual 3 (XX.XXX.XXX-X) | 20/20 | $6.107.752 | sí |  | leyó 20 de 20; hallazgos al subir: ninguno |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico cargados, el 2026-12-19. Catálogo: 20 partidas agregadas. Itemizado: 20 partidas, 0 dudosas. Hallazgos vigentes al final: 5 (omision: 5). Detalle en `resultado.json`.
