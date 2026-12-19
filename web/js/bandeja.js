/* Lo que llega por correo (Uni), en una página con el aspecto de la ficha (inicio.js, ?correos=1): una línea por correo y,
   en la misma línea, asignar a mano los que no supo a qué licitación van. Funciones puras que devuelven HTML: el estado
   vive en inicio.js (B) y las frases en frases.js. La licitación se elige con el selector propio; el oferente es un
   campo de texto. Todo dato pasa por esc(). */

import { esc, correoTxt, bandejaTxt, nombreRemitente, asignadoTxt } from './frases.js';
import { selector } from './selector.js';
import { limpio } from './subir.js';

const MAX_OFERENTE = 80;   // subida.MAX_LARGO_OFERENTE
/* Los que esperan a la persona (ingesta_correo.ASIGNABLES): guardan sus adjuntos hasta que se asignan. por_clasificar:
   no se supo si era cotización o licitación (o parece licitación sin [NB:nueva]). */
export const esperando = c => c.estado === 'sin_licitacion' || c.estado === 'por_clasificar' || c.estado === 'error';
/* Primero los que esperan a la persona; dentro de cada grupo, como los manda la API (lo más reciente primero). */
const ordenados = cs => [...cs.filter(esperando), ...cs.filter(c => !esperando(c))];

/* Fechas en la hora de quien mira: «04:07» si fue hoy; si no, «jueves 17 de diciembre, 04:07». */
const diaDe = f => new Date(f).toLocaleDateString('es-CL', { year: 'numeric', month: '2-digit', day: '2-digit' });
const hora = f => new Date(f).toLocaleTimeString('es-CL', { hour: '2-digit', minute: '2-digit', hour12: false });
function cuando(f) {
  if (!f || Number.isNaN(new Date(f).getTime())) return '';
  const hoy = new Date(), ayer = new Date(hoy - 864e5);
  if (diaDe(f) === diaDe(hoy)) return hora(f);
  const d = diaDe(f) === diaDe(ayer) ? 'ayer' : new Date(f).toLocaleDateString('es-CL', { weekday: 'long', day: 'numeric', month: 'long' }).replace(',', '');
  return `${d}, ${hora(f)}`;
}

/* El primer problema antes de asignar ({campo, texto}), o null. a: {licitacion, oferente}. */
export function validar(a) {
  if (!a.licitacion) return { campo: 'licitacion', texto: 'Elige a qué licitación va.' };
  const o = limpio(a.oferente);
  if (!o) return { campo: 'oferente', texto: 'Escribe el nombre del oferente.' };
  if (o.length > MAX_OFERENTE) return { campo: 'oferente', texto: `El nombre puede tener hasta ${MAX_OFERENTE} caracteres.` };
  return null;
}

/* Lo que abre «Asignar»: la licitación del correo si existe (si no, a elegir) y el oferente que vino o el remitente. */
export const asignar0 = (c, licitaciones) => ({ id: c.id, licitacion: licitaciones.some(l => l.id === c.licitacion_id) ? c.licitacion_id : '',
  oferente: c.oferente || nombreRemitente(c), estado: 'elige', error: null });
/* Lo que pasó al asignar, para su línea. r: el correo como quedó; enlace: a dónde seguir (la ficha o el primer pendiente
   nuevo), con su texto. */
export const asignado = (r, licitaciones, pend, enlace) => ({ id: r.id, error: r.estado !== 'procesado',
  texto: asignadoTxt(r, licitaciones.find(l => l.id === r.licitacion_id)?.obra || licitaciones.find(l => l.id === r.licitacion_id)?.nombre, pend), enlace });

const ID = { licitacion: 'bLic', oferente: 'bOferente' };
export const control = campo => ID[campo] || null;
const avisoId = campo => `b-${campo || 'envio'}-aviso`;
const aviso = (a, campo) => a.error && a.error.campo === campo
  ? `<p class="aviso" id="${avisoId(campo)}" role="alert">${esc(a.error.texto)}</p>` : '';
const invalido = (a, campo) => a.error?.campo === campo ? ` aria-invalid="true" aria-describedby="${avisoId(campo)}"` : '';
const nombreLic = l => [l.obra || l.nombre, l.obra ? l.nombre : ''].filter(Boolean).join(' · ');

