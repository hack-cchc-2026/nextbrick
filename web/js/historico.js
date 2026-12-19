/* Cargar el histórico de la empresa (la memoria de Billi y Archi): lo que dicen, como HTML. Funciones puras: el estado
   vive en app.js (S.historico). La zona del archivo es la de subir.js, con su propio tipo. Todo dato pasa por esc(). */

import { esc, historicoCargado, cambiosHistorico, borradoHistorico, borrarPregunta, dudosa, otrasDudosas } from './frases.js';
import { zona, errorArchivo as errorDe } from './subir.js';

/* Quién recibe cada histórico, y al revés. */
export const QUIEN = { precios: 'billi', proveedores: 'archi' };
export const TIPO = { billi: 'precios', archi: 'proveedores' };

const ARCHIVO = { id: 'hArchivo', accion: 'archivo-historico', extensiones: ['.xlsx', '.csv'], formatos: 'Excel (.xlsx) o CSV',
  falta: 'Elige el archivo de tu planilla.', sube: 'Sube tu planilla' };
export const errorArchivo = f => errorDe(f, ARCHIVO);

/* campo: 'archivo' | null (lo que respondió la API). */
const avisoId = campo => `h-${campo || 'envio'}-aviso`;
const aviso = (s, campo) => s.error && s.error.campo === campo
  ? `<p class="aviso" id="${avisoId(campo)}" role="alert">${esc(s.error.texto)}</p>` : '';
const invalido = (s, campo) => s.error?.campo === campo ? ` aria-invalid="true" aria-describedby="${avisoId(campo)}"` : '';

const TEXTO = {
  precios: {
    cod: 'Lo que has pagado antes', titular: 'Pásame lo que has pagado antes.',
    detalle: 'Con eso comparo cada precio contra lo que pagó tu empresa, no contra la demostración. Me sirve una planilla con fecha, región, descripción o código, unidad y precio unitario, en pesos o en UF.',
    archivo: 'Planilla con lo que has pagado',
    sumar: 'Lo agrego a lo que ya tengo. Una fila repetida no la cuento dos veces.',
    reemplazar: 'Dejo solo lo de este archivo: los precios de demostración y lo que cargaste antes quedan fuera.',
    boton: 'Cargar lo que has pagado',
    invita: 'Si me pasas lo que has pagado antes, comparo contra lo tuyo y no contra la demostración.'
  },
  proveedores: {
    cod: 'Cómo les fue a tus proveedores', titular: 'Pásame cómo les fue a tus proveedores.',
    detalle: 'Con eso recuerdo a cada proveedor por lo que vivió tu empresa con él. Me sirve una fila por contrato: RUT, razón social, obra, aumento de obra en %, días de atraso y, si lo tienes, el PPC.',
    archivo: 'Planilla con los contratos',
    sumar: 'Lo agrego a lo que ya tengo. Si un proveedor ya estaba, le sumo estos contratos; uno de la misma obra lo actualizo.',
    reemplazar: 'Dejo solo lo de este archivo: las fichas de demostración y lo que cargaste antes quedan fuera.',
    boton: 'Cargar cómo les fue a tus proveedores',
    invita: 'Si me pasas cómo les fue a tus proveedores, los recuerdo por lo que vivió tu empresa y no por la demostración.'
  }
};

/* El botón que abre la carga (panel «¿De dónde saca esto…?» y escena vacía) y la invitación de la escena vacía. */
export const entrada = (tipo, clase = '') =>
  `<button${clase ? ` class="${clase}"` : ''} data-accion="historico" data-t="${esc(tipo)}">${esc(TEXTO[tipo].boton)}</button>`;
export const invitacion = tipo => TEXTO[tipo].invita;

const MODOS = [['sumar', 'Sumarlo'], ['reemplazar', 'Reemplazarlo']];

/* Las filas que no se cargaron, una por una. ds: [{fila, hoja, texto, motivo, codigo_sugerido}]; total: cuántas hubo. */
function dudosasHTML(ds, total) {
  if (!ds?.length) return '';
  const mas = otrasDudosas(total ?? ds.length, ds.length);
  return `<h2>Filas que no cargué</h2><ul class="chq">${ds.map(d => `<li><p>${esc(dudosa(d))}</p></li>`).join('')}</ul>` +
    (mas ? `<p class="pesos">${esc(mas)}</p>` : '');
}

