/* Crear una licitación desde la web (Uni recibe el itemizado y lo ordena), la licitación vacía que queda y cómo se
   borra. Funciones puras que devuelven HTML: el estado vive en app.js (S.crear y S.borrar). La zona del itemizado es la
   misma de subir.js. Todo dato pasa por esc(). */

import { esc, itemizadoTxt } from './frases.js';
import { selector } from './selector.js';
import { zona, errorArchivo, limpio } from './subir.js';

const LARGO = [3, 120];   // los mismos límites de la API para el nombre; la obra, hasta 120
/* Las regiones en orden de norte a sur, con el código que espera la API. */
export const REGIONES = [['15', 'Arica y Parinacota'], ['01', 'Tarapacá'], ['02', 'Antofagasta'], ['03', 'Atacama'],
  ['04', 'Coquimbo'], ['05', 'Valparaíso'], ['13', 'Metropolitana de Santiago'], ['06', "O'Higgins"], ['07', 'Maule'],
  ['16', 'Ñuble'], ['08', 'Biobío'], ['09', 'La Araucanía'], ['14', 'Los Ríos'], ['10', 'Los Lagos'], ['11', 'Aysén'],
  ['12', 'Magallanes']].map(([valor, texto]) => ({ valor, texto }));
const ITEMIZADO = { id: 'cItemizado', accion: 'itemizado', extensiones: ['.xlsx', '.csv'], formatos: 'Excel (.xlsx) o CSV',
  falta: 'Elige el archivo del itemizado.', sube: 'Sube el itemizado' };

/* Qué tiene de malo el itemizado, o null. */
export const errorItemizado = f => errorArchivo(f, ITEMIZADO);

/* El primer problema antes de enviar ({campo, texto}), o null. */
export function validar(c) {
  const n = limpio(c.nombre), [min, max] = LARGO;
  if (!n) return { campo: 'nombre', texto: 'Escribe el nombre de la licitación.' };
  if (n.length < min) return { campo: 'nombre', texto: `El nombre tiene que tener al menos ${min} letras.` };
  if (n.length > max) return { campo: 'nombre', texto: `El nombre puede tener hasta ${max} caracteres.` };
  if (limpio(c.obra).length > max) return { campo: 'obra', texto: `El nombre de la obra puede tener hasta ${max} caracteres.` };
  if (!REGIONES.some(r => r.valor === c.region)) return { campo: 'region', texto: 'Elige la región de la obra.' };
  const a = errorItemizado(c.itemizado);
  return a ? { campo: 'itemizado', texto: a } : null;
}

/* campo: 'nombre' | 'obra' | 'region' | 'itemizado' | null (lo que respondió la API). */
const avisoId = campo => `c-${campo || 'envio'}-aviso`;
const aviso = (c, campo) => c.error && c.error.campo === campo
  ? `<p class="aviso" id="${avisoId(campo)}" role="alert">${esc(c.error.texto)}</p>` : '';
const invalido = (c, campo) => c.error?.campo === campo ? ` aria-invalid="true" aria-describedby="${avisoId(campo)}"` : '';

/* Lo de adentro del formulario: se vuelve a pintar solo, sin repetir la entrada de la escena. */
export function campos(c) {
  return `<div class="campo"><label class="campo-e" for="cNombre">Nombre de la licitación</label>
      <input type="text" id="cNombre" data-accion="nombre-licitacion" maxlength="${LARGO[1]}" autocomplete="off" spellcheck="false" value="${esc(c.nombre)}"${invalido(c, 'nombre')}>${aviso(c, 'nombre')}</div>
    <div class="campo"><label class="campo-e" for="cObra">Obra <small>(opcional)</small></label>
      <input type="text" id="cObra" data-accion="obra-licitacion" maxlength="${LARGO[1]}" autocomplete="off" spellcheck="false" value="${esc(c.obra)}"${invalido(c, 'obra')}>${aviso(c, 'obra')}</div>
    <div class="campo">${selector({ id: 'cRegion', etiqueta: 'Región de la obra', accion: 'region', valor: c.region,
      opciones: [{ valor: '', texto: 'Elige la región' }, ...REGIONES], attrs: invalido(c, 'region') })}${aviso(c, 'region')}</div>
    <div class="campo"><span class="campo-e" id="cItemizado-e">Itemizado del estudio</span>${zona(c.itemizado, ITEMIZADO, invalido(c, 'itemizado'))}${aviso(c, 'itemizado')}</div>
    ${aviso(c, null)}
    <div class="acc"><button class="si" type="submit">Crear la licitación</button><button class="saltar" type="button" data-accion="salir-creacion">Volver sin crear</button></div>`;
}

