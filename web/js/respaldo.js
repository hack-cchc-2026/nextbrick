/* Archi: guardar una copia de la licitación (una descarga) y recuperarla (subir el archivo y confirmar en dos pasos,
   porque reemplaza), como HTML. Funciones puras: el estado vive en app.js (S.respaldo) y las frases, aquí mismo.
   El archivo se lee en el navegador antes de enviarlo (leer): así Archi dice de qué licitación es la copia, de cuándo
   y qué se pierde, antes de tocar nada. La zona del archivo es la de subir.js, con su propio tipo. Todo dato pasa por esc(). */

import { esc, num } from './frases.js';
import { zona, errorArchivo as errorDe } from './subir.js';
import { cuando } from './registro.js';
import { integrante } from './personajes.js';

const ARCHIVO = { id: 'rpArchivo', accion: 'archivo-respaldo', extensiones: ['.json'], formatos: 'la copia que guardaste (.json)',
  falta: 'Elige el archivo de la copia.', sube: 'Sube la copia' };
export const errorArchivo = f => errorDe(f, ARCHIVO);
const FORMATO = 'nextbrick-respaldo';   // respaldo.FORMATO: la versión la decide la API (422 si no la sabe leer)

const lista = xs => xs.length < 2 ? xs.join('') : `${xs.slice(0, -1).join(', ')} y ${xs.at(-1)}`;
const cuantas = (n, una, varias) => `${num(n)} ${n === 1 ? una : varias}`;

/* El nombre del archivo que se descarga: «nextbrick-mirador-sanitarias-2026-12-19.json». */
export const nombreArchivo = (id, hoy = new Date()) =>
  `nextbrick-${id}-${hoy.getFullYear()}-${String(hoy.getMonth() + 1).padStart(2, '0')}-${String(hoy.getDate()).padStart(2, '0')}.json`;

/* Lo que trae la copia (las secciones de GET …/respaldo) y lo que no. */
const INCLUYE = () => `las cotizaciones que se subieron, con sus versiones; tus decisiones y lo que aprendió ${integrante('uni').nombre}; `
  + 'las consultas y lo que respondieron los oferentes; tu presupuesto; la adjudicación y el cierre del contrato; los invitados, '
  + 'y el registro de quién decidió qué';

/* En el panel «¿De dónde saca esto Archi?». url: la descarga (null en modo ejemplo: no se ofrece). entra: se puede recuperar. */
export function panel(url, id, entra) {
  if (!url) return '';
  return `<div><b>Una copia de esta licitación</b>${esc(`Guardo en un archivo todo lo de aquí: ${INCLUYE()}. El histórico de la empresa no va: ese es de todas las licitaciones.`)}
    <a href="${esc(url)}" download="${esc(nombreArchivo(id))}">Guardar una copia de esta licitación</a>${entra ? ' · <button data-accion="respaldo">Recuperar una copia</button>' : ''}</div>`;
}

/* El texto del archivo → {datos, info: {id, nombre, demo, generado_en}} o {error}. Solo mira que sea una copia de NextBrick. */
export function leer(texto) {
  let d;
  try { d = JSON.parse(texto); } catch { return { error: 'No pude leer este archivo: no es una copia de NextBrick.' }; }
  const l = d?.licitacion;
  if (d?.formato !== FORMATO || typeof l?.id !== 'string' || !l.id || !d.secciones || typeof d.secciones !== 'object')
    return { error: 'Este archivo no es una copia de NextBrick. Es el que se descarga con «Guardar una copia de esta licitación».' };
  return { datos: d, info: { id: l.id, nombre: l.nombre || l.id, demo: !!l.demo, generado_en: d.generado_en || null } };
}

/* «hoy a las 04:07», «el jueves 17 de diciembre a las 04:07»; sin fecha, «cuando guardaste la copia». */
export function alGuardarla(f) {
  const c = cuando(f);
  if (!c || c.includes('Invalid')) return 'cuando guardaste la copia';
  return /^\d/.test(c) ? `hoy a las ${c}` : `el ${c.replace(', ', ' a las ')}`;
}

/* ---------- la escena ---------- */

const avisoId = campo => `rp-${campo || 'envio'}-aviso`;
const aviso = (k, campo) => k.error && k.error.campo === campo
  ? `<p class="aviso" id="${avisoId(campo)}" role="alert">${esc(k.error.texto)}</p>` : '';
const invalido = (k, campo) => k.error?.campo === campo ? ` aria-invalid="true" aria-describedby="${avisoId(campo)}"` : '';

