# Guion · la licitación y las 2 cotizaciones que llegan por correo (obra Conjunto Los Coigües)

Todo es ficticio: los oferentes, sus precios y los archivos de esta carpeta.

Hay dos formas de hacer la demo:

- **Completa (paso 0 + correos):** la app parte SIN la licitación, se crea mandando el itemizado
  por correo y después llegan las cotizaciones.
- **Corta (solo correos):** la licitación ya está con 3 cotizaciones y llegan las otras 2. Para
  esta, saltar al apartado «Antes de la demo».

## Paso 0 · crear la licitación por correo (demo completa)

1. Dejar la app sin la licitación: **Reiniciar demo** con el punto `sin_licitacion`, o por la API:

   ```bash
   curl -s -X POST "https://nextbrick-tawny.vercel.app/api/estudio/licitaciones/climatizacion-y-envolvente-termica-conjunto-los-2518f1/reiniciar-demo" \
     -H 'Content-Type: application/json' -d '{"punto": "sin_licitacion"}'
   ```

   La obra desaparece de «Tus obras» (con sus cotizaciones, decisiones, adjudicación e
   invitados). El mismo comando sirve para volver a `antes_correo` o `cero` en cualquier momento,
   aunque la licitación no exista.

2. En vivo, mandar un correo:

   | | Correo 0 |
   |---|---|
   | Para | `bea451aa98e9d8257ebc@cloudmailin.net` |
   | Asunto | `[NB:nueva] Licitación Climatización y envolvente térmica · Conjunto Los Coigües` |
   | Adjunto | `itemizado-coigues.xlsx` (de esta carpeta; no cambiarle el nombre) |
   | Texto | libre |

3. La licitación aparece en «Tus obras» como **llegada por correo**, con el **mismo id**
   (`climatizacion-y-envolvente-termica-conjunto-los-2518f1`), nombre, obra, región, presupuesto
   y los 5 invitados de siempre, sin cotizaciones. La app reconoce el itemizado de la demo (nombre
   del archivo y sus 8 códigos) y restaura el punto `cero` en vez de armar otra licitación; por
   eso los asuntos `[NB:<id>]` de abajo siguen sirviendo. Si la licitación ya existía, el correo
   no la toca.
4. Después mandar los dos correos de cotización (abajo). Con la licitación recién creada llegan
   esas 2 cotizaciones solamente (las 3 «subidas a mano» son del punto `antes_correo`).

Si algo sale mal: si el itemizado se manda con otro nombre de archivo se crea una licitación
**distinta** (otro id) y las cotizaciones con `[NB:<id>]` no le llegan. Volver a
`sin_licitacion` y mandarlo con `itemizado-coigues.xlsx`. Una cotización mandada antes de crear
la licitación queda «sin licitación» en la bandeja: se asigna a mano o se vuelve a mandar.

## Camino B · todo en un correo

Lo que haría una empresa que porta su historia: un solo correo con todo adjunto.

1. **Reiniciar demo** con el punto `sin_licitacion` (comando del paso 0).
2. Mandar UN correo a `bea451aa98e9d8257ebc@cloudmailin.net`, asunto
   `[NB:nueva] Licitación Climatización y envolvente térmica · Conjunto Los Coigües`, con estos 6
   adjuntos de esta carpeta: `itemizado-coigues.xlsx`, `cot-a-climatermica-cautin.xlsx`,
   `cot-b-termica-llaima.csv`, `cot-c-aislaciones-nielol-uf.xlsx`,
   `cot-d-ventanas-imperial.xlsx` y `cot-e-envolventes-tolten.pdf`.
3. Queda la licitación (mismo id) con las **5 cotizaciones**, todas «llegaron por correo». El
   itemizado crea la licitación y cada cotización se separa por oferente con la razón social del
   archivo (el PDF de Toltén, por el nombre del archivo). En la bandeja cada adjunto dice en qué
   quedó: «Licitación creada», «Cotización de X» o «No reconocido». Reenviar el mismo correo no
   duplica nada.

## Antes de la demo (corta)

1. En la obra «Climatización y envolvente térmica · Conjunto Los Coigües» apretar **Reiniciar
   demo** (punto `antes_correo`), o por la API:

   ```bash
   curl -s -X POST "https://nextbrick-tawny.vercel.app/api/estudio/licitaciones/climatizacion-y-envolvente-termica-conjunto-los-2518f1/reiniciar-demo" \
     -H 'Content-Type: application/json' -d '{"punto": "antes_correo"}'
   ```

