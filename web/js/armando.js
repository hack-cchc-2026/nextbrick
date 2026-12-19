/* Armando, el guía. Un recorrido corto, en el orden de una demo: la cuadrilla, un hallazgo con su fuente, tus botones,
   Dell que recomienda, Cady después de adjudicar y listo. Cada paso es un titular y una frase, dichos por Armando en un
   globo que sale de él; Armando camina hasta el sector que explica, lo mira y hace un gesto al llegar.

   Cuándo sale:
   - La primera vez que alguien entra a una licitación, Armando solo ASOMA en una esquina y ofrece la guía en un globo
     chico, sin oscurecer nada ni quitar el foco. Si nadie le hace caso, se va solo. Solo arranca si se acepta.
   - Siempre: con el botón «Armando» de la cabecera, o con ?guia=1 en la URL (arranca directo).

   Vive aparte de app.js a propósito: solo lee la pantalla (ids y clases que ya existen) y, para mostrar a Dell, hace el
   mismo clic que haría la persona en el muelle. No cambia ninguna decisión ni llama a la API. Al cerrar vuelve al
   integrante donde estaba la persona. Las pruebas de tests/web importan app.js y no cargan este archivo.

   Armando es un mono 3D como los de la cuadrilla (web/js/monos/armando.js, mismo renderer de monos3d.js); si el 3D no
   está, usa su dibujo plano de personajes.js. No es de la cuadrilla: no tiene pendientes ni va en el muelle.

   Las páginas nuevas (inicio.js, body.en-inicio: Tus obras, la ficha, un pendiente, la recomendación y el lote) tienen
   cada una su guion corto (GUIONES, abajo), con el mismo motor. El último paso de cada página señala el enlace real
   que lleva a la siguiente: si la persona lo sigue con la guía abierta (el botón del globo o el mismo enlace
   iluminado), la guía continúa sola allá (marca en sessionStorage, que se borra al cerrar o terminar). Ahí Armando
   solo lee la pantalla: no hace clics, no decide, no adjudica ni llama a la API. La primera vez asoma solo en
   «Tus obras», después de entrar. */

import * as monos from './monos3d.js';
import { svg } from './personajes.js';

const VISTO = 'nb.armando.visto.v1';
const SIGUE = 'nb.armando.sigue.v1';   // la guía sigue abierta al pasar a otra página nueva
const $ = s => document.querySelector(s);
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const espera = ms => new Promise(r => setTimeout(r, ms));
const quieto = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const telefono = () => innerWidth < 700;

/* Tiempos (ms): deben calzar con app.css (#armando). */
const CAMINA = 700, CAMBIA = 150, ASOMA_SE_VA = 20000;

/* Los pasos, en el orden de la demo. sel: lo que se ilumina (si son varios, el rectángulo que los contiene).
   antes: lo que hay que tener en pantalla para mostrarlo. Si el sector no está, el paso se salta. */
const PASOS = [
  { id: 'hola', titulo: 'Hola, soy Armando.',
    texto: 'Te muestro en un minuto cómo trabajan los Brickies. Ellos leen y comparan; tú decides.' },
  { id: 'muelle', sel: ['#muelle'], titulo: 'Estos son los Brickies.',
    texto: 'Seis compañeros, una tarea cada uno. El número sobre cada uno es lo que te dejan por decidir.' },
  { id: 'hallazgo', sel: ['.escena .dice .cod', '.escena .dice h1', '.escena .dice > p', '.escena .dice .fu'], antes: hallazgo,
    titulo: 'Cada hallazgo, con su fuente.',
    texto: 'Te lo dicen en una frase y, debajo, el archivo y la fila de donde sale.' },
  { id: 'acciones', sel: ['#acciones'], antes: hallazgo, titulo: 'Aquí decides tú.',
    texto: 'Confirmas, descartas o le preguntas al oferente. Nadie manda nada por ti.' },
  { id: 'dell', sel: ['.escena .dice > .cod', '.escena .dice > h1', '.escena .dice > p:not(.aviso-pend)', '.escena .dice > .crit', '.escena .dice > .rk > .f:first-child'], antes: () => integranteEnPantalla('dell'), titulo: 'Dell recomienda. Tú adjudicas.',
    texto: 'Ordena las ofertas con el criterio del mandante y te explica por qué. Adjudicar es cosa tuya.' },
  { id: 'cady', sel: ['#muelle .m[data-id="cady"]'], titulo: 'Después de adjudicar, Cady.',
    texto: 'Revisa la vivienda del proyecto en su lote. No la mueve: te marca la norma y los materiales o complementos que faltan.' },
  { id: 'fin', sel: ['#armandoBtn', '#masBtn'], titulo: 'Eso es todo.',
    texto: () => telefono() ? 'Parte por la primera decisión. Si me necesitas, estoy en «⋯», aquí arriba.'
      : 'Parte por la primera decisión. Si me necesitas, estoy aquí arriba.' }
];
const GESTOS = ['salta', 'si'];

