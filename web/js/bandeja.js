/* Lo que llega por correo (Uni): una línea por correo y, en la misma línea, asignar a mano los que no supo a qué
   licitación van. Funciones puras que devuelven HTML: el estado vive en app.js (S.bandeja y S.porAsignar) y las frases
   en frases.js. La licitación se elige con el selector propio; el oferente es un campo de texto. Todo dato pasa por esc(). */

import { esc, correoTxt, bandejaTxt, porAsignarTxt, nombreRemitente, asignadoTxt } from './frases.js';
import { selector } from './selector.js';
import { limpio } from './subir.js';
import { cuando } from './registro.js';

const MAX_OFERENTE = 80;   // subida.MAX_LARGO_OFERENTE
/* Los que esperan a la persona (ingesta_correo.ASIGNABLES): guardan sus adjuntos hasta que se asignan. por_clasificar:
   no se supo si era cotización o licitación (o parece licitación sin [NB:nueva]). */
export const esperando = c => c.estado === 'sin_licitacion' || c.estado === 'por_clasificar' || c.estado === 'error';
/* Primero los que esperan a la persona; dentro de cada grupo, como los manda la API (lo más reciente primero). */
const ordenados = cs => [...cs.filter(esperando), ...cs.filter(c => !esperando(c))];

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
/* Lo que pasó al asignar, para su línea. r: el correo como quedó; aqui: fue a la licitación abierta; nuevos: ids de sus
   hallazgos nuevos pendientes (el primero se ofrece con «Ver la primera →»). */
export function asignado(r, licitaciones, aqui, nuevos) {
  const lic = licitaciones.find(l => l.id === r.licitacion_id)?.nombre;
  return { id: r.id, error: r.estado !== 'procesado', texto: asignadoTxt(r, lic, aqui, nuevos.length),
    pend: nuevos.length, primero: nuevos[0] || null, nuevos };
}

const ID = { licitacion: 'bLic', oferente: 'bOferente' };
export const control = campo => ID[campo] || null;
const avisoId = campo => `b-${campo || 'envio'}-aviso`;
const aviso = (a, campo) => a.error && a.error.campo === campo
  ? `<p class="aviso" id="${avisoId(campo)}" role="alert">${esc(a.error.texto)}</p>` : '';
const invalido = (a, campo) => a.error?.campo === campo ? ` aria-invalid="true" aria-describedby="${avisoId(campo)}"` : '';
const nombreLic = l => [l.nombre, l.obra].filter(Boolean).join(' · ');

/* Asignar, dentro de la línea del correo. a: S.bandeja.asignar = {id, licitacion, oferente, estado: elige | enviando, error}. */
function asignarHTML(a, licitaciones) {
  const ocupado = a.estado === 'enviando' ? ' disabled' : '';
  return `<form class="subir asigna" id="bForm" data-accion="asignar-correo" novalidate${ocupado ? ' aria-busy="true"' : ''}>
    <div class="campo">${selector({ id: ID.licitacion, etiqueta: '¿A qué licitación va?', accion: 'correo-licitacion', valor: a.licitacion,
      opciones: [{ valor: '', texto: 'Elige la licitación' }, ...licitaciones.map(l => ({ valor: l.id, texto: nombreLic(l) }))],
      attrs: invalido(a, 'licitacion') + ocupado })}${aviso(a, 'licitacion')}</div>
    <div class="campo"><label class="campo-e" for="${ID.oferente}">Nombre del oferente</label>
      <input type="text" id="${ID.oferente}" data-accion="correo-oferente" maxlength="${MAX_OFERENTE}" autocomplete="organization" spellcheck="false"
        value="${esc(a.oferente)}"${invalido(a, 'oferente')}${ocupado}>${aviso(a, 'oferente')}</div>
    ${aviso(a, null)}${ocupado ? `<p class="hace">Estoy leyendo la cotización de ${esc(limpio(a.oferente))}. Los Brickies la revisan enseguida; puede tardar más de un minuto.</p>` : ''}
    <div class="acc"><button class="si" type="submit"${ocupado}>${ocupado ? 'Leyendo…' : 'Leer la cotización'}</button><button type="button" data-accion="cancelar-asignar"${ocupado}>Cancelar</button></div>
  </form>`;
}

