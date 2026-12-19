/* La app: todas las páginas con el aspecto de la ficha.
   - «Tus obras» (sin parámetros): cada obra es una fila con su proceso (cotizaciones → revisión → recomendación →
     adjudicación → lote) y lo pendiente de cada integrante de la cuadrilla.
   - ?crear=1: crear una licitación desde un itemizado, o copiar una obra que ya tienes.
   - ?correos=1: lo que llegó por correo, y asignar a una licitación lo que Uni no supo a cuál va.
   - ?obra=<id>: la ficha de la obra, con un apartado por integrante y «Sumar cotización».
   - ?obra=<id>&p=<hallazgo>: revisar un pendiente (decidir, preguntarle al oferente, corregir la moneda o el IVA).
   - ?obra=<id>&etapa=recomendacion | lote: la recomendación y adjudicación de Dell, y el lote de Cady.
   Los enlaces viejos (?licitacion=<id>) los lleva index.html a la ficha antes de pintar. Usa la API de api.js y los
   colores de personajes.js. */
import * as api from './api.js';
import { CUADRILLA, integranteDe, svg } from './personajes.js';
import { frasesDe, PRESETS, presetTxt, pesosTxt, recomendacion, resumen, corto, borradorPulido, lista as enLista } from './frases.js';
import * as cad from './cad.js';
import * as sub from './subir.js';
import * as resp from './respuesta.js';
import { evidencia, deDonde } from './evidencia.js';
import { subida } from './frases.js';
import * as monos from './monos3d.js';
import * as mn from './moneda.js';
import * as cre from './crear.js';
import * as ban from './bandeja.js';
import { selector, conectar as conectarSelectores } from './selector.js';

const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const params = new URLSearchParams(location.search);
const OBRA = params.get('obra');   // ?obra=<id>: la ficha de una obra, con un apartado por integrante
const PEND = params.get('p');
const CREAR = params.has('crear');   // ?crear=1: crear una licitación
const CORREOS = params.has('correos');   // ?correos=1: lo que llegó por correo
const ETAPA = params.get('etapa');   // ?obra=<id>&etapa=recomendacion|lote: las páginas de Dell y de Cady   // ?obra=<id>&p=<hallazgo>: la página para revisar un pendiente
const SESION = 'nb.sesion.v1';   // {nombre, empresa}: la sesión de la demo (sin contraseña), en este navegador

const REGIONES = { '01': 'Tarapacá', '02': 'Antofagasta', '03': 'Atacama', '04': 'Coquimbo', '05': 'Valparaíso', '06': "O'Higgins",
  '07': 'Maule', '08': 'Biobío', '09': 'La Araucanía', '10': 'Los Lagos', '11': 'Aysén', '12': 'Magallanes', '13': 'Metropolitana',
  '14': 'Los Ríos', '15': 'Arica y Parinacota', '16': 'Ñuble' };
/* «Región del Biobío», «Región del Maule», «Región de Valparaíso», «Región Metropolitana». */
const DEL = new Set(['07', '08']);
const region = r => REGIONES[r] ? `Región ${REGIONES[r] === 'Metropolitana' ? 'Metropolitana' : (DEL.has(r) ? 'del ' : 'de ') + REGIONES[r]}` : '';

const mayusIni = t => t ? String(t).charAt(0).toUpperCase() + String(t).slice(1) : '';

const ETAPAS = [
  { id: 'recepcion', txt: 'Cotizaciones' },
  { id: 'revision', txt: 'Revisión' },
  { id: 'recomendacion', txt: 'Recomendación' },
  { id: 'adjudicacion', txt: 'Adjudicación' },
  { id: 'lote', txt: 'Lote' }
];

/* La página para revisar un pendiente (inicio.js, con el aspecto de la ficha). */
const urlPend = (id, h) => `${urlFicha(id)}&p=${encodeURIComponent(h.id ?? h)}`;
const urlEtapa = (id, e) => `${urlFicha(id)}&etapa=${e}`;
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
  try { hallazgos = await api.getHallazgos(l.id); } catch { /* sin hallazgos, la fila lo dice */ }
  const pend = (hallazgos || []).filter(h => h.estado === 'pendiente');
  const porQuien = {};
  for (const h of pend) { const c = integranteDe(h); if (c) porQuien[c.id] = (porQuien[c.id] || 0) + 1; }
  const etapa = l.adjudicada ? 'lote'
    : !l.n_cotizaciones ? 'recepcion'
    : pend.length ? 'revision'
    : 'recomendacion';
  return { ...l, hallazgos, pendientes: pend.length, porQuien, etapa };
}

/* ---------- las obras ---------- */

function proceso(etapa) {
  const k = ETAPAS.findIndex(e => e.id === etapa);
  return `<ol class="in-proc" aria-label="Proceso: ${esc(ETAPAS[k].txt)}">${ETAPAS.map((e, i) =>
    `<li class="${i < k ? 'hecha' : i === k ? 'ahora' : ''}"${i === k ? ' aria-current="step"' : ''}><i aria-hidden="true"></i>${esc(e.txt)}</li>`).join('')}</ol>`;
}

/* En la portada la etapa se resume en una línea («Etapa 2 de 5 · Revisión») con cinco tramos finos: las cinco etiquetas
   no caben a lo ancho de una fila y se tocaban. La ficha de la obra sigue con el proceso completo. */
function etapa(e) {
  const k = ETAPAS.findIndex(x => x.id === e);
  return `<p class="in-etapa"><span class="in-tramos" aria-hidden="true">${ETAPAS.map((_, i) =>
    `<i class="${i < k ? 'hecha' : i === k ? 'ahora' : ''}"></i>`).join('')}</span>Etapa ${k + 1} de ${ETAPAS.length} · <b>${esc(ETAPAS[k].txt)}</b></p>`;
}

/* El mono de un integrante: su retrato 3D si ya está; si no, el dibujo plano (lo cambia vestir() cuando llega el 3D). */
function mono(id) {
  const src = monos.retrato(id);
  return src ? `<img src="${esc(src)}" alt="" width="56" height="56">` : svg(id);
}

function quienes(l) {
  /* Quién te espera: cada integrante con pendientes, con su mono y su número. Cada uno entra directo a lo suyo. */
  const fichas = CUADRILLA.filter(c => l.porQuien[c.id]).map(c =>
    `<li><a class="in-quien" href="${esc(urlPend(l.id, cola(l).find(h => integranteDe(h)?.id === c.id)))}" style="--ac:${c.color};--af:${c.fondo}" title="${esc(c.rol)}"
      aria-label="${esc(c.nombre)}, ${esc(c.rol.toLowerCase())}: ${l.porQuien[c.id]} por revisar"><span class="in-mono" data-mono="${c.id}" aria-hidden="true">${mono(c.id)}</span><span class="in-nom">${esc(c.nombre)} <b>${l.porQuien[c.id]}</b></span></a></li>`);
  return fichas.length ? `<ul class="in-quienes" aria-label="Te esperan">${fichas.join('')}</ul>` : '';
}

function avisos(l) {
  const a = [];
  if (l.hallazgos === null) a.push('<li>No pude leer sus hallazgos: entra para verlos.</li>');
  if (l.estado === 'vencida' && !l.adjudicada) a.push('<li class="in-ur">Venció el plazo de cotización.</li>');
  else if (l.estado === 'abierta' && l.dias_para_cierre != null)
    a.push(`<li${l.dias_para_cierre <= 3 ? ' class="in-ur"' : ''}>${l.dias_para_cierre <= 0 ? 'Cierra hoy' : `Cierra en ${l.dias_para_cierre} ${l.dias_para_cierre === 1 ? 'día' : 'días'}`}.</li>`);
  if (l.invitados_pendientes > 0 && !l.adjudicada)
    a.push(`<li>${l.invitados_pendientes === 1 ? 'Falta 1 cotización' : `Faltan ${l.invitados_pendientes} cotizaciones`} por llegar.</li>`);
  if (!l.n_cotizaciones) a.push('<li>Sin cotizaciones todavía: suma la primera.</li>');
  if (l.etapa === 'recomendacion') a.push('<li>Todo revisado: Dell ya tiene su recomendación.</li>');
  if (l.adjudicada) a.push(l.obra ? '<li>Adjudicada. Cady puede revisar qué le pide el lote a la vivienda del proyecto.</li>' : '<li>Adjudicada.</li>');
  return a.length ? `<ul class="in-avisos">${a.join('')}</ul>` : '';
}

/* De dónde llegaron las cotizaciones (cotizaciones_por_origen: {correo: 2, web: 3}): [[n, «por correo»], …] en un orden
   fijo. null si el backend no lo trae (anterior al campo): entonces no se dice nada. */
const ORIGENES = { correo: () => 'por correo', web: n => n === 1 ? 'subida' : 'subidas', api: () => 'por API', ejemplo: () => 'de ejemplo' };
function origenes(l) {
  const o = l.cotizaciones_por_origen;
  if (!o || typeof o !== 'object') return null;
  const claves = [...Object.keys(ORIGENES), ...Object.keys(o).filter(k => !ORIGENES[k])];
  return claves.filter(k => o[k] > 0).map(k => [o[k], ORIGENES[k] ? ORIGENES[k](o[k]) : `por ${k}`]);
}
/* «5 cotizaciones de ejemplo» si llegaron todas por el mismo lado; «5 cotizaciones: 2 por correo, 3 subidas» si no. */
function cotizacionesTxt(l) {
  const n = l.n_cotizaciones || 0, base = `${n} ${n === 1 ? 'cotización' : 'cotizaciones'}`, os = n ? origenes(l) : null;
  if (!os?.length) return base;
  return os.length === 1 ? `${base} ${os[0][1]}` : `${base}: ${os.map(([k, t]) => `${k} ${t}`).join(', ')}`;
}
/* La primera columna de la fila: de dónde llegaron sus cotizaciones, una línea por origen. Sin el campo (backend
   anterior), el número de pendientes como antes; los pendientes siguen en la píldora y en los monos. */
function origenFila(l) {
  const os = origenes(l);
  if (!os) return `<p class="in-num${l.pendientes ? '' : ' cero'}" aria-label="${l.pendientes} ${l.pendientes === 1 ? 'pendiente' : 'pendientes'}">${l.pendientes}</p>`;
  if (!os.length) return '<p class="in-origen cero" aria-label="Sin cotizaciones">—</p>';
  return `<ul class="in-origen" aria-label="De dónde llegaron sus cotizaciones">${os.map(([k, t]) => `<li><b>${k}</b> ${esc(t)}</li>`).join('')}</ul>`;
}

/* Una obra es una fila, como el ranking de Dell: de dónde llegaron sus cotizaciones, la obra (nombre, lugar, cifras,
   etapa y avisos), quién te espera y las acciones. Las columnas son de la lista (subgrid): calzan entre obras aunque los
   textos cambien de largo. Una acción principal (la píldora negra) y debajo, siempre en el mismo lugar, las secundarias. */
function fila(l, i) {
  const titulo = l.obra || l.nombre;
  const sub = [l.obra ? mayusIni(l.especialidad || l.nombre) : '', l.comuna, REGIONES[l.region] === l.comuna ? '' : region(l.region)].filter(Boolean).join(' · ');
  /* Una licitación sin obra (una compra de materiales) no tiene vivienda ni lote: adjudicada, lleva a su adjudicación. */
  const alLote = l.adjudicada && !!l.obra;
  const principal = l.adjudicada ? (alLote ? 'Ver el lote con Cady' : 'Ver la adjudicación') : l.pendientes ? `Revisar ${l.pendientes} ${l.pendientes === 1 ? 'pendiente' : 'pendientes'}` : !l.n_cotizaciones ? 'Sumar la primera cotización' : 'Ver la recomendación';
  return `<li class="in-obra" style="--i:${i}" aria-labelledby="in-${esc(l.id)}" data-obra="${esc(l.id)}">
    ${origenFila(l)}
    <div class="in-que${titulo.length > 30 ? ' largo' : ''}">
      <h2 id="in-${esc(l.id)}"><a class="in-tit" href="${esc(urlFicha(l.id))}" title="${esc(titulo)}">${esc(titulo)}</a></h2>
      <p class="in-lugar" title="${esc(sub)}"><span>${esc(sub)}</span>${l.ficticio ? '<span class="in-fict">ficticia</span>' : ''}</p>
      <div class="in-estado">
        <p class="in-cifras">${l.n_cotizaciones || 0} ${l.n_cotizaciones === 1 ? 'cotización' : 'cotizaciones'}</p>
        ${etapa(l.etapa)}
        ${avisos(l)}
      </div>
    </div>
    ${quienes(l)}
    <div class="in-acc">
      <a class="in-si" href="${esc(l.adjudicada ? urlEtapa(l.id, alLote ? 'lote' : 'recomendacion') : l.pendientes ? urlPend(l.id, cola(l)[0]) : !l.n_cotizaciones ? urlFicha(l.id) + '#sumar' : urlEtapa(l.id, 'recomendacion'))}">${esc(principal)} →</a>
      <p class="in-otras"><a href="${esc(urlFicha(l.id))}">Ver la obra</a>${l.n_cotizaciones && !l.adjudicada ? `<a href="${esc(urlFicha(l.id) + '#sumar')}">＋ Sumar cotización</a>` : ''}${botonReinicio(l.id)}</p>
    </div>
  </li>`;
}

/* Cuando el 3D está listo, los dibujos planos de la portada pasan a ser los monos de verdad. */
function vestir(v) {
  monos.preparar().then(ok => {
    if (!ok) return;
    v.querySelectorAll('.in-mono[data-mono]').forEach(el => {
      const src = monos.retrato(el.dataset.mono);
      if (src && !el.querySelector('img')) el.innerHTML = `<img src="${esc(src)}" alt="" width="56" height="56">`;
    });
  }, () => { /* sin 3D: siguen los dibujos */ });
}

/* ---------- buscar obras ---------- */

