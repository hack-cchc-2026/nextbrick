/* Uni: las partidas que conoce (el catálogo, agrupado por familia, con búsqueda; agregar, corregir y quitar) y enseñarle
   un sinónimo a mano. Funciones puras que devuelven HTML: el estado vive en app.js (S.catalogo y S.ensenar). Todo dato
   pasa por esc(). En modo ejemplo no hay catálogo: nada de esto se ofrece (panel() da '').

   Lo que permite la API (estudio/src/nextbrick_estudio/catalogo.py): las partidas base solo cambian su nombre visible;
   las agregadas cambian nombre y unidad (la unidad, si aún no se usan) y se quitan si no se usan (borra sus sinónimos). */

import { esc, num } from './frases.js';
import { selector } from './selector.js';
import { limpio } from './subir.js';

const MAX_NOMBRE = 120, MAX_FAMILIA = 40, MAX_TEXTO = 200;   // catalogo.MAX_NOMBRE, MAX_ESPECIALIDAD; sinonimos.MAX_TEXTO
const OTRA = '+otra';

/* Las familias son las especialidades del catálogo (slugs): con tilde las conocidas; el resto, como vienen. */
const FAMILIAS = { electricas: 'Eléctricas', sanitarias: 'Sanitarias', general: 'General', 'obra-gruesa': 'Obra gruesa',
  terminaciones: 'Terminaciones', estructura: 'Estructura', climatizacion: 'Climatización' };
export const familia = e => FAMILIAS[e] || (e ? e.charAt(0).toUpperCase() + e.slice(1).replace(/-/g, ' ') : 'Sin familia');

const UNIDADES = { m: 'm', ml: 'ml', m2: 'm²', m3: 'm³', un: 'un', gl: 'gl', kg: 'kg' };
const unidad = u => UNIDADES[u] || u;
/* «se mide en m», «se mide por unidad», «se mide como global»: «un» y «gl» no se leen bien dentro de una frase. */
const medida = u => u === 'un' ? 'por unidad' : u === 'gl' ? 'como global' : `en ${unidad(u)}`;
const UNIDAD_LARGA = { m: 'metro', m2: 'metro cuadrado', m3: 'metro cúbico', un: 'unidad', gl: 'global', kg: 'kilo' };
/* Las unidades que acepta la API, sin «ml» (la API la guarda como «m»). */
const opcionesUnidad = us => us.filter(u => u !== 'ml' || !us.includes('m'))
  .map(u => ({ valor: u, texto: UNIDAD_LARGA[u] ? `${unidad(u)} (${UNIDAD_LARGA[u]})` : unidad(u) }));

const plano = s => String(s ?? '').normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().split(/\s+/).filter(Boolean).join(' ');
const slug = s => plano(s).replace(/[^a-z0-9]+/g, ' ').trim().replace(/ /g, '-');

/* ---------- el panel de Uni: las dos entradas ---------- */

/* vista: la escena a la vista (en la del catálogo no se ofrece ir al catálogo). mock: en modo ejemplo, nada. */
export function panel(vista, mock) {
  if (mock) return '';
  const ver = vista !== 'catalogo' ? ` <button data-accion="catalogo">Ver las partidas que conozco</button>` : '';
  const ensenar = vista !== 'ensenar' ? ` <button data-accion="ensenar">Enseñarle uno</button>` : '';
  return `<div><b>Las partidas que conozco</b>Cada línea de una cotización la llevo a una partida de mi catálogo.${ver}</div>`
    + (ensenar ? `<div><b>¿Un oferente lo escribe de otra forma?</b>Dímelo y la próxima vez lo reconozco solo.${ensenar}</div>` : '');
}

/* ---------- el catálogo ---------- */

/* k: S.catalogo. Las partidas que calzan con la búsqueda (en nombre o código, sin tildes), agrupadas por familia. */
export function grupos(k) {
  const q = plano(k.q);
  const gs = new Map();
  for (const p of k.partidas || []) {
    if (q && !plano(p.nombre).includes(q) && !plano(p.codigo).includes(q)) continue;
    if (!gs.has(p.especialidad)) gs.set(p.especialidad, []);
    gs.get(p.especialidad).push(p);
  }
  return [...gs].sort(([a], [b]) => familia(a).localeCompare(familia(b), 'es')).map(([e, ps]) => ({ e, ps }));
}

