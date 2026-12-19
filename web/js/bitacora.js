/* Bitácora del agente dentro del flujo: cada integrante cuenta en su pantalla lo que hizo en la última
   corrida (GET /agente, no gasta), la pregunta del agente aparece en su hallazgo y Dell suma la
   recomendación del agente. Las decisiones siguen siendo los botones de la persona: el agente no decide.
   Secundario: «Ver todo lo que hizo el agente» abre la línea de tiempo completa y permite correrlo de nuevo.

   Enganche (app.js): iniciar(ID, escena, () => S.vista). No toca el render de app.js: decora la escena
   cada vez que app.js la reemplaza (MutationObserver sobre los hijos directos de la escena). */

import * as api from './api.js';
import { integrante } from './personajes.js';
import { esc } from './frases.js';
import { loQueHice, pasosDe, preguntaDe, sobreHallazgo, liderDelAgente, modoTxt, duracionTxt } from './bitacora-frases.js';

const NOTA = 'El agente no adjudica: decide la persona.';
const B = { id: null, E: null, vista: () => null, corrida: null, estado: 'cargando', error: null,
  confirmando: false, corriendo: false, inicio: 0, reloj: null, dlg: null };

/* ---------- datos ---------- */

async function cargar() {
  try {
    B.corrida = await api.agente(B.id);
    B.estado = 'listo';
  } catch (e) {
    B.corrida = null;
    B.estado = e?.status === 404 ? 'sin-corrida' : 'error';
    B.error = e;
    if (B.estado === 'error') console.error(e);
  }
  redecorar();
}

async function correr() {
  B.confirmando = false;
  B.corriendo = true;
  B.error = null;
  B.inicio = Date.now();
  B.reloj = setInterval(() => { const t = document.getElementById('bita-t'); if (t) t.textContent = segundos(); }, 1000);
  pintarDialogo();
  try {
    B.corrida = await api.correrAgente(B.id);
    B.estado = 'listo';
  } catch (e) {
    B.error = e;
    console.error(e);
  }
  clearInterval(B.reloj);
  B.corriendo = false;
  pintarDialogo();
  redecorar();
}

const segundos = () => `${Math.round((Date.now() - B.inicio) / 1000)} s`;

/* ---------- en la pantalla de cada integrante ---------- */

function yoHTML(cid, hid) {
  const sobre = hid ? sobreHallazgo(B.corrida, hid) : null;
  const lineas = loQueHice(B.corrida, cid, sobre ? 3 : 4);
  if (!lineas.length) return '';
  const pasos = pasosDe(B.corrida, cid);
  return `<section class="bita" aria-label="Lo que hice">
    <div class="bita-t">Lo que hice · revisión del agente ${esc(modoTxt(B.corrida))}</div>
    <ul class="bita-l">${lineas.map(l => `<li>${esc(l)}</li>`).join('')}${sobre ? `<li class="bita-sobre">${esc(sobre)}</li>` : ''}</ul>
    <details class="bita-d"><summary>Ver detalle (${pasos.length} ${pasos.length === 1 ? 'paso' : 'pasos'})</summary>
      <ol>${pasos.map(pasoCorto).join('')}</ol>
      <button type="button" class="bita-todo" data-bita="abrir">Ver todo lo que hizo el agente</button>
    </details></section>`;
}

const pasoCorto = p => `<li><span class="bita-h">${esc(p.herramienta)}</span> ${esc(p.pensamiento_corto)} <span class="bita-r">${esc(p.resultado_resumido)}</span></li>`;

function preguntaHTML(q) {
  const c = integrante(q.personaje);
  return `<div class="bita-q" role="note"><div class="bita-t">${esc(c?.nombre || 'La cuadrilla')} te pregunta</div>
    <p>${esc(q.pregunta)}</p><small>Me contestas con los botones de abajo: la decisión es tuya.</small></div>`;
}

