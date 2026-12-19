/* Selector propio en lugar del <select> del navegador: patrón «select-only combobox» de WAI-ARIA.
   selector() devuelve el HTML (función pura); conectar(contenedor) le da comportamiento una vez, por delegación.
   El estado vive en el DOM: aria-expanded y aria-activedescendant en el botón, aria-selected en las opciones,
   y el valor elegido en data-valor del botón. Al elegir otro valor, el botón emite 'change' (burbujea), como un <select>.
   El foco se queda siempre en el botón; la lista es fija (position:fixed) para que no la corte la escena con scroll. */

import { esc } from './frases.js';

/* opciones: [{valor, texto}]; valor: el elegido (si no está, el primero). oculta: la etiqueta solo para lectores de pantalla.
   attrs: atributos extra del botón, ya escapados (p. ej. aria-invalid y aria-describedby de un campo con aviso). */
export function selector({ id, etiqueta, opciones, valor, accion, oculta = false, attrs = '' }) {
  const elegida = opciones.find(o => o.valor === valor) || opciones[0];
  return `<div class="sel"><span class="sel-e${oculta ? ' oculta' : ''}" id="${esc(id)}-e">${esc(etiqueta)}</span>
    <button type="button" class="sel-b" id="${esc(id)}" role="combobox" aria-haspopup="listbox" aria-expanded="false"
      aria-controls="${esc(id)}-l" aria-labelledby="${esc(id)}-e" data-accion="${esc(accion)}" data-valor="${esc(elegida?.valor)}"${attrs}><span class="sel-v">${esc(elegida?.texto)}</span></button>
    <ul class="sel-l" id="${esc(id)}-l" role="listbox" aria-labelledby="${esc(id)}-e" hidden>${opciones.map((o, i) =>
      `<li id="${esc(id)}-${i}" role="option" aria-selected="${o === elegida}" data-valor="${esc(o.valor)}">${esc(o.texto)}</li>`).join('')}</ul></div>`;
}

const ALTO_MAX = 320, AIRE = 6, BUSCA_MS = 700;

const lista = b => b.parentElement.querySelector('[role=listbox]');
const opciones = b => [...lista(b).querySelectorAll('[role=option]')];
const activa = b => b.ownerDocument.getElementById(b.getAttribute('aria-activedescendant') || '');
const abierto = b => b.getAttribute('aria-expanded') === 'true';
const plano = s => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();

function mover(b, o, verla = true) {
  if (!o) return;
  activa(b)?.removeAttribute('data-activa');
  o.setAttribute('data-activa', '');
  b.setAttribute('aria-activedescendant', o.id);
  if (!verla) return;
  const l = o.parentElement;   // solo la lista hace scroll: scrollIntoView podría mover la escena, y eso la cierra
  if (o.offsetTop < l.scrollTop) l.scrollTop = o.offsetTop;
  else if (o.offsetTop + o.offsetHeight > l.scrollTop + l.clientHeight) l.scrollTop = o.offsetTop + o.offsetHeight - l.clientHeight;
}

/* Abre hacia donde cabe dentro de la caja (la escena): abajo si alcanza, si no hacia el lado con más espacio. */
function ubicar(b, l, caja) {
  const r = b.getBoundingClientRect(), c = caja.getBoundingClientRect(), html = b.ownerDocument.documentElement;
  l.style.minWidth = `${Math.min(r.width, html.clientWidth - AIRE * 2)}px`;   // en el teléfono, nunca más ancha que la pantalla
  const abajo = c.bottom - r.bottom - AIRE * 2, arriba = r.top - c.top - AIRE * 2;
  const sube = l.scrollHeight > abajo && arriba > abajo;
  l.style.maxHeight = `${Math.min(ALTO_MAX, sube ? arriba : abajo)}px`;
  l.style.top = sube ? '' : `${r.bottom + AIRE}px`;
  l.style.bottom = sube ? `${html.clientHeight - r.top + AIRE}px` : '';
  /* El ancho se mide con todo el espacio (pegada a la izquierda) y ya con su alto: el ancho de una lista fija depende de
     dónde empieza y de su barra de scroll, y en el teléfono se salía por la derecha. */
  l.style.left = `${AIRE}px`;
  l.style.left = `${Math.max(AIRE, Math.min(r.left, html.clientWidth - l.offsetWidth - AIRE))}px`;
}

function abrir(b, caja, o, borde = caja) {
  caja.querySelectorAll('.sel-b[aria-expanded=true]').forEach(otro => { if (otro !== b) cerrar(otro); });
  /* Una entrada en curso con transform (la de .dice) haría que la lista fija se ubique respecto de ese ancestro: se termina.
     Con CSS (animation:none mientras está abierta) la entrada volvía a correr al cerrar. */
  caja.getAnimations?.({ subtree: true }).forEach(a => { if (a.effect?.target?.contains(b)) a.finish(); });
  const l = lista(b);
  l.hidden = false;
  b.setAttribute('aria-expanded', 'true');
  ubicar(b, l, borde);
  mover(b, o || l.querySelector('[aria-selected=true]') || opciones(b)[0]);
}

function cerrar(b) {
  activa(b)?.removeAttribute('data-activa');
  b.removeAttribute('aria-activedescendant');
  b.setAttribute('aria-expanded', 'false');
  lista(b).hidden = true;
}

