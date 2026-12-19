/* Inicio: la primera vista. Sin ?licitacion= en la URL, antes de entrar a una licitación se ven todas las obras como
   tarjetas, cada una con su proceso (cotizaciones → revisión → recomendación → adjudicación → lote) y las alertas de lo
   pendiente de cada integrante de la cuadrilla. Desde aquí también se ejecutan los procesos del selector de la
   cabecera: entrar, sumar una cotización, copiar una licitación o crear una nueva.

   Vive aparte de app.js: usa la misma API (api.js) y los colores de personajes.js, y para «sumar», «copiar» o «crear»
   entra a la licitación con ?accion= y hace el mismo clic que la persona. Las pruebas de tests/web no lo cargan. */
import * as api from './api.js';
import { CUADRILLA, integranteDe, svg } from './personajes.js';
import { frasesDe } from './frases.js';

const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const params = new URLSearchParams(location.search);
const EN_INICIO = !params.has('licitacion');
const OBRA = params.get('obra');   // ?obra=<id>: la ficha de una obra, con un apartado por integrante
const INTRO = 'nb.intro.v1';   // la llegada de la cuadrilla se ve una vez por sesión, al entrar a la plataforma

const REGIONES = { '01': 'Tarapacá', '02': 'Antofagasta', '03': 'Atacama', '04': 'Coquimbo', '05': 'Valparaíso', '06': "O'Higgins",
  '07': 'Maule', '08': 'Biobío', '09': 'La Araucanía', '10': 'Los Lagos', '11': 'Aysén', '12': 'Magallanes', '13': 'Metropolitana',
  '14': 'Los Ríos', '15': 'Arica y Parinacota', '16': 'Ñuble' };
const region = r => REGIONES[r] ? `Región ${REGIONES[r] === 'Metropolitana' ? 'Metropolitana' : 'de ' + REGIONES[r]}` : '';

const ETAPAS = [
  { id: 'recepcion', txt: 'Cotizaciones' },
  { id: 'revision', txt: 'Revisión' },
  { id: 'recomendacion', txt: 'Recomendación' },
  { id: 'adjudicacion', txt: 'Adjudicación' },
  { id: 'lote', txt: 'Lote' }
];

/* La URL de una licitación, con el modo ejemplo si se está en él y, si va, la acción que se ejecuta al entrar. */
function url(id, accion = null) {
  const u = new URL(location.href);
  u.search = '';
  u.searchParams.set('licitacion', id);
  if (api.MOCK) u.searchParams.set('mock', '1');
  if (accion) u.searchParams.set('accion', accion);
  return u.pathname + u.search;
}
function urlFicha(id) {
  const u = new URL(location.href);
  u.search = '';
  u.searchParams.set('obra', id);
  if (api.MOCK) u.searchParams.set('mock', '1');
  return u.pathname + u.search;
}
function urlInicio() {
  const u = new URL(location.href);
  u.search = api.MOCK ? '?mock=1' : '';
  return u.pathname + u.search;
}

/* ---------- datos ---------- */

async function leer(l) {
  let hallazgos = null;
  try { hallazgos = await api.getHallazgos(l.id); } catch { /* sin hallazgos, la tarjeta lo dice */ }
  const pend = (hallazgos || []).filter(h => h.estado === 'pendiente');
  const porQuien = {};
  for (const h of pend) { const c = integranteDe(h); if (c) porQuien[c.id] = (porQuien[c.id] || 0) + 1; }
  const etapa = l.adjudicada ? 'lote'
    : !l.n_cotizaciones ? 'recepcion'
    : pend.length ? 'revision'
    : 'recomendacion';
  return { ...l, hallazgos, pendientes: pend.length, porQuien, etapa };
}

/* ---------- tarjetas ---------- */

function proceso(etapa) {
  const k = ETAPAS.findIndex(e => e.id === etapa);
  return `<ol class="in-proc" aria-label="Proceso: ${esc(ETAPAS[k].txt)}">${ETAPAS.map((e, i) =>
    `<li class="${i < k ? 'hecha' : i === k ? 'ahora' : ''}"${i === k ? ' aria-current="step"' : ''}><i aria-hidden="true"></i>${esc(e.txt)}</li>`).join('')}</ol>`;
}

