# 926853-3-LP25 · Obras menores temporales y casas comandos ZB Vald



- **Organismo:** DIVISION LOGISTICA DEL EJERCITO (Zona de Bienestar Valdivia), Valdivia, Región de Los Ríos.
- **Tipo:** LP · moneda Peso Chileno · 13 líneas · monto estimado total $117.797.765 (no visible en la ficha).
- **Fechas:** publicada 2025-01-22, cierre 2025-02-11, adjudicada 2025-03-03.
- **Adjudicado (suma de líneas, datos abiertos):** Oferente persona natural 1 $26.178.966; Empresa individual 1 $2.363.500.
- **Ficha:** https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=926853-3-LP25

## De dónde sale cada archivo

- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos de ChileCompra `lic_2025-1.csv` (https://transparenciachc.blob.core.windows.net/lic-da/2025-1.zip, portal https://datos-abiertos.chilecompra.cl/; accedido el 2026-12-19). Una fila por línea y oferente. Personas naturales y empresas individuales o con nombre de persona van anonimizadas (2), sin su texto libre; correos y teléfonos, borrados.
- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). Unidades sin equivalente quedan como `un` con la original entre corchetes.
- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato (xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de ofertas», que pide iniciar sesión.
- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.

## Ofertas

| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |
|---|---|---|---|---|---|
| `cot-1-empresa-individual-1.xlsx` | Empresa individual 1 (XX.XXX.XXX-X) | 5/13 | $42.831.200 | oferta 5 de 13 líneas (omite el resto); 3 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L2 8589700.0x, L7 5801500.0x, L11 2363500.0x); adjudicada en 1 líneas | no probada |
| `cot-2-ingenieria-y-construccion-sa.csv` | INGENIERIA Y CONSTRUCCION SAN PEDRO SPA (77.527.158-2) | 3/13 | $20.235.250 | oferta 3 de 13 líneas (omite el resto); 3 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L3 9621250.0x, L13 992750.0x, L4 3.7x) | no probada |
| `cot-3-mbd-inversiones-spa.xlsx` | MBD INVERSIONES SPA (77.514.142-5) | 1/13 | $14.375.400 | oferta 1 de 13 líneas (omite el resto) | no probada |
| `cot-4-oferente-persona-natural-1.csv` | Oferente persona natural 1 (XX.XXX.XXX-X) | 13/13 | $26.178.971 | 9 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L5 0.0x, L3 0.0x, L2 0.0x); adjudicada en 8 líneas | no probada |
| `cot-5-syseir-spa.xlsx` | SYSEIR SPA (77.804.767-5) | 4/13 | $27.616.636 | oferta 4 de 13 líneas (omite el resto); 3 líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás (L5 11848739.0x, L6 6287480.0x, L12 4287140.0x) | no probada |