/* Sin tildes ni mayúsculas. */
const normal = t => String(t ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

/* Todo lo que se puede buscar de una obra: su nombre, especialidad, lugar, oferentes y en qué estado está. */
function indice(l) {
  const ofs = new Set((l.hallazgos || []).flatMap(h => [h.oferente, h.oferente_corto]).filter(Boolean));
  const estado = [
    l.adjudicada ? 'adjudicada' : '', l.estado === 'vencida' && !l.adjudicada ? 'vencida vencio' : '',
    l.estado === 'abierta' ? 'abierta' : '', l.pendientes ? 'pendientes pendiente con pendientes por revisar' : 'al dia revisada',
    l.estado === 'abierta' && l.dias_para_cierre != null && l.dias_para_cierre <= 7 ? 'cierra pronto vence pronto urgente' : '',
    !l.n_cotizaciones ? 'sin cotizaciones nueva' : '', l.ficticio ? 'ficticia ejemplo demo' : '',
    ETAPAS.find(e => e.id === l.etapa)?.txt || ''
  ];
  return normal([l.obra, l.nombre, l.especialidad, l.comuna, REGIONES[l.region], region(l.region), ...ofs, ...estado].join(' '));
}

/* ¿A lo más una letra de diferencia? (un error de tipeo en palabras de 5 letras o más) */
function casi(a, b) {
  if (Math.abs(a.length - b.length) > 1) return false;
  let i = 0, j = 0, dif = 0;
  while (i < a.length && j < b.length) {
    if (a[i] === b[j]) { i++; j++; continue; }
    if (++dif > 1) return false;
    if (a.length > b.length) i++; else if (b.length > a.length) j++; else { i++; j++; }
  }
  return dif + (a.length - i) + (b.length - j) <= 1;
}

/* Cada palabra buscada tiene que estar: como parte de una palabra o, si es larga, con un error de tipeo. */
function calza(texto, q) {
  const palabras = texto.split(/[^a-z0-9ñ]+/).filter(Boolean);
  return normal(q).split(/\s+/).filter(Boolean).every(t =>
    texto.includes(t) || (t.length >= 5 && palabras.some(w => casi(t, w) || casi(t, w.slice(0, t.length)))));
}

/* Por fecha de vencimiento: primero lo abierto que cierra antes; sin fecha después; al final lo vencido y lo adjudicado. */
function porVencimiento(a, b) {
  const grupo = l => (l.adjudicada ? 3 : l.estado === 'vencida' ? 2 : l.dias_para_cierre == null ? 1 : 0);
  return grupo(a) - grupo(b) || (a.dias_para_cierre ?? 9999) - (b.dias_para_cierre ?? 9999)
    || String(a.fecha_cierre || '').localeCompare(String(b.fecha_cierre || '')) || b.pendientes - a.pendientes;
}

async function pintar() {
  const v = $('#inicio');
  v.innerHTML = `<div class="in-cab in-cab-fila"><div><h1 tabindex="-1">Tus obras</h1><p class="in-res" role="status">Leyendo las licitaciones…</p></div>
      <div class="in-cab-acc">
        <div class="in-buscar" role="search"><label class="sr" for="inBuscar">Buscar obras</label>
          <input type="search" id="inBuscar" placeholder="Buscar obra, comuna u oferente…" autocomplete="off" spellcheck="false" disabled></div>
        <span class="in-crear"></span>
        <button type="button" class="in-reini in-limpiar" aria-haspopup="dialog" hidden>Limpiar demo</button>
      </div></div>
    <p class="in-hallados" id="inHallados" role="status" aria-live="polite"></p>
    <ol class="in-lista" aria-busy="true"></ol>`;
  let ls;
  try { ls = await api.licitaciones(); } catch (e) {
    v.querySelector('.in-res').textContent = `No pude leer las licitaciones. ${e?.message || ''}`;
    return;
  }
  const todas = await Promise.all(ls.map(leer));
  todas.sort(porVencimiento);
  const total = todas.reduce((s, l) => s + l.pendientes, 0);
  const conPend = todas.filter(l => l.pendientes).length;
  v.querySelector('.in-res').textContent = total
    ? `${total} ${total === 1 ? 'decisión te espera' : 'decisiones te esperan'} en ${conPend} de ${todas.length} ${todas.length === 1 ? 'licitación' : 'licitaciones'}. Ordenadas por fecha de cierre.`
    : `${todas.length} ${todas.length === 1 ? 'licitación' : 'licitaciones'}, nada pendiente por ahora. Ordenadas por fecha de cierre.`;
  v.querySelector('.in-crear').innerHTML = `<a class="in-no in-correos" href="${esc(urlCorreos())}">Correos</a>${api.MOCK ? '' : `<a class="in-no" href="${esc(urlCrear())}">＋ Crear una licitación</a>`}`;
  if (!api.MOCK) api.bandeja().then(cs => {   // cuántos correos esperan que los asignes, junto al enlace
    const n = (cs || []).filter(ban.esperando).length, a = v.querySelector('.in-correos');
    if (n && a) a.innerHTML = `Correos <b class="in-cn" aria-label="${n} por asignar">${n}</b>`;
  }, () => {});
  const g = v.querySelector('.in-lista');
  const indices = todas.map(indice);
  const input = v.querySelector('#inBuscar');
  const hallados = v.querySelector('#inHallados');
  const filtrar = () => {
    const q = input.value.trim();
    const ok = q ? todas.filter((l, k) => calza(indices[k], q)) : todas;
    g.innerHTML = ok.map(fila).join('');
    hallados.textContent = !q ? '' : ok.length ? `${ok.length} de ${todas.length} ${todas.length === 1 ? 'obra' : 'obras'} con «${q}».` : `Ninguna obra calza con «${q}». Prueba con el nombre de la obra, la comuna o un oferente.`;
    vestir(v);
  };
  input.disabled = false;
  input.addEventListener('input', filtrar);
  input.addEventListener('keydown', e => { if (e.key === 'Escape' && input.value) { input.value = ''; filtrar(); } });
  filtrar();
  g.removeAttribute('aria-busy');
  v.querySelector('h1').focus({ preventScroll: true });
  /* «Reiniciar demo»: se pregunta por cada obra a la vez, después de pintar; cada fila suma su botón cuando responde. */
  todas.forEach(l => conocerReinicio(l.id).then(r => {
    const otras = r?.disponible && g.querySelector(`.in-obra[data-obra="${CSS.escape(l.id)}"] .in-otras`);
    if (otras && !otras.querySelector('.in-reini')) otras.insertAdjacentHTML('beforeend', botonReinicio(l.id));
  }));
  g.addEventListener('click', e => {
    const b = e.target.closest('.in-reini');
    if (!b) return;
    const l = todas.find(x => x.id === b.dataset.obra);
    if (l) abrirReinicio(l, b, async r => { await pintar(); avisarReinicio($('#inicio .in-cab'), l, r); });
  });
  /* «Limpiar demo»: toda la demo a su inicio. El enlace aparece solo si el GET responde (no en el modo ejemplo, ni con
     una API sin /demo/reiniciar); al tocarlo se vuelve a preguntar, para que la lista del diálogo sea la de ahora. */
  const limpiar = v.querySelector('.in-limpiar');
  if (!api.MOCK) api.demoTotal().then(g => { if (g?.ok && limpiar.isConnected) limpiar.hidden = false; }, () => {});
  limpiar.addEventListener('click', async () => {
    const g = await api.demoTotal().catch(() => null);
    if (!g?.ok) { limpiar.hidden = true; return; }
    abrirLimpieza(g, todas, limpiar, async r => { await pintar(); avisarLimpieza($('#inicio .in-cab'), r); });
  });
}

/* ---------- crear una licitación: una página con el aspecto de la ficha (?crear=1) ---------- */

/* Los campos y avisos de crear.js (nombre, obra, región con el selector propio e itemizado; o, al copiar, la obra de
   origen, el nombre de la copia y la región). Al crear, lleva a la ficha de la obra nueva. En modo ejemplo no se ofrece. */
const urlCrear = () => `${urlInicio()}${api.MOCK ? '&' : '?'}crear=1`;
const CONTROL_CREAR = { nombre: 'cNombre', obra: 'cObra', region: 'cRegion', itemizado: 'cItemizado', origen: 'crOrigen' };

async function pintarCrear() {
  const v = $('#inicio');
  document.title = 'Crear una licitación · Brickies by NextBrick';
  v.innerHTML = `<p class="fi-volver"><a href="${esc(urlInicio())}">← Tus obras</a></p>
    <div class="in-cab"><h1 tabindex="-1">Crear una licitación</h1>
      <p class="in-res">Uni recibe el itemizado y le pone a cada línea su código, para comparar las cotizaciones que vayan llegando. Después las sumas una a una desde la ficha de la obra.</p></div>
    <section class="fi-sumar cr" id="crCaja" aria-labelledby="crT"></section>`;
  v.querySelector('h1').focus({ preventScroll: true });
  const caja = v.querySelector('#crCaja');
  if (api.MOCK) {
    caja.innerHTML = '<div class="fi-sumar-cab"><h2 id="crT">En modo ejemplo no se pueden crear licitaciones</h2><p>Para eso hace falta la versión conectada.</p></div>';
    return;
  }
  const ls = await api.licitaciones().catch(() => []);
  const c = { copia: false, origen: '', nombre: '', obra: '', region: '', itemizado: null, estado: 'elige', error: null };
  const origen = () => ls.find(l => l.id === c.origen) || null;
  const nombreDe = o => [o.obra || o.nombre, o.obra ? o.nombre : ''].filter(Boolean).join(' · ');
  const pintarC = foco => {
    if (c.estado === 'enviando') {
      caja.innerHTML = `<div class="fi-sumar-cab" aria-busy="true"><h2 id="crT">${c.copia
        ? `Estoy copiando el itemizado para ${esc(sub.limpio(c.nombre))}…` : `Estoy ordenando el itemizado de ${esc(sub.limpio(c.nombre))}…`}</h2>
        <p>${c.copia ? 'Le paso cada línea con su código.' : `${esc(c.itemizado?.name)}. Le busco su código a cada línea; puede tardar un poco.`}</p></div>`;
      return;
    }
    const o = origen();
    const modos = ls.length ? `<div class="rc-crit cr-modo" role="group" aria-label="Cómo partir"><span>¿Cómo partes?</span>
        <button type="button" data-cr="nuevo" aria-pressed="${!c.copia}">Desde un itemizado</button>
        <button type="button" data-cr="copia" aria-pressed="${c.copia}">Copiar una obra que ya tienes</button></div>` : '';
    const elegirOrigen = c.copia ? `<div class="campo">${selector({ id: 'crOrigen', etiqueta: 'Obra que copias', accion: 'cr-origen', valor: c.origen,
        opciones: [{ valor: '', texto: 'Elige la obra' }, ...ls.map(l => ({ valor: l.id, texto: nombreDe(l) }))],
        attrs: c.error?.campo === 'origen' ? ' aria-invalid="true" aria-describedby="c-origen-aviso"' : '' })}${c.error?.campo === 'origen' ? `<p class="aviso" id="c-origen-aviso" role="alert">${esc(c.error.texto)}</p>` : ''}
        ${o ? `<p class="campo-n">Copio su itemizado${o.partidas ? `, con ${esc(o.partidas)} ${o.partidas === 1 ? 'partida' : 'partidas'} y sus códigos,` : ''} y su presupuesto, si lo tiene. No copio las cotizaciones, tus decisiones, la adjudicación ni las consultas: la copia parte limpia.</p>` : ''}</div>` : '';
    caja.innerHTML = `<div class="fi-sumar-cab"><h2 id="crT">${c.copia ? 'Copiar una obra' : 'Desde el itemizado del estudio'}</h2>
        <p>${c.copia ? 'Dame el nombre y la copio. La región la puedes cambiar.' : 'Pásame el itemizado (Excel o CSV) y armo la licitación.'}</p></div>
      ${modos}
      <form class="subir" id="crForm" novalidate>${elegirOrigen}${cre.campos(c)}</form>`;
    if (foco) caja.querySelector('#' + foco)?.focus();
  };
  caja.addEventListener('click', e => {
    const b = e.target.closest('button');
    if (!b || c.estado !== 'elige') return;
    if (b.dataset.cr) { c.copia = b.dataset.cr === 'copia'; c.error = null; pintarC(); caja.querySelector(`[data-cr="${b.dataset.cr}"]`)?.focus(); return; }
    if (b.dataset.accion === 'salir-creacion') location.href = urlInicio();
  });
  caja.addEventListener('input', e => {
    const campo = { 'nombre-licitacion': 'nombre', 'obra-licitacion': 'obra' }[e.target.dataset.accion];
    if (!campo) return;
    c[campo] = e.target.value;
    if (c.error?.campo === campo) { c.error = null; caja.querySelector(`#c-${campo}-aviso`)?.remove(); e.target.removeAttribute('aria-invalid'); }
  });
  caja.addEventListener('change', e => {
    const t = e.target;
    if (t.dataset.accion === 'region') { c.region = t.dataset.valor; if (c.error?.campo === 'region') { c.error = null; pintarC('cRegion'); } return; }
    if (t.dataset.accion === 'cr-origen') {
      c.origen = t.dataset.valor;
      const o = origen();
      if (o && (!c.region || c.copiaRegion === c.region)) c.region = c.copiaRegion = o.region || '';
      if (c.error?.campo === 'origen') c.error = null;
      pintarC('crOrigen');
      return;
    }
    if (t.dataset.accion === 'itemizado') elegirItemizado(t.files?.[0]);
  });
  const elegirItemizado = f => {
    if (!f) return;
    const mal = cre.errorItemizado(f);
    c.itemizado = mal ? null : f;
    c.error = mal ? { campo: 'itemizado', texto: mal } : null;
    pintarC();
    caja.querySelector('#cItemizado + label')?.focus?.();
  };
  caja.addEventListener('dragover', e => { const z = e.target.closest('.soltar'); if (z) { e.preventDefault(); z.classList.add('encima'); } });
  caja.addEventListener('dragleave', e => e.target.closest('.soltar')?.classList.remove('encima'));
  caja.addEventListener('drop', e => { if (!e.target.closest('.soltar')) return; e.preventDefault(); elegirItemizado(e.dataTransfer?.files?.[0]); });
  caja.addEventListener('submit', async e => {
    e.preventDefault();
    if (c.estado !== 'elige') return;   // sin doble envío
    c.error = c.copia && !origen() ? { campo: 'origen', texto: 'Elige la obra que copias.' } : cre.validar(c);
    if (c.error) { pintarC(CONTROL_CREAR[c.error.campo] || null); return; }
    c.estado = 'enviando';
    pintarC();
    let r;
    try {
      r = c.copia ? await api.copiarLicitacion(c.origen, cre.cuerpoCopia(c, origen()))
        : await api.crearLicitacion({ nombre: sub.limpio(c.nombre), obra: sub.limpio(c.obra), region: c.region }, c.itemizado);
    } catch (err) {
      const texto = err?.status === 429 && !err.detalle ? 'Se crearon demasiadas licitaciones seguidas. Espera un minuto y vuelve a intentarlo.' : err?.message || api.FALLO_NUESTRO;
      Object.assign(c, { estado: 'elige', error: { campo: null, texto } });
      pintarC();
      caja.querySelector('[type=submit]')?.focus();
      return;
    }
    location.assign(urlFicha(r.id) + '#sumar');   // la ficha de la obra nueva, con «Sumar una cotización» abierto
  });
  pintarC();
}

/* ---------- lo que llegó por correo: una página con el aspecto de la ficha (?correos=1) ---------- */

/* La bandeja de Uni (bandeja.js): cada correo con lo que pasó y, los que no supo a qué licitación van, «Asignar» en la
   misma línea (la licitación y el oferente). Al asignar se procesa como una subida y queda el enlace a la obra. */
const urlCorreos = () => `${urlInicio()}${api.MOCK ? '&' : '?'}correos=1`;
const B = { correos: null, error: null, asignar: null, asignado: null, licitaciones: [] };

async function pintarCorreos() {
  const v = $('#inicio');
  document.title = 'Correos · Brickies by NextBrick';
  v.innerHTML = `<p class="fi-volver"><a href="${esc(urlInicio())}">← Tus obras</a></p>
    <div class="in-cab"><h1 tabindex="-1" id="bT">${esc(ban.titulo(B))}</h1></div>
    <div id="bLista" class="bj" aria-live="polite"></div>`;
  v.querySelector('h1').focus({ preventScroll: true });
  const caja = v.querySelector('#bLista');
  const ctx = () => ({ licitaciones: B.licitaciones, mock: api.MOCK, urlFicha });
  const pintarB = foco => {
    v.querySelector('#bT').textContent = ban.titulo(B);
    caja.innerHTML = ban.lista(B, ctx());
    if (foco) (typeof foco === 'string' ? caja.querySelector(foco) : foco)?.focus();
  };
  const leerB = async () => {
    Object.assign(B, { correos: null, error: null });
    pintarB();
    try { [B.correos, B.licitaciones] = await Promise.all([api.bandeja(), api.licitaciones().catch(() => [])]); }
    catch (e) { B.error = e; }
    pintarB();
  };
  caja.addEventListener('click', e => {
    const b = e.target.closest('button[data-b]');
    if (!b || b.disabled) return;
    if (b.dataset.b === 'reintentar') return leerB();
    if (b.dataset.b === 'asignar') {
      const c = B.correos?.find(x => x.id === b.dataset.id);
      if (!c || B.asignar?.estado === 'enviando') return;
      Object.assign(B, { asignar: ban.asignar0(c, B.licitaciones), asignado: null });
      return pintarB('#' + ban.control('licitacion'));
    }
    if (b.dataset.b === 'cancelar' && B.asignar?.estado === 'elige') {
      const id = B.asignar.id;
      B.asignar = null;
      pintarB([...caja.querySelectorAll('[data-b=asignar]')].find(x => x.dataset.id === id));
    }
  });
  caja.addEventListener('input', e => {
    const a = B.asignar;
    if (e.target.dataset.accion !== 'correo-oferente' || a?.estado !== 'elige') return;
    a.oferente = e.target.value;
    if (a.error?.campo === 'oferente') { a.error = null; caja.querySelector('#b-oferente-aviso')?.remove(); e.target.removeAttribute('aria-invalid'); }
  });
  caja.addEventListener('change', e => {
    const a = B.asignar;
    if (e.target.dataset.accion !== 'correo-licitacion' || a?.estado !== 'elige') return;
    a.licitacion = e.target.dataset.valor;
    if (a.error?.campo === 'licitacion') { a.error = null; pintarB('#' + ban.control('licitacion')); }
  });
  caja.addEventListener('submit', async e => {
    e.preventDefault();
    const a = B.asignar;
    if (a?.estado !== 'elige') return;   // sin doble envío
    a.error = ban.validar(a);
    if (a.error) return pintarB('#' + ban.control(a.error.campo));
    a.estado = 'enviando';
    pintarB();
    const antes = new Set(((await api.getHallazgos(a.licitacion).catch(() => [])) || []).map(h => h.id));
    let r;
    try { r = await api.asignarCorreo(a.id, a.licitacion, sub.limpio(a.oferente)); }
    catch (err) {
      /* Ya procesado (o ya no está): la bandeja de nuevo, y lo que pasó en su línea. */
      if (err?.status === 409 || (err?.status === 404 && /correo/i.test(err.detalle || ''))) {
        B.correos = await api.bandeja().catch(() => B.correos);
        Object.assign(B, { asignar: null, asignado: { id: a.id, error: true, texto: err?.message || api.FALLO_NUESTRO, enlace: null } });
        return pintarB('#bAsignado');
      }
      const campo = err?.status === 400 ? 'oferente' : err?.status === 404 ? 'licitacion' : null;
      Object.assign(a, { estado: 'elige', error: { campo, texto: err?.message || api.FALLO_NUESTRO } });
      return pintarB(campo ? '#' + ban.control(campo) : '#bForm [type=submit]');
    }
    const hs = r.estado === 'procesado' ? await api.getHallazgos(r.licitacion_id).catch(() => []) : [];
    const nuevos = (hs || []).filter(h => !antes.has(h.id) && h.estado === 'pendiente');
    const enlace = r.estado !== 'procesado' ? null : nuevos[0]
      ? { href: urlPend(r.licitacion_id, nuevos[0]), texto: nuevos.length === 1 ? 'Revisarla' : 'Revisar la primera' }
      : { href: urlFicha(r.licitacion_id), texto: 'Ver la obra' };
    B.correos = B.correos.map(c => (c.id === r.id ? r : c));
    Object.assign(B, { asignar: null, asignado: ban.asignado(r, B.licitaciones, nuevos.length, enlace) });
    pintarB('#bAsignado');
  });
  await leerB();
}

/* ---------- «Reiniciar demo»: solo en las obras de demo (GET …/reiniciar-demo dice disponible) ---------- */

const REINICIO = {};   // id -> {p: la promesa del GET, valor: su respuesta (null si falló: sin botón)}
function conocerReinicio(id) {
  if (!REINICIO[id]) {
    const e = { valor: undefined };
    e.p = api.reinicioDemo(id).then(r => (e.valor = r), () => (e.valor = null));
    REINICIO[id] = e;
  }
  return REINICIO[id].p;
}
/* El botón, si ya se sabe que la obra lo tiene (al volver a pintar la lista o al filtrarla). */
const botonReinicio = id => {
  const r = REINICIO[id]?.valor;
  return r?.disponible ? `<button type="button" class="in-reini" data-obra="${esc(id)}" aria-haspopup="dialog">Reiniciar demo</button>` : '';
};

/* Lo que pasó al reiniciar, en una frase: lo que había y ya no está. */
function reinicioTxt(r) {
  const a = r?.antes || {}, d = r?.despues || {}, quito = [];
  if (a.decisiones > (d.decisiones || 0)) quito.push(plural(a.decisiones - (d.decisiones || 0), 'decisión', 'decisiones'));
  if (a.adjudicacion && !d.adjudicacion) quito.push('la adjudicación');
  if (a.cotizaciones_subidas > (d.cotizaciones_subidas || 0)) quito.push(plural(a.cotizaciones_subidas - (d.cotizaciones_subidas || 0), 'cotización', 'cotizaciones'));
  const lista = quito.length > 1 ? `${quito.slice(0, -1).join(', ')} y ${quito.at(-1)}` : quito[0];
  const vuelven = (d.cotizaciones_subidas || 0) > (a.cotizaciones_subidas || 0)
    ? `Quedan ${plural(d.cotizaciones_subidas, 'cotización subida', 'cotizaciones subidas')}.` : '';
  return [lista ? `Quité ${lista}.` : '', vuelven].filter(Boolean).join(' ') || 'No había nada que quitar.';
}
function avisarReinicio(donde, l, r) {
  if (!donde) return;
  const txt = r?.punto === 'sin_licitacion'
    ? `<b>${esc(l.obra || l.nombre)} ya no está en tus obras.</b> ${esc(reinicioTxt(r).replace(/^Quité /, 'Se fueron con ella ').replace(/^No había nada que quitar\.$/, ''))} Vuelve a aparecer cuando llegue el correo del guion.`
    : `<b>${esc(l.obra || l.nombre)} quedó como al inicio de la demo.</b> ${esc(reinicioTxt(r))}`;
  donde.insertAdjacentHTML('afterend', `<div class="fi-listo" role="status" tabindex="-1">${txt}</div>`);
  donde.parentElement.querySelector('.fi-listo')?.focus();
}

/* Lo que borra el reinicio según el punto: sin la licitación se va entera (vuelve con el correo del guion). */
const queBorra = punto => punto === 'sin_licitacion'
  ? 'Esto borra la licitación con todo lo que tiene: cotizaciones, decisiones y adjudicación. Vuelve a aparecer cuando llegue el correo del guion.'
  : 'Esto borra las decisiones, la adjudicación y las cotizaciones que llegaron después. Queda como al inicio de la demo.';

/* La confirmación, en un diálogo propio: el texto, el punto al que vuelve (si hay más de uno, a elegir) y los dos
   botones. Escape o un clic fuera lo cierran (salvo mientras reinicia); el foco queda adentro y vuelve al botón que lo
   abrió. listo(r): después de reiniciar, con la respuesta del POST. */
function abrirReinicio(l, desde, listo) {
  const info = REINICIO[l.id]?.valor;
  if (!info?.disponible) return;
  const puntos = info.puntos || [];
  let punto = info.punto_por_omision || puntos[0]?.punto || null, ocupado = false;
  const fondo = document.createElement('div');
  fondo.className = 'md-fondo';
  fondo.innerHTML = `<div class="md" role="dialog" aria-modal="true" aria-labelledby="mdT" aria-describedby="mdX">
      <h2 id="mdT">¿Reiniciar la demo?</h2>
      <p class="md-obra">${esc(l.obra || l.nombre)}</p>
      <p id="mdX">${esc(queBorra(punto))}</p>
      ${puntos.length > 1 ? `<div class="md-puntos" role="radiogroup" aria-labelledby="mdP"><p id="mdP" class="md-e">¿A qué momento vuelve?</p>
        ${puntos.map(p => `<button type="button" role="radio" class="md-op" data-punto="${esc(p.punto)}" aria-checked="${p.punto === punto}" tabindex="${p.punto === punto ? 0 : -1}"><i aria-hidden="true"></i><span>${esc(p.descripcion || p.punto)}</span></button>`).join('')}</div>`
        : puntos[0]?.descripcion ? `<p class="md-nota">${esc(puntos[0].descripcion)}</p>` : ''}
      <p class="md-err" role="alert"></p>
      <div class="md-acc"><button type="button" class="md-si">Reiniciar demo</button><button type="button" class="md-no">Cancelar</button></div>
    </div>`;
  document.body.append(fondo);
  const md = fondo.querySelector('.md'), si = md.querySelector('.md-si'), no = md.querySelector('.md-no'), err = md.querySelector('.md-err');
  const ops = [...md.querySelectorAll('.md-op')];
  const elegir = b => {
    punto = b.dataset.punto;
    md.querySelector('#mdX').textContent = queBorra(punto);
    ops.forEach(o => { const ok = o === b; o.setAttribute('aria-checked', String(ok)); o.tabIndex = ok ? 0 : -1; });
    b.focus();
  };
  ops.forEach((o, k) => {
    o.addEventListener('click', () => { if (!ocupado) elegir(o); });
    o.addEventListener('keydown', e => {
      const paso = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[e.key];
      if (paso && !ocupado) { e.preventDefault(); elegir(ops[(k + paso + ops.length) % ops.length]); }
    });
  });
  const cerrar = () => { if (ocupado) return; fondo.remove(); document.removeEventListener('keydown', teclas, true); desde?.isConnected && desde.focus(); };
  const teclas = e => {
    if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); cerrar(); return; }
    if (e.key !== 'Tab') return;
    const f = [...md.querySelectorAll('button:not([disabled])')].filter(b => b.tabIndex >= 0);
    if (!f.length) { e.preventDefault(); return; }
    if (e.shiftKey && document.activeElement === f[0]) { e.preventDefault(); f.at(-1).focus(); }
    else if (!e.shiftKey && document.activeElement === f.at(-1)) { e.preventDefault(); f[0].focus(); }
    else if (!md.contains(document.activeElement)) { e.preventDefault(); f[0].focus(); }
  };
  document.addEventListener('keydown', teclas, true);
  fondo.addEventListener('mousedown', e => { if (e.target === fondo) cerrar(); });
  no.addEventListener('click', cerrar);
  si.addEventListener('click', async () => {
    ocupado = true; err.textContent = '';
    si.disabled = no.disabled = true; si.textContent = 'Reiniciando…'; md.setAttribute('aria-busy', 'true');
    ops.forEach(o => o.setAttribute('aria-disabled', 'true'));
    let r;
    try { r = await api.reiniciarDemo(l.id, punto); } catch (e) {
      ocupado = false; si.disabled = no.disabled = false; si.textContent = 'Reiniciar demo'; md.removeAttribute('aria-busy');
      ops.forEach(o => o.removeAttribute('aria-disabled'));
      err.textContent = e?.status === 409 ? `No se pudo reiniciar: ${e.detalle || e.message}`.replace(/([^.])$/, '$1.')
        : e?.status === 422 ? `Ese punto no es de esta obra. ${e.detalle ? `(${e.detalle})` : ''}`.trim()
        : e?.message || api.FALLO_NUESTRO;
      si.focus();
      return;
    }
    ocupado = false;
    fondo.remove(); document.removeEventListener('keydown', teclas, true);
    delete REINICIO[l.id];
    await listo(r);
  });
  (ops.find(o => o.dataset.punto === punto) || no).focus();
}