const vivas = k => (k.partidas || []).filter(p => !p.quitada);

export function titulo(k) {
  if (k.estado === 'error') return 'No pude abrir mi catálogo.';
  if (k.estado === 'cargando') return 'Déjame abrir mi catálogo.';
  const n = vivas(k).length, f = new Set(vivas(k).map(p => p.especialidad)).size;
  return `Conozco ${num(n)} ${n === 1 ? 'partida' : 'partidas'}${f > 1 ? ` de ${num(f)} familias` : ''}.`;
}

/* Dónde se usa una partida, en palabras (409 al quitarla o al cambiarle la unidad: detail.usos). */
export function usosTxt(u) {
  if (!u) return '';
  const lineas = (u.lineas || []).reduce((s, x) => s + (x.lineas || 0), 0), its = (u.itemizados || []).length, h = u.historico || 0;
  const partes = [lineas ? `${num(lineas)} ${lineas === 1 ? 'línea' : 'líneas'} de cotizaciones` : '',
    its ? `${num(its)} ${its === 1 ? 'itemizado' : 'itemizados'}` : '', h ? `${num(h)} ${h === 1 ? 'precio' : 'precios'} del histórico` : ''].filter(Boolean);
  if (!partes.length) return '';
  const lista = partes.length > 1 ? `${partes.slice(0, -1).join(', ')} y ${partes.at(-1)}` : partes[0];
  return `La uso en ${lista}.`;
}

const nSin = n => n ? `la reconozco escrita de ${num(n)} ${n === 1 ? 'forma' : 'formas'}` : 'aún no conozco otras formas de escribirla';
function pie(p, yo) {
  const quien = p.autor && p.autor !== 'sin nombre' ? (yo && p.autor === yo ? 'tú' : p.autor) : null;
  const origen = p.origen === 'agregada' ? `la agregó ${quien || 'alguien sin nombre'}` : quien ? `nombre corregido por ${quien}` : '';
  return [p.codigo, `se mide ${medida(p.unidad)}`, nSin(p.n_sinonimos), origen].filter(Boolean).join(' · ');
}

/* campo: 'nombre' | 'unidad' | 'familia' | 'otra' | null (lo que respondió la API). pre: el del formulario ('ed' | 'nv'). */
const avisoId = (pre, campo) => `pt-${pre}-${campo || 'envio'}-aviso`;
const aviso = (f, pre, campo) => f.error && f.error.campo === campo
  ? `<p class="aviso" id="${avisoId(pre, campo)}" role="alert">${esc(f.error.texto)}</p>` : '';
const invalido = (f, pre, campo) => f.error?.campo === campo ? ` aria-invalid="true" aria-describedby="${avisoId(pre, campo)}"` : '';

/* Corregir una partida, dentro de su fila. Las base solo cambian el nombre. */
function editar(k, p) {
  const f = k.editar, ocupado = f.estado === 'guardando' ? ' disabled' : '';
  const u = p.origen === 'agregada'
    ? `<div class="campo">${selector({ id: 'ptEdUnidad', etiqueta: 'Se mide en', accion: 'pt-unidad-ed', valor: f.unidad,
        opciones: opcionesUnidad(k.unidades || []), attrs: invalido(f, 'ed', 'unidad') })}${aviso(f, 'ed', 'unidad')}</div>`
    : `<p class="pesos">Es de mi catálogo base: puedo cambiar cómo la nombro, no su código ni su unidad (${esc(unidad(p.unidad))}).</p>`;
  return `<form class="subir pt-form" data-accion="pt-editar" data-codigo="${esc(p.codigo)}" novalidate>
      <div class="campo"><label class="campo-e" for="ptEdNombre">Cómo la nombro</label>
        <input type="text" id="ptEdNombre" data-accion="pt-campo" data-f="editar.nombre" maxlength="${MAX_NOMBRE}" autocomplete="off" spellcheck="false" value="${esc(f.nombre)}"${invalido(f, 'ed', 'nombre')}>${aviso(f, 'ed', 'nombre')}</div>
      ${u}${aviso(f, 'ed', null)}
      <div class="acc"><button class="si" type="submit"${ocupado}>${f.estado === 'guardando' ? 'Guardando…' : 'Guardar'}</button><button type="button" class="saltar" data-accion="pt-cancelar"${ocupado}>Cancelar</button></div></form>`;
}

