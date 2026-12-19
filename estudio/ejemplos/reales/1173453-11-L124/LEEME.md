# 1173453-11-L124 · ADQUISICION DE MATERIALES DE CONSTRUCCION PARA EL C.E.T. DEL C.C.P. DE COPIAPÓ



- **Organismo:** DIRECCION GENERAL DE GENDARMERIA DE CHIL (CET Cerrado CCP Copiapo), Copiapó, Región de Atacama.
- **Tipo:** L1 · moneda Peso Chileno · 38 líneas · monto estimado total $4.473.337 (publicado).
- **Fechas:** publicada 2024-11-08, cierre 2024-11-15, adjudicada 2024-12-23.
- **Adjudicado (suma de líneas, datos abiertos):** DELMAR CHILE SPA $909.186; HARRO INGENIERIA & CONSULTORES LIMITADA $647.960; Empresa individual 1 $624.000.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1173453-11-L124

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2024-11.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2024-11.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (2), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-alma-inversiones-spa.xlsx` | ALMA INVERSIONES SPA (77.804.752-7) | 38/38 | $3.583.184 | 3 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L25 0.2x, L7 4.0x, L24 0.3x) | no probada |
| `cot-2-delmar-chile-spa.csv` | DELMAR CHILE SPA (77.879.905-7) | 38/38 | $2.973.348 | 5 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L25 0.2x, L7 0.3x, L17 0.3x); adjudicada en 17 líneas | no probada |
| `cot-3-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 38/38 | $3.229.000 | 6 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L25 11.5x, L32 6.8x, L24 4.9x); adjudicada en 6 líneas | no probada |
| `cot-4-empresa-individual-2.csv` | Empresa individual 2 (XX.XXX.XXX-X) | 38/38 | $4.493.155 | total 1.32x la mediana de las ofertas completas; 6 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L25 8.8x, L18 4.8x, L24 4.7x) | no probada |
| `cot-5-harro-ingenieria-consultores.xlsx` | HARRO INGENIERIA & CONSULTORES LIMITADA (76.223.013-5) | 28/38 | $2.416.910 | oferta 28 de 38 líneas (omite el resto); 2 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L25 0.2x, L34 4.0x); adjudicada en 15 líneas | no probada |