/* ---------- las páginas nuevas (inicio.js) ---------- */

/* Qué página nueva es, por la URL (las mismas reglas de inicio.js). null: la vista de una licitación. */
function pagina() {
  const q = new URLSearchParams(location.search);
  if (q.has('licitacion')) return null;
  if (!q.get('obra')) return q.has('crear') ? 'crear' : 'obras';
  if (q.get('p')) return 'pendiente';
  return { recomendacion: 'recomendacion', lote: 'lote' }[q.get('etapa')] || 'ficha';
}
const enInicio = () => document.body.classList.contains('en-inicio') && !document.body.classList.contains('en-intro');
const $$ = s => [...document.querySelectorAll(s)];
const txt = el => (el?.textContent || '').replace(/\s*→\s*$/, '').trim();
/* La página terminó de cargar: su título ya no dice «Cargando…» y no hay nada leyéndose. */
const paginaLista = () => {
  const h = $('#inicio h1');
  return enInicio() && !!h && !h.textContent.trim().endsWith('…') && !$('#inicio [aria-busy="true"]');
};
const rvFin = () => $('#inicio .rv-fin .fm-si');

/* Pasos como los de PASOS, pero con buscar(): los elementos que se iluminan (los que faltan, se saltan). ir(): el
   enlace por donde se sigue a la página siguiente; si está, el último botón del globo lleva ahí. */
