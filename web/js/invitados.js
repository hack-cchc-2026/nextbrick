/* A quién le pedí cotización (Uni): los oferentes invitados, quién cotizó, quién falta y el plazo de la licitación, como
   HTML. Funciones puras: el estado vive en app.js (S.invitados) y los datos vienen de GET …/invitados y del detalle de la
   licitación (estado, fecha_cierre, dias_para_cierre, invitados_pendientes). Todo dato pasa por esc().
   La fecha de cierre se escribe como en el cierre del contrato: un campo de texto día-mes-año con teclado numérico
   (cierre.js la lee), sin el calendario del navegador. Un campo es más rápido que tres selectores para mover el plazo
   unos días, y se ve igual en todos los navegadores. Mientras se escribe, se dice en palabras qué día queda. */

import { esc, num, palabra, lista, mayus, cuandoTxt } from './frases.js';
import { fecha as leerFecha, fechaCampo } from './cierre.js';
import { limpio } from './subir.js';

const MAX_NOMBRE = 120, MAX_CONTACTO = 200;   // los límites de la API (invitados.py)
const SIN_MOTIVO = 'Sin motivo informado';    // lo que anota la API cuando no se dice por qué

/* ---------- el plazo, en palabras ---------- */

/* La API escribe la fecha de cierre en la hora de Chile (-03:00): se lee tal como viene, sin pasar por la zona del equipo. */
const PARTES = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/;
const diaDe = iso => String(iso ?? '').match(PARTES)?.slice(1, 4).join('-') || null;   // 'aaaa-mm-dd'
const horaDe = iso => String(iso ?? '').match(PARTES)?.slice(4, 6).join(':') || '';
/* '2026-12-26' → «26 de diciembre» (con el año si no es este); largo: «sábado, 26 de diciembre de 2026». */
function diaTxt(dia, largo = false) {
  if (!dia) return '';
  const [a, m, d] = dia.split('-').map(Number);
  const o = largo ? { weekday: 'long', year: 'numeric' } : a !== new Date().getFullYear() ? { year: 'numeric' } : {};
  return new Date(Date.UTC(a, m - 1, d, 12)).toLocaleDateString('es-CL', { day: 'numeric', month: 'long', timeZone: 'UTC', ...o });
}

/* La licitación ya no recibe cotizaciones (cerrada o adjudicada). lic: el detalle o la fila de GET /licitaciones. */
export const recibe = lic => !['cerrada', 'adjudicada'].includes(lic?.estado);

/* «cierra en 7 días», «cierra mañana», «cierra hoy»; '' sin fecha. c: {estado, dias_para_cierre}. */
function cierraEn(c) {
  const d = c?.dias_para_cierre;
  if (c?.estado === 'vencida') return 'el plazo ya venció';
  if (d == null) return '';
  return d <= 0 ? 'cierra hoy' : d === 1 ? 'cierra mañana' : `cierra en ${num(d)} días`;
}

/* Cómo va el plazo, en una frase. c: {estado, fecha_cierre, dias_para_cierre}. */
export function plazoTxt(c) {
  const dia = diaTxt(diaDe(c?.fecha_cierre)), d = c?.dias_para_cierre;
  if (c?.estado === 'adjudicada') return 'Ya está adjudicada: no recibo más cotizaciones.';
  if (c?.estado === 'cerrada') return 'Cerraste la recepción: no recibo más cotizaciones hasta que la vuelvas a abrir.';
  if (c?.estado === 'vencida') return `El plazo venció ${dia ? `el ${dia}` : ''}, pero la recepción sigue abierta: si llega otra cotización, la recibo igual.`.replace(' ,', ',');
  if (!dia || d == null) return 'Todavía no tiene fecha de cierre.';
  if (d <= 0) return `Cierra hoy, a las ${horaDe(c.fecha_cierre)}.`;
  return `${d === 1 ? 'Cierra mañana' : `Cierra en ${num(d)} días`} (el ${dia}).`;
}

/* La línea discreta de la llegada (Dell, la licitación vacía, Uni sin hallazgos): solo si falta alguien o quedan 3 días
   o menos. «Falta una cotización y cierra en 2 días.» '' si no hay nada que decir. lic: el detalle de la licitación. */