/* Lo que pasó al asignar: v = {id, texto, error, primero, pend}. */
const asignadoHTML = v => `<div class="asignado" id="bAsignado" tabindex="-1">${v.error
  ? `<p class="aviso" role="alert">${esc(v.texto)}</p>` : `<p role="status"><b>${esc(v.texto)}</b></p>`}${v.primero
  ? `<div class="acc"><button class="si" data-accion="ver-nuevo-correo">${v.pend === 1 ? 'Verla' : 'Ver la primera'} →</button></div>` : ''}</div>`;

function lineaHTML(c, b, ctx) {
  const lic = ctx.licitaciones.find(l => l.id === c.licitacion_id), f = correoTxt(c, lic?.nombre || c.licitacion_id || '');
  const pide = esperando(c), abierta = b.asignar?.id === c.id;
  const accion = abierta ? asignarHTML(b.asignar, ctx.licitaciones)
    : pide && !ctx.mock ? `<div class="acc"><button data-accion="asignar" data-id="${esc(c.id)}"${b.asignar?.estado === 'enviando' ? ' disabled' : ''}>Asignar</button></div>` : '';
  return `<li${pide ? ' class="pide"' : ''}><p>${esc(f.texto)}</p>${f.nota ? `<small>${esc(f.nota)}</small>` : ''}<small>${esc(cuando(c.recibido_en))}</small>${accion}${b.asignado?.id === c.id ? asignadoHTML(b.asignado) : ''}</li>`;
}

export function titulo(b, ctx) {
  if (b.error) return 'No pude revisar el correo.';
  if (!b.correos) return 'Déjame revisar el correo.';
  return bandejaTxt(b.correos, b.correos.filter(esperando).length, ctx.id).titular;
}

/* Lo de abajo del título: se vuelve a pintar solo (asignar, cancelar, lo que pasó) sin tocar la entrada de la escena. */
export function lista(b, ctx) {
  if (b.error) return `<p class="aviso" role="alert">${esc(b.error.message || 'Error desconocido.')}</p>
    <div class="fu"><button type="button" data-accion="bandeja">Reintentar</button></div>`;
  if (!b.correos) return '<p class="hace">Buscando lo que llegó…</p>';
  const f = bandejaTxt(b.correos, b.correos.filter(esperando).length, ctx.id);
  return `<p>${esc(f.detalle)}</p>${b.correos.length ? `<ul class="chq reg correos">${ordenados(b.correos).map(c => lineaHTML(c, b, ctx)).join('')}</ul>` : ''}
    ${f.ruta ? `<div class="pesos">${esc(f.ruta)}</div>` : ''}${ctx.mock ? '<div class="pesos">En modo ejemplo no llegan correos: para eso hace falta la versión conectada.</div>' : ''}`;
}

/* La escena entera. b: S.bandeja; ctx: {licitaciones: [{id, nombre, obra}], id: la licitación abierta, mock}. */
export function escena(b, ctx) {
  return `<div class="dice"><div class="cod">Lo que llega por correo</div>
    <h1 id="bT">${esc(titulo(b, ctx))}</h1>
    <div id="bLista" aria-live="polite">${lista(b, ctx)}</div>
    <div class="acc"><button class="si" data-accion="salir-bandeja">Volver →</button></div></div>`;
}

/* En el panel «¿De dónde saca esto Uni?»: la entrada a la bandeja. */
export const entrada = () =>
  `<div><b>Lo que llega por correo</b>Las cotizaciones que los oferentes mandan por correo las recibo yo y las sumo a su licitación. <button data-accion="bandeja">Ver lo que llegó</button></div>`;

/* El aviso discreto en la escena vacía de Uni, solo si hay correos esperando. n: cuántos. */
export function pendientes(n) {
  if (!n) return '';
  const [t, b] = porAsignarTxt(n);
  return `<div class="fu">${esc(t)} <button type="button" data-accion="bandeja">${esc(b)}</button></div>`;
}