const GUIONES = {
  obras: [
    { id: 'hola', titulo: 'Hola, soy Armando.',
      texto: 'Te muestro en un minuto cómo revisar tus obras. Los Brickies leen y comparan; tú decides.' },
    { id: 'fila', buscar: () => [$('#inicio .in-obra')], titulo: 'Cada fila es una obra.',
      texto: 'El número grande es lo que espera tu decisión. Al lado, cada Brickie con lo que te dejó.' },
    { id: 'entra', buscar: () => [$('#inicio .in-obra .in-tit')], ir: () => $('#inicio .in-obra .in-tit'),
      titulo: 'Entra por aquí.', texto: 'Toca el nombre de la obra y ves en qué va y qué encontró cada Brickie.' }
  ],
  crear: [
    { id: 'partir', buscar: () => [$('#inicio .cr-modo')], titulo: 'Partes de un itemizado o de otra obra.',
      texto: 'Si se parece a una que ya tienes, la copias y te ahorras el itemizado.' },
    { id: 'campos', buscar: () => [$('#inicio #crForm')], titulo: 'Uni ordena el itemizado.',
      texto: 'Le pone a cada línea su código. Al crearla, te llevo a su ficha para sumar la primera cotización.' }
  ],
  ficha: [
    { id: 'linea', buscar: () => [$('#inicio .in-linea')], titulo: 'Aquí ves en qué va la obra.',
      texto: 'Cotizaciones, revisión, recomendación, adjudicación y lote. La raya negra es donde está hoy.' },
    { id: 'brickie', buscar: () => [$$('#inicio .fi-grid .fi-ap').find(a => a.querySelector('.fi-n')) || $('#inicio .fi-grid .fi-ap')],
      titulo: 'Cada Brickie, con lo suyo.',
      texto: 'Te dice lo que encontró y lo que te dejó por decidir. El número es cuánto te espera.' },
    { id: 'seguir', buscar: () => [$('#inicio .fi-cab .in-acc')], ir: () => $('#inicio .fi-cab .in-si'),
      titulo: () => $('#inicio .fi-cab .in-sumar') ? 'Aquí sumas y sigues.' : 'Sigue por aquí.',
      texto: () => ($('#inicio .fi-cab .in-sumar') ? 'Con «Sumar cotización» agregas una oferta y los Brickies la revisan solos. ' : '')
        + `Para seguir, «${txt($('#inicio .fi-cab .in-si'))}».` }
  ],
  pendiente: [
    { id: 'hallazgo', buscar: () => $$('#inicio .rv-main :is(.fm-cod, h1, .rv-det, .rv-ev, .fm-de)'),
      titulo: 'Cada hallazgo, con su fuente.',
      texto: 'Te lo dicen en una frase y, debajo, el archivo y la fila de donde sale.' },
    { id: 'decides', buscar: () => [$('#inicio .rv-acc:has([data-d], [data-r="consulta"])')], titulo: 'Aquí decides tú.',
      texto: 'Confirmas, descartas o le preguntas al oferente. Nadie manda nada por ti.' },
    { id: 'dell', buscar: () => [rvFin() || $$('#inicio .in-linea a').find(a => /[?&]etapa=recomendacion$/.test(a.getAttribute('href')))],
      ir: () => rvFin() || $$('#inicio .in-linea a').find(a => /[?&]etapa=recomendacion$/.test(a.getAttribute('href'))),
      titulo: () => rvFin() ? 'Ahora, Dell.' : 'Después, Dell.',
      texto: () => rvFin() ? 'Revisaste todo: su recomendación queda firme. Te llevo a verla.'
        : 'Decides uno y pasas al siguiente. Cuando quieras, aquí está la recomendación de Dell.' }
  ],
  recomendacion: [
    { id: 'ordena', buscar: () => $$('#inicio .rc-caja:not(.rc-lat) :is(#rcT, .rc-c > .rv-det, .rc-crit, .rc-rk > li:first-child)'),
      titulo: 'Dell ordena las ofertas.',
      texto: 'Con el criterio del mandante, y te explica por qué. Si cambias lo que pesa más, vuelve a ordenar.' },
    { id: 'adjudica', buscar: () => [$('#inicio #adjudicar')],
      titulo: () => $('#inicio #adjudicar .rc-adj') ? 'Adjudicar es cosa tuya.' : 'Adjudicaste tú.',
      texto: () => $('#inicio #adjudicar .rc-adj') ? 'Eliges el oferente y confirmas. Cuando adjudiques, Cady revisa el lote.'
        : $('#inicio #adjudicar a[href*="etapa=lote"]') ? 'Queda a tu nombre. Ni Dell ni nadie adjudica por ti.'
        : 'Cuando haya ofertas, eliges una y confirmas. Ni Dell ni nadie adjudica por ti.' },
    { id: 'cady', buscar: () => [$('#inicio #adjudicar a[href*="etapa=lote"]')], ir: () => $('#inicio #adjudicar a[href*="etapa=lote"]'),
      titulo: 'Ahora, Cady.', texto: 'Te muestra qué le pide el lote a la vivienda del proyecto.' }
  ],
  lote: [
    { id: 'lote', buscar: () => $('#inicio .lt-plano') ? [$('#inicio .rc-c > h1'), $('#inicio .lt-plano')] : [$('#inicio .rc .rc-caja:last-child')],
      titulo: () => $('#inicio .lt-plano') ? 'Cady revisa la vivienda en su lote.' : 'Después de adjudicar, Cady.',
      texto: () => $('#inicio .lt-plano') ? 'Y revisa el plan regulador y la norma. Arriba te dice si cabe.'
        : 'Revisa la vivienda del proyecto en su lote. No la mueve: te marca la norma y los materiales o complementos que faltan.' },
    { id: 'norma', buscar: () => [$('#inicio .lt-dos')], titulo: 'Lo que hay que confirmar.',
      texto: 'Lo que no cumple sale primero, con la norma de donde viene. Al lado, lo que el lote le pide a la vivienda.' },
    { id: 'dxf', buscar: () => [$('#inicio .rc-c > .fm-acc a[download]')], titulo: 'Y te lo llevas en DXF.',
      texto: 'Lo abres en AutoCAD con la vivienda en su lote. Si me necesitas, estoy aquí arriba.' },
    { id: 'fin', buscar: () => $('#inicio .lt-dos') ? [] : [$('#armandoBtn')], titulo: 'Eso es todo.',
      texto: 'Ya conoces el camino de una obra. Si me necesitas, estoy aquí arriba.' }
  ]
};

/* modo: null (cerrado), 'asoma' (ofrece la guía en una esquina) o 'guia' (el recorrido). */
const G = { modo: null, i: 0, volverA: null, foco: null, pidiendo: 0, mono: null, pos: null, gesto: 0, reloj: 0, chao: 0, asomaT: 0 };

/* ---------- lo que hay en pantalla ---------- */

const visible = el => !!el && !el.closest('[hidden]') && el.getClientRects().length > 0;
const objetivos = p => (p.buscar ? p.buscar() : (p.sel || []).flatMap(s => [...document.querySelectorAll(s)])).filter(visible);
const conSector = p => !!(p.sel || p.buscar);
const listo = () => {
  if (G.nueva) return paginaLista();
  const b = [...document.querySelectorAll('#muelle .m')];
  return b.length > 0 && b.some(x => !x.disabled);
};
const actualId = () => G.nueva ? null : $('#muelle .m[aria-current="true"]')?.dataset.id || null;

async function hasta(cond, ms = 3000) {
  const fin = Date.now() + ms;
  while (Date.now() < fin) { if (cond()) return true; await espera(80); }
  return cond();
}

/* Para los sectores del hallazgo: si la pantalla no muestra uno con decisión, va al primer integrante con pendientes. */
async function hallazgo() {
  if ($('#acciones [data-accion="decidir"]')) return;
  const b = $('#muelle .m.pend:not([disabled])');
  if (!b) return;
  b.click();
  await hasta(() => $('#acciones [data-accion="decidir"]'));
}