export function formulario(c) {
  return `<div class="dice"><div class="cod">Crear una licitación</div>
    <h1>Pásame el itemizado y armo la licitación.</h1>
    <p>Le pongo a cada línea su código, para comparar las cotizaciones que vayan llegando. Después me las sumas una a una.</p>
    <form id="cForm" class="subir" data-accion="crear" novalidate>${campos(c)}</form></div>`;
}

export function creando(c) {
  return `<div class="dice" aria-busy="true"><div class="cod">Crear una licitación · ${esc(c.itemizado?.name)}</div>
    <h1>Estoy ordenando el itemizado de ${esc(limpio(c.nombre))}…</h1>
    <p class="hace">Le busco su código a cada línea.</p></div>`;
}

/* La licitación sin cotizaciones: lo único que hay que hacer es sumar la primera. lic: GET /licitaciones/{id};
   l: su fila de GET /licitaciones (o null mientras no llega); borrar: el HTML de borrarHTML, o ''. */
export function primera(lic, l, borrar) {
  const hice = itemizadoTxt(l);
  return `<div class="dice"><div class="cod">${esc([lic.nombre, lic.obra].filter(Boolean).join(' · '))}</div>
    <h1>Aún no llega ninguna cotización. Súmame la primera.</h1>
    ${hice ? `<p>${esc(hice)}</p>` : ''}<p>Cuando llegue, la cuadrilla la revisa sola y te muestra lo que encuentre, una cosa a la vez.</p>
    <div class="acc"><button class="si" data-accion="sumar">＋ Sumar la primera cotización</button></div>${borrar}</div>`;
}

/* Dell sin oferentes: nada que ponderar todavía. */
export function sinOferentes(borrar) {
  return `<div class="dice"><div class="cod">Recomendación para quien adjudica</div>
    <h1>Todavía no tengo a quién recomendar.</h1>
    <p>Cuando lleguen las cotizaciones, las peso con tu criterio y te digo a quién adjudicaría.</p>
    <div class="acc"><button class="si" data-accion="sumar">＋ Sumar una cotización</button></div>${borrar}</div>`;
}

/* Un integrante sin hallazgos. n: cuántas cotizaciones tiene la licitación. null: lo de siempre (lo pinta app.js). */
export function nadaQueRevisar(c, n) {
  if (n === 0) return 'Aún no llega ninguna cotización. Cuando llegue, la reviso.';
  if (n === 1 && c.id === 'compi') return 'Con una sola cotización no tengo con qué comparar las cantidades.';
  return null;
}

/* Borrar una licitación creada desde la web: un enlace discreto y, al pedirlo, la confirmación en la misma escena.
   b: null | {estado: 'confirma' | 'borrando', error}. nombre: el de la licitación. Va dentro de #borrarP. */
export function borrarHTML(b, nombre) {
  if (!b) return `<div class="acc"><button class="saltar" data-accion="borrar">Borrar esta licitación</button></div>`;
  const ocupado = b.estado === 'borrando' ? ' disabled' : '';
  return `<div class="confirma" role="group" aria-labelledby="borrarT">
      <p id="borrarT">¿Borro «${esc(nombre)}»? Se pierden su itemizado, las cotizaciones y tus decisiones. No se puede deshacer.</p>
      ${b.error ? `<p class="aviso" role="alert">${esc(b.error)}</p>` : ''}
      <div class="acc"><button class="si" data-accion="borrar-si"${ocupado}>${b.estado === 'borrando' ? 'Borrando…' : 'Sí, borrarla'}</button><button data-accion="borrar-no"${ocupado}>No, dejarla</button></div></div>`;
}
