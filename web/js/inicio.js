/* Inicio: la primera vista. Sin ?licitacion= en la URL, antes de entrar a una licitación se ven todas las obras como
   tarjetas, cada una con su proceso (cotizaciones → revisión → recomendación → adjudicación → lote) y las alertas de lo
   pendiente de cada integrante de la cuadrilla. Desde aquí también se ejecutan los procesos del selector de la
   cabecera: entrar, sumar una cotización, copiar una licitación o crear una nueva.

   Vive aparte de app.js: usa la misma API (api.js) y los colores de personajes.js, y para «sumar», «copiar» o «crear»
   entra a la licitación con ?accion= y hace el mismo clic que la persona. Las pruebas de tests/web no lo cargan. */
import * as api from './api.js';
import { CUADRILLA, integranteDe, svg } from './personajes.js';
import { frasesDe } from './frases.js';
import { evidencia, deDonde } from './evidencia.js';
import * as monos3d from './monos3d.js';

const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const params = new URLSearchParams(location.search);
const EN_INICIO = !params.has('licitacion');
const OBRA = params.get('obra');   // ?obra=<id>: la ficha de una obra, con un apartado por integrante
const SESION = 'nb.sesion.v1';   // {nombre, empresa}: la sesión de la demo (sin contraseña), en este navegador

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
      ? `<ul class="fi-items">${pend.slice(0, 4).map(h => { const f = frasesDe(h, todos);
          return `<li><button type="button" class="fi-item" data-h="${esc(h.id)}"><span class="fi-cod">${esc([f.codigo, h.oferente_corto || h.oferente].filter(Boolean).join(' · '))}</span>${esc(f.titular)}</button></li>`; }).join('')}</ul>`
        + (pend.length > 4 ? `<p class="fi-mas">y ${plural(pend.length - 4, 'más', 'más')}</p>` : '')
      : '<p class="fi-nada">Nada pendiente.</p>';
    accion = 'ver-' + c.id; txt = pend.length ? `Revisar ${plural(pend.length, 'pendiente', 'pendientes')}` : `Ver a ${c.nombre}`;
  }
  return `<section class="fi-ap" id="ap-${c.id}" style="--ac:${c.color};--af:${c.fondo}" aria-labelledby="fi-${c.id}">
    <header><span class="fi-mono" aria-hidden="true">${svg(c.id)}</span>
      <div><h2 id="fi-${c.id}">${esc(c.nombre)}</h2><p>${esc(c.rol)}</p></div>
      ${pend.length ? `<span class="fi-n" aria-label="${plural(pend.length, 'pendiente', 'pendientes')}">${pend.length}</span>` : ''}</header>
    ${cuerpo}
    ${pend.length ? `<button type="button" class="fi-ir" data-h="${esc(pend[0].id)}">${esc(txt)} →</button>`
      : `<a class="fi-ir" href="${esc(url(l.id, accion))}">${esc(txt)} →</a>`}
  </section>`;
}

let FICHA = null;