function dellHTML() {
  const c = B.corrida;
  if (!c?.recomendacion && !c?.resumen) return '';
  const lider = liderDelAgente(c);
  const nota = lider?.oferente
    ? `Te recomiendo revisar primero ${lider.oferente}; la decisión de adjudicar es tuya.`
    : 'La decisión de adjudicar es tuya.';
  return `<section class="bita bita-dell" aria-label="Recomendación del agente">
    <div class="bita-t">Lo que te recomiendo después de revisar todo${lider?.preset ? ` (criterio ${esc(lider.preset)})` : ''}</div>
    ${c.recomendacion ? `<p class="bita-rec">${esc(c.recomendacion)}</p>` : ''}
    <p class="bita-nota">${esc(nota)}</p>
    ${c.resumen ? `<details class="bita-d"><summary>Lo que vio la cuadrilla</summary><p>${esc(c.resumen)}</p>
      <button type="button" class="bita-todo" data-bita="abrir">Ver todo lo que hizo el agente</button></details>` : ''}
  </section>`;
}

function sinCorridaHTML() {
  return `<section class="bita"><div class="bita-t">El agente aún no revisa esta licitación.</div>
    <button type="button" class="bita-todo" data-bita="abrir">Correr el agente</button></section>`;
}

function decorar() {
  const E = B.E;
  const mono = E.querySelector('.lado [data-mono]');
  const dice = E.querySelector('.dice');
  if (!mono || !dice || dice.querySelector('.bita')) return;
  const cid = mono.dataset.mono, vista = B.vista();
  const esHallazgo = typeof vista === 'string' && !['dell', 'cady', 'carga'].includes(vista) && !vista.startsWith('vacio:');
  if (B.estado === 'sin-corrida' && vista === 'dell') { dice.insertAdjacentHTML('beforeend', sinCorridaHTML()); return; }
  if (B.estado !== 'listo') return;
  dice.insertAdjacentHTML('afterbegin', yoHTML(cid, esHallazgo ? vista : null));
  if (esHallazgo) {
    const q = preguntaDe(B.corrida, vista);
    const acciones = dice.querySelector('#acciones');
    if (q && acciones) acciones.insertAdjacentHTML('beforebegin', preguntaHTML(q));
  }
  if (vista === 'dell') dice.querySelector(':scope > p')?.insertAdjacentHTML('afterend', dellHTML());
}

function redecorar() {
  B.E.querySelectorAll('.bita, .bita-q').forEach(n => n.remove());
  decorar();
}

/* ---------- secundario: la línea de tiempo completa ---------- */

function cabeceraHTML(c) {
  const chips = [`Revisó ${modoTxt(c)}`, duracionTxt(c) && `tardó ${duracionTxt(c)}`,
    `${c.pasos?.length || 0} pasos`, Number.isFinite(c.llamadas_modelo) && `${c.llamadas_modelo} llamadas al modelo`,
    c.creada_en && `corrida del ${new Date(c.creada_en).toLocaleString('es-CL', { dateStyle: 'short', timeStyle: 'short' })}`].filter(Boolean);
  return `<div class="bita-chips"><span class="bita-modo" data-modo="${esc(c.modo)}">${esc(c.modo === 'modelo' ? 'Modelo' : 'Guion')}</span>${chips.map(x => `<span>${esc(x)}</span>`).join('')}</div>`;
}

function pasoHTML(p) {
  const c = integrante(p.personaje);
  return `<li class="bita-paso" style="--pc:${esc(c?.color || '#101014')};--pt:${p.personaje === 'dell' ? '#fff' : '#101014'}"><span class="bita-n">${esc(p.n)}</span>
    <div><b>${esc(c?.nombre || p.personaje)}</b> <span class="bita-h">${esc(p.herramienta)}</span>
    <p class="bita-dice">«${esc(p.pensamiento_corto)}»</p><p class="bita-r">${esc(p.resultado_resumido)}</p></div></li>`;
}

