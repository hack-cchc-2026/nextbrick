/* Estado y escenas: carga → un hallazgo por pantalla → recomendación de Nivel. Abajo, el muelle. */

import * as api from './api.js';
import { CUADRILLA, NEUTRO, integrante, integranteDe, svg } from './personajes.js';
import { esc, clp, ordinal, frasesDe, PRESETS, presetTxt, pesosTxt, recomendacion, resumen } from './frases.js';
import { evidencia } from './evidencia.js';
import * as monos from './monos3d.js';

const ID = new URLSearchParams(location.search).get('licitacion') || 'mirador-sanitarias';
const POLL_MS = api.MOCK ? 300 : 1000;
const AVANCE_MS = 1500;

const $ = id => document.getElementById(id);
const E = $('escena');

const S = {
  ronda: 0,          // sube con cada llegada: descarta respuestas de una llegada anterior
  pantalla: 0,       // sube con cada cambio de escena: descarta respuestas de una escena anterior
  lic: null, hallazgos: [], listo: false, vista: 'carga',
  preset: 'equilibrado', adj: null,
  estados: {},       // integrante → espera | trabaja | listo
  temp: null, poll: null
};

/* ---------- utilidades ---------- */

const pendientes = cid => S.hallazgos.filter(h => h.estado === 'pendiente' && (!cid || integranteDe(h)?.id === cid));
const porId = id => S.hallazgos.find(h => h.id === id);
const orden = id => S.hallazgos.findIndex(h => h.id === id);

function siguiente(id) {
  const p = pendientes().filter(h => h.id !== id), k = orden(id);
  return (p.find(h => orden(h.id) > k) ?? p[0])?.id ?? 'nivel';
}

function fondo(c) {
  const { color, fondo: bg } = c || NEUTRO;
  document.body.style.setProperty('--c', color);
  document.body.style.setProperty('--bg', bg);
}

function enfocarTitulo() {
  const h = E.querySelector('h1');
  if (h) { h.tabIndex = -1; h.focus({ preventScroll: true }); }
}

/* Lugar de un personaje: lleva el SVG; si hay 3D, vivir() lo cambia por el personaje en vivo. */
const monoHTML = (id, lugar, attrs = '') =>
  `<div class="mono" data-mono="${esc(id)}" data-lugar="${lugar}" ${attrs}>${svg(id)}</div>`;

/* El muelle usa retratos fijos del 3D (o el SVG si no hay). */
function retratoHTML(id) {
  const src = monos.retrato(id);
  return src ? `<img src="${esc(src)}" alt="" aria-hidden="true" width="46" height="46">` : svg(id);
}

/* Monta o reutiliza los personajes 3D de la escena actual y suelta los que ya no están. */
const vivos = new Map();   // 'lugar:id' → personaje 3D
function vivir() {
  const usados = new Set();
  if (monos.listo()) {
    E.querySelectorAll('[data-mono]').forEach(el => {
      const clave = `${el.dataset.lugar}:${el.dataset.mono}`;
      usados.add(clave);
      let m = vivos.get(clave);
      if (m) m.mover(el);
      else {
        try { m = monos.montar(el, el.dataset.mono, { salta: el.dataset.lugar === 'carga' }); } catch (e) { console.warn(e); m = null; }
        if (m) vivos.set(clave, m);
      }
      if (m && el.dataset.lugar === 'carga') m.estado(S.estados[el.dataset.mono] || 'espera');
    });
  }
  for (const [clave, m] of vivos) if (!usados.has(clave)) { m.destruir(); vivos.delete(clave); }
}

function ladoHTML(c) {
  return `<div class="lado">${monoHTML(c.id, 'lado')}<div class="nom">${esc(c.nombre)}</div><div class="rol">${esc(c.rol)}</div>
    <button data-accion="como" aria-expanded="false" aria-controls="como">¿De dónde saca esto ${esc(c.nombre)}?</button>
    <div class="como" id="como" hidden><div><b>Qué mira</b>${esc(c.mira)}</div><div><b>De dónde saca la información</b>${esc(c.fuente)}</div><div><b>Cuándo te avisa</b>${esc(c.avisa)}</div></div></div>`;
}

