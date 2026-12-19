/* Sumar una cotización desde la web (paso 01): lo que dice Uni, como HTML. Funciones puras: el estado vive en app.js
   (S.subir). El <input type="file"> queda oculto a la vista pero enfocable; lo que se ve es la zona para soltar,
   que es su <label>. Todo dato pasa por esc(). */

import { esc, peso, subida } from './frases.js';

export const MAX_MB = 4;   // la API acepta 5 MB, pero Vercel corta los cuerpos sobre ~4,5 MB
const MAX_BYTES = MAX_MB * 1024 * 1024, MAX_LARGO = 80;
/* Qué archivo pide la zona: id y data-accion del input, formatos y cómo se nombra en los avisos.
   crear.js pide el itemizado con su propio tipo (xlsx y csv). */
const COTIZACION = { id: 'sArchivo', accion: 'archivo', extensiones: ['.xlsx', '.csv', '.pdf'],
  formatos: 'Excel (.xlsx), CSV o PDF', falta: 'Elige el archivo de la cotización.', sube: 'Sube la cotización' };

/* El nombre como lo guarda la API: sin espacios de más. */
export const limpio = t => String(t ?? '').split(/\s+/).filter(Boolean).join(' ');

/* RUT del oferente (opcional): con o sin puntos y guion, como lo acepta la API (invitados._RUT). La API no revisa el
   dígito verificador; aquí sí (módulo 11). */
const RUT = /^(\d{1,2})\.?(\d{3})\.?(\d{3})-?([\dkK])$/;
const partesRut = t => { const m = String(t ?? '').replace(/\s+/g, '').match(RUT); return m ? { cuerpo: m[1] + m[2] + m[3], dv: m[4].toUpperCase() } : null; };
export function digitoRut(cuerpo) {
  let suma = 0, m = 2;
  for (const d of [...String(cuerpo)].reverse()) { suma += +d * m; m = m === 7 ? 2 : m + 1; }
  const r = 11 - (suma % 11);
  return r === 11 ? '0' : r === 10 ? 'K' : String(r);
}
/* '' si viene en blanco; «76.123.456-0» si es un RUT válido; null si no lo es. */
export function rutFormato(t) {
  if (!String(t ?? '').trim()) return '';
  const p = partesRut(t);
  if (!p || digitoRut(p.cuerpo) !== p.dv) return null;
  return `${p.cuerpo.replace(/^0+(?=\d)/, '').replace(/\B(?=(\d{3})+(?!\d))/g, '.')}-${p.dv}`;
}
/* Qué tiene de malo el RUT escrito, o null (en blanco también vale). */
export function errorRut(t) {
  if (rutFormato(t) !== null) return null;
  return partesRut(t) ? 'El dígito verificador no calza con el RUT. Revísalo o déjalo en blanco.'
    : 'Escribe el RUT como 76.123.456-0, o déjalo en blanco.';
}
/* El control de cada campo, para devolverle el foco cuando tiene un aviso. */
export const CONTROL = { oferente: 'sOferente', rut: 'sRut', archivo: 'sArchivo' };

/* Qué tiene de malo el archivo, o null. */
export function errorArchivo(f, t = COTIZACION) {
  if (!f) return t.falta;
  const ext = (f.name.match(/\.[^.]+$/)?.[0] || '').toLowerCase();
  if (!t.extensiones.includes(ext)) return `No sé leer «${f.name}». ${t.sube} en ${t.formatos}.`;
  if (!f.size) return `«${f.name}» está vacío.`;
  if (f.size > MAX_BYTES) return `«${f.name}» pesa ${peso(f.size)} y lo máximo que puedo recibir son ${MAX_MB} MB. Prueba con una versión más liviana.`;
  return null;
}

/* El primer problema antes de enviar ({campo, texto}), o null. */
export function validar(s) {
  const o = limpio(s.oferente);
  if (!o) return { campo: 'oferente', texto: 'Escribe el nombre del oferente.' };
  if (o.length > MAX_LARGO) return { campo: 'oferente', texto: `El nombre puede tener hasta ${MAX_LARGO} caracteres.` };
  const rut = errorRut(s.rut);
  if (rut) return { campo: 'rut', texto: rut };
  const a = errorArchivo(s.archivo);
  return a ? { campo: 'archivo', texto: a } : null;
}

/* campo: 'oferente' | 'rut' | 'archivo' | null (lo que respondió la API). */
const avisoId = campo => `s-${campo || 'envio'}-aviso`;
const aviso = (s, campo) => s.error && s.error.campo === campo
  ? `<p class="aviso" id="${avisoId(campo)}" role="alert">${esc(s.error.texto)}</p>` : '';
const invalido = (s, campo) => s.error?.campo === campo ? ` aria-invalid="true" aria-describedby="${avisoId(campo)}"` : '';

/* La zona para soltar el archivo f (o null) del tipo t. La etiqueta del campo es el elemento con id `${t.id}-e`.
   invalido: los atributos aria del input cuando el archivo tiene un aviso. */
