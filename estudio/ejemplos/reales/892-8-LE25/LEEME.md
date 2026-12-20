# 892-8-LE25 · CONSERVACION DE ESTACIONES METEOROLOGICAS.



- **Organismo:** MINISTERIO DE OBRAS PUBLICAS DIREC CION GRAL DE OO PP DCYF (Dirección General de Aguas - VII Región), Talca, Región del Maule.
- **Tipo:** LE · moneda Peso Chileno · 58 líneas · monto estimado total $46.218.487 (no visible en la ficha).
- **Fechas:** publicada 2025-08-19, cierre 2025-09-08, adjudicada 2025-10-07.
- **Adjudicado (suma de líneas, datos abiertos):** SIMETRIA CONSTRUCCION Y DISEÑO SPA $44.739.820.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=892-8-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2025-8.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-8.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (2), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 58/58 | $34.010.670 | 1 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L30 0.3x) | no probada |
| `cot-2-empresa-individual-2.csv` | Empresa individual 2 (XX.XXX.XXX-X) | 58/58 | $37.777.090 | sin nada llamativo frente a los demás | no probada |
| `cot-3-servema-spa.xlsx` | SERVEMA SPA (76.333.652-2) | 58/58 | $36.790.000 | sin nada llamativo frente a los demás | no probada |
| `cot-4-simetria-construccion-y-dise.csv` | SIMETRIA CONSTRUCCION Y DISEÑO SPA (77.161.774-3) | 58/58 | $44.739.820 | adjudicada en 58 líneas | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico, el 2026-12-19. Catálogo: 0 partidas agregadas. Itemizado: no se pudo crear (la carga falló). Hallazgos vigentes al final: 0 (ninguno). Detalle en `resultado.json`.

**No se pudo crear la licitación** (HTTP 422): {'detail': 'No se pudo leer itemizado.csv: revisa que sea un Excel o un CSV (UTF-8, separado por ; o ,) válido.'}

**Catálogo:** 58 filas quedaron dudosas al importar (el importador no acepta nombres de más de 120 caracteres y estas descripciones reales son más largas); sus partidas no quedan en el catálogo y las ofertas las marcan como «código dudoso».