/* Quitar, en dos pasos y en su fila. Solo las agregadas (las base no se quitan). */
function quitar(k, p) {
  const q = k.quitar, ocupado = q.estado === 'quitando' ? ' disabled' : '';
  const sin = p.n_sinonimos ? ` También olvido ${p.n_sinonimos === 1 ? 'la forma de escribirla que aprendí' : `las ${num(p.n_sinonimos)} formas de escribirla que aprendí`}.` : '';
  return `<div class="confirma" role="group" aria-labelledby="ptQuitarT"><p id="ptQuitarT">¿La quito? Dejo de llevar líneas a «${esc(p.nombre)}».${esc(sin)}</p>
      ${q.error ? `<p class="aviso" role="alert">${esc(q.error)}</p>` : ''}
      <div class="acc"><button class="si" data-accion="pt-quitar-si" data-codigo="${esc(p.codigo)}"${ocupado}>${q.estado === 'quitando' ? 'Quitando…' : 'Sí, quitarla'}</button><button data-accion="pt-quitar-no" data-codigo="${esc(p.codigo)}"${ocupado}>No, dejarla</button></div></div>`;
}

function fila(k, p, yo) {
  if (p.quitada) return `<li class="pt-ida" data-codigo="${esc(p.codigo)}"><p role="status" tabindex="-1">Quité «${esc(p.nombre)}». Ya no llevo líneas a ella.</p></li>`;
  const abierta = k.editar?.codigo === p.codigo, preguntando = k.quitar?.codigo === p.codigo;
  const ocupado = k.editar || k.quitar || k.nueva?.estado === 'guardando';
  const acc = abierta || preguntando ? '' : `<span class="pt-acc"><button type="button" data-accion="pt-corregir" data-codigo="${esc(p.codigo)}"${ocupado ? ' disabled' : ''}>Corregir</button>${p.origen === 'agregada'
    ? ` <button type="button" data-accion="pt-quitar" data-codigo="${esc(p.codigo)}"${ocupado ? ' disabled' : ''}>Quitar</button>` : ''}</span>`;
  const dijo = k.aviso?.codigo === p.codigo ? `<small class="pt-dijo" role="status" tabindex="-1">${esc(k.aviso.texto)}</small>` : '';
  return `<li data-codigo="${esc(p.codigo)}"><b>${esc(p.nombre)}</b>${acc}<small>${esc(pie(p, k.yo))}</small>${dijo}
    ${abierta ? editar(k, p) : preguntando ? quitar(k, p) : ''}</li>`;
}

/* La lista (se vuelve a pintar sola, sin tocar la búsqueda). */
export function lista(k, yo = '') {
  if (k.estado === 'error') return `<p class="aviso" role="alert">${esc(k.fallo?.message || 'Error desconocido.')}</p>
    <div class="acc"><button class="si" data-accion="pt-reintentar">Reintentar</button></div>`;
  if (k.estado === 'cargando') return '<p class="hace">Buscando en mi catálogo…</p>';
  const gs = grupos(k), kk = { ...k, yo };
  if (!gs.length) return `<p>No conozco ninguna partida que diga «${esc(limpio(k.q))}». Si falta, agrégala abajo.</p>`;
  return gs.map(g => `<h2>${esc(familia(g.e))}</h2><ul class="chq pt">${g.ps.map(p => fila(kk, p, yo)).join('')}</ul>`).join('');
}