async function integranteEnPantalla(id) {
  if (actualId() === id) return;
  const b = $(`#muelle .m[data-id="${id}"]:not([disabled])`);
  if (!b) return;
  b.click();
  await hasta(() => actualId() === id && $('.escena .dice'));
  await espera(250);   // que termine de llegar la escena antes de iluminarla
}

/* El rectángulo del sector (lo que vive dentro de la escena o de #inicio, que hacen scroll, se recorta a lo visible). */
function sector(p) {
  const els = objetivos(p);
  if (!els.length) return null;
  const W = innerWidth, H = innerHeight, pad = 8;
  const rs = els.map(e => {
    const q = e.getBoundingClientRect(), c = e.closest('.escena, #inicio')?.getBoundingClientRect();
    return c ? { left: q.left, right: q.right, top: Math.max(q.top, c.top), bottom: Math.min(q.bottom, c.bottom) } : q;
  });
  const x1 = Math.max(4, Math.min(...rs.map(q => q.left)) - pad), y1 = Math.max(4, Math.min(...rs.map(q => q.top)) - pad);
  const x2 = Math.min(W - 4, Math.max(...rs.map(q => q.right)) + pad), y2 = Math.min(H - 4, Math.max(...rs.map(q => q.bottom)) + pad);
  return { x: x1, y: y1, w: x2 - x1, h: y2 - y1 };
}

/* ---------- la capa ---------- */

function capa() {
  let v = $('#armando');
  if (v) return v;
  v = document.createElement('div');
  v.id = 'armando';
  v.hidden = true;
  v.innerHTML = `<div class="arm-foco" aria-hidden="true"></div>
    <div class="arm-yo" aria-hidden="true"><div class="arm-mono"></div></div>
    <div class="arm-globo" role="dialog" aria-labelledby="armT" aria-describedby="armX"></div>`;
  document.body.append(v);
  v.addEventListener('click', e => {
    const a = e.target.closest('[data-arm]')?.dataset.arm;
    if (a === 'ir') seguir();
    else if (a === 'sig') mover(+1);
    else if (a === 'ant') mover(-1);
    else if (a === 'fin') cerrar();
    else if (a === 'guia') guiar(1);
    else if (G.modo === 'guia' && !e.target.closest('.arm-globo')) enlaceBajo(e) ? seguir(enlaceBajo(e).href) : mover(+1);   // clic en lo oscuro: sigue
    else if (G.modo === 'asoma' && e.target.closest('.arm-yo')) guiar(1);      // clic en Armando: acepta
  });
  v.addEventListener('keydown', e => {
    if (G.modo === 'asoma' && e.key === 'Escape') { e.preventDefault(); cerrar(); }
  });
  return v;
}

/* Armando en 3D (el mismo renderer de la cuadrilla) o, si no hay, su dibujo plano. */
async function montarMono() {
  const caja = $('#armando .arm-mono');
  if (G.mono || caja.firstChild) return;
  caja.innerHTML = svg('armando');
  let ok = false;
  try { ok = await Promise.race([monos.preparar(), espera(3000).then(() => false)]); } catch { ok = false; }
  if (!ok || !G.modo) return;
  try { G.mono = monos.montar(caja, 'armando', { guia: true }); } catch (e) { console.warn('Armando sigue en plano.', e); G.mono = null; }
  if (!G.mono) caja.innerHTML = svg('armando');
}

const mono = (f, ...a) => { try { G.mono?.[f]?.(...a); } catch (e) { console.warn(e); } };

function globoHTML(p, n, total) {
  const primero = p.id === 'hola', ultimo = n === total;
  const puntos = primero ? '' : Array.from({ length: total }, (_, k) => `<i${k + 1 === n ? ' class="on"' : ''}></i>`).join('');
  const texto = typeof p.texto === 'function' ? p.texto() : p.texto, titulo = typeof p.titulo === 'function' ? p.titulo() : p.titulo;
  const ir = ultimo && G.ir;
  return `<div class="arm-cab"><b>Armando</b>${puntos ? `<span class="arm-puntos" aria-label="Paso ${n} de ${total}">${puntos}</span>` : ''}</div>
    <h2 id="armT" tabindex="-1">${esc(titulo)}</h2>
    <p id="armX">${esc(texto)}</p>
    <div class="arm-pie">
      ${ir ? '<button type="button" class="arm-salto" data-arm="fin">Hasta aquí</button>' : ultimo ? '<span class="arm-hueco"></span>' : `<button type="button" class="arm-salto" data-arm="fin">${primero ? 'Ahora no' : 'Saltar'}</button>`}
      ${primero ? '' : '<button type="button" class="arm-ant" data-arm="ant" aria-label="Paso anterior">←</button>'}
      <button type="button" class="arm-si" data-arm="${ir ? 'ir' : ultimo ? 'fin' : 'sig'}">${primero ? 'Vamos →' : ir ? 'Sigamos →' : ultimo ? 'A trabajar' : 'Siguiente →'}</button>
    </div>`;
}