/* ---------- barra superior y muelle ---------- */

function barra() {
  if (S.lic) $('obra').textContent = [S.lic.nombre, S.lic.obra].filter(Boolean).join(' · ');
  const t = pendientes().length;
  $('prog').textContent = !S.listo ? 'La cuadrilla está trabajando'
    : S.adj ? `Adjudicada a ${S.adj}`
    : t ? `${t} ${t === 1 ? 'decisión te espera' : 'decisiones te esperan'}`
    : 'Todo revisado';
}

function actual() {
  if (S.vista === 'nivel') return 'nivel';
  if (typeof S.vista === 'string' && S.vista.startsWith('vacio:')) return S.vista.slice(6);
  const h = porId(S.vista);
  return h ? integranteDe(h)?.id : null;
}

function muelle() {
  const act = actual();
  $('muelle').innerHTML = CUADRILLA.map(c => {
    const n = S.listo ? pendientes(c.id).length : 0;
    const etiqueta = n ? `${c.nombre}, ${n} ${n === 1 ? 'pendiente' : 'pendientes'}` : c.nombre;
    return `<button class="m${n ? ' pend' : ''}" data-accion="muelle" data-id="${esc(c.id)}" data-e="${esc(S.estados[c.id] || 'espera')}"
      aria-current="${act === c.id}" aria-label="${esc(etiqueta)}" ${S.listo ? '' : 'disabled'}>${retratoHTML(c.id)}<span class="gl" aria-hidden="true">${n}</span>${esc(c.nombre)}</button>`;
  }).join('');
  barra();
}

/* ---------- escenas ---------- */

function ir(v) {
  clearTimeout(S.temp);
  S.vista = v;
  const pantalla = ++S.pantalla;
  if (v === 'nivel') return escenaNivel(pantalla);
  if (typeof v === 'string' && v.startsWith('vacio:')) return escenaVacia(integrante(v.slice(6)));
  const h = porId(v);
  if (!h) return ir(siguiente(null));
  escenaHallazgo(h);
}

function escenaHallazgo(h) {
  const c = integranteDe(h) || integrante('nivel');
  const f = frasesDe(h, S.hallazgos);
  fondo(c);
  const hecho = h.estado !== 'pendiente';
  E.innerHTML = ladoHTML(c) + `<div class="dice">
    <div class="cod">${esc([f.codigo, f.oferente].filter(Boolean).join(' · '))}</div>
    <h1>${esc(f.titular)}</h1><p>${esc(f.detalle)}</p>${evidencia(h)}
    <div class="fu">De dónde lo saqué: ${esc(f.fuente)}</div>
    ${hecho
      ? `<div class="resp">${esc(h.estado === 'confirmada' ? f.rok : f.rno)}</div><div class="acc"><button class="saltar" data-accion="despues">Seguir →</button></div>`
      : `<div class="acc"><button class="si" data-accion="decidir" data-d="confirmar">${esc(f.ok)}</button><button data-accion="decidir" data-d="descartar">${esc(f.no)}</button><button class="saltar" data-accion="despues">Verlo después →</button></div>`}
  </div>`;
  vivir();
  muelle();
}

function escenaVacia(c) {
  fondo(c);
  E.innerHTML = ladoHTML(c) + `<div class="dice"><div class="cod">Sin hallazgos</div>
    <h1>Revisé todo y no encontré nada que necesite tu decisión.</h1>
    <div class="acc"><button class="saltar" data-accion="despues">Seguir →</button></div></div>`;
  vivir();
  muelle();
}