/* Agregar una partida: un botón al final, que abre el formulario en el mismo lugar. */
export function nueva(k) {
  if (k.estado !== 'listo') return '';
  const f = k.nueva;
  if (!f) return `<div class="acc"><button data-accion="pt-agregar"${k.editar || k.quitar ? ' disabled' : ''}>＋ Agregar una partida</button></div>`;
  const ocupado = f.estado === 'guardando' ? ' disabled' : '';
  const familias = [...new Set([...(k.especialidades || []), ...(k.partidas || []).map(p => p.especialidad)])].filter(Boolean)
    .sort((a, b) => familia(a).localeCompare(familia(b), 'es'));
  return `<h2>Una partida nueva</h2>
    <form id="ptNueva" class="subir" data-accion="pt-nueva" novalidate>
      <div class="campo"><label class="campo-e" for="ptNvNombre">Cómo se llama</label>
        <input type="text" id="ptNvNombre" data-accion="pt-campo" data-f="nueva.nombre" maxlength="${MAX_NOMBRE}" autocomplete="off" spellcheck="false" value="${esc(f.nombre)}"${invalido(f, 'nv', 'nombre')}>${aviso(f, 'nv', 'nombre')}</div>
      <div class="campo">${selector({ id: 'ptNvUnidad', etiqueta: 'Se mide en', accion: 'pt-unidad-nv', valor: f.unidad,
        opciones: [{ valor: '', texto: 'Elige la unidad' }, ...opcionesUnidad(k.unidades || [])], attrs: invalido(f, 'nv', 'unidad') })}${aviso(f, 'nv', 'unidad')}</div>
      <div class="campo">${selector({ id: 'ptNvFamilia', etiqueta: 'Familia', accion: 'pt-familia-nv', valor: f.familia,
        opciones: [{ valor: '', texto: 'Elige la familia' }, ...familias.map(e => ({ valor: e, texto: familia(e) })), { valor: OTRA, texto: 'Otra familia…' }],
        attrs: invalido(f, 'nv', 'familia') })}${aviso(f, 'nv', 'familia')}</div>
      ${f.familia === OTRA ? `<div class="campo"><label class="campo-e" for="ptNvOtra">Nombre de la familia</label>
        <input type="text" id="ptNvOtra" data-accion="pt-campo" data-f="nueva.otra" maxlength="${MAX_FAMILIA}" autocomplete="off" spellcheck="false" value="${esc(f.otra)}"${invalido(f, 'nv', 'otra')}>${aviso(f, 'nv', 'otra')}</div>` : ''}
      <p class="pesos">El código se lo pongo yo, con la familia y el nombre.</p>
      ${aviso(f, 'nv', null)}
      <div class="acc"><button class="si" type="submit"${ocupado}>${f.estado === 'guardando' ? 'Agregando…' : 'Agregarla'}</button><button type="button" class="saltar" data-accion="pt-agregar-no"${ocupado}>Volver sin agregar</button></div></form>`;
}

/* La escena entera. La búsqueda queda fuera de #ptLista: escribir no la vuelve a pintar. */
export function escena(k, yo = '') {
  const lista0 = k.estado === 'listo';
  return `<div class="dice"><div class="cod">Las partidas que conozco</div>
    <h1 id="ptT">${esc(titulo(k))}</h1>
    <p>Cada línea de una cotización la llevo a una de estas partidas para compararla con las demás. Si falta una, agrégala; si un nombre no te dice nada, corrígelo.</p>
    ${lista0 && k.persistencia === 'memoria' ? '<p class="pesos">Por ahora los cambios me duran hasta que me reinicien: después vuelvo a mi catálogo base.</p>' : ''}
    ${lista0 ? `<div class="campo pt-busca"><label class="campo-e" for="ptBuscar">Buscar una partida</label>
      <input type="text" id="ptBuscar" data-accion="pt-campo" data-f="q" autocomplete="off" spellcheck="false" enterkeyhint="search" value="${esc(k.q)}" aria-controls="ptLista"></div>` : ''}
    <div id="ptLista">${lista(k, yo)}</div>
    <div id="ptNuevaP">${nueva(k)}</div>
    <p class="pesos">Uso los cambios al leer las cotizaciones e itemizados que subas desde ahora. Las licitaciones de demostración se leen con mi catálogo base.</p>
    <div class="acc"><button class="si" data-accion="salir-catalogo">Volver →</button></div></div>`;
}

