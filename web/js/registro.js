/* Quién decidió qué: lo que cuenta Archi (el registro de la licitación) y lo que cuenta Uni (lo que aprendió), como HTML.
   Funciones puras: el estado vive en app.js (S.registro, S.sinonimos) y las frases en frases.js (registroLineas).
   Todo dato pasa por esc(). */

import { esc, registroLineas, NADIE } from './frases.js';
import { MAX_AUTOR } from './api.js';

const VACIO = 'Todavía no hay nada registrado en esta licitación.';
const VACIO_DESDE = 'Todavía no hay nada registrado desde que se repitió la llegada.';

/* Fechas en la hora de quien mira: «04:07», «Hoy», «jueves 17 de diciembre». */
const diaDe = f => new Date(f).toLocaleDateString('es-CL', { year: 'numeric', month: '2-digit', day: '2-digit' });
export const hora = f => new Date(f).toLocaleTimeString('es-CL', { hour: '2-digit', minute: '2-digit', hour12: false });
export function dia(f) {
  const hoy = new Date(), ayer = new Date(hoy - 864e5);
  if (diaDe(f) === diaDe(hoy)) return 'Hoy';
  if (diaDe(f) === diaDe(ayer)) return 'Ayer';
  const t = new Date(f).toLocaleDateString('es-CL', { weekday: 'long', day: 'numeric', month: 'long' }).replace(',', '');
  return t.charAt(0).toUpperCase() + t.slice(1);
}
/* «04:07» si fue hoy; si no, «jueves 17 de diciembre, 04:07». */
export const cuando = f => !f ? '' : dia(f) === 'Hoy' ? hora(f) : `${dia(f).toLowerCase()}, ${hora(f)}`;

/* La entrada al registro: un enlace discreto, en Dell (junto al cuadro), en el panel de Archi y en su escena vacía. */
export const enlace = () =>
  `<div class="fu"><button type="button" data-accion="registro">Ver quién decidió qué</button>, con la hora y el nombre de cada decisión.</div>`;

/* Qué se muestra: lo que pasó desde la última vez que se repitió la llegada (salvo que pida ver todo) y ese corte. */
function partes(r, ctx) {
  const todas = registroLineas(r.eventos, ctx);
  const k = r.todo ? -1 : todas.findIndex(l => l.reinicio);
  return { lineas: k < 0 ? todas : todas.slice(0, k), corte: k < 0 ? null : todas[k] };
}

export function titulo(r, ctx) {
  if (r.error) return 'No pude abrir el registro.';
  if (!r.eventos) return 'Déjame revisar mis notas.';
  const { lineas, corte } = partes(r, ctx);
  return lineas.length ? 'Esto es lo que quedó registrado.' : corte ? VACIO_DESDE : VACIO;
}

const meta = l => [hora(l.fecha), l.quien].filter(Boolean).join(' · ');

/* La línea de tiempo, agrupada por día si hay más de uno (o si no es de hoy). Se vuelve a pintar sola. */
export function lista(r, ctx) {
  if (r.error) return `<p class="aviso" role="alert">${esc(r.error.message || 'Error desconocido.')}</p>
    <div class="fu"><button type="button" data-accion="registro">Reintentar</button></div>`;
  if (!r.eventos) return '<p class="hace">Buscando en mis notas…</p>';
  const { lineas, corte } = partes(r, ctx);
  const grupos = [];
  for (const l of lineas) {
    const d = dia(l.fecha);
    if (grupos.at(-1)?.d !== d) grupos.push({ d, ls: [] });
    grupos.at(-1).ls.push(l);
  }
  const conDia = grupos.length > 1 || (grupos[0] && grupos[0].d !== 'Hoy');
  const intro = lineas.length ? 'Lo más reciente primero, con la hora y quién lo decidió.'
    : 'Cuando confirmes, descartes, sumes una cotización o adjudiques, lo anoto aquí con la hora y tu nombre.';
  return `<p>${esc(intro)}</p>` + grupos.map(g => `${conDia ? `<h2>${esc(g.d)}</h2>` : ''}<ul class="chq reg">${g.ls.map(l =>
    `<li${l.reinicio ? ' class="reinicio"' : ''}><p>${esc(l.texto)}.</p><small>${esc(meta(l))}</small></li>`).join('')}</ul>`).join('') +
    (corte ? `<div class="fu">${lineas.length ? 'Antes de eso: ' : 'Lo último: '}${esc(corte.texto.charAt(0).toLowerCase() + corte.texto.slice(1))} (${esc(cuando(corte.fecha))}${corte.quien ? ` · ${esc(corte.quien)}` : ''}). Lo de antes sigue guardado: <button type="button" data-accion="registro-todo">verlo también</button>.</div>` : '');
}

