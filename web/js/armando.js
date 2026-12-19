/* Armando, el guía. Con el botón «Tutorial» (o ?guia=1) presenta a los seis Brickies sobre una obra de verdad: Conjunto
   Los Coigües si está (si no, la obra con más Brickies con pendientes). Es un solo recorrido que cruza páginas: «Tus
   obras» → la ficha → un pendiente real de Uni, Compi, Billi y Archi (el primero de cada uno; si alguno no tiene, lo
   presenta desde su tarjeta de la ficha) → la recomendación de Dell → el lote de Cady → cierre. Cada paso es un titular
   y una frase, dichos por Armando en un globo; camina hasta el sector que explica, lo mira y hace un gesto al llegar.
   Lee los datos de la pantalla (oferente, monto, archivo) para contar el caso que se ve, sin inventar.

   El plan (qué pasos y en qué página) se arma una vez al partir, con la API (solo GET), y queda en sessionStorage con el
   paso actual: así el «3 de 22» no cambia y la guía sigue al pasar de página. Se avanza con →, Espacio, Enter o AvPág y
   se retrocede con ← o RePág, también de una página a otra (hacia atrás queda en el último paso de la anterior); sirve
   con un pasador de diapositivas. Las teclas que llegan mientras cambia la página se guardan y se aplican al llegar, de
   a una. Escape cierra. Es una simulación: Armando no hace clics, no decide, no adjudica ni escribe en la API.

   En «Crear» y «Correos» el botón muestra el guion corto de esa página (GUIONES). La primera vez, en «Tus obras», solo
   ASOMA en una esquina y ofrece el recorrido; si nadie le hace caso, se va solo.

   Armando es un mono 3D como los Brickies (web/js/monos/armando.js, mismo renderer de monos3d.js); si el 3D no está, usa
   su dibujo plano de personajes.js. No tiene pendientes. */

import * as monos from './monos3d.js';
import * as api from './api.js';
import { svg, CUADRILLA, integranteDe } from './personajes.js';