/* El primer problema antes de guardar ({campo, texto}), o null. f: k.editar; p: la partida. */
export function validarEdicion(f, p) {
  const n = limpio(f.nombre);
  if (!n) return { campo: 'nombre', texto: 'Escribe cómo la nombro.' };
  if (n.length > MAX_NOMBRE) return { campo: 'nombre', texto: `El nombre puede tener hasta ${MAX_NOMBRE} caracteres.` };
  if (p.origen === 'agregada' && !f.unidad) return { campo: 'unidad', texto: 'Elige en qué se mide.' };
  return null;
}

/* El cuerpo del PATCH: solo lo que cambió ({} si nada). */
export function cambios(f, p) {
  const c = {};
  if (limpio(f.nombre) !== p.nombre) c.nombre = limpio(f.nombre);
  if (p.origen === 'agregada' && f.unidad !== p.unidad) c.unidad = f.unidad;
  return c;
}

export function corregidaTxt(c, p) {
  const t = [c.nombre ? `ahora la llamo «${p.nombre}»` : '', c.unidad ? `la mido ${medida(p.unidad)}` : ''].filter(Boolean).join(' y ');
  return `Listo, ${t}.`;
}

export function validarNueva(f) {
  const n = limpio(f.nombre);
  if (!n) return { campo: 'nombre', texto: 'Escribe cómo se llama la partida.' };
  if (n.length > MAX_NOMBRE) return { campo: 'nombre', texto: `El nombre puede tener hasta ${MAX_NOMBRE} caracteres.` };
  if (!f.unidad) return { campo: 'unidad', texto: 'Elige en qué se mide.' };
  if (!f.familia) return { campo: 'familia', texto: 'Elige la familia de la partida.' };
  if (f.familia === OTRA) {
    const s = slug(f.otra);
    if (s.replace(/[^a-z]/g, '').length < 2) return { campo: 'otra', texto: 'Escribe el nombre de la familia.' };
    if (s.length > MAX_FAMILIA) return { campo: 'otra', texto: `La familia puede tener hasta ${MAX_FAMILIA} caracteres.` };
  }
  return null;
}

/* El cuerpo de POST /catalogo (sin código: lo genera la API). */
export const cuerpoNueva = f => ({ nombre: limpio(f.nombre), unidad: f.unidad, especialidad: f.familia === OTRA ? limpio(f.otra) : f.familia });

export const agregadaTxt = p => `La agregué en ${familia(p.especialidad)} con el código ${p.codigo}. Se mide ${medida(p.unidad)}.`;

/* El id del control de cada campo, para devolverle el foco. */
export const CONTROL = { editar: { nombre: 'ptEdNombre', unidad: 'ptEdUnidad' },
  nueva: { nombre: 'ptNvNombre', unidad: 'ptNvUnidad', familia: 'ptNvFamilia', otra: 'ptNvOtra' } };

/* ---------- enseñarle un sinónimo ---------- */

/* El selector de partidas: por familia y en el orden del catálogo, con su unidad. */
const opcionesPartida = ps => [...ps].filter(p => !p.quitada)
  .sort((a, b) => familia(a.especialidad).localeCompare(familia(b.especialidad), 'es'))
  .map(p => ({ valor: p.codigo, texto: `${p.nombre} (${unidad(p.unidad)}) · ${familia(p.especialidad)}` }));

export function validarSinonimo(s) {
  const t = limpio(s.texto);
  if (!t) return { campo: 'texto', texto: 'Escribe cómo lo escribe el oferente.' };
  if (t.length > MAX_TEXTO) return { campo: 'texto', texto: `Puede tener hasta ${MAX_TEXTO} caracteres.` };
  if (!s.codigo) return { campo: 'partida', texto: 'Elige a qué partida corresponde.' };
  return null;
}

export const CONTROL_SIN = { texto: 'snTexto', partida: 'snPartida' };

const avisoSn = (s, campo) => s.error && s.error.campo === campo
  ? `<p class="aviso" id="sn-${campo || 'envio'}-aviso" role="alert">${esc(s.error.texto)}</p>` : '';