/* «Limpiar demo»: lo que pasará, en frases, según el GET /demo/reiniciar. Las obras se nombran como en la lista (Mirador
   del Puerto, no «Sanitarias»); las que vuelven sin licitación y ya no estaban no se nombran (no cambian). */
function queLimpia(g, todas) {
  const nombre = x => { const l = todas.find(t => t.id === x.id); return l ? (l.obra || l.nombre) : x.nombre || x.id; };
  const rs = g.reiniciadas || [];
  const vuelven = rs.filter(r => r.punto !== 'sin_licitacion').map(nombre);
  const seVan = rs.filter(r => r.punto === 'sin_licitacion' && r.existe !== false).map(nombre);
  const borra = (g.borradas || []).map(b => `«${nombre(b)}»`);
  const nc = (g.correos_archivados || []).length, esas = new Set((g.correos_archivados || []).map(c => c.licitacion_id)).size > 1 ? 'esas licitaciones' : 'esa licitación';
  return [
    vuelven.length && `<b>${esc(enLista(vuelven))}</b> ${vuelven.length === 1 ? 'vuelve' : 'vuelven'} a su punto inicial: sin decisiones ni adjudicación.`,
    seVan.length && `<b>${esc(enLista(seVan))}</b> ${seVan.length === 1 ? 'desaparece' : 'desaparecen'} de tus obras hasta que llegue su correo del guion.`,
    borra.length && `Se ${borra.length === 1 ? 'borra la licitación creada' : 'borran las licitaciones creadas'} durante la demo: <b>${esc(enLista(borra))}</b>.`,
    nc && `${nc === 1 ? `El correo que trajo ${esas} sale` : `Los ${nc} correos que trajeron ${esas} salen`} de la bandeja.`
  ].filter(Boolean);
}