/* Qué va a pasar al recuperarla. ctx: {id: la licitación abierta, existe: la de la copia está en este NextBrick}. */
function quePasa(info, ctx) {
  const nombre = `«${info.nombre}»`, cuando = alGuardarla(info.generado_en);
  const xs = [];
  if (info.id !== ctx.id) xs.push(`Es la copia de ${nombre}, no de la que tienes abierta. Al terminar te llevo a ella.`);
  xs.push(info.demo || ctx.existe
    ? `Al recuperarla, ${nombre} vuelve a como estaba ${cuando}: lo que se hizo después en ella se pierde.`
    : `${nombre} ya no está: la vuelvo a crear como estaba ${cuando}.`);
  return xs.join(' ');
}

/* Lo de adentro del formulario: el archivo y, con la copia leída, la confirmación en dos pasos. */
export function campos(k, ctx) {
  const acc = k.estado === 'confirma'
    ? `<div class="confirma" role="group" aria-labelledby="rpConfirma-t"><p id="rpConfirma-t">${esc(`${quePasa(k.info, ctx)} ¿Sigo?`)}</p>
        <div class="acc"><button class="si" type="submit">Sí, recuperarla</button><button class="saltar" type="button" data-accion="respaldo-no">No, dejarla como está</button></div></div>`
    : `<div class="acc"><button class="si" type="submit">Recuperar la copia</button><button class="saltar" type="button" data-accion="salir-respaldo">Volver sin recuperar</button></div>`;
  return `<div class="campo"><span class="campo-e" id="rpArchivo-e">Archivo de la copia</span>${zona(k.archivo, ARCHIVO, invalido(k, 'archivo'))}${aviso(k, 'archivo')}</div>
    ${aviso(k, null)}${acc}`;
}

export function formulario(k, ctx) {
  return `<div class="dice"><div class="cod">Recuperar una copia</div>
    <h1>Pásame la copia y dejo la licitación como estaba.</h1>
    <p>Es el archivo que se descarga con «Guardar una copia de esta licitación». Antes de tocar nada te digo de cuál es y qué se pierde.</p>
    <form id="rpForm" class="subir" data-accion="recuperar-respaldo" novalidate>${campos(k, ctx)}</form></div>`;
}

export function recuperando(k) {
  return `<div class="dice" aria-busy="true"><div class="cod">Recuperar una copia · ${esc(k.archivo?.name)}</div>
    <h1>Estoy dejando «${esc(k.info?.nombre)}» como estaba…</h1>
    <p class="hace">Vuelvo a poner cada cosa en su lugar.</p></div>`;
}

/* Lo que volvió, en palabras. secciones: {nombre: cuántos} de POST /licitaciones/respaldo. */
const QUE = {
  cotizaciones_subidas: n => cuantas(n, 'cotización subida', 'cotizaciones subidas'),
  decisiones: n => cuantas(n, 'decisión', 'decisiones'),
  sinonimos: n => cuantas(n, 'partida aprendida', 'partidas aprendidas'),
  consultas_oferente: n => cuantas(n, 'consulta a un oferente', 'consultas a oferentes'),
  presupuesto: () => 'tu presupuesto',
  adjudicacion: () => 'la adjudicación',
  cierre: () => 'el cierre del contrato',
  ciclo_e_invitados: n => cuantas(n, 'invitado', 'invitados'),
  auditoria: n => cuantas(n, 'anotación del registro', 'anotaciones del registro')
};

/* k.r: {id, origen, modo, secciones, secciones_ignoradas}. */
export function resultado(k) {
  const r = k.r, s = r.secciones || {};
  const volvio = Object.keys(QUE).filter(x => s[x] > 0).map(x => QUE[x](s[x]));
  const ign = r.secciones_ignoradas || [];
  return `<div class="dice"><div class="cod">Recuperar una copia · ${esc(k.archivo?.name)}</div>
    <h1>${esc(`Listo: «${k.info?.nombre}» quedó como estaba ${alGuardarla(k.info?.generado_en)}.`)}</h1>
    <p>${esc(volvio.length ? `Recuperé ${lista(volvio)}.` : 'La copia no traía nada hecho: la licitación quedó como recién empezada.')}</p>
    ${ign.length ? `<p>${esc(`La copia traía ${ign.length === 1 ? 'una parte' : 'partes'} que no conozco (${ign.join(', ')}): ${ign.length === 1 ? 'la dejé' : 'las dejé'} fuera.`)}</p>` : ''}
    <div class="acc"><button class="si" data-accion="abrir-respaldo">Ver cómo quedó →</button></div></div>`;
}