const invalidoSn = (s, campo) => s.error?.campo === campo ? ` aria-invalid="true" aria-describedby="sn-${campo}-aviso"` : '';

/* Lo de adentro del formulario: «Cuando un oferente escriba ___, es ___». */
export function camposSinonimo(s) {
  const ocupado = s.estado === 'enviando' ? ' disabled' : '';
  return `<div class="campo"><label class="campo-e" for="snTexto">Cuando un oferente escriba</label>
      <input type="text" id="snTexto" data-accion="sn-campo" maxlength="${MAX_TEXTO}" autocomplete="off" spellcheck="false" placeholder="p. ej. tubo sanitario 110" value="${esc(s.texto)}"${invalidoSn(s, 'texto')}${ocupado}>${avisoSn(s, 'texto')}</div>
    <div class="campo">${selector({ id: 'snPartida', etiqueta: 'es', accion: 'sn-partida', valor: s.codigo,
      opciones: [{ valor: '', texto: 'Elige la partida' }, ...opcionesPartida(s.partidas || [])], attrs: invalidoSn(s, 'partida') + ocupado })}${avisoSn(s, 'partida')}</div>
    ${avisoSn(s, null)}
    <div class="acc"><button class="si" type="submit"${ocupado}>${s.estado === 'enviando' ? 'Anotándolo…' : 'Enseñárselo'}</button><button class="saltar" type="button" data-accion="salir-ensenar"${ocupado}>Volver sin enseñar</button></div>`;
}

/* «Cañería PVC 110 mm» → «cañería PVC 110 mm» dentro de una frase (respeta siglas). */
const minus = t => t && !/^.[A-ZÁÉÍÓÚÑ]/.test(t) ? t.charAt(0).toLowerCase() + t.slice(1) : t || '';
const nombreDe = (s, codigo) => s.partidas?.find(p => p.codigo === codigo)?.nombre || codigo;

/* s: S.ensenar. cargando | error | elige y enviando (el formulario) | listo (lo aprendido). */
export function escenaSinonimo(s) {
  const cod = '<div class="cod">Enseñarle un sinónimo</div>';
  if (s.estado === 'cargando') return `<div class="dice" aria-busy="true">${cod}<h1>Déjame abrir mi catálogo.</h1><p class="hace">Buscando las partidas…</p></div>`;
  if (s.estado === 'error') return `<div class="dice">${cod}<h1>No pude abrir mi catálogo.</h1>
    <p class="aviso" role="alert">${esc(s.fallo?.message || 'Error desconocido.')}</p>
    <div class="acc"><button class="si" data-accion="sn-reintentar">Reintentar</button><button class="saltar" data-accion="salir-ensenar">Volver</button></div></div>`;
  if (s.estado === 'listo') {
    const r = s.r, antes = s.antes && s.antes !== r.codigo ? ` Antes lo llevaba a «${nombreDe(s, s.antes)}».` : s.antes ? ' Ya lo reconocía así: quedó anotado a tu nombre.' : '';
    return `<div class="dice">${cod}
      <h1>Listo. Cuando un oferente escriba «${esc(r.texto_original || r.texto_normalizado)}», lo leo como ${esc(minus(r.partida_nombre) || r.codigo)}.</h1>
      <p>${esc(`Lo uso en las cotizaciones que subas desde ahora.${antes}`)}</p>
      <p class="pesos">Queda en «Lo que aprendí», en mi panel, y desde ahí lo puedes olvidar.</p>
      <div class="acc"><button class="si" data-accion="sn-otro">Enseñarle otro</button><button class="saltar" data-accion="salir-ensenar">Volver a donde estaba</button></div></div>`;
  }
  return `<div class="dice">${cod}
    <h1>Dime cómo lo escribe un oferente y a qué partida corresponde.</h1>
    <p>Desde ese momento lo reconozco solo, sin preguntarte.</p>
    <form id="snForm" class="subir" data-accion="sn-ensenar" novalidate>${camposSinonimo(s)}</form></div>`;
}