/* El diálogo de «Limpiar demo»: mismo patrón y estilos que el de «Reiniciar demo» por obra (Escape o un clic fuera
   cierran salvo mientras limpia, el foco queda adentro y vuelve al enlace). Si falla, el error queda en el diálogo y se
   puede reintentar (el POST es idempotente). listo(r): después de limpiar, con la respuesta del POST. */
function abrirLimpieza(g, todas, desde, listo) {
  let ocupado = false;
  const fondo = document.createElement('div');
  fondo.className = 'md-fondo';
  fondo.innerHTML = `<div class="md" role="dialog" aria-modal="true" aria-labelledby="mdT" aria-describedby="mdX">
      <h2 id="mdT">¿Limpiar toda la demo?</h2>
      <p id="mdX">Todas las obras quedan como al empezar la demo.</p>
      <ul class="md-lista">${queLimpia(g, todas).map(t => `<li>${t}</li>`).join('')}</ul>
      <p class="md-nota">El histórico de proveedores y las obras de ejemplo no se borran.</p>
      <p class="md-err" role="alert"></p>
      <div class="md-acc"><button type="button" class="md-si">Limpiar demo</button><button type="button" class="md-no">Cancelar</button></div>
    </div>`;
  document.body.append(fondo);
  const md = fondo.querySelector('.md'), si = md.querySelector('.md-si'), no = md.querySelector('.md-no'), err = md.querySelector('.md-err');
  const cerrar = () => { if (ocupado) return; fondo.remove(); document.removeEventListener('keydown', teclas, true); desde?.isConnected && desde.focus(); };
  const teclas = e => {
    if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); cerrar(); return; }
    if (e.key !== 'Tab') return;
    const f = [...md.querySelectorAll('button:not([disabled])')];
    if (!f.length) { e.preventDefault(); return; }
    if (e.shiftKey && document.activeElement === f[0]) { e.preventDefault(); f.at(-1).focus(); }
    else if (!e.shiftKey && document.activeElement === f.at(-1)) { e.preventDefault(); f[0].focus(); }
    else if (!md.contains(document.activeElement)) { e.preventDefault(); f[0].focus(); }
  };
  document.addEventListener('keydown', teclas, true);
  fondo.addEventListener('mousedown', e => { if (e.target === fondo) cerrar(); });
  no.addEventListener('click', cerrar);
  si.addEventListener('click', async () => {
    ocupado = true; err.textContent = '';
    si.disabled = no.disabled = true; si.textContent = 'Limpiando…'; md.setAttribute('aria-busy', 'true');
    let r;
    try { r = await api.limpiarDemo(); } catch (e) {
      ocupado = false; si.disabled = no.disabled = false; si.textContent = 'Limpiar demo'; md.removeAttribute('aria-busy');
      err.textContent = e?.status >= 500 ? 'No se pudo terminar de limpiar. Es seguro volver a intentarlo.' : e?.message || api.FALLO_NUESTRO;
      si.focus();
      return;
    }
    ocupado = false;
    fondo.remove(); document.removeEventListener('keydown', teclas, true);
    Object.keys(REINICIO).forEach(k => delete REINICIO[k]);
    await listo(r);
  });
  no.focus();
}

/* Lo que hizo «Limpiar demo», en una línea sobre la lista ya recargada. */
function avisarLimpieza(donde, r) {
  if (!donde) return;
  const rs = r?.reiniciadas || [];
  const vuelven = rs.filter(x => x.punto !== 'sin_licitacion').length;
  const seVan = rs.filter(x => x.punto === 'sin_licitacion' && x.existe !== false).length;
  const nb = (r?.borradas || []).length, nc = (r?.correos_archivados || []).length;
  const hechos = [
    vuelven && `${plural(vuelven, 'obra volvió', 'obras volvieron')} a su inicio`,
    seVan && `${plural(seVan, 'espera', 'esperan')} su correo`,
    nb && `${nb === 1 ? 'se borró 1 licitación creada' : `se borraron ${nb} licitaciones creadas`}`,
    nc && `${plural(nc, 'correo salió', 'correos salieron')} de la bandeja`
  ].filter(Boolean);
  const txt = hechos.length ? `${enLista(hechos)}.` : '';
  donde.insertAdjacentHTML('afterend', `<div class="fi-listo" role="status" tabindex="-1"><b>La demo quedó limpia.</b> ${esc(txt.charAt(0).toUpperCase() + txt.slice(1))}</div>`);
  donde.parentElement.querySelector('.fi-listo')?.focus();
}

/* ---------- ficha de una obra: un apartado por integrante ---------- */

const plural = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;