export const autorTxt = a => a ? `Listo. Lo que decidas queda a nombre de ${a}.` : 'Listo. Lo que decidas queda sin nombre.';

/* La escena entera. r: S.registro; ctx: {hallazgos, yo}. El nombre se guarda en el formulario; la lista vive en #regLista. */
export function escena(r, ctx) {
  return `<div class="dice"><div class="cod">Registro · quién decidió qué</div>
    <h1 id="regT">${esc(titulo(r, ctx))}</h1>
    <div id="regLista" aria-live="polite">${lista(r, ctx)}</div>
    <h2>¿A nombre de quién lo anoto?</h2>
    <form class="quien" data-accion="quien" novalidate><div class="campo"><label class="campo-e" for="rQuien">Decides como</label>
      <input type="text" id="rQuien" maxlength="${MAX_AUTOR}" autocomplete="name" spellcheck="false" value="${esc(ctx.yo)}" aria-describedby="rQuienN"></div>
      <div class="acc"><button type="submit">Guardar</button></div></form>
    <div class="pesos" id="rQuienN">Lo guardo solo en este navegador y va con cada decisión. Si lo dejas en blanco, anoto que alguien decidió sin dejar su nombre.</div>
    <p class="fu" id="rQuienOk" role="status"></p>
    <div class="acc"><button class="si" data-accion="salir-registro">Volver →</button></div></div>`;
}

/* ---------- Uni: lo que aprendió (en su panel «¿De dónde saca esto Uni?») ---------- */

/* El texto como lo escribió el oferente, si la partida está en esta licitación; si no, el que guardó la API (también el
   que se enseñó a mano) o, a falta de él, el normalizado. */
const textoDe = (s, hallazgos) =>
  hallazgos.find(h => h.sinonimo_aprendido?.texto_normalizado === s.texto_normalizado)?.texto_original || s.texto_original || s.texto_normalizado;

/* s: S.sinonimos = {estado: cargando | listo | error, lista, olvidar: id en segundo paso, aviso}. */
export function aprendidos(s, hallazgos = [], yo = '') {
  const t = '<b>Lo que aprendí</b>';
  if (!s || s.estado === 'cargando') return `${t}Buscando en el diccionario…`;
  if (s.estado === 'error') return `${t}No pude abrir el diccionario. ${esc(s.error?.message || '')}<button type="button" data-accion="aprendi-reintentar">Reintentar</button>`;
  const aviso = s.aviso ? `<small role="status">${esc(s.aviso)}</small>` : '';
  if (!s.lista.length) return `${t}Todavía nada. Cuando confirmas una partida que no reconocí, la anoto aquí y la próxima vez la reconozco sola.${aviso}`;
  return `${t}<ul class="apr">${s.lista.map(x => {
    const quien = !x.autor || x.autor === 'sin nombre' ? NADIE : yo && x.autor === yo ? 'tú' : x.autor;
    const pie = [x.partida_nombre, [quien, cuando(x.creado_en)].filter(Boolean).join(', ')].filter(Boolean).join(' · ');
    const acc = s.olvidar === x.id
      ? `<span class="apr-p">¿La olvido? La próxima vez te vuelvo a preguntar.</span><button type="button" data-accion="olvidar-si" data-id="${esc(x.id)}">Sí, olvídala</button> <button type="button" data-accion="olvidar-no" data-id="${esc(x.id)}">No</button>`
      : `<button type="button" data-accion="olvidar" data-id="${esc(x.id)}">Olvidar</button>`;
    return `<li><span class="apr-t">«${esc(textoDe(x, hallazgos))}» → ${esc(x.codigo)}</span><small>${esc(pie)}</small>${acc}</li>`;
  }).join('')}</ul>${aviso}`;
}