2. Comprobar que quedan **3 cotizaciones** (Climatérmica Cautín, Térmica Llaima y Envolventes
   Toltén), 7 pendientes en la revisión, sin adjudicar. En Dell, con el criterio
   `equilibrado`, gana **Térmica Llaima** (77).
3. Tener a mano los dos adjuntos de esta carpeta (en el teléfono o en el computador):
   `cot-c-aislaciones-nielol-uf.xlsx` y `cot-d-ventanas-imperial.xlsx`.

## En vivo: dos correos, uno por oferente

Mandar **dos correos separados**, desde cualquier casilla (Gmail, Outlook, el teléfono). Un correo
con los dos adjuntos se lee como UNA sola cotización partida de un oferente, así que no se juntan.

| | Correo 1 | Correo 2 |
|---|---|---|
| Para | `bea451aa98e9d8257ebc@cloudmailin.net` | `bea451aa98e9d8257ebc@cloudmailin.net` |
| Asunto | `[NB:climatizacion-y-envolvente-termica-conjunto-los-2518f1] Cotización Aislaciones Ñielol` | `[NB:climatizacion-y-envolvente-termica-conjunto-los-2518f1] Cotización Ventanas del Imperial` |
| Adjunto | `cot-c-aislaciones-nielol-uf.xlsx` | `cot-d-ventanas-imperial.xlsx` |
| Texto | libre, p. ej. «Adjuntamos nuestra cotización.» | libre |

Si escribir el código en el asunto es incómodo (por ejemplo desde el teléfono), sirve igual
mandarlo **a la dirección con el id** y con cualquier asunto:
`bea451aa98e9d8257ebc+climatizacion-y-envolvente-termica-conjunto-los-2518f1@cloudmailin.net`.

El oferente sale del adjunto (cada Excel trae su razón social), así que da lo mismo desde qué
casilla se mande. Lo único que no puede faltar es el código (en el asunto o en la dirección).

**Cuánto tarda:** CloudMailin reenvía el correo a la app y la app lo lee y corre el agente. En
local el procesamiento toma alrededor de un segundo; en producción hay que sumar la entrega del
correo y la llamada al modelo del agente. SUPUESTO sin medir: entre 10 y 60 segundos por correo.
Medirlo en el ensayo. Si no aparece, recargar la página de la obra.

## Qué ve la audiencia en la app (demo corta, desde `antes_correo`)

- En «Tus obras» y en la obra: **5 cotizaciones**. Las de Aislaciones Ñielol y Ventanas y Climas
  del Imperial dicen que **llegaron por correo** (origen `correo`).
- Novedades: «Llegó la cotización de …» por cada correo.
- Revisión: 12 pendientes en total. Los 5 nuevos:
  - **Uni**: Ñielol «viene en UF» (6.137,74 UF netas, la pasa a pesos con la UF del día) e
    Imperial trae una partida dudosa: «Capacitación a usuarios y manual de operación», que el
    estudio no pide.
  - **Compi**: Imperial cotizó la hermeticidad como un **global sin desglose** (1 gl donde se
    piden 24 un).
  - **Billi**: las ventanas termopanel de Imperial están **fuera de rango** (+91,5 % sobre lo
    pagado en la región).
  - **Archi**: Ñielol tiene 2 contratos con aumentos chicos (4 % y 1 %) y 14 días de atraso.
- **Dell cambia de ganador**: con `equilibrado` pasa de Térmica Llaima a **Aislaciones Ñielol**
  (84). Con `precio` gana Climatérmica Cautín (89), con `cumplimiento` Térmica Llaima (88) y con
  `integral` Aislaciones Ñielol (87). Imperial queda último siempre.

## Si algo sale mal

- **Llega pero queda «sin licitación»**: el asunto no trae `[NB:<id>]` bien escrito ni se usó la
  dirección con `+<id>`. Se puede asignar a mano desde la bandeja de correo o volver a mandarlo.
- **Llega pero queda «cerrada»**: la licitación se cerró o se adjudicó. Reiniciar la demo y
  volver a mandar.
- **Se mandó dos veces**: cada correo nuevo se procesa (trae otro message_id) y reemplaza la
  cotización de ese oferente por una versión nueva. No rompe la demo.
- Para la demo completa: **Reiniciar demo** con `sin_licitacion` y repetir desde el paso 0.
- Para empezar de nuevo: **Reiniciar demo** otra vez. Deja siempre lo mismo y conserva el id, así
  que el asunto y la dirección de arriba siguen sirviendo.