function alertas(l) {
  /* Lo pendiente de cada integrante, con su color: lo primero que hay que revisar. Cada ficha entra a la licitación. */
  const fichas = CUADRILLA.filter(c => l.porQuien[c.id]).map(c =>
    `<li><a class="in-quien" href="${esc(urlFicha(l.id))}#ap-${c.id}" style="--ac:${c.color};--af:${c.fondo}" title="${esc(c.rol)}"
      aria-label="${esc(c.nombre)}, ${esc(c.rol.toLowerCase())}: ${l.porQuien[c.id]} por revisar"><span class="in-mini" aria-hidden="true">${svg(c.id)}</span>${esc(c.nombre)} <b>${l.porQuien[c.id]}</b></a></li>`);
  const a = [];
  if (l.hallazgos === null) a.push('<li class="in-al">No pude leer sus hallazgos: entra para verlos.</li>');
  if (l.estado === 'vencida' && !l.adjudicada) a.push('<li class="in-al in-ur">Venció el plazo de cotización.</li>');
  else if (l.estado === 'abierta' && l.dias_para_cierre != null)
    a.push(`<li class="in-al${l.dias_para_cierre <= 3 ? ' in-ur' : ''}">${l.dias_para_cierre <= 0 ? 'Cierra hoy' : `Cierra en ${l.dias_para_cierre} ${l.dias_para_cierre === 1 ? 'día' : 'días'}`}.</li>`);
  if (l.invitados_pendientes > 0 && !l.adjudicada)
    a.push(`<li class="in-al">${l.invitados_pendientes === 1 ? 'Falta 1 cotización' : `Faltan ${l.invitados_pendientes} cotizaciones`} por llegar.</li>`);
  if (!l.n_cotizaciones) a.push('<li class="in-al">Sin cotizaciones todavía: suma la primera.</li>');
  if (l.etapa === 'recomendacion') a.push('<li class="in-al">Todo revisado: Dell ya tiene su recomendación.</li>');
  if (l.adjudicada) a.push('<li class="in-al">Adjudicada. Cady puede revisar si la vivienda cabe en el lote.</li>');
  return (fichas.length ? `<p class="in-por">Por revisar</p><ul class="in-fichas">${fichas.join('')}</ul>` : '')
    + (a.length ? `<ul class="in-als">${a.join('')}</ul>` : '');
}

function tarjeta(l) {
  /* La obra es el título; la especialidad (el subcontrato) y el lugar, debajo. */
  const titulo = l.obra || l.nombre;
  const sub = [l.obra ? (l.especialidad || l.nombre) : '', l.comuna, REGIONES[l.region] === l.comuna ? '' : region(l.region)].filter(Boolean).join(' · ');
  const principal = l.adjudicada ? 'Ver el lote con Cady' : l.pendientes ? `Revisar ${l.pendientes} ${l.pendientes === 1 ? 'pendiente' : 'pendientes'}` : !l.n_cotizaciones ? 'Sumar la primera cotización' : 'Ver la recomendación';
  return `<article class="in-card" aria-labelledby="in-${esc(l.id)}">
    <header><h2 id="in-${esc(l.id)}"><a class="in-tit" href="${esc(urlFicha(l.id))}">${esc(titulo)}</a></h2>${l.pendientes ? `<span class="in-badge" aria-label="${l.pendientes} pendientes">${l.pendientes}</span>` : ''}</header>
    <p class="in-lugar">${esc(sub)}${l.ficticio ? ' · <span class="in-fict">ficticia</span>' : ''}</p>
    <p class="in-cifras">${l.n_cotizaciones || 0} ${l.n_cotizaciones === 1 ? 'cotización' : 'cotizaciones'}${l.pendientes ? ` · ${l.pendientes} ${l.pendientes === 1 ? 'decisión te espera' : 'decisiones te esperan'}` : ''}</p>
    ${proceso(l.etapa)}
    ${alertas(l)}
    <div class="in-acc">
      <a class="in-si" href="${esc(urlFicha(l.id))}">Ver la obra →</a>
      <a href="${esc(!l.n_cotizaciones && !l.adjudicada ? url(l.id, 'sumar') : l.pendientes ? urlFicha(l.id) : url(l.id, l.adjudicada ? 'ver-cady' : 'ver-dell'))}">${esc(principal)}</a>
      ${l.n_cotizaciones && !l.adjudicada ? `<a href="${esc(url(l.id, 'sumar'))}">＋ Sumar cotización</a>` : ''}
      ${api.MOCK ? '' : `<a href="${esc(url(l.id, 'copiar'))}">Copiar</a>`}
    </div>
  </article>`;
}

