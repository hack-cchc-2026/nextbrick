# Prueba de humo del front (`web/`)

Una sola prueba, corta, del camino principal de la app: carga `web/index.html` en [jsdom](https://github.com/jsdom/jsdom),
importa `web/js/inicio.js` desde el disco y recorre, en modo ejemplo (`?mock=1`, con `web/mock/`):

1. **Tus obras**: está la obra del mock, la entrada a los correos y nada de la vista antigua (ni `#escena`, ni el muelle,
   ni enlaces `?licitacion=`).
2. **La ficha** (`?obra=`): el título y el enlace a revisar un pendiente y a la recomendación.
3. **Un pendiente** (`&p=`): confirma con el botón y el mock lo guarda.
4. **Moneda o IVA**: a los hallazgos del mock se suma uno `iva_o_moneda`; abre «Corregir la moneda o el IVA», sin cambios
   avisa, elige otro IVA con el selector propio, en modo ejemplo avisa que hace falta la versión conectada (y no pide
   nada) y «Cancelar» devuelve las decisiones.
5. **La recomendación** (`&etapa=recomendacion`): el ranking del mock y «a quién adjudicar» con el selector propio.
6. **Armando** (`&guia=1`): arranca el recorrido de los seis Brickies, avanza con → y AvPág, guarda el paso para
   seguir en la ficha y no escribe nada en la API.
7. **Limpiar demo**: en Tus obras aparece el botón, el diálogo lista la obra que se reiniciará y «Confirmar» la deja
   como al inicio (el pendiente decidido vuelve a pendiente).

En cada página revisa que no haya controles nativos (`<select>`, `<dialog>`, checkbox, radio, fecha) y, al final, que la
app no haya escrito errores en la consola.

jsdom no ejecuta `<script type="module">` ni navega: cada página se abre con un documento nuevo en su URL y se vuelve a
importar `inicio.js`. `api.js` se carga una vez, así que lo que el mock guarda en memoria sigue de una página a otra.

## Cómo correrla

Hace falta Node 22.22+, 24.15+ o 26+ (lo que pide jsdom).

```bash
npm --prefix tests/web ci
node tests/web/correr.mjs          # o: npm --prefix tests/web run humo
```

Tarda un par de segundos y sale con código 1 si algo falló. `VER=1` lista también los checks que pasaron;
`VER_PILA=1` muestra la pila si la prueba se corta.

## Qué no cubre

- **El backend.** Todo es modo ejemplo: decidir se guarda en memoria y lo que escribe (corregir la moneda, sumar una
  cotización, crear o copiar, asignar un correo, adjudicar) no llega a ninguna API. Eso se prueba a mano contra un
  backend local.
- **El navegador real**: layout, foco visible, el 3D de los monos, el teléfono. Se miran con capturas.
- **Crear, correos, el lote de Cady y la guía de Armando**: no están en el recorrido.