const asomaHTML = () => `<h2 id="armT" tabindex="-1">Hola, soy Armando.</h2>
    <p id="armX">${G.nueva ? '¿Te muestro por dónde partir? Es un minuto.' : '¿Te muestro a los Brickies? Es un minuto.'}</p>
    <div class="arm-pie"><button type="button" class="arm-salto" data-arm="fin">Ahora no</button>
      <button type="button" class="arm-si" data-arm="guia">Muéstrame →</button></div>`;

/* ---------- dónde se para Armando y dónde va el globo ---------- */

/* Formas del grupo Armando + globo, relativas a su esquina: el globo a su derecha o izquierda (a la altura de la
   cabeza), o encima de él. a: caja de Armando; b: caja del globo; cola: hacia dónde apunta la punta del globo. */
function formas(A, bw, bh) {
  const g = 6, cab = A * 0.36, ay = Math.max(0, bh / 2 - cab), by = ay + cab - bh / 2;
  const fila = [
    { cola: 'izq', a: { x: 0, y: ay }, b: { x: A + g, y: by } },
    { cola: 'der', a: { x: bw + g, y: ay }, b: { x: 0, y: by } }
  ];
  const col = [
    { cola: 'abajo', a: { x: bw * 0.18, y: bh + g }, b: { x: 0, y: 0 } },
    { cola: 'abajo', a: { x: bw * 0.82 - A, y: bh + g }, b: { x: 0, y: 0 } }
  ];
  return (telefono() ? fila : [...fila, ...col]).map(f => ({
    ...f, w: Math.max(f.a.x + A, f.b.x + bw), h: Math.max(f.a.y + A, f.b.y + bh)
  }));
}

const choque = (a, b) => Math.max(0, Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x)) * Math.max(0, Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y));

/* Busca dónde ponerse junto al sector sin taparlo: abajo, arriba, a la derecha o a la izquierda, con Armando lo más
   cerca posible del centro del sector. Si nada calza, se queda con lo que menos tape. evitar: [{r, peso}] que conviene
   no tapar aunque estén a oscuras (el integrante que habla, el muelle). */
function lugar(r, A, bw, bh, evitar = []) {
  const W = innerWidth, H = innerHeight, M = 12, mejor = { pts: Infinity };
  for (const f of formas(A, bw, bh)) {
    if (f.w > W - 2 * M || f.h > H - 2 * M) continue;
    const cx = f.a.x + A / 2, cy = f.a.y + A / 2;
    const lados = r ? [
      [r.x + r.w / 2 - cx, r.y + r.h + M], [r.x + r.w / 2 - cx, r.y - M - f.h],
      [r.x + r.w + M, r.y + r.h / 2 - cy], [r.x - M - f.w, r.y + r.h / 2 - cy]
    ] : [[(W - f.w) / 2, (H - f.h) / 2]];
    for (const [x0, y0] of lados) {
      const x = Math.max(M, Math.min(x0, W - f.w - M)), y = Math.max(M, Math.min(y0, H - f.h - M));
      const a = { x: x + f.a.x, y: y + f.a.y, w: A, h: A }, b = { x: x + f.b.x, y: y + f.b.y, w: bw, h: bh };
      let pts = 0;
      if (r) {
        const dx = Math.max(r.x - (a.x + A), 0, a.x - (r.x + r.w)), dy = Math.max(r.y - (a.y + A), 0, a.y - (r.y + r.h));
        pts = (choque(a, r) + choque(b, r)) * 4 + Math.hypot(dx, dy);
      }
      for (const e of evitar) pts += (choque(a, e.r) + choque(b, e.r)) * e.peso;
      if (pts < mejor.pts) Object.assign(mejor, { pts, f, a, b });
    }
  }
  return mejor.f ? mejor : null;
}

