# Pruebas de flujo del front (`web/`)

Recorren la app como una persona: cargan `web/index.html` en [jsdom](https://github.com/jsdom/jsdom), importan
`web/js/app.js` desde el disco, hacen clic, escriben y eligen archivos, y comparan lo que se ve con lo que dice la API
(o `web/mock/` en modo ejemplo). No hay navegador real.

## Cómo correrlas

Hace falta Node 22.22+, 24.15+ o 26+ (lo que pide jsdom).

```bash
npm --prefix tests/web ci

# modo ejemplo: sin backend, con web/mock/ (~1 min)
node tests/web/correr.mjs --mock

# contra un backend local (~5 min): primero  uv run uvicorn api.index:app --port 8000
node tests/web/correr.mjs --api http://127.0.0.1:8000

# solo algunos recorridos
node tests/web/correr.mjs --mock cady autocad
```

También `npm --prefix tests/web run mock` y `… run api` (este último apunta a `http://127.0.0.1:8000`). En lugar de
`--api URL` sirve la variable `NEXTBRICK_API=URL`; sin ninguna de las dos, corre en modo ejemplo. Al final se ve una
tabla con los checks ok y los fallos de cada recorrido; sale con código 1 si algo falló.

**Contra la API, las pruebas escriben**: deciden, suben cotizaciones, crean y borran licitaciones, cargan histórico y
reinician las demos (al empezar y al terminar cada recorrido, así que las demos quedan como recién reiniciadas). Por eso
solo aceptan un backend local (`127.0.0.1`, `localhost`); `--forzar` salta ese resguardo.

**Límites por minuto de la API.** El backend acepta, por IP y por minuto, 3 subidas de cotización, 5 creaciones o
copias de licitación, 10 borradores de consulta, 10 marcas de enviada o respuesta, 5 cargas de histórico, 3 corridas
nuevas del agente, 10 invitaciones o recordatorios, 10 rondas, 5 presupuestos, 5 restauraciones de una copia, 10
cambios al catálogo, 20 correos que llegan y 3 asignaciones de la bandeja. El entorno
lleva la cuenta (en un archivo de `os.tmpdir()`, compartido entre recorridos y corridas seguidas) y espera antes de
pedir de más. Cuando espera lo avisa: `(espero 48 s: la API acepta 3 por minuto en «subidas»)`. Las respuestas
simuladas no gastan cupo. Por eso, contra la API los recorridos van uno tras otro; en modo ejemplo van de a cuatro en
paralelo.

**AutoCAD.** El recorrido `autocad` (en los dos modos) enciende el puente real (`cad/autocad/puente.py`) en
`127.0.0.1:8765` con una carpeta temporal, y lo apaga al terminar. Necesita un Python con ezdxf y shapely: con
`uv sync` en la raíz basta (usa `.venv/bin/python`); si no, `NEXTBRICK_PYTHON=/ruta/al/python` (o `cad/.venv`, o
`python3`).
El puerto 8765 tiene que estar libre (apaga tu puente antes): `correr.mjs` lo revisa antes de empezar. Corre solo, al
final.

Para depurar:

- `node tests/web/lib/uno.mjs <recorrido> --mock` (o `--api URL`) corre uno en este proceso.
- `VER_PILA=1`: la pila del error si un recorrido se corta.
- `VER='regex'`: lista también los checks que pasaron y calzan.
- `VER_AVISOS=1`: muestra los `console.warn` de la app (se ocultan).

## Qué recorren

Un archivo por recorrido en `recorridos/`. Lo común está en `lib/entorno.mjs`: el arranque de jsdom y sus globals,
`localStorage` compartido entre páginas, `hasta` (espera una condición; no cuenta el tiempo de espera por límites),
`check`, el interceptor de `fetch` (sirve `web/` desde el disco, anota cada pedido y su `X-Autor`, guarda las respuestas
reales y deja simular fallas o demoras por ruta), reiniciar el backend, y decidir todos los hallazgos que trae la API.
`lib/cady.mjs` y `lib/registro.mjs` son lo compartido por Cady/AutoCAD y por el registro de Archi.

| Recorrido | Qué cubre |
|---|---|
| `llegada` | La API cae al cargar (red, 404, Reintentar; solo contra la API), la entrada de la cuadrilla, el primer hallazgo con referencia pública, el borrador de consulta, el muelle, decidir todos los hallazgos (los 9 de la demo y los que el motor suma después), Dell con cada criterio contra el ranking de la API, el selector de oferente con teclado, adjudicar y «Repetir la llegada» (también a media carga). |
| `subir` | Sumar una cotización con Uni: campos, validaciones, soltar el archivo; contra la API, 422 real, red caída, la subida de `estudio/ejemplos/cotizacion-ejemplo.csv`, sus hallazgos nuevos, el reemplazo, errores simulados (429, 413, 504), avisos de lectura escapados y Dell con la oferta nueva. |
| `crear` | Crear y copiar una licitación desde la cabecera: validaciones, errores reales y simulados, la licitación vacía, sumarle una cotización, borrarla en dos pasos; copiar a otra región. En modo ejemplo, que no se ofrece. |
| `novedades` | «Desde tu última visita»: lo que hace otro directo a la API se cuenta al volver; lo propio no; si falla, la llegada sigue. Cabecera: rótulos, logo y dos filas bajo 1100 px. |
| `auditoria` | «¿Quién decide?», el nombre en `X-Autor`, el registro de Archi en palabras, lo aprendido por Uni y olvidarlo, y el registro tras reiniciar. |
| `respuesta` | La respuesta del oferente: «Ya la envié», recargar, «Llegó la respuesta» con cifras que cierran o no el hallazgo, 409 reales, el ranking que se mueve y «Repetir la llegada». |
| `cierre` | El cierre del contrato (Archi, paso 11): validaciones, 400 real y simulado, el ejemplo, guardarlo, corregirlo, el PPC (validado, en blanco o «72,5 %»), el registro, borrarlo con «Repetir» y 409 si deja de estar adjudicada. |
| `historico` | Cargar lo pagado (Billi) y los proveedores (Archi): sumar o reemplazar, el resultado en palabras, filas dudosas, los hallazgos que se releen, el origen junto a la evidencia, volver a la demo en dos pasos, errores. Contra la API corre sobre Eléctricas. |
| `cady` | Cady desde lo adjudicado: `/api/cad/inicio`, licitación y criterio en `/verificar`, `/svg` y `/dxf`, el informe de cada lote, el selector de lote, régimen y vista 3D, respuestas viejas descartadas, errores legibles, `/inicio` caído. Contra la API, además Eléctricas (sin lotes en su región) y una licitación recién creada. |
| `invitados` | A quién se le pidió cotización y el plazo (Uni): la línea en Dell y el panel de Uni, la escena según `GET …/invitados`; recordarle (borrador real y Copiar; 429, red y 409 simulados), «Dijo que no va», invitar a otro (validaciones, repetido, 429), quitar en dos pasos (también a uno que cotizó); cambiar la fecha (validada, 422), cerrar y reabrir la recepción, 409 al subir con la recepción cerrada en otra ventana, la lista que no llega y Reintentar. En modo ejemplo, en memoria. |
| `versiones` | Las versiones de una cotización: subir la v2 de Instala Sur (`datos/versiones-instala-sur-v2.xlsx`), qué cambió en palabras (Billi) con un 500 y Reintentar, volver a la primera en dos pasos y de nuevo a la segunda desde Dell («v1 de 2»), 409 real si la adjudican en otra ventana, ya adjudicada no se ofrece volver; las frases del diff. |
| `ronda` | La ronda de mejor oferta desde Dell: propone a los tres primeros del criterio a la vista, quitarlos, la fecha con el selector propio (clic y teclado), 400, 429 y red; la apertura real, el borrador y Copiar, la ronda abierta en Dell, la v2 que «cuenta para la ronda» y quién respondió, cerrarla (500 y 409 real), una ronda sin respuestas; si fallan o está adjudicada, no se ofrece. |
| `moneda` | Corregir moneda o IVA a mano (Uni, sobre Eléctricas): «¿La leí mal?» junto a la evidencia, el selector de moneda e IVA, sin cambios, 422, pasar a neto (se manda solo lo que cambió y el hallazgo se va), Cancelar, IVA incluido; las funciones puras. En modo ejemplo solo lo puro (el mock no trae `iva_o_moneda`). |
| `integral` | Dell con el cuarto criterio, «Integral»: al final del control y Equilibrado por defecto, ranking y pesos contra la API, qué pondera de más (condiciones y presupuesto) y por qué el primero; cuadro e informe con `criterio=integral`, adjudicar con el criterio guardado y Cady con `/inicio?preset=integral`. |
| `elegir` | «Es otra» en la línea dudosa: la partida del itemizado con el selector propio y búsqueda sin tildes, «no encuentro», itemizado caído y Reintentar, 422, lo aprendido (API, registro, «Lo que aprendí»), «Ninguna: déjala fuera»; el RUT del oferente al subir (validaciones, 400 simulado, guardado por la API) y el 409 real si otra ventana adjudica. |
| `condiciones` | Lo que pide cada uno además del precio (Compi): la escena con una línea por condición (lo normal, quién se sale, quién no lo dice) y lo de cada uno con su celda; las tres entradas (panel, cada hallazgo de condiciones, Dell) y la nota de cada fila de Dell; errores con Reintentar; HTML escapado; contra la API, que `mock/condiciones.json` calce. |
| `bitacora` | «Lo que hice solo» (Dell): la corrida del agente en palabras, desde el resultado de una subida, desde la novedad de una revisión que gatilló otro y desde el panel de Dell; revisiones anteriores y volver a la última; errores de agente y auditoría con Reintentar; lo puro (sin corrida, cargando, escapado). En modo ejemplo, `mock/agente.json`. |
| `bandeja` | Lo que llega por correo (Uni): la bandeja vacía, cada estado en palabras y en orden, asignar en la misma línea (validaciones, 400 y error simulados, 409 y procesado reales o simulados, que releen hallazgos, cabecera y muelle), el aviso en la escena vacía de Uni, el registro y «Repetir la llegada». La bandeja es simulada; con `INGESTA_SECRETO` los correos llegan de verdad por el webhook. |
| `presupuesto` | El presupuesto del estudio (Billi): el ficticio de la demo, cargarlo (validaciones, 422 real, red y 429), el resultado en palabras con las filas no usadas, el hallazgo de precio y Dell contra el presupuesto, reemplazarlo y quitarlo en dos pasos; lo puro. En modo ejemplo no se ofrece. |
| `respaldo` | La copia de la licitación (Archi): descargarla, recuperarla tras perderla (validaciones del archivo, copia de otra licitación, de una creada que ya no está, 400 real, red), la recuperación real sobre la demo y la decisión que vuelve; lo puro. En modo ejemplo no se ofrece. |
| `catalogo` | Las partidas que conoce Uni: el catálogo por familia con búsqueda, GET caído y Reintentar; agregar (validaciones, 429, red, 422), corregir una agregada y una base, quitar en dos pasos (409 por uso); el enlace de Cady a `/api/cad/match` tras adjudicar. Deja el catálogo como estaba. |
| `sinonimos` | Enseñarle un sinónimo a Uni con el selector propio de partidas: validación, 422, red, lo que manda y lo que aprendió la API, un texto que ya reconocía llevado a otra partida, «Enseñarle otro» y «Lo que aprendí». Borra lo que enseñó. |
| `telefono` | La zona de archivo con mouse y con el dedo, y reglas de `app.css`: la columna que no se ensancha, el bloque de 760 px, objetivos de 44 px con el dedo y nada sticky salvo `.lado`. Igual en los dos modos. |
| `tipos` | Los tipos de hallazgo que sumó el backend (exclusion, validez_corta, anticipo_alto, plazo_mayor, iva_o_moneda) en su escena: frase propia, integrante, evidencia, celda de origen, la consulta; frases sin API (IVA, UF, validez, la línea dudosa del itemizado, cambio de id, el reinicio que borró un cierre). Contra la API, sobre Eléctricas: el muelle, la respuesta con el criterio de Dell y con cambio de id, decidir todo, el registro y «Repetir» que borra un cierre. |
| `avance` | El avance automático no se pierde y nada decorativo detiene la app: con un doble del 3D (`lib/avance-mono3d-falso.mjs`, cargado con un gancho de Node) que lanza al montar, reaccionar, mover…, la llegada y las decisiones siguen. Contra la API, además: la corrida del agente que llega mientras se guarda la decisión, novedades raras o que no responden, la salida de emergencia (`salida.js`) si la decisión o la llegada no responden, y una respuesta rara al subir. Tarda ~2 min contra la API (espera los topes de 12 y 15 s). |
| `autocad` | «Abrir en AutoCAD» contra el puente real y un AutoCAD falso (NBRUN, NBESCUCHA, un dibujo que falla): sin puente no hay botón, el estado de cada pedido, el tope de dos minutos, y dejar de seguir el pedido al cambiar de lote, de régimen o de escena. |

## Qué no cubren

- Las preguntas del agente en cada hallazgo y el párrafo de Dell con su corrida (`bitacora` cubre la escena «Lo que hice
  solo»). Ojo: las corridas del agente sobreviven a `POST …/reiniciar` y la API no las borra, así que tras `subir` o
  `bitacora` la demo «reiniciada» sí tiene una corrida (de una cotización que ya no está).
- La pantalla de moneda e IVA en modo ejemplo (`web/mock/hallazgos.json` no trae `iva_o_moneda`): ahí `moneda` solo
  prueba lo puro.
- Las descargas `cuadro.xlsx` e `informe.pdf`, y el `GET /autocad/abrir` del puente (el front no lo usa).
- Los modos «un clic» y «teclas» del puente, que escriben en un AutoCAD de verdad.
- Lo visual: los personajes 3D de verdad (`monos3d.js`; jsdom no tiene WebGL: `avance` usa un doble), el diseño y los colores más allá de unos pocos
  checks del CSS, el scroll y el foco tal como los ve un navegador. Tampoco `web/dev/mono.html`.
- La API en producción: solo un backend local.

## Lo que queda en el backend

Al terminar cada recorrido las demos quedan reiniciadas y sin licitaciones creadas, y `catalogo` y `sinonimos` borran
lo que agregaron. Lo que no se puede deshacer por la API, y se acumula entre corridas:

- La auditoría (es a propósito: el reinicio no la borra) y las corridas del agente (ver arriba).
- Los correos que llegan de verdad a la bandeja (`bandeja` con `INGESTA_SECRETO`): `reiniciar` no los borra y uno queda
  en error esperando que lo asignen, así que la escena de Uni de los demás recorridos podría mostrar «Llegó por correo…».
  Sin `INGESTA_SECRETO` la bandeja es simulada y no queda nada; para la suite completa, mejor sin él.
- La partida base que `catalogo` renombra y devuelve a su nombre conserva quién y cuándo la corrigió.