const VISTO = 'nb.armando.visto.v1';
const RECORRE = 'nb.armando.recorrido.v1';   // {obra, plan: [{id, url, b}], i, cola, pos}: el recorrido abierto
const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const espera = ms => new Promise(r => setTimeout(r, ms));
const quieto = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const telefono = () => innerWidth < 700;
const normal = t => String(t ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
const sinPunto = t => String(t || '').replace(/\.+$/, '');
const txt = el => (el?.textContent || '').replace(/\s*[→←]\s*$/, '').replace(/\s+/g, ' ').trim();

/* Tiempos (ms): deben calzar con app.css (#armando). MIRA: lo mínimo que se ve un paso antes de aplicar una tecla
   guardada (si se aprieta → dos veces rápido, el paso del medio alcanza a verse). */
const CAMINA = 700, CAMBIA = 150, ASOMA_SE_VA = 20000, MIRA = 320;

const GESTOS = ['salta', 'si'];
const REVISAN = ['uni', 'compi', 'billi', 'archi'];
const quien = id => CUADRILLA.find(c => c.id === id);
/* «Uni ordena y codifica.»: el nombre y su oficio, como una frase. */
const oficio = c => `${c.nombre} ${c.rol.charAt(0).toLowerCase()}${c.rol.slice(1)}.`;

/* ---------- las páginas (inicio.js) ---------- */

/* Qué página es, por la URL (las mismas reglas de inicio.js). */
function pagina() {
  const q = new URLSearchParams(location.search);
  if (q.has('correos')) return 'correos';
  if (!q.get('obra')) return q.has('crear') ? 'crear' : 'obras';
  if (q.get('p')) return 'pendiente';
  return { recomendacion: 'recomendacion', lote: 'lote' }[q.get('etapa')] || 'ficha';
}
const clave = s => { const q = new URLSearchParams(s); return ['obra', 'p', 'etapa', 'crear', 'correos'].map(k => q.get(k) ?? '-').join('|'); };
const mismaPagina = url => clave(new URL(url, location.href).search) === clave(location.search);
/* Las direcciones de inicio.js (con ?mock=1 si se está en modo ejemplo). */
function url(q = {}) {
  const u = new URL(location.href);
  u.search = ''; u.hash = '';
  if (api.MOCK) u.searchParams.set('mock', '1');
  for (const [k, v] of Object.entries(q)) u.searchParams.set(k, v);
  return u.pathname + u.search;
}

const enInicio = () => document.body.classList.contains('en-inicio') && !document.body.classList.contains('en-intro');
/* La página terminó de cargar: su título ya no dice «Cargando…» y no hay nada leyéndose. */
const paginaLista = () => {
  const h = $('#inicio h1');
  return enInicio() && !!h && !h.textContent.trim().endsWith('…') && !$('#inicio [aria-busy="true"]');
};

/* ---------- lo que dice Armando ---------- */

/* Qué hace cada uno que revisa, en una frase (para presentarlo). */
const HACE = {
  uni: 'Lee cada cotización tal como llega y le pone a cada línea su código. Si viene en UF o con IVA, la lleva a pesos netos.',
  compi: 'Pone lado a lado las cantidades de todos y revisa las condiciones de cada oferta: plazo, validez, anticipo y lo que dejan fuera.',
  billi: 'Compara cada precio con lo que la empresa ya pagó en otras obras, llevado a UF de hoy.',
  archi: 'Recuerda a cada proveedor: cómo cerraron sus contratos anteriores, con aumentos de obra y atrasos.'
};
/* Cómo junta la prueba cada uno (el paso «de dónde lo saca»). */
const PRUEBA = {
  uni: 'Te muestra lo que dice el archivo y cómo lo leyó.',
  compi: 'Te pone la cifra de este oferente junto a la de los demás y a lo que pide el estudio.',
  billi: 'Te pone este precio junto a lo que ya pagaste.',
  archi: 'Te muestra cómo terminó cada contrato anterior con este proveedor.'
};

/* Lo que se ve en la página de un pendiente. */
const rv = {
  suyo: c => txt($('#inicio .rv-lado h2')) === c.nombre && !!$('#inicio .rv-main h1'),
  oferente: () => txt($('#inicio .rv-main .fm-cod')).split(' · ').at(-1) || '',
  /* La primera fuente, corta: el archivo y la fila («cot-b.csv, fila 14»), sin la cita que sigue a los dos puntos. */
  fuente: () => (($('#inicio .rv-main .fm-de')?.textContent || '').replace(/^\s*De dónde lo saqué:\s*/, '').split(' · ')[0] || '').split(':')[0].trim(),
  boton: s => txt($(`#inicio .rv-acc ${s}`))
};
const sinCotizaciones = () => /^0 cotizaci/.test(txt($('#inicio .fi-datos')));
const cita = t => t && t.length <= 90 ? `«${t.replace(/\.$/, '')}»` : 'lo que ves aquí';

/* Lo que se ve en el ranking de Dell: cada fila con su nombre, puesto y montos. */
function ranking() {
  return $$('#inicio .rc-rk > li').map(li => {
    const m = li.querySelector('.rc-m'), s = m?.querySelector('s');
    return {
      nombre: txt(li.querySelector('.rc-n b')), pos: Number(txt(li.querySelector('.rc-p'))) || 0,
      porPrecio: Number((txt(li.querySelector('.rc-n small')).match(/era (\d+)\.º por precio/) || [])[1]) || 0,
      tachado: txt(s), monto: s ? txt(m).replace(txt(s), '').trim() : txt(m)
    };
  });
}

/* Los pasos. Cada uno: buscar() los elementos que se iluminan (si no están, el paso sale igual, sin iluminar nada),
   titulo y texto (texto o función que lee la pantalla). Los de un Brickie se arman con su ficha (c). */
const PASOS = {
  hola: (c, R) => ({ saludo: true, titulo: 'Hola, soy Armando.',
    texto: R?.obra ? `Te presento a los seis Brickies trabajando en una obra de verdad: ${R.obra.nombre}. Cada uno hace una sola cosa, y tú decides.`
      : 'Te presento a los seis Brickies. Cada uno hace una sola cosa, y tú decides.' }),
  sinobras: () => ({ titulo: 'Todavía no hay obras.',
    texto: 'Cuando tengas una con cotizaciones, te muestro a cada Brickie trabajando en ella.' }),
  obra: (c, R) => {
    const fila = () => $(`#inicio .in-obra[data-obra="${CSS.escape(R.obra.id)}"]`);
    return { buscar: () => [fila()], titulo: () => `${txt(fila()?.querySelector('.in-tit')) || R.obra.nombre}.`,
      texto: () => {
        const f = fila(), n = txt(f?.querySelector('.in-cifras'));
        return [!n ? '' : /^0\b/.test(n) ? 'Todavía no tiene cotizaciones.' : `Tiene ${n}.`,
          f?.querySelector('.in-quienes') ? 'Cada mono es un Brickie con lo que dejó para que decidas.' : '', 'Entremos.'].filter(Boolean).join(' ');
      } };
  },
  linea: () => ({ buscar: () => [$('#inicio .fi-cab h1'), $('#inicio .fi-datos'), $('#inicio .in-linea')], titulo: 'Esta es su ficha.',
    texto: () => { const d = txt($('#inicio .fi-datos'));
      return `${sinCotizaciones() ? 'Todavía no tiene cotizaciones. ' : d ? `${d.charAt(0).toUpperCase()}${d.slice(1)}. ` : ''}La línea dice en qué va: cotizaciones, revisión, recomendación, adjudicación y lote.`; } }),
  equipo: () => ({ buscar: () => [$('#inicio .fi-grid')], titulo: 'Seis Brickies, seis oficios.',
    texto: 'Uni, Compi, Billi y Archi revisan cada cotización. Dell junta lo que encontraron y recomienda. Cady revisa el lote. Uno por uno.' }),
  /* Un Brickie sin pendientes: desde su tarjeta de la ficha. */
  tarjeta: c => ({ buscar: () => [$(`#inicio #ap-${c.id}`)], titulo: oficio(c),
    texto: () => `${HACE[c.id]} ${sinCotizaciones() ? 'Aquí espera la primera cotización.'
      : /ya decidiste/i.test(txt($(`#inicio #ap-${c.id} .fi-nada`))) ? 'En esta obra, lo que encontró ya lo decidiste tú.' : 'En esta obra no dejó nada por decidir.'}` }),
  /* Un Brickie con pendientes: su primer pendiente, en tres pasos. */
  hace: c => ({ buscar: () => rv.suyo(c) ? $$('#inicio :is(.rv-lado > header, .rv-main .fm-cod, .rv-main h1, .rv-main .rv-det)') : [$('#inicio .rv-lado')],
    titulo: oficio(c),
    texto: () => rv.suyo(c) ? `${HACE[c.id]} Mira lo que encontró en la oferta de ${sinPunto(rv.oferente())}.`
      : `${HACE[c.id]} Lo que había encontrado aquí ya está resuelto.` }),
  fuente: c => ({ buscar: () => rv.suyo(c) ? $$('#inicio .rv-main :is(.rv-ev, .fm-de)') : [],
    titulo: 'De dónde lo saca.',
    texto: () => { const f = rv.suyo(c) && rv.fuente();
      return `${PRUEBA[c.id]} ${f ? `Y debajo, la fuente: ${f}.` : 'Y debajo, de dónde lo sacó.'} No inventa nada.`; } }),
  decide: c => ({ buscar: () => rv.suyo(c) ? [$('#inicio .rv-acc:not([hidden])')] : [],
    titulo: () => rv.suyo(c) && $('#inicio .rv-acc [data-d]') ? 'Y aquí decides tú.' : 'Esto ya lo decidiste.',
    texto: () => {
      if (!rv.suyo(c) || !$('#inicio .rv-acc [data-d]')) return `${c.nombre} avisa y muestra la prueba; la decisión es de la persona.`;
      const ops = [rv.boton('[data-d=confirmar]'), rv.boton('[data-d=descartar]'), rv.boton('[data-mn=abrir]')].filter(Boolean).map(t => `«${t}»`);
      const lista = ops.length > 1 ? `${ops.slice(0, -1).join(', ')} o ${ops.at(-1)}` : ops[0];
      return `${lista}${$('#inicio .rv-acc [data-r=consulta]') ? ', o le preguntas al oferente' : ''}. ${c.nombre} avisa y muestra la prueba; no decide ni le escribe a nadie.`;
    } }),
  dell: () => ({ buscar: () => [$('#inicio .rc-caja:not(.rc-lat) .rc-banda'), $('#inicio #rcT'), $('#inicio .rc-caja:not(.rc-lat) .rc-c > .rv-det')],
    titulo: oficio(quien('dell')),
    texto: () => { const uno = ranking().find(o => o.pos === 1)?.nombre;
      return `Junta lo que encontraron los otros cuatro y ordena las ofertas con el criterio del mandante.${uno ? ` Aquí recomienda ${sinPunto(uno)}.` : ' Cuando haya ofertas, te recomienda una.'}`; } }),
  barata: () => ({ buscar: () => [$('#inicio .rc-rk')], titulo: 'La más barata no siempre gana.',
    texto: () => {
      const rk = ranking();
      if (!rk.length) return 'Todavía no hay ofertas que ordenar. Cuando lleguen, aquí ves el puesto de cada una y por qué.';
      if (rk.length < 2) return 'Con una sola oferta no hay con quién comparar. Cuando lleguen más, aquí las ves ordenadas.';
      const b = rk.find(o => o.porPrecio === 1) || rk.find(o => o.pos === 1);
      if (b.pos === 1) return `Aquí la más barata, ${sinPunto(b.nombre)}, también queda primera. El puntaje junta precio, cantidades, condiciones e historial.`;
      return `${sinPunto(b.nombre)} era la más barata, pero queda ${b.pos}.ª.${b.tachado ? ` Compi vio que cubicó menos: con la cantidad completa pasa de ${b.tachado} a ${b.monto}.` : ''} Cada puesto viene explicado.`;
    } }),
  criterio: () => ({ buscar: () => [$('#inicio .rc-caja:not(.rc-lat) .rc-crit')], titulo: 'Tú eliges qué pesa más.',
    texto: () => { const ps = $$('#inicio .rc-crit [data-preset]').map(b => `«${txt(b)}»`);
      return `${ps.length ? `${ps.slice(0, -1).join(', ')} o ${ps.at(-1)}: ` : ''}si cambias el criterio, Dell vuelve a ordenar y te explica por qué.`; } }),
  adjudica: () => ({ buscar: () => [$('#inicio #adjudicar')],
    titulo: () => $('#inicio #adjudicar .rc-adj') || !$('#inicio #adjudicar a[href*="etapa=lote"]') ? 'Adjudicar es cosa tuya.' : 'Adjudicaste tú.',
    texto: () => $('#inicio #adjudicar .rc-adj') ? 'Eliges el oferente y confirmas. Ni Dell ni nadie adjudica por ti.'
      : $('#inicio #adjudicar a[href*="etapa=lote"]') ? 'Quedó a tu nombre. Ni Dell ni nadie adjudica por ti.'
      : 'Cuando haya ofertas, eliges una y confirmas. Ni Dell ni nadie adjudica por ti.' }),
  /* Cady sin adjudicar: lo que hará. Adjudicada: el lote, la norma y el DXF. */
  cady: () => ({ buscar: () => $('#inicio .lt-plano') ? [$('#inicio .rc-c > h1'), $('#inicio .lt-plano')] : [$('#inicio .rc .rc-caja:last-child')],
    titulo: oficio(quien('cady')),
    texto: () => $('#inicio .lt-plano') ? `Pone la vivienda del proyecto en su lote y revisa el plan regulador y la norma. Arriba te dice si cabe: ${cita(txt($('#inicio .rc-c > h1')))}.`
      : 'Después de adjudicar, revisa la vivienda del proyecto en su lote: plan regulador, OGUC y aprobación Minvu. No la mueve: te marca lo que falta y te deja el plano en DXF.' }),
  norma: () => ({ buscar: () => [$('#inicio .lt-dos')], titulo: 'Lo que hay que confirmar.',
    texto: 'Lo que no cumple sale primero, con la norma de donde viene. Al lado, lo que el lote le pide a la vivienda.' }),
  dxf: () => ({ buscar: () => [$('#inicio .rc-c > .fm-acc a[download]')], titulo: 'Y te lo llevas en DXF.',
    texto: 'Lo abres en AutoCAD con la vivienda en su lote.' }),
  fin: () => ({ buscar: () => [$('#armandoBtn')], titulo: 'Esos son los seis Brickies.',
    texto: 'Uni ordena, Compi y Billi comparan, Archi recuerda, Dell recomienda y Cady revisa el lote. Tú decides. Si me necesitas, estoy aquí arriba.' }),

  /* Los guiones cortos de «Crear» y «Correos». */
  partir: () => ({ buscar: () => [$('#inicio .cr-modo')], titulo: 'Partes de un itemizado o de otra obra.',
    texto: 'Si se parece a una que ya tienes, la copias y te ahorras el itemizado.' }),
  campos: () => ({ buscar: () => [$('#inicio #crForm')], titulo: 'Uni ordena el itemizado.',
    texto: 'Le pone a cada línea su código. Al crearla, te llevo a su ficha para sumar la primera cotización.' }),
  correos: () => ({ buscar: () => [$('#inicio .bj-lista') || $('#inicio #bLista')], titulo: 'Lo que llega por correo.',
    texto: 'Uni suma sola las cotizaciones que traen el código de la obra en el asunto. Las que no, te pregunta a cuál van.' }),
  asignar: () => ({ buscar: () => [$('#inicio .bj-c.pide')], titulo: 'Tú le dices a cuál va.',
    texto: 'Con «Asignar» eliges la licitación y el oferente; Uni la lee y los Brickies la revisan.' })
};
const GUIONES = { crear: ['partir', 'campos'], correos: ['correos', 'asignar'] };

/* ---------- el plan del recorrido ---------- */

/* La obra del recorrido: Conjunto Los Coigües; si no está (modo ejemplo, otro backend), la que tiene más Brickies con
   pendientes. Devuelve la obra y el primer pendiente de cada Brickie (en el orden de inicio.js). */
async function laObra() {
  const ls = await api.licitaciones().catch(() => []);
  const primeros = hs => {
    const m = {};
    for (const h of hs || []) if (h.estado === 'pendiente') { const c = integranteDe(h); if (c && !m[c.id]) m[c.id] = h.id; }
    return m;
  };
  const leer = l => api.getHallazgos(l.id).then(hs => ({ l, p: primeros(hs) }), () => ({ l, p: {} }));
  const coig = ls.filter(l => /coig/.test(normal(`${l.obra || ''} ${l.nombre || ''}`)));
  const cand = await Promise.all((coig.length ? coig : ls.slice(0, 40)).map(leer));
  const puntos = x => Object.keys(x.p).length * 1000 + (x.l.n_cotizaciones || 0);
  return cand.sort((a, b) => puntos(b) - puntos(a))[0] || null;
}

async function armarPlan() {
  const x = await laObra(), o = url();
  if (!x) return { obra: null, plan: [{ id: 'hola', url: o }, { id: 'sinobras', url: o }] };
  const id = x.l.id, f = url({ obra: id }), rc = url({ obra: id, etapa: 'recomendacion' }), lt = url({ obra: id, etapa: 'lote' });
  const plan = [{ id: 'hola', url: o }, { id: 'obra', url: o }, { id: 'linea', url: f }, { id: 'equipo', url: f }];
  for (const b of REVISAN) {
    const hid = x.p[b];
    if (!hid) { plan.push({ id: 'tarjeta', b, url: f }); continue; }
    const u = url({ obra: id, p: hid });
    plan.push({ id: 'hace', b, url: u }, { id: 'fuente', b, url: u }, { id: 'decide', b, url: u });
  }
  plan.push(...['dell', 'barata', 'criterio', 'adjudica'].map(p => ({ id: p, url: rc })));
  plan.push(...(x.l.adjudicada ? ['cady', 'norma', 'dxf'] : ['cady']).map(p => ({ id: p, url: lt })));
  plan.push({ id: 'fin', url: lt });
  return { obra: { id, nombre: x.l.obra || x.l.nombre }, plan };
}

function leerR() { try { return JSON.parse(sessionStorage.getItem(RECORRE)) || null; } catch { return null; } }
function guardarR() {
  try { G.R ? sessionStorage.setItem(RECORRE, JSON.stringify({ ...G.R, i: G.i, cola: G.cola, pos: G.pos })) : sessionStorage.removeItem(RECORRE); }
  catch { /* sin almacenamiento, la guía no sigue al cambiar de página */ }
}

/* modo: null (cerrado), 'asoma' (ofrece la guía en una esquina) o 'guia' (el recorrido o un guion corto).
   R: el recorrido (null en un guion corto). plan: los pasos. ocupado: mostrando un paso o cambiando de página (las
   teclas se guardan en cola). */
const G = { modo: null, i: 0, R: null, plan: [], cola: 0, ocupado: false, esperando: false, foco: null, pidiendo: 0,
  mono: null, pos: null, gesto: 0, reloj: 0, chao: 0, asomaT: 0 };

const paso = e => PASOS[e.id](quien(e.b), G.R);

/* ---------- lo que hay en pantalla ---------- */

const visible = el => !!el && !el.closest('[hidden]') && el.getClientRects().length > 0;
const objetivos = p => (p.buscar ? p.buscar() : []).filter(visible);

async function hasta(cond, ms = 3000) {
  const fin = Date.now() + ms;
  while (Date.now() < fin) { if (cond()) return true; await espera(80); }
  return cond();
}

/* El rectángulo del sector (lo que vive dentro de #inicio, que hace scroll, se recorta a lo visible). */
function sector(p) {
  const els = objetivos(p);
  if (!els.length) return null;
  const W = innerWidth, H = innerHeight, pad = 8;
  const rs = els.map(e => {
    const q = e.getBoundingClientRect(), c = e.closest('#inicio')?.getBoundingClientRect();
    return c ? { left: q.left, right: q.right, top: Math.max(q.top, c.top), bottom: Math.min(q.bottom, c.bottom) } : q;
  });
  const x1 = Math.max(4, Math.min(...rs.map(q => q.left)) - pad), y1 = Math.max(4, Math.min(...rs.map(q => q.top)) - pad);
  const x2 = Math.min(W - 4, Math.max(...rs.map(q => q.right)) + pad), y2 = Math.min(H - 4, Math.max(...rs.map(q => q.bottom)) + pad);
  if (x2 - x1 < 8 || y2 - y1 < 8) return null;
  return { x: x1, y: y1, w: x2 - x1, h: y2 - y1 };
}

/* Deja el sector a la vista dentro de #inicio: si cabe, centrado (queda aire para Armando y el globo); si no, desde
   arriba. Si ya se ve entero, no se mueve. */
function encuadrar(els) {
  const cont = $('#inicio');
  els = els.filter(e => cont?.contains(e));
  if (!els.length) return;
  const rs = els.map(e => e.getBoundingClientRect()), c = cont.getBoundingClientRect();
  const arriba = Math.min(...rs.map(r => r.top)), abajo = Math.max(...rs.map(r => r.bottom));
  const v0 = Math.max(c.top, 0), v1 = Math.min(c.bottom, innerHeight), alto = v1 - v0, h = abajo - arriba;
  if (arriba >= v0 + 8 && abajo <= v1 - 8 && h <= alto * 0.75) return;
  const d = h <= alto * 0.6 ? arriba + h / 2 - (v0 + alto * 0.45) : arriba - v0 - 16;
  if (Math.abs(d) > 4) cont.scrollBy({ top: d, behavior: quieto() ? 'auto' : 'smooth' });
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
    if (a === 'sig') mover(+1);
    else if (a === 'ant') mover(-1);
    else if (a === 'fin') cerrar();
    else if (a === 'guia') empezar(1);
    else if (G.modo === 'guia' && !e.target.closest('.arm-globo')) mover(+1);   // clic en lo oscuro: sigue
    else if (G.modo === 'asoma' && e.target.closest('.arm-yo')) empezar(1);     // clic en Armando: acepta
  });
  v.addEventListener('keydown', e => {
    if (G.modo === 'asoma' && e.key === 'Escape') { e.preventDefault(); cerrar(); }
  });
  return v;
}

/* Armando en 3D (el mismo renderer de los Brickies) o, si no hay, su dibujo plano. */
async function montarMono() {
  const caja = $('#armando .arm-mono');
  if (G.mono || caja.firstChild) return;
  caja.innerHTML = svg('armando');
  let ok = false;
  try { ok = await Promise.race([monos.preparar(), espera(3000).then(() => false)]); } catch { ok = false; }
  if (!ok || !G.modo || G.mono) return;
  try { G.mono = monos.montar(caja, 'armando', { guia: true }); } catch (e) { console.warn('Armando sigue en plano.', e); G.mono = null; }
  if (!G.mono) caja.innerHTML = svg('armando');
}

const mono = (f, ...a) => { try { G.mono?.[f]?.(...a); } catch (e) { console.warn(e); } };

function globoHTML(p, n, total) {
  const primero = n === 1 && p.saludo, ultimo = n === total;
  const val = x => typeof x === 'function' ? x() : x;
  return `<div class="arm-cab"><b>Armando</b>${total > 1 ? `<span class="arm-n" aria-label="Paso ${n} de ${total}">${n} de ${total}</span>` : ''}</div>
    <h2 id="armT" tabindex="-1">${esc(val(p.titulo))}</h2>
    <p id="armX">${esc(val(p.texto))}</p>
    <div class="arm-pie">
      ${ultimo ? '<span class="arm-hueco"></span>' : `<button type="button" class="arm-salto" data-arm="fin">${primero ? 'Ahora no' : 'Salir'}</button>`}
      ${n > 1 ? '<button type="button" class="arm-ant" data-arm="ant" aria-label="Paso anterior">←</button>' : ''}
      <button type="button" class="arm-si" data-arm="${ultimo ? 'fin' : 'sig'}">${primero ? 'Vamos →' : ultimo ? 'Terminar' : 'Siguiente →'}</button>
    </div>`;
}

const asomaHTML = () => `<h2 id="armT" tabindex="-1">Hola, soy Armando.</h2>
    <p id="armX">¿Te presento a los seis Brickies con una obra de verdad?</p>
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
   no tapar aunque estén a oscuras. */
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

  if (G.modo === 'asoma') {   // abajo a la izquierda
    const A = tel ? 76 : 112;
    v.style.setProperty('--a', `${A}px`);
    b.style.width = `${Math.min(250, W - 2 * M - A - 6)}px`;
    const piso = H - M;
    const ax = M, ay = piso - A, bw = b.offsetWidth, bh = b.offsetHeight;
    const bx = ax + A + 6, by = Math.max(M, piso - bh);
    b.className = 'arm-globo cola-izq' + (b.classList.contains('cambia') ? ' cambia' : '');
    Object.assign(b.style, { left: `${bx}px`, top: `${by}px` });
    b.style.setProperty('--cola', `${Math.max(18, Math.min(bh - 18, ay + A * 0.36 - by))}px`);
    caminar(ax, ay, { gesto: false });
    mono('mirar', ax + A + 200, ay - 80);
    return;
  }

  const e = G.plan[G.i];
  if (!e) return;
  const p = paso(e), r = p.buscar ? sector(p) : null;
  Object.assign(f.style, r
    ? { left: `${r.x}px`, top: `${r.y}px`, width: `${r.w}px`, height: `${r.h}px` }
    : { left: `${W / 2}px`, top: `${H / 2}px`, width: '0px', height: '0px' });
  v.classList.toggle('sin-sector', !r);

  const A = tel ? 92 : H < 820 ? 140 : W >= 1600 ? 200 : 176;   // proyectado a 1280×720 cabe; a 1920×1080, más grande
  v.style.setProperty('--a', `${A}px`);
  b.style.width = `${tel ? W - 2 * M - A - 6 : W >= 1600 ? 420 : 350}px`;
  const bw = b.offsetWidth, bh = b.offsetHeight;
  const l = lugar(r, A, bw, bh);
  if (!l) return;
  const cambia = b.classList.contains('cambia');
  b.className = `arm-globo cola-${l.f.cola}` + (cambia ? ' cambia' : '');
  Object.assign(b.style, { left: `${Math.round(l.b.x)}px`, top: `${Math.round(l.b.y)}px` });
  b.style.setProperty('--cola', `${Math.round(l.f.cola === 'abajo' ? l.a.x + A / 2 - l.b.x : l.a.y + A * 0.36 - l.b.y)}px`);
  caminar(l.a.x, l.a.y, { gesto });
  if (r) mono('mirar', r.x + r.w / 2, r.y + r.h / 2); else mono('mirar');
}

/* ---------- el recorrido ---------- */

/* Muestra el paso i. Si es de otra página, va para allá (la guía sigue al llegar). */
async function mostrar(i) {
  const e = G.plan[i];
  if (!e) return;
  if (!mismaPagina(e.url)) return navegar(i);
  const pedido = ++G.pidiendo;
  G.ocupado = true;
  G.i = i;
  guardarR();
  const v = capa(), b = v.querySelector('.arm-globo'), p = paso(e);
  b.classList.add('cambia');
  /* La página puede seguir pintando lo que se explica (el ranking, el plano): se espera un poco. */
  if (p.buscar) await hasta(() => objetivos(p).length > 0, 1500);
  if (pedido !== G.pidiendo || G.modo !== 'guia') return;
  encuadrar(objetivos(p));
  await espera(quieto() ? 0 : CAMBIA);
  if (pedido !== G.pidiendo || G.modo !== 'guia') return;
  b.setAttribute('aria-modal', 'true');
  b.innerHTML = globoHTML(p, i + 1, G.plan.length);
  ubicar({ gesto: true });
  requestAnimationFrame(() => b.classList.remove('cambia'));
  b.querySelector('#armT').focus({ preventScroll: true });
  /* Lo que se apretó mientras tanto, de a una tecla, cuando el paso ya se vio. */
  setTimeout(() => {
    if (pedido !== G.pidiendo || G.modo !== 'guia') return;
    G.ocupado = false;
    if (G.cola) { const d = Math.sign(G.cola); G.cola -= d; mover(d); }
  }, quieto() ? 0 : MIRA);
}

/* → / ←: un paso. Si se está mostrando otro o cambiando de página, la tecla queda guardada (hasta 3). */
function mover(d) {
  if (G.esperando || (G.modo === 'guia' && G.ocupado)) {
    G.cola = Math.max(-3, Math.min(3, G.cola + d));
    if (G.R && G.navegando) guardarR();
    return;
  }
  if (G.modo !== 'guia') return;
  const j = G.i + d;
  if (j < 0) return;
  if (j >= G.plan.length) return cerrar();
  mostrar(j);
}

/* Cambiar de página con la guía abierta: el paso queda guardado y la guía sigue allá. Es solo navegar (lo mismo que
   tocar el enlace); nada se decide ni se manda. */
function navegar(i) {
  if (!G.R) return cerrar();
  G.pidiendo++;
  G.i = i;
  G.ocupado = G.navegando = true;
  guardarR();
  mono('reaccionar', 'si');
  location.href = G.plan[i].url;
}

function teclas(e) {
  if (G.modo !== 'guia' && !G.esperando) return;
  if (e.target.closest?.('input, textarea, select, [contenteditable=""], [contenteditable="true"]')) return;
  if (e.altKey || e.ctrlKey || e.metaKey) return;
  const enBoton = !!e.target.closest?.('#armando button');
  if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); cerrar(); return; }
  const d = { ArrowRight: 1, PageDown: 1, ArrowLeft: -1, PageUp: -1 }[e.key]
    ?? ((e.key === 'Enter' || e.key === ' ') && !enBoton ? 1 : 0);   // en un botón del globo, Enter y Espacio lo aprietan
  if (d) {
    e.preventDefault(); e.stopPropagation();
    if (!e.repeat) mover(d);
    return;
  }
  if (e.key === 'Tab' && G.modo === 'guia') {   // el foco no sale del globo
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

/* Abre la guía con un plan y la muestra desde el paso i. desde: dónde estaba Armando en la página anterior (camina
   desde ahí). */
async function abrirGuia(i, desde = null) {
  if (G.modo !== 'guia') G.foco = document.activeElement;
  const v = activar('guia');
  document.body.classList.add('con-armando');
  montarMono();   // el 3D llega cuando esté; mientras, su dibujo plano
  if (desde && !quieto()) {
    const yo = v.querySelector('.arm-yo');
    yo.style.transform = `translate(${Math.round(desde.x)}px, ${Math.round(desde.y)}px)`;
    void yo.offsetWidth;
    G.pos = desde;
  }
  G.esperando = false;
  await mostrar(i);
}

/* El botón «Tutorial», ?guia=1 o «Muéstrame» de la esquina. En «Crear» y «Correos», el guion corto de esa página; en
   las demás, el recorrido de los seis Brickies, que parte en «Tus obras». desde: 0 con saludo, 1 sin él. */
async function empezar(desde = 0) {
  if (G.modo === 'guia' || G.esperando) return;
  const venia = G.modo === 'asoma';
  const corto = GUIONES[pagina()];
  if (corto) {
    if (!venia) await hasta(paginaLista, 30000);
    if (G.modo === 'guia') return;
    G.R = null;
    G.plan = corto.map(id => ({ id, url: location.pathname + location.search }));
    G.cola = 0;
    return abrirGuia(0);
  }
  G.esperando = true;   // mientras se arma el plan, las teclas se guardan
  G.cola = 0;
  clearTimeout(G.asomaT);
  let R;
  try { R = await armarPlan(); } catch (e) { console.warn('Armando no pudo armar el recorrido.', e); G.esperando = false; return; }
  if (!G.esperando) return;   // se cerró mientras tanto
  G.R = R;
  G.plan = R.plan;
  const i = Math.min(desde, G.plan.length - 1);
  if (!mismaPagina(G.plan[i].url)) { G.esperando = false; G.modo = 'guia'; return navegar(i); }
  await hasta(paginaLista, 30000);
  if (!G.esperando) return;
  await abrirGuia(i);
}

export const abrir = () => empezar(0);

/* Al llegar a una página con el recorrido abierto: sigue en el paso guardado. Si la página no es la de ese paso (se
   volvió con «atrás», p. ej.), busca el paso más cercano de esta página; si no hay, el recorrido se cierra. */
async function seguirRecorrido(R) {
  G.esperando = true;
  G.R = R; G.plan = R.plan || []; G.cola = R.cola || 0;
  let i = R.i ?? 0;
  if (!G.plan[i] || !mismaPagina(G.plan[i].url)) {
    const ks = G.plan.map((e, k) => (mismaPagina(e.url) ? k : -1)).filter(k => k >= 0);
    if (!ks.length) { G.esperando = false; G.R = null; try { sessionStorage.removeItem(RECORRE); } catch { /* sigue */ } return; }
    i = ks.reduce((a, k) => (Math.abs(k - i) < Math.abs(a - i) ? k : a));
  }
  await hasta(paginaLista, 30000);
  if (!G.esperando) return;
  await abrirGuia(i, R.pos);
}

/* La primera vez: asoma en la esquina y ofrece la guía, sin tapar nada. */
async function asomar() {
  await hasta(paginaLista, 30000);
  await espera(900);
  if (G.modo || G.esperando || !enInicio()) return;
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
  G.esperando = false;
  if (!G.modo) {   // aún no se mostraba (cargando la página o armando el plan): solo se olvida el recorrido
    G.R = null; G.cola = 0;
    try { sessionStorage.removeItem(RECORRE); } catch { /* sigue */ }
    return;
  }
  const eraGuia = G.modo === 'guia';
  G.modo = null;
  G.R = null; G.cola = 0; G.ocupado = false; G.navegando = false;
  try { sessionStorage.removeItem(RECORRE); } catch { /* sigue */ }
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
  b.setAttribute('aria-label', 'Tutorial: Armando te presenta a los seis Brickies');
  b.innerHTML = `<span class="arm-mini" aria-hidden="true">${svg('armando')}</span>Tutorial`;
  b.addEventListener('click', abrir);
  $('.top > span:last-child')?.append(b);
  /* Con el 3D listo, el botón lleva su retrato. */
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
/* Volver con «atrás» desde la caché del navegador deja la página como estaba al irse: se recarga para seguir bien. */
addEventListener('pageshow', e => { if (e.persisted && G.navegando) location.reload(); });

function iniciar() {
  boton();
  let visto = null, R = null;
  try { visto = localStorage.getItem(VISTO); } catch { /* sigue */ }
  R = leerR();
  const q = new URLSearchParams(location.search);
  if (R && !q.has('guia')) G.esperando = true;   // desde ya: las teclas que lleguen mientras carga se guardan
  iniciarEn(q, visto, R);
}

/* ?guia=1 arranca el recorrido desde el saludo; un recorrido abierto sigue donde iba; la primera vez, asoma solo en
   «Tus obras». Nunca en la entrada: espera a que la persona entre (body.en-inicio). */
async function iniciarEn(q, visto, R) {
  const pag = pagina();
  if (!q.has('guia') && !R && (pag !== 'obras' || visto)) return;
  if (!(await hasta(enInicio, 30 * 60000))) { G.esperando = false; return; }
  if (q.has('guia')) { G.esperando = false; return abrir(); }
  if (R) return seguirRecorrido(R);
  asomar();
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', iniciar);
else iniciar();
