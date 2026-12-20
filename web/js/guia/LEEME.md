# Cada Brickie se presenta (el guion del tutorial)

En el tutorial (botón «Tutorial» o `?guia=1`), cada Brickie se presenta a sí mismo en su pantalla, en primera
persona. El mecanismo vive en `web/js/armando.js`; el guion de cada uno, en **su** archivo de esta carpeta:
`uni.js`, `compi.js`, `billi.js`, `archi.js`, `dell.js`, `cady.js`. No hace falta tocar `armando.js` para cambiar
lo que dice un Brickie.

Orden del recorrido: Uni → Compi → Billi → Archi → Dell → Cady, **un globo cada uno** (la flecha pasa al siguiente
Brickie), y al final un globo de cierre de Armando: 7 pasos. Sin saludo inicial: parte directo en Uni.

Mientras habla un Brickie, el personaje grande junto al globo es él en 3D (camina hasta lo que explica, lo mira y hace
su gesto) y la cabecera del globo dice su nombre, con su color, y su oficio. Eso lo pone la base: el guion solo dice
qué decir y qué iluminar.

## Dónde habla cada uno (`ctx.pag`)

| Brickie | Página | `ctx.h` |
|---|---|---|
| Uni, Compi, Billi, Archi | `'pendiente'`: un pendiente suyo, el más ilustrativo de la obra (si la persona pasó a otro suyo, el de pantalla) | ese hallazgo |
| Uni, Compi, Billi, Archi sin hallazgos en la obra | `'ficha'`: la ficha de la obra (su tarjeta `#ap-<id>`) | `null` |
| Dell | `'recomendacion'` | `null` |
| Cady | `'lote'` | `null` |

## El contrato

Cada módulo exporta por omisión `{ id, pasos(ctx) }`.

`pasos(ctx)` devuelve un arreglo de **un solo** paso, en todas sus variantes (si devuelve más, se usa el primero; si
falla o devuelve nada, el Brickie se presenta con lo básico: «Hola, soy X.» y su oficio). El paso:

- `titulo`: string o función que devuelve string. Su oficio en primera persona, corto (máx. ~40 caracteres):
  «Ordeno y codifico.», «Comparo cantidades.», «Comparo precios.», «Recuerdo a cada proveedor.», «Pondero y recomiendo.»,
  «Dibujo y verifico.».
- `texto`: string o función que devuelve string. Máx. ~300 caracteres, en este orden: «Hola, soy X.»; una frase de
  qué hago y de dónde lo saco; el caso real que se ve, con sus cifras (lo más valioso: «Aquí, Multifer cobra…»); y una
  frase corta de que decide la persona. Sin caso (desde la ficha), lo que dice su tarjeta.
- `buscar` (opcional): función que devuelve los elementos a iluminar (un arreglo, un NodeList o un elemento; los
  `null` y los que no se ven se ignoran). Si falta, se ilumina lo de siempre de ese Brickie en esa página
  (`util.sector(id, pag)`). Para no iluminar nada: `buscar: () => []`.
- `accion` / `deshacer` (opcionales, avanzado): lo que se aprieta al llegar al paso y cómo dejarlo como estaba al irse
  (ver `criterio` en `armando.js`). Nunca decidir, descartar, adjudicar, enviar ni escribir en la API.

Reglas:

- **El plan se arma al apretar «Tutorial»** y queda fijo en sessionStorage. `pasos(ctx)` se vuelve a llamar con el
  mismo `ctx` cada vez que se muestra o se repinta el globo, así que debe depender solo de `ctx`, no de la pantalla. Lo que lee la pantalla
  (`util.$`, `util.ranking()`, `util.rv`, `util.prueba`, `util.fuenteDe`…) va **dentro** de las funciones `titulo`,
  `texto` y `buscar`: al armar el plan la página puede ser otra.
- `pasos` es barato y sin efectos (se llama a menudo): nada de `fetch`, timers ni cambios en la página.
- Español de Chile, tuteo, primera persona, frases cortas, sin jerga. Nada que no se vea en pantalla y nada falso para
  la obra que se ve (en Lota no hay «precios que ya pagaste» ni «aumentos de obra»). Nunca la palabra «cuadrilla».

## `ctx`

| Campo | Qué es |
|---|---|
| `id` | el id del Brickie (`'uni'`…) |
| `yo` | su ficha de `personajes.js` (`nombre`, `rol`, `color`, `mira`, `fuente`, `avisa`…) |
| `pag` | `'pendiente'`, `'ficha'`, `'recomendacion'` o `'lote'` |
| `h` | el hallazgo que se muestra (en `'pendiente'`), compacto: `id, paso, tipo, codigo, oferente, oferente_corto, partida_nombre, valor, referencia, unidad, fuente, fuentes, estado, texto_original, confianza, pu_ofertado, pu_mediana_oferentes, pu_historico_mediana, moneda_iva, motivo, diferencia_clp, readjudicadas, resumen_readjudicaciones, delta_pct`, `contratos_referencia` (solo cuántos son, un número), más `comparacion[{oferente, omitio, cantidad?}]` (`cantidad`: lo cotizado por ese oferente, si la API la trae), `adjudicaciones[{readjudicada}]`, `contratos[{aumento_pct, atraso_dias}]`; si no, `null`. Si la persona llega directo a otro pendiente del mismo Brickie, `h` es ese otro (la base lo trae antes de mostrar el globo) |
| `obra` | `{ id, nombre, lota, material }`: `lota` es la compra real de la Municipalidad de Lota; `material`, una compra de materiales (sin vivienda) |
| `util` | ayudas para redactar (abajo) |

