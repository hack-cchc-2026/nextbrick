/* «Lo que hice solo»: la revisión que hizo la cuadrilla sin que nadie se lo pidiera, contada por Dell (cierra cada revisión
   y nunca adjudica): qué la gatilló, lo que hizo cada integrante en primera persona, cuánto tardó, con qué y lo que no hizo.
   Debajo, las revisiones anteriores (de la más reciente a la más antigua). Funciones puras que devuelven HTML: el estado
   vive en app.js (S.bitacora) y las frases en bitacora-frases.js. Todo dato pasa por esc().
   El backend guarda el paso a paso solo de la última revisión (GET …/agente); de las anteriores se sabe cuándo fueron,
   qué las gatilló (GET …/auditoria) y, si trajeron hallazgos nuevos, su resumen (GET …/novedades). */

import { esc, cuandoTxt } from './frases.js';
import { integrante } from './personajes.js';
import { relato, herramientasTxt, modoTxt, duracionTxt, NO_HICE, revisiones, gatilloTxt, quienSubioTxt } from './bitacora-frases.js';

const MAX = 8;   // revisiones anteriores a la vista; si hay más, se dice cuántas quedan fuera

/* Una entrada discreta: en el resultado de una subida y en la novedad de una revisión. corrida: su id (null: la última). */
export const enlace = (texto = 'Ver lo que hizo la cuadrilla', corrida = null) =>
  `<div class="fu"><button type="button" data-accion="bitacora"${corrida ? ` data-corrida="${esc(corrida)}"` : ''}>${esc(texto)}</button></div>`;

/* La entrada permanente, en el panel «¿De dónde saca esto Dell?». */
export const panel = () => `<div><b>Lo que hice solo</b>Cuando llega una cotización, la cuadrilla la revisa sin que nadie lo pida y yo cierro la revisión. <button type="button" data-accion="bitacora">Ver lo que hicimos</button></div>`;

const COD = 'Lo que hice solo';

/* k: S.bitacora = {corrida: id elegido (null: la última), estado: cargando | listo | error, datos: api.bitacora(), error, sigue}.
   ctx: {ultima: la corrida que ya tiene la app (S.corrida), yo, retrato(cid) → HTML, cotizaciones, mock}. */
export function escena(k, ctx) {
  return `<div class="dice" id="bDice">${cuerpo(k, ctx)}</div>`;
}

/* Lo de adentro: se vuelve a pintar solo cuando llegan las notas, sin repetir la entrada de la escena. */
export function cuerpo(k, ctx) {
  const d = k.datos || { ultima: ctx.ultima || null, eventos: null, novedades: null };
  const todas = revisiones(d);
  const id = k.corrida || d.ultima?.corrida_id || todas[0]?.id || null;
  const r = todas.find(x => x.id === id) || null;
  const salir = `<div class="acc"><button class="si" data-accion="salir-bitacora">${k.sigue ? 'Seguir' : 'Volver'} →</button></div>`;
  if (!r && k.estado === 'cargando')
    return `<div class="cod">${COD}</div><h1>Déjame revisar mis notas.</h1><p class="hace">Buscando la última revisión…</p>${salir}`;
  if (!r && k.estado === 'error')
    return `<div class="cod">${COD}</div><h1>No pude abrir mis notas.</h1><p class="aviso" role="alert">${esc(k.error?.message || 'Error desconocido.')}</p>
      <div class="fu"><button type="button" data-accion="bitacora"${k.corrida ? ` data-corrida="${esc(k.corrida)}"` : ''}>Reintentar</button></div>${salir}`;
  if (!r) {
    const otra = k.corrida && todas.length;
    return `<div class="cod">${COD}</div><h1>${otra ? 'No encontré esa revisión en mis notas.' : 'Todavía no revisé esta licitación por mi cuenta.'}</h1>
      <p>${otra ? 'Te cuento las que sí tengo.' : 'Cuando llegue una cotización, la cuadrilla parte sola y aquí te cuento qué hizo cada uno.'}</p>
      ${otra ? anteriores(todas, null, k, d, ctx) : ''}${salir}`;
  }
  const c = r.ultima ? d.ultima : null;
  return `<div class="cod">${COD} · ${esc(cuandoTxt(r.fecha))}</div>
    <h1>${esc(gatilloTxt(r.gatillo, ctx.yo))}</h1>
    ${c ? completa(r, c, ctx) : resumida(r)}
    <p class="resp">${esc(NO_HICE)}</p>
    ${anteriores(todas, r.id, k, d, ctx)}${salir}`;
}