export function zona(f, t = COTIZACION, invalido = '') {
  return `<div class="soltar${f ? ' con' : ''}">
      <input type="file" id="${t.id}" data-accion="${t.accion}" accept="${t.extensiones.join(',')}" aria-labelledby="${t.id}-e ${t.id}-z"${invalido}>
      <label for="${t.id}" id="${t.id}-z">${f
        ? `<b class="una">${esc(f.name)}</b><small>${esc(peso(f.size))} · Cambiar archivo</small>`
        : `<b><span class="solo-mouse">Suelta aquí el archivo o haz clic para elegirlo</span><span class="solo-dedo">Toca aquí para elegir el archivo</span></b><small>${t.formatos}, hasta ${MAX_MB} MB</small>`}</label></div>`;
}

/* Lo de adentro del formulario: se vuelve a pintar solo, sin repetir la entrada de la escena. */
export function campos(s) {
  return `<div class="campo"><label class="campo-e" for="sOferente">Nombre del oferente</label>
      <input type="text" id="sOferente" data-accion="nombre-oferente" maxlength="${MAX_LARGO}" autocomplete="organization" spellcheck="false" value="${esc(s.oferente)}"${invalido(s, 'oferente')}>${aviso(s, 'oferente')}</div>
    <div class="campo"><label class="campo-e" for="sRut">RUT del oferente <small>(opcional)</small></label>
      <input type="text" id="sRut" data-accion="rut-oferente" maxlength="12" autocomplete="off" spellcheck="false" value="${esc(s.rut ?? '')}"
        aria-describedby="${s.error?.campo === 'rut' ? `${avisoId('rut')} ` : ''}sRutN"${s.error?.campo === 'rut' ? ' aria-invalid="true"' : ''}>${aviso(s, 'rut')}
      <span class="campo-n" id="sRutN">Con puntos y guion, como 76.123.456-0. Si lo dejas en blanco, uso el del invitado con ese nombre.</span></div>
    <div class="campo"><span class="campo-e" id="sArchivo-e">Archivo de la cotización</span>${zona(s.archivo, COTIZACION, invalido(s, 'archivo'))}${aviso(s, 'archivo')}</div>
    ${aviso(s, null)}
    ${s.estado === 'cerrada' ? '<div class="acc"><button class="si" type="button" data-accion="salir-subida">Volver a donde estaba</button></div>'
      : '<div class="acc"><button class="si" type="submit">Leer la cotización</button><button class="saltar" type="button" data-accion="salir-subida">Volver sin subir</button></div>'}`;
}

export function formulario(s) {
  return `<div class="dice"><div class="cod">Sumar una cotización</div>
    <h1>Pásame la cotización y la leo junto a las demás.</h1>
    <p>La sumo a esta licitación y la cuadrilla la revisa sola. Si ese oferente ya cotizó, reemplazo su cotización.</p>
    <form id="sForm" class="subir" data-accion="subir" novalidate>${campos(s)}</form></div>`;
}

/* hace: la frase de lo que se está haciendo; app.js la rota mientras espera. */
export function leyendo(s, hace) {
  return `<div class="dice" aria-busy="true"><div class="cod">Sumar una cotización · ${esc(s.archivo?.name)}</div>
    <h1>Estoy leyendo la cotización de ${esc(limpio(s.oferente))}…</h1>
    <p class="hace" id="subirHace">${esc(hace)}</p>
    <div class="pesos">Después la cuadrilla vuelve a revisar la licitación con la oferta nueva. Puede tardar más de un minuto.</div></div>`;
}

/* Los avisos de lectura vienen con las cifras a la inglesa («198,226,800»): se escriben como en Chile («198.226.800»). */
const cifras = t => String(t ?? '').replace(/\b\d{1,3}(?:,\d{3})+\b/g, m => m.replace(/,/g, '.'));

/* s.r: la respuesta de la API; s.pend: cuántos de sus hallazgos siguen pendientes; s.primero: el primero de ellos;
   s.previos: {n, pend} los hallazgos de ese oferente que ya estaban (al reemplazar su cotización).
   v: si es otra versión de un oferente que ya cotizó, lo que suma versiones.js ({p, boton}: la frase y «Ver qué cambió»).
   extra: HTML antes de las acciones (la entrada a lo que hizo la cuadrilla con la cotización, bitacora.js). */
export function resultado(s, v = {}, extra = '') {
  const r = s.r, f = subida(r, s.pend, s.previos), avisos = r.avisos_lectura || [];
  return `<div class="dice"><div class="cod">Sumé la cotización · ${esc(r.oferente)}</div>
    <h1>${esc(f.titular)}</h1><p>${esc(f.detalle)}</p>${v.p || ''}
    ${avisos.length ? `<h2>Al leerla noté</h2><ul class="chq">${avisos.map(a => `<li><p>${esc(cifras(a))}</p></li>`).join('')}</ul>` : ''}${extra}
    <div class="acc">${s.primero
      ? `<button class="si" data-accion="ver-nuevo">${s.pend === 1 ? 'Verla' : 'Ver la primera'} →</button>${v.boton || ''}<button class="saltar" data-accion="salir-subida">Volver a donde estaba</button>`
      : `<button class="si" data-accion="salir-subida">Seguir →</button>${v.boton || ''}`}</div></div>`;
}