/* Lo de adentro del formulario: se vuelve a pintar solo, sin repetir la entrada de la escena. */
export function campos(s) {
  const t = TEXTO[s.tipo];
  return `<div class="campo"><span class="campo-e" id="hArchivo-e">${esc(t.archivo)}</span>${zona(s.archivo, ARCHIVO, invalido(s, 'archivo'))}${aviso(s, 'archivo')}</div>
    <div class="campo"><div class="crit" role="group" aria-labelledby="hModo-e"><span id="hModo-e">¿Y lo que ya tengo?</span>${MODOS.map(([m, txt]) =>
      `<button type="button" id="hModo-${m}" data-accion="modo-hist" data-m="${m}" aria-pressed="${s.modo === m}" aria-describedby="hModo-n">${txt}</button>`).join('')}</div>
      <p class="pesos" id="hModo-n">${esc(t[s.modo])}</p></div>
    ${aviso(s, null)}${dudosasHTML(s.error?.dudosas, s.error?.dudosas?.length)}
    <div class="acc"><button class="si" type="submit">Cargar la planilla</button><button class="saltar" type="button" data-accion="salir-hist">Volver sin cargar</button></div>`;
}

/* Volver a los datos de demostración: discreto, y con su propia confirmación en dos pasos. m: GET /historico.
   Solo aparece si la empresa cargó algo (o reemplazó la demo). */
export function borrar(s, m) {
  const p = m?.precios?.cargados || 0, v = m?.proveedores?.cargados || 0;
  if (!p && !v && m?.precios?.modo !== 'reemplazar' && m?.proveedores?.modo !== 'reemplazar') return '';
  if (s.borrar === 'borrando') return `<p class="pesos" role="status">Volviendo a los datos de demostración…</p>`;
  if (s.borrar === 'confirma') return `<div class="confirma" role="group" aria-labelledby="hBorrar-t">
      <p id="hBorrar-t">${esc(borrarPregunta(p, v))}</p>${s.borrarError ? `<p class="aviso" role="alert">${esc(s.borrarError)}</p>` : ''}
      <div class="acc"><button class="si" data-accion="borrar-hist-si">Sí, volver a la demostración</button><button class="saltar" data-accion="borrar-hist-no">No, dejarlo como está</button></div></div>`;
  return `<div class="acc"><button class="saltar" data-accion="borrar-hist">Volver a los datos de demostración</button></div>`;
}

export function formulario(s, m) {
  const t = TEXTO[s.tipo];
  return `<div class="dice"><div class="cod">${esc(t.cod)}</div>
    <h1>${esc(t.titular)}</h1><p>${esc(t.detalle)}</p>
    <form id="hForm" class="subir" data-accion="cargar-hist" novalidate>${campos(s)}</form>
    <div id="hBorrar">${borrar(s, m)}</div></div>`;
}

export function leyendo(s) {
  return `<div class="dice" aria-busy="true"><div class="cod">${esc(TEXTO[s.tipo].cod)} · ${esc(s.archivo?.name)}</div>
    <h1>Estoy leyendo tu planilla…</h1>
    <p class="hace">${s.modo === 'reemplazar' ? 'Reemplazo lo que tenía por lo de este archivo.' : 'Lo sumo a lo que ya tenía.'}</p>
    <div class="pesos">Después los Brickies vuelven a revisar esta licitación con la memoria nueva.</div></div>`;
}

/* Al terminar: ver lo nuevo (si hay algo pendiente) o volver a donde estaba. */
function acciones(s) {
  return `<div class="acc">${s.primero
    ? `<button class="si" data-accion="ver-nuevo-hist">${s.cambios?.pend === 1 ? 'Verla' : 'Ver la primera'} →</button><button class="saltar" data-accion="salir-hist">Volver a donde estaba</button>`
    : '<button class="si" data-accion="salir-hist">Seguir →</button>'}</div>`;
}

/* s.r: la respuesta de la API; s.cambios: qué cambió en la licitación abierta (null si no se pudo releer). */
export function resultado(s, m) {
  const f = historicoCargado(s.r, s.tipo);
  return `<div class="dice"><div class="cod">${esc(TEXTO[s.tipo].cod)} · ${esc(s.archivo?.name)}</div>
    <h1>${esc(f.titular)}</h1>${f.detalle ? `<p>${esc(f.detalle)}</p>` : ''}<p>${esc(cambiosHistorico(s.cambios))}</p>
    ${dudosasHTML(s.r.filas_dudosas, s.r.n_filas_dudosas)}
    ${acciones(s)}<div id="hBorrar">${borrar(s, m)}</div></div>`;
}

/* s.rb: la respuesta de DELETE /historico/cargado. */
export function borrado(s) {
  const f = borradoHistorico(s.rb);
  return `<div class="dice"><div class="cod">Datos de demostración</div>
    <h1>${esc(f.titular)}</h1><p>${esc(f.detalle)}</p><p>${esc(cambiosHistorico(s.cambios))}</p>${acciones(s)}</div>`;
}