/* Asignar, dentro de la línea del correo. a: {id, licitacion, oferente, estado: elige | enviando, error}. */
function asignarHTML(a, licitaciones) {
  const ocupado = a.estado === 'enviando' ? ' disabled' : '';
  return `<form class="subir bj-asigna" id="bForm" novalidate${ocupado ? ' aria-busy="true"' : ''}>
    <div class="campo">${selector({ id: ID.licitacion, etiqueta: '¿A qué licitación va?', accion: 'correo-licitacion', valor: a.licitacion,
      opciones: [{ valor: '', texto: 'Elige la licitación' }, ...licitaciones.map(l => ({ valor: l.id, texto: nombreLic(l) }))],
      attrs: invalido(a, 'licitacion') + ocupado })}${aviso(a, 'licitacion')}</div>
    <div class="campo"><label class="campo-e" for="${ID.oferente}">Nombre del oferente</label>
      <input type="text" id="${ID.oferente}" data-accion="correo-oferente" maxlength="${MAX_OFERENTE}" autocomplete="organization" spellcheck="false"
        value="${esc(a.oferente)}"${invalido(a, 'oferente')}${ocupado}>${aviso(a, 'oferente')}</div>
    ${aviso(a, null)}${ocupado ? `<p class="campo-n">Estoy leyendo la cotización de ${esc(limpio(a.oferente))}. Los Brickies la revisan enseguida; puede tardar más de un minuto.</p>` : ''}
    <div class="fm-acc"><button class="fm-si" type="submit"${ocupado}>${ocupado ? 'Leyendo…' : 'Leer la cotización'}</button><button class="fm-saltar" type="button" data-b="cancelar"${ocupado}>Cancelar</button></div>
  </form>`;
}

/* Lo que pasó al asignar: v = {id, texto, error, enlace: {href, texto} | null}. */
const asignadoHTML = v => `<div class="fi-listo${v.error ? ' bj-mal' : ''}" id="bAsignado" tabindex="-1" role="${v.error ? 'alert' : 'status'}"><b>${esc(v.texto)}</b>${v.enlace
  ? ` <a href="${esc(v.enlace.href)}">${esc(v.enlace.texto)} →</a>` : ''}</div>`;

function lineaHTML(c, b, ctx) {
  // si la licitación ya no está (p. ej. se reinició la demo), un correo que la creó no la nombra por su id
  const lic = ctx.licitaciones.find(l => l.id === c.licitacion_id),
    f = correoTxt(c, lic ? (lic.obra || lic.nombre) : c.licitacion_creada ? '' : c.licitacion_id || '', { yaNoEsta: !lic && !!c.licitacion_id });
  const pide = esperando(c), abierta = b.asignar?.id === c.id;
  const accion = abierta ? asignarHTML(b.asignar, ctx.licitaciones)
    : pide && !ctx.mock ? `<div class="fm-acc"><button type="button" class="fm-no" data-b="asignar" data-id="${esc(c.id)}"${b.asignar?.estado === 'enviando' ? ' disabled' : ''}>Asignar</button></div>` : '';
  /* Un correo que ya quedó en una obra (la creó o le sumó cotizaciones) lleva a su ficha. */
  const ir = !pide && !abierta && lic && c.estado === 'procesado' && ctx.urlFicha
    ? ` · <a href="${esc(ctx.urlFicha(lic.id))}">Ver la obra →</a>` : '';
  return `<li class="bj-c${pide ? ' pide' : ''}"><p class="bj-t">${esc(f.texto)}</p>${f.nota ? `<p class="bj-n">${esc(f.nota)}</p>` : ''}<p class="bj-n">${esc(cuando(c.recibido_en))}${ir}</p>${accion}${b.asignado?.id === c.id ? asignadoHTML(b.asignado) : ''}</li>`;
}

/* b: {correos: GET /ingesta/bandeja | null, error, asignar, asignado}; ctx: {licitaciones, mock}. */
export function titulo(b) {
  if (b.error) return 'No pude revisar el correo.';
  if (!b.correos) return 'Revisando el correo…';
  return bandejaTxt(b.correos, b.correos.filter(esperando).length).titular;
}

/* Lo de abajo del título: se vuelve a pintar solo (asignar, cancelar, lo que pasó). */
export function lista(b, ctx) {
  if (b.error) return `<p class="fm-resp fm-error" role="alert">${esc(b.error.message || 'Error desconocido.')}</p>
    <div class="fm-acc"><button type="button" class="fm-no" data-b="reintentar">Reintentar</button></div>`;
  if (!b.correos) return '';
  const f = bandejaTxt(b.correos, b.correos.filter(esperando).length);
  return `<p class="in-res">${esc(f.detalle)}</p>${b.correos.length ? `<ul class="bj-lista">${ordenados(b.correos).map(c => lineaHTML(c, b, ctx)).join('')}</ul>` : ''}
    ${f.ruta ? `<p class="rc-nota">${esc(f.ruta)}</p>` : ''}${ctx.mock ? '<p class="rc-nota">En modo ejemplo no llegan correos: para eso hace falta la versión conectada.</p>' : ''}`;
}