function crearCard(primera) {
  if (api.MOCK || !primera) return '';
  return `<article class="in-card in-nueva"><h2>Una licitación nueva</h2>
    <p>Sube el itemizado del estudio y Uni prepara la licitación para recibir cotizaciones.</p>
    <div class="in-acc"><a class="in-si" href="${esc(url(primera, 'crear'))}">＋ Crear una licitación</a></div></article>`;
}

async function pintar() {
  const v = $('#inicio');
  v.innerHTML = `<div class="in-cab"><h1 tabindex="-1">Tus obras</h1><p class="in-res" role="status">Leyendo las licitaciones…</p></div><div class="in-grid" aria-busy="true"></div>`;
  let ls;
  try { ls = await api.licitaciones(); } catch (e) {
    v.querySelector('.in-res').textContent = `No pude leer las licitaciones. ${e?.message || ''}`;
    return;
  }
  const todas = await Promise.all(ls.map(leer));
  /* Primero lo que espera decisión, después lo que cierra antes y al final lo adjudicado. */
  const peso = l => (l.adjudicada ? 2 : l.pendientes ? 0 : 1);
  todas.sort((a, b) => peso(a) - peso(b) || b.pendientes - a.pendientes || (a.dias_para_cierre ?? 99) - (b.dias_para_cierre ?? 99));
  const total = todas.reduce((s, l) => s + l.pendientes, 0);
  const conPend = todas.filter(l => l.pendientes).length;
  v.querySelector('.in-res').textContent = total
    ? `${total} ${total === 1 ? 'decisión te espera' : 'decisiones te esperan'} en ${conPend} de ${todas.length} ${todas.length === 1 ? 'licitación' : 'licitaciones'}. Empieza por la primera.`
    : `${todas.length} ${todas.length === 1 ? 'licitación' : 'licitaciones'}, nada pendiente por ahora.`;
  const g = v.querySelector('.in-grid');
  g.innerHTML = todas.map(tarjeta).join('') + crearCard(todas[0]?.id);
  g.removeAttribute('aria-busy');
  v.querySelector('h1').focus({ preventScroll: true });
}

/* ---------- ficha de una obra: un apartado por integrante ---------- */

const plural = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;

function apartado(l, c) {
  const pend = (l.hallazgos || []).filter(h => h.estado === 'pendiente' && integranteDe(h)?.id === c.id);
  const todos = l.hallazgos || [];
  let cuerpo, accion, txt;
  if (c.id === 'dell') {
    cuerpo = l.adjudicada ? '<p class="fi-nada">Ya se adjudicó. El ranking y el informe quedan a la vista.</p>'
      : l.pendientes ? `<p class="fi-nada">Recomienda con lo que hay. Cuando resuelvas ${plural(l.pendientes, 'decisión pendiente', 'decisiones pendientes')}, la recomendación queda firme.</p>`
      : '<p class="fi-nada">Todo revisado: su recomendación está lista para que adjudiques.</p>';
    accion = 'ver-dell'; txt = l.adjudicada ? 'Ver la adjudicación' : 'Ver la recomendación y adjudicar';
  } else if (c.id === 'cady') {
    cuerpo = l.adjudicada ? '<p class="fi-nada">Pone la vivienda adjudicada en el lote y revisa la norma.</p>'
      : '<p class="fi-nada">Espera la adjudicación para poner la vivienda en el lote.</p>';
    accion = 'ver-cady'; txt = l.adjudicada ? 'Ver el lote' : 'Ver qué hará';
  } else {
    cuerpo = pend.length
      ? `<ol class="fi-items">${pend.slice(0, 4).map(h => { const f = frasesDe(h, todos);
          return `<li><span class="fi-cod">${esc([f.codigo, h.oferente_corto || h.oferente].filter(Boolean).join(' · '))}</span>${esc(f.titular)}</li>`; }).join('')}</ol>`
        + (pend.length > 4 ? `<p class="fi-mas">y ${plural(pend.length - 4, 'más', 'más')}</p>` : '')
      : '<p class="fi-nada">Nada pendiente.</p>';
    accion = 'ver-' + c.id; txt = pend.length ? `Revisar ${plural(pend.length, 'pendiente', 'pendientes')}` : `Ver a ${c.nombre}`;
  }
  return `<section class="fi-ap" id="ap-${c.id}" style="--ac:${c.color};--af:${c.fondo}" aria-labelledby="fi-${c.id}">
    <header><span class="fi-mono" aria-hidden="true">${svg(c.id)}</span>
      <div><h2 id="fi-${c.id}">${esc(c.nombre)}</h2><p>${esc(c.rol)}</p></div>
      ${pend.length ? `<span class="fi-n" aria-label="${plural(pend.length, 'pendiente', 'pendientes')}">${pend.length}</span>` : ''}</header>
    ${cuerpo}
    <a class="fi-ir" href="${esc(url(l.id, accion))}">${esc(txt)} →</a>
  </section>`;
}