function elegir(b, o) {
  cerrar(b);
  if (!o || o.getAttribute('aria-selected') === 'true') return;
  lista(b).querySelector('[aria-selected=true]')?.setAttribute('aria-selected', 'false');
  o.setAttribute('aria-selected', 'true');
  b.dataset.valor = o.dataset.valor;
  b.querySelector('.sel-v').textContent = o.textContent;
  b.dispatchEvent(new Event('change', { bubbles: true }));
}

/* Escribir salta a la opción que empieza así: las letras seguidas (menos de BUSCA_MS entre una y otra) se suman;
   la misma letra repetida recorre las opciones que empiezan con ella. */
function buscar(b, tecla, t) {
  const sigue = t < +(b.dataset.buscaHasta || 0);
  const txt = (sigue ? b.dataset.busca : '') + plano(tecla);
  Object.assign(b.dataset, { busca: txt, buscaHasta: t + BUSCA_MS });
  const os = opciones(b), una = [...txt].every(c => c === txt[0]);
  const i = os.indexOf(activa(b) || lista(b).querySelector('[aria-selected=true]'));
  const desde = una ? i + 1 : Math.max(i, 0);
  const vuelta = [...os.slice(desde), ...os.slice(0, desde)];
  return vuelta.find(o => plano(o.textContent).startsWith(txt)) || (una ? vuelta.find(o => plano(o.textContent).startsWith(txt[0])) : null);
}

function tecla(e, caja, borde) {
  const b = e.target.closest?.('.sel-b');
  if (!b || e.altKey || e.ctrlKey || e.metaKey) return;
  const k = e.key, os = opciones(b);
  const letra = k.length === 1 && (k !== ' ' || e.timeStamp < +(b.dataset.buscaHasta || 0));
  if (letra) {
    e.preventDefault();
    const o = buscar(b, k, e.timeStamp);
    if (!abierto(b)) abrir(b, caja, o, borde);
    else mover(b, o);
    return;
  }
  if (!abierto(b)) {
    if (['Enter', ' ', 'ArrowDown', 'ArrowUp'].includes(k)) abrir(b, caja, null, borde);
    else if (k === 'Home' || k === 'End') abrir(b, caja, k === 'Home' ? os[0] : os.at(-1), borde);
    else return;
    e.preventDefault();
    return;
  }
  const i = os.indexOf(activa(b));
  switch (k) {
    case 'ArrowDown': mover(b, os[Math.min(i + 1, os.length - 1)]); break;
    case 'ArrowUp': mover(b, os[Math.max(i - 1, 0)]); break;
    case 'Home': mover(b, os[0]); break;
    case 'End': mover(b, os.at(-1)); break;
    case 'Enter': case ' ': elegir(b, activa(b)); break;
    case 'Escape': cerrar(b); break;
    case 'Tab': cerrar(b); return;   // deja pasar el foco
    default: return;
  }
  e.preventDefault();
}

/* Una vez por contenedor. Clic fuera o cambio de tamaño cierran la lista abierta.
   borde: dentro de qué se abre la lista; por defecto el mismo contenedor (la escena). Uno chico, como la cabecera,
   pasa la página entera (document.documentElement). */
export function conectar(caja, borde = caja) {
  const doc = caja.ownerDocument;
  const cerrarTodo = (salvo = null) => caja.querySelectorAll('.sel-b[aria-expanded=true]').forEach(b => {
    if (!salvo || !b.parentElement.contains(salvo)) cerrar(b);
  });
  caja.addEventListener('click', e => {
    const o = e.target.closest('.sel-l [role=option]');
    const b = o ? o.closest('.sel').querySelector('.sel-b') : e.target.closest('.sel-b');
    if (!b || b.disabled) return;
    b.focus();   // Safari no enfoca los botones al hacer clic
    if (o) elegir(b, o);
    else if (abierto(b)) cerrar(b);
    else abrir(b, caja, null, borde);
  });
  caja.addEventListener('keydown', e => tecla(e, caja, borde));
  caja.addEventListener('keyup', e => { if (e.key === ' ' && e.target.closest?.('.sel-b')) e.preventDefault(); });   // sin clic nativo del espacio
  caja.addEventListener('mousedown', e => { if (e.target.closest('.sel-l')) e.preventDefault(); });   // el foco no deja el botón
  caja.addEventListener('mouseover', e => {
    const o = e.target.closest('.sel-l [role=option]');
    if (o) mover(o.closest('.sel').querySelector('.sel-b'), o, false);
  });
  /* Si la escena se mueve con la lista abierta (pasa sola al enfocar un botón que quedaba bajo el borde), la lista sigue
     a su botón; solo se cierra cuando el botón sale de la vista. */
  caja.addEventListener('scroll', () => caja.querySelectorAll('.sel-b[aria-expanded=true]').forEach(b => {
    const r = b.getBoundingClientRect(), c = caja.getBoundingClientRect();
    if (r.bottom < c.top || r.top > c.bottom) cerrar(b); else ubicar(b, lista(b), borde);
  }));
  doc.addEventListener('pointerdown', e => cerrarTodo(e.target));
  doc.defaultView.addEventListener('resize', () => cerrarTodo());
}