/* Lleva a Armando a (x, y): si es lejos, trota hacia allá girado hacia donde camina; al llegar, hace su gesto. */
function caminar(x, y, { gesto = true } = {}) {
  const yo = $('#armando .arm-yo'), antes = G.pos;
  G.pos = { x, y };
  yo.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px)`;
  if (!antes || quieto()) return;
  const d = Math.hypot(x - antes.x, y - antes.y);
  if (d < 40) return;
  clearTimeout(G.reloj);
  mono('estado', 'trabaja');
  mono('rumbo', Math.abs(x - antes.x) > 30 ? Math.sign(x - antes.x) : 0);
  G.reloj = setTimeout(() => {
    mono('estado', 'espera');
    mono('rumbo', 0);
    if (gesto) mono('reaccionar', GESTOS[G.gesto++ % GESTOS.length]);
  }, CAMINA);
}

function ubicar({ gesto = false } = {}) {
  if (!G.modo) return;
  const v = $('#armando'), f = v.querySelector('.arm-foco'), b = v.querySelector('.arm-globo');
  const W = innerWidth, H = innerHeight, M = 12, tel = telefono();

  if (G.modo === 'asoma') {   // abajo a la izquierda, bajo el integrante que habla (ahí no hay botones), sobre el muelle
    const A = tel ? 76 : 112;
    v.style.setProperty('--a', `${A}px`);
    b.style.width = `${Math.min(250, W - 2 * M - A - 6)}px`;
    const mu = $('#muelle')?.getBoundingClientRect(), piso = mu?.height ? mu.top - 4 : H - M;
    const ax = M, ay = piso - A, bw = b.offsetWidth, bh = b.offsetHeight;
    const bx = ax + A + 6, by = Math.max(M, piso - bh);
    b.className = 'arm-globo cola-izq' + (b.classList.contains('cambia') ? ' cambia' : '');
    Object.assign(b.style, { left: `${bx}px`, top: `${by}px` });
    b.style.setProperty('--cola', `${Math.max(18, Math.min(bh - 18, ay + A * 0.36 - by))}px`);
    caminar(ax, ay, { gesto: false });
    mono('mirar', ax + A + 200, ay - 80);
    return;
  }

  const p = G.pasos[G.i], r = conSector(p) ? sector(p) : null;
  Object.assign(f.style, r
    ? { left: `${r.x}px`, top: `${r.y}px`, width: `${r.w}px`, height: `${r.h}px` }
    : { left: `${W / 2}px`, top: `${H / 2}px`, width: '0px', height: '0px' });
  v.classList.toggle('sin-sector', !r);

  const A = tel ? 92 : 176;
  v.style.setProperty('--a', `${A}px`);
  b.style.width = `${tel ? W - 2 * M - A - 6 : 340}px`;
  const bw = b.offsetWidth, bh = b.offsetHeight;
  const caja = el => { const q = el?.getBoundingClientRect(); return q?.width ? { x: q.left, y: q.top, w: q.width, h: q.height } : null; };
  const evitar = [
    { r: caja($('.escena .lado .mono')), peso: 2 },
    { r: p.sel?.[0] === '#muelle' ? null : caja($('#muelle')), peso: 1 }
  ].filter(e => e.r);
  const l = lugar(r, A, bw, bh, evitar);
  if (!l) return;
  const cambia = b.classList.contains('cambia');
  b.className = `arm-globo cola-${l.f.cola}` + (cambia ? ' cambia' : '');
  Object.assign(b.style, { left: `${Math.round(l.b.x)}px`, top: `${Math.round(l.b.y)}px` });
  b.style.setProperty('--cola', `${Math.round(l.f.cola === 'abajo' ? l.a.x + A / 2 - l.b.x : l.a.y + A * 0.36 - l.b.y)}px`);
  caminar(l.a.x, l.a.y, { gesto });
  if (r) mono('mirar', r.x + r.w / 2, r.y + r.h / 2); else mono('mirar');
}

/* ---------- el recorrido ---------- */

async function mostrar(i, dir = 1) {
  const pedido = ++G.pidiendo;
  const v = capa(), b = v.querySelector('.arm-globo');
  b.classList.add('cambia');
  /* Busca el siguiente sector que esté en pantalla (antes, lo prepara); los que no están se saltan. */
  for (; i >= 0 && i < G.pasos.length; i += dir) {
    const p = G.pasos[i];
    if (p.antes) await p.antes();
    if (pedido !== G.pidiendo || G.modo !== 'guia') return;
    if (!conSector(p) || objetivos(p).length) break;
  }
  if (i < 0 || i >= G.pasos.length) return dir > 0 ? (G.ir ? seguir() : cerrar()) : mostrar(G.inicio, 1);
  G.i = i;
  const p = G.pasos[i];
  const el = objetivos(p)[0];
  if (el && !el.closest('#muelle, .top')) el.scrollIntoView({ block: 'nearest', behavior: quieto() ? 'auto' : 'smooth' });
  const visibles = G.pasos.filter((q, k) => q.id !== 'hola' && (!conSector(q) || q.antes || objetivos(q).length || k === i));
  /* Por dónde seguir: solo en el último paso y solo si el enlace está en pantalla. */
  const ir = visibles.at(-1) === p && p.ir?.();
  G.ir = ir && visible(ir) ? ir.href : null;
  await espera(quieto() ? 0 : CAMBIA);
  if (pedido !== G.pidiendo || G.modo !== 'guia') return;
  b.setAttribute('aria-modal', 'true');
  b.innerHTML = globoHTML(p, visibles.indexOf(p) + 1, visibles.length);
  ubicar({ gesto: true });
  requestAnimationFrame(() => b.classList.remove('cambia'));
  b.querySelector('#armT').focus({ preventScroll: true });
}

function mover(d) { if (G.modo === 'guia') mostrar(G.i + d, d); }

/* Seguir a la página siguiente con la guía abierta: la marca queda y la guía continúa allá. Es solo navegar (lo
   mismo que tocar el enlace); nada se decide ni se manda. */
function seguir(href = G.ir) {
  if (G.modo !== 'guia' || !G.nueva || !href) return;
  marca(true);
  G.pidiendo++;
  mono('reaccionar', 'si');
  location.href = href;
}

/* Un clic sobre el enlace iluminado (la capa lo tapa): si lleva a otra página nueva, se sigue con la guía. */
function enlaceBajo(e) {
  if (!G.nueva || !G.pasos[G.i]?.ir) return null;
  const f = $('#armando .arm-foco').getBoundingClientRect();
  if (e.clientX < f.left || e.clientX > f.right || e.clientY < f.top || e.clientY > f.bottom) return null;
  const a = document.elementsFromPoint(e.clientX, e.clientY).find(x => !x.closest('#armando'))?.closest('a[href]');
  if (!a || a.hasAttribute('download') || !objetivos(G.pasos[G.i]).some(x => x.contains(a) || a.contains(x))) return null;
  const u = new URL(a.href, location.href);
  return u.origin === location.origin && !u.searchParams.has('licitacion') ? a : null;
}

function marca(si) {
  try { si ? sessionStorage.setItem(SIGUE, '1') : sessionStorage.removeItem(SIGUE); } catch { /* sin almacenamiento, no continúa */ }
}

function teclas(e) {
  if (G.modo !== 'guia') return;
  const enBoton = e.target.closest?.('button');
  if (e.key === 'Escape') { e.preventDefault(); cerrar(); return; }
  if (e.key === 'ArrowRight' || (e.key === 'Enter' && !enBoton)) { e.preventDefault(); mover(+1); return; }
  if (e.key === 'ArrowLeft') { e.preventDefault(); mover(-1); return; }
  if (e.key === 'Tab') {   // el foco no sale del globo
    const globo = $('#armando .arm-globo'), bs = [...globo.querySelectorAll('button')];
    if (!bs.length) return;
    const k = bs.indexOf(document.activeElement);
    if (!globo.contains(document.activeElement)) { e.preventDefault(); bs[0].focus(); }
    else if (e.shiftKey && k <= 0) { e.preventDefault(); bs.at(-1).focus(); }
    else if (!e.shiftKey && k === bs.length - 1) { e.preventDefault(); bs[0].focus(); }
  }
}

function activar(modo) {
  clearTimeout(G.asomaT);
  G.chao++;
  const v = capa();
  v.classList.remove('chao', 'asoma');
  v.classList.toggle('asoma', modo === 'asoma');
  G.modo = modo;
  v.hidden = false;
  return v;
}

/* El recorrido completo. desde: 0 con saludo (botón, ?guia=1); 1 si viene de aceptar en la esquina. */
async function guiar(desde = 0) {
  if (G.modo === 'guia') return;
  const venia = G.modo === 'asoma';
  if (!venia) {
    await hasta(listo, 30000);
    if (G.modo === 'guia') return;
    G.foco = document.activeElement;
  }
  G.volverA = actualId();
  G.pasos = G.nueva ? GUIONES[pagina()] : PASOS;
  if (G.nueva && desde === 0 && G.pasos[0].id === 'hola' && G.siguio) desde = 1;   // viene de otra página: sin saludo
  G.siguio = false;
  G.inicio = desde;
  activar('guia');
  if (G.nueva) marca(true);
  document.body.classList.add('con-armando');
  await montarMono();
  if (G.modo !== 'guia') return;
  mostrar(desde, 1);
}

export const abrir = () => guiar(0);

/* La primera vez: asoma en la esquina y ofrece la guía, sin tapar nada. */
async function asomar() {
  await hasta(listo, 30000);
  await espera(900);
  if (G.modo || (G.nueva ? !enInicio() : document.body.classList.contains('en-inicio') || document.body.classList.contains('en-intro'))) return;
  const v = activar('asoma'), b = v.querySelector('.arm-globo');
  b.removeAttribute('aria-modal');
  b.classList.add('cambia');
  b.innerHTML = asomaHTML();
  await montarMono();
  if (G.modo !== 'asoma') return;
  G.pos = null;
  ubicar();
  setTimeout(() => b.classList.remove('cambia'), quieto() ? 0 : 500);
  /* Si nadie le hace caso, se va solo (no vuelve a salir; queda el botón). */
  const irse = () => {
    if (G.modo !== 'asoma') return;
    if (v.matches(':hover') || v.contains(document.activeElement)) { G.asomaT = setTimeout(irse, 4000); return; }
    cerrar();
  };
  G.asomaT = setTimeout(irse, ASOMA_SE_VA);
}

export function cerrar() {
  if (!G.modo) return;
  const eraGuia = G.modo === 'guia';
  G.modo = null;
  G.ir = null;
  marca(false);
  G.pidiendo++;
  clearTimeout(G.asomaT); clearTimeout(G.reloj);
  try { localStorage.setItem(VISTO, new Date().toISOString()); } catch { /* sin almacenamiento, la guía vuelve a salir */ }
  const v = $('#armando');
  document.body.classList.remove('con-armando');
  v.classList.add('chao');
  /* Se despide: un saltito y se va trotando hacia el borde más cercano. */
  const chao = ++G.chao, limpiar = () => {
    if (chao !== G.chao) return;
    v.hidden = true;
    v.classList.remove('chao', 'asoma', 'sin-sector');
    G.mono?.destruir(); G.mono = null; G.pos = null;
    v.querySelector('.arm-mono').replaceChildren();
  };
  if (quieto() || !G.pos) limpiar();
  else {
    mono('estado', 'espera');
    mono('mirar');
    mono('reaccionar', 'salta');
    setTimeout(() => {
      if (chao !== G.chao || !G.pos) return;
      const A = v.querySelector('.arm-yo').offsetWidth, dir = G.pos.x + A / 2 > innerWidth / 2 ? 1 : -1;
      mono('rumbo', dir); mono('estado', 'trabaja');
      v.querySelector('.arm-yo').style.transform = `translate(${dir > 0 ? innerWidth + 20 : -A - 20}px, ${G.pos.y}px)`;
      setTimeout(limpiar, CAMINA + 100);
    }, 520);
  }
  /* Vuelve con quien estaba la persona antes de la guía. */
  if (eraGuia && G.volverA && actualId() !== G.volverA) $(`#muelle .m[data-id="${G.volverA}"]:not([disabled])`)?.click();
  if (eraGuia) {
    const btn = $('#armandoBtn');
    (visible(btn) ? btn : G.foco)?.focus?.({ preventScroll: true });
  }
}

