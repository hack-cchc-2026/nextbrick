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
| `cierre` | El cierre del contrato (Archi, paso 11): validaciones, 400 real y simulado, el ejemplo, guardarlo, corregirlo, el registro, borrarlo con «Repetir» y 409 si deja de estar adjudicada. |
| `historico` | Cargar lo pagado (Billi) y los proveedores (Archi): sumar o reemplazar, el resultado en palabras, filas dudosas, los hallazgos que se releen, el origen junto a la evidencia, volver a la demo en dos pasos, errores. Contra la API corre sobre Eléctricas. |
| `cady` | Cady desde lo adjudicado: `/api/cad/inicio`, licitación y criterio en `/verificar`, `/svg` y `/dxf`, el informe de cada lote, el selector de lote, régimen y vista 3D, respuestas viejas descartadas, errores legibles, `/inicio` caído. Contra la API, además Eléctricas (sin lotes en su región) y una licitación recién creada. |
| `autocad` | «Abrir en AutoCAD» contra el puente real y un AutoCAD falso (NBRUN, NBESCUCHA, un dibujo que falla): sin puente no hay botón, el estado de cada pedido, el tope de dos minutos, y dejar de seguir el pedido al cambiar de lote, de régimen o de escena. |

## Qué no cubren

- Lo que llegó al front con #109, #110 y #113 y todavía no tiene recorrido: la bandeja del correo (Uni), a quién se le pidió
  cotización y el plazo (invitados), las versiones de una cotización más allá de la línea «Esta es la segunda versión»
  (ver qué cambió, volver a una anterior), la ronda de mejor oferta, corregir moneda o IVA a mano, y lo de #113: el
  presupuesto del estudio (Billi) y guardar o recuperar una copia de la licitación (Archi).
- La corrida del agente (`GET …/agente`): las preguntas del agente en cada hallazgo y lo que hizo cada integrante.
  Contra la demo recién reiniciada no hay corrida, así que la app queda con lo fijo.
- Las descargas `cuadro.xlsx` e `informe.pdf`, y el `GET /autocad/abrir` del puente (el front no lo usa).
- Los modos «un clic» y «teclas» del puente, que escriben en un AutoCAD de verdad.
- Lo visual: los personajes 3D (`monos3d.js`; jsdom no tiene WebGL), el diseño y los colores más allá de unos pocos
  checks del CSS, el scroll y el foco tal como los ve un navegador. Tampoco `web/dev/mono.html`.
- La API en producción: solo un backend local.