export function pendienteTxt(lic) {
  if (!lic || !recibe(lic)) return '';
  const n = lic.invitados_pendientes || 0, d = lic.dias_para_cierre;
  if (!n && lic.estado !== 'vencida' && (d == null || d > 3)) return '';
  const falta = n ? (n === 1 ? 'falta una cotización' : `faltan ${palabra(n)} cotizaciones`) : '';
  return mayus([falta, cierraEn(lic)].filter(Boolean).join(' y ')) + '.';
}

/* La entrada a la escena desde otras escenas, si hay algo que decir: falta alguien, queda poco o se cerró la recepción. */
export function entrada(lic) {
  const t = lic?.estado === 'cerrada' ? 'Cerraste la recepción: no recibo más cotizaciones.' : pendienteTxt(lic);
  return t ? `<div class="fu">${esc(t)} <button type="button" data-accion="invitados">Ver a quién le pedí</button></div>` : '';
}

/* En el panel «¿De dónde saca esto Uni?»: cómo va la recepción, siempre, y la entrada. aqui: ya se está en la escena
   (la escena lo vuelve a pintar por su id cuando algo cambia). */
export function panel(lic, aqui) {
  if (!lic) return '';
  const t = pendienteTxt(lic) || (lic.estado === 'adjudicada' ? 'Ya está adjudicada.' : lic.estado === 'cerrada' ? 'Cerraste la recepción.'
    : mayus(['no falta nadie por cotizar', cierraEn(lic)].filter(Boolean).join(' y ')) + '.');
  return `<div id="invPanel"><b>A quién le pediste cotización</b>${esc(t)}${aqui ? '' : ' <button type="button" data-accion="invitados">Ver a quién le pedí</button>'}</div>`;
}

/* ---------- los invitados, en palabras ---------- */

/* «Invitaste a seis. Cinco ya cotizaron. Falta Montajes Quebrada Verde.» r: GET …/invitados. */
export function titular(r) {
  const { total = 0, cotizaron = 0, declinaron = 0 } = r?.resumen || {}, faltan = r?.faltan || [];
  if (!total) return 'Todavía no le pides cotización a nadie.';
  const t = [total === 1 ? 'Invitaste a uno.' : `Invitaste a ${palabra(total)}.`];
  if (cotizaron === total) t.push(total === 1 ? 'Ya cotizó.' : total === 2 ? 'Los dos ya cotizaron.' : 'Todos ya cotizaron.');
  else if (cotizaron) t.push(cotizaron === 1 ? 'Uno ya cotizó.' : `${mayus(palabra(cotizaron))} ya cotizaron.`);
  else t.push(faltan.length ? 'Ninguno ha cotizado todavía.' : 'Ninguno cotizó.');
  if (declinaron) t.push(declinaron === 1 ? 'Uno dijo que no va.' : `${mayus(palabra(declinaron))} dijeron que no van.`);
  if (faltan.length) t.push(faltan.length > 3 ? `Faltan ${palabra(faltan.length)}.` : `${faltan.length === 1 ? 'Falta' : 'Faltan'} ${lista(faltan)}.`);
  return t.join(' ');
}

/* Quienes cotizaron sin estar en la lista. */
export const sinInvitacion = os => !os?.length ? ''
  : `También ${os.length === 1 ? 'cotizó' : 'cotizaron'} ${lista(os)}, sin que ${os.length === 1 ? 'lo' : 'los'} invitaras.`;

/* En qué va cada invitado. */
function estadoTxt(i) {
  if (i.estado === 'cotizó') return i.oferente_cotizacion && i.oferente_cotizacion !== i.nombre ? `Cotizó, como ${i.oferente_cotizacion}.` : 'Ya cotizó.';
  if (i.estado === 'declinó') {
    const m = i.declino?.motivo;
    return m && m !== SIN_MOTIVO ? `Dijo que no va: «${m}».` : 'Dijo que no va.';
  }
  return 'Todavía no cotiza.' + (i.ultimo_recordatorio ? ` Ya te redacté un recordatorio (${cuandoTxt(i.ultimo_recordatorio)}).` : '');
}

/* ---------- lo que escribe la persona ---------- */

/* El primer problema al invitar ({campo, texto}), o null. */
export function validarInvitado(f) {
  const n = limpio(f.nombre);
  if (!n) return { campo: 'nombre', texto: 'Escribe el nombre de la empresa que invitas.' };
  if (n.length < 2) return { campo: 'nombre', texto: 'El nombre tiene que tener al menos 2 letras.' };
  if (n.length > MAX_NOMBRE) return { campo: 'nombre', texto: `El nombre puede tener hasta ${MAX_NOMBRE} caracteres.` };
  if (limpio(f.contacto).length > MAX_CONTACTO) return { campo: 'contacto', texto: `El contacto puede tener hasta ${MAX_CONTACTO} caracteres.` };
  return null;
}
export const cuerpoInvitado = f => ({ nombre: limpio(f.nombre), ...(limpio(f.contacto) ? { contacto: limpio(f.contacto) } : {}) });

