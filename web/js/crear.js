/* Crear una licitación desde la web (Uni recibe el itemizado y lo ordena): los campos, su validación y el cuerpo de
   la copia. Funciones puras: la página es ?crear=1 de inicio.js, que guarda el estado. La zona del itemizado es la
   misma de subir.js. Todo dato pasa por esc().
   Copiar (c.copia): parte de una obra que ya tienes (su fila de GET /licitaciones) y pide solo el nombre; la región
   viene elegida y se puede cambiar. */

import { esc } from './frases.js';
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
  if (c.copia) return null;   // el itemizado es el de la licitación que se copia
  const a = errorItemizado(c.itemizado);
  return a ? { campo: 'itemizado', texto: a } : null;
}

/* campo: 'nombre' | 'obra' | 'region' | 'itemizado' | null (lo que respondió la API). */
const avisoId = campo => `c-${campo || 'envio'}-aviso`;
const aviso = (c, campo) => c.error && c.error.campo === campo
  ? `<p class="aviso" id="${avisoId(campo)}" role="alert">${esc(c.error.texto)}</p>` : '';
const invalido = (c, campo) => c.error?.campo === campo ? ` aria-invalid="true" aria-describedby="${avisoId(campo)}"` : '';

/* Lo de adentro del formulario: se vuelve a pintar solo, sin repetir la entrada. */
export function campos(c) {
  if (c.copia) return camposCopia(c);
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

function camposCopia(c) {
  return `<div class="campo"><label class="campo-e" for="cNombre">Nombre de la copia</label>
      <input type="text" id="cNombre" data-accion="nombre-licitacion" maxlength="${LARGO[1]}" autocomplete="off" spellcheck="false" value="${esc(c.nombre)}"${invalido(c, 'nombre')}>${aviso(c, 'nombre')}</div>
    <div class="campo">${selector({ id: 'cRegion', etiqueta: 'Región de la obra', accion: 'region', valor: c.region,
      opciones: [{ valor: '', texto: 'Elige la región' }, ...REGIONES], attrs: invalido(c, 'region') })}${aviso(c, 'region')}</div>
    ${aviso(c, null)}
    <div class="acc"><button class="si" type="submit">Copiar la licitación</button><button class="saltar" type="button" data-accion="salir-creacion">Volver sin copiar</button></div>`;
}

/* El cuerpo de POST …/copiar: el nombre, y la región solo si cambió (lo que no va se hereda). */
export const cuerpoCopia = (c, o) => ({ nombre: limpio(c.nombre), ...(c.region !== o?.region ? { region: c.region } : {}) });

