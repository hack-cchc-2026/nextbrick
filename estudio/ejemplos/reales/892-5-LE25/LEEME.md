# 892-5-LE25 · CONSERVACIÓN DE ESTACIONES PIEZOMÉTRICAS



- **Organismo:** MINISTERIO DE OBRAS PUBLICAS DIREC CION GRAL DE OO PP DCYF (Dirección General de Aguas - VII Región), Talca, Región del Maule.
- **Tipo:** LE · moneda Peso Chileno · 42 líneas · monto estimado total $20.000.000 (no visible en la ficha).
- **Fechas:** publicada 2025-07-17, cierre 2025-08-06, adjudicada 2025-08-29.
- **Adjudicado (suma de líneas, datos abiertos):** CONSTRUCTORA LOS ARRAYANES SPA $11.513.250.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=892-5-LE25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2025-7.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-7.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (3), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-constructora-e-inmobiliaria-.xlsx` | CONSTRUCTORA E INMOBILIARIA REGIONAL SPA (76.971.765-k) | 42/42 | $15.508.680 | sin nada llamativo frente a los demás | leyó 42 de 42; hallazgos al subir: codigo_dudoso 14 |
| `cot-2-constructora-los-arrayanes-s.csv` | CONSTRUCTORA LOS ARRAYANES SPA (77.741.822-K) | 42/42 | $11.513.250 | 14 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L31 0.2x, L12 0.2x, L15 0.2x); adjudicada en 42 líneas | leyó 42 de 42; hallazgos al subir: codigo_dudoso 14 |
| `cot-3-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 42/42 | $12.327.681 | sin nada llamativo frente a los demás | leyó 42 de 42; hallazgos al subir: codigo_dudoso 14 |
| `cot-4-get-biosave-spa.csv` | GET BIOSAVE SPA (77.871.582-1) | 42/42 | $16.770.286 | sin nada llamativo frente a los demás | leyó 42 de 42; hallazgos al subir: codigo_dudoso 14 |
| `cot-5-mantencion-construccion-desa.xlsx` | MANTENCIÓN, CONSTRUCCIÓN, DESARROLLO E INGENIERÍA SPA (77.979.046-0) | 42/42 | $16.799.012 | sin nada llamativo frente a los demás | leyó 42 de 42; hallazgos al subir: codigo_dudoso 14 |
| `cot-6-oferente-persona-natural-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 42/42 | $9.404.600 | total 0.63x la mediana de las ofertas completas | leyó 42 de 42; hallazgos al subir: codigo_dudoso 14 |
| `cot-7-oferente-persona-natural-2.xlsx` | Oferente persona natural 2 (XX.XXX.XXX-X) | 42/42 | $16.457.000 | sin nada llamativo frente a los demás | leyó 42 de 42; hallazgos al subir: codigo_dudoso 14 |
| `cot-8-r-m-ingenieria-spa.csv` | R&M INGENIERIA SPA (78.112.945-3) | 42/42 | $14.982.443 | sin nada llamativo frente a los demás | leyó 42 de 42; hallazgos al subir: codigo_dudoso 14 |
| `cot-9-servema-spa.xlsx` | SERVEMA SPA (76.333.652-2) | 42/42 | $16.271.848 | sin nada llamativo frente a los demás | leyó 42 de 42; hallazgos al subir: codigo_dudoso 14 |
| `cot-10-servimant-cya-spa.csv` | SERVIMANT CYA SPA (76.741.565-6) | 42/42 | $9.500.000 | total 0.63x la mediana de las ofertas completas | leyó 42 de 42; hallazgos al subir: codigo_dudoso 14 |
| `cot-11-simetria-construccion-y-dise.xlsx` | SIMETRIA CONSTRUCCION Y DISEÑO SPA (77.161.774-3) | 42/42 | $11.206.484 | total 0.75x la mediana de las ofertas completas; 2 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L25 0.3x, L33 0.3x) | leyó 42 de 42; hallazgos al subir: codigo_dudoso 14 |

## Prueba contra el backend local

Backend en memoria, sin presupuesto ni histórico, el 2026-12-19. Catálogo: 28 partidas agregadas. Itemizado: 28 partidas, 14 dudosas. Hallazgos vigentes al final: 168 (codigo_dudoso: 168). Detalle en `resultado.json`.

**Catálogo:** 14 filas quedaron dudosas al importar (el importador no acepta nombres de más de 120 caracteres y estas descripciones reales son más largas); sus partidas no quedan en el catálogo y las ofertas las marcan como «código dudoso».