const dos = n => String(n).padStart(2, '0');
const hoyIso = (d = new Date()) => `${d.getFullYear()}-${dos(d.getMonth() + 1)}-${dos(d.getDate())}`;

/* El primer problema con la fecha nueva ({campo: 'fecha', texto}), o null. hoy: 'aaaa-mm-dd' (la de quien mira). */
export function validarFecha(p, hoy = hoyIso()) {
  const f = leerFecha(p.fecha);
  if (!limpio(p.fecha)) return { campo: 'fecha', texto: 'Escribe el día en que cierra la recepción.' };
  if (!f) return { campo: 'fecha', texto: 'Escribe la fecha como día-mes-año, por ejemplo 26-12-2026.' };
  if (f < hoy) return { campo: 'fecha', texto: 'Esa fecha ya pasó. Si ya no quieres recibir cotizaciones, cierra la recepción.' };
  return null;
}
/* Lo que irá en PATCH: 'aaaa-mm-dd' (la API la cierra a las 18:00 de Chile). */
export const fechaNueva = p => leerFecha(p.fecha);
/* Bajo el campo, mientras se escribe: qué día queda. '' si todavía no es una fecha. */
export const fechaEnPalabras = t => { const f = leerFecha(t); return f ? `Cierra el ${diaTxt(f, true)}, a las 18:00.` : ''; };
/* El formulario parte con la fecha que tiene (o vacío). */
export const fechaInicial = iso => fechaCampo(diaDe(iso));

/* ---------- HTML ---------- */

const avisoId = campo => `i-${campo || 'envio'}-aviso`;
const aviso = (x, campo) => x?.error && x.error.campo === campo
  ? `<p class="aviso" id="${avisoId(campo)}" role="alert">${esc(x.error.texto)}</p>` : '';
const invalido = (x, campo) => x?.error?.campo === campo ? ` aria-invalid="true" aria-describedby="${avisoId(campo)}"` : '';

export function cargando(cod) {
  return `<div class="dice" aria-busy="true"><div class="cod">${esc(cod)}</div>
    <h1>Déjame ver a quién le pediste cotización.</h1><p class="hace">Buscando en mis notas…</p></div>`;
}

export function fallo(cod, e) {
  return `<div class="dice"><div class="cod">${esc(cod)}</div>
    <h1>No pude revisar a quién invitaste.</h1><p class="aviso" role="alert">${esc(e?.message || 'Error desconocido.')}</p>
    <div class="acc"><button class="si" data-accion="invitados">Reintentar</button><button class="saltar" data-accion="inv-volver">Volver</button></div></div>`;
}

/* El borrador del recordatorio, dentro de la línea del invitado: como la consulta al oferente, NextBrick no envía nada. */
function borradorHTML(b) {
  if (b.estado === 'cargando') return `<div class="consulta" aria-busy="true"><p>Redactando el recordatorio…</p></div>`;
  if (b.estado === 'error') return `<div class="consulta" role="alert"><p>No pude redactar el recordatorio. ${esc(b.error)}</p>
    <div class="acc"><button data-accion="inv-borrador-no" data-id="${esc(b.iid)}">Cerrar</button></div></div>`;
  const d = b.datos || {};
  return `<section class="consulta" aria-label="Borrador del recordatorio" tabindex="-1" id="iBorrador">
    <div class="consulta-t">Borrador del recordatorio. NextBrick no envía nada: lo revisas, lo copias y lo mandas tú.</div>
    <dl><dt>Para</dt><dd>${esc([d.oferente, d.para].filter(Boolean).join(' · '))}</dd><dt>Asunto</dt><dd>${esc(d.asunto)}</dd></dl>
    <div class="consulta-c">${esc(d.cuerpo)}</div>
    <div class="consulta-n">${d.generado_por === 'modelo' ? 'Lo redactó la inteligencia artificial; cada fecha y número salen de la licitación.' : 'Plantilla con la fecha de cierre de la licitación.'}</div>
    <div class="acc"><button class="si" data-accion="inv-copiar">Copiar</button><button data-accion="inv-borrador-no" data-id="${esc(b.iid)}">Cerrar</button><span class="copiado" id="iCopiado" role="status"></span></div>
  </section>`;
}

