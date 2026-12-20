# 892-10-CO25 · CONSERVACION ESTACIONES FLUVIOMETRICAS



- **Organismo:** MINISTERIO DE OBRAS PUBLICAS DIREC CION GRAL DE OO PP DCYF (Dirección General de Aguas - VII Región), Talca, Región del Maule.
- **Tipo:** CO · moneda Peso Chileno · 62 líneas · monto estimado total $53.781.513 (publicado).
- **Fechas:** publicada 2025-10-21, cierre 2025-10-30, adjudicada 2025-11-14.
- **Adjudicado (suma de líneas, datos abiertos):** SIMETRIA CONSTRUCCION Y DISEÑO SPA $50.874.768.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=892-10-CO25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2025-10.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-10.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (2), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 62/62 | $45.227.744 | 2 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L36 0.3x, L33 0.3x) | no probada |
| `cot-2-empresa-individual-2.csv` | Empresa individual 2 (XX.XXX.XXX-X) | 62/62 | $47.830.608 | 2 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L5 0.3x, L9 0.3x) | no probada |
| `cot-3-simetria-construccion-y-dise.xlsx` | SIMETRIA CONSTRUCCION Y DISEÑO SPA (77.161.774-3) | 62/62 | $50.874.768 | 3 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L9 4.4x, L36 4.3x, L3 0.3x); adjudicada en 62 líneas | no probada |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico, el 2026-12-19. Catálogo: 0 partidas agregadas. Itemizado: no se pudo crear (la carga falló). Hallazgos vigentes al final: 0 (ninguno). Detalle en `resultado.json`.

**No se pudo crear la licitación** (HTTP 422): {'detail': 'No se pudo leer itemizado.csv: revisa que sea un Excel o un CSV (UTF-8, separado por ; o ,) válido.'}

**Catálogo:** 62 filas quedaron dudosas al importar (el importador no acepta nombres de más de 120 caracteres y estas descripciones reales son más largas); sus partidas no quedan en el catálogo y las ofertas las marcan como «código dudoso».