/* ---------- arranque ---------- */

function boton() {
  if ($('#armandoBtn')) return;
  const b = document.createElement('button');
  b.id = 'armandoBtn';
  b.type = 'button';
  b.setAttribute('aria-label', 'Tutorial: Armando te muestra a los Brickies en un minuto');
  b.innerHTML = `<span class="arm-mini" aria-hidden="true">${svg('armando')}</span>Tutorial`;
  b.addEventListener('click', abrir);
  const rep = $('#rep');
  rep ? rep.before(b) : $('.top > span:last-child')?.append(b);
  /* Con el 3D listo, el botón lleva su retrato, como el muelle. */
  monos.preparar().then(ok => {
    const src = ok && monos.retrato('armando');
    if (src) b.querySelector('.arm-mini').innerHTML = `<img src="${src}" alt="" width="24" height="24">`;
  }, () => {});
}

let cuadro = 0;
const reubicar = () => { if (G.modo && !cuadro) cuadro = requestAnimationFrame(() => { cuadro = 0; ubicar(); }); };
addEventListener('resize', reubicar);
document.addEventListener('scroll', reubicar, true);
document.addEventListener('keydown', teclas, true);

function iniciar() {
  boton();
  let visto = null, sigue = null;
  try { visto = localStorage.getItem(VISTO); sigue = sessionStorage.getItem(SIGUE); } catch { /* sigue */ }
  const q = new URLSearchParams(location.search);
  G.nueva = !!pagina();
  if (G.nueva) return iniciarNueva(q, visto, sigue);
  if (q.has('accion')) return;   // entra a sumar, crear o copiar: no se cruza
  if (q.has('guia')) abrir();
  else if (!visto) asomar();
}

/* Páginas nuevas: ?guia=1 o la guía que venía abierta arrancan directo; la primera vez, asoma solo en «Tus obras».
   Nunca en la entrada: espera a que la persona entre (body.en-inicio). */
async function iniciarNueva(q, visto, sigue) {
  const pag = pagina();
  if (!q.has('guia') && !sigue && (pag !== 'obras' || visto)) return;
  if (!(await hasta(enInicio, 30 * 60000))) return;
  G.siguio = !!sigue && !q.has('guia');
  if (q.has('guia') || sigue) abrir();
  else asomar();
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', iniciar);
else iniciar();