/* La que tiene el paso a paso: cada integrante con su retrato y sus frases, la recomendación de Dell al final. */
function completa(r, c, ctx) {
  const dur = duracionTxt(c.duracion_s);
  const parte = r.gatillo?.por === 'persona' ? (dur ? `Tardamos ${dur}.` : '')
    : `La cuadrilla partió sola, sin que nadie se lo pidiera${dur ? `, y terminó en ${dur}` : ''}.`;
  const quien = relato(c, { cotizaciones: ctx.cotizaciones });
  return `<p>${esc([quienSubioTxt(r.gatillo, ctx.yo), parte].filter(Boolean).join(' '))}</p>
    ${quien.length ? `<ul class="chq bit">${quien.map(x => `<li><span class="bit-m" aria-hidden="true">${ctx.retrato(x.cid)}</span>
      <div><b>${esc(integrante(x.cid)?.nombre || x.cid)}</b>${x.lineas.map(l => `<p>${esc(l)}</p>`).join('')}</div></li>`).join('')}</ul>` : ''}
    <div class="fu">${esc([herramientasTxt(c), modoTxt(c)].filter(Boolean).join(' '))}</div>`;
}

/* Una anterior: de ella quedan cuándo fue, qué la gatilló y, si trajo hallazgos nuevos, su resumen. */
function resumida(r) {
  return `${r.resumen ? `<p>${esc(r.resumen)}</p>` : ''}
    <div class="fu">${esc(r.resumen ? 'El paso a paso de cada integrante lo guardo solo de la última revisión.'
      : 'De esta revisión guardé cuándo fue y qué la gatilló; el paso a paso lo guardo solo de la última.')}${r.modo ? ` ${esc(modoTxt({ modo: r.modo }))}` : ''}</div>`;
}

/* Las demás revisiones, de la más reciente a la más antigua; la elegida no se repite. */
function anteriores(todas, id, k, d, ctx) {
  const otras = todas.filter(x => x.id !== id), vistas = otras.slice(0, MAX), fuera = otras.length - vistas.length;
  const titulo = `<h2>${todas[0]?.id === id || id == null ? 'Las revisiones anteriores' : 'Las otras revisiones'}</h2>`;
  if (k.estado === 'cargando') return `${titulo}<p class="hace">Buscando en mis notas…</p>`;
  if (ctx.mock) return `${titulo}<div class="fu">En modo ejemplo solo está la última revisión: para ver las anteriores hace falta la versión conectada.</div>`;
  if (!d.eventos) return `${titulo}<p class="aviso" role="alert">No pude ver las revisiones anteriores. ${esc(k.error?.message || '')}</p>
    <div class="fu"><button type="button" data-accion="bitacora"${k.corrida ? ` data-corrida="${esc(k.corrida)}"` : ''}>Reintentar</button></div>`;
  if (!otras.length) return `${titulo}<div class="fu">Antes de esta no había revisado esta licitación por mi cuenta.</div>`;
  return `${titulo}<ul class="chq">${vistas.map(x => `<li><button type="button" class="bit-v" data-accion="bitacora-ver" data-corrida="${esc(x.id)}">${esc(gatilloTxt(x.gatillo, ctx.yo))}</button>
      <small>${esc([cuandoTxt(x.fecha), x.ultima ? 'la última, con el paso a paso' : ''].filter(Boolean).join(' · '))}</small></li>`).join('')}</ul>
    ${fuera ? `<div class="fu">Y ${esc(fuera)} ${fuera === 1 ? 'más antigua' : 'más antiguas'}.</div>` : ''}`;
}
