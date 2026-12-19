/* «Lo que hice solo»: la revisión que hizo la cuadrilla sin que nadie se lo pidiera, contada por Dell (cierra cada revisión
   y nunca adjudica): qué la gatilló y por dónde llegó, lo que hizo cada integrante en primera persona, cuánto tardó, con qué
   y lo que no hizo. Debajo, las revisiones anteriores (GET …/corridas, de la más reciente a la más antigua): al elegir una se
   ve completa igual (GET …/corridas/{id}) y se puede volver a la última. Funciones puras que devuelven HTML: el estado vive
   en app.js (S.bitacora) y las frases en bitacora-frases.js. Todo dato pasa por esc(). */

import { esc, cuandoTxt } from './frases.js';
import { integrante } from './personajes.js';
import { relato, herramientasTxt, modoTxt, duracionTxt, NO_HICE, revisiones, gatillo, gatilloTxt, quienSubioTxt, cuandoLlegoTxt, pasosTxt } from './bitacora-frases.js';

const MAX = 8;   // revisiones anteriores a la vista; si hay más, se dice cuántas quedan fuera

/* Una entrada discreta: en el resultado de una subida y en la novedad de una revisión. corrida: su id (null: la última). */
export const enlace = (texto = 'Ver lo que hicieron los Brickies', corrida = null) =>
  `<div class="fu"><button type="button" data-accion="bitacora"${corrida ? ` data-corrida="${esc(corrida)}"` : ''}>${esc(texto)}</button></div>`;

/* La entrada permanente, en el panel «¿De dónde saca esto Dell?». */
export const panel = () => `<div><b>Lo que hice solo</b>Cuando llega una cotización, los Brickies la revisan sin que nadie lo pida y yo cierro la revisión. <button type="button" data-accion="bitacora">Ver lo que hicimos</button></div>`;

const COD = 'Lo que hice solo';

/* k: S.bitacora = {corrida: id elegido (null: la última), estado: cargando | listo | error, datos: api.bitacora(), error, sigue,
   vistas: {id: {estado: cargando | listo | error, corrida, error}} (las anteriores ya abiertas)}.
   ctx: {ultima: la corrida que ya tiene la app (S.corrida), yo, retrato(cid) → HTML, cotizaciones}. */
export function escena(k, ctx) {
  return `<div class="dice" id="bDice">${cuerpo(k, ctx)}</div>`;
}

/* Lo de adentro: se vuelve a pintar solo cuando llegan las notas, sin repetir la entrada de la escena. */
export function cuerpo(k, ctx) {
  const d = k.datos || { ultima: ctx.ultima || null, corridas: null, eventos: null };
  const todas = revisiones(d);
  const id = k.corrida || todas.find(x => x.ultima)?.id || null;
  const r = todas.find(x => x.id === id) || null;
  const salir = `<div class="acc"><button class="si" data-accion="salir-bitacora">${k.sigue ? 'Seguir' : 'Volver'} →</button></div>`;
  if (!r && k.estado === 'cargando')
    return `<div class="cod">${COD}</div><h1>Déjame revisar mis notas.</h1><p class="hace">Buscando la última revisión…</p>${salir}`;
  if (!r && k.estado === 'error')
    return `<div class="cod">${COD}</div><h1>No pude abrir mis notas.</h1><p class="aviso" role="alert">${esc(k.error?.message || 'Error desconocido.')}</p>
      <div class="fu"><button type="button" data-accion="bitacora"${k.corrida ? ` data-corrida="${esc(k.corrida)}"` : ''}>Reintentar</button></div>${salir}`;
  if (!r) {
    const otra = k.corrida && todas.length;
    const vacia = ctx.adj ? ['No revisé esta licitación por mi cuenta.',
      `Se adjudicó a ${ctx.adj} sin que llegara una cotización nueva, y ya no recibe más: no hubo nada que revisar.`]
      : ['Todavía no revisé esta licitación por mi cuenta.',
        'Cuando subas una cotización o llegue una por correo, los Brickies la revisan solos y aquí te cuento qué hizo cada uno.'];
    return `<div class="cod">${COD}</div><h1>${otra ? 'No encontré esa revisión en mis notas.' : esc(vacia[0])}</h1>
      <p>${otra ? 'Te cuento las que sí tengo.' : esc(vacia[1])}</p>
      ${otra ? anteriores(todas, null, k, d, ctx) : ''}${salir}`;
  }
  /* La última ya está en la mano; una anterior se pide aparte y, mientras llega, se cuenta lo que dice la lista. */
  const v = r.ultima ? null : k.vistas?.[r.id];
  const c = r.ultima ? d.ultima || (ctx.ultima?.corrida_id === r.id ? ctx.ultima : null) : v?.estado === 'listo' ? v.corrida : null;
  const g = c ? gatillo(c, d.eventos) : r.gatillo;
  return `<div class="cod">${COD} · ${esc(cuandoTxt(c?.creada_en || r.fecha))}</div>
    <h1>${esc(gatilloTxt(g, ctx.yo))}</h1>
    ${r.ultima ? '' : `<div class="fu bit-ant">Es una revisión anterior. <button type="button" data-accion="bitacora-ver" data-corrida="">Ver la última</button></div>`}
    ${c ? completa(g, c, ctx) : resumida(r, v)}
    <p class="resp">${esc(NO_HICE)}</p>
    ${anteriores(todas, r.id, k, d, ctx)}${salir}`;
}