function apartado(l, c) {
  const pend = (l.hallazgos || []).filter(h => h.estado === 'pendiente' && integranteDe(h)?.id === c.id);
  const todos = l.hallazgos || [];
  let cuerpo, txt, ir = null;
  if (c.id === 'dell') {
    cuerpo = l.adjudicada ? '<p class="fi-nada">Ya se adjudicó. El ranking y el informe quedan a la vista.</p>'
      : l.pendientes ? `<p class="fi-nada">Recomienda con lo que hay. Cuando resuelvas ${plural(l.pendientes, 'decisión pendiente', 'decisiones pendientes')}, la recomendación queda firme.</p>`
      : '<p class="fi-nada">Todo revisado: su recomendación está lista para que adjudiques.</p>';
    txt = l.adjudicada ? 'Ver la adjudicación' : 'Ver la recomendación y adjudicar';
  } else if (c.id === 'cady') {
    cuerpo = l.adjudicada ? '<p class="fi-nada">Si el proyecto trae una vivienda, revisa cómo queda en su lote: la norma y los materiales o complementos que faltan.</p>'
      : '<p class="fi-nada">Después de la adjudicación, si el proyecto trae una vivienda, revisa cómo queda en su lote.</p>';
    txt = l.adjudicada ? 'Ver el lote' : 'Ver qué hará';
  } else {
    /* Sin pendientes: lo que ya decidiste de lo suyo (cada uno abre su página, como revisado). Si no hay nada, sin enlace. */
    const hechos = todos.filter(h => h.estado && h.estado !== 'pendiente' && integranteDe(h)?.id === c.id);
    const items = xs => `<ul class="fi-items">${xs.slice(0, 4).map(h => { const f = frasesDe(h, todos);
        return `<li><a class="fi-item" href="${esc(urlPend(l.id, h))}"><span class="fi-cod">${esc([f.codigo, corto(h)].filter(Boolean).join(' · '))}</span>${esc(f.titular)}</a></li>`; }).join('')}</ul>`
      + (xs.length > 4 ? `<p class="fi-mas">y ${plural(xs.length - 4, 'más', 'más')}</p>` : '');
    cuerpo = pend.length ? items(pend)
      : hechos.length ? `<p class="fi-nada">Nada pendiente. ${hechos.length === 1 ? 'Ya decidiste esto' : `Ya decidiste ${plural(hechos.length, 'cosa', 'cosas')}`}:</p>${items(hechos)}`
      : '<p class="fi-nada">Nada pendiente.</p>';
    txt = pend.length ? `Revisar ${plural(pend.length, 'pendiente', 'pendientes')}` : hechos.length ? 'Ver lo que decidiste' : '';
    ir = pend.length ? null : hechos[0] ? urlPend(l.id, hechos[0]) : '';
  }
  return `<section class="fi-ap" id="ap-${c.id}" style="--ac:${c.color};--af:${c.fondo}" aria-labelledby="fi-${c.id}">
    <header><span class="fi-mono" aria-hidden="true">${svg(c.id)}</span>
      <div><h2 id="fi-${c.id}">${esc(c.nombre)}</h2><p>${esc(c.rol)}</p></div>
      ${pend.length ? `<span class="fi-n" aria-label="${plural(pend.length, 'pendiente', 'pendientes')}">${pend.length}</span>` : ''}</header>
    ${cuerpo}
    ${ir === '' ? '' : `<a class="fi-ir" href="${esc(ir || (pend.length ? urlPend(l.id, pend[0]) : c.id === 'dell' ? urlEtapa(l.id, 'recomendacion') + (l.adjudicada ? '' : '#adjudicar') : urlEtapa(l.id, 'lote')))}">${esc(txt)} →</a>`}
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
  const sub = [l.obra ? mayusIni(l.especialidad || l.nombre) : '', l.comuna, REGIONES[l.region] === l.comuna ? '' : region(l.region)].filter(Boolean).join(' · ');
  const datos = [
    cotizacionesTxt(l),
    l.pendientes ? plural(l.pendientes, 'decisión te espera', 'decisiones te esperan') : 'nada pendiente',
    l.estado === 'abierta' && l.dias_para_cierre != null ? (l.dias_para_cierre <= 0 ? 'cierra hoy' : `cierra en ${plural(l.dias_para_cierre, 'día', 'días')}`) : '',
    l.invitados_pendientes > 0 && !l.adjudicada ? `${plural(l.invitados_pendientes, 'cotización', 'cotizaciones')} por llegar` : '',
    l.adjudicada ? 'adjudicada' : ''
  ].filter(Boolean);
  v.innerHTML = `<p class="fi-volver"><a href="${esc(urlInicio())}">← Tus obras</a><span class="fi-reini"></span></p>
    <div class="fi-cab"><div><h1 tabindex="-1">${esc(l.obra || l.nombre)}</h1><p class="in-lugar">${esc(sub)}${l.ficticio ? ' · <span class="in-fict">ficticia</span>' : ''}</p>
      <p class="fi-datos">${datos.map(esc).join(' · ')}</p></div>
      <div class="in-acc">${!l.adjudicada ? `<button type="button" class="in-sumar" aria-expanded="false" aria-controls="fiSumar">＋ Sumar cotización</button>` : ''}
      ${l.pendientes ? `<a class="in-si" href="${esc(urlPend(l.id, cola(l)[0]))}">Empezar a revisar →</a>`
        : `<a class="in-si" href="${esc(urlEtapa(l.id, l.adjudicada && l.obra ? 'lote' : 'recomendacion'))}">${l.adjudicada ? (l.obra ? 'Ver el lote' : 'Ver la adjudicación') : 'Ir a la recomendación'} →</a>`}</div></div>
    <section id="fiSumar" class="fi-sumar" hidden aria-labelledby="fiSumarT"></section>
    ${linea(l)}
    <div class="fi-grid">${CUADRILLA.map(c => apartado(l, c)).join('')}</div>`;
  document.title = `${l.obra || l.nombre} · Brickies by NextBrick`;
  formularioSumar(l, v);
  v.querySelector('h1').focus({ preventScroll: true });
  const ancla = location.hash && location.hash !== '#sumar' && v.querySelector(location.hash);
  if (ancla) { ancla.scrollIntoView({ block: 'start' }); ancla.classList.add('fi-foco'); }
  conocerReinicio(id).then(r => {
    const caja = r?.disponible && v.querySelector('.fi-reini');
    if (!caja || !caja.isConnected) return;
    caja.innerHTML = botonReinicio(id);
    caja.querySelector('button')?.addEventListener('click', e => abrirReinicio(l, e.currentTarget, async res => {
      await pintarFicha(id);
      avisarReinicio($('#inicio .fi-cab'), l, res);
    }));
  });
}

/* ---------- sumar una cotización: un formulario en la ficha ---------- */

/* Los campos y avisos de subir.js, dentro de la página de la obra. Al terminar, la ficha se
   vuelve a leer y arriba queda lo que encontró la cuadrilla. */
function formularioSumar(l, v) {
  const caja = v.querySelector('#fiSumar'), btn = v.querySelector('.in-sumar');
  if (!caja || !btn) return;
  const s = { oferente: '', rut: '', archivo: null, error: null, estado: 'elige' };
  const pintarF = () => {
    caja.innerHTML = `<div class="fi-sumar-cab"><h2 id="fiSumarT">Sumar una cotización</h2>
        <p>Uni la lee junto a las demás y los Brickies la revisan solos. Si ese oferente ya cotizó, reemplazo su cotización.</p></div>
      <form class="subir" novalidate>${sub.campos(s)}</form>`;
    const f = caja.querySelector('form');
    f.querySelector('#sOferente').addEventListener('input', e => { s.oferente = e.target.value; });
    f.querySelector('#sRut').addEventListener('input', e => { s.rut = e.target.value; });
    const elegir = file => { s.archivo = file || null; if (s.error?.campo === 'archivo') s.error = null; pintarF(); caja.querySelector('#sArchivo + label')?.focus?.(); };
    f.querySelector('#sArchivo').addEventListener('change', e => elegir(e.target.files?.[0]));
    const z = f.querySelector('.soltar');
    z.addEventListener('dragover', e => { e.preventDefault(); z.classList.add('encima'); });
    z.addEventListener('dragleave', () => z.classList.remove('encima'));
    z.addEventListener('drop', e => { e.preventDefault(); elegir(e.dataTransfer?.files?.[0]); });
    f.querySelector('[data-accion="salir-subida"]')?.addEventListener('click', () => cerrar());
    f.addEventListener('submit', e => { e.preventDefault(); enviar(); });
  };
  const abrir = () => { caja.hidden = false; btn.setAttribute('aria-expanded', 'true'); pintarF(); caja.scrollIntoView({ block: 'start', behavior: 'smooth' }); caja.querySelector('#sOferente')?.focus({ preventScroll: true }); };
  const cerrar = () => { caja.hidden = true; btn.setAttribute('aria-expanded', 'false'); btn.focus(); };
  btn.addEventListener('click', () => (caja.hidden ? abrir() : cerrar()));

  const enviar = async () => {
    s.error = sub.validar(s);
    if (s.error) { pintarF(); caja.querySelector('#' + sub.CONTROL[s.error.campo])?.focus(); return; }
    const oferente = sub.limpio(s.oferente);
    caja.innerHTML = `<div class="fi-sumar-cab" aria-busy="true"><h2 id="fiSumarT">Estoy leyendo la cotización de ${esc(oferente)}…</h2>
      <p>${esc(s.archivo.name)}. Después los Brickies vuelven a revisar la licitación con la oferta nueva; puede tardar más de un minuto.</p></div>`;
    let r;
    try {
      r = await api.subirCotizacion(l.id, s.archivo, oferente, sub.rutFormato(s.rut) || '');
    } catch (e) {
      s.error = { campo: e?.status === 400 && /\bRUT\b/.test(e?.detalle || '') ? 'rut' : null, texto: e?.message || api.FALLO_NUESTRO };
      pintarF();
      caja.querySelector('#fiSumarT')?.scrollIntoView({ block: 'start' });
      return;
    }
    const nuevos = r?.hallazgos_nuevos || [];
    const pend = nuevos.filter(h => !h.estado || h.estado === 'pendiente').length;
    const primero = nuevos.find(h => h?.id && (!h.estado || h.estado === 'pendiente'));
    let frase = { titular: `Sumé la cotización de ${r?.oferente || oferente}.`, detalle: '' };
    try { frase = subida(r, pend); } catch { /* con el titular de respaldo */ }
    await pintarFicha(l.id);
    const v2 = $('#inicio');
    v2.querySelector('.fi-cab')?.insertAdjacentHTML('afterend', `<div class="fi-listo" role="status" tabindex="-1"><b>${esc(frase.titular)}</b>${frase.detalle ? ` ${esc(frase.detalle)}` : ''}${primero ? ` <a href="${esc(urlPend(l.id, primero))}">Revisar ${pend === 1 ? 'la' : 'la primera'} →</a>` : ''}</div>`);
    v2.querySelector('.fi-listo')?.focus();
  };
  if (location.hash === '#sumar') abrir();
}

/* Los pendientes de la obra en el orden de la cuadrilla (Uni, Compi, Billi, Archi). */
const cola = l => CUADRILLA.flatMap(c => (l.hallazgos || []).filter(h => h.estado === 'pendiente' && integranteDe(h)?.id === c.id));

/* ---------- revisar un pendiente: una página con el aspecto de la ficha ---------- */

/* La frase del integrante, la evidencia y de dónde sale; Confirmar / Descartar con api.decidir; «Preguntarle al oferente»
   con el ciclo completo (borrador, «Ya la envié», la respuesta y lo que cambió: respuesta.js). Al decidir, pasa al
   siguiente pendiente de la obra. En un iva_o_moneda, además, se corrige la moneda o el IVA (moneda.js) en la misma página. */
const R = { l: null, hid: null, consultas: {}, consulta: null, temp: 0, norm: null };

async function pintarRevision(id, hid, { releer = true } = {}) {
  const v = $('#inicio');
  clearTimeout(R.temp);
  if (releer || !R.l || R.l.id !== id) {
    v.innerHTML = `<p class="fi-volver"><a href="${esc(urlFicha(id))}">← Ficha de la obra</a></p><div class="in-cab"><h1 tabindex="-1">Cargando el pendiente…</h1></div>`;
    let ls;
    try { ls = await api.licitaciones(); } catch (e) { v.querySelector('h1').textContent = `No pude leer la obra. ${e?.message || ''}`; return; }
    const base = ls.find(x => x.id === id);
    if (!base) { v.querySelector('h1').textContent = 'No encontré esa obra.'; return; }
    const [l, cs] = await Promise.all([leer(base), api.consultas(id).catch(() => [])]);
    R.l = l;
    R.consultas = Object.fromEntries((cs || []).map(k => [k.hallazgo_id, k]));
  }
  const l = R.l, todos = l.hallazgos || [];
  const q = cola(l);
  const h = todos.find(x => x.id === hid) || q[0];
  if (h && R.hid !== h.id) { R.consulta = null; if (R.norm?.hid !== h.id) R.norm = null; }
  R.hid = h?.id || null;
  if (!h) return pintarRevisado(l);
  const c = integranteDe(h) || CUADRILLA[0];
  const norm = R.norm?.hid === h.id ? R.norm : null;
  const cerradaMn = h.estado === 'normalizada' && norm ? mn.cerrada(h, norm) : null;   // la corrección lo hizo desaparecer
  const f = cerradaMn ? { ...frasesDe(h, todos), titular: cerradaMn.titular, detalle: cerradaMn.detalle } : frasesDe(h, todos);
  const hecho = h.estado && h.estado !== 'pendiente';
  const esMn = h.tipo === 'iva_o_moneda';
  const iq = q.findIndex(x => x.id === h.id);
  const suyos = q.filter(x => integranteDe(x)?.id === c.id);
  const sig = q[iq + 1] || q.find(x => x.id !== h.id) || null;
  const ant = iq > 0 ? q[iq - 1] : null;
  const k = R.consultas[h.id];
  const enCurso = ['enviada', 'respondida'].includes(k?.estado);
  const lista = (suyos.length ? suyos : [h]).map(x => {
    const fx = frasesDe(x, todos);
    return `<li><a class="rv-li${x.id === h.id ? ' ahora' : ''}" href="${esc(urlPend(l.id, x))}" data-p="${esc(x.id)}"${x.id === h.id ? ' aria-current="page"' : ''}><span class="fi-cod">${esc([fx.codigo, corto(x)].filter(Boolean).join(' · '))}</span>${esc(fx.titular)}</a></li>`;
  }).join('');
  v.innerHTML = `<p class="fi-volver"><a href="${esc(urlFicha(l.id))}">← ${esc(l.obra || l.nombre)}</a></p>
    ${linea(l, 'revision')}
    <div class="rv" style="--ac:${c.color};--af:${c.fondo};--c:${c.color}">
      <aside class="rv-lado fi-ap" aria-label="Pendientes de ${esc(c.nombre)}">
        <header><span class="fi-mono" aria-hidden="true">${svg(c.id)}</span><div><h2>${esc(c.nombre)}</h2><p>${esc(c.rol)}</p></div>
          ${suyos.length ? `<span class="fi-n">${suyos.length}</span>` : ''}</header>
        <ul class="fi-items">${lista}</ul>
      </aside>
      <article class="rv-main">
        <div class="rv-top"><span>${hecho ? 'Revisado' : `Pendiente ${iq + 1} de ${q.length} de la obra`}</span>
          <span class="rv-nav">${ant ? `<a href="${esc(urlPend(l.id, ant))}" data-p="${esc(ant.id)}">← Anterior</a>` : ''}${sig ? `<a href="${esc(urlPend(l.id, sig))}" data-p="${esc(sig.id)}">Siguiente →</a>` : ''}</span></div>
        <div class="fm-cod">${esc([f.codigo, corto(h)].filter(Boolean).join(' · '))}</div>
        <h1 tabindex="-1">${esc(f.titular)}</h1>
        ${f.detalle ? `<p class="rv-det">${esc(f.detalle)}</p>` : ''}
        ${cerradaMn ? '' : `<div class="rv-ev">${evidencia(h)}</div>
        <div class="fm-de">${deDonde(h)}</div>`}
        ${esMn && !hecho ? `<div id="rvNorm" class="rv-norm">${mn.panel(h, norm, null)}</div>` : ''}
        ${cerradaMn ? `<div class="fm-resp fm-ok" id="mnOk" role="status" tabindex="-1">${esc(cerradaMn.listo)}</div>`
          : hecho && h.estado !== 'respondida' ? `<div class="fm-resp fm-ok" role="status">${esc(h.estado === 'confirmada' ? f.rok : f.rno)}</div>` : '<div class="fm-resp" role="status"></div>'}
        <div class="fm-acc rv-acc"${!hecho && mn.abierta(norm) ? ' hidden' : ''}>${hecho
          ? h.estado === 'respondida' ? '' : (sig ? `<a class="fm-si" href="${esc(urlPend(l.id, sig))}" data-p="${esc(sig.id)}">Siguiente pendiente →</a>` : `<a class="fm-si" href="${esc(urlFicha(l.id))}">Volver a la ficha</a>`)
          : `<button type="button" class="fm-si" data-d="confirmar">${esc(f.ok || 'Confirmar')}</button><button type="button" class="fm-no" data-d="descartar">${esc(f.no || 'Descartar')}</button>`}
          ${!hecho && esMn ? `<button type="button" class="fm-no" data-mn="abrir" aria-controls="rvNorm">Corregir la moneda o el IVA</button>` : ''}
          ${!hecho && f.consulta && !enCurso ? `<button type="button" class="fm-no" data-r="consulta" aria-controls="rvConsulta" aria-expanded="${R.consulta?.hid === h.id}">Preguntarle al oferente</button>` : ''}
          ${!hecho && sig ? `<a class="fm-saltar" href="${esc(urlPend(l.id, sig))}" data-p="${esc(sig.id)}">Verlo después →</a>` : ''}</div>
        <div id="rvConsulta" class="rv-consulta">${consultaRv(h)}</div>
      </article>
    </div>`;
  document.title = `${f.titular.slice(0, 60)} · ${l.obra || l.nombre} · Brickies by NextBrick`;
  v.querySelector('h1').focus({ preventScroll: true });
}

function consultaRv(h) {
  const c = R.consulta;
  if (!c || c.hid !== h.id) return resp.estado(R.consultas[h.id], h, api.MOCK);
  if (c.estado === 'responde' || c.estado === 'registrando') return resp.formulario(c, h);
  if (c.estado === 'respondida') return resp.resultado(c, !(R.l.hallazgos || []).some(x => x.id === h.id && x.estado === 'pendiente'));
  if (c.estado === 'cargando') return '<div class="consulta" aria-busy="true"><p>Redactando el borrador…</p></div>';
  if (c.estado === 'error') return `<div class="consulta" role="alert"><p>No pude redactar la consulta. ${esc(c.error?.message || '')}</p>
    <div class="acc"><button class="si" data-r="consulta">Reintentar</button><button data-accion="cerrar-consulta">Cerrar</button></div></div>`;
  const d = c.datos || {};
  return `<section class="consulta" aria-label="Borrador de consulta al oferente">
    <div class="consulta-t">Borrador de consulta. Brickies no envía nada: lo revisas, lo copias y lo mandas tú.</div>
    <dl><dt>Para</dt><dd>${esc(d.oferente)}</dd><dt>Asunto</dt><dd>${esc(d.asunto)}</dd></dl>
    <div class="consulta-c">${esc(d.cuerpo)}</div>
    <div class="consulta-n">${d.generado_por === 'modelo' ? 'Lo redactó la inteligencia artificial; cada cifra se verificó contra el hallazgo.' : 'Plantilla con las cifras del hallazgo.'}</div>
    <div class="consulta-n">Los Brickies no le escriben a ningún oferente: la mandas tú desde tu correo. Cuando la mandes, avísame y quedo esperando su respuesta.</div>
    ${c.aviso ? `<p class="aviso" role="alert">${esc(c.aviso)}</p>` : ''}
    <div class="acc"><button class="si" data-r="copiar">Copiar</button><button data-r="enviada"${c.estado === 'marcando' ? ' disabled' : ''}>Ya la envié</button><button data-accion="cerrar-consulta"${c.estado === 'marcando' ? ' disabled' : ''}>Cerrar</button><span class="copiado" id="rvCopiado" role="status"></span></div>
  </section>`;
}

function pintarConsultaRv() {
  const h = (R.l?.hallazgos || []).find(x => x.id === R.hid);
  const slot = $('#rvConsulta');
  if (!h || !slot) return;
  slot.innerHTML = consultaRv(h);
  const b = document.querySelector('[data-r=consulta]');
  if (b) { b.disabled = R.consulta?.estado === 'cargando'; b.setAttribute('aria-expanded', String(R.consulta?.hid === h.id)); }
}

function pintarRevisado(l) {
  const v = $('#inicio');
  const dell = CUADRILLA.find(c => c.id === 'dell');
  v.innerHTML = `<p class="fi-volver"><a href="${esc(urlFicha(l.id))}">← ${esc(l.obra || l.nombre)}</a></p>
    <div class="rv-fin fi-ap" style="--ac:${dell.color};--af:${dell.fondo}">
      <header><span class="fi-mono" aria-hidden="true">${svg('dell')}</span><div><h2>${esc(dell.nombre)}</h2><p>${esc(dell.rol)}</p></div></header>
      <div class="rv-fin-c"><h1 tabindex="-1">Revisaste todo lo pendiente de esta obra.</h1>
        <p>Con tus decisiones, mi recomendación queda firme. Cuando quieras, adjudicas.</p>
        <div class="fm-acc"><a class="fm-si" href="${esc(urlEtapa(l.id, 'recomendacion'))}">Ver la recomendación y adjudicar →</a><a class="fm-saltar" href="${esc(urlFicha(l.id))}">Volver a la ficha</a></div></div>
    </div>`;
  v.querySelector('h1').focus({ preventScroll: true });
}

/* Ir a otro pendiente sin recargar: la URL cambia (se puede volver con «atrás»). */
function irA(hid, { releer = false } = {}) {
  history.pushState({ p: hid }, '', urlPend(R.l.id, hid));
  pintarRevision(R.l.id, hid, { releer });
  scrollTo({ top: 0 });
}

async function decidirRv(d) {
  const h = (R.l.hallazgos || []).find(x => x.id === R.hid);
  if (!h) return;
  const v = $('#inicio');
  v.querySelectorAll('.rv-acc button').forEach(b => { b.disabled = true; });
  const caja = v.querySelector('.fm-resp');
  try {
    const r = await api.decidir(h.id, d, R.l.id);
    Object.assign(h, r || {}, { estado: r?.estado || (d === 'confirmar' ? 'confirmada' : 'descartada') });
  } catch (e) {
    caja.className = 'fm-resp fm-error';
    caja.textContent = `No pude guardar tu decisión. ${e?.message || ''}`;
    v.querySelectorAll('.rv-acc button').forEach(b => { b.disabled = false; });
    return;
  }
  const l = R.l;
  l.pendientes = cola(l).length;
  const sig = cola(l).find(x => integranteDe(x)?.id === integranteDe(h)?.id) || cola(l)[0] || null;
  pintarRevision(l.id, h.id, { releer: false });
  if (h.tipo === 'codigo_dudoso') return;   // aprendió una palabra: que se alcance a leer, sin avanzar solo
  R.temp = setTimeout(() => { if (R.hid === h.id) (sig ? irA(sig.id) : (history.pushState({}, '', urlFicha(l.id) + `&p=fin`), pintarRevisado(l))); },
    matchMedia('(prefers-reduced-motion: reduce)').matches ? 2600 : 1600);
}

async function pedirConsultaRv() {
  const hid = R.hid;
  R.consulta = { hid, estado: 'cargando' };
  pintarConsultaRv();
  let nuevo;
  const h = (R.l?.hallazgos || []).find(x => x.id === hid);
  try { nuevo = { hid, estado: 'listo', datos: borradorPulido(await api.consulta(R.l.id, hid), h) }; }
  catch (e) { nuevo = { hid, estado: 'error', error: e }; }
  if (R.consulta?.hid !== hid) return;
  R.consulta = nuevo;
  pintarConsultaRv();
  $('#rvConsulta .consulta')?.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
}

async function marcarEnviadaRv() {
  const c = R.consulta;
  if (!c || c.estado !== 'listo') return;
  Object.assign(c, { estado: 'marcando', aviso: null });
  pintarConsultaRv();
  try {
    R.consultas[c.hid] = await api.marcarConsultaEnviada(R.l.id, c.hid, c.datos.asunto, c.datos.cuerpo);
    R.consulta = null;
    pintarRevision(R.l.id, c.hid, { releer: false });
    $('#rvConsulta .consulta')?.focus({ preventScroll: true });
  } catch (e) {
    Object.assign(c, { estado: 'listo', aviso: e?.message || api.FALLO_NUESTRO });
    pintarConsultaRv();
  }
}

async function registrarRv() {
  const c = R.consulta;
  const h = (R.l.hallazgos || []).find(x => x.id === c?.hid);
  if (!c || !h || c.estado !== 'responde') return;
  c.error = resp.validar(c, h);
  if (c.error) { pintarConsultaRv(); $('#' + resp.campoId(c.error.campo))?.focus(); return; }
  c.estado = 'registrando';
  pintarConsultaRv();
  let r;
  try { r = await api.responderConsulta(R.l.id, h.id, resp.cuerpo(c, h, null)); }
  catch (e) { Object.assign(c, { estado: 'responde', error: { campo: null, texto: e?.message || api.FALLO_NUESTRO } }); pintarConsultaRv(); return; }
  const antes = { ...h, ...(r.hallazgo_antes || {}) };
  /* La respuesta pudo cambiar cifras, cerrar el hallazgo o cambiarle el id (p. ej. de cantidad baja a alta). */
  const ls = await api.licitaciones().catch(() => null);
  const base = ls?.find(x => x.id === R.l.id);
  if (base) R.l = await leer(base);
  const cs = await api.consultas(R.l.id).catch(() => null);
  if (cs) R.consultas = Object.fromEntries(cs.map(k => [k.hallazgo_id, k]));
  const nuevoId = r.hallazgo_cambio_id && r.id_nuevo && (R.l.hallazgos || []).some(x => x.id === r.id_nuevo) ? r.id_nuevo : null;
  const hid = nuevoId || h.id;
  if (!(R.l.hallazgos || []).some(x => x.id === hid))   // cerrado: se ve como estaba, sin botones, con lo que cambió
    R.l.hallazgos = [...(R.l.hallazgos || []), { ...antes, estado: 'respondida' }];
  if (nuevoId) history.replaceState({}, '', urlPend(R.l.id, nuevoId));
  await pintarRevision(R.l.id, hid, { releer: false });
  R.consulta = { hid, estado: 'respondida', r, antes };
  pintarConsultaRv();
  $('#rResultado')?.focus({ preventScroll: true });
}

/* ---------- moneda e IVA a mano (iva_o_moneda): moneda.js ---------- */

const hallazgoNorm = () => (R.l?.hallazgos || []).find(x => x.id === (R.norm?.hid ?? R.hid)) || null;   // sin R.norm (Cancelar): el de la página
function pintarNormRv(foco) {
  const h = hallazgoNorm(), slot = $('#rvNorm');
  if (!h || !slot) return;
  slot.innerHTML = mn.panel(h, R.norm, null);
  const acc = $('#inicio .rv-acc');
  if (acc) acc.hidden = mn.abierta(R.norm);
  if (foco) slot.querySelector(foco)?.focus();
}
function abrirNormRv() {
  const h = (R.l?.hallazgos || []).find(x => x.id === R.hid);
  if (!h) return;
  clearTimeout(R.temp);
  R.norm = { hid: h.id, estado: 'elige', ...mn.leida(h, null), error: null };
  pintarNormRv('#mnMoneda');
  $('#mnForm')?.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
}
/* La API la vuelve a llevar a neto en CLP y recalcula: se relee la obra. Si el hallazgo desaparece, la página queda con
   lo que cambió y «Siguiente pendiente →». */
async function enviarNormRv() {
  const n = R.norm, h = hallazgoNorm();
  if (!h || n?.estado !== 'elige') return;   // sin doble envío
  const antes = mn.leida(h, null);
  n.error = mn.validar(n, antes);
  if (n.error) return pintarNormRv('#mnMoneda');
  n.estado = 'enviando';
  pintarNormRv();
  const lic0 = await api.getLicitacion(R.l.id).catch(() => null);
  const netoAntes = lic0?.cotizaciones?.find(c => c.oferente === h.oferente)?.neto_ofertado ?? null;
  let cot;
  try { cot = await api.corregirMoneda(R.l.id, h.oferente, mn.cuerpo(n, antes)); }
  catch (e) {
    if (R.norm !== n) return;
    Object.assign(n, { estado: 'elige', error: { texto: e?.message || api.FALLO_NUESTRO } });
    return pintarNormRv('[type=submit]');
  }
  const ls = await api.licitaciones().catch(() => null);
  const base = ls?.find(x => x.id === R.l.id);
  if (base) R.l = await leer(base);
  if (R.norm !== n) return;
  const sigue = (R.l.hallazgos || []).some(x => x.id === h.id && x.estado === 'pendiente');
  Object.assign(n, { estado: 'listo', cot, netoAntes, cerrado: !sigue });
  if (!sigue) R.l.hallazgos = [...(R.l.hallazgos || []).filter(x => x.id !== h.id), { ...h, estado: 'normalizada' }];
  await pintarRevision(R.l.id, h.id, { releer: false });
  $('#mnOk')?.focus({ preventScroll: true });
}

/* Los clics, formularios y campos de la página de revisión (delegados en #inicio). */
function escucharRevision(v) {
  v.addEventListener('click', e => {
    if (!PEND && !new URLSearchParams(location.search).has('p')) return;
    const a = e.target.closest('a[data-p]');
    if (a && !e.metaKey && !e.ctrlKey && !e.shiftKey) { e.preventDefault(); irA(a.dataset.p); return; }
    const b = e.target.closest('button');
    if (!b) return;
    if (b.dataset.d) return decidirRv(b.dataset.d);
    if (b.dataset.mn === 'abrir') return abrirNormRv();
    if (b.dataset.mn === 'no') { if (R.norm?.estado === 'elige') { R.norm = null; pintarNormRv(); $('[data-mn=abrir]')?.focus(); } return; }
    if (b.dataset.r === 'consulta') return pedirConsultaRv();
    if (b.dataset.r === 'copiar') {
      const d = R.consulta?.datos;
      if (!d) return;
      navigator.clipboard.writeText(`Para: ${d.oferente}\nAsunto: ${d.asunto}\n\n${d.cuerpo}`)
        .then(() => true, () => false).then(ok => { const s = $('#rvCopiado'); if (s) s.textContent = ok ? 'Copiado.' : 'No pude copiar: selecciona el texto y cópialo a mano.'; });
      return;
    }
    if (b.dataset.r === 'enviada') return marcarEnviadaRv();
    const acc = b.dataset.accion;
    if (acc === 'cerrar-consulta') { R.consulta = null; pintarRevision(R.l.id, R.hid, { releer: false }); return; }
    if (acc === 'llego-respuesta') { R.consulta = { hid: R.hid, estado: 'responde', texto: '', cantidad: '', precio: '', error: null }; pintarConsultaRv(); $('#rTexto')?.focus(); return; }
    if (acc === 'seguir-consulta') { const yo = integranteDe((R.l.hallazgos || []).find(x => x.id === R.hid) || {})?.id; const sig = cola(R.l).find(x => integranteDe(x)?.id === yo) || cola(R.l)[0]; R.consulta = null; sig ? irA(sig.id) : pintarRevisado(R.l); }
  });
  v.addEventListener('input', e => {
    const t = e.target;
    if (t.dataset.accion === 'respuesta' && R.consulta) R.consulta[t.dataset.campo] = t.value;
  });
  v.addEventListener('change', e => {
    const t = e.target, n = R.norm;
    if ((t.dataset.accion === 'mn-moneda' || t.dataset.accion === 'mn-iva') && n?.estado === 'elige') {
      n[t.dataset.accion === 'mn-moneda' ? 'moneda' : 'iva'] = t.dataset.valor;
      if (n.error) { n.error = null; $('#mnAviso')?.remove(); }
    }
  });
  v.addEventListener('submit', e => {
    if (e.target.id === 'mnForm') { e.preventDefault(); enviarNormRv(); return; }
    if (e.target.id !== 'rForm') return;
    e.preventDefault();
    registrarRv();
  });
  addEventListener('popstate', () => {
    const p = new URLSearchParams(location.search);
    if (p.get('obra') && p.get('p') && R.l) pintarRevision(R.l.id, p.get('p'), { releer: false });
    else if (p.get('obra')) location.reload();
  });
}

/* ---------- la línea de tiempo del proceso, cliqueable, en cada página de la obra ---------- */

/* l.etapa: hasta dónde llegó la obra (hecha / ahora); aqui: la página que se está viendo. Cada paso lleva a su página:
   cotizaciones (el formulario de la ficha), revisión (el primer pendiente), recomendación y adjudicación (Dell), lote (Cady). */
function linea(l, aqui = null) {
  const k = ETAPAS.findIndex(e => e.id === l.etapa);
  const primero = cola(l)[0];
  const destino = {
    recepcion: urlFicha(l.id) + '#sumar',
    revision: primero ? urlPend(l.id, primero) : urlFicha(l.id),
    recomendacion: urlEtapa(l.id, 'recomendacion'),
    adjudicacion: urlEtapa(l.id, 'recomendacion') + '#adjudicar',
    lote: urlEtapa(l.id, 'lote')
  };
  return `<nav class="in-proc in-linea" aria-label="Proceso de la obra"><ol>${ETAPAS.map((e, i) => {
    const cls = [i < k ? 'hecha' : i === k ? 'ahora' : '', e.id === aqui ? 'aqui' : ''].filter(Boolean).join(' ');
    return `<li class="${cls}"><a href="${esc(destino[e.id])}"${e.id === aqui ? ' aria-current="page"' : ''}><i aria-hidden="true"></i>${esc(e.txt)}</a></li>`;
  }).join('')}</ol></nav>`;
}

async function leerObra(id, v, cargando) {
  v.innerHTML = `<p class="fi-volver"><a href="${esc(urlFicha(id))}">← Ficha de la obra</a></p><div class="in-cab"><h1 tabindex="-1">${esc(cargando)}</h1></div>`;
  let ls;
  try { ls = await api.licitaciones(); } catch (e) { v.querySelector('h1').textContent = `No pude leer la obra. ${e?.message || ''}`; return null; }
  const base = ls.find(x => x.id === id);
  if (!base) { v.querySelector('h1').textContent = 'No encontré esa obra.'; return null; }
  return leer(base);
}

/* Los criterios que pesan pero que ningún oferente trae (p. ej. una licitación de datos públicos: sin cumplimiento, plazo
   ni seguridad registrados): se dice que ese peso no cambia el orden, para que cambiar de criterio no parezca roto. */
function sinDatosTxt(r, os) {
  const ks = Object.keys(r.pesos || {}).filter(k => k !== 'precio_ajustado' && r.pesos[k] > 0
    && os.length && os.every(o => o.por_criterio && k in o.por_criterio && o.por_criterio[k] == null));
  if (!ks.length) return '';
  const xs = ks.map(k => k.replace(/_/g, ' '));
  const txt = xs.length < 2 ? xs[0] : `${xs.slice(0, -1).join(', ')} ni ${xs.at(-1)}`;
  return ` Ningún oferente trae datos de ${txt}: ese peso no cambia el orden.`;
}

/* El historial de un oferente en el ranking (lo escribe la API). Si el historial cargado es de adjudicaciones públicas
   (no contratos contigo), «Sin historia contigo» se dice como lo que es: no aparece en ese historial. */
function historialTxt(o, os) {
  const publico = os.some(x => /adjudicaci/i.test(x.historial || ''));
  if (o.sin_historia && (!o.historial || /contigo/i.test(o.historial))) return publico ? 'Sin adjudicaciones en el historial' : 'Sin historia contigo';
  return o.historial || '';
}

const banda = (c, extra = '') => `<header class="rc-banda"><span class="fi-mono" aria-hidden="true">${svg(c.id)}</span><div><h2>${esc(c.nombre)}</h2><p>${esc(c.rol)}</p></div>${extra}</header>`;
const PRESET = 'nb.preset';
const presetActual = () => { try { return sessionStorage.getItem(PRESET) || 'equilibrado'; } catch { return 'equilibrado'; } };

/* ---------- Recomendación y adjudicación (Dell) ---------- */

async function pintarDell(id, { l = null, conf = null, aviso = '' } = {}) {
  const v = $('#inicio');
  l ??= await leerObra(id, v, 'Dell está ponderando las ofertas…');
  if (!l) return;
  const preset = presetActual();
  let r;
  try { r = await api.getRanking(id, preset); } catch (e) { v.querySelector('h1').textContent = `No pude armar la recomendación. ${e?.message || ''}`; return; }
  const dell = CUADRILLA.find(c => c.id === 'dell'), billi = CUADRILLA.find(c => c.id === 'billi'), archi = CUADRILLA.find(c => c.id === 'archi');
  const os = [...(r.oferentes || [])].sort((a, b) => a.posicion - b.posicion);
  const adj = l.adjudicada ? (await api.getLicitacion(id).catch(() => null))?.adjudicacion?.oferente || '' : '';
  const n = l.pendientes;
  const quien = api.autor();
  const clp = x => '$' + Math.round(x).toLocaleString('es-CL');
  const adjudicacion = l.adjudicada
    ? `<div class="fm-resp fm-ok">Adjudicado${adj ? ` a ${esc(adj)}` : ''}${quien ? `, a nombre de ${esc(quien)}` : ''}. ${esc(billi.nombre)} guarda los precios en UF de hoy y ${esc(archi.nombre)} registrará aumentos y atrasos al cierre.</div>
       <div class="fm-acc">${l.obra ? `<a class="fm-si" href="${esc(urlEtapa(id, 'lote'))}">Siguiente: ¿qué le pide el lote? →</a>` : ''}<a class="fm-saltar" href="${esc(api.informe(id, preset))}">Descargar el informe de adjudicación (PDF)</a></div>`
    : !os.length ? '<p class="rv-det">Todavía no hay ofertas que adjudicar.</p>'
    : `${n ? `<p class="aviso-pend" role="note"><b>${n === 1 ? 'Queda 1 decisión' : `Quedan ${n} decisiones`} sin revisar.</b> La recomendación puede cambiar cuando las resuelvas. <a href="${esc(urlPend(id, cola(l)[0]))}">Revisarlas primero →</a></p>` : ''}
       <form class="rc-adj" novalidate>
         <div class="campo">${selector({ id: 'rcQuien', etiqueta: 'Oferente a adjudicar', accion: 'rc-quien',
           opciones: os.map(o => ({ valor: o.oferente, texto: `${o.posicion}.º · ${corto(o)}` })),
           valor: conf || os.find(o => o.posicion === 1)?.oferente })}</div>
         <button type="submit" class="fm-si"${conf ? ' disabled' : ''}>Adjudicar</button>
       </form>
       ${conf ? `<div class="conf-adj" role="alertdialog" aria-labelledby="rcConfT"><p id="rcConfT"><b>¿Adjudicar a ${esc(corto({ oferente: conf }))}?</b> Queda registrada${quien ? ` a nombre de ${esc(quien)}` : ''}${n ? ` con ${n === 1 ? '1 decisión pendiente' : `${n} decisiones pendientes`}` : ''}.</p>
         <div class="fm-acc"><button type="button" class="fm-si" data-adj="si">Sí, adjudicar</button><button type="button" class="fm-no" data-adj="no">Cancelar</button></div></div>` : ''}
       ${aviso ? `<p class="fm-resp fm-error" role="alert">${esc(aviso)}</p>` : ''}
       <p class="rc-nota">Adjudicas tú. Los Brickies no adjudican ni le escriben a ningún oferente.</p>`;
  v.innerHTML = `<p class="fi-volver"><a href="${esc(urlFicha(id))}">← ${esc(l.obra || l.nombre)}</a></p>
    ${linea(l, l.adjudicada ? 'adjudicacion' : 'recomendacion')}
    <div class="rc rc-dos" style="--ac:${dell.color};--af:${dell.fondo}">
      <section class="rc-caja fi-ap" aria-labelledby="rcT">
        ${banda(dell)}
        <div class="rc-c">
          <h1 id="rcT" tabindex="-1">${esc(os.length ? recomendacion(r) : 'Todavía no hay ofertas para recomendar.')}</h1>
          ${os.length ? `<p class="rv-det">${esc(resumen(r, l.hallazgos || []))}</p>` : ''}
          <div class="rc-crit" role="group" aria-label="Criterio"><span>¿Qué pesa más en esta obra?</span>${PRESETS.map(p =>
            `<button type="button" data-preset="${esc(p)}" aria-pressed="${p === preset}">${esc(presetTxt(p))}</button>`).join('')}</div>
          <ol class="rc-rk">${os.map(o => `<li${o.posicion === 1 ? ' class="uno"' : ''}><span class="rc-p">${esc(o.posicion)}</span>
              <span class="rc-n"><b title="${esc(o.oferente)}">${esc(corto(o))}</b><small>${esc(historialTxt(o, os))}${o.posicion_por_precio !== o.posicion ? ` · era ${esc(o.posicion_por_precio)}.º por precio` : ''}</small></span>
              <span class="rc-m">${o.ajustado !== o.ofertado ? `<s>${esc(clp(o.ofertado))}</s>` : ''}${esc(clp(o.ajustado))}</span>
              <span class="rc-pt" aria-label="${esc(o.puntaje)} puntos">${esc(o.puntaje)}</span></li>`).join('')}</ol>
          <p class="rc-nota">Pesos: ${esc(pesosTxt(r.pesos))}. Monto mostrado: ajustado por cantidad; tachado, el ofertado.${esc(sinDatosTxt(r, os))}</p>
          ${os.length ? `<p class="rc-desc"><a href="${esc(api.cuadro(id, preset))}">Descargar el cuadro comparativo (Excel)</a></p>` : ''}
        </div>
      </section>
      <section class="rc-caja fi-ap rc-lat" id="adjudicar" aria-labelledby="rcAdjT">
        <div class="rc-c"><h2 id="rcAdjT" class="rc-h2">Adjudicación</h2>${adjudicacion}</div>
      </section>
    </div>`;
  document.title = `Recomendación · ${l.obra || l.nombre} · Brickies by NextBrick`;
  v.querySelectorAll('[data-preset]').forEach(b => b.addEventListener('click', () => {
    try { sessionStorage.setItem(PRESET, b.dataset.preset); } catch { /* sigue */ }
    pintarDell(id, { l });
  }));
  v.querySelector('.rc-adj')?.addEventListener('submit', e => { e.preventDefault(); pintarDell(id, { l, conf: v.querySelector('#rcQuien').dataset.valor }); });
  v.querySelector('[data-adj=no]')?.addEventListener('click', () => pintarDell(id, { l }));
  v.querySelector('[data-adj=si]')?.addEventListener('click', async ev => {
    ev.target.disabled = true;
    try { await api.adjudicar(id, conf, preset); }
    catch (e) { return pintarDell(id, { l, aviso: `No pude adjudicar. ${e?.message || ''}` }); }
    await pintarDell(id);
    $('#adjudicar')?.scrollIntoView({ block: 'start' });
  });
  if (conf) v.querySelector('[data-adj=si]')?.focus();
  else if (location.hash === '#adjudicar') v.querySelector('#adjudicar')?.scrollIntoView({ block: 'start' });
  else v.querySelector('h1').focus({ preventScroll: true });
}

/* ---------- Lote (Cady): el plano, la norma y el DXF en el aspecto nuevo ---------- */

/* A la izquierda la vivienda, el régimen y los lotes ordenados por /inicio; a la derecha, el lote elegido: el veredicto,
   el plano (planta o 3D), lo que revisó de la norma, los complementos y el DXF; si el puente local
   con AutoCAD responde, también su enlace. */
const K = { id: null, l: null, ini: null, vit: null, lote: null, regimen: 'general', vista: 'planta', r: null, error: '', proyectos: null };
const uf = v => v == null ? 'sin precio' : `${Number(v).toLocaleString('es-CL', { maximumFractionDigits: 2 })} UF`;

async function pintarCady(id) {
  const v = $('#inicio');
  const l = await leerObra(id, v, 'Cady está buscando el lote…');
  if (!l) return;
  Object.assign(K, { id, l, ini: null, r: null, error: '' });
  try { K.ini = await api.cadInicio(id, presetActual()); } catch (e) { K.error = e?.message || ''; }
  if (!K.proyectos) K.proyectos = await api.cadProyectos().then(r => r?.proyectos || []).catch(() => []);
  if (l.adjudicada && !sinVivienda()) {
    K.vit = K.ini?.proyecto_tipo?.vit || null;
    K.lote = K.ini?.lotes?.lote_inicial || K.ini?.lotes?.candidatos?.[0]?.lote || null;
    if (K.vit && K.lote) await verificarLote();
  }
  pintarLote();
}

async function verificarLote() {
  K.r = null; K.error = '';
  try { K.r = await api.verificar(K.vit.id, K.lote, { licitacion: K.id, preset: presetActual() }); }
  catch (e) { K.error = e?.message || 'No pude revisar ese lote.'; }
}

function chequeosHTML(g) {
  const todos = [...(g.chequeos || []), ...(g.condiciones_regimen || [])];
  const falla = todos.filter(c => c.estado !== 'cumple'), ok = todos.filter(c => c.estado === 'cumple');
  const fila = c => `<li class="lt-chq ${c.estado === 'cumple' ? 'ok' : 'no'}"><b>${esc(c.titulo)}</b><span>${esc(c.frase || '')}</span>${c.fuente?.texto ? `<small>${c.fuente.url ? `<a href="${esc(c.fuente.url)}" target="_blank" rel="noopener">${esc(c.fuente.texto)}</a>` : esc(c.fuente.texto)}</small>` : ''}</li>`;
  return `<h2 class="lt-h2">Lo que revisé</h2>
    ${falla.length ? `<ul class="lt-lista">${falla.map(fila).join('')}</ul>` : '<p class="rc-nota">Todo lo que revisé cumple.</p>'}
    ${ok.length ? `<details class="lt-det"><summary>${ok.length === 1 ? '1 norma cumple' : `${ok.length} normas cumplen`}</summary><ul class="lt-lista">${ok.map(fila).join('')}</ul></details>` : ''}`;
}

function complementosHTML(g) {
  const fichas = g.fichas || [];
  if (!fichas.length) return '<h2 class="lt-h2">Complementos</h2><p class="rc-nota">El lote no le pide complementos ni otros materiales a la vivienda.</p>';
  const fict = g.precios_ficticios ? ` · ${esc(g.etiqueta_precios || 'precios de ejemplo (ficticios)')}` : '';
  return `<h2 class="lt-h2">Complementos</h2><ul class="lt-lista">${fichas.map(f => `<li class="lt-chq"><b>${esc(f.titulo)}</b><span>${esc((f.motivo || []).join(' '))}</span><small>desde ${esc(uf(f.costo_minimo_uf))}</small></li>`).join('')}</ul>
    <p class="rc-nota">Total: ${esc(uf(g.costo_complementos_uf))}${fict}, con la alternativa más barata de cada uno. La vivienda no se mueve ni cambia sus piezas: esto se agrega en el lote.</p>`;
}

/* Sin vivienda que revisar: Cady no pudo leer la licitación (usaría una de ejemplo), o la licitación no es de una obra
   (sin nombre de obra, como la compra de materiales de Lota) y la vivienda sería una elegida por omisión. En vez de una
   vivienda y un lote que parecerían de esta obra, se dice que no hay nada que revisar. Las obras con proyecto (Mirador,
   Alto Maule, Los Coigües) siguen con su vivienda y su lote. */
const sinVivienda = () => {
  const pt = K.ini?.proyecto_tipo;
  if (!K.ini || pt?.de_la_licitacion) return false;
  return K.ini.licitacion?.encontrada === false || (!K.l?.obra && K.ini.relacion?.es_proyecto_de_vivienda !== true);
};

/* La demostración de Cady, para cuando la obra no trae una vivienda ni un lote (la compra de materiales de Lota) o Cady
   no pudo leerla: los dos edificios del paquete «Documentación tipo» de la Hack (ficticios), cada uno con sus detalles
   constructivos y sus alternativas más económicas o más ecológicas, y el patio de pruebas para mover una vivienda en un
   lote. Las dos son páginas servidas por cad; vuelven a esta obra. */
function demoCadyHTML() {
  const volver = location.pathname + location.search;
  const fichas = (K.proyectos || []).map(p => {
    const url = api.cadDetalles(p.id, volver);
    return url ? `<li><a class="lt-demo" href="${esc(url)}"><b>${esc(p.nombre)}</b>
      <small>${esc([p.comuna, p.tipologia].filter(Boolean).join(' · '))}</small>
      <span>Ver sus detalles y abrirlo en AutoCAD →</span></a></li>` : '';
  }).join('');
  const patio = api.cadPatio(volver);
  if (!fichas && !patio) return '';
  return `<h2 class="lt-h2">Mientras tanto, mira lo que hago en dos edificios de demostración</h2>
    <p class="rv-det">Son los dos proyectos del paquete «Documentación tipo» de la Hack CChC 2026, ficticios. Tomo el detalle constructivo que cada uno ya trae (el muro con su aislación, el hormigón, las ventanas, la cubierta) y te muestro alternativas más económicas o más ecológicas, cada una con lo que gana, lo que cuesta y su fuente. Tú eliges.</p>
    ${fichas ? `<ul class="lt-demos">${fichas}</ul>` : ''}
    ${patio ? `<p class="rv-det">También tengo un patio de pruebas: mueve una vivienda dentro de un lote y te digo al tiro si cumple la norma. <a href="${esc(patio)}">Abrir el patio de pruebas →</a></p>` : ''}`;
}

function pintarLote() {
  const v = $('#inicio'), l = K.l, id = K.id;
  const cady = CUADRILLA.find(c => c.id === 'cady');
  let lado = '', main;
  if (sinVivienda()) {
    main = `<div class="rc-c"><div class="fm-cod">${esc(l.adjudicada ? 'Adjudicada' : 'Después de adjudicar')}</div><h1 tabindex="-1">En esta licitación no hay una vivienda que revisar en su lote.</h1>
      <p class="rv-det">Reviso la vivienda de un proyecto en su lote: la norma, los complementos que faltan, el plano y el DXF. Esta licitación no trae una vivienda ni un lote, así que no invento uno ni te muestro uno de ejemplo.</p>
      <div class="fm-acc"><a class="fm-si" href="${esc(urlFicha(id))}">Volver a la obra</a>${l.adjudicada ? '' : `<a class="fm-saltar" href="${esc(urlEtapa(id, 'recomendacion'))}#adjudicar">Ir a adjudicar con Dell →</a>`}</div>
      ${demoCadyHTML()}</div>`;
  } else if (!l.adjudicada) {
    main = `<div class="rc-c"><div class="fm-cod">Después de adjudicar</div><h1 tabindex="-1">Espero la adjudicación para revisar la vivienda del proyecto en su lote.</h1>
      <p class="rv-det">La licitación adjudica partidas, no la vivienda. La vivienda del proyecto ya está definida y su sistema está aprobado por el Minvu, así que no la muevo ni le cambio piezas. Cuando adjudiques con Dell, reviso qué le pide el lote según el plan regulador, la OGUC y la aprobación Minvu, y qué materiales o complementos hacen falta: fundación, aislación o conexión sanitaria. Te muestro el plano y te dejo descargar el DXF.</p>
      <div class="fm-acc"><a class="fm-si" href="${esc(urlEtapa(id, 'recomendacion'))}#adjudicar">Ir a adjudicar con Dell →</a></div></div>`;
  } else if (!K.ini) {
    main = `<div class="rc-c"><h1 tabindex="-1">No pude buscar el lote de esta obra.</h1><p class="rv-det">${esc(K.error)}</p>
      <div class="fm-acc"><a class="fm-si" href="${esc(urlFicha(id))}">Volver a la obra</a></div>${demoCadyHTML()}</div>`;
  } else {
    const vit = K.vit, cands = K.ini.lotes?.candidatos || [];
    lado = `<aside class="rc-caja fi-ap lt-lado" aria-label="Vivienda, régimen y lotes">${banda(cady)}
      <div class="lt-c">
        ${vit ? `<p class="lt-vit"><b>${esc(vit.nombre)}</b><small>${esc([vit.fabricante, vit.pisos ? `${vit.pisos} pisos` : '', vit.unidades ? `${vit.unidades} unidades` : '', vit.sup_edificada_total_m2 ? `${Math.round(vit.sup_edificada_total_m2)} m²` : ''].filter(Boolean).join(' · '))}${vit.ficticio ? ' · ficticia' : ''}</small></p>` : ''}
        <div class="rc-crit" role="group" aria-label="Régimen">${Object.entries(cad.REGIMENES).map(([r, t]) => `<button type="button" data-reg="${esc(r)}" aria-pressed="${r === K.regimen}">${esc(t)}</button>`).join('')}</div>
        ${K.ini.lotes?.mensaje ? `<p class="rc-nota">${esc(K.ini.lotes.mensaje)}</p>` : ''}
        <ol class="lt-lotes">${cands.map(c => `<li><button type="button" data-lote="${esc(c.lote)}" aria-pressed="${c.lote === K.lote}">
          <span class="lt-n"><b>${esc(c.nombre)}</b><small>${esc([c.comuna, c.region_nombre].filter(Boolean).join(' · '))}${c.ficticio ? ' · ficticio' : ''}</small></span>
          <span class="rc-cabe s-${esc(c.semaforo)}">${esc(cad.CABE[c.semaforo] || '')}</span></button></li>`).join('')}</ol>
      </div></aside>`;
    const g = K.r?.[K.regimen];
    const lic = { licitacion: id, preset: presetActual() };
    const dxf = g ? api.dxf(vit.id, K.lote, K.regimen, lic) : null;
    const cruce = g ? api.cadMatch(vit.id, K.lote, K.regimen, { ...lic, volver: location.pathname + location.search }) : null;
    main = !g ? `<div class="rc-c"><h1 tabindex="-1">${esc(K.error ? 'No pude revisar ese lote.' : 'Revisando el lote…')}</h1><p class="rv-det">${esc(K.error)}</p></div>`
      : `<div class="rc-c">
        <div class="fm-cod">${esc([g.comuna, g.zona, cad.REGIMENES[K.regimen]].filter(Boolean).join(' · '))}</div>
        <h1 tabindex="-1">${esc(cad.titular(g, vit))}</h1>
        ${K.r.veredictos && K.r.veredictos.general !== K.r.veredictos.art_6_2_9 && K.r.comparacion ? `<p class="rv-det">${esc(K.r.comparacion)}</p>` : ''}
        <figure class="lt-plano">
          <div class="rc-crit" role="group" aria-label="Vista del plano"><button type="button" data-vista="planta" aria-pressed="${K.vista === 'planta'}">Planta</button><button type="button" data-vista="isometrica" aria-pressed="${K.vista === 'isometrica'}">Vista 3D</button></div>
          <div class="lt-img"><img src="${esc(api.plano(vit.id, K.lote, K.regimen, K.vista, lic))}" alt="${esc(`${K.vista === 'planta' ? 'Planta' : 'Vista 3D'} de la vivienda en el lote, ${cad.REGIMENES[K.regimen]}`)}" decoding="async"></div>
        </figure>
        <div class="fm-acc">${dxf ? `<a class="fm-si" href="${esc(dxf)}" download>Descargar DXF para AutoCAD</a>` : ''}${cruce ? `<a class="fm-no" id="ltCruce" href="${esc(cruce)}">Para otro estudio: otra vivienda u otro lote →</a>` : ''}<button type="button" class="fm-saltar" id="ltCon"${!K.puente && K.conectar ? '' : ' hidden'}>Conectar con AutoCAD</button><a class="fm-saltar" id="ltAcad" href="${esc(api.autocadEnlace(vit.id, K.lote, K.regimen, { ...lic, volver: location.href }))}"${K.puente ? '' : ' hidden'}>Abrir en AutoCAD</a><button type="button" class="fm-saltar" id="ltRein"${K.puente ? '' : ' hidden'}>Reiniciar AutoCAD</button></div>
        <p class="rv-det" id="ltAcadN" role="status"></p>
        <div class="lt-dos"><div>${chequeosHTML(g)}</div><div>${complementosHTML(g)}</div></div>
      </div>`;
  }
  v.innerHTML = `<p class="fi-volver"><a href="${esc(urlFicha(id))}">← ${esc(l.obra || l.nombre)}</a></p>
    ${linea(l, 'lote')}
    <div class="rc ${lado ? 'lt' : ''}" style="--ac:${cady.color};--af:${cady.fondo}">
      ${lado}<section class="rc-caja fi-ap">${lado ? '' : banda(cady)}${main}</section>
    </div>`;
  document.title = `Lote · ${l.obra || l.nombre} · Brickies by NextBrick`;
  v.querySelectorAll('[data-lote]').forEach(b => b.addEventListener('click', async () => { K.lote = b.dataset.lote; K.r = null; pintarLote(); await verificarLote(); pintarLote(); }));
  v.querySelectorAll('[data-reg]').forEach(b => b.addEventListener('click', () => { K.regimen = b.dataset.reg; pintarLote(); }));
  v.querySelectorAll('[data-vista]').forEach(b => b.addEventListener('click', () => { K.vista = b.dataset.vista; pintarLote(); }));
  acadLote(v);
}

/* «Abrir en AutoCAD» es el enlace del puente local de Vicente: solo se muestra si el puente responde en este computador.
   Desde la página publicada Chrome pide permiso para hablar con 127.0.0.1 y el sondeo corto se rinde antes de que la
   persona conteste: ahí se ofrece «Conectar con AutoCAD», que pregunta con calma después de un clic (nunca al cargar).
   «Reiniciar AutoCAD» deja el puente como recién encendido, para cuando dos pedidos se pisaron. */
const ACAD_PERMISO_MS = 90000;
async function acadLote(v) {
  const con = v.querySelector('#ltCon'), acad = v.querySelector('#ltAcad'), rein = v.querySelector('#ltRein'), nota = v.querySelector('#ltAcadN');
  if (!acad) return;
  const listo = () => { K.puente = true; K.conectar = false; con.hidden = true; acad.hidden = false; rein.hidden = false; };
  con.addEventListener('click', async () => {
    con.disabled = true; nota.textContent = 'Si tu navegador pregunta por el acceso a la red local, acéptalo…';
    try { await api.autocadEstado(ACAD_PERMISO_MS); listo(); nota.textContent = ''; }
    catch { nota.textContent = 'No encontré AutoCAD en este computador. Enciende el puente de AutoCAD (o permite el acceso a la red local en el navegador) y vuelve a intentar.'; }
    con.disabled = false;
  });
  rein.addEventListener('click', async () => {
    rein.disabled = true;
    try { await api.autocadReiniciar(); nota.textContent = 'AutoCAD quedó libre: descarté lo que estaba esperando.'; }
    catch (e) { nota.textContent = e.status ? e.message : 'AutoCAD no responde: revisa que el puente siga encendido.'; }
    rein.disabled = false;
  });
  if (K.puente || K.conectar) return;
  if (K.permiso === undefined) K.permiso = await api.autocadPermiso().catch(() => null);
  if (K.permiso === 'prompt' || K.permiso === 'denied') {
    /* Sin sondear (despertaría el aviso del navegador). En un teléfono no hay AutoCAD: no se ofrece. */
    if (matchMedia('(pointer: fine)').matches) { K.conectar = true; con.hidden = false; }
    return;
  }
  api.autocadEstado().then(listo).catch(() => {});
}

/* ---------- la sesión de la demo (sin login) ---------- */

const SESION_DEMO = { nombre: 'Demo', empresa: 'NextBrick' };
const sesion = () => { try { return JSON.parse(localStorage.getItem(SESION)) || null; } catch { return null; } };

/* Sin pantalla de entrada: si no hay sesión, se arma una de demo (con el nombre ya guardado, si lo hay) y se entra
   directo. El nombre va en cada decisión (api.autor). */
function sesionDemo() {
  const s = sesion();
  if (s?.nombre) return s;
  const nueva = { ...SESION_DEMO, nombre: api.autor() || SESION_DEMO.nombre };
  try { localStorage.setItem(SESION, JSON.stringify(nueva)); } catch { /* vale mientras dure la visita */ }
  return nueva;
}

/* En la portada y la ficha: quién está en la sesión. */
function chipSesion(s) {
  if (!s || $('#inSesion')) return;
  const span = document.createElement('span');
  span.id = 'inSesion';
  span.innerHTML = `<span>${esc(s.nombre)}${s.empresa ? ` · <span class="in-emp">${esc(s.empresa)}</span>` : ''}</span>`;
  document.querySelector('.top > span:last-child')?.append(span);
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
  a.setAttribute('aria-label', 'Brickies: volver a tus obras');
  logo.before(a);
  a.append(logo, nombre);
}

function iniciar() {
  volverAInicio();
  const v = document.createElement('main');
  v.id = 'inicio';
  v.className = 'inicio';
  v.setAttribute('aria-label', OBRA ? 'Ficha de la obra' : CREAR ? 'Crear una licitación' : CORREOS ? 'Lo que llegó por correo' : 'Tus obras');
  $('header.top').after(v);
  escucharRevision(v);
  conectarSelectores(v, document.documentElement);
  const mostrar = () => { document.body.classList.add('en-inicio'); chipSesion(sesion()); OBRA ? (PEND ? pintarRevision(OBRA, PEND) : ETAPA === 'recomendacion' ? pintarDell(OBRA) : ETAPA === 'lote' ? pintarCady(OBRA) : pintarFicha(OBRA)) : CREAR ? pintarCrear() : CORREOS ? pintarCorreos() : pintar(); };
  const s = sesionDemo();
  if (api.autor() !== s.nombre) api.fijarAutor(s.nombre);
  mostrar();
}

export const enInicio = () => document.body.classList.contains('en-inicio');

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', iniciar);
else iniciar();
