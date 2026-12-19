# Obra de demo · Conjunto Los Coigües (climatización y envolvente térmica)

Una obra pensada para mostrar a todos los Brickies en una sola licitación: los documentos que se
suben y los que llegan por correo hacen hablar a **Uni, Compi, Billi y Archi**, **Dell** cambia de
ganador según el criterio y **Cady** encuentra lotes en Nueva Imperial donde la vivienda cabe con
un paquete térmico y otros donde no cabe, cada uno con su motivo.

**Todo es ficticio:** la obra, los cinco oferentes, sus RUT, los correos (dominio reservado
`.example`), los precios, las condiciones y el histórico. Los lotes de Cady son los que ya están
en `cad/data` (no se agregó nada).

En producción está cargada como **«Climatización y envolvente térmica · Conjunto Los Coigües»**
(id `climatizacion-y-envolvente-termica-conjunto-los-2518f1`):
<https://nextbrick-tawny.vercel.app/?obra=climatizacion-y-envolvente-termica-conjunto-los-2518f1>.
Queda **sin adjudicar** para poder adjudicarla en vivo durante la demo.

## La obra

Conjunto Habitacional Los Coigües, Nueva Imperial (región 09, La Araucanía): 8 edificios
«Pequeño Condominio 3 pisos» de Baumax, 24 departamentos. La licitación es el paquete de
climatización y envolvente térmica (8 partidas): calefactor a pellet, extractores, lana mineral
en cielo, EIFS en muros, ventanas termopanel, hermeticidad, termostatos y retiro de residuos.
El hilo de la historia: en la Araucanía la zona térmica es F, y eso es justamente lo que Cady
encuentra al final (la vivienda necesita un paquete térmico para caber en el lote).

## Archivos

| Archivo | Para qué |
|---|---|
| `catalogo.csv` | Las 7 partidas nuevas `NB-CLI-*` con un sinónimo cada una (el retiro de residuos, `NB-RES-RET-000`, ya está en el catálogo base). Se carga primero. |
| `historico-precios.csv` | 4 precios pagados por partida en la región 09 (en UF). Sin esto Billi no tiene con qué comparar. |
| `historico-proveedores.csv` | Contratos cerrados de 3 de los 5 oferentes (aumento de obra, atraso, PPC). Lo usa Archi y el ranking de Dell. |
| `itemizado.csv`, `presupuesto.csv`, `invitados.json` | Crear la licitación, su presupuesto (P.U. en UF) y los 5 invitados con RUT y correo. |
| `cot-a…`, `cot-b…`, `cot-e…` | Las 3 cotizaciones que se suben desde la web. |
| `cot-c…`, `cot-d…` | Las 2 que **llegan por correo** (adjuntos). `correo-c.json` y `correo-d.json` son los mismos correos en formato Postmark, para probar en local. |
| `caso.json` | Lo esperado por oferente (lo usa el cargador). |
| `respaldos/` | Los puntos de «Reiniciar demo» (`antes_correo`, `cero`). |
| `correo-demo/` | Los 2 adjuntos y el guion para mandarlos por correo en vivo. |

Se regeneran con `uv run python scripts/generar_obra_coigues.py` (determinista) y se cargan con
`scripts/cargar_obra_coigues.py` (ver abajo).

## Las cinco cotizaciones

| Archivo | Oferente (RUT ficticio) | Cómo llega | Qué tiene |
|---|---|---|---|
| `cot-a-climatermica-cautin.xlsx` | Climatérmica Cautín SpA (76.418.235-9) | web, Excel | La más barata ya ajustada. No cotiza el retiro de residuos y lo excluye; validez 10 días; anticipo 30 %. Historial con aumentos. |
| `cot-b-termica-llaima.csv` | Térmica Llaima Ltda. (77.562.104-4) | web, CSV (;) | Precios con IVA incluido y nombres distintos (sinónimos). La más cara de las serias, con el mejor historial. |
| `cot-c-aislaciones-nielol-uf.xlsx` | Aislaciones Ñielol SpA (76.935.417-4) | **correo**, Excel en UF | Precio intermedio, condiciones limpias, historial bueno con dos aumentos chicos. |
| `cot-d-ventanas-imperial.xlsx` | Ventanas y Climas del Imperial Ltda. (77.840.926-7) | **correo**, Excel | Ventanas termopanel a 1,9 veces lo pagado, hermeticidad en un global y una partida que el estudio no pide. Sin historia. |
| `cot-e-envolventes-tolten.pdf` | Envolventes Toltén SpA (76.207.358-7) | web, PDF | La más barata a primera vista, pero cubicó 1.850 m² de EIFS (el estudio pide 2.600). Sin historia. |

