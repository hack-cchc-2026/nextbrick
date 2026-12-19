# Cady, sexta integrante (CAD): cómo sumarla

`cady.js` sigue el contrato de `web/js/monos3d.js` (versión con patas, `d078b89`): exporta `MEDIDAS` y
`construir(ctx)`, frente hacia +z, unas 2 unidades de alto con las patas, y usa las piezas de `ctx`
(`mat`, `plano`, `extruir`, `rectRedondo`, `cara`, `patas`). Es una «A» roja de dibujo técnico con la
contraforma blanca, la cara abajo y un cursor de CAD genérico (cruz con cuadro de selección) arriba a
la derecha. No es el logo de ninguna marca.

Esta rama no toca ningún archivo existente. Para que aparezca hay que pegar lo de abajo. Felipe decide
el nombre y la forma final: esto es una propuesta.

## 1. `web/js/personajes.js` (obligatorio)

En `DIBUJO`, después de `dell`. Es el respaldo plano sin WebGL, en el mismo estilo, con `PATAS`:

```js
  // letra A de dibujo técnico con su contraforma blanca y un cursor de CAD (cruz y cuadro de selección)
  cady: c => `${PATAS(70)}<path d="M47.2 12.4Q50 6 52.8 12.4L78.6 70.5Q81 76 75 76H25Q19 76 21.4 70.5Z" fill="${c}"/><path d="M50 27L42.6 44H57.4Z" fill="#fff"/>` +
    `<path d="M79 5.5v25.5M66.3 18.3h25.4" stroke="${T}" stroke-width="3" stroke-linecap="round"/><rect x="75.7" y="15" width="6.6" height="6.6" rx="1.2" fill="#fff" stroke="${T}" stroke-width="2.2"/>` +
    `${OJOS(41, 59, 55)}${BOCA(50, 64, '#fff')}`
```

En `CUADRILLA`, al final:

```js
  { id: 'cady', nombre: 'Cady', rol: 'Dibuja y verifica el lote', color: '#C8102E', fondo: '#F8D7DC',
    pasos: ['07', '08', '09', '10'], tipos: null, haciendo: 'Poniendo la vivienda en el lote',
    mira: 'La vivienda tipo adjudicada y el lote donde se quiere construir.',
    fuente: 'El plan regulador de la comuna, la OGUC y la aprobación Minvu de la vivienda.',
    avisa: 'Cuando la vivienda no cabe, cuando al lote le falta un complemento o cuando algo hay que confirmarlo con la Dirección de Obras.' }
```

Con eso `monos3d.preparar()` carga `monos/cady.js` y `dev/mono.html?id=cady` la muestra. Probado con
estas mismas líneas en el banco, la carga, el muelle y su escena (con «¿De dónde saca esto Cady?»):
sin errores de consola.

Ojo: si los pasos `07`–`10` no vienen en `licitacion.pasos` (hoy no vienen en `mock/licitacion.json`),
Cady se queda en «espera»: atenuada en la carga y en el muelle. Por ahora no tiene hallazgos, así que
su escena dice «Revisé todo y no encontré nada».

## 2. `web/dev/banco.html` y `web/dev/mono.html` (opcional)

```html
<iframe data-id="cady" src="mono.html?id=cady"></iframe>
```

y en el comentario de uso de `mono.html`, agregar `| cady`.

## 3. `web/js/monos3d.js` (opcional, para mover el cursor)

`cady.js` no anima nada, como pide el contrato. Deja en `userData.animar(t, estado)` cómo se mueve el
cursor: en reposo sube, baja y se ladea apenas; en «trabaja» recorre un rectángulo y lo va dibujando.
Sin estas dos líneas, el cursor queda quieto y se mueve con el cuerpo:

```js
// en crear(), dentro del objeto que devuelve (junto a caraDe):
    animar: modelo.userData.animar,
// en posar(), dentro de if (!quieto && t != null) { … }, por ejemplo después del parpadeo:
    v.animar?.(t, v.est);
```

Si se agregan, el encuadre ya está cubierto: una caja invisible (`alcance`) abarca todo el recorrido
del cursor. Probado con las dos líneas: sin errores.