async function escenaNivel(pantalla) {
  const c = integrante('nivel');
  let r;
  try {
    r = await api.getRanking(ID, S.preset);
  } catch (e) {
    if (pantalla === S.pantalla) error('No pude armar la recomendación.', e, () => ir('nivel'));
    return;
  }
  if (pantalla !== S.pantalla) return;
  fondo(c);
  const os = [...r.oferentes].sort((a, b) => a.posicion - b.posicion);
  E.innerHTML = ladoHTML(c) + `<div class="dice"><div class="cod">Recomendación para quien adjudica</div>
    <h1 style="max-width:22ch">${esc(recomendacion(r))}</h1><p>${esc(resumen(r, S.hallazgos))}</p>
    <div class="crit" role="group" aria-label="Criterio"><span>¿Qué pesa más en esta obra?</span>${PRESETS.map(p =>
      `<button data-accion="preset" data-p="${esc(p)}" aria-pressed="${p === S.preset}">${esc(presetTxt(p))}</button>`).join('')}</div>
    <div class="rk">${os.map(o => `<div class="f"><span class="p">${esc(o.posicion)}</span>
      <span class="n">${esc(o.oferente)}<small>${esc(o.historial)}${o.posicion_por_precio !== o.posicion ? ` · era ${esc(o.posicion_por_precio)}.º por precio` : ''}</small></span>
      <span class="m">${o.ajustado !== o.ofertado ? `<s>${esc(clp(o.ofertado))}</s>` : ''}${esc(clp(o.ajustado))}</span>
      <span class="pt">${esc(o.puntaje)}</span></div>`).join('')}</div>
    <div class="pesos">Pesos: ${esc(pesosTxt(r.pesos))}. Monto mostrado: ajustado por cantidad; tachado, el ofertado.</div>
    ${S.adj
      ? `<div class="resp">Adjudicado a ${esc(S.adj)}, a tu nombre. ${esc(integrante('boleta').nombre)} guarda los precios en UF de hoy y ${esc(integrante('libro').nombre)} registrará aumentos y atrasos al cierre.</div>`
      : `<div class="acc"><select id="aQuien" aria-label="Oferente a adjudicar">${os.map(o => `<option>${esc(o.oferente)}</option>`).join('')}</select><button class="si" data-accion="adjudicar">Adjudicar</button></div>
         <div class="pesos">Adjudicas tú. La cuadrilla no adjudica ni le escribe a ningún oferente.</div>`}
  </div>`;
  vivir();
  muelle();
}

function error(mensaje, e, reintentar) {
  clearTimeout(S.temp);
  S.reintentar = reintentar;
  E.innerHTML = `<div class="carga" role="alert"><h1>${esc(mensaje)}</h1>
    <p>${esc(e?.message || 'Error desconocido')}</p>
    <div class="acc"><button class="si" data-accion="reintentar">Reintentar</button></div></div>`;
  vivir();
  muelle();
  if (e) console.error(e);
}

/* ---------- llegada: la cuadrilla trabaja sola ---------- */

function escenaCarga() {
  fondo(null);
  E.innerHTML = `<div class="carga"><div class="fila-m">${CUADRILLA.map(c => monoHTML(c.id, 'carga', `id="g-${c.id}"`)).join('')}</div>
    <h1 id="cargaT">Llegó una cotización nueva. La cuadrilla partió sola.</h1><p id="hace">Nadie tuvo que pedírselo.</p></div>`;
  vivir();
}

function estadoDe(c, pasos) {
  const es = c.pasos.map(p => pasos[p] || 'pendiente');
  if (es.every(e => e === 'listo')) return 'listo';
  if (es.some(e => e !== 'pendiente')) return 'trabaja';
  return 'espera';
}

async function sondear(ronda) {
  let lic;
  try {
    lic = await api.getLicitacion(ID);
  } catch (e) {
    if (ronda === S.ronda) error('No pude saber cómo va la cuadrilla.', e, () => { escenaCarga(); sondear(ronda); });
    return;
  }
  if (ronda !== S.ronda) return;
  S.lic = lic;
  CUADRILLA.forEach(c => { S.estados[c.id] = estadoDe(c, lic.pasos || {}); });

  if (S.vista === 'carga') {
    if (!$('cargaT')) escenaCarga();
    if (lic.n_cotizaciones) $('cargaT').textContent = `Llegó la ${ordinal(lic.n_cotizaciones)} cotización. La cuadrilla partió sola.`;
    CUADRILLA.forEach(c => {
      const g = $('g-' + c.id);
      g.classList.toggle('t', S.estados[c.id] === 'trabaja');
      g.classList.toggle('l', S.estados[c.id] === 'listo');
      vivos.get('carga:' + c.id)?.estado(S.estados[c.id]);
    });
    const trabajan = CUADRILLA.filter(c => S.estados[c.id] === 'trabaja');
    if (trabajan.length) $('hace').textContent = trabajan.map(c => `${c.nombre}: ${c.haciendo.toLowerCase()}…`).join(' · ');
  }
  muelle();

  const todoListo = Object.values(lic.pasos || {}).every(e => e === 'listo');
  if (todoListo) traerHallazgos(ronda);
  else S.poll = setTimeout(() => sondear(ronda), POLL_MS);
}

