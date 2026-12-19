# 2413-6-LP25 · CONSTRUCCIÓN DE RESALTOS REDUCTORES DE VELOCIDAD



- **Organismo:** I MUNICIPALIDAD DE LO PRADO (SECRETARIA PLANIFICACION COMUNAL), Lo Prado, Región Metropolitana de Santiago.
- **Tipo:** LP · moneda Peso Chileno · 4 líneas · monto estimado total $85.000.000 (publicado).
- **Fechas:** publicada 2025-01-28, cierre 2025-02-18, adjudicada 2025-03-19.
- **Adjudicado (suma de líneas, datos abiertos):** Empresa individual 2 $196.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=2413-6-LP25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de datos abiertos de ChileCompra `lic_2025-1.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-1.zip, descargado el 2026-12-19). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados (3).
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), convertidas con `scripts/datos_reales/armar_licitacion.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad original va entre corchetes al final de la descripción.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|---|
| `cot-1-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 4/4 | $245.400 | no |  | no probada |
| `cot-2-empresa-individual-2.csv` | Empresa individual 2 (XX.XXX.XXX-X) | 4/4 | $196.000 | sí |  | no probada |
| `cot-3-inversiones-construccion-y-s.xlsx` | INVERSIONES CONSTRUCCION Y SERVICIOS RENAYCO LIMITADA (76.262.715-9) | 4/4 | $218.600 | no |  | no probada |
| `cot-4-oferente-persona-natural-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 4/4 | $205.000 | no |  | no probada |