/* Una línea por invitado, con lo que se puede hacer según en qué va. k: S.invitados; abierta: aún se le puede recordar. */
function lineaHTML(k, i, abierta) {
  const id = esc(i.id), ocupado = k.ocupado ? ' disabled' : '';
  const acciones = k.quitar === i.id
    ? `<div class="confirma" role="group" aria-labelledby="iQ-${id}"><p id="iQ-${id}">¿Saco a ${esc(i.nombre)} de los invitados?${i.estado === 'cotizó' ? ' Su cotización sigue en la licitación.' : ''}</p>
        <div class="acc"><button class="si" data-accion="inv-quitar-si" data-id="${id}"${ocupado}>Sí, quitarlo</button><button data-accion="inv-quitar-no" data-id="${id}"${ocupado}>No</button></div></div>`
    : `<div class="acc">${i.estado === 'invitado'
        ? `${abierta ? `<button data-accion="inv-recordar" data-id="${id}"${ocupado || (k.borrador?.iid === i.id ? ' disabled' : '')}>Recordarle</button>` : ''}<button data-accion="inv-declino" data-id="${id}"${ocupado}>Dijo que no va</button>` : ''}<button class="saltar" data-accion="inv-quitar" data-id="${id}"${ocupado}>Quitar</button></div>`;
  return `<li data-inv="${id}"><b>${esc(i.nombre)}</b><p>${esc(estadoTxt(i))}</p>${i.contacto ? `<small>${esc(i.contacto)}</small>` : ''}
      ${k.aviso?.donde === i.id ? `<p class="aviso" role="alert">${esc(k.aviso.texto)}</p>` : ''}${acciones}${k.borrador?.iid === i.id ? borradorHTML(k.borrador) : ''}</li>`;
}

/* Invitar a otro: un botón, o el formulario abierto (nombre y, si se quiere, cómo contactarlo). */
function invitarHTML(k) {
  const f = k.invitar, ocupado = k.ocupado ? ' disabled' : '';
  if (!f) return `<div class="acc"><button type="button" class="chica" id="iInvitar" data-accion="inv-invitar"${ocupado}>＋ Invitar a otro</button></div>`;
  return `<form id="iInvForm" class="subir" data-accion="inv-invitar-form" novalidate aria-label="Invitar a otro oferente">
      <div class="campo"><label class="campo-e" for="iNombre">Empresa que invitas</label>
        <input type="text" id="iNombre" data-accion="inv-campo" data-campo="nombre" maxlength="${MAX_NOMBRE}" autocomplete="organization" spellcheck="false" value="${esc(f.nombre)}"${invalido(f, 'nombre')}>${aviso(f, 'nombre')}</div>
      <div class="campo"><label class="campo-e" for="iContacto">Cómo contactarla <small>(opcional)</small></label>
        <input type="text" id="iContacto" data-accion="inv-campo" data-campo="contacto" maxlength="${MAX_CONTACTO}" autocomplete="email" spellcheck="false" value="${esc(f.contacto)}"${invalido(f, 'contacto') || ' aria-describedby="iContacto-n"'}>
        <small class="campo-n" id="iContacto-n">Un correo, para ponerlo en el recordatorio.</small>${aviso(f, 'contacto')}</div>
      ${aviso(f, null)}
      <div class="acc"><button class="si" type="submit"${ocupado}>${k.ocupado === 'invitar' ? 'Anotando…' : 'Invitar'}</button><button class="saltar" type="button" data-accion="inv-invitar-no"${ocupado}>Cancelar</button></div></form>`;
}