function correrHTML() {
  if (B.corriendo) return `<p class="bita-run" role="status" aria-live="polite">Revisando… ~40 s · <span id="bita-t">${segundos()}</span></p>`;
  if (B.confirmando) return `<div class="bita-conf" role="group" aria-label="Confirmar corrida">
    <p>Esto vuelve a revisar todo con el modelo: tarda unos 40 s y gasta llamadas. ¿Lo corro?</p>
    <button type="button" class="si" data-bita="correr">Sí, correrlo</button><button type="button" data-bita="cancelar">Cancelar</button></div>`;
  return `<button type="button" data-bita="confirmar">Correr el agente de nuevo</button>`;
}

function cuerpoDialogo() {
  const c = B.corrida;
  const err = B.error && B.estado !== 'sin-corrida' ? `<p class="bita-err" role="alert">${esc(B.error.message || 'Error desconocido')}</p>` : '';
  if (!c) {
    const msg = B.estado === 'sin-corrida' ? 'El agente aún no revisa esta licitación.' : B.estado === 'cargando' ? 'Cargando…' : 'No pude traer la revisión del agente.';
    return `<p>${esc(msg)}</p>${err}<div class="bita-acc">${correrHTML()}</div>`;
  }
  const qs = c.preguntas || [];
  return `${cabeceraHTML(c)}
    ${qs.length ? `<div class="bita-q"><div class="bita-t">Preguntas para ti</div>${qs.map(q =>
      `<p><b>${esc(integrante(q.personaje)?.nombre || '')}:</b> ${esc(q.pregunta)}</p>`).join('')}</div>` : ''}
    <ol class="bita-linea">${(c.pasos || []).map(pasoHTML).join('')}</ol>
    ${c.resumen ? `<h3>Resumen</h3><p>${esc(c.resumen)}</p>` : ''}
    ${c.recomendacion ? `<h3>Recomendación</h3><p>${esc(c.recomendacion)}</p>` : ''}
    <p class="bita-nota">${esc(NOTA)}</p>${err}<div class="bita-acc">${correrHTML()}</div>`;
}

function pintarDialogo() {
  if (!B.dlg?.open) return;
  B.dlg.querySelector('.bita-cuerpo').innerHTML = cuerpoDialogo();
}

function dialogo() {
  if (B.dlg) return B.dlg;
  const d = document.createElement('dialog');
  d.className = 'bita-dlg';
  d.setAttribute('aria-labelledby', 'bita-titulo');
  d.innerHTML = `<div class="bita-cab"><h2 id="bita-titulo">Todo lo que hizo el agente</h2>
    <button type="button" data-bita="cerrar" aria-label="Cerrar">Cerrar</button></div><div class="bita-cuerpo"></div>`;
  d.addEventListener('click', e => { if (e.target === d) d.close(); });
  document.body.append(d);
  return (B.dlg = d);
}

function abrir() {
  const d = dialogo();
  if (!d.open) d.showModal();
  pintarDialogo();
}

/* ---------- arranque ---------- */

function estilos() {
  if (document.querySelector('link[data-bita]')) return;
  const l = document.createElement('link');
  l.rel = 'stylesheet';
  l.href = new URL('../css/bitacora.css', import.meta.url).href;
  l.dataset.bita = '';
  document.head.append(l);
}

export function iniciar(id, escena, vista) {
  Object.assign(B, { id, E: escena, vista });
  estilos();
  new MutationObserver(decorar).observe(escena, { childList: true });
  document.addEventListener('click', e => {
    const b = e.target.closest('[data-bita]');
    if (!b || b.disabled) return;
    switch (b.dataset.bita) {
      case 'abrir': abrir(); break;
      case 'cerrar': B.dlg?.close(); break;
      case 'confirmar': B.confirmando = true; pintarDialogo(); break;
      case 'cancelar': B.confirmando = false; pintarDialogo(); break;
      case 'correr': correr(); break;
    }
  });
  cargar();
}