## `ctx.util`

Leen la pantalla (úsalas dentro de `titulo`/`texto`/`buscar`):

- `$(sel)`, `$$(sel)`: `querySelector` / `querySelectorAll` (este último como arreglo).
- `txt(el)`: el texto de un elemento, limpio (sin flechas ni espacios de más); `''` si no hay elemento.
- `rv`: la página de un pendiente: `rv.fuente()` (la primera fuente, corta: «cot-b.csv, línea 14»), `rv.boton(sel)`
  (texto de un botón de `.rv-acc`), `rv.abierto()` (hay decisiones por tomar), `rv.respuesta()` (lo que ya decidió la persona).
- `suyo(id)`: ¿el pendiente que se ve es de ese Brickie?
- `sector(id, pag)`: lo que la base ilumina por omisión para ese Brickie en esa página.
- `prueba(h)`: una frase sobre la prueba que se ve («Las barras: su precio y la mediana de los demás.»), en tercera persona.
- `fuenteDe(h)`: de dónde sale, como para «Lo saqué de …» («el itemizado, fila 12, y cot-b.csv»); `''` si no hay.
- `ranking()`: las filas de Dell: `[{ nombre, pos, porPrecio, tachado, monto, pts }]` (en `'recomendacion'`).
- `masBarata(rk)`: la fila más barata del ranking (o `null`).
- `criterio()`: el nombre del criterio de Dell que está apretado («Equilibrado»).
- `sinCotizaciones()`: la ficha dice «0 cotizaciones».

Redactan con los datos del hallazgo (sirven también al armar el plan):

- `oferenteDe(h)`: el nombre corto del oferente, como lo muestra la página.
- `partida(h, max = 66)`: el nombre de la partida entre comillas, legible («Concreto asfáltico CA 24»).
- `encontro(h, id)`: qué encontró, con las cifras, en una frase (en **tercera** persona: tómalo de referencia).
- `readjudicadas(h)`: `{ n, k }`: adjudicaciones del oferente en el historial y cuántas se readjudicaron.
- `contraOferentes(h)`: ¿Billi comparó contra los otros oferentes (no hay precios pagados antes)?
- `nOtros(h)`: con cuántos otros oferentes se comparó (0 si no se sabe).
- `clp(v)`: «$1.234.567»; `num(v)`: «1.234,5»; `cantidad(n, unidad)`: «12 metros».
- `sinPunto(t)`: sin el punto final; `mayus(t)`: primera letra mayúscula; `lista(xs, 'y')`: «a, b y c»;
  `cita(t)`: «t» entre comillas si es corto, si no «lo que ves aquí»; `esc(t)`: escapa HTML.
- `quien(id)`: la ficha de cualquier Brickie; `integranteDe(h)`: el Brickie de un hallazgo.

Para `accion`/`deshacer`: `apretar(el, { clic, mirar })` (el mono mira el control y se ve apretado), `hasta(cond, ms)`
(espera una condición), `espera(ms)`, `abrirDetalles(abrir)` (abre o cierra «De dónde lo saqué» en un pendiente).

¿Falta una ayuda? Pídela a la base; no edites `armando.js` desde un guion.

## Ejemplo

```js
/* Billi se presenta en el tutorial (contrato en web/js/guia/LEEME.md). */
export default {
  id: 'billi',
  pasos: ({ pag, h, util: u }) => [{
    titulo: 'Comparo precios.',
    texto: () => {
      const hola = 'Hola, soy Billi. Comparo cada precio unitario con el de los demás oferentes.';
      if (pag !== 'pendiente' || !h) return `${hola} En esta obra no encontré precios fuera de rango.`;
      return `${hola} Aquí, ${u.oferenteDe(h)} cobra ${u.clp(h.pu_ofertado ?? h.valor)}. Tú eliges qué hacer.`;
    },
    buscar: () => pag === 'pendiente' ? u.$$('#inicio .rv-main :is(.rv-ev, .rv-acc)') : u.sector('billi', pag)
  }]
};
```

## Probarlo

`?guia=1` arma el plan desde cero (en «Tus obras», con la obra `lota-807-respaldo` cargada). → / Espacio / Enter
avanzan, ← retrocede, Escape cierra; F5 a mitad sigue donde iba. Para ver un guion nuevo sin el plan viejo, vuelve a
abrir con `?guia=1` (el plan guardado es el de cuando se armó).
