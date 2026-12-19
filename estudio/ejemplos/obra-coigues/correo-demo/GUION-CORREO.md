# Guion · las 2 cotizaciones que llegan por correo (obra Conjunto Los Coigües)

Todo es ficticio: los oferentes, sus precios y los archivos de esta carpeta.

## Antes de la demo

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

## Qué ve la audiencia en la app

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
- Para empezar de nuevo: **Reiniciar demo** otra vez. Deja siempre lo mismo y conserva el id, así
  que el asunto y la dirección de arriba siguen sirviendo.