## Lo que dice cada Brickie

Resultado real (igual en local y en producción): 12 hallazgos.

**Uni (ordena y codifica, pasos 02–03)**
- Térmica Llaima: «la cotización trae IVA»: neto 282.395.785 × 1,19 = total 336.050.984, y la
  nota «Precios con IVA incluido». La lleva a neto antes de comparar. Además reconoce sus 8 líneas
  aunque vienen con otros nombres (sinónimos del catálogo).
- Aislaciones Ñielol: «viene en UF» (encabezado «P.U. (UF)», 6.137,74 UF netas): la pasa a pesos
  con la UF del día (≈ 255 millones).
- Ventanas y Climas del Imperial: partida dudosa «Capacitación a usuarios y manual de operación»
  (24 un): no está en el itemizado ni en el catálogo; la deja para que una persona la resuelva.

**Compi (cantidades y condiciones, paso 04)**
- Envolventes Toltén: **cantidad baja** en EIFS (`NB-CLI-EIF-050`): 1.850 m² contra 2.600 de los
  demás (−28,8 %). Por eso su precio ajustado sube y deja de ser la más barata.
- Climatérmica Cautín: **omisión** y **exclusión** del retiro de residuos (60 m³), **validez
  corta** (10 días, el mínimo es 15) y **anticipo alto** (30 %, el máximo es 20 %).
- Ventanas y Climas del Imperial: **global sin desglose** en hermeticidad (`NB-CLI-HER-001`):
  1 gl por $2.440.464 donde el estudio pide 24 un.

**Billi (precios contra lo pagado, paso 04)**
- Ventanas y Climas del Imperial: **precio fuera de rango** en ventana termopanel
  (`NB-CLI-VTP-001`): $445.972/m² contra una mediana pagada de $232.860/m² en la región (+91,5 %).

**Archi (recuerda al proveedor, paso 05)**
- Climatérmica Cautín: 2 de 3 contratos con aumento de obra (6 % y 4 %), 36 días de atraso en
  total, PPC 70 % (referencia 80 %).
- Aislaciones Ñielol: 2 de 2 contratos con aumento chico (4 % y 1 %), 14 días de atraso, PPC 80,5 %.
- Térmica Llaima no sale como hallazgo: 3 contratos sin aumentos ni atrasos, PPC 91 %. Toltén e
  Imperial salen «Sin historia contigo».

## Dell: el ganador cambia con el criterio

| Criterio | Gana | Puntaje | Por qué |
|---|---|---|---|
| `precio` (70 % precio) | **Climatérmica Cautín** | 89 (Ñielol 84) | La más barata ya ajustada ($241,8 M). Su historial y sus condiciones pesan poco con este criterio. |
| `equilibrado` (criterio del mandante) | **Aislaciones Ñielol** | 84 (Llaima 77, Cautín 76) | 5,5 % sobre la más barata pero historial bueno: equilibra precio y cumplimiento. |
| `cumplimiento` (50 % cumplimiento, 20 % plazo) | **Térmica Llaima** | 88 (Ñielol 85) | Es la más cara de las serias (+16,8 %), pero no tiene aumentos ni atrasos y su PPC es 91 %. |
| `integral` (suma condiciones y presupuesto) | **Aislaciones Ñielol** | 87 (Llaima 80, Toltén 75, Cautín 74) | Cautín cae al 4.º lugar por la validez corta, el anticipo alto y la exclusión. |

Dos detalles para contar: **Envolventes Toltén** es la más barata por lo ofertado ($237,5 M) pero
queda 3.ª por precio ajustado ($273,5 M) porque midió menos EIFS; e **Imperial** queda última
siempre (las ventanas lo encarecen y no tiene historia).

## Cady: ¿cabe en el lote?

