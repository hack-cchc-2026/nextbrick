/* Uni: «Es otra» en una línea dudosa. En vez de descartarla, pide la partida correcta (selector propio, con búsqueda si
   son muchas) y la confirma con ese código; también se puede dejar fuera. Las opciones: si la línea es de una cotización,
   las partidas del itemizado de la licitación (solo esas se comparan); si es del itemizado mismo (licitación creada),
   las del catálogo NextBrick.
   Funciones puras que devuelven HTML o texto: el estado vive en app.js (S.elegir, S.elegidos). Todo dato pasa por esc().
   En modo ejemplo no hay itemizado: «Es otra» descarta, como siempre (ofrece() da false). */

import { esc, delItemizado } from './frases.js';
import { selector } from './selector.js';

const LARGO = 10;   // con más opciones que esto, aparece la búsqueda
const plano = s => String(s ?? '').normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().trim();
const minus = s => (s && !/^.[A-ZÁÉÍÓÚÑ]/.test(s) ? s.charAt(0).toLowerCase() + s.slice(1) : s || '');
const nombre = (p, codigo) => minus(p?.partida_nombre ?? p?.partida) || `la partida ${codigo}`;

/* Si «Es otra» abre la elección: una línea dudosa por decidir con un código sugerido (sin él, el botón es «Descartar»),
   con la API. */
export const ofrece = (h, mock) => !mock && h?.tipo === 'codigo_dudoso' && !!h.codigo && h.estado === 'pendiente';
/* De dónde salen las opciones: true, del catálogo (la línea es del itemizado); false, del itemizado de la licitación. */
export const delCatalogo = h => delItemizado(h);
const donde = h => delCatalogo(h) ? 'del catálogo' : 'del itemizado';

/* Las partidas que se pueden elegir: las del itemizado menos la que Uni ya sugirió, filtradas por nombre o código. */
export function opciones(e, h) {
  const todas = (e.partidas || []).filter(p => p.codigo && p.codigo !== h.codigo);
  const f = plano(e.filtro);
  return f ? todas.filter(p => plano(p.partida).includes(f) || plano(p.codigo).includes(f)) : todas;
}
const largo = (e, h) => (e.partidas || []).filter(p => p.codigo && p.codigo !== h.codigo).length > LARGO;

const avisoId = 'e-aviso';
const aviso = e => e.error ? `<p class="aviso" id="${avisoId}" role="alert">${esc(e.error)}</p>` : '';

/* El selector (o por qué no hay ninguno): se vuelve a pintar solo al buscar, sin tocar lo que se escribe. */
export function lista(e, h) {
  const os = opciones(e, h);
  if (!os.length) return `<p class="pesos" role="status">${esc(e.filtro ? `No encuentro ninguna partida con «${e.filtro.trim()}».` : `No tengo otras partidas ${donde(h).replace(/^del /, 'en el ')} para ofrecerte.`)}</p>`;
  const attrs = e.error && e.campo === 'partida' ? ` aria-invalid="true" aria-describedby="${avisoId}"` : '';
  return `<div class="campo">${selector({ id: 'ePartida', etiqueta: 'Partida correcta', accion: 'partida', valor: e.valor,
    opciones: [{ valor: '', texto: 'Elige la partida' }, ...os.map(p => ({ valor: p.codigo, texto: p.partida || p.codigo }))], attrs })}</div>`;
}

/* e: S.elegir = {hid, estado: cargando | elige | enviando | error, partidas, valor, filtro, error, campo}. */
export function panel(e, h) {
  if (!e || e.hid !== h.id) return '';
  const ocupado = e.estado === 'enviando' ? ' disabled' : '';
  const fuera = `<button data-accion="elegir-ninguna"${ocupado}>Ninguna: déjala fuera</button>`;
  const volver = `<button class="saltar" data-accion="elegir-no"${ocupado}>Volver</button>`;
  const intro = `<p class="elige-t" id="eT">¿Cuál es, entonces? Elígela entre las partidas ${donde(h)} y la aprendo para la próxima.</p>`;
  if (e.estado === 'cargando')
    return `<section class="elige" aria-labelledby="eT" aria-busy="true">${intro}<p class="hace">Buscando las partidas ${donde(h)}…</p></section>`;
  if (e.estado === 'error')
    return `<section class="elige" aria-labelledby="eT">${intro}<p class="aviso" role="alert">${esc(`No pude traer las partidas ${donde(h)}. ${e.error || ''}`.trim())}</p>
      <div class="acc"><button class="si" data-accion="elegir-reintentar">Reintentar</button>${fuera}${volver}</div></section>`;
  const hay = opciones(e, h).length || e.filtro;
  const buscar = largo(e, h) ? `<div class="campo"><label class="campo-e" for="eBuscar">Busca por nombre o código</label>
      <input type="text" id="eBuscar" data-accion="buscar-partida" autocomplete="off" spellcheck="false" value="${esc(e.filtro)}"${ocupado}></div>` : '';
  return `<section class="elige" aria-labelledby="eT">${intro}
    <div class="subir">${buscar}<div id="eSel">${lista(e, h)}</div></div>${aviso(e)}
    <div class="acc">${hay ? `<button class="si" data-accion="elegir-si"${ocupado}>${e.estado === 'enviando' ? 'Aprendiéndola…' : 'Es esta'}</button>` : ''}${fuera}${volver}</div></section>`;
}

/* La línea como la leyó Uni (para «la leí como»): si la persona eligió otra partida en esta visita, la que había sugerido. */
export const leida = (h, antes) => antes && h?.tipo === 'codigo_dudoso' && antes.codigo !== h.codigo
  ? { ...h, codigo: antes.codigo, partida_nombre: antes.partida_nombre } : h;

/* Lo que dice Uni de una línea dudosa. f: frasesDe(h); antes: {codigo, partida_nombre} que había sugerido si la persona
   eligió otra en esta visita (S.elegidos[h.id]), con nuevos: cuántos hallazgos aparecieron al sumarla a la comparación. */
export function frases(f, h, antes, mock) {
  if (h?.tipo !== 'codigo_dudoso') return f;
  const out = { ...f };
  if (!mock && h.codigo) out.rno = `No es ninguna partida ${donde(h)}: la dejo fuera de la comparación.`;
  if (antes && h.estado === 'confirmada' && antes.codigo !== h.codigo) {
    out.titular = `«${h.texto_original}» no era ${nombre(antes, antes.codigo)}: es ${nombre(h, h.codigo)}.`;
    const nuevos = antes.nuevos || 0;
    const mas = !nuevos ? '' : nuevos === 1 ? ' Ya entra a la comparación, y con eso los Brickies vieron una cosa nueva: te la muestro ahora.'
      : ` Ya entra a la comparación, y con eso los Brickies vieron ${nuevos} cosas nuevas: te las muestro ahora.`;
    out.rok = `Aprendí que «${h.texto_original}» es ${nombre(h, h.codigo)}. La próxima vez la reconozco sola.${mas}`;
  }
  return out;
}