/* El plazo: cambiar la fecha y cerrar o volver a abrir la recepción. Adjudicada, ya no hay nada que mover. */
function plazoHTML(k, c) {
  if (c.estado === 'adjudicada') return '';
  const p = k.plazo, ocupado = k.ocupado ? ' disabled' : '';
  const aviso_ = k.aviso?.donde === 'plazo' ? `<p class="aviso" role="alert">${esc(k.aviso.texto)}</p>` : '';
  if (p) return `<h2>El plazo</h2>${aviso_}
    <form id="iPlazoForm" class="subir" data-accion="inv-plazo-form" novalidate aria-label="Cambiar la fecha de cierre">
      <div class="campo"><label class="campo-e" for="iFecha">Nueva fecha de cierre</label>
        <input type="text" id="iFecha" data-accion="inv-campo" data-campo="fecha" maxlength="10" inputmode="numeric" autocomplete="off" spellcheck="false" value="${esc(p.fecha)}"${invalido(p, 'fecha') || ' aria-describedby="iFecha-n"'}>
        <small class="campo-n" id="iFecha-n">Día-mes-año, por ejemplo 26-12-2026. Cierra a las 18:00 de ese día.</small>
        <small class="campo-n" id="iFechaTxt" aria-live="polite">${esc(fechaEnPalabras(p.fecha))}</small>${aviso(p, 'fecha')}</div>
      ${aviso(p, null)}
      <div class="acc"><button class="si" type="submit"${ocupado}>${k.ocupado === 'plazo' ? 'Guardando…' : 'Guardar la fecha'}</button><button class="saltar" type="button" data-accion="inv-plazo-no"${ocupado}>Cancelar</button></div></form>`;
  const cerrar = c.estado === 'cerrada'
    ? `<button class="chica" data-accion="inv-abrir"${ocupado}>Volver a abrirla</button>`
    : `<button class="chica" data-accion="inv-cerrar"${ocupado}>Cerrar la recepción</button>`;
  return `<h2>El plazo</h2><p>${esc(plazoTxt(c))}</p>${aviso_}
    <div class="acc"><button type="button" class="chica" id="iCambiar" data-accion="inv-plazo"${ocupado}>${c.fecha_cierre ? 'Cambiar la fecha' : 'Ponerle fecha'}</button>${cerrar}</div>`;
}

/* Lo de adentro de la escena (sin la entrada): se vuelve a pintar solo, sin repetir la animación. k: S.invitados con
   k.r = GET …/invitados (su estado, fecha_cierre y dias_para_cierre son los de la licitación). cod: el nombre. */
export function cuerpo(k, cod) {
  const r = k.r, abierta = recibe(r), si = sinInvitacion(r.cotizaron_sin_invitacion);
  return `<div class="cod">A quién le pedí cotización · ${esc(cod)}</div>
    <h1 id="iT" tabindex="-1">${esc(titular(r))}</h1><p>${esc(plazoTxt(r))}</p>${si ? `<p>${esc(si)}</p>` : ''}
    <p class="fu" id="iHecho" role="status">${esc(k.hecho || '')}</p>
    ${r.invitados.length ? `<ul class="chq inv">${r.invitados.map(i => lineaHTML(k, i, abierta)).join('')}</ul>` : ''}
    ${k.aviso?.donde === 'lista' ? `<p class="aviso" role="alert">${esc(k.aviso.texto)}</p>` : ''}
    ${abierta ? invitarHTML(k) : ''}
    ${plazoHTML(k, r)}
    <div class="acc"><button class="si" data-accion="inv-volver">Volver →</button></div>`;
}

export const escena = (k, cod) => `<div class="dice" id="iDice">${cuerpo(k, cod)}</div>`;

/* Lo que se dice después de cada acción (en #iHecho). */
export const hecho = {
  declino: n => `Anoté que ${n} no va.`,
  quitar: n => `Saqué a ${n} de los invitados.`,
  invitar: i => i?.estado === 'cotizó' ? `Anoté a ${i.nombre}: ya había cotizado.` : `Anoté a ${i?.nombre}. Cuando llegue su cotización, lo marco solo.`,
  repetido: n => `${n} ya estaba en la lista.`,
  fecha: c => `Listo: la fecha de cierre queda el ${diaTxt(diaDe(c.fecha_cierre))}.${c.estado === 'cerrada' ? ' La recepción sigue cerrada hasta que la vuelvas a abrir.' : ''}`,
  cerrar: () => 'Listo, cerré la recepción.',
  abrir: c => c.estado === 'vencida' ? 'Volví a abrir la recepción, pero el plazo ya venció: cámbiale la fecha si quieres.' : 'Volví a abrir la recepción.'
};

/* La subida de una cotización respondió 409: la licitación dejó de recibir (se cerró o se adjudicó, quizás en otra
   ventana). lic: el detalle releído (null si no se pudo). */
export function rechazoSubida(lic) {
  if (lic?.estado === 'adjudicada') return 'La licitación ya está adjudicada: no recibo más cotizaciones.';
  return 'La recepción de cotizaciones está cerrada (quizás la cerró alguien en otra ventana): no puedo sumar esta. '
    + 'Si quieres recibirla, vuelve a abrirla desde «Ver a quién le pedí», en el panel de Uni.';
}