Cady abre después de adjudicar, en la página «Lote» de la obra
(`?obra=climatizacion-y-envolvente-termica-conjunto-los-2518f1&etapa=lote`). Toma la región 09 de
la licitación y ordena los 9 lotes de Nueva Imperial con la vivienda que propone (Pequeño
Condominio 3 pisos, Baumax). Antes de adjudicar se puede ver lo mismo por la API:
`GET /api/cad/inicio?licitacion=climatizacion-y-envolvente-termica-conjunto-los-2518f1`.

Con el régimen general:
- **7 lotes «cabe con complementos: paquete térmico»** (`nueva-imperial-02`, `-03`, `-r02` a
  `-r06`): el lote está en zona térmica F y la vivienda está aprobada solo para A a D. El paquete
  térmico cuesta desde 386,66 UF (precio de ejemplo). Es lo mismo que está licitando la obra.
- **`nueva-imperial-01` no cabe por la densidad**: 3 viviendas × 2,8 habitantes en 1.187,5 m²
  dan 70,7 hab/ha, y la zona permite 40. Además le falta alcantarillado.
- **`nueva-imperial-r01` no cabe por la distancia a los vecinos**: queda a 3,997 m del vecino
  lateral y se exigen 4 m (le falta menos de 1 cm).

Para lucirse: con el art. 6.2.9 los 9 lotes «caben sujeto a confirmación»; y si en Cady se
cambia la vivienda al **Edificio 5 pisos** (20 departamentos), cabe en `nueva-imperial-03` y
`-r06` y no cabe en los otros 7 (por altura, densidad, rasantes o distancia a los vecinos).

## Paso a paso de la demo

1. Abrir la obra desde «Tus obras» (o el enlace de arriba). Ya tiene las 5 cotizaciones.
2. Revisión: recorrer los pendientes. Uni (IVA, UF, partida dudosa), Compi (EIFS de Toltén,
   residuos y condiciones de Cautín, global de Imperial), Billi (ventanas de Imperial) y Archi
   (historial de Cautín y Ñielol). En la ficha de las cotizaciones de Ñielol e Imperial se ve que
   llegaron por correo.
3. Recomendación: en Dell cambiar el criterio y mostrar que el ganador pasa de Cautín (precio) a
   Ñielol (equilibrado e integral) y a Llaima (cumplimiento).
4. Adjudicar (por ejemplo a Ñielol con el criterio equilibrado).
5. Lote: Cady muestra los 7 lotes que caben con paquete térmico y los 2 que no, con su motivo.
   Cambiar a «Edificio 5 pisos» para ver cómo cambia el resultado.

## Reiniciar la demo

Botón **Reiniciar demo** (`POST /api/estudio/licitaciones/<id>/reiniciar-demo`, conserva el id):

- `antes_correo` (por omisión): solo las 3 cotizaciones subidas a mano (Cautín, Llaima, Toltén),
  sin decisiones, adjudicación ni corridas del agente. Así se puede mostrar en vivo cómo llegan
  por correo las de Ñielol e Imperial: guion y adjuntos en [`correo-demo/`](correo-demo/GUION-CORREO.md).
- `cero`: recién creada (itemizado, presupuesto e invitados), sin cotizaciones.

Los estados salen de `respaldos/` (`cero.json`, `antes_correo.json` y el manifiesto `demo.json`),
que se regeneran con `uv run python scripts/generar_respaldos_coigues.py` (determinista; un test
avisa si quedaron desactualizados respecto de los archivos de la obra).

## Cargarla

```bash
# local, backend en memoria
INGESTA_SECRETO=algo-local uv run uvicorn api.index:app --port 18840
INGESTA_SECRETO=algo-local uv run python scripts/cargar_obra_coigues.py http://127.0.0.1:18840

# producción: las dos cotizaciones de correo se mandan de verdad a CloudMailin por SMTP
uv run python scripts/cargar_obra_coigues.py https://nextbrick-tawny.vercel.app --correo smtp
```

El cargador sube el catálogo y el histórico en modo «sumar» (no toca lo que ya hay: códigos
`NB-CLI-*`, región 09 y RUT nuevos, así que Mirador, Alto Maule y el kit no cambian), crea la
licitación con criterio `equilibrado`, sube presupuesto e invitados, sube las 3 cotizaciones web
(una cada 21 s por el límite de 3 por minuto) y manda las 2 de correo con `[NB:<id>]` en el
asunto. Gasta pocas llamadas al modelo (en producción fueron 3).