async function pintarFicha(id) {
  const v = $('#inicio');
  v.innerHTML = `<p class="fi-volver"><a href="${esc(urlInicio())}">← Tus obras</a></p><div class="in-cab"><h1 tabindex="-1">Cargando la obra…</h1></div>`;
  let ls;
  try { ls = await api.licitaciones(); } catch (e) { v.querySelector('h1').textContent = `No pude leer la obra. ${e?.message || ''}`; return; }
  const base = ls.find(x => x.id === id);
  if (!base) { v.querySelector('h1').textContent = 'No encontré esa obra.'; return; }
  const l = await leer(base);
  const sub = [l.obra ? (l.especialidad || l.nombre) : '', l.comuna, REGIONES[l.region] === l.comuna ? '' : region(l.region)].filter(Boolean).join(' · ');
  const datos = [
    plural(l.n_cotizaciones || 0, 'cotización', 'cotizaciones'),
    l.pendientes ? plural(l.pendientes, 'decisión te espera', 'decisiones te esperan') : 'nada pendiente',
    l.estado === 'abierta' && l.dias_para_cierre != null ? (l.dias_para_cierre <= 0 ? 'cierra hoy' : `cierra en ${plural(l.dias_para_cierre, 'día', 'días')}`) : '',
    l.invitados_pendientes > 0 && !l.adjudicada ? `${plural(l.invitados_pendientes, 'cotización', 'cotizaciones')} por llegar` : '',
    l.adjudicada ? 'adjudicada' : ''
  ].filter(Boolean);
  v.innerHTML = `<p class="fi-volver"><a href="${esc(urlInicio())}">← Tus obras</a></p>
    <div class="fi-cab"><div><h1 tabindex="-1">${esc(l.obra || l.nombre)}</h1><p class="in-lugar">${esc(sub)}${l.ficticio ? ' · <span class="in-fict">ficticia</span>' : ''}</p>
      <p class="fi-datos">${datos.map(esc).join(' · ')}</p></div>
      <div class="in-acc">${l.n_cotizaciones && !l.adjudicada ? `<a href="${esc(url(l.id, 'sumar'))}">＋ Sumar cotización</a>` : ''}${api.MOCK ? '' : `<a href="${esc(url(l.id, 'copiar'))}">Copiar</a>`}
      <a class="in-si" href="${esc(url(l.id, 'ver-' + (CUADRILLA.find(c => l.porQuien[c.id])?.id || (l.adjudicada ? 'cady' : 'dell'))))}">${l.pendientes ? 'Empezar a revisar' : 'Ir a la recomendación'} →</a></div></div>
    ${proceso(l.etapa)}
    <div class="fi-grid">${CUADRILLA.map(c => apartado(l, c)).join('')}</div>`;
  document.title = `${l.obra || l.nombre} · NextBrick`;
  v.querySelector('h1').focus({ preventScroll: true });
  const ancla = location.hash && v.querySelector(location.hash);
  if (ancla) { ancla.scrollIntoView({ block: 'start' }); ancla.classList.add('fi-foco'); }
}

/* ---------- la llegada de la cuadrilla al entrar ---------- */

/* La animación de llegada (la escena de carga de app.js) se ve al entrar a la plataforma, una vez por sesión; cuando
   la cuadrilla termina, se pasa a la portada. «Saltar» va directo. */