/* La que tiene el paso a paso: cada integrante con su retrato y sus frases, la recomendación de Dell al final. */
function completa(g, c, ctx) {
  const dur = duracionTxt(c.duracion_s);
  const parte = g?.por === 'persona' ? (dur ? `Tardamos ${dur}.` : '')
    : `Los Brickies partieron solos, sin que nadie se lo pidiera${dur ? `, y terminaron en ${dur}` : ''}.`;
  const quien = relato(c, { cotizaciones: ctx.cotizaciones });
  return `<p>${esc([quienSubioTxt(g, ctx.yo), parte].filter(Boolean).join(' '))}</p>
    ${quien.length ? `<ul class="chq bit">${quien.map(x => `<li><span class="bit-m" aria-hidden="true">${ctx.retrato(x.cid)}</span>
      <div><b>${esc(integrante(x.cid)?.nombre || x.cid)}</b>${x.lineas.map(l => `<p>${esc(l)}</p>`).join('')}</div></li>`).join('')}</ul>` : ''}
    <div class="fu">${esc([herramientasTxt(c), modoTxt(c)].filter(Boolean).join(' '))}</div>`;
}

/* Una anterior mientras llega su paso a paso (o si no se pudo leer): lo que dice la lista. */
function resumida(r, v) {
  const de = [r.resumen ? `<p>${esc(r.resumen)}</p>` : '', pasosTxt(r) ? `<div class="fu">${esc(`Fueron ${pasosTxt(r)}.`)}</div>` : ''].join('');
  if (v?.estado === 'error') return `${de}<p class="aviso" role="alert">${esc(v.error?.status === 404 ? 'Ya no tengo el paso a paso de esta revisión.'
    : `No pude abrir el paso a paso de esta revisión. ${v.error?.message || ''}`)}</p>
    ${v.error?.status === 404 ? '' : `<div class="fu"><button type="button" data-accion="bitacora-ver" data-corrida="${esc(r.id)}">Reintentar</button></div>`}`;
  return v ? `${de}<p class="hace">Buscando el paso a paso de esta revisión…</p>` : de;
}

/* Las demás revisiones, de la más reciente a la más antigua; la elegida no se repite. */
function anteriores(todas, id, k, d, ctx) {
  const otras = todas.filter(x => x.id !== id), vistas = otras.slice(0, MAX);
  const total = Math.max(d.total ?? 0, todas.length), fuera = total - (todas.some(x => x.id === id) ? 1 : 0) - vistas.length;
  const ultima = todas.find(x => x.id === id)?.ultima;
  const titulo = `<h2>${ultima || id == null ? 'Revisiones anteriores' : 'Las otras revisiones'}</h2>`;
  if (k.estado === 'cargando') return `${titulo}<p class="hace">Buscando en mis notas…</p>`;
  if (!d.corridas) return `${titulo}<p class="aviso" role="alert">No pude ver las revisiones anteriores. ${esc(k.error?.message || '')}</p>
    <div class="fu"><button type="button" data-accion="bitacora"${k.corrida ? ` data-corrida="${esc(k.corrida)}"` : ''}>Reintentar</button></div>`;
  if (!otras.length) return `${titulo}<div class="fu">Antes de esta no había revisado esta licitación por mi cuenta.</div>`;
  return `${titulo}<ul class="chq bit-l">${vistas.map(x => `<li><button type="button" class="bit-v" data-accion="bitacora-ver" data-corrida="${esc(x.id)}">${esc(cuandoLlegoTxt(x, cuandoTxt(x.fecha)))}</button>
      ${x.resumen ? `<p class="bit-r">${esc(x.resumen)}</p>` : ''}
      <small>${esc([x.ultima ? 'La última' : '', pasosTxt(x)].filter(Boolean).join(' · '))}</small></li>`).join('')}</ul>
    ${fuera > 0 ? `<div class="fu">Y ${esc(fuera)} ${fuera === 1 ? 'más antigua' : 'más antiguas'}.</div>` : ''}`;
}