async function traerHallazgos(ronda) {
  try {
    S.hallazgos = await api.getHallazgos(ID);
  } catch (e) {
    if (ronda === S.ronda) error('No pude traer lo que encontró la cuadrilla.', e, () => traerHallazgos(ronda));
    return;
  }
  if (ronda !== S.ronda) return;
  S.listo = true;
  const p = pendientes();
  ir(p.length ? p[0].id : 'nivel');
}

async function llegada() {
  const ronda = ++S.ronda;
  S.pantalla++;
  clearTimeout(S.temp); clearTimeout(S.poll);
  Object.assign(S, { lic: null, hallazgos: [], listo: false, vista: 'carga', preset: 'equilibrado', adj: null, estados: {} });
  escenaCarga();
  muelle();
  try { await api.reiniciar(ID); } catch (e) { console.error(e); }
  if (ronda === S.ronda) sondear(ronda);
}

/* ---------- acciones ---------- */

async function decidir(h, d) {
  E.querySelectorAll('.acc button').forEach(b => { b.disabled = true; });
  const pantalla = S.pantalla;
  try {
    const r = await api.decidir(h.id, d, ID);
    h.estado = r?.estado || (d === 'confirmar' ? 'confirmada' : 'descartada');
  } catch (e) {
    if (pantalla === S.pantalla) error('No pude guardar tu decisión.', e, () => { ir(h.id); decidir(h, d); });
    return;
  }
  if (pantalla !== S.pantalla) { muelle(); return; }
  ir(h.id);
  vivos.get('lado:' + integranteDe(h)?.id)?.reaccionar(d === 'confirmar' ? 'si' : 'no');
  S.temp = setTimeout(() => ir(siguiente(h.id)), AVANCE_MS);
}

async function adjudicar(oferente) {
  E.querySelectorAll('.acc button, .acc select').forEach(b => { b.disabled = true; });
  try {
    await api.adjudicar(ID, oferente);
  } catch (e) {
    error('No pude registrar la adjudicación.', e, () => ir('nivel'));
    return;
  }
  S.adj = oferente;
  ir('nivel');
}

function irAIntegrante(cid) {
  if (cid === 'nivel') return ir('nivel');
  const p = pendientes(cid);
  const h = p[0] || S.hallazgos.find(x => integranteDe(x)?.id === cid);
  ir(h ? h.id : 'vacio:' + cid);
}

E.addEventListener('click', e => {
  const b = e.target.closest('[data-accion]');
  if (!b || b.disabled) return;
  const h = porId(S.vista);
  switch (b.dataset.accion) {
    case 'como': {
      const como = $('como');
      como.hidden = !como.hidden;
      b.setAttribute('aria-expanded', String(!como.hidden));
      break;
    }
    case 'decidir': if (h) decidir(h, b.dataset.d); break;
    case 'despues': ir(siguiente(h ? h.id : null)); break;
    case 'preset': S.preset = b.dataset.p; ir('nivel'); break;
    case 'adjudicar': adjudicar($('aQuien').value); break;
    case 'reintentar': if (S.reintentar) S.reintentar(); break;
  }
});

$('muelle').addEventListener('click', e => {
  const b = e.target.closest('[data-accion="muelle"]');
  if (b && !b.disabled) { irAIntegrante(b.dataset.id); if (S.vista !== 'nivel') enfocarTitulo(); }
});

$('rep').addEventListener('click', llegada);

llegada();
monos.preparar().then(ok => { if (ok) { vivir(); muelle(); } });