async function intro(mostrar) {
  let vista = false;
  try { vista = !!sessionStorage.getItem(INTRO); } catch { /* sigue */ }
  if (vista) return mostrar();
  try { sessionStorage.setItem(INTRO, '1'); } catch { /* sigue */ }
  document.body.classList.add('en-intro');
  const saltar = document.createElement('button');
  saltar.type = 'button';
  saltar.className = 'in-saltar';
  saltar.textContent = 'Saltar →';
  document.body.append(saltar);
  let hecho = false;
  const fin = () => {
    if (hecho) return;
    hecho = true;
    saltar.remove();
    document.body.classList.add('in-sale');
    setTimeout(() => { document.body.classList.remove('en-intro', 'in-sale'); mostrar(); }, matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 450);
  };
  saltar.addEventListener('click', fin);
  const listo = () => [...document.querySelectorAll('#muelle .m')].some(b => !b.disabled);
  await hasta(listo, 25000);
  await new Promise(r => setTimeout(r, 900));   // que se alcance a leer el último paso
  fin();
}

/* ---------- entrar con una acción (?accion=sumar|crear|copiar) ---------- */

async function hasta(cond, ms = 30000) {
  const fin = Date.now() + ms;
  while (Date.now() < fin) { if (cond()) return true; await new Promise(r => setTimeout(r, 120)); }
  return false;
}

async function ejecutarAccion(accion) {
  document.body.dataset.accion = accion;   // Armando lo mira: no sale sobre sumar, crear o copiar
  const u = new URL(location.href);
  u.searchParams.delete('accion');
  history.replaceState(null, '', u.pathname + u.search);
  const listo = () => [...document.querySelectorAll('#muelle .m')].some(b => !b.disabled);
  if (!(await hasta(listo))) return;
  if (accion.startsWith('ver-')) {   // la ficha de un integrante: entra directo a sus pendientes
    $(`#muelle .m[data-id="${CSS.escape(accion.slice(4))}"]:not([disabled])`)?.click();
    return;
  }
  if (accion === 'sumar') { const b = $('#sumar'); if (b && !b.hidden && !b.disabled) b.click(); return; }
  if (accion === 'crear' || accion === 'copiar') {
    if (!(await hasta(() => $('#licSel'), 8000))) return;
    const sel = $('#licSel');
    sel.dataset.valor = accion === 'crear' ? '+crear' : '+copiar';   // el mismo valor que elige la persona en el selector
    sel.dispatchEvent(new Event('change', { bubbles: true }));
  }
}

/* ---------- arranque ---------- */

function volverAInicio() {
  /* El logo y el nombre llevan a la portada de obras. */
  const marca = document.querySelector('.top > span:first-child');
  const logo = marca?.querySelector('.logo'), nombre = marca?.querySelector('b');
  if (!logo || !nombre || marca.querySelector('.in-home')) return;
  const a = document.createElement('a');
  a.className = 'in-home';
  a.href = urlInicio();
  a.setAttribute('aria-label', 'NextBrick: volver a tus obras');
  logo.before(a);
  a.append(logo, nombre);
}

/* Dentro de una licitación, «← Ficha de la obra» junto a la marca: de la ficha se entra al detalle y se vuelve a ella. */
function volverAFicha() {
  const id = params.get('licitacion');
  const marca = document.querySelector('.top > span:first-child');
  if (!id || !marca || $('#aFicha')) return;
  const a = document.createElement('a');
  a.id = 'aFicha';
  a.href = urlFicha(id);
  a.textContent = '← Ficha de la obra';
  marca.querySelector('#obra')?.before(a);
}

function iniciar() {
  volverAInicio();
  volverAFicha();
  const accion = params.get('accion');
  if (!EN_INICIO) { if (accion) ejecutarAccion(accion); return; }
  const v = document.createElement('main');
  v.id = 'inicio';
  v.className = 'inicio';
  v.setAttribute('aria-label', OBRA ? 'Ficha de la obra' : 'Tus obras');
  $('#escena').after(v);
  const mostrar = () => { document.body.classList.add('en-inicio'); OBRA ? pintarFicha(OBRA) : pintar(); };
  if (OBRA) mostrar(); else intro(mostrar);
}

export const enInicio = () => document.body.classList.contains('en-inicio');

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', iniciar);
else iniciar();