async function pintarFicha(id, repintar = false) {
  const v = $('#inicio');
  if (!repintar) v.innerHTML = `<p class="fi-volver"><a href="${esc(urlInicio())}">← Tus obras</a></p><div class="in-cab"><h1 tabindex="-1">Cargando la obra…</h1></div>`;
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
      ${l.pendientes ? `<button type="button" class="in-si" data-h="${esc(cola(l)[0].id)}">Empezar a revisar →</button>`
        : `<a class="in-si" href="${esc(url(l.id, l.adjudicada ? 'ver-cady' : 'ver-dell'))}">${l.adjudicada ? 'Ver el lote' : 'Ir a la recomendación'} →</a>`}</div></div>
    ${proceso(l.etapa)}
    <div class="fi-grid">${CUADRILLA.map(c => apartado(l, c)).join('')}</div>`;
  document.title = `${l.obra || l.nombre} · NextBrick`;
  v.querySelectorAll('[data-h]').forEach(b => b.addEventListener('click', () => abrirModal(l, b.dataset.h)));
  FICHA = l;
  if (repintar) return;
  v.querySelector('h1').focus({ preventScroll: true });
  const ancla = location.hash && v.querySelector(location.hash);
  if (ancla) { ancla.scrollIntoView({ block: 'start' }); ancla.classList.add('fi-foco'); }
}

/* ---------- el modal: lo que debes aprobar ---------- */

/* Los pendientes de la obra en el orden de la cuadrilla (Uni, Compi, Billi, Archi). */
const cola = l => CUADRILLA.flatMap(c => (l.hallazgos || []).filter(h => h.estado === 'pendiente' && integranteDe(h)?.id === c.id));

/* Se decide sin salir de la ficha: la frase, la evidencia y de dónde sale, con los mismos botones que la escena. Lo que
   pide más que confirmar o descartar (la moneda o el IVA) se abre en el detalle. */
function abrirModal(l, hid) {
  const q = cola(l);
  let i = Math.max(0, q.findIndex(h => h.id === hid));
  let cambio = false;
  const d = document.createElement('dialog');
  d.className = 'fi-modal';
  d.setAttribute('aria-labelledby', 'fmT');
  document.body.append(d);
  const cerrar = () => d.close();
  d.addEventListener('close', () => { d.remove(); if (cambio) pintarFicha(l.id, true); });
  d.addEventListener('click', e => { if (e.target === d) cerrar(); });   // clic fuera del modal

  const pintarH = () => {
    const h = q[i];
    if (!h) return pintarFin();
    const c = integranteDe(h);
    const f = frasesDe(h, l.hallazgos || []);
    const soloDetalle = h.tipo === 'iva_o_moneda';
    d.style.cssText = `--ac:${c.color};--af:${c.fondo};--c:${c.color}`;
    d.innerHTML = `<header><span class="fi-mono" aria-hidden="true">${svg(c.id)}</span>
        <div><b>${esc(c.nombre)}</b><span>${esc(c.rol)}</span></div>
        <span class="fm-n">${i + 1} de ${q.length}</span>
        <button type="button" class="fm-x" aria-label="Cerrar">✕</button></header>
      <div class="fm-cuerpo">
        <div class="fm-cod">${esc([f.codigo, h.oferente_corto || h.oferente].filter(Boolean).join(' · '))}</div>
        <h2 id="fmT">${esc(f.titular)}</h2>
        ${f.detalle ? `<p>${esc(f.detalle)}</p>` : ''}
        <div class="fm-ev">${evidencia(h)}</div>
        <div class="fm-de">${deDonde(h)}</div>
      </div>
      <footer><div class="fm-resp" role="status"></div>
        <div class="fm-acc">${soloDetalle
          ? `<a class="fm-si" href="${esc(url(l.id, 'ver-' + c.id))}">Corregirla en el detalle →</a>`
          : `<button type="button" class="fm-si" data-d="confirmar">${esc(f.ok || 'Confirmar')}</button><button type="button" class="fm-no" data-d="descartar">${esc(f.no || 'Descartar')}</button>`}
          <button type="button" class="fm-saltar">${i + 1 < q.length ? 'Verlo después →' : 'Cerrar'}</button></div>
        <a class="fm-det" href="${esc(url(l.id, 'ver-' + c.id))}">Ver el detalle completo de ${esc(c.nombre)}</a></footer>`;
    d.querySelector('.fm-x').addEventListener('click', cerrar);
    d.querySelector('.fm-saltar').addEventListener('click', () => { if (i + 1 < q.length) { i++; pintarH(); } else cerrar(); });
    d.querySelectorAll('[data-d]').forEach(b => b.addEventListener('click', () => decidirEn(h, b.dataset.d, f)));
    d.querySelector('.fm-si, .fm-x')?.focus();
  };

  const decidirEn = async (h, dec, f) => {
    const bs = d.querySelectorAll('.fm-acc button');
    bs.forEach(b => { b.disabled = true; });
    const resp = d.querySelector('.fm-resp');
    try {
      const r = await api.decidir(h.id, dec, l.id);
      h.estado = r?.estado || (dec === 'confirmar' ? 'confirmada' : 'descartada');
      cambio = true;
    } catch (e) {
      resp.className = 'fm-resp fm-error';
      resp.textContent = `No pude guardar tu decisión. ${e?.message || ''}`;
      bs.forEach(b => { b.disabled = false; });
      return;
    }
    resp.className = 'fm-resp fm-ok';
    resp.textContent = (dec === 'confirmar' ? f.rok : f.rno) || 'Listo, quedó anotado.';
    d.querySelector('.fm-acc').innerHTML = `<button type="button" class="fm-si">${i + 1 < q.length ? 'Siguiente →' : 'Terminar'}</button>`;
    const sig = d.querySelector('.fm-acc .fm-si');
    sig.focus();
    let ido = false;
    const seguir = () => { if (ido || !d.open) return; ido = true; i++; pintarH(); };
    sig.addEventListener('click', seguir);
    setTimeout(seguir, matchMedia('(prefers-reduced-motion: reduce)').matches ? 2600 : 1600);
  };

  const pintarFin = () => {
    const dell = CUADRILLA.find(c => c.id === 'dell');
    d.style.cssText = `--ac:${dell.color};--af:${dell.fondo};--c:${dell.color}`;
    d.innerHTML = `<header><span class="fi-mono" aria-hidden="true">${svg('dell')}</span><div><b>${esc(dell.nombre)}</b><span>${esc(dell.rol)}</span></div>
        <button type="button" class="fm-x" aria-label="Cerrar">✕</button></header>
      <div class="fm-cuerpo"><h2 id="fmT">Revisaste todo lo pendiente de esta obra.</h2>
        <p>Con tus decisiones, mi recomendación queda firme. Cuando quieras, adjudicas.</p></div>
      <footer><div class="fm-acc"><a class="fm-si" href="${esc(url(l.id, 'ver-dell'))}">Ver la recomendación y adjudicar →</a><button type="button" class="fm-saltar">Volver a la ficha</button></div></footer>`;
    d.querySelector('.fm-x').addEventListener('click', cerrar);
    d.querySelector('.fm-saltar').addEventListener('click', cerrar);
    d.querySelector('.fm-si').focus();
  };

  pintarH();
  d.showModal();
}

/* ---------- la entrada: la llegada de la cuadrilla y un login simple ---------- */

const sesion = () => { try { return JSON.parse(localStorage.getItem(SESION)) || null; } catch { return null; } };

/* La cuadrilla llega una y otra vez (mismo aspecto que la escena de carga de app.js) mientras la persona entra. */
function animarCuadrilla(raiz) {
  const ms = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const hace = raiz.querySelector('.en-hace');
  const monos = CUADRILLA.map(c => raiz.querySelector(`[data-m="${c.id}"]`));
  /* Los mismos personajes 3D de la escena de carga (monos3d.js); si no hay WebGL quedan los dibujos planos. */
  const vivos3d = {};
  monos3d.preparar().then(ok => {
    if (!ok || !raiz.isConnected) return;
    CUADRILLA.forEach((c, k) => {
      try { const m = monos3d.montar(monos[k], c.id, { trota: true }); if (m) { vivos3d[c.id] = m; m.estado(estado(monos[k])); } }
      catch (e) { console.warn(`${c.nombre} sigue en plano en la entrada.`, e); }
    });
  }, () => {});
  const estado = el => el.classList.contains('t') ? 'trabaja' : el.classList.contains('l') ? 'listo' : 'espera';
  const marcar = (k, e) => {
    monos[k].classList.remove('t', 'l');
    if (e !== 'espera') monos[k].classList.add(e === 'trabaja' ? 't' : 'l');
    vivos3d[CUADRILLA[k].id]?.estado(e);
  };
  const destruir3d = () => Object.values(vivos3d).forEach(m => { try { m.destruir(); } catch { /* sigue */ } });
  if (ms) { CUADRILLA.forEach((c, k) => marcar(k, 'listo')); hace.textContent = 'Cada integrante revisa una parte; tú decides.'; return destruir3d; }
  let vivo = true, t = [];
  const esperar = n => new Promise(r => t.push(setTimeout(r, n)));
  (async () => {
    while (vivo) {
      CUADRILLA.forEach((c, k) => marcar(k, 'espera'));
      hace.textContent = 'Nadie tuvo que pedírselo.';
      await esperar(900);
      for (const [k, c] of CUADRILLA.entries()) {
        if (!vivo) return;
        marcar(k, 'trabaja');
        hace.textContent = `${c.nombre}: ${String(c.haciendo || c.rol).toLowerCase()}…`;
        await esperar(700);
        marcar(k, 'listo');
      }
      hace.textContent = 'Listo. Te esperan las decisiones que solo tú puedes tomar.';
      await esperar(3200);
    }
  })();
  return () => { vivo = false; t.forEach(clearTimeout); destruir3d(); };
}

function entrada(mostrar) {
  document.body.classList.add('en-intro');
  const e = document.createElement('section');
  e.id = 'entrada';
  e.setAttribute('aria-label', 'Entrar a NextBrick');
  e.innerHTML = `<div class="en-anim" aria-hidden="true">
      <div class="fila-m">${CUADRILLA.map(c => `<div class="mono" data-m="${c.id}">${svg(c.id)}</div>`).join('')}</div>
      <h2>Llegó la quinta cotización. La cuadrilla partió sola.</h2>
      <p class="en-hace">Nadie tuvo que pedírselo.</p>
    </div>
    <div class="en-panel">
      <form class="en-login" novalidate>
        <p class="en-marca"><svg class="logo" viewBox="0 0 48 48" aria-hidden="true">${$('.top .logo')?.innerHTML || ''}</svg><b>NextBrick</b></p>
        <h1>Entra a tu sesión</h1>
        <p class="en-sub">Revisa las cotizaciones de tus obras con la cuadrilla. Tú decides y adjudicas.</p>
        <label for="enNombre">Tu nombre</label>
        <input id="enNombre" name="nombre" autocomplete="name" maxlength="${api.MAX_AUTOR}" required value="${esc(api.autor())}">
        <label for="enEmpresa">Empresa constructora <span>(opcional)</span></label>
        <input id="enEmpresa" name="empresa" autocomplete="organization" maxlength="60">
        <p class="en-err" id="enErr" role="alert"></p>
        <button type="submit" class="en-si">Entrar →</button>
        <p class="en-nota">Versión de demostración, sin contraseña. Tu nombre queda registrado en cada decisión que tomes.</p>
      </form>
    </div>`;
  document.body.append(e);
  const parar = animarCuadrilla(e);
  const f = e.querySelector('form');
  f.addEventListener('submit', ev => {
    ev.preventDefault();
    const nombre = f.nombre.value.trim();
    if (!nombre) { e.querySelector('#enErr').textContent = 'Escribe tu nombre para entrar.'; f.nombre.focus(); return; }
    const s = { nombre: api.fijarAutor(nombre), empresa: f.empresa.value.trim().slice(0, 60) };
    try { localStorage.setItem(SESION, JSON.stringify(s)); } catch { /* vale mientras dure la visita */ }
    parar();
    e.classList.add('en-sale');
    setTimeout(() => { e.remove(); document.body.classList.remove('en-intro'); mostrar(); },
      matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 350);
  });
  e.querySelector('#enNombre').focus();
}

/* En la portada y la ficha: quién está en la sesión y «Salir». */
function chipSesion(s) {
  if (!s || $('#inSesion')) return;
  const span = document.createElement('span');
  span.id = 'inSesion';
  span.innerHTML = `<span>${esc(s.nombre)}${s.empresa ? ` · <span class="in-emp">${esc(s.empresa)}</span>` : ''}</span><button type="button">Salir</button>`;
  span.querySelector('button').addEventListener('click', () => {
    try { localStorage.removeItem(SESION); } catch { /* sigue */ }
    api.fijarAutor('');
    location.href = urlInicio();
  });
  document.querySelector('.top > span:last-child')?.append(span);
}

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
  const mostrar = () => { document.body.classList.add('en-inicio'); chipSesion(sesion()); OBRA ? pintarFicha(OBRA) : pintar(); };
  const s = sesion();
  if (s?.nombre) { if (api.autor() !== s.nombre) api.fijarAutor(s.nombre); mostrar(); }
  else entrada(mostrar);
}

export const enInicio = () => document.body.classList.contains('en-inicio');

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', iniciar);
else iniciar();
