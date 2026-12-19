/* Estado y escenas: carga → un hallazgo por pantalla → recomendación de Dell → Cady pone la vivienda en el lote.
   Abajo, el muelle. */

import * as api from './api.js';
import { CUADRILLA, NEUTRO, integrante, integranteDe, svg } from './personajes.js';
import { esc, clp, ordinal, lista, frasesDe, PRESETS, presetTxt, pesosTxt, recomendacion, resumen, memoriaTxt, origenDe } from './frases.js';
import { evidencia, referenciaPublica, deDonde, aprendido } from './evidencia.js';
import * as cad from './cad.js';
import * as sub from './subir.js';
import * as resp from './respuesta.js';
import * as hi from './historico.js';
import * as cre from './crear.js';
import * as reg from './registro.js';
import * as cie from './cierre.js';
import * as ban from './bandeja.js';
import * as nov from './novedades.js';
import * as ver from './versiones.js';
import * as ron from './rondas.js';
import * as inv from './invitados.js';
import * as cond from './condiciones.js';
import * as eleg from './elegir.js';
import * as integral from './integral.js';
import * as cat from './catalogo.js';
import * as pre from './presupuesto.js';
import * as rsp from './respaldo.js';
import { selector, conectar as conectarSelectores } from './selector.js';
import * as monos from './monos3d.js';
import { loQueHice, preguntaDe, recomendacionDe, revisadoTxt } from './bitacora-frases.js';
import * as res from './salida.js';
import * as bit from './bitacora.js';

const ID = new URLSearchParams(location.search).get('licitacion') || 'mirador-sanitarias';
const AVANCE_MS = 1500, AVANCE_APRENDI_MS = 2600;
/* Entrada: el backend procesa síncrono, así que los personajes llegan uno tras otro (~2,5 s en total). */
const LLEGA_MS = 420, TRABAJA_MS = 700, CIERRE_MS = 250;
/* Cady (pasos 07–10) no viene en la licitación: no entra a la carga y se pide solo al abrir su escena. Parte de lo que dice
   /api/cad/inicio de la licitación (VIT, lotes de su región y lote inicial). Si no responde, o en modo ejemplo, de lo fijo:
   la VIT de los ejemplos del motor (cad/ejemplos; /api/cad/vit solo le pone nombre) y todos los lotes. */
const VIT = 'baumax-pequeno-condominio-3p', LOTE_INICIAL = 'el-quisco-01';
const cady0 = () => ({ lote: null, regimen: 'general', vista: 'planta', vit: null, lotes: null, r: null,
  vitId: VIT, ini: null, inicio: null, lic: null, vits: null, elegida: null, recolocar: false, fuera: null });
/* Sumar una cotización: Uni la recibe. Mientras la API la lee y corre el agente (hasta ~50 s), rota lo que hace la cuadrilla. */
const FRASE_MS = 3500;
/* Respaldo: si una decisión o la adjudicación no continúan en TOPE_MS (o la llegada en TOPE_LLEGADA_MS), aparece una salida
   al final de la escena. Las novedades, que son un extra, esperan a lo más NOVEDADES_MS después de la llegada. */
const TOPE_MS = 12000, TOPE_LLEGADA_MS = 15000, NOVEDADES_MS = 4000;

const $ = id => document.getElementById(id);
const E = $('escena');

const S = {
  ronda: 0,          // sube con cada llegada: descarta respuestas de una llegada anterior
  pantalla: 0,       // sube con cada cambio de escena: descarta respuestas de una escena anterior
  lic: null, hallazgos: [], listo: false, vista: 'carga',
  preset: 'equilibrado', adj: null,
  estados: {},       // integrante → espera | trabaja | listo
  consulta: null,    // {hid, estado: cargando | listo | marcando | error, datos, error, aviso}: el borrador abierto;
                     //   o {hid, estado: responde | registrando, texto, cantidad, precio, error}: «Llegó la respuesta»;
                     //   o {hid, estado: respondida, r, antes, sigue}: lo que cambió (antes: el hallazgo como estaba)
  consultas: {},     // GET …/consultas por hallazgo: en qué va la consulta (borrador | enviada | respondida)
  cady: cady0(),     // lote y régimen elegidos, vista del plano, y r: el /verificar del lote a la vista; ini: el pedido a
                     //   /inicio {preset, vit, p, caido}, inicio: su respuesta (null: lo fijo) y lic: {licitacion, preset} o null;
                     //   vits: GET /vit, elegida: la vivienda que eligió la persona (null: la que propone /inicio),
                     //   recolocar: tras cambiar de vivienda, ir al mejor lote si el actual no le sirve; fuera: dónde sí cabe
                     //   en otra región si en la de la licitación no ({fila, url}) o null
  corrida: null,     // última corrida del agente (GET /agente); null si no hay: todo queda con lo fijo
  subir: null,       // la cotización que se está sumando: {volver, oferente, archivo, estado: elige | enviando | listo,
                     //   error: {campo, texto}, frase, reloj, y al terminar r, pend, primero}; null fuera de esa escena
  licitaciones: null, // GET /licitaciones: con más de una, la cabecera deja elegir
  autocad: { hay: null, sondeando: false, info: null, pedido: null, permiso: null, conectando: false, aviso: null },  // el puente local de AutoCAD (hay: null si no se
                     //   preguntó; info: su último /autocad/estado) y el pedido que se sigue: {vit, lote, regimen,
                     //   estado: enviando | esperando | pasos | abierto | sin_abrir | dibujado | tarde | error, …} (ver cad.autocadTxt)
  crear: null,       // la licitación que se está creando: {volver, nombre, obra, region, itemizado, estado: elige | enviando,
                     //   error: {campo, texto}}; null fuera de esa escena. volver null: se dejó la llegada a medias
  borrar: null,      // borrar la licitación (solo las creadas): null | {estado: confirma | borrando, error}
  registro: null,    // quién decidió qué (Archi): {volver, eventos: GET …/auditoria, error, todo, foco}; null fuera de esa escena
  enDell: null,      // lo que se abrió desde Dell, para volver adonde se estaba: {a: la escena, y: la altura, foco: su data-accion}
  sinonimos: null,   // lo que aprendió Uni: {estado: cargando | listo | error, lista, olvidar: id en segundo paso, aviso, error}
  cierre: null,      // el cierre del contrato (Archi): {volver, estado: cargando | elige | enviando | listo | error, monto, fecha,
                     //   atraso, aumentos: [{descripcion, monto, motivo, partida}], nota, adjudicado, partidas, error: {campo, texto},
                     //   r: la respuesta de …/cierre, guardado: venía de antes, fallo}; null fuera de esa escena
  historico: null,   // el histórico que se está cargando (Billi o Archi): {tipo, volver, archivo, modo, estado: elige |
                     //   enviando | listo | borrado, error, borrar: null | confirma | borrando, borrarError, y al terminar
                     //   r o rb, cambios, primero}; null fuera de esa escena
  memoria: null,     // GET /historico: qué hay hoy en la memoria de la empresa (demo y cargado); null si no llegó
  bandeja: null,     // lo que llegó por correo (Uni): {volver, correos: GET /ingesta/bandeja, error, asignar: null | {id, licitacion,
                     //   oferente, estado: elige | enviando, error: {campo, texto}}, asignado: lo que pasó al asignar}; null fuera de esa escena
  porAsignar: 0,     // cuántos correos esperan que la persona los asigne: el aviso en la escena vacía de Uni
  novedades: null,   // lo que pasó desde la última visita: {lista, hasta, destino, quien}; null fuera de esa escena
  elegir: null,      // «Es otra» en una línea dudosa: {hid, estado: cargando | elige | enviando | error, partidas, valor,
                     //   filtro, error, campo}; null si no está abierta (elegir.js)
  elegidos: {},      // hallazgo → {codigo, partida_nombre, nuevos}: lo que Uni había sugerido antes de que la persona eligiera otra
  version: null,     // qué cambió en la cotización de un oferente (Compi o Billi): {volver, oferente, corto, de, a, vigente, diff,
                     //   quien, estado: listo | error | confirma | volviendo | vuelto, error, fallo}; null fuera de esa escena
  versiones: null,   // GET …/versiones de cada oferente que mostró Dell ({oferente: respuesta}): pone «v2 · ver qué cambió»
  rondas: null,      // GET …/rondas ({lista}: null en modo ejemplo o si falló) y el ranking que mostró Dell con su criterio
  mejor: null,       // la ronda de mejor oferta (Dell): {volver, estado: elige | abriendo | abierta | cerrando | cerrada | error,
                     //   preset, candidatos, quitados, fecha, hoy, error: {campo, texto}, ronda, recien, fallo}; null fuera de esa escena
  norm: null,        // corregir la moneda o el IVA (hallazgo iva_o_moneda): {hid, estado: elige | enviando | listo, moneda, iva,
                     //   error, cot, netoAntes, antes, cerrado, sigue}; se suelta al dejar la escena
  invitados: null,   // a quién se le pidió cotización (Uni): {volver, estado: cargando | listo | error, r: GET …/invitados,
                     //   error, ocupado: lo que se está guardando, aviso: {donde, texto}, hecho, borrador: el recordatorio
                     //   {iid, estado, datos, error}, quitar: id en segundo paso, invitar: {nombre, contacto, error},
                     //   plazo: {fecha, error}}
  bitacora: null,    // «Lo que hice solo» (Dell): {volver, sigue, corrida: id elegido (null: la última), estado: cargando | listo |
                     //   error, datos: api.bitacora(), error, pide}; null hasta que se abre
  condiciones: null, // lo que pide cada uno además del precio (Compi): {volver, estado: cargando | listo | error, r: GET
                     //   …/condiciones, error}; null fuera de esa escena
  catalogo: null,    // las partidas que conoce Uni: {volver, estado: cargando | listo | error, partidas, especialidades, unidades,
                     //   persistencia, q: la búsqueda, editar: {codigo, nombre, unidad, estado: elige | guardando, error},
                     //   quitar: {codigo, estado: confirma | quitando, error}, nueva: {nombre, unidad, familia, otra, estado,
                     //   error}, aviso: {codigo, texto}, fallo}; null fuera de esa escena
  ensenar: null,     // enseñarle un sinónimo a Uni: {volver, estado: cargando | elige | enviando | listo | error, partidas,
                     //   dicc: texto normalizado → código (lo que ya reconocía), texto, codigo, error, r, antes}
  presupuesto: null, // GET …/presupuesto: el presupuesto del estudio contra las ofertas (Billi y Dell); null si no llegó
  ppto: null,        // el presupuesto que se está cargando (Billi): {volver, archivo, estado: elige | confirma | enviando |
                     //   listo | quitado, error, reemplazo, quitar: null | confirma | quitando, quitarError, r}; null fuera de esa escena
  respaldo: null,    // la copia que se está recuperando (Archi): {volver, archivo, datos, info, estado: elige | confirma |
                     //   enviando | listo, error, r}; null fuera de esa escena
  temp: null, timers: []
};

/* ---------- utilidades ---------- */

/* Lo decorativo (personajes 3D, reacciones, animaciones, novedades, contadores) nunca detiene el flujo: si falla, se
   avisa en consola con qué fue y se sigue sin eso. Devuelve lo que devuelve fn o, si falla, respaldo. */
function sinDetener(que, fn, respaldo) {
  try { return fn(); } catch (e) { console.warn(`${que} falló; sigo sin eso.`, e); return respaldo; }
}

const subiendo = () => S.subir?.estado === 'enviando' || S.crear?.estado === 'enviando'   // una cotización o un itemizado
  || S.historico?.estado === 'enviando' || S.historico?.borrar === 'borrando'   // o un histórico
  || S.cierre?.estado === 'enviando'   // o un cierre
  || S.ppto?.estado === 'enviando' || S.ppto?.quitar === 'quitando' || S.respaldo?.estado === 'enviando'   // o el presupuesto o una copia
  || S.version?.estado === 'volviendo' || ['abriendo', 'cerrando'].includes(S.mejor?.estado) || S.norm?.estado === 'enviando'   // o una versión, una ronda o la moneda/IVA
  || S.bandeja?.asignar?.estado === 'enviando';   // o un correo que se asignó
const pendientes = cid => S.hallazgos.filter(h => h.estado === 'pendiente' && (!cid || integranteDe(h)?.id === cid));
const porId = id => S.hallazgos.find(h => h.id === id);
const orden = id => S.hallazgos.findIndex(h => h.id === id);

/* Tras «Ver la primera» de una subida, primero van los hallazgos nuevos que queden (S.nuevos); después, el orden general. */
function siguiente(id) {
  const p = pendientes().filter(h => h.id !== id), k = orden(id);
  const nuevo = (S.nuevos || []).find(n => p.some(h => h.id === n));
  if (nuevo) return nuevo;
  return (p.find(h => orden(h.id) > k) ?? p[0])?.id ?? (S.lic && !S.lic.n_cotizaciones ? 'primera' : 'dell');   // sin cotizaciones: sumar la primera
}

function fondo(c) {
  const { color, fondo: bg } = c || NEUTRO;
  document.body.style.setProperty('--c', color);
  document.body.style.setProperty('--bg', bg);
}

function enfocarTitulo() {
  const h = E.querySelector('h1');
  if (h) { h.tabIndex = -1; h.focus({ preventScroll: true }); }
}

/* Repintar sin que salte lo que se está mirando: se llama antes de pintar y devuelve qué hacer después. El control (sel, o el
   enfocado por su id) vuelve a quedar a la misma altura de la pantalla y con el foco. */
function anclar(sel = null) {
  const f = document.activeElement;
  const q = sel || (f && f !== E && E.contains(f) && f.id ? `[id="${f.id}"]` : null);
  const y = q ? E.querySelector(q)?.getBoundingClientRect().top : null;
  return () => {
    const n = y == null ? null : E.querySelector(q);
    if (!n) return;
    E.scrollTop += n.getBoundingClientRect().top - y;
    n.focus({ preventScroll: true });
  };
}

function urlMock() {
  const u = new URL(location.href);
  u.searchParams.set('mock', '1');
  return u.href;
}

/* Lugar de un personaje: lleva el SVG; si hay 3D, vivir() lo cambia por el personaje en vivo. */
const monoHTML = (id, lugar, attrs = '') =>
  `<div class="mono" data-mono="${esc(id)}" data-lugar="${lugar}" ${attrs}>${svg(id)}</div>`;

/* El muelle usa retratos fijos del 3D (o el SVG si no hay). */
function retratoHTML(id) {
  const src = sinDetener('El retrato 3D del muelle', () => monos.retrato(id), null);
  return src ? `<img src="${esc(src)}" alt="" aria-hidden="true" width="46" height="46">` : svg(id);
}

/* Monta o reutiliza los personajes 3D de la escena actual y suelta los que ya no están. */
const vivos = new Map();   // 'lugar:id' → personaje 3D
function vivir() { sinDetener('Los personajes 3D', montarVivos); }
function montarVivos() {
  const usados = new Set();
  if (monos.listo()) {
    E.querySelectorAll('[data-mono]').forEach(el => {
      const clave = `${el.dataset.lugar}:${el.dataset.mono}`;
      usados.add(clave);
      let m = vivos.get(clave);
      if (m) m.mover(el);
      else {
        try { m = monos.montar(el, el.dataset.mono, { trota: el.dataset.lugar !== 'lado' }); } catch (e) { console.warn(e); m = null; }
        if (m) vivos.set(clave, m);
      }
      if (m && el.dataset.lugar === 'carga') m.estado(S.estados[el.dataset.mono] || 'espera');
      else if (m && el.dataset.e) m.estado(el.dataset.e);
    });
  }
  for (const [clave, m] of vivos) if (!usados.has(clave)) { m.destruir(); vivos.delete(clave); }
}

/* lugar 'lado' (quieto) o 'subir' (Uni trota mientras lee: e = espera | trabaja | listo). */
function ladoHTML(c, lugar = 'lado', e = '') {
  return `<div class="lado">${monoHTML(c.id, lugar, e ? `data-e="${esc(e)}"` : '')}<div class="nom">${esc(c.nombre)}</div><div class="rol">${esc(c.rol)}</div>
    <button data-accion="como" aria-expanded="false" aria-controls="como">¿De dónde saca esto ${esc(c.nombre)}?</button>
    <div class="como" id="como" hidden><div><b>Qué mira</b>${esc(c.mira)}</div><div><b>De dónde saca la información</b>${esc(c.fuente)}</div>${memoriaHTML(c)}${fuentesExtra(c)}<div><b>Cuándo te avisa</b>${esc(c.avisa)}</div>${hiceHTML(c)}${comoExtra(c)}</div></div>`;
}

/* En el panel, Uni muestra lo que aprendió (se pide al abrirlo) y Archi lleva al registro de quién
   decidió qué y guarda o recupera una copia de la licitación. */
function comoExtra(c) {
  if (c.id === 'uni') return `<div id="aprendi">${reg.aprendidos(S.sinonimos, S.hallazgos, api.autor())}</div>`   // lo que sabe y,
    + (S.listo ? cat.panel(S.vista, api.MOCK) + inv.panel(S.lic, S.vista === 'invitados') : '')   // después, lo que recibe
    + (S.listo && S.vista !== 'bandeja' ? ban.entrada() : '');
  if (c.id === 'cady') return cad.deLaLicitacion(S.cady);
  if (c.id === 'dell') return S.listo && S.vista !== 'bitacora' ? bit.panel() : '';
  if (c.id === 'compi') return S.listo && S.lic?.n_cotizaciones ? cond.panel(S.vista === 'condiciones') : '';
  if (c.id === 'archi') return `<div><b>Lo que quedó registrado</b>Anoto quién decidió qué y cuándo. <button data-accion="registro">Ver quién decidió qué</button></div>`
    + (S.adj ? `<div><b>Cuando termine la obra</b>Anoto cómo terminó con ${esc(quienCierra().corto)}: lo que se pagó, los aumentos y los atrasos. <button data-accion="cierre">Cerrar el contrato</button></div>` : '')
    + rsp.panel(api.respaldo(ID), ID, entraPpto());
  return '';
}

/* Junto a «Tu memoria hoy», lo demás de donde saca la información: Billi, el presupuesto contra el que compara. */
const fuentesExtra = c => c.id === 'billi' ? pre.panel(S.presupuesto, entraPpto()) : '';

/* Lo que este integrante hizo en la última corrida del agente, dentro del mismo panel. */
function hiceHTML(c) {
  const lineas = sinDetener('Lo que hizo en la corrida del agente', () => loQueHice(S.corrida, c.id), []);
  if (!lineas.length) return '';
  return `<div><b>En esta licitación hice</b>${lineas.map(l => esc(l)).join('<br>')}<small>${esc(sinDetener('Cuándo revisó el agente', () => revisadoTxt(S.corrida), ''))}</small></div>`;
}

/* ---------- barra superior y muelle ---------- */

function barra() {
  const obra = S.lic ? [S.lic.nombre, S.lic.obra].filter(Boolean) : [];
  if (api.MOCK) obra.push('datos de ejemplo');
  if (!eligeLicitacion()) $('obra').textContent = obra.join(' · ');
  const t = pendientes().length;
  $('prog').textContent = !S.listo ? 'Los Brickies están trabajando'
    : S.adj ? `Adjudicada a ${S.adj}`
    : S.lic && !S.lic.n_cotizaciones && !t ? 'Sin cotizaciones todavía'
    : t ? `${t} ${t === 1 ? 'decisión te espera' : 'decisiones te esperan'}`
    : 'Todo revisado';
  /* Sumar una cotización: después de la llegada y antes de adjudicar. Mientras se lee, nada se repite ni se suma. */
  $('sumar').hidden = !S.listo || !!S.adj || !inv.recibe(S.lic);   // ni con la recepción cerrada
  $('sumar').disabled = $('rep').disabled = subiendo();
  $('rep').hidden = creada();   // en una creada, reiniciar borraría las cotizaciones que subió la persona
  /* Quién decide: después de la llegada; lleva al registro, donde se escribe el nombre. */
  $('quien').textContent = api.autor() ? `Decides como ${api.autor()}` : '¿Quién decide?';
  $('quien').hidden = !S.listo;
  $('quien').disabled = subiendo();
}

/* Con más de una licitación (y la de la URL entre ellas), el nombre de la cabecera es un selector. Con la API lo es aunque
   haya una sola: al final trae «＋ Crear una licitación» (CREAR no es un id). En modo ejemplo no se crea nada. */
const CREAR = '+crear', COPIAR = '+copiar';
const eligeLicitacion = () => S.licitaciones?.some(l => l.id === ID) && (S.licitaciones.length > 1 || !api.MOCK);
const licitacionesHTML = ls => selector({ id: 'licSel', etiqueta: 'Licitación', oculta: true, accion: 'licitacion', valor: ID,
  opciones: [...ls.map(l => ({ valor: l.id, texto: [l.nombre, l.obra].filter(Boolean).join(' · ') })),
    ...(api.MOCK ? [] : [{ valor: COPIAR, texto: '＋ Copiar esta licitación' }, { valor: CREAR, texto: '＋ Crear una licitación' }])] });
/* Las creadas desde la web (demo: false) se pueden borrar; las demo, no. */
const creada = () => S.licitaciones?.find(l => l.id === ID)?.demo === false;

function actual() {
  if (S.vista === 'subir' || S.vista === 'crear' || S.vista === 'primera' || S.vista === 'invitados' || S.vista === 'bandeja') return 'uni';
  if (S.vista === 'registro' || S.vista === 'cierre') return 'archi';
  if (S.vista === 'condiciones') return 'compi';
  if (S.vista === 'catalogo' || S.vista === 'ensenar') return 'uni';
  if (S.vista === 'presupuesto') return 'billi';
  if (S.vista === 'respaldo') return 'archi';
  if (S.vista === 'historico') return hi.QUIEN[S.historico?.tipo] || null;
  if (S.vista === 'dell' || S.vista === 'cady') return S.vista;
  if (S.vista === 'novedades') return S.novedades?.quien || 'uni';
  if (S.vista === 'bitacora') return 'dell';
  if (S.vista === 'version') return S.version?.quien || null;
  if (S.vista === 'ronda') return 'dell';
  if (typeof S.vista === 'string' && S.vista.startsWith('vacio:')) return S.vista.slice(6);
  const h = porId(S.vista) || (S.consulta?.hid === S.vista ? S.consulta.antes : null)   // o el que se cerró con la respuesta
    || (S.norm?.hid === S.vista ? S.norm.antes : null);   // o con la moneda/IVA corregida
  return h ? integranteDe(h)?.id : null;
}

/* Los contadores del muelle y la cabecera: si fallan, la escena sigue (con aviso en consola). */
function muelle() { sinDetener('El muelle y la cabecera', pintarMuelle); }
function pintarMuelle() {
  const act = actual();
  $('muelle').innerHTML = CUADRILLA.map(c => {
    const n = S.listo ? pendientes(c.id).length : 0;
    const etiqueta = n ? `${c.nombre}, ${n} ${n === 1 ? 'pendiente' : 'pendientes'}` : c.nombre;
    return `<button class="m${n ? ' pend' : ''}" data-accion="muelle" data-id="${esc(c.id)}" data-e="${esc(S.estados[c.id] || 'espera')}"
      aria-current="${act === c.id}" aria-label="${esc(etiqueta)}" ${S.listo && !subiendo() ? '' : 'disabled'}>${retratoHTML(c.id)}<span class="gl" aria-hidden="true">${n}</span>${esc(c.nombre)}</button>`;
  }).join('');
  barra();
}

/* ---------- escenas ---------- */

/* Escena nueva: el scroll vuelve arriba. Lo hace .escena (overflow-y:auto); la ventana, por si acaso.
   No se llama al mostrar la respuesta (misma vista) ni al abrir el borrador de consulta. */
function arriba() {
  E.scrollTop = 0;
  if (document.scrollingElement) document.scrollingElement.scrollTop = 0;
}

function ir(v) {
  const nueva = v !== S.vista;
  if (nueva) clearTimeout(S.temp);   // volver a pintar la misma escena (llega la corrida del agente, la memoria) no corta el avance
  if (nueva && S.vista === 'subir') soltarSubida();
  if (nueva && S.vista === 'cady') soltarAcad();
  if (nueva && S.vista === 'crear') soltarCreacion();
  if (nueva && S.vista === 'cierre') S.cierre = null;
  if (nueva && S.vista === 'historico') S.historico = null;
  if (nueva && S.vista === 'bandeja') S.bandeja = null;
  if (nueva && S.vista === 'novedades') vistas();
  if (nueva && S.vista === 'catalogo') S.catalogo = null;
  if (nueva && S.vista === 'ensenar') S.ensenar = null;
  if (nueva && S.vista === 'presupuesto') S.ppto = null;
  if (nueva && S.vista === 'respaldo') S.respaldo = null;
  if (nueva && S.vista === 'version') S.version = null;
  if (nueva && S.vista === 'ronda') S.mejor = null;
  if (nueva) S.norm = null;
  if (nueva) S.borrar = null;
  if (nueva) S.elegir = null;
  if (nueva) S.confAdj = null;
  /* Lo que se abre desde Dell vuelve adonde estaba: la altura y el botón que lo abrió. */
  if (nueva && S.vista === 'dell') S.enDell = { a: v, y: E.scrollTop, foco: E.contains(document.activeElement) ? document.activeElement.dataset.accion : null };
  const vuelta = nueva && v === 'dell' && S.enDell?.a === S.vista ? S.enDell : null;
  if (nueva && v === 'dell') S.enDell = null;
  S.vista = v;
  const pantalla = ++S.pantalla;
  if (v === 'subir') return escenaSubir(nueva);
  if (v === 'crear') return escenaCrear(nueva);
  if (v === 'primera') return escenaPrimera(nueva);
  if (v === 'historico') return escenaHistorico(nueva);
  if (v === 'dell') return escenaDell(pantalla, nueva, vuelta);
  if (v === 'cady') return escenaCady(pantalla, nueva);
  if (v === 'registro') return escenaRegistro(pantalla, nueva);
  if (v === 'cierre') return escenaCierre(nueva);
  if (v === 'bandeja') return escenaBandeja(pantalla, nueva);
  if (v === 'novedades') return escenaNovedades(nueva);
  if (v === 'version') return escenaVersion(nueva);
  if (v === 'ronda') return escenaRonda(nueva);
  if (v === 'invitados') return escenaInvitados(nueva);
  if (v === 'bitacora') return escenaBitacora(nueva);
  if (v === 'condiciones') return escenaCondiciones(nueva);
  if (v === 'catalogo') return escenaCatalogo(nueva);
  if (v === 'ensenar') return escenaEnsenar(nueva);
  if (v === 'presupuesto') return escenaPresupuesto(nueva);
  if (v === 'respaldo') return escenaRespaldo(nueva);
  if (typeof v === 'string' && v.startsWith('vacio:')) return escenaVacia(integrante(v.slice(6)), nueva);
  const h = porId(v);
  if (!h) return ir(siguiente(null));
  escenaHallazgo(h, nueva);
}

/* Borrador de consulta al oferente: vive dentro de la escena del hallazgo. NextBrick no envía nada. */
function consultaHTML(h) {
  const c = S.consulta;
  if (!c || c.hid !== h.id) return resp.estado(S.consultas[h.id], h, api.MOCK);
  if (c.estado === 'responde' || c.estado === 'registrando') return resp.formulario(c, h);
  if (c.estado === 'respondida') return resp.resultado(c, !porId(h.id));
  if (c.estado === 'cargando') return `<div class="consulta" aria-busy="true"><p>Redactando el borrador…</p></div>`;
  if (c.estado === 'error') return `<div class="consulta" role="alert"><p>No pude redactar la consulta. ${esc(c.error?.message || '')}</p>
    <div class="acc"><button class="si" data-accion="consulta">Reintentar</button><button data-accion="cerrar-consulta">Cerrar</button></div></div>`;
  const d = c.datos || {};
  return `<section class="consulta" aria-label="Borrador de consulta al oferente">
    <div class="consulta-t">Borrador de consulta. Brickies no envía nada: lo revisas, lo copias y lo mandas tú.</div>
    <dl><dt>Para</dt><dd>${esc(d.oferente)}</dd><dt>Asunto</dt><dd>${esc(d.asunto)}</dd></dl>
    <div class="consulta-c">${esc(d.cuerpo)}</div>
    <div class="consulta-n">${d.generado_por === 'modelo' ? 'Lo redactó la inteligencia artificial; cada cifra se verificó contra el hallazgo.' : 'Plantilla con las cifras del hallazgo.'}</div>
    <div class="consulta-n">Los Brickies no le escriben a ningún oferente: la mandas tú desde tu correo. Cuando la mandes, avísame y quedo esperando su respuesta.</div>
    ${c.aviso ? `<p class="aviso" role="alert">${esc(c.aviso)}</p>` : ''}
    <div class="acc"><button class="si" data-accion="copiar-consulta">Copiar</button><button data-accion="consulta-enviada"${c.estado === 'marcando' ? ' disabled' : ''}>Ya la envié</button><button data-accion="cerrar-consulta"${c.estado === 'marcando' ? ' disabled' : ''}>Cerrar</button><span class="copiado" id="copiado" role="status"></span></div>
  </section>`;
}

function pintarConsulta(h) {
  const slot = $('consultaP');
  if (!slot || S.vista !== h.id) return;
  slot.innerHTML = consultaHTML(h);
  const b = E.querySelector('[data-accion=consulta]');
  if (b && enCurso(h)) b.remove();   // enviada o respondida: no se vuelve a pedir el borrador
  else if (b) {
    b.disabled = S.consulta?.hid === h.id && S.consulta.estado === 'cargando';
    b.setAttribute('aria-expanded', String(S.consulta?.hid === h.id));
  }
}

/* La consulta ya salió (enviada o respondida): su estado reemplaza a «Preguntarle al oferente». */
const enCurso = h => ['enviada', 'respondida'].includes(S.consultas[h.id]?.estado);

/* cerrado: la respuesta del oferente hizo desaparecer el hallazgo; se muestra como estaba, sin botones de decisión,
   y lo que cambió (con «Seguir →») queda al final. */
function escenaHallazgo(h, nueva) {
  const c = integranteDe(h) || integrante('dell');
  const f = eleg.frases(frasesDe(h, S.hallazgos), h, S.elegidos[h.id], api.MOCK);
  fondo(c);
  const cerrado = !porId(h.id);
  const n = S.norm?.hid === h.id ? S.norm : null;
  if (cerrado && n?.estado === 'listo') return escenaNormCerrada(h, n, c, [f.codigo, f.oferente].filter(Boolean).join(' · '));   // la moneda/IVA corregida lo hizo desaparecer
  const hecho = h.estado !== 'pendiente';
  const aprendio = h.tipo === 'codigo_dudoso' && h.estado === 'confirmada' && h.sinonimo_aprendido;
  const q = hecho || cerrado ? null : sinDetener('La pregunta del agente', () => preguntaDe(S.corrida, h.id), null);   // la pregunta del agente; contesta la persona con sus botones
  /* Ya decidido, no se ofrece preguntar: la duda quedó resuelta (salvo que la consulta ya esté abierta en pantalla). */
  const preguntar = f.consulta && !enCurso(h) && (!hecho || S.consulta?.hid === h.id)
    ? `<button data-accion="consulta" aria-controls="consultaP" aria-expanded="${S.consulta?.hid === h.id}">Preguntarle al oferente</button>` : '';
  E.innerHTML = ladoHTML(c) + `<div class="dice">
    <div class="cod">${esc([f.codigo, f.oferente].filter(Boolean).join(' · '))}</div>
    <h1>${esc(f.titular)}</h1><p>${esc(f.detalle)}</p>${evidencia(eleg.leida(h, S.elegidos[h.id]))}
    <div class="fu">${deDonde(h)}</div>${origenHTML(h)}${cond.desdeHallazgo(h)}${pre.partida(h, S.presupuesto)}${h.tipo === 'iva_o_moneda' ? `<div id="normP">${normHTML(h)}</div>` : ''}${q ? `<p class="te-pregunto">${esc(q.pregunta)}</p>` : ''}
    ${cerrado ? '' : hecho
      ? `<div class="resp${aprendio ? ' aprendi' : ''}">${esc(h.estado === 'confirmada' ? f.rok : f.rno)}</div>${aprendio ? aprendido(h.sinonimo_aprendido) : ''}
         <div class="acc" id="acciones">${preguntar}<button class="saltar" data-accion="despues">Seguir →</button></div>`
      : `<div class="acc" id="acciones"${ver.abierta(n) ? ' hidden' : ''}><button class="si" data-accion="decidir" data-d="confirmar">${esc(f.ok)}</button><button data-accion="decidir" data-d="descartar">${esc(f.no)}</button>${preguntar}<button class="saltar" data-accion="despues">Verlo después →</button></div>
         <div id="elegirP">${eleg.panel(S.elegir, h)}</div>`}
    <div id="consultaP">${consultaHTML(h)}</div>${referenciaPublica(h)}
  </div>`;
  if (nueva) arriba();
  vivir();
  muelle();
}

/* La moneda o el IVA corregidos hicieron desaparecer el hallazgo: lo que quedó, sin la evidencia de la lectura anterior,
   y «Seguir →». */
function escenaNormCerrada(h, n, c, cod) {
  const f = ver.cerrada(h, n);
  E.innerHTML = ladoHTML(c) + `<div class="dice"><div class="cod">${esc(cod)}</div>
    <h1>${esc(f.titular)}</h1><p>${esc(f.detalle)}</p><div id="normP">${normHTML(h)}</div></div>`;
  arriba();
  vivir();
  muelle();
}

function escenaVacia(c, nueva) {
  fondo(c);
  const t = hi.TIPO[c.id];   // Billi y Archi invitan a cargar su histórico
  E.innerHTML = ladoHTML(c) + `<div class="dice"><div class="cod">Sin hallazgos</div>
    <h1>${esc(cre.nadaQueRevisar(c, S.lic?.n_cotizaciones) || 'Revisé todo y no encontré nada que necesite tu decisión.')}</h1>${t ? `<p>${esc(hi.invitacion(t))}</p>` : ''}${c.id === 'archi' ? reg.enlace() : ''}${c.id === 'uni' ? inv.entrada(S.lic) + ban.pendientes(S.porAsignar) : ''}
    <div class="acc">${t ? hi.entrada(t) : ''}<button class="saltar" data-accion="despues">Seguir →</button></div></div>`;
  if (nueva) arriba();
  vivir();
  muelle();
}

async function escenaDell(pantalla, nueva, vuelta = null) {
  const c = integrante('dell');
  let r;
  try {
    r = await api.getRanking(ID, S.preset);
  } catch (e) {
    if (pantalla === S.pantalla) error('No pude armar la recomendación.', e, () => ir('dell'));
    return;
  }
  if (pantalla !== S.pantalla) return;
  fondo(c);
  if (!r.oferentes.length) {   // licitación sin cotizaciones: nada que ponderar ni adjudicar
    E.innerHTML = ladoHTML(c) + cre.sinOferentes(borrarSlot(), { recibe: inv.recibe(S.lic), extra: inv.entrada(S.lic) });
    if (nueva) arriba();
    vivir();
    return muelle();
  }
  const os = [...r.oferentes].sort((a, b) => a.posicion - b.posicion);
  Object.assign(S.rondas ??= { lista: null }, { ranking: os, preset: S.preset });   // los que propone para una ronda de mejor oferta
  const rec = sinDetener('La recomendación del agente', () => recomendacionDe(S.corrida, S.preset), null);
  E.innerHTML = ladoHTML(c) + `<div class="dice"><div class="cod">Recomendación para quien adjudica</div>
    <h1 style="max-width:22ch">${esc(recomendacion(r))}</h1><p>${esc(resumen(r, S.hallazgos))}</p>
    ${[integral.queMira(r), integral.porQue(r)].filter(Boolean).map(t => `<p>${esc(t)}</p>`).join('')}${rec ? `<p>${esc(rec)}</p>` : ''}${pre.dell(r, S.presupuesto || S.lic?.presupuesto)}${S.adj ? '' : inv.entrada(S.lic)}
    <div class="crit" role="group" aria-label="Criterio"><span>¿Qué pesa más en esta obra?</span>${PRESETS.map(p =>
      `<button data-accion="preset" data-p="${esc(p)}" aria-pressed="${p === S.preset}">${esc(presetTxt(p))}</button>`).join('')}</div>
    <div class="rk">${os.map(o => `<div class="f"><span class="p">${esc(o.posicion)}</span>
      <span class="n">${esc(o.oferente)}<small>${esc(o.historial)}${o.posicion_por_precio !== o.posicion ? ` · era ${esc(o.posicion_por_precio)}.º por precio` : ''}${ver.lugarFila(o.oferente, S.versiones?.[o.oferente])}</small>${notaDell(o)}</span>
      <span class="m">${o.ajustado !== o.ofertado ? `<s>${esc(clp(o.ofertado))}</s>` : ''}${esc(clp(o.ajustado))}</span>
      <span class="pt">${esc(o.puntaje)}</span></div>`).join('')}</div>
    <div class="pesos">Pesos: ${esc(pesosTxt(r.pesos))}. Monto mostrado: ajustado por cantidad; tachado, el ofertado.</div>${cond.desdeDell()}${cuadroHTML(api.cuadro(ID, S.preset), S.preset)}${reg.enlace()}
    ${S.adj
      ? `<div class="resp">Adjudicado a ${esc(S.adj)}${api.autor() ? `, a nombre de ${esc(api.autor())}` : ''}. ${esc(integrante('billi').nombre)} guarda los precios en UF de hoy y ${esc(integrante('archi').nombre)} registrará aumentos y atrasos al cierre.</div>${informeHTML(api.informe(ID, S.preset))}
         <div class="acc"><button class="si" data-accion="cady">Ahora, ¿qué le pide el lote? →</button><button class="saltar" data-accion="cierre">Cerrar el contrato</button></div>`
      : `${ron.lugar(ron.enDell(S.rondas, nombres(), hoy()))}${avisoPendHTML()}${api.autor() ? '' : `<div class="fu" id="aNombre">Todavía no sé tu nombre: <button type="button" data-accion="nombre">déjamelo</button> y la adjudicación queda a tu nombre. Si no, la anoto igual.</div>`}<div class="acc">${selector({ id: 'aQuien', etiqueta: 'Oferente a adjudicar', oculta: true, accion: 'oferente',
          opciones: os.map(o => ({ valor: o.oferente, texto: o.oferente })) })}<button class="si" data-accion="adjudicar">Adjudicar</button></div><div id="confAdj"></div>
         <div class="pesos">Adjudicas tú. Los Brickies no adjudican ni le escriben a ningún oferente.</div>`}${borrarSlot()}
  </div>`;
  if (vuelta) volverEnDell(vuelta);
  else if (nueva) arriba();
  vivir();
  muelle();
  completarDell(pantalla, os, nueva);
}

/* Al volver a Dell desde lo que se abrió ahí: la misma altura y el foco en el botón que lo abrió, si sigue. */
function volverEnDell(v) {
  E.scrollTop = v.y;
  const b = v.foco && E.querySelector(`[data-accion="${v.foco}"]`);
  if (b) b.focus({ preventScroll: true }); else enfocarTitulo();
}

/* Lo que pesa de sus condiciones (alertas_comerciales del ranking), bajo el nombre de cada oferente. */
const notaDell = o => { const t = cond.notaDell(o, S.hallazgos); return t ? `<small class="cond-n">${esc(t)}</small>` : ''; };

/* El informe de adjudicación en PDF, una vez adjudicado: lo que firma quien adjudica. Sin URL (modo ejemplo), nada. */
const informeHTML = url => url
  ? `<div class="fu"><a href="${esc(url)}" download>Descargar el informe de adjudicación (PDF)</a>, con el ranking, tus decisiones y lo que revisaron los Brickies, para firmar.</div>` : '';

/* El cuadro comparativo en Excel con el criterio a la vista: lo que se adjunta al adjudicar. Sin URL (modo ejemplo), nada. */
const cuadroHTML = (url, preset) => url
  ? `<div class="fu"><a href="${esc(url)}" download>Descargar el cuadro comparativo (Excel)</a>, con el criterio ${esc(presetTxt(preset).toLowerCase())}, para adjuntar a la adjudicación.</div>` : '';

/* Cady: una escritura por render. Devuelve el foco al control que lo tenía (lote, régimen, vista). */
function pintarCady(dice, nueva) {
  const foco = document.activeElement?.id, fijar = nueva ? null : anclar();   // lo de arriba cambia de alto: el control no salta
  E.innerHTML = ladoHTML(integrante('cady')) + dice;
  if (foco) $(foco)?.focus({ preventScroll: true });
  fijar?.();
  if (nueva) arriba();
  vivir();
  muelle();
}

/* /inicio de la licitación con el criterio de Dell. Si falla, caido y null: Cady sigue con lo fijo (sin error en consola) y
   pregunta de nuevo al volver a entrar. En modo ejemplo, null. */
function pedirInicio(vit) {
  const ini = { preset: S.preset, vit, caido: false };
  ini.p = Promise.resolve().then(() => api.cadInicio(ID, ini.preset, vit)).catch(() => { ini.caido = true; return null; });
  return ini;
}

async function escenaCady(pantalla, nueva) {
  const k = S.cady;
  fondo(integrante('cady'));
  if (!S.adj) return pintarCady(cad.espera(), nueva);
  if (nueva) sondearAutocad();
  /* Otro criterio en Dell (otros pesos y otro orden de lotes) o un /inicio caído al volver a entrar: se pide de nuevo. */
  /* Otra vivienda: otro /inicio (otro orden de lotes, otro semáforo). */
  if (k.ini && (k.ini.preset !== S.preset || k.ini.vit !== k.elegida || (nueva && k.ini.caido))) Object.assign(k, { ini: null, r: null });
  const p = S.autocad.pedido;   // otra vivienda, otro lote u otro régimen: el pedido a AutoCAD ya no es el de la pantalla
  if (p && (p.vit !== (k.elegida ?? k.vitId) || p.lote !== k.lote || p.regimen !== k.regimen)) soltarAcad();
  const listo = k.r?.lote === k.lote && k.r?.vit === k.vitId;   // mismo lote y vivienda: cambiar de régimen o de vista no pide nada
  if (!listo) { S.estados.cady = 'trabaja'; pintarCady(cad.cargando(k), nueva); }
  let r, fallo = null;
  try {
    const pedido = k.ini ??= pedirInicio(k.elegida);
    let ini = await pedido.p;
    if (k.ini !== pedido) return;   // se pidió otro /inicio: esa escena manda
    if (ini && !ini.lotes?.candidatos?.length) ini = null;
    const lic = ini ? { licitacion: ID, preset: pedido.preset } : null, vitPedida = ini?.proyecto_tipo?.vit?.id || k.elegida || VIT;
    /* Con /inicio, /lotes solo pone la historia de cada lote y /vit las viviendas para elegir: si fallan, sin eso. Si con
       esta vivienda ningún lote de la región sirve, /comparar dice dónde sí (si falla, no se dice). */
    const [vits, lotes, filas] = await Promise.all([ini ? api.cadVit().catch(() => []) : api.cadVit(),
      ini ? api.cadLotes().catch(() => []) : api.cadLotes(),
      cad.buscarFuera(ini) ? api.cadComparar(vitPedida, lic).then(c => c?.filas, () => null) : null]);
    const ls = ini ? cad.lotesDeInicio(ini, lotes) : lotes, fila = cad.fueraQueSirve(filas);
    Object.assign(k, { inicio: ini, lotes: ls, vits, vitId: vitPedida, lic,
      fuera: fila ? { fila, url: api.cadMatch(vitPedida, fila.lote, 'general', lic) } : null });
    k.vit = (ini ? ini.proyecto_tipo?.vit : vits.find(v => v.id === vitPedida)) || null;
    /* Otra vivienda: si el lote a la vista no le sirve, al mejor para ella (el lote inicial de /inicio, ya ordenado). */
    const actual = k.recolocar && ini ? ini.lotes.candidatos.find(c => c.lote === k.lote) : null;
    if (k.recolocar && ini && !['verde', 'amarillo'].includes(actual?.semaforo)) k.lote = null;
    k.recolocar = false;
    if (!ls.some(l => l.id === k.lote)) k.lote = (ls.find(l => l.id === (ini ? ini.lotes.lote_inicial : LOTE_INICIAL)) || ls[0])?.id;
    r = await api.verificar(k.vitId, k.lote, k.lic);
  } catch (e) { fallo = e; }
  /* Si otra escena de Cady ya pidió lo suyo, o se repitió la llegada, esta respuesta no manda en nada.
     Si la persona se fue a otra escena, solo se actualiza el muelle. */
  if (k !== S.cady || (pantalla !== S.pantalla && S.vista === 'cady')) return;
  S.estados.cady = fallo ? 'espera' : 'listo';
  if (pantalla !== S.pantalla) return muelle();
  /* Reintentar también vuelve a preguntar por /inicio si no había respondido. */
  const otraVez = () => { if (k.ini?.caido) Object.assign(k, { ini: null, r: null }); ir('cady'); };
  if (fallo && !k.lotes) return error('Cady no pudo traer los lotes.', fallo, otraVez);
  if (fallo) {   // sin el /verificar: los selectores quedan, para elegir otro lote o reintentar
    S.reintentar = otraVez;
    console.error(fallo);
    return pintarCady(cad.fallo(k, fallo), false);
  }
  k.r = r;
  pintarCady(cad.informe(k, r, api.plano(k.vitId, k.lote, k.regimen, k.vista, k.lic), api.dxf(k.vitId, k.lote, k.regimen, k.lic), S.autocad,
    api.cadMatch(k.vitId, k.lote, k.regimen, k.lic)), nueva && listo);
}

/* ---------- Cady: abrir en AutoCAD (el puente local, solo en el computador con AutoCAD abierto) ---------- */

const ACAD_PERMISO_MS = 90000;   // lo que se espera a que la persona responda el aviso de permiso del navegador
const ACAD_CADA_MS = 1000, ACAD_TOPE_MS = 120000, ACAD_TOPE_PASOS_MS = 300000, ACAD_VIGILA_MS = 2000, ACAD_CORTES = 6;
const ACAD_APAGADO = 'Se apagó el programa que me conecta con AutoCAD en este computador. Vuelve a encenderlo y prueba de nuevo.';
const ACAD_REINICIO = 'El programa que me conecta con AutoCAD se reinició y perdió el pedido. Vuelve a intentarlo.';
const acadFallo = e => e.status === 0 ? ACAD_APAGADO : e.message;

/* Una pregunta al entrar a Cady. Si no responde, no se ofrece nada y no se vuelve a preguntar hasta volver a entrar. */
async function sondearAutocad() {
  const a = S.autocad;
  if (a.sondeando || a.conectando) return;
  a.sondeando = true;
  /* Si el navegador va a preguntar por el permiso (página publicada → este computador), no se pregunta sola: a quien no
     tiene AutoCAD le saldría un aviso que no viene al caso, y la pregunta corta lo cerraría. Se ofrece conectar, y solo
     donde hay mouse (en un teléfono no hay AutoCAD). */
  let permiso = await api.autocadPermiso().catch(() => null);
  if (permiso === 'granted') permiso = null;
  const info = permiso ? null : await api.autocadEstado().catch(() => null);
  if (globalThis.matchMedia?.('(pointer: fine)').matches === false) permiso = null;
  a.sondeando = false;
  a.info = info;
  const hay = !!info;
  if (a.hay === hay && a.permiso === permiso) return;
  Object.assign(a, { hay, permiso, aviso: null });
  pintarRanuraAcad();
}
function pintarRanuraAcad() {
  const slot = $('acad');
  if (slot && S.vista === 'cady') slot.innerHTML = cad.autocad(S.autocad);
}

/* «Reiniciar demo»: cuando quedaron pedidos cruzados (dos pestañas, dos personas, un clic de más). El puente descarta lo
   que esperaba, suelta AutoCAD y olvida lo último; aquí se suelta el pedido en pantalla. No borra el dibujo. */
async function reiniciarAutocad() {
  const a = S.autocad;
  if (!a.hay || a.reiniciando) return;
  a.reiniciando = true;
  soltarAcad();
  let nota;
  try { nota = (await api.autocadReiniciar()).instruccion || 'Listo: partimos de cero.'; }
  catch (e) { nota = e.status === 404 ? 'El programa que me conecta con AutoCAD es anterior y no sabe reiniciar. Actualízalo y vuelve a encenderlo.' : acadFallo(e); }
  a.reiniciando = false;
  if (a.pedido) return;   // ya se pidió otra cosa mientras tanto: manda ese estado
  a.nota = nota;
  pintarAcad();
}

/* «Conectar con AutoCAD»: la misma pregunta, esperando lo que la persona tarde en responderle a su navegador. */
async function conectarAutocad() {
  const a = S.autocad;
  if (a.conectando || a.hay) return;
  Object.assign(a, { conectando: true, aviso: null });
  pintarRanuraAcad();
  $('acadC')?.focus();
  const info = await api.autocadEstado(ACAD_PERMISO_MS).catch(() => null);
  const permiso = info ? null : await api.autocadPermiso().catch(() => null);
  Object.assign(a, { conectando: false, info, hay: !!info, permiso: info ? null : permiso || a.permiso,
    aviso: info ? null : permiso === 'denied' ? 'bloqueado' : permiso === 'granted' ? 'apagado' : 'sin_respuesta' });
  pintarRanuraAcad();
  (a.hay ? $('acadB') : $('acadC'))?.focus();
}

/* Solo el botón y su estado: se cambian en su lugar para no quitarle el foco al botón. */
function pintarAcad() {
  const b = $('acadB');
  if (!b || S.vista !== 'cady') return;
  b.setAttribute('aria-disabled', String(S.autocad.pedido?.estado === 'enviando'));
  $('acadE').textContent = cad.autocadTxt(S.autocad.pedido) || S.autocad.nota || '';
}

function soltarAcad() {
  clearTimeout(S.autocad.pedido?.reloj);
  S.autocad.pedido = null;
  S.autocad.nota = null;
  pintarAcad();
}

/* Lo que contestó el puente al pedido, como estado del pedido. Con el puente anterior (/autocad/dibujar), siempre esperando.
   v14: el puente cuenta qué paso falló (paso_fallido) y en cuál va (pasos). */
function trasPedir(r, abrir, v14) {
  if (!abrir) return { estado: 'esperando' };
  if (r.accion === 'error_al_abrir') return { estado: 'sin_abrir', error: r.instruccion };
  if (r.paso === 'error') return { estado: 'error', error: cad.fallaUnClic(r.paso_txt, v14 ? r.paso_fallido : null) };
  if (r.un_clic || (r.paso && r.paso !== 'esperando')) return { estado: 'pasos', paso: v14 ? cad.pasoEnCurso(r) : r.paso, unClic: true };
  if (r.accion === 'abierto') return { estado: 'abierto' };   // sin modo un clic: AutoCAD abre el DXF y ahí termina
  return { estado: 'esperando' };
}

/* Manda lo que está en pantalla (VIT, lote y régimen) y sigue el pedido hasta que AutoCAD lo dibuja, falla o se acaba el tope.
   El puente de ahora tiene el enlace «Abrir en AutoCAD» (/autocad/abrir): según cómo esté AutoCAD, lo abre con la lámina,
   deja el pedido para NBRUN o, en su modo un clic, carga NextBrick, lo dibuja y deja AutoCAD atento. El anterior, /dibujar. */
async function abrirEnAutocad() {
  const k = S.cady, a = S.autocad;
  if (!a.hay || !k.r || a.pedido?.estado === 'enviando') return;
  soltarAcad();
  const p = { vit: k.vitId, lote: k.lote, regimen: k.regimen, estado: 'enviando', cortes: 0, v14: cad.puente14(a.info) };
  a.pedido = p;
  pintarAcad();
  let abrir = a.info?.estado_autocad != null;
  try {
    let r;
    try {
      r = await (abrir ? api.autocadAbrir : api.autocadDibujar)(p.vit, p.lote, p.regimen);
    } catch (e) {
      if (!abrir || e.status !== 404) throw e;
      abrir = false;   // se reinició con una versión anterior, sin el enlace
      r = await api.autocadDibujar(p.vit, p.lote, p.regimen);
    }
    Object.assign(p, { id: r.pendiente_id, instruccion: r.instruccion, desde: Date.now(), nuevo: abrir }, trasPedir(r, abrir, p.v14));
  } catch (e) {
    Object.assign(p, { estado: 'error', error: acadFallo(e) });
  }
  if (a.pedido !== p) return;
  pintarAcad();
  if (p.estado === 'esperando' || p.estado === 'pasos') seguirAcad(p);
  else if (p.estado === 'abierto') vigilarAcad(p);
}

/* Sigue el pedido cada segundo. Si el puente no contesta un par de veces (se está reiniciando), espera antes de rendirse;
   si contesta que no conoce el pedido, se reinició y lo perdió. */
function seguirAcad(p) {
  p.reloj = setTimeout(async () => {
    let r = null, fallo = null;
    try { r = await api.autocadPendiente(p.id); } catch (e) { fallo = e; }
    if (S.autocad.pedido !== p) return;   // se cambió de lote, de régimen o de escena
    if (fallo?.status === 0 && ++p.cortes < ACAD_CORTES) return seguirAcad(p);
    if (fallo) Object.assign(p, { estado: 'error', error: fallo.status === 404 ? ACAD_REINICIO : acadFallo(fallo) });
    else if (r.estado === 'error') Object.assign(p, { estado: 'error', error: r.error || 'AutoCAD no lo dibujó.' });
    else if (r.paso === 'error' && !(p.v14 && r.estado === 'dibujado' && r.paso_fallido === 'escuchando'))
      Object.assign(p, { estado: 'error', error: cad.fallaUnClic(r.paso_txt, p.v14 ? r.paso_fallido : null) });
    else if (r.estado === 'dibujado' && (!r.paso || r.paso === 'dibujado' || r.paso === 'error' || !p.unClic)) {
      Object.assign(p, { estado: 'dibujado', escucha: cad.escuchaTras(r, p.v14) });   // un paso «escuchando» fallido: dibujado, sin quedar atento
      pintarAcad();
      if (p.nuevo) vigilarAcad(p);
      return;
    } else {
      p.cortes = 0;
      const paso = p.v14 ? cad.pasoEnCurso(r) : r.paso;
      if (p.unClic && paso && paso !== 'esperando' && paso !== 'dibujado') Object.assign(p, { estado: 'pasos', paso });
      const tope = p.estado === 'pasos' ? ACAD_TOPE_PASOS_MS : ACAD_TOPE_MS;
      if (Date.now() - p.desde <= tope) { pintarAcad(); return seguirAcad(p); }
      p.estado = 'tarde';
    }
    pintarAcad();
  }, ACAD_CADA_MS);
}

/* Ya en AutoCAD: si la persona mueve la casa (NBMUEVE) o la verifica (NBVERIFICA), el puente lo cuenta en su último
   veredicto, y Cady dice cómo quedó. Solo con el puente de ahora y mientras siga en la escena; sin respuesta, se deja. */
function vigilarAcad(p, visto = undefined, sin = 0) {
  p.reloj = setTimeout(async () => {   // la primera vez, enseguida: lo que muestra AutoCAD recién dibujado
    const info = await api.autocadEstado(1500).catch(() => null);
    if (S.autocad.pedido !== p) return;
    if (!info) return sin + 1 < ACAD_CORTES ? vigilarAcad(p, visto, sin + 1) : undefined;
    const u = info.ultimo, clave = JSON.stringify(u);
    if (visto !== undefined && clave !== visto && u && ['mover', 'verificar'].includes(u.accion) && u.vit === p.vit && u.lote === p.lote) {
      p.movido = u;
      pintarAcad();
    }
    vigilarAcad(p, clave, 0);
  }, visto === undefined && !sin ? 0 : ACAD_VIGILA_MS);
}

/* ---------- quién decidió qué (Archi) y lo que aprendió Uni ---------- */

const ctxRegistro = () => ({ hallazgos: S.hallazgos, yo: api.autor(), licitaciones: S.licitaciones || [] });

/* foco: id del control que queda enfocado (el nombre, si se llegó desde «¿Quién decide?»). */
function abrirRegistro(foco = null) {
  if (!S.listo || subiendo()) return;
  S.registro = { volver: S.vista === 'registro' ? S.registro?.volver : S.vista, eventos: null, error: null, todo: false, foco };
  ir('registro');
}

/* Se pinta de inmediato (el nombre se puede escribir mientras tanto) y la lista llega después, sola. */
async function escenaRegistro(pantalla, nueva) {
  const r = S.registro;
  if (!r) return ir(siguiente(null));
  fondo(integrante('archi'));
  E.innerHTML = ladoHTML(integrante('archi')) + reg.escena(r, ctxRegistro());
  if (nueva) arriba();
  vivir();
  muelle();
  if (r.foco) { $(r.foco)?.focus(); r.foco = null; } else if (nueva) enfocarTitulo();
  if (r.eventos || r.error) return;
  let eventos = null, fallo = null;
  try { eventos = await api.auditoria(ID); } catch (e) { fallo = e; console.error(e); }
  if (S.registro !== r || pantalla !== S.pantalla) return;
  Object.assign(r, { eventos, error: fallo });
  pintarRegistro();
}

/* Solo el título y la lista: no toca el nombre que se está escribiendo. */
function pintarRegistro() {
  if (S.vista !== 'registro' || !$('regLista')) return;
  const fijar = anclar();   // la lista llega con el nombre ya enfocado: el campo no se va más abajo
  $('regT').textContent = reg.titulo(S.registro, ctxRegistro());
  $('regLista').innerHTML = reg.lista(S.registro, ctxRegistro());
  fijar();
  /* Con el nombre enfocado, basta que el campo se vea: si cabe sin bajar, la escena vuelve arriba y el título no queda cortado. */
  const q = $('rQuien');
  if (q && document.activeElement === q && E.clientHeight) {
    const abajo = q.getBoundingClientRect().bottom - E.getBoundingClientRect().top + E.scrollTop;
    E.scrollTop = Math.min(E.scrollTop, Math.max(0, abajo + 24 - E.clientHeight));
  }
}

function guardarAutor() {
  const v = api.fijarAutor($('rQuien')?.value);
  $('rQuien').value = v;
  $('rQuienOk').textContent = reg.autorTxt(v);
  pintarRegistro();
  barra();
}

/* Lo aprendido se pide cada vez que se abre el panel de Uni. */
async function cargarSinonimos() {
  const s = S.sinonimos = { estado: 'cargando', lista: [], olvidar: null, aviso: null };
  pintarAprendi();
  try {
    s.lista = (await api.sinonimos()).aprendidos;
    s.estado = 'listo';
  } catch (e) {
    Object.assign(s, { estado: 'error', error: e });
    console.error(e);
  }
  if (S.sinonimos === s) pintarAprendi();
}

/* accion (y id): el botón del panel que queda enfocado tras volver a pintar. */
function pintarAprendi(accion, id) {
  const el = $('aprendi');
  if (!el) return;
  el.innerHTML = reg.aprendidos(S.sinonimos, S.hallazgos, api.autor());
  if (accion) [...el.querySelectorAll('button')].find(b => b.dataset.accion === accion && (!id || b.dataset.id === id))?.focus();
}

/* Olvidar en dos pasos: «Olvidar» pregunta, «Sí, olvídala» lo hace. El hallazgo sigue confirmado, sin sinónimo. */
async function olvidar(sid) {
  const s = S.sinonimos, x = s?.lista.find(y => y.id === sid);
  if (!x) return;
  $('aprendi')?.querySelectorAll('button').forEach(b => { b.disabled = true; });
  try {
    await api.olvidarSinonimo(sid);
  } catch (e) {
    console.error(e);
    if (S.sinonimos !== s) return;
    Object.assign(s, { olvidar: null, aviso: `No pude olvidarla. ${e.message || ''}`.trim() });
    return pintarAprendi('olvidar', sid);
  }
  if (S.sinonimos !== s) return;
  const texto = S.hallazgos.find(h => h.sinonimo_aprendido?.texto_normalizado === x.texto_normalizado)?.texto_original || x.texto_normalizado;
  S.hallazgos.forEach(h => { if (h.sinonimo_aprendido?.texto_normalizado === x.texto_normalizado) h.sinonimo_aprendido = null; });
  Object.assign(s, { lista: s.lista.filter(y => y.id !== sid), olvidar: null, aviso: `Listo, olvidé «${texto}». Si vuelve a aparecer, te pregunto de nuevo.` });
  /* Si la escena a la vista es esa partida, deja de decir «Aprendí esto»; el panel sigue abierto. */
  if (porId(S.vista)?.tipo === 'codigo_dudoso') {
    clearTimeout(S.temp);   // olvidando desde el panel: el avance automático no la saca de aquí
    ir(S.vista);
    $('como').hidden = false;
    E.querySelector('[data-accion=como]')?.setAttribute('aria-expanded', 'true');
  }
  pintarAprendi();
  E.querySelector('[data-accion=como]')?.focus();
}

/* ---------- lo que hice solo (Dell): la revisión que hizo la cuadrilla sin que nadie se lo pidiera ---------- */

const ctxBitacora = () => ({ ultima: S.corrida, yo: api.autor(), retrato: retratoHTML, cotizaciones: S.lic?.n_cotizaciones, adj: S.adj || null });

/* Desde el panel de Dell (la última), una novedad de revisión (la suya) o el resultado de una subida (la que acaba de
   correr). Desde una novedad o una subida, «Seguir →» lleva a donde iba la persona (el destino de las novedades o el
   primer hallazgo nuevo). Dentro de la escena, Reintentar vuelve a leer las notas sin perder a dónde se vuelve. */
function abrirBitacora(corrida = null) {
  if (!S.listo || subiendo()) return;
  const k = S.bitacora;
  if (S.vista === 'bitacora' && k) {
    Object.assign(k, { corrida: corrida ?? k.corrida, estado: 'cargando', datos: null, error: null, vistas: {} });
    ir('bitacora');
    return enfocarTitulo();
  }
  let volver = S.vista, sigue = false;
  if (S.vista === 'novedades') { volver = S.novedades?.destino ?? null; sigue = true; }
  if (S.vista === 'subir' && S.subir?.estado === 'listo') {
    volver = S.subir.primero ?? S.subir.volver;
    sigue = !!S.subir.primero;
    if (sigue) S.nuevos = S.subir.nuevos;
  }
  S.bitacora = { volver, sigue, corrida, estado: 'cargando', datos: null, error: null, pide: false, vistas: {} };
  ir('bitacora');
  enfocarTitulo();
}

/* Se pinta de inmediato con la corrida que ya tiene la app; las notas (la última al día, la auditoría y las novedades)
   llegan después y solo se vuelve a pintar lo de adentro. */
async function escenaBitacora(nueva) {
  const k = S.bitacora;
  if (!k) return ir(siguiente(null));
  const c = integrante('dell');
  fondo(c);
  E.innerHTML = ladoHTML(c) + bit.escena(k, ctxBitacora());
  if (nueva) arriba();
  vivir();
  muelle();
  if (k.estado !== 'cargando' || k.pide) return;
  k.pide = true;
  let d = null, fallo = null;
  try { d = await api.bitacora(ID); } catch (e) { fallo = e; console.error(e); }
  k.pide = false;
  if (S.bitacora !== k) return;
  if (d?.ultima) S.corrida = d.ultima;
  Object.assign(k, fallo ? { estado: 'error', error: fallo } : { estado: 'listo', datos: d });
  pintarBitacora();
  if (k.corrida) verRevision(k.corrida);
}

/* Elegir una revisión de la lista (id vacío: la última). Una anterior se pide una vez; mientras llega, lo que dice la lista. */
async function verRevision(id) {
  const k = S.bitacora;
  if (!k) return;
  k.corrida = id || null;
  const ultima = k.datos?.ultima?.corrida_id ?? S.corrida?.corrida_id;
  const v = k.vistas[id];
  if (!id || id === ultima || k.estado === 'cargando' || v?.estado === 'listo' || v?.estado === 'cargando') return pintarBitacora();
  const w = k.vistas[id] = { estado: 'cargando', corrida: null, error: null };
  pintarBitacora();
  try { Object.assign(w, { estado: 'listo', corrida: await api.corrida(ID, id) }); }
  catch (e) { console.error(e); Object.assign(w, { estado: 'error', error: e }); }
  if (S.bitacora === k && k.vistas[id] === w) pintarBitacora();
}

function pintarBitacora() {
  const el = $('bDice');
  if (!el || S.vista !== 'bitacora') return;
  const foco = el.contains(document.activeElement) && document.activeElement.tagName === 'H1';
  el.innerHTML = bit.cuerpo(S.bitacora, ctxBitacora());
  if (foco) enfocarTitulo();
}

E.addEventListener('click', e => {
  const b = e.target.closest('[data-accion]');
  if (!b || b.disabled) return;
  switch (b.dataset.accion) {
    case 'bitacora': abrirBitacora(b.dataset.corrida || null); break;
    case 'bitacora-ver': if (S.bitacora) {
      const id = b.dataset.corrida || null, otra = id !== (S.bitacora.corrida || null);
      if (!otra && S.bitacora.vistas[id]?.estado === 'error') delete S.bitacora.vistas[id];   // Reintentar
      verRevision(id);
      if (otra) { arriba(); enfocarTitulo(); }
    } break;
    case 'salir-bitacora': ir(S.bitacora?.volver ?? siguiente(null)); if (S.vista !== 'dell' && S.vista !== 'cady') enfocarTitulo(); break;
  }
});

/* ---------- cierre del contrato (Archi) ---------- */

/* El adjudicado: su nombre, cómo lo nombra la cuadrilla y el monto adjudicado (el neto que ofertó). */
function quienCierra() {
  const c = S.lic?.cotizaciones?.find(x => x.oferente === S.adj);
  return { oferente: S.adj, corto: c?.oferente_corto || S.adj, adjudicado: c?.neto_ofertado ?? null };
}

function escenaCierre(nueva) {
  const k = S.cierre;
  if (!k || !S.adj) return ir(siguiente(null));
  const c = integrante('archi'), q = quienCierra();
  fondo(c);
  const dice = k.estado === 'cargando' ? cie.cargando(q) : k.estado === 'enviando' ? cie.guardando(q)
    : k.estado === 'listo' ? cie.resultado(k, q) : k.estado === 'error' ? cie.fallo(q, k.fallo) : cie.formulario(k, q);
  E.innerHTML = ladoHTML(c, 'subir', ['cargando', 'enviando'].includes(k.estado) ? 'trabaja' : k.estado === 'listo' ? 'listo' : 'espera') + dice;
  if (nueva) arriba();
  vivir();
  muelle();
}

/* Solo el formulario, sin repetir la entrada de la escena. foco: id del control que queda enfocado. */
function pintarCierre(foco) {
  const f = $('kForm');
  if (!f || S.vista !== 'cierre') return;
  f.innerHTML = cie.campos(S.cierre);
  if (foco) $(foco)?.focus();
}

/* Solo con la licitación adjudicada. Si ya hay cierre, se muestra lo guardado; si no, el formulario (con las partidas
   del contrato para los aumentos; sin ellas, no se pregunta la partida). */
async function abrirCierre() {
  if (!S.listo || !S.adj || subiendo()) return;
  const q = quienCierra();
  const k = S.cierre = { volver: S.vista === 'cierre' ? S.cierre?.volver : S.vista, estado: 'cargando', monto: '', fecha: '', atraso: '',
    aumentos: [], ppc: '', nota: '', adjudicado: q.adjudicado, partidas: [], error: null, r: null, guardado: false, fallo: null };
  ir('cierre');
  enfocarTitulo();
  let fallo = null;
  const [r, partidas] = await Promise.all([
    api.cierre(ID).catch(e => { if (e?.status !== 404) fallo = e; return null; }),
    api.partidasContrato(ID, q.oferente).catch(e => { console.warn('Sin las partidas del contrato:', e); return []; })
  ]);
  if (S.cierre !== k) return;
  if (fallo) console.error(fallo);
  Object.assign(k, { partidas }, fallo ? { estado: 'error', fallo } : r ? { estado: 'listo', r, guardado: true } : { estado: 'elige' });
  ir('cierre');
  if (k.estado === 'elige') $('kMonto')?.focus(); else enfocarTitulo();
}

async function enviarCierre() {
  const k = S.cierre;
  if (k?.estado !== 'elige') return;   // sin doble envío
  k.error = cie.validar(k);
  if (k.error) return pintarCierre(cie.control(k.error.campo));
  k.estado = 'enviando';
  ir('cierre');
  enfocarTitulo();
  let r;
  try {
    r = await api.cerrarContrato(ID, cie.cuerpo(k));
  } catch (e) {
    console.error(e);
    if (S.cierre !== k) return muelle();
    const texto = e?.status === 409 ? 'La licitación ya no está adjudicada (quizás se repitió la llegada en otra ventana). Vuelve a adjudicarla antes de cerrar el contrato.' : textoError(e);
    Object.assign(k, { estado: 'elige', error: { campo: e?.status === 400 && /fecha/i.test(e.detalle || '') ? 'fecha' : null, texto } });
    ir('cierre');
    if (k.error.campo) $(cie.control(k.error.campo))?.focus(); else E.querySelector('#kForm [type=submit]')?.focus();
    return;
  }
  alDia();
  if (S.cierre !== k) return muelle();
  Object.assign(k, { estado: 'listo', r, guardado: false });
  ir('cierre');
  enfocarTitulo();
}

/* ---------- sumar una cotización (Uni) ---------- */

/* Lo que hace cada integrante mientras la API lee la cotización y corre el agente: los mismos textos de la llegada. */
const leen = () => CUADRILLA.filter(c => c.id !== 'cady' && c.pasos.some(p => p in (S.lic?.pasos || {})));   // los 07 a 10 son de Cady, que no lee cotizaciones
/* Una vuelta por la cuadrilla y después una frase fija: con el modelo la espera pasa del minuto y repetir la vuelta parece atasco. */
const haciendo = i => { const c = leen()[i]; return c ? `${c.nombre}: ${c.haciendo.toLowerCase()}…` : 'Ya la leyeron todos. Ahora la cruzan con las demás ofertas; esto es lo que más tarda…'; };

function escenaSubir(nueva) {
  const s = S.subir;
  if (!s) return ir(siguiente(null));
  const c = integrante('uni');
  fondo(c);
  const dice = s.estado === 'enviando' ? sub.leyendo(s, haciendo(s.frase))
    : s.estado === 'listo' ? sub.resultado(s, ver.enSubida(s.r, cortoDe(s.r.oferente), enRonda(s.r.oferente)), s.r?.corrida_agente ? bit.enlace() : '') : sub.formulario(s);
  E.innerHTML = ladoHTML(c, 'subir', s.estado === 'enviando' ? 'trabaja' : s.estado === 'listo' ? 'listo' : 'espera') + dice;
  if (nueva) arriba();
  vivir();
  muelle();
}

/* Solo el formulario, sin repetir la entrada de la escena. foco: id del control que queda enfocado. */
function pintarForm(foco) {
  const f = $('sForm');
  if (!f || S.vista !== 'subir') return;
  f.innerHTML = sub.campos(S.subir);
  if (foco) $(foco)?.focus();
}

function abrirSubida() {
  if (!S.listo || S.adj || !inv.recibe(S.lic) || subiendo()) return;
  if (S.subir?.estado !== 'elige')   // ya en el formulario, lo deja como está; si no, uno nuevo que vuelve a donde estaba
    S.subir = { volver: S.vista === 'subir' ? S.subir?.volver : S.vista, oferente: '', archivo: null, estado: 'elige', error: null };
  ir('subir');
  $('sOferente')?.focus();
}

function soltarSubida() {
  clearInterval(S.subir?.reloj);
  S.subir = null;
}

function elegirArchivo(f) {
  const s = S.subir;
  if (!f || s?.estado !== 'elige') return;
  const mal = sub.errorArchivo(f);
  s.archivo = mal ? null : f;
  s.error = mal ? { campo: 'archivo', texto: mal } : null;
  pintarForm('sArchivo');
}

/* El detail de la API tal cual. Si no vino (un 413, 429 o 5xx de la plataforma, no de la API), uno para personas, sin el código. */
function textoError(e) {
  if (e?.detalle || !e?.status) return e?.message || 'Error desconocido.';
  if (e.status === 413) return `El archivo pesa demasiado para subirlo: el máximo es ${sub.MAX_MB} MB.`;
  if (e.status === 429) return 'Se subieron demasiadas cotizaciones seguidas. Espera un minuto y vuelve a intentarlo.';
  if (e.status >= 500) return api.FALLO_NUESTRO;
  return e.message;
}

async function enviarCotizacion() {
  const s = S.subir;
  if (s?.estado !== 'elige') return;   // sin doble envío
  s.error = sub.validar(s);
  if (s.error) return pintarForm(sub.CONTROL[s.error.campo]);
  const trabajan = leen();
  Object.assign(s, { estado: 'enviando', frase: 0 });
  trabajan.forEach(c => { S.estados[c.id] = 'trabaja'; });
  ir('subir');
  enfocarTitulo();
  s.reloj = setInterval(() => { const p = $('subirHace'); if (p) p.textContent = haciendo(++s.frase); }, FRASE_MS);
  let r = null, fallo = null, lic = null, hs = null;
  try {
    r = await api.subirCotizacion(ID, s.archivo, sub.limpio(s.oferente), sub.rutFormato(s.rut) || '');
    /* Como en la llegada: la licitación y los hallazgos de nuevo (las decisiones ya tomadas vienen en su estado). */
    [lic, hs] = await Promise.all([api.getLicitacion(ID), api.getHallazgos(ID)])
      .catch(e => { console.warn('Sumé la cotización, pero no pude releer la licitación:', e); return [null, null]; });
  } catch (e) {
    fallo = e;
    if (e?.status === 409) lic = await api.getLicitacion(ID).catch(() => null);   // dejó de recibir: se cerró o se adjudicó
  }
  clearInterval(s.reloj);
  if (!fallo) alDia();
  trabajan.forEach(c => { S.estados[c.id] = 'listo'; });
  if (S.subir !== s) return muelle();
  if (fallo) {
    console.error(fallo);
    if (lic) { S.lic = lic; S.adj = lic.adjudicacion?.oferente || null; }
    if (S.adj && S.estados.cady !== 'trabaja') S.estados.cady = 'listo';
    /* 409: se adjudicó (o cerró) mientras tanto. Lo dice y no ofrece reintentar (subir.js, estado «cerrada»). */
    if (fallo.status === 409) Object.assign(s, { estado: 'cerrada', error: { campo: null, texto: inv.rechazoSubida(lic) } });
    else Object.assign(s, { estado: 'elige', error: { campo: fallo.status === 400 && /\bRUT\b/.test(fallo.detalle || '') ? 'rut' : null, texto: textoError(fallo) } });
    ir('subir');
    (s.error.campo ? $(sub.CONTROL[s.error.campo]) : E.querySelector('#sForm .acc .si'))?.focus();
    return;
  }
  /* Ya se sumó: si algo falla al mostrarlo, no queda leyendo para siempre (con la cabecera apagada): se vuelve a mirar. */
  try {
    if (lic) { S.lic = lic; S.adj = lic.adjudicacion?.oferente || null; }
    S.versiones = null;   // con una versión nueva, Dell vuelve a preguntar
    const nuevos = new Set(r.hallazgos_nuevos.map(h => h.id));
    S.hallazgos = hs || [...S.hallazgos.filter(h => !nuevos.has(h.id)), ...r.hallazgos_nuevos];
    if (r.corrida_agente) S.corrida = r.corrida_agente;
    const pend = S.hallazgos.filter(h => nuevos.has(h.id) && h.estado === 'pendiente');
    const suyos = r.reemplazada && !nuevos.size ? S.hallazgos.filter(h => h.oferente === r.oferente) : [];   // lo que ya tenía
    Object.assign(s, { estado: 'listo', r, pend: pend.length, primero: pend[0]?.id || null, nuevos: pend.map(h => h.id),
      previos: { n: suyos.length, pend: suyos.filter(h => h.estado === 'pendiente').length } });
    ir('subir');
  } catch (e) {
    console.warn('Sumé la cotización, pero no pude mostrar lo que encontraron los Brickies; vuelvo a mirar la licitación.', e);
    return llegada();
  }
  enfocarTitulo();
}

/* ---------- Uni: «Es otra» con la partida elegida (elegir.js) ---------- */

/* Solo el panel, dentro de la escena del hallazgo. */
function pintarElegir() {
  const slot = $('elegirP'), h = porId(S.vista);
  if (!slot || !h) return;
  slot.innerHTML = eleg.panel(S.elegir, h);
  E.querySelector('#acciones [data-accion=decidir][data-d=descartar]')?.setAttribute('aria-expanded', String(S.elegir?.hid === h.id));
}

/* «Es otra»: Uni pide la partida correcta entre las del itemizado o del catálogo (se piden cada vez que se abre). */
async function abrirElegir(h) {
  clearTimeout(S.temp);
  const e = S.elegir = { hid: h.id, estado: 'cargando', partidas: null, valor: '', filtro: '', error: null, campo: null };
  pintarElegir();
  E.querySelector('#elegirP .elige')?.scrollIntoView?.({ block: 'nearest', behavior: 'smooth' });
  let partidas = null, fallo = null;
  try { partidas = await (eleg.delCatalogo(h) ? api.partidasCatalogo() : api.partidasLicitacion(ID)); } catch (x) { fallo = x; console.error(x); }
  if (S.elegir !== e) return;
  Object.assign(e, fallo ? { estado: 'error', error: textoError(fallo) } : { estado: 'elige', partidas: partidas || [] });
  pintarElegir();
  (fallo ? E.querySelector('[data-accion=elegir-reintentar]') : $('eBuscar') || $('ePartida') || E.querySelector('[data-accion=elegir-ninguna]'))?.focus();
}

/* Confirma la línea con la partida elegida: Uni la aprende y la línea entra a la comparación, así que los hallazgos se
   releen (puede haber nuevos: van primero). Avanza solo, como al decidir. */
async function confirmarElegida(h) {
  const e = S.elegir;
  if (e?.hid !== h.id || e.estado !== 'elige') return;   // sin doble envío
  if (!eleg.opciones(e, h).some(p => p.codigo === e.valor)) {
    Object.assign(e, { error: 'Elige la partida correcta, o «Ninguna» si no está en el itemizado.', campo: 'partida' });
    pintarElegir();
    return ($('ePartida') || $('eBuscar'))?.focus();
  }
  const antes = { codigo: h.codigo, partida_nombre: h.partida_nombre }, ids = new Set(S.hallazgos.map(x => x.id)), pantalla = S.pantalla;
  Object.assign(e, { estado: 'enviando', error: null, campo: null });
  pintarElegir();
  E.querySelectorAll('#acciones button').forEach(b => { b.disabled = true; });
  let r, hs = null;
  try {
    r = await api.decidir(h.id, 'confirmar', ID, e.valor);
    hs = await api.getHallazgos(ID).catch(x => { console.warn('Aprendí la partida, pero no pude releer los hallazgos:', x); return null; });
  } catch (x) {
    console.error(x);
    if (S.elegir !== e) return;
    Object.assign(e, { estado: 'elige', error: `No pude guardarla. ${textoError(x)}` });
    E.querySelectorAll('#acciones button').forEach(b => { b.disabled = false; });
    pintarElegir();
    return E.querySelector('[data-accion=elegir-si]')?.focus();
  }
  if (hs) S.hallazgos = hs; else Object.assign(h, r);
  const nuevos = S.hallazgos.filter(x => !ids.has(x.id) && x.estado === 'pendiente').map(x => x.id);
  S.elegidos[h.id] = { ...antes, nuevos: nuevos.length };
  if (nuevos.length) S.nuevos = nuevos;
  S.sinonimos = null;   // aprendió: se vuelve a pedir al abrir el panel de Uni
  if (S.elegir === e) S.elegir = null;
  if (pantalla !== S.pantalla) return muelle();
  ir(h.id);
  enfocarTitulo();   // el panel que tenía el foco ya no está
  vivos.get('lado:uni')?.reaccionar('si');
  S.temp = setTimeout(() => avanzar(h.id), AVANCE_APRENDI_MS + (nuevos.length ? AVANCE_MS : 0));
}

/* ---------- crear una licitación (Uni) y la licitación vacía ---------- */

function escenaCrear(nueva) {
  const c = S.crear;
  if (!c) return ir(siguiente(null));
  fondo(integrante('uni'));
  E.innerHTML = ladoHTML(integrante('uni'), 'subir', c.estado === 'enviando' ? 'trabaja' : 'espera')
    + (c.estado === 'enviando' ? cre.creando(c, origenCopia()) : cre.formulario(c, origenCopia()));
  if (nueva) arriba();
  vivir();
  muelle();
}

/* Solo el formulario, sin repetir la entrada de la escena. foco: id del control que queda enfocado. */
function pintarCrear(foco) {
  const f = $('cForm');
  if (!f || S.vista !== 'crear') return;
  f.innerHTML = cre.campos(S.crear);
  if (foco) $(foco)?.focus();
}

/* Desde la cabecera, en cualquier momento salvo mientras se sube algo. A media llegada, la llegada se deja
   (S.ronda descarta lo que responda) y «Volver sin crear» la parte de nuevo. Devuelve si abrió la escena. */
function abrirCreacion(copia = false) {
  if (subiendo()) return false;
  if (!S.listo) { S.ronda++; clearTimeout(S.temp); limpiarTimers(); }
  if (S.vista !== 'crear')
    S.crear = { volver: S.listo ? S.vista : null, nombre: '', obra: '', region: '', itemizado: null, estado: 'elige', error: null };
  modoCreacion(copia);
  try { ir('crear'); } catch (e) {   // a media llegada ya se dejó: sin la escena, se vuelve a donde estaba (o a la llegada)
    console.warn('No pude abrir la escena para crear la licitación; vuelvo a donde estaba.', e);
    const v = S.crear?.volver;
    if (v) ir(v); else llegada();
    return false;
  }
  $('cNombre')?.focus();
  return true;
}

function soltarCreacion() { S.crear = null; }

/* Copiar parte de la licitación abierta: su fila de GET /licitaciones. Sin ella (o en modo ejemplo) no se ofrece. */
const origenCopia = () => (api.MOCK ? null : S.licitaciones?.find(l => l.id === ID) || null);
/* Crear desde un itemizado o copiar (lo escrito se conserva). Al copiar, la región parte con la de la original. */
function modoCreacion(copia) {
  const c = S.crear, o = origenCopia();
  copia = copia && !!o;
  if (!c || !!c.copia === copia) return;
  Object.assign(c, { copia, error: null }, copia && !c.region ? { region: o.region } : {});
}

function elegirItemizado(f) {
  const c = S.crear;
  if (!f || c?.estado !== 'elige') return;
  const mal = cre.errorItemizado(f);
  c.itemizado = mal ? null : f;
  c.error = mal ? { campo: 'itemizado', texto: mal } : null;
  pintarCrear('cItemizado');
}

const CONTROL = { nombre: 'cNombre', obra: 'cObra', region: 'cRegion', itemizado: 'cItemizado' };

async function enviarLicitacion() {
  const c = S.crear;
  if (c?.estado !== 'elige') return;   // sin doble envío
  c.error = cre.validar(c);
  if (c.error) return pintarCrear(CONTROL[c.error.campo]);
  c.estado = 'enviando';
  ir('crear');
  enfocarTitulo();
  let r;
  try {
    r = c.copia ? await api.copiarLicitacion(ID, cre.cuerpoCopia(c, origenCopia()))
      : await api.crearLicitacion({ nombre: sub.limpio(c.nombre), obra: sub.limpio(c.obra), region: c.region }, c.itemizado);
  } catch (e) {
    console.error(e);
    if (S.crear !== c) return muelle();
    const texto = e?.status === 429 && !e.detalle ? 'Se crearon demasiadas licitaciones seguidas. Espera un minuto y vuelve a intentarlo.' : textoError(e);
    Object.assign(c, { estado: 'elige', error: { campo: null, texto } });
    ir('crear');
    E.querySelector('#cForm [type=submit]')?.focus();
    return;
  }
  abrirLicitacion(r.id);
}

/* Como al elegirla en la cabecera: su enlace (se conservan los demás parámetros) y todo parte de cero. null: sin ?licitacion=. */
function abrirLicitacion(id) {
  const u = new URL(location.href);
  if (id) u.searchParams.set('licitacion', id); else u.searchParams.delete('licitacion');
  location.assign(u.href);
}

/* Sin cotizaciones (una licitación recién creada): Uni invita a sumar la primera. Si ya llegó, se sigue de largo. */
function escenaPrimera(nueva) {
  if (!S.lic || S.lic.n_cotizaciones) return ir(siguiente(null));
  const c = integrante('uni');
  fondo(c);
  E.innerHTML = ladoHTML(c) + cre.primera(S.lic, S.licitaciones?.find(l => l.id === ID) || null, ban.pendientes(S.porAsignar) + borrarSlot(),
    { recibe: inv.recibe(S.lic), extra: inv.entrada(S.lic) });
  if (nueva) arriba();
  vivir();
  muelle();
}

/* Borrar: solo en una creada desde la web, al final de la escena vacía y de la de Dell. La confirmación es en dos pasos,
   en el mismo lugar; al borrar se vuelve a la primera licitación demo. */
const borrarSlot = () => creada() ? `<div id="borrarP">${cre.borrarHTML(S.borrar, S.lic?.nombre)}</div>` : '';

function pintarBorrar(foco) {
  const slot = $('borrarP');
  if (!slot) return;
  slot.innerHTML = cre.borrarHTML(S.borrar, S.lic?.nombre);
  if (foco) E.querySelector(`[data-accion="${foco}"]`)?.focus();
}

async function borrarLicitacion() {
  if (S.borrar?.estado !== 'confirma') return;
  const b = S.borrar = { estado: 'borrando' };
  pintarBorrar();
  try {
    await api.borrarLicitacion(ID);
  } catch (e) {
    if (e?.status !== 404) {   // 404: ya no estaba; se sigue igual
      console.error(e);
      if (S.borrar !== b) return;
      S.borrar = { estado: 'confirma', error: `No pude borrarla. ${textoError(e)}` };
      return pintarBorrar('borrar-si');
    }
  }
  abrirLicitacion(S.licitaciones?.find(l => l.demo)?.id || null);
}

/* ---------- histórico de la empresa (Billi: precios pagados; Archi: proveedores) ---------- */

/* En el panel «¿De dónde saca esto…?» de Billi y Archi: con qué memoria trabaja hoy y la entrada para cargar la suya. */
function memoriaHTML(c) {
  const t = hi.TIPO[c.id];
  if (!t) return '';
  const hoy = memoriaTxt(c.id, S.memoria);
  const entra = S.listo && S.vista !== 'historico' ? hi.entrada(t) : '';
  return hoy || entra ? `<div><b>Tu memoria hoy</b>${esc(hoy)}${hoy && entra ? ' ' : ''}${entra}</div>` : '';
}

/* Junto a «De dónde lo saqué» de Billi y Archi: si su evidencia es de demostración o la cargó la empresa. */
function origenHTML(h) {
  const t = origenDe(h, S.memoria, S.lic?.region);
  return t ? `<div class="fu">${esc(t)}</div>` : '';
}

function escenaHistorico(nueva) {
  const s = S.historico;
  if (!s) return ir(siguiente(null));
  const c = integrante(hi.QUIEN[s.tipo]);
  fondo(c);
  const dice = s.estado === 'enviando' ? hi.leyendo(s)
    : s.estado === 'listo' ? hi.resultado(s, S.memoria)
    : s.estado === 'borrado' ? hi.borrado(s) : hi.formulario(s, S.memoria);
  const e = s.estado === 'enviando' ? 'trabaja' : s.estado === 'elige' ? 'espera' : 'listo';
  E.innerHTML = ladoHTML(c, 'subir', e) + dice;
  if (nueva) arriba();
  vivir();
  muelle();
}

/* Solo el formulario o solo el bloque de volver a la demo, sin repetir la entrada de la escena. */
function pintarHistForm(foco) {
  const f = $('hForm');
  if (!f || S.vista !== 'historico') return;
  f.innerHTML = hi.campos(S.historico);
  if (foco) $(foco)?.focus();
}
function pintarVolverDemo(foco) {
  const b = $('hBorrar');
  if (!b || S.vista !== 'historico') return;
  b.innerHTML = hi.borrar(S.historico, S.memoria);
  if (foco) b.querySelector(foco)?.focus();
  muelle();   // mientras borra, nada se repite ni se suma
}

function abrirHistorico(tipo) {
  if (!S.listo || subiendo() || !hi.QUIEN[tipo]) return;
  if (S.historico?.tipo !== tipo || S.historico.estado !== 'elige')
    S.historico = { tipo, volver: S.vista === 'historico' ? S.historico?.volver : S.vista, archivo: null, modo: 'sumar',
      estado: 'elige', error: null, borrar: null };
  ir('historico');
  enfocarTitulo();
}

/* El primero de Dell con el criterio a la vista, para contar si cambió su recomendación; null si no se pudo. */
const primeroDell = () => api.getRanking(ID, S.preset)
  .then(r => r.oferentes.find(o => o.posicion === 1)?.oferente ?? null, () => null);

/* Tras cargar o borrar: la licitación, sus hallazgos (las decisiones vienen en su estado), el ranking y la memoria,
   de nuevo. antes: ids de los hallazgos que había. Devuelve {cambios, primero}; cambios null si no se pudo releer. */
async function releer(antes, dellAntes) {
  const memoria = api.historico().then(m => { S.memoria = m; }, e => console.warn('Sin el resumen del histórico:', e));
  try {
    const [lic, hs, dell] = await Promise.all([api.getLicitacion(ID), api.getHallazgos(ID), primeroDell()]);
    await memoria;
    S.lic = lic;
    S.adj = lic.adjudicacion?.oferente || null;
    S.hallazgos = hs;
    const nuevos = hs.filter(h => !antes.has(h.id)), pend = nuevos.filter(h => h.estado === 'pendiente');
    return { cambios: { nuevos: nuevos.length, pend: pend.length, fuera: [...antes].filter(id => !porId(id)).length, dellAntes, dell },
      primero: pend[0]?.id || null };
  } catch (e) {
    await memoria;
    console.warn('Cambié el histórico, pero no pude releer la licitación:', e);
    return { cambios: null, primero: null };
  }
}

async function enviarHistorico() {
  const s = S.historico;
  if (s?.estado !== 'elige' || subiendo()) return;   // sin doble envío, ni mientras vuelve a la demo
  const mal = hi.errorArchivo(s.archivo);
  if (mal) { s.error = { campo: 'archivo', texto: mal }; return pintarHistForm('hArchivo'); }
  const quien = hi.QUIEN[s.tipo], antes = new Set(S.hallazgos.map(h => h.id));
  Object.assign(s, { estado: 'enviando', error: null, borrar: null, borrarError: null });
  S.estados[quien] = 'trabaja';
  ir('historico');
  enfocarTitulo();
  const dellAntes = await primeroDell();
  let r = null, fallo = null, releido = null;
  try {
    r = await api.cargarHistorico(s.tipo, s.archivo, s.modo);
    releido = await releer(antes, dellAntes);
  } catch (e) { fallo = e; }
  S.estados[quien] = 'listo';
  if (S.historico !== s) return muelle();
  if (fallo) {
    console.error(fallo);
    Object.assign(s, { estado: 'elige', error: { campo: null, texto: textoError(fallo), dudosas: fallo.datos?.filas_dudosas || null } });
    ir('historico');
    E.querySelector('#hForm [type=submit]')?.focus();
    return;
  }
  Object.assign(s, { estado: 'listo', r, ...releido });
  ir('historico');
  enfocarTitulo();
}

async function volverADemo() {
  const s = S.historico;
  if (s?.borrar !== 'confirma' || subiendo()) return;
  const antes = new Set(S.hallazgos.map(h => h.id));
  Object.assign(s, { borrar: 'borrando', borrarError: null });
  pintarVolverDemo();
  const dellAntes = await primeroDell();
  let rb = null, fallo = null, releido = null;
  try {
    rb = await api.borrarHistorico();
    releido = await releer(antes, dellAntes);
  } catch (e) { fallo = e; }
  if (S.historico !== s) return muelle();
  if (fallo) {
    console.error(fallo);
    Object.assign(s, { borrar: 'confirma', borrarError: textoError(fallo) });
    return pintarVolverDemo('[data-accion=borrar-hist-si]');
  }
  Object.assign(s, { estado: 'borrado', rb, borrar: null, archivo: null, error: null, ...releido });
  ir('historico');
  enfocarTitulo();
}

E.addEventListener('click', e => {
  const b = e.target.closest('[data-accion]');
  if (!b || b.disabled) return;
  const s = S.historico;
  switch (b.dataset.accion) {
    case 'historico': abrirHistorico(b.dataset.t); break;
    case 'modo-hist':
      if (s?.estado === 'elige' && s.modo !== b.dataset.m) { s.modo = b.dataset.m; pintarHistForm(`hModo-${s.modo}`); }
      break;
    case 'salir-hist': if (!subiendo()) ir(s?.volver ?? siguiente(null)); break;
    case 'ver-nuevo-hist': if (s?.primero) { ir(s.primero); enfocarTitulo(); } break;
    case 'borrar-hist': if (s && !subiendo()) { s.borrar = 'confirma'; pintarVolverDemo('[data-accion=borrar-hist-no]'); } break;
    case 'borrar-hist-no': if (s?.borrar === 'confirma') { Object.assign(s, { borrar: null, borrarError: null }); pintarVolverDemo('[data-accion=borrar-hist]'); } break;
    case 'borrar-hist-si': volverADemo(); break;
  }
});
/* El archivo del histórico: su propio data-accion, como el itemizado de crear.js. */
function elegirArchivoHist(f) {
  const s = S.historico;
  if (!f || s?.estado !== 'elige') return;
  const mal = hi.errorArchivo(f);
  s.archivo = mal ? null : f;
  s.error = mal ? { campo: 'archivo', texto: mal } : null;
  pintarHistForm('hArchivo');
}
E.addEventListener('change', e => { if (e.target.dataset.accion === 'archivo-historico') elegirArchivoHist(e.target.files?.[0]); });
E.addEventListener('submit', e => {
  if (e.target.dataset.accion !== 'cargar-hist') return;
  e.preventDefault();
  enviarHistorico();
});

/* ---------- el presupuesto del estudio (Billi) y la copia de la licitación (Archi) ---------- */

/* Las entradas de los paneles: después de la llegada, fuera de sus escenas y sin nada subiéndose. */
const entraPpto = () => S.listo && !subiendo() && S.vista !== 'presupuesto' && S.vista !== 'respaldo';

/* GET …/presupuesto en cada llegada (reiniciar borra lo cargado). Si llega con una escena que lo usa ya pintada (un hallazgo
   de Billi, su escena vacía o Dell), se vuelve a pintar. Si falla, o en modo ejemplo (null), Billi y Dell no lo nombran. */
async function cargarPresupuesto(ronda) {
  let p;
  try { p = await api.presupuesto(ID); } catch (e) { console.warn('Sin el presupuesto del estudio:', e); return; }
  if (ronda !== S.ronda) return;
  S.presupuesto = p;
  if (S.listo && (actual() === 'billi' && (porId(S.vista) || String(S.vista).startsWith('vacio:')) || S.vista === 'dell')) ir(S.vista);
}

function escenaPresupuesto(nueva) {
  const k = S.ppto;
  if (!k) return ir(siguiente(null));
  const c = integrante('billi');
  fondo(c);
  const dice = k.estado === 'enviando' ? pre.leyendo(k) : k.estado === 'listo' ? pre.resultado(k)
    : k.estado === 'quitado' ? pre.quitado(S.presupuesto) : pre.formulario(k, S.presupuesto);
  E.innerHTML = ladoHTML(c, 'subir', k.estado === 'enviando' || k.quitar === 'quitando' ? 'trabaja' : ['listo', 'quitado'].includes(k.estado) ? 'listo' : 'espera') + dice;
  if (nueva) arriba();
  vivir();
  muelle();
}

/* Solo el formulario o solo el bloque de quitar, sin repetir la escena. foco: selector del control que queda enfocado. */
function pintarPpto(foco) {
  const f = $('pForm');
  if (!f || S.vista !== 'presupuesto') return;
  f.innerHTML = pre.campos(S.ppto, S.presupuesto);
  if (foco) f.querySelector(foco)?.focus();
}
function pintarQuitar(foco) {
  const q = $('pQuitar');
  if (!q || S.vista !== 'presupuesto') return;
  q.innerHTML = pre.quitar(S.ppto, S.presupuesto);
  if (foco) q.querySelector(foco)?.focus();
  muelle();   // mientras quita, nada se repite ni se suma
}

function abrirPresupuesto() {
  if (!S.listo || subiendo() || !S.presupuesto) return;
  S.ppto = { volver: S.vista === 'presupuesto' ? S.ppto?.volver : S.vista, archivo: null, estado: 'elige', error: null, quitar: null };
  ir('presupuesto');
  enfocarTitulo();
}

function elegirPpto(f) {
  const k = S.ppto;
  if (!f || !['elige', 'confirma'].includes(k?.estado)) return;
  const mal = pre.errorArchivo(f);
  Object.assign(k, { archivo: mal ? null : f, estado: 'elige', error: mal ? { campo: 'archivo', texto: mal } : null });
  pintarPpto('#pArchivo');
}

/* Leer la planilla. Con un presupuesto ya cargado, el primer envío pregunta (reemplazarlo) y el segundo lo hace. */
async function enviarPpto() {
  const k = S.ppto;
  if (!['elige', 'confirma'].includes(k?.estado) || subiendo()) return;
  const mal = pre.errorArchivo(k.archivo);
  if (mal) { Object.assign(k, { estado: 'elige', error: { campo: 'archivo', texto: mal } }); return pintarPpto('#pArchivo'); }
  const reemplazo = pre.cargado(S.presupuesto);
  if (reemplazo && k.estado === 'elige') {
    Object.assign(k, { estado: 'confirma', error: null, quitar: null });
    pintarQuitar();
    return pintarPpto('[data-accion=presupuesto-no]');
  }
  Object.assign(k, { estado: 'enviando', error: null, quitar: null, reemplazo });
  S.estados.billi = 'trabaja';
  ir('presupuesto');
  enfocarTitulo();
  let r = null, fallo = null;
  try { r = await api.cargarPresupuesto(ID, k.archivo); } catch (e) { fallo = e; }
  S.estados.billi = 'listo';
  if (!fallo) { S.presupuesto = r; alDia(); }
  if (S.ppto !== k) return muelle();
  if (fallo) {
    console.error(fallo);
    const texto = fallo?.status === 429 && !fallo.detalle ? 'Se cargaron demasiados presupuestos seguidos. Espera un minuto y vuelve a intentarlo.' : textoError(fallo);
    Object.assign(k, { estado: 'elige', error: { campo: null, texto } });
    ir('presupuesto');
    E.querySelector('#pForm [type=submit]')?.focus();
    return;
  }
  Object.assign(k, { estado: 'listo', r });
  ir('presupuesto');
  enfocarTitulo();
}

async function quitarPpto() {
  const k = S.ppto;
  if (k?.quitar !== 'confirma' || subiendo()) return;
  Object.assign(k, { quitar: 'quitando', quitarError: null });
  pintarQuitar();
  let r = null, fallo = null;
  try { r = await api.quitarPresupuesto(ID); } catch (e) { fallo = e; }
  if (!fallo) { S.presupuesto = r; alDia(); }
  if (S.ppto !== k) return muelle();
  if (fallo) {
    console.error(fallo);
    Object.assign(k, { quitar: 'confirma', quitarError: `No pude quitarlo. ${textoError(fallo)}` });
    return pintarQuitar('[data-accion=quitar-presupuesto-si]');
  }
  Object.assign(k, { estado: 'quitado', quitar: null, archivo: null });
  ir('presupuesto');
  enfocarTitulo();
}

/* ---- recuperar una copia (Archi) ---- */

const ctxRespaldo = () => ({ id: ID, existe: !!S.respaldo?.info && !!S.licitaciones?.some(l => l.id === S.respaldo.info.id) });

function escenaRespaldo(nueva) {
  const k = S.respaldo;
  if (!k) return ir(siguiente(null));
  const c = integrante('archi');
  fondo(c);
  const dice = k.estado === 'enviando' ? rsp.recuperando(k) : k.estado === 'listo' ? rsp.resultado(k) : rsp.formulario(k, ctxRespaldo());
  E.innerHTML = ladoHTML(c, 'subir', k.estado === 'enviando' ? 'trabaja' : k.estado === 'listo' ? 'listo' : 'espera') + dice;
  if (nueva) arriba();
  vivir();
  muelle();
}

function pintarRespaldo(foco) {
  const f = $('rpForm');
  if (!f || S.vista !== 'respaldo') return;
  f.innerHTML = rsp.campos(S.respaldo, ctxRespaldo());
  if (foco) f.querySelector(foco)?.focus();
}

function abrirRespaldo() {
  if (!S.listo || subiendo() || !api.respaldo(ID)) return;
  S.respaldo = { volver: S.vista === 'respaldo' ? S.respaldo?.volver : S.vista, archivo: null, datos: null, info: null, estado: 'elige', error: null };
  ir('respaldo');
  enfocarTitulo();
}

/* El archivo se lee aquí: si no es una copia de NextBrick, se dice sin enviar nada. */
async function elegirCopia(f) {
  const k = S.respaldo;
  if (!f || !['elige', 'confirma'].includes(k?.estado)) return;
  let mal = rsp.errorArchivo(f), leida = null;
  if (!mal) {
    try { leida = rsp.leer(await f.text()); } catch { leida = { error: 'No pude leer este archivo.' }; }
    mal = leida.error || null;
  }
  if (S.respaldo !== k) return;
  Object.assign(k, { archivo: mal ? null : f, datos: leida?.datos || null, info: leida?.info || null, estado: 'elige',
    error: mal ? { campo: 'archivo', texto: mal } : null });
  pintarRespaldo('#rpArchivo');
}

/* Dos pasos: «Recuperar la copia» dice qué va a pasar; «Sí, recuperarla» lo hace. */
async function enviarCopia() {
  const k = S.respaldo;
  if (!['elige', 'confirma'].includes(k?.estado) || subiendo()) return;
  if (!k.datos) { Object.assign(k, { estado: 'elige', error: { campo: 'archivo', texto: rsp.errorArchivo(null) } }); return pintarRespaldo('#rpArchivo'); }
  if (k.estado === 'elige') { Object.assign(k, { estado: 'confirma', error: null }); return pintarRespaldo('[data-accion=respaldo-no]'); }
  k.estado = 'enviando';
  S.estados.archi = 'trabaja';
  ir('respaldo');
  enfocarTitulo();
  let r = null, fallo = null;
  try { r = await api.restaurarRespaldo(k.datos, k.info.demo); } catch (e) { fallo = e; }
  S.estados.archi = 'listo';
  if (S.respaldo !== k) return muelle();
  if (fallo) {
    console.error(fallo);
    const texto = fallo?.status === 429 && !fallo.detalle ? 'Se recuperaron demasiadas copias seguidas. Espera un minuto y vuelve a intentarlo.' : textoError(fallo);
    Object.assign(k, { estado: 'elige', error: { campo: null, texto } });
    ir('respaldo');
    E.querySelector('#rpForm [type=submit]')?.focus();
    return;
  }
  Object.assign(k, { estado: 'listo', r });
  ir('respaldo');
  enfocarTitulo();
}

E.addEventListener('click', e => {
  const b = e.target.closest('[data-accion]');
  if (!b || b.disabled) return;
  const k = S.ppto, c = S.respaldo;
  switch (b.dataset.accion) {
    case 'presupuesto': abrirPresupuesto(); break;
    case 'presupuesto-no': if (k?.estado === 'confirma') { k.estado = 'elige'; pintarPpto('[type=submit]'); pintarQuitar(); } break;
    case 'salir-presupuesto': if (!subiendo()) { ir(k?.volver ?? siguiente(null)); if (!['dell', 'cady'].includes(S.vista)) enfocarTitulo(); } break;
    case 'quitar-presupuesto': if (k && !subiendo()) { Object.assign(k, { quitar: 'confirma', quitarError: null }); if (k.estado === 'confirma') { k.estado = 'elige'; pintarPpto(); } pintarQuitar('[data-accion=quitar-presupuesto-no]'); } break;
    case 'quitar-presupuesto-no': if (k?.quitar === 'confirma') { Object.assign(k, { quitar: null, quitarError: null }); pintarQuitar('[data-accion=quitar-presupuesto]'); } break;
    case 'quitar-presupuesto-si': quitarPpto(); break;
    case 'respaldo': abrirRespaldo(); break;
    case 'respaldo-no': if (c?.estado === 'confirma') { c.estado = 'elige'; pintarRespaldo('[type=submit]'); } break;
    case 'salir-respaldo': if (!subiendo()) { ir(c?.volver ?? siguiente(null)); if (!['dell', 'cady'].includes(S.vista)) enfocarTitulo(); } break;
    case 'abrir-respaldo': if (c?.r) abrirLicitacion(c.r.id); break;   // la licitación cambió entera: se abre de cero
  }
});
E.addEventListener('change', e => {
  if (e.target.dataset.accion === 'archivo-presupuesto') elegirPpto(e.target.files?.[0]);
  if (e.target.dataset.accion === 'archivo-respaldo') elegirCopia(e.target.files?.[0]);
});
E.addEventListener('submit', e => {
  const a = e.target.dataset.accion;
  if (a !== 'cargar-presupuesto' && a !== 'recuperar-respaldo') return;
  e.preventDefault();
  (a === 'cargar-presupuesto' ? enviarPpto : enviarCopia)();
});

/* El resumen del histórico: dice con qué memoria trabajan Billi y Archi y de dónde viene su evidencia.
   Si llega con una escena de ellos ya pintada, esa escena se vuelve a pintar. Si falla, no se dice nada del origen. */
async function cargarMemoria() {
  try {
    S.memoria = await api.historico();
  } catch (e) {
    console.warn('Sin el resumen del histórico:', e);
    return;
  }
  const c = actual();
  if (S.listo && (c === 'billi' || c === 'archi') && (porId(S.vista) || String(S.vista).startsWith('vacio:'))) ir(S.vista);
}

/* ---------- las partidas que conoce Uni y enseñarle un sinónimo (js/catalogo.js) ---------- */

/* Desde el panel de Uni, después de la llegada. En modo ejemplo no hay catálogo (el panel no lo ofrece). Volver: a donde
   estaba antes de la otra escena de Uni, si se pasó de una a otra. */
const volverDeUni = () => (S.vista === 'catalogo' ? S.catalogo?.volver : S.vista === 'ensenar' ? S.ensenar?.volver : S.vista);

function abrirCatalogo() {
  if (!S.listo || subiendo() || api.MOCK) return;
  if (S.vista !== 'catalogo') S.catalogo = { volver: volverDeUni(), estado: 'cargando', partidas: [], q: '', editar: null, quitar: null, nueva: null, aviso: null };
  ir('catalogo');
  enfocarTitulo();
  if (S.catalogo.estado === 'cargando') cargarCatalogo();
}

/* Se vuelve a pintar entera solo al entrar, al llegar el catálogo o si llega la corrida del agente: el foco vuelve al control que lo tenía. */
function escenaCatalogo(nueva) {
  const k = S.catalogo;
  if (!k) return ir(siguiente(null));
  const foco = document.activeElement?.id;
  fondo(integrante('uni'));
  E.innerHTML = ladoHTML(integrante('uni'), 'subir', k.estado === 'cargando' ? 'trabaja' : 'espera') + cat.escena(k, api.autor());
  if (!nueva && foco) $(foco)?.focus({ preventScroll: true });
  if (nueva) arriba();
  vivir();
  muelle();
}

async function cargarCatalogo() {
  const k = S.catalogo;
  let r = null, fallo = null;
  try { r = await api.catalogo(); } catch (e) { fallo = e; console.error(e); }
  if (S.catalogo !== k) return;
  Object.assign(k, fallo ? { estado: 'error', fallo }
    : { estado: 'listo', partidas: r.partidas, especialidades: r.especialidades, unidades: r.unidades_validas, persistencia: r.persistencia });
  if (S.vista !== 'catalogo') return;
  ir('catalogo');
  enfocarTitulo();
}

/* Un control de la fila de una partida (la búsqueda por data-codigo no pasa el código por un selector CSS). */
const enFila = (codigo, sel) => [...E.querySelectorAll('#ptLista li')].find(li => li.dataset.codigo === codigo)?.querySelector(sel) || null;

/* Solo el título, la lista y el bloque de agregar: la búsqueda no se toca. foco: el elemento (o una función que lo da). */
function pintarCatalogo(foco) {
  const k = S.catalogo;
  if (S.vista !== 'catalogo' || !k || !$('ptLista')) return;
  $('ptT').textContent = cat.titulo(k);
  $('ptLista').innerHTML = cat.lista(k, api.autor());
  $('ptNuevaP').innerHTML = cat.nueva(k);
  const el = typeof foco === 'function' ? foco() : typeof foco === 'string' ? $(foco) : null;
  el?.focus();
  return el;
}

/* El detail de la API; si dice dónde se usa la partida (409), también eso en palabras. */
const textoPartida = e => [textoError(e), e?.status === 409 ? cat.usosTxt(e.datos?.usos) : ''].filter(Boolean).join(' ');

async function guardarPartida() {
  const k = S.catalogo, f = k?.editar;
  if (f?.estado !== 'elige') return;   // sin doble envío
  const p = k.partidas.find(x => x.codigo === f.codigo);
  f.error = cat.validarEdicion(f, p);
  if (f.error) return pintarCatalogo(cat.CONTROL.editar[f.error.campo]);
  const c = cat.cambios(f, p);
  if (!Object.keys(c).length) { k.editar = null; return pintarCatalogo(() => enFila(p.codigo, '[data-accion=pt-corregir]')); }
  f.estado = 'guardando';
  pintarCatalogo();
  let r;
  try {
    r = await api.corregirPartida(p.codigo, c);
  } catch (e) {
    console.error(e);
    if (S.catalogo !== k) return;
    const campo = c.unidad && (e?.status === 403 || e?.status === 409) ? 'unidad' : e?.status === 422 && /nombre/i.test(e.detalle || '') ? 'nombre' : null;
    Object.assign(f, { estado: 'elige', error: { campo, texto: textoPartida(e) } });
    return pintarCatalogo(campo ? cat.CONTROL.editar[campo] : () => E.querySelector('.pt-form [type=submit]'));
  }
  if (S.catalogo !== k) return;
  Object.assign(p, r);
  Object.assign(k, { editar: null, aviso: { codigo: p.codigo, texto: cat.corregidaTxt(c, p) } });
  pintarCatalogo(() => enFila(p.codigo, '.pt-dijo'));
}

/* Quitar, en dos pasos. La fila queda diciendo que se quitó (sin botones). Un 404: ya no estaba; se da por quitada. */
async function quitarPartida() {
  const k = S.catalogo, q = k?.quitar;
  if (q?.estado !== 'confirma') return;
  const p = k.partidas.find(x => x.codigo === q.codigo);
  Object.assign(q, { estado: 'quitando', error: null });
  pintarCatalogo();
  try {
    await api.quitarPartida(p.codigo);
  } catch (e) {
    if (e?.status !== 404) {
      console.error(e);
      if (S.catalogo !== k) return;
      Object.assign(q, { estado: 'confirma', error: `No pude quitarla. ${textoPartida(e)}` });
      return pintarCatalogo(() => enFila(p.codigo, '[data-accion=pt-quitar-no]'));
    }
  }
  S.sinonimos = null;   // con la partida se olvidaron sus sinónimos: el panel los vuelve a pedir
  if (S.catalogo !== k) return;
  p.quitada = true;
  k.quitar = null;
  pintarCatalogo(() => enFila(p.codigo, '[role=status]'));
}

async function agregarPartida() {
  const k = S.catalogo, f = k?.nueva;
  if (f?.estado !== 'elige') return;   // sin doble envío
  f.error = cat.validarNueva(f);
  if (f.error) return pintarCatalogo(cat.CONTROL.nueva[f.error.campo]);
  f.estado = 'guardando';
  pintarCatalogo();
  let r;
  try {
    r = await api.agregarPartida(cat.cuerpoNueva(f));
  } catch (e) {
    console.error(e);
    if (S.catalogo !== k) return;
    const d = e?.status === 422 ? e.detalle || '' : '';
    const campo = /unidad/i.test(d) ? 'unidad' : /especialidad/i.test(d) ? (f.familia === '+otra' ? 'otra' : 'familia') : /nombre/i.test(d) ? 'nombre' : null;
    Object.assign(f, { estado: 'elige', error: { campo, texto: textoPartida(e) } });
    return pintarCatalogo(campo ? cat.CONTROL.nueva[campo] : () => E.querySelector('#ptNueva [type=submit]'));
  }
  if (S.catalogo !== k) return;
  k.partidas.push(r);
  if (!k.especialidades?.includes(r.especialidad)) k.especialidades = [...(k.especialidades || []), r.especialidad];
  Object.assign(k, { nueva: null, q: '', aviso: { codigo: r.codigo, texto: cat.agregadaTxt(r) } });
  if ($('ptBuscar')) $('ptBuscar').value = '';   // sin la búsqueda, para que se vea la nueva
  pintarCatalogo(() => enFila(r.codigo, '.pt-dijo'))?.scrollIntoView?.({ block: 'center' });
}

function abrirEnsenar() {
  if (!S.listo || subiendo() || api.MOCK) return;
  if (S.vista !== 'ensenar') S.ensenar = { volver: volverDeUni(), estado: 'cargando', partidas: [], dicc: {}, texto: '', codigo: '', error: null };
  ir('ensenar');
  enfocarTitulo();
  if (S.ensenar.estado === 'cargando') cargarEnsenar();
}

function escenaEnsenar(nueva) {
  const s = S.ensenar;
  if (!s) return ir(siguiente(null));
  const foco = document.activeElement?.id;
  fondo(integrante('uni'));
  E.innerHTML = ladoHTML(integrante('uni'), 'subir', s.estado === 'cargando' || s.estado === 'enviando' ? 'trabaja' : s.estado === 'listo' ? 'listo' : 'espera')
    + cat.escenaSinonimo(s);
  if (!nueva && foco) $(foco)?.focus({ preventScroll: true });
  if (nueva) arriba();
  vivir();
  muelle();
}

/* Las partidas para el selector y lo que ya reconoce (para decir si el texto llevaba a otra partida). Sin /sinonimos, igual. */
async function cargarEnsenar() {
  const s = S.ensenar;
  let r = null, sin = null, fallo = null;
  try {
    [r, sin] = await Promise.all([api.catalogo(), api.sinonimos().catch(e => { console.warn('Sin los sinónimos de Uni:', e); return null; })]);
  } catch (e) { fallo = e; console.error(e); }
  if (S.ensenar !== s) return;
  const dicc = Object.fromEntries([...(sin?.catalogo || []), ...(sin?.aprendidos || [])].map(x => [x.texto_normalizado, x.codigo]));
  Object.assign(s, fallo ? { estado: 'error', fallo } : { estado: 'elige', partidas: r.partidas, dicc });
  if (S.vista !== 'ensenar') return;
  ir('ensenar');
  if (s.estado === 'elige') $('snTexto')?.focus(); else enfocarTitulo();
}

/* Solo el formulario, sin repetir la entrada de la escena. foco: id del control que queda enfocado. */
function pintarSinonimo(foco) {
  const f = $('snForm');
  if (!f || S.vista !== 'ensenar') return;
  f.innerHTML = cat.camposSinonimo(S.ensenar);
  if (foco) $(foco)?.focus();
}

async function enviarSinonimo() {
  const s = S.ensenar;
  if (s?.estado !== 'elige') return;   // sin doble envío
  s.error = cat.validarSinonimo(s);
  if (s.error) return pintarSinonimo(cat.CONTROL_SIN[s.error.campo]);
  s.estado = 'enviando';
  pintarSinonimo();
  let r;
  try {
    r = await api.ensenarSinonimo(sub.limpio(s.texto), s.codigo);
  } catch (e) {
    console.error(e);
    if (S.ensenar !== s) return;
    const d = e?.status === 422 ? e.detalle || '' : '';
    const campo = /texto/i.test(d) ? 'texto' : /c[oó]digo/i.test(d) ? 'partida' : null;
    Object.assign(s, { estado: 'elige', error: { campo, texto: textoError(e) } });
    pintarSinonimo(campo ? cat.CONTROL_SIN[campo] : null);
    if (!campo) E.querySelector('#snForm [type=submit]')?.focus();
    return;
  }
  S.sinonimos = null;   // lo aprendido cambió: el panel de Uni lo vuelve a pedir
  if (S.ensenar !== s) return;
  Object.assign(s, { estado: 'listo', r, antes: s.dicc[r.texto_normalizado] || null });
  s.dicc[r.texto_normalizado] = r.codigo;
  ir('ensenar');
  arriba();   // del formulario a lo aprendido: se lee desde arriba
  enfocarTitulo();
}

/* Lo escrito se guarda al escribir (y se le quita el aviso de ese campo); la búsqueda vuelve a pintar solo la lista. */
const quitarAviso = (t, id) => { $(id)?.remove(); t.removeAttribute('aria-invalid'); t.removeAttribute('aria-describedby'); };
E.addEventListener('input', e => {
  const t = e.target, k = S.catalogo, s = S.ensenar;
  if (t.dataset.accion === 'pt-campo' && k) {
    const [de, campo] = t.dataset.f.split('.');
    if (!campo) { k.q = t.value; k.aviso = null; pintarCatalogo(); return; }
    const f = k[de];
    if (!f) return;
    f[campo] = t.value;
    if (f.error?.campo === campo) { f.error = null; quitarAviso(t, `pt-${de === 'editar' ? 'ed' : 'nv'}-${campo}-aviso`); }
  }
  if (t.dataset.accion === 'sn-campo' && s?.estado === 'elige') {
    s.texto = t.value;
    if (s.error?.campo === 'texto') { s.error = null; quitarAviso(t, 'sn-texto-aviso'); }
  }
});
/* Los selectores (unidad, familia, partida): al elegir. La familia «Otra…» abre su campo. */
E.addEventListener('change', e => {
  const t = e.target, k = S.catalogo, s = S.ensenar, v = t.dataset.valor;
  const campo = { 'pt-unidad-ed': ['editar', 'unidad'], 'pt-unidad-nv': ['nueva', 'unidad'], 'pt-familia-nv': ['nueva', 'familia'] }[t.dataset.accion];
  if (campo && k?.[campo[0]]) {
    const f = k[campo[0]], otra = campo[1] === 'familia' && (v === '+otra') !== (f.familia === '+otra');
    f[campo[1]] = v;
    const limpia = f.error?.campo === campo[1] || (otra && f.error?.campo === 'otra');
    if (limpia) f.error = null;
    if (limpia || otra) pintarCatalogo(t.id);
  }
  if (t.dataset.accion === 'sn-partida' && s?.estado === 'elige') {
    s.codigo = v;
    if (s.error?.campo === 'partida') { s.error = null; pintarSinonimo('snPartida'); }
  }
});
E.addEventListener('submit', e => {
  const a = e.target.dataset.accion;
  if (a !== 'pt-editar' && a !== 'pt-nueva' && a !== 'sn-ensenar') return;
  e.preventDefault();
  if (a === 'pt-editar') guardarPartida();
  else if (a === 'pt-nueva') agregarPartida();
  else enviarSinonimo();
});
E.addEventListener('click', e => {
  const b = e.target.closest('[data-accion]');
  if (!b || b.disabled) return;
  const k = S.catalogo, s = S.ensenar, c = b.dataset.codigo, p = k?.partidas.find(x => x.codigo === c);
  switch (b.dataset.accion) {
    case 'catalogo': abrirCatalogo(); break;
    case 'ensenar': abrirEnsenar(); break;
    case 'pt-reintentar': if (k) { Object.assign(k, { estado: 'cargando', fallo: null }); ir('catalogo'); cargarCatalogo(); } break;
    case 'pt-corregir':
      if (p) { Object.assign(k, { editar: { codigo: c, nombre: p.nombre, unidad: p.unidad, estado: 'elige', error: null }, aviso: null }); pintarCatalogo('ptEdNombre'); }
      break;
    case 'pt-cancelar': if (k?.editar) { const cc = k.editar.codigo; k.editar = null; pintarCatalogo(() => enFila(cc, '[data-accion=pt-corregir]')); } break;
    case 'pt-quitar': if (p) { Object.assign(k, { quitar: { codigo: c, estado: 'confirma', error: null }, aviso: null }); pintarCatalogo(() => enFila(c, '[data-accion=pt-quitar-no]')); } break;
    case 'pt-quitar-no': if (k?.quitar) { k.quitar = null; pintarCatalogo(() => enFila(c, '[data-accion=pt-quitar]')); } break;
    case 'pt-quitar-si': quitarPartida(); break;
    case 'pt-agregar':
      if (k) {
        Object.assign(k, { nueva: { nombre: cat.grupos(k).length ? '' : sub.limpio(k.q), unidad: '', familia: '', otra: '', estado: 'elige', error: null }, aviso: null });
        pintarCatalogo('ptNvNombre')?.scrollIntoView?.({ block: 'center' });
      }
      break;
    case 'pt-agregar-no': if (k) { k.nueva = null; pintarCatalogo(() => E.querySelector('[data-accion=pt-agregar]')); } break;
    case 'salir-catalogo': ir(k?.volver ?? siguiente(null)); if (S.vista !== 'dell' && S.vista !== 'cady') enfocarTitulo(); break;
    case 'sn-reintentar': if (s) { Object.assign(s, { estado: 'cargando', fallo: null }); ir('ensenar'); cargarEnsenar(); } break;
    case 'sn-otro': if (s) { Object.assign(s, { estado: 'elige', texto: '', codigo: '', error: null, r: null, antes: null }); ir('ensenar'); $('snTexto')?.focus(); } break;
    case 'salir-ensenar': if (s?.estado !== 'enviando') { ir(s?.volver ?? siguiente(null)); if (S.vista !== 'dell' && S.vista !== 'cady') enfocarTitulo(); } break;
  }
});

/* ---------- lo que llega por correo (Uni) ---------- */

/* Las licitaciones a las que se puede asignar un correo: las de la cabecera o, si no llegaron, la abierta. */
const ctxBandeja = () => ({ id: ID, mock: api.MOCK,
  licitaciones: S.licitaciones || (S.lic ? [{ id: ID, nombre: S.lic.nombre, obra: S.lic.obra }] : []) });

/* Cuántos correos esperan a la persona, sin abrir la bandeja: si hay, la escena vacía de Uni lo dice. Si falla, nada. */
async function cargarCorreos() {
  let cs;
  try { cs = await api.bandeja(); } catch (e) { console.warn('Sin la bandeja del correo:', e); return; }
  S.porAsignar = cs.filter(ban.esperando).length;
  if (S.porAsignar && S.listo && (S.vista === 'vacio:uni' || S.vista === 'primera')) ir(S.vista);
}

function abrirBandeja() {
  if (!S.listo || subiendo()) return;
  S.bandeja = { volver: S.vista === 'bandeja' ? S.bandeja?.volver : S.vista, correos: null, error: null, asignar: null, asignado: null };
  ir('bandeja');
  enfocarTitulo();
}

/* Se pinta de inmediato y la lista llega después, sola. */
async function escenaBandeja(pantalla, nueva) {
  const b = S.bandeja;
  if (!b) return ir(siguiente(null));
  const c = integrante('uni');
  fondo(c);
  E.innerHTML = ladoHTML(c, 'subir', b.asignar?.estado === 'enviando' ? 'trabaja' : 'espera') + ban.escena(b, ctxBandeja());
  if (nueva) arriba();
  vivir();
  muelle();
  if (b.correos || b.error) return;
  let correos = null, fallo = null;
  try { correos = await api.bandeja(); } catch (e) { fallo = e; console.error(e); }
  if (S.bandeja !== b || pantalla !== S.pantalla) return;
  Object.assign(b, { correos, error: fallo });
  if (correos) S.porAsignar = correos.filter(ban.esperando).length;
  pintarBandeja();
}

/* Solo el título y lo de abajo: no repite la entrada de la escena. foco: id del control que queda enfocado. */
function pintarBandeja(foco) {
  if (S.vista !== 'bandeja' || !$('bLista')) return;
  $('bT').textContent = ban.titulo(S.bandeja, ctxBandeja());
  $('bLista').innerHTML = ban.lista(S.bandeja, ctxBandeja());
  if (foco) $(foco)?.focus();
}

/* «Asignar» abre, en la misma línea, la licitación (la del correo si se sabe) y el oferente (el que vino o el remitente). */
function abrirAsignar(id) {
  const b = S.bandeja, c = b?.correos?.find(x => x.id === id);
  if (!c || subiendo()) return;
  Object.assign(b, { asignar: ban.asignar0(c, ctxBandeja().licitaciones), asignado: null });
  pintarBandeja(ban.control('licitacion'));
}

/* Lo procesa como una subida. Si fue a la licitación abierta, vuelve a leer la licitación, sus hallazgos y la corrida. */
async function asignarCorreo() {
  const b = S.bandeja, a = b?.asignar;
  if (a?.estado !== 'elige') return;   // sin doble envío
  a.error = ban.validar(a);
  if (a.error) return pintarBandeja(ban.control(a.error.campo));
  const aqui = a.licitacion === ID, antes = new Set(S.hallazgos.map(h => h.id));
  a.estado = 'enviando';
  S.estados.uni = 'trabaja';
  ir('bandeja');
  let r = null, fallo = null, lic = null, hs = null, corrida = null;
  try {
    r = await api.asignarCorreo(a.id, a.licitacion, sub.limpio(a.oferente));
    if (aqui && r.estado === 'procesado')
      [lic, hs, corrida] = await Promise.all([api.getLicitacion(ID), api.getHallazgos(ID), api.agente(ID).catch(() => null)])
        .catch(e => { console.warn('Asigné el correo, pero no pude releer la licitación:', e); return [null, null, null]; });
  } catch (e) { fallo = e; }
  S.estados.uni = 'listo';
  if (S.bandeja !== b) return muelle();
  if (fallo) {
    console.error(fallo);
    /* Ya procesado (o ya no está): la bandeja de nuevo, y lo que pasó en su línea. */
    if (fallo.status === 409 || (fallo.status === 404 && /correo/i.test(fallo.detalle || ''))) {
      b.correos = await api.bandeja().catch(() => b.correos);
      if (S.bandeja !== b) return muelle();
      S.porAsignar = b.correos.filter(ban.esperando).length;
      Object.assign(b, { asignar: null, asignado: { id: a.id, error: true, texto: textoError(fallo) } });
      ir('bandeja');
      return E.querySelector('#bAsignado')?.focus();
    }
    const campo = fallo.status === 400 ? 'oferente' : fallo.status === 404 ? 'licitacion' : null;
    Object.assign(a, { estado: 'elige', error: { campo, texto: textoError(fallo) } });
    ir('bandeja');
    return (campo ? $(ban.control(campo)) : E.querySelector('#bForm [type=submit]'))?.focus();
  }
  if (lic) { S.lic = lic; S.adj = lic.adjudicacion?.oferente || null; }
  if (hs) S.hallazgos = hs;
  if (corrida) S.corrida = corrida;
  b.correos = b.correos.map(c => (c.id === r.id ? r : c));
  S.porAsignar = b.correos.filter(ban.esperando).length;
  const pend = hs ? hs.filter(h => !antes.has(h.id) && h.estado === 'pendiente') : [];
  Object.assign(b, { asignar: null, asignado: ban.asignado(r, ctxBandeja().licitaciones, aqui, pend.map(h => h.id)) });
  ir('bandeja');
  E.querySelector('#bAsignado')?.focus();
}

E.addEventListener('click', e => {
  const t = e.target.closest('[data-accion]'), b = S.bandeja;
  if (!t || t.disabled) return;
  switch (t.dataset.accion) {
    case 'bandeja': abrirBandeja(); break;
    case 'asignar': abrirAsignar(t.dataset.id); break;
    case 'cancelar-asignar': {
      const id = b?.asignar?.id;
      if (b?.asignar?.estado !== 'elige') break;
      b.asignar = null;
      pintarBandeja();
      [...E.querySelectorAll('[data-accion=asignar]')].find(x => x.dataset.id === id)?.focus();
      break;
    }
    case 'ver-nuevo-correo': if (b?.asignado?.primero) { S.nuevos = b.asignado.nuevos; ir(b.asignado.primero); enfocarTitulo(); } break;
    case 'salir-bandeja': if (!subiendo()) { ir(b?.volver ?? siguiente(null)); if (S.vista !== 'dell' && S.vista !== 'cady') enfocarTitulo(); } break;
  }
});
/* El oferente se guarda al escribir (y se le quita el aviso); la licitación, al elegirla. Se asigna con Enter o el botón. */
E.addEventListener('input', e => {
  const a = S.bandeja?.asignar;
  if (e.target.dataset.accion !== 'correo-oferente' || a?.estado !== 'elige') return;
  a.oferente = e.target.value;
  if (a.error?.campo === 'oferente') {
    a.error = null;
    $('b-oferente-aviso')?.remove();
    e.target.removeAttribute('aria-invalid');
    e.target.removeAttribute('aria-describedby');
  }
});
E.addEventListener('change', e => {
  const a = S.bandeja?.asignar;
  if (e.target.dataset.accion !== 'correo-licitacion' || a?.estado !== 'elige') return;
  a.licitacion = e.target.dataset.valor;
  if (a.error?.campo === 'licitacion') { a.error = null; pintarBandeja(ban.control('licitacion')); }
});
E.addEventListener('submit', e => {
  if (e.target.dataset.accion !== 'asignar-correo') return;
  e.preventDefault();
  asignarCorreo();
});

/* conMock: al cargar, si la API no responde, ofrece ver la demo con los datos de ejemplo (nunca en silencio). */
function error(mensaje, e, reintentar, conMock = false) {
  clearTimeout(S.temp);
  limpiarTimers();
  S.reintentar = reintentar;
  const ejemplo = conMock && !api.MOCK ? `<a class="ej" href="${esc(urlMock())}">Ver con datos de ejemplo</a>` : '';
  E.innerHTML = `<div class="carga" role="alert"><h1>${esc(mensaje)}</h1>
    <p>${esc(e?.message || 'Error desconocido')}</p>
    <div class="acc"><button class="si" data-accion="reintentar">Reintentar</button>${ejemplo}</div></div>`;
  arriba();
  vivir();
  muelle();
  if (e) console.error(e);
}

/* ---------- versiones de una cotización, ronda de mejor oferta y moneda/IVA (versiones.js y rondas.js) ---------- */

/* Cómo nombra la cuadrilla a cada oferente (su nombre corto en la licitación) y su cotización en S.lic. */
const cotDe = o => S.lic?.cotizaciones?.find(c => c.oferente === o) || null;
const cortoDe = o => cotDe(o)?.oferente_corto || o;
const nombres = () => Object.fromEntries((S.lic?.cotizaciones || []).map(c => [c.oferente, c.oferente_corto || c.oferente]));
const hoy = () => ron.iso(new Date());
/* Si el oferente está invitado a la ronda abierta (lo que ya se sabe de GET …/rondas): su subida cuenta para ella. */
const clave = t => String(t ?? '').normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().trim();
const enRonda = o => !!ron.abierta(S.rondas?.lista)?.oferentes.some(x => clave(x) === clave(o) || clave(cortoDe(x)) === clave(o));

/* Lo que Dell suma sin repintar la escena: la ronda (antes de adjudicar) y «v2 · ver qué cambió» junto a cada oferente con
   más de una versión. Las versiones se piden una vez (se olvidan al subir una cotización o volver a otra versión); las rondas,
   cada vez que se entra a Dell (pudo llegar una versión por correo). En modo ejemplo las dos dan null: no se ofrecen. */
function completarDell(pantalla, os, nueva) {
  pedirRondas(nueva);
  const vs = S.versiones ??= {}, faltan = os.map(o => o.oferente).filter(o => !(o in vs));
  faltan.forEach(o => api.versiones(ID, o).then(v => {
    if (S.versiones !== vs) return;
    vs[o] = v;
    if (pantalla !== S.pantalla || S.vista !== 'dell') return;
    E.querySelectorAll('[data-versiones]').forEach(el => { if (el.dataset.versiones === o) el.innerHTML = ver.enFila(v); });
  }, e => console.warn(`Sin las versiones de ${o}:`, e)));
}

async function pedirRondas(nueva) {
  const k = S.rondas;
  if (!k || (k.lista && !nueva)) return;   // al cambiar de criterio, la lista que ya llegó
  let lista = null;
  try { lista = await api.rondas(ID); } catch (e) { console.warn('Sin las rondas de mejor oferta:', e); }
  if (S.rondas !== k) return;
  k.lista = lista;
  pintarRondaDell();
}
function pintarRondaDell() {
  const slot = $('rondaP');
  if (!slot || S.vista !== 'dell') return;
  const f = document.activeElement, fijar = slot.contains(f) && f.dataset.accion ? anclar(`#rondaP [data-accion="${f.dataset.accion}"]`) : null;
  slot.innerHTML = ron.enDell(S.rondas, nombres(), hoy());
  fijar?.();
}

/* «Ver qué cambió» (b: el botón, con el oferente y las dos versiones). El diff se pide antes de abrir la escena: así se sabe
   si la cuenta Compi (cantidades) o Billi (precios). Mientras, el botón queda ocupado. Desde el resultado de una subida,
   «Seguir →» lleva a lo nuevo que encontró la cuadrilla (o adonde se estaba). */
async function abrirVersion(b) {
  if (!S.listo || subiendo() || b.getAttribute('aria-busy') === 'true') return;
  const oferente = b.dataset.oferente, de = Number(b.dataset.de), a = Number(b.dataset.a);
  const desdeSubida = S.vista === 'subir' ? S.subir : null;
  const volver = S.vista === 'version' ? S.version?.volver : desdeSubida ? (desdeSubida.primero ?? desdeSubida.volver) : S.vista;
  b.setAttribute('aria-busy', 'true');
  b.disabled = true;
  const pantalla = S.pantalla;
  let diff = null, lista = null, fallo = null;
  try {
    [diff, lista] = await Promise.all([api.diffVersiones(ID, oferente, de, a), api.versiones(ID, oferente)]);
  } catch (e) { fallo = e; console.error(e); }
  if (pantalla !== S.pantalla) return;
  if (desdeSubida?.primero) S.nuevos = desdeSubida.nuevos;
  S.version = { volver, oferente, corto: cortoDe(oferente), de, a, vigente: lista?.vigente ?? a, diff, fallo, cerrada: !!S.adj,
    estado: fallo ? 'error' : 'listo', error: null, quien: diff ? ver.quienDiff(diff) : 'billi' };
  ir('version');
  enfocarTitulo();
}

function escenaVersion(nueva) {
  const k = S.version;
  if (!k) return ir(siguiente(null));
  const c = integrante(k.quien);
  fondo(c);
  E.innerHTML = ladoHTML(c, 'subir', k.estado === 'volviendo' ? 'trabaja' : k.estado === 'vuelto' ? 'listo' : 'espera')
    + (k.estado === 'error' ? ver.fallo(k, k.fallo) : ver.escena(k));
  if (nueva) arriba();
  vivir();
  muelle();
}

/* Solo las acciones del final (la pregunta de volver y sus botones), sin repetir la entrada de la escena. */
function pintarVersion(accion) {
  const slot = $('volverV');
  if (!slot || S.vista !== 'version') return;
  slot.innerHTML = ver.acciones(S.version);
  if (accion) slot.querySelector(`[data-accion="${accion}"]`)?.focus();
  muelle();
}

/* Volver a la otra versión (en dos pasos): la API la deja vigente y recalcula; se releen la licitación y los hallazgos. */
async function volverVersion() {
  const k = S.version, n = k && ver.destino(k);
  if (k?.estado !== 'confirma' || n == null || subiendo()) return;
  Object.assign(k, { estado: 'volviendo', error: null });
  pintarVersion();
  let r, lic = null, hs = null;
  try {
    r = await api.volverVersion(ID, k.oferente, n);
    [lic, hs] = await Promise.all([api.getLicitacion(ID), api.getHallazgos(ID)])
      .catch(e => { console.warn('Volví a la versión, pero no pude releer la licitación:', e); return [null, null]; });
  } catch (e) {
    if (e?.status !== 409) console.error(e);
    if (S.version !== k) return muelle();
    if (e?.status === 409) {   // la adjudicaron en otra ventana: ya no se cambia la vigente
      Object.assign(k, { estado: 'listo', cerrada: true, error: 'La adjudicaron mientras tanto (quizás en otra ventana): la versión que rige ya no cambia.' });
      api.getLicitacion(ID).then(l => { S.lic = l; S.adj = l.adjudicacion?.oferente || null; muelle(); }, e2 => console.warn(e2));
      return pintarVersion('salir-version');
    }
    Object.assign(k, { estado: 'confirma', error: `No pude volver. ${textoError(e)}` });
    return pintarVersion('volver-version-si');
  }
  S.versiones = null;
  if (lic) { S.lic = lic; S.adj = lic.adjudicacion?.oferente || null; }
  if (hs) S.hallazgos = hs;
  if (S.version !== k) return muelle();
  Object.assign(k, { estado: 'vuelto', desde: k.vigente, vigente: r.vigente ?? n,
    neto: r.versiones?.find(v => v.numero === (r.vigente ?? n))?.neto_ofertado ?? null });
  ir('version');
  enfocarTitulo();
}

/* Ronda de mejor oferta: Dell propone a los primeros con el criterio a la vista (se pueden quitar) y una fecha límite. */
function abrirRonda() {
  const rk = S.rondas?.ranking;
  if (!S.listo || S.adj || subiendo() || !rk?.length) return;
  S.mejor = { volver: 'dell', estado: 'elige', preset: S.rondas.preset, quitados: [], fecha: ron.fechaPropuesta(), hoy: new Date(), error: null,
    candidatos: rk.slice(0, ron.INVITADOS).map(o => ({ oferente: o.oferente, corto: o.oferente_corto || cortoDe(o.oferente), posicion: o.posicion })) };
  ir('ronda');
  enfocarTitulo();
}

function escenaRonda(nueva) {
  const k = S.mejor;
  if (!k) return ir('dell');
  const c = integrante('dell'), n = nombres();
  fondo(c);
  const dice = k.estado === 'elige' ? ron.formulario(k) : k.estado === 'abriendo' ? ron.trabajando(k, 'Redactando la solicitud…')
    : k.estado === 'cerrando' ? ron.trabajando(k, 'Cerrando la ronda y comparando las ofertas…')
    : k.estado === 'error' ? ron.fallo(k, k.fallo) : k.estado === 'cerrada' ? ron.resultado(k, n) : ron.solicitud(k, n);
  E.innerHTML = ladoHTML(c, 'subir', ['abriendo', 'cerrando'].includes(k.estado) ? 'trabaja' : k.estado === 'elige' ? 'espera' : 'listo') + dice;
  if (nueva) arriba();
  vivir();
  muelle();
}

/* Solo el formulario, sin repetir la entrada de la escena. foco: id del control que queda enfocado. */
function pintarRondaForm(foco) {
  const f = $('mForm');
  if (!f || S.vista !== 'ronda') return;
  f.innerHTML = ron.campos(S.mejor);
  if (foco) $(foco)?.focus();
}

async function enviarRonda() {
  const k = S.mejor;
  if (k?.estado !== 'elige') return;   // sin doble envío
  const oferentes = k.candidatos.map(c => c.oferente).filter(o => !k.quitados.includes(o));
  if (!oferentes.length) { k.error = { campo: 'quienes', texto: 'Elige al menos a uno: si no, no hay a quién pedirle.' }; return pintarRondaForm('mQ0'); }
  Object.assign(k, { estado: 'abriendo', error: null });
  ir('ronda');
  enfocarTitulo();
  let r;
  try {
    r = await api.abrirRonda(ID, { fecha_limite: k.fecha, oferentes, preset: k.preset });
  } catch (e) {
    console.error(e);
    if (e?.status === 409) pedirRondas(true);   // ya había una abierta: Dell la muestra al volver
    if (S.mejor !== k) return muelle();
    const texto = e?.status === 429 && !e.detalle ? 'Se abrieron demasiadas rondas seguidas. Espera un minuto y vuelve a intentarlo.' : textoError(e);
    Object.assign(k, { estado: 'elige', error: { campo: e?.status === 400 && /fecha/i.test(e.detalle || '') ? 'fecha' : null, texto } });
    ir('ronda');
    (k.error.campo ? $('mFecha') : E.querySelector('#mForm [type=submit]'))?.focus();
    return;
  }
  alDia();
  if (S.rondas) S.rondas.lista = [...(S.rondas.lista || []).filter(x => x.numero !== r.numero), r];
  if (S.mejor !== k) return muelle();
  Object.assign(k, { estado: 'abierta', ronda: r, recien: true });
  ir('ronda');
  enfocarTitulo();
}

/* Cerrar la ronda abierta: el ranking antes y después y cuánto bajó el total. Si ya estaba cerrada (otra ventana), se
   cuenta lo que quedó guardado. */
async function cerrarRonda() {
  const r = ron.abierta(S.rondas?.lista) || (S.mejor?.estado === 'error' ? S.mejor.ronda : null);
  if (!r || !S.listo || subiendo()) return;
  const k = S.mejor = { volver: S.vista === 'ronda' ? S.mejor?.volver ?? 'dell' : S.vista, estado: 'cerrando', ronda: r };
  ir('ronda');
  enfocarTitulo();
  let c = null, fallo = null;
  try {
    c = await api.cerrarRonda(ID, r.numero);
  } catch (e) {
    fallo = e;
    if (e?.status === 409) c = (await api.rondas(ID).catch(() => null))?.find(x => x.numero === r.numero && x.resultado) || null;
  }
  if (c && S.rondas?.lista) S.rondas.lista = S.rondas.lista.map(x => (x.numero === c.numero ? c : x));
  if (c) alDia(); else console.error(fallo);
  if (S.mejor !== k) return muelle();
  Object.assign(k, c ? { estado: 'cerrada', ronda: c } : { estado: 'error', fallo });
  ir('ronda');
  enfocarTitulo();
}

async function copiarSolicitud() {
  const r = S.mejor?.ronda, s = r?.solicitud;
  if (!s) return;
  const txt = `Para: ${r.oferentes.join(', ')}\nAsunto: ${s.asunto}\n\n${s.cuerpo}`;
  let ok = false;
  try { await navigator.clipboard.writeText(txt); ok = true; } catch { /* sin portapapeles */ }
  const el = $('mCopiado');
  if (el) el.textContent = ok ? 'Copiado.' : 'No pude copiar: selecciona el texto y cópialo a mano.';
}

/* Moneda e IVA a mano, dentro de la escena del hallazgo iva_o_moneda (junto a la evidencia): elegir y volver a leerla. */
const normHTML = h => ver.normalizacion(h, S.norm?.hid === h.id ? S.norm : null, cotDe(h.oferente));
function pintarNorm(h, foco) {
  const slot = $('normP');
  if (!slot || S.vista !== h.id) return;
  slot.innerHTML = normHTML(h);
  const acc = $('acciones');   // mientras se corrige, «Volver a leerla» es lo único principal
  if (acc && h.estado === 'pendiente') acc.hidden = ver.abierta(S.norm);
  if (foco) slot.querySelector(foco)?.focus();
}

function abrirNorm(h, foco) {
  if (subiendo()) return;
  clearTimeout(S.temp);   // revisar la moneda no debe cortarse por el avance automático
  const a = ver.leida(h, cotDe(h.oferente));
  S.norm = { hid: h.id, estado: 'elige', moneda: a.moneda, iva: a.iva, error: null };
  pintarNorm(h, `#${foco || 'nMoneda'}`);
}

/* La API la vuelve a llevar a neto en CLP y recalcula: se releen la licitación y los hallazgos. Si el hallazgo desaparece,
   queda como estaba, sin botones de decisión, con lo que cambió y «Seguir →» (como la respuesta del oferente). */
async function enviarNorm(h) {
  const n = S.norm;
  if (!h || n?.hid !== h.id || n.estado !== 'elige') return;   // sin doble envío
  const antes = ver.leida(h, cotDe(h.oferente));
  n.error = ver.validar(n, antes);
  if (n.error) return pintarNorm(h, '#nMoneda');
  const sigue = siguiente(h.id), netoAntes = cotDe(h.oferente)?.neto_ofertado ?? null;
  n.estado = 'enviando';
  pintarNorm(h);
  muelle();
  let cot, lic = null, hs = null;
  try {
    cot = await api.corregirMoneda(ID, h.oferente, ver.cuerpo(n, antes));
    [lic, hs] = await Promise.all([api.getLicitacion(ID), api.getHallazgos(ID)])
      .catch(e => { console.warn('Corregí la moneda o el IVA, pero no pude releer la licitación:', e); return [null, null]; });
  } catch (e) {
    console.error(e);
    if (S.norm !== n) return muelle();
    Object.assign(n, { estado: 'elige', error: { campo: null, texto: textoError(e) } });
    pintarNorm(h, '[type=submit]');
    return muelle();
  }
  if (lic) { S.lic = lic; S.adj = lic.adjudicacion?.oferente || null; }
  if (hs) S.hallazgos = hs;
  if (S.norm !== n) return muelle();
  Object.assign(n, { estado: 'listo', cot, netoAntes, antes: { ...h }, cerrado: !porId(h.id), sigue });
  if (S.vista !== h.id) return muelle();
  if (n.cerrado) escenaHallazgo(n.antes, false); else ir(h.id);
  $('normOk')?.focus({ preventScroll: true });
}

E.addEventListener('click', e => {
  const b = e.target.closest('[data-accion]');
  if (!b || b.disabled) return;
  const k = S.version, m = S.mejor, h = porId(S.vista) || (S.norm?.hid === S.vista ? S.norm.antes : null);
  switch (b.dataset.accion) {
    case 'ver-version': abrirVersion(b); break;
    case 'salir-version': if (!subiendo()) { ir(k?.volver ?? siguiente(null)); if (S.vista !== 'dell' && S.vista !== 'cady') enfocarTitulo(); } break;
    case 'volver-version': if (k?.estado === 'listo') { k.estado = 'confirma'; pintarVersion('volver-version-no'); } break;
    case 'volver-version-no': if (k?.estado === 'confirma') { Object.assign(k, { estado: 'listo', error: null }); pintarVersion('volver-version'); } break;
    case 'volver-version-si': volverVersion(); break;
    case 'ronda': abrirRonda(); break;
    case 'ronda-ver': { const r = ron.abierta(S.rondas?.lista); if (r && !subiendo()) { S.mejor = { volver: 'dell', estado: 'abierta', ronda: r, recien: false }; ir('ronda'); enfocarTitulo(); } break; }
    case 'ronda-cerrar': cerrarRonda(); break;
    case 'ronda-copiar': copiarSolicitud(); break;
    case 'ronda-quien': {
      const c = m?.estado === 'elige' && m.candidatos[+b.dataset.i];
      if (!c) break;
      m.quitados = m.quitados.includes(c.oferente) ? m.quitados.filter(o => o !== c.oferente) : [...m.quitados, c.oferente];
      if (m.error?.campo === 'quienes') m.error = null;
      pintarRondaForm(b.id);
      break;
    }
    case 'salir-ronda': if (!subiendo()) ir(m?.volver ?? 'dell'); break;
    case 'norm': if (h) abrirNorm(h, b.dataset.foco); break;
    case 'norm-no': if (h && S.norm?.estado === 'elige') { S.norm = null; pintarNorm(h, '[data-accion=norm]'); } break;
    case 'seguir-norm': ir(S.norm?.sigue ?? siguiente(null)); enfocarTitulo(); break;
  }
});
E.addEventListener('change', e => {
  const t = e.target, m = S.mejor, n = S.norm;
  if (t.dataset.accion === 'ronda-fecha' && m?.estado === 'elige') {
    m.fecha = t.dataset.valor;
    if (m.error?.campo === 'fecha') { m.error = null; $('m-fecha-aviso')?.remove(); }
  }
  if ((t.dataset.accion === 'norm-moneda' || t.dataset.accion === 'norm-iva') && n?.estado === 'elige') {
    n[t.dataset.accion === 'norm-moneda' ? 'moneda' : 'iva'] = t.dataset.valor;
    if (n.error) { n.error = null; $('n-aviso')?.remove(); }
  }
});
E.addEventListener('submit', e => {
  const a = e.target.dataset.accion;
  if (a !== 'abrir-ronda' && a !== 'normalizar') return;
  e.preventDefault();
  if (a === 'abrir-ronda') enviarRonda(); else enviarNorm(porId(S.vista));
});

/* ---------- desde tu última visita ---------- */

/* La marca de quien entró cuando aún no había pasado nada: lo que venga después es nuevo. */
const NUNCA = '1970-01-01T00:00:00+00:00';

/* Lo que pasó desde la última visita de este navegador, o null si no hay nada que contar. La primera visita no cuenta
   nada: solo anota hasta dónde había. En modo ejemplo (sin novedades) o si la API falla, null: la llegada sigue igual. */
async function pedirNovedades() {
  const desde = api.ultimaVisita(ID);
  let r;
  try { r = await api.novedades(ID, desde); } catch (e) { console.warn('Sin las novedades desde la última visita:', e); return null; }
  if (!r) return null;
  if (!desde) { api.fijarUltimaVisita(ID, r.hasta || NUNCA); return null; }
  return r.novedades?.length ? r : null;
}

/* Al terminar la llegada: si pasó algo desde la última visita, se cuenta antes del destino (el primer hallazgo). */
async function llegar(ronda, novedades, destino) {
  /* Son un extra: si no llegan a tiempo o traen algo que no se puede contar, la llegada sigue sin ellas. */
  const r = await Promise.race([novedades, new Promise(ok => setTimeout(ok, NOVEDADES_MS, 'tarde'))]);
  if (ronda !== S.ronda) return;
  if (r === 'tarde') console.warn(`Las novedades no llegaron en ${NOVEDADES_MS / 1000} s; sigo sin ellas.`);
  if (!r || r === 'tarde') return ir(destino);
  try {
    S.novedades = { lista: r.novedades, hasta: r.hasta, destino, quien: nov.quien(r.novedades, S.hallazgos) };
    ir('novedades');
  } catch (e) {
    console.warn('No pude contar las novedades; sigo sin ellas.', e);
    S.novedades = null;   // no se dan por vistas
    ir(destino);
  }
}

function escenaNovedades(nueva) {
  const k = S.novedades;
  if (!k) return ir(siguiente(null));
  const c = integrante(k.quien);
  fondo(c);
  E.innerHTML = ladoHTML(c) + nov.escena(k, [S.lic?.nombre, S.lic?.obra].filter(Boolean).join(' · '));
  if (nueva) arriba();
  vivir();
  muelle();
}

/* Se dan por vistas al dejar la escena (con «Seguir →», el muelle o la cabecera): si se recarga antes, se cuentan de nuevo. */
function vistas() {
  if (S.novedades?.hasta) api.fijarUltimaVisita(ID, S.novedades.hasta);
  S.novedades = null;
}

/* Lo que hace la persona en esta visita no es novedad para ella: tras cada acción suya que deja una (sumar una
   cotización, la consulta enviada o respondida, adjudicar, cerrar el contrato), la marca avanza hasta la última.
   Si en esos mismos segundos alguien más hizo algo, también queda como visto. */
async function alDia() {
  const desde = api.ultimaVisita(ID);
  try {
    const r = await api.novedades(ID, desde);
    if (r && (r.hasta || !desde)) api.fijarUltimaVisita(ID, r.hasta || NUNCA);
  } catch (e) { console.warn('Sin las novedades para marcarlas como vistas:', e); }
}

/* ---------- a quién le pedí cotización y el plazo (Uni) ---------- */

const codInv = () => [S.lic?.nombre, S.lic?.obra].filter(Boolean).join(' · ');
const invitadoDe = iid => S.invitados?.r?.invitados.find(i => i.id === iid) || null;

/* La fecha, el estado y cuántos faltan quedan en S.lic (los usan la cabecera, Dell y el panel de Uni). x: la lista de
   GET …/invitados o el detalle que devuelve PATCH. */
function alCiclo(x) {
  if (!S.lic || !x) return;
  const { estado, fecha_cierre, dias_para_cierre } = x;
  Object.assign(S.lic, { estado, fecha_cierre, dias_para_cierre,
    invitados_pendientes: x.invitados_pendientes ?? x.resumen?.faltan ?? S.lic.invitados_pendientes });
}

/* Desde el panel de Uni, la línea de Dell o la licitación vacía. Reintentar también pasa por aquí. */
function abrirInvitados() {
  if (!S.listo || subiendo()) return;
  S.invitados = { volver: S.vista === 'invitados' ? S.invitados?.volver : S.vista, estado: 'cargando', r: null, error: null,
    ocupado: null, aviso: null, hecho: null, borrador: null, quitar: null, invitar: null, plazo: null };
  ir('invitados');
  enfocarTitulo();
}

/* Al entrar se pide la lista; al volver (p. ej. tras sumar una cotización desde aquí) se pide de nuevo. */
function escenaInvitados(nueva) {
  const k = S.invitados;
  if (!k) return ir(siguiente(null));
  if (nueva && k.estado !== 'cargando') Object.assign(k, { estado: 'cargando', ocupado: null, aviso: null, hecho: null, borrador: null, quitar: null });
  const c = integrante('uni');
  fondo(c);
  E.innerHTML = ladoHTML(c, 'subir', k.estado === 'cargando' ? 'trabaja' : 'espera') + (k.estado === 'cargando' ? inv.cargando(codInv())
    : k.estado === 'error' ? inv.fallo(codInv(), k.error) : inv.escena(k, codInv()));
  if (nueva) arriba();
  vivir();
  muelle();
  if (k.estado === 'cargando' && !k.pide) cargarInvitados(k);
}

async function cargarInvitados(k) {
  k.pide = true;
  await releerInvitados(k);
  k.pide = false;
  if (S.invitados === k && S.vista === 'invitados') { ir('invitados'); enfocarTitulo(); }
}

/* GET …/invitados. Si falla al entrar, la escena lo dice; si falla después de un cambio, queda la lista de antes con un aviso. */
async function releerInvitados(k) {
  const ronda = S.ronda;
  let r = null, fallo = null;
  try { r = await api.invitados(ID); } catch (e) { fallo = e; console.error(e); }
  if (ronda !== S.ronda) return;
  if (r) { alCiclo(r); Object.assign(k, { estado: 'listo', r, error: null }); }
  else if (k.estado === 'cargando') Object.assign(k, { estado: 'error', error: fallo });
  else k.aviso = { donde: 'lista', texto: `No pude volver a mirar la lista. ${textoInv(fallo)}` };
}

/* El detail de la API; sin él, uno para personas (el 429 de textoError habla de cotizaciones). */
const textoInv = e => e?.status === 429 && !e.detalle ? 'Hiciste demasiados cambios seguidos. Espera un minuto y vuelve a intentarlo.' : textoError(e);

/* Solo lo de adentro de la escena y el panel de Uni, sin repetir la entrada. foco: selector (o función de k) del control
   que queda enfocado. */
function pintarInvitados(foco) {
  const d = $('iDice'), k = S.invitados;
  if (!d || S.vista !== 'invitados' || k?.estado !== 'listo') return;
  d.innerHTML = inv.cuerpo(k, codInv());
  const p = $('invPanel');
  if (p) p.outerHTML = inv.panel(S.lic, true);
  muelle();   // la cabecera: con la recepción cerrada no se ofrece sumar
  const sel = typeof foco === 'function' ? foco(k) : foco;
  if (sel) E.querySelector(sel)?.focus();
}

/* Una escritura: los botones quedan quietos mientras se guarda y después se vuelve a leer la lista (también si otro ya
   la había cambiado: 404 o 409). escribir(k) devuelve lo que se dice en #iHecho. alFallar(k, e): dónde se dice el error
   (por omisión, junto a donde se pidió). */
async function cambiarInvitados(que, escribir, { donde = que, foco = '#iT', focoError = null, alFallar = null } = {}) {
  const k = S.invitados, ronda = S.ronda;
  if (k?.estado !== 'listo' || k.ocupado) return;
  Object.assign(k, { ocupado: que, aviso: null, hecho: null });
  pintarInvitados();
  let hecho = null, fallo = null;
  try { hecho = await escribir(k); } catch (e) { fallo = e; console.error(e); }
  if (ronda !== S.ronda) return;
  if (!fallo || [404, 409].includes(fallo.status)) await releerInvitados(k);
  if (ronda !== S.ronda) return;
  k.ocupado = null;
  if (S.invitados !== k || S.vista !== 'invitados') return muelle();
  if (fallo) { if (alFallar) alFallar(k, fallo); else k.aviso = { donde, texto: textoInv(fallo) }; }
  else k.hecho = hecho;
  pintarInvitados(fallo ? focoError : foco);
}

/* «Recordarle»: el agente redacta el correo (y anota cuándo); la persona lo copia y lo manda. */
async function pedirRecordatorio(iid) {
  const k = S.invitados, ronda = S.ronda;
  if (k?.estado !== 'listo' || k.ocupado || k.borrador?.estado === 'cargando') return;
  Object.assign(k, { borrador: { iid, estado: 'cargando' }, aviso: null, hecho: null, quitar: null });
  pintarInvitados();
  let datos = null, fallo = null;
  try { datos = await api.recordatorio(ID, iid); } catch (e) { fallo = e; console.error(e); }
  if (ronda !== S.ronda) return;
  if (!fallo || [404, 409].includes(fallo.status)) await releerInvitados(k);   // la fecha del recordatorio, o lo que cambió
  if (S.invitados !== k || k.borrador?.iid !== iid) return;
  k.borrador = fallo ? { iid, estado: 'error', error: textoInv(fallo) } : { iid, estado: 'listo', datos };
  if (fallo && !invitadoDe(iid)) Object.assign(k, { borrador: null, aviso: { donde: 'lista', texto: textoInv(fallo) } });
  pintarInvitados(fallo ? (k.borrador ? `[data-accion=inv-borrador-no][data-id="${iid}"]` : '#iT') : '#iBorrador');
  if (!fallo) $('iBorrador')?.scrollIntoView?.({ block: 'nearest', behavior: 'smooth' });
}

async function copiarRecordatorio() {
  const d = S.invitados?.borrador?.datos;
  if (!d) return;
  let ok = false;
  const para = d.para ? `${d.oferente} <${d.para}>` : d.oferente;
  try { await navigator.clipboard.writeText(`Para: ${para}\nAsunto: ${d.asunto}\n\n${d.cuerpo}`); ok = true; } catch { /* sin portapapeles */ }
  const s = $('iCopiado');
  if (s) s.textContent = ok ? 'Copiado.' : 'No pude copiar: selecciona el texto y cópialo a mano.';
}

function enviarInvitado() {
  const k = S.invitados, f = k?.invitar;
  if (!f || k.ocupado) return;
  f.error = inv.validarInvitado(f);
  if (f.error) return pintarInvitados(f.error.campo === 'contacto' ? '#iContacto' : '#iNombre');
  const cuerpo = inv.cuerpoInvitado(f);
  cambiarInvitados('invitar', async () => {
    const r = await api.invitar(ID, [cuerpo]);
    if (!r.agregados?.length) { f.error = { campo: 'nombre', texto: inv.hecho.repetido(cuerpo.nombre) }; return null; }
    k.invitar = null;
    return inv.hecho.invitar(r.invitados?.find(i => i.id === r.agregados[0]) || cuerpo);
  }, { foco: x => (x.invitar ? '#iNombre' : '#iInvitar'), focoError: '#iInvForm [type=submit]',
    alFallar: (x, e) => { f.error = { campo: e.status === 422 ? 'nombre' : null, texto: textoInv(e) }; } });
}

function enviarFecha() {
  const k = S.invitados, p = k?.plazo;
  if (!p || k.ocupado) return;
  p.error = inv.validarFecha(p);
  if (p.error) return pintarInvitados('#iFecha');
  cambiarInvitados('plazo', async x => {
    const d = await api.cambiarCiclo(ID, { fecha_cierre: inv.fechaNueva(p) });
    alCiclo(d);
    x.plazo = null;
    return inv.hecho.fecha(d);
  }, { foco: '#iCambiar', focoError: '#iPlazoForm [type=submit]',
    alFallar: (x, e) => { p.error = { campo: e.status === 422 ? 'fecha' : null, texto: textoInv(e) }; } });
}

/* Cerrar o volver a abrir la recepción. Cerrada, no se recuerda ni se invita a nadie más. */
function recepcion(estado) {
  cambiarInvitados('plazo', async x => {
    const d = await api.cambiarCiclo(ID, { estado });
    alCiclo(d);
    if (estado === 'cerrada') Object.assign(x, { invitar: null, borrador: null });
    return estado === 'cerrada' ? inv.hecho.cerrar() : inv.hecho.abrir(d);
  }, { donde: 'plazo', foco: estado === 'cerrada' ? '[data-accion=inv-abrir]' : '[data-accion=inv-cerrar]',
    focoError: `[data-accion=${estado === 'cerrada' ? 'inv-cerrar' : 'inv-abrir'}]` });
}

E.addEventListener('click', e => {
  const b = e.target.closest('[data-accion]');
  if (!b || b.disabled) return;
  const k = S.invitados, iid = b.dataset.id, i = invitadoDe(iid);
  switch (b.dataset.accion) {
    case 'invitados': abrirInvitados(); break;
    case 'inv-volver': ir(k?.volver ?? siguiente(null)); if (S.vista !== 'dell' && S.vista !== 'cady') enfocarTitulo(); break;
    case 'inv-recordar': if (i) pedirRecordatorio(i.id); break;
    case 'inv-copiar': copiarRecordatorio(); break;
    case 'inv-borrador-no': if (k) { k.borrador = null; pintarInvitados(`[data-accion=inv-recordar][data-id="${iid}"]`); } break;
    case 'inv-declino':
      if (i) cambiarInvitados('declino', async x => {
        await api.declinarInvitacion(ID, i.id);
        if (x.borrador?.iid === i.id) x.borrador = null;
        return inv.hecho.declino(i.nombre);
      }, { donde: i.id, focoError: `[data-accion=inv-declino][data-id="${i.id}"]` });
      break;
    case 'inv-quitar': if (k && i && !k.ocupado) { Object.assign(k, { quitar: i.id, aviso: null, hecho: null }); pintarInvitados('[data-accion=inv-quitar-no]'); } break;
    case 'inv-quitar-no': if (k) { k.quitar = null; pintarInvitados(`[data-accion=inv-quitar][data-id="${iid}"]`); } break;
    case 'inv-quitar-si':
      if (i) cambiarInvitados('quitar', async x => {
        try { await api.quitarInvitado(ID, i.id); } catch (err) { if (err?.status !== 404) throw err; }   // 404: ya no estaba
        Object.assign(x, { quitar: null }, x.borrador?.iid === i.id ? { borrador: null } : {});
        return inv.hecho.quitar(i.nombre);
      }, { donde: i.id, focoError: '[data-accion=inv-quitar-si]' });
      break;
    case 'inv-invitar': if (k && !k.ocupado) { Object.assign(k, { invitar: { nombre: '', contacto: '', error: null }, hecho: null }); pintarInvitados('#iNombre'); } break;
    case 'inv-invitar-no': if (k) { k.invitar = null; pintarInvitados('#iInvitar'); } break;
    case 'inv-plazo': if (k && !k.ocupado) { Object.assign(k, { plazo: { fecha: inv.fechaInicial(k.r.fecha_cierre), error: null }, hecho: null, aviso: null }); pintarInvitados('#iFecha'); } break;
    case 'inv-plazo-no': if (k) { k.plazo = null; pintarInvitados('#iCambiar'); } break;
    case 'inv-cerrar': recepcion('cerrada'); break;
    case 'inv-abrir': recepcion('abierta'); break;
  }
});
/* Lo escrito se guarda al escribir (y se le quita su aviso); bajo la fecha, qué día queda. */
E.addEventListener('input', e => {
  const t = e.target, k = S.invitados;
  if (t.dataset.accion !== 'inv-campo' || !k) return;
  const f = t.dataset.campo === 'fecha' ? k.plazo : k.invitar;
  if (!f) return;
  f[t.dataset.campo] = t.value;
  if (t.dataset.campo === 'fecha' && $('iFechaTxt')) $('iFechaTxt').textContent = inv.fechaEnPalabras(t.value);
  if (f.error?.campo === t.dataset.campo) {
    f.error = null;
    $(`i-${t.dataset.campo}-aviso`)?.remove();
    t.removeAttribute('aria-invalid');
    if ($(`${t.id}-n`)) t.setAttribute('aria-describedby', `${t.id}-n`); else t.removeAttribute('aria-describedby');
  }
});
E.addEventListener('submit', e => {
  const a = e.target.dataset.accion;
  if (a !== 'inv-invitar-form' && a !== 'inv-plazo-form') return;
  e.preventDefault();
  if (a === 'inv-invitar-form') enviarInvitado(); else enviarFecha();
});

/* ---------- lo que pide cada uno además del precio (Compi) ---------- */

/* Desde el panel de Compi, cada hallazgo de condiciones y Dell. Reintentar también pasa por aquí. */
function abrirCondiciones() {
  if (!S.listo || subiendo()) return;
  S.condiciones = { volver: S.vista === 'condiciones' ? S.condiciones?.volver : S.vista, estado: 'cargando', r: null, error: null };
  ir('condiciones');
  enfocarTitulo();
}

function escenaCondiciones(nueva) {
  const k = S.condiciones;
  if (!k) return ir(siguiente(null));
  const c = integrante('compi');
  fondo(c);
  E.innerHTML = ladoHTML(c, 'subir', k.estado === 'cargando' ? 'trabaja' : 'espera') + (k.estado === 'cargando' ? cond.cargando(codInv())
    : k.estado === 'error' ? cond.fallo(codInv(), k.error) : cond.escena(k.r, codInv(), S.hallazgos));
  if (nueva) arriba();
  vivir();
  muelle();
  if (k.estado === 'cargando' && !k.pide) cargarCondiciones(k);
}

async function cargarCondiciones(k) {
  const ronda = S.ronda;
  k.pide = true;
  let r = null, fallo = null;
  try { r = await api.condiciones(ID); } catch (e) { fallo = e; console.error(e); }
  k.pide = false;
  if (ronda !== S.ronda || S.condiciones !== k) return;
  Object.assign(k, r ? { estado: 'listo', r } : { estado: 'error', error: fallo });
  if (S.vista === 'condiciones') { ir('condiciones'); enfocarTitulo(); }
}

E.addEventListener('click', e => {
  const b = e.target.closest('[data-accion]');
  if (!b || b.disabled) return;
  switch (b.dataset.accion) {
    case 'condiciones': abrirCondiciones(); break;
    case 'cond-volver': ir(S.condiciones?.volver ?? siguiente(null)); if (S.vista !== 'dell' && S.vista !== 'cady') enfocarTitulo(); break;
    case 'cond-hallazgo': if (porId(b.dataset.id)) { ir(b.dataset.id); enfocarTitulo(); } break;
  }
});

/* ---------- llegada: la cuadrilla trabaja sola ---------- */

function escenaCarga() {
  fondo(null);
  E.innerHTML = `<div class="carga"><div class="fila-m">${CUADRILLA.map(c => monoHTML(c.id, 'carga', `id="g-${c.id}"`)).join('')}</div>
    <h1 id="cargaT">${S.lic?.n_cotizaciones ? `Llegó la ${esc(ordinal(S.lic.n_cotizaciones))} cotización. Los Brickies partieron solos.` : 'Llegó una cotización nueva. Los Brickies partieron solos.'}</h1>
    <p id="hace">Nadie tuvo que pedírselo.</p></div>`;
  arriba();
  vivir();
}

/* Cady no tiene pasos en la API del estudio (los 07 a 10 son de /api/cad): su estado sale de la adjudicación.
   Adjudicada, ya puede trabajar y llega con los demás; sin adjudicar, espera. */
function estadoDe(c, pasos) {
  if (c.id === 'cady') return S.adj ? 'listo' : 'espera';
  /* Desde #101 `pasos` es el avance del flujo (pendiente: aún no se puede; en_curso: hay algo que decidir; listo), no si
     la cuadrilla sigue leyendo: la API lee al recibir. Con algo que hacer, el integrante ya leyó y llega listo (lo que
     falta decidir lo cuentan los contadores). 'trabajando' queda por si vuelve una lectura en curso. */
  const es = c.pasos.map(p => pasos[p] || 'pendiente');
  if (es.some(e => e === 'trabajando')) return 'trabaja';
  return es.every(e => e === 'pendiente') ? 'espera' : 'listo';
}

function limpiarTimers() { S.timers.forEach(clearTimeout); S.timers = []; }
const despues = (ms, fn) => new Promise(ok => { S.timers.push(setTimeout(() => { sinDetener('La llegada de un personaje', () => fn?.()); ok(); }, ms)); });

function marcar(c, e) {
  S.estados[c.id] = e;
  if (S.vista !== 'carga' || !$('cargaT')) return;
  const g = $('g-' + c.id);
  g?.classList.toggle('t', e === 'trabaja');
  g?.classList.toggle('l', e === 'listo');
  sinDetener('El personaje 3D de la llegada', () => vivos.get('carga:' + c.id)?.estado(e));
  const trabajan = CUADRILLA.filter(x => S.estados[x.id] === 'trabaja');
  if (trabajan.length) $('hace').textContent = trabajan.map(x => `${x.nombre}: ${x.haciendo.toLowerCase()}…`).join(' · ');
  muelle();
}

/* Los personajes llegan uno tras otro hasta el estado que informa la API; no hay sondeo. */
/* Desde la portada o la ficha de la obra (?accion=…, js/inicio.js) se entra a revisar: sin la animación de llegada,
   la cuadrilla queda lista al tiro. La llegada animada se ve al entrar a la plataforma. */
const DIRECTO = new URLSearchParams(location.search).has('accion');

function llegan(lic) {
  const pasos = lic.pasos || {};
  if (DIRECTO) { CUADRILLA.forEach(c => { const f = estadoDe(c, pasos); if (f !== 'espera') marcar(c, f); }); return Promise.resolve(); }
  return Promise.all(CUADRILLA.map((c, i) => {
    const final = estadoDe(c, pasos);
    if (final === 'espera') return null;
    return despues(i * LLEGA_MS, () => marcar(c, 'trabaja'))
      .then(() => despues(TRABAJA_MS, () => marcar(c, final)));
  })).then(() => despues(CIERRE_MS));
}

async function cargar(ronda) {
  const novedades = pedirNovedades();   // en paralelo con la entrada: no la demora
  cargarPresupuesto(ronda);
  let lic;
  try {
    lic = await api.getLicitacion(ID);
  } catch (e) {
    if (ronda === S.ronda) error('No pude saber cómo van los Brickies.', e, () => { escenaCarga(); cargar(ronda); }, true);
    return;
  }
  if (ronda !== S.ronda) return;
  S.lic = lic;
  S.adj = lic.adjudicacion?.oferente || null;
  if ($('cargaT') && lic.n_cotizaciones) $('cargaT').textContent = `Llegó la ${ordinal(lic.n_cotizaciones)} cotización. Los Brickies partieron solos.`;
  muelle();
  if (!lic.n_cotizaciones) {   // recién creada: nadie entra a trabajar, pero Uni muestra las líneas dudosas del itemizado
    const hs = await api.getHallazgos(ID).catch(e => { console.warn('Sin las líneas dudosas del itemizado:', e); return []; });
    if (ronda !== S.ronda) return;
    Object.assign(S, { hallazgos: hs, listo: true });
    return llegar(ronda, novedades, pendientes()[0]?.id || 'primera');
  }

  const hallazgos = api.getHallazgos(ID).then(hs => ({ hs }), e => ({ e }));
  const consultas = api.consultas(ID).catch(e => { console.warn('Sin el estado de las consultas al oferente:', e); return []; });
  await llegan(lic);
  if (ronda !== S.ronda) return;

  if (Object.values(lic.pasos || {}).some(e => e === 'trabajando')) {   // una lectura en curso, no un paso por decidir
    const faltan = Object.entries(lic.pasos || {}).filter(([, e]) => e === 'trabajando').map(([p]) => p);
    $('cargaT').textContent = 'Los Brickies siguen trabajando.';
    const quienes = CUADRILLA.filter(c => c.pasos.some(p => faltan.includes(p))).map(c => c.nombre);
    $('hace').textContent = quienes.length ? `Todavía ${quienes.length === 1 ? 'está' : 'están'} en eso: ${lista(quienes)}.` : 'Todavía hay pasos en curso.';
    E.querySelector('.carga').insertAdjacentHTML('beforeend', `<div class="acc"><button class="si" data-accion="reintentar">Volver a mirar</button></div>`);
    S.reintentar = () => { escenaCarga(); cargar(ronda); };
    return;
  }

  const { hs, e } = await hallazgos;
  const cs = await consultas;
  if (ronda !== S.ronda) return;
  if (e) { error('No pude traer lo que encontraron los Brickies.', e, () => { escenaCarga(); cargar(ronda); }, true); return; }
  S.hallazgos = hs;
  S.consultas = porHallazgo(cs);
  S.listo = true;
  const p = pendientes();
  llegar(ronda, novedades, p.length ? p[0].id : 'dell');
}

/* reiniciar: «Repetir la llegada» vuelve la demo a su estado inicial en la API antes de cargar. */
async function llegada({ reiniciar = false } = {}) {
  const ronda = ++S.ronda;
  S.pantalla++;
  clearTimeout(S.temp); limpiarTimers(); soltarSubida(); soltarCreacion(); S.historico = null;
  S.ppto = null; S.respaldo = null;
  soltarAcad();
  Object.assign(S, { lic: null, hallazgos: [], listo: false, vista: 'carga', preset: 'equilibrado', adj: null, estados: {}, consulta: null, consultas: {}, nuevos: null, cady: cady0(), registro: null, sinonimos: null, borrar: null, cierre: null,
    version: null, versiones: null, rondas: null, mejor: null, norm: null });
  S.bitacora = null;
  S.condiciones = null;
  Object.assign(S, { elegir: null, elegidos: {} });
  S.catalogo = S.ensenar = null;
  escenaCarga();
  muelle();
  vigilar('carga', 'La llegada', TOPE_LLEGADA_MS, () => !!E.querySelector('.carga button:not([disabled])'));   // ya ofrece cómo seguir
  if (reiniciar) {
    try {
      await api.reiniciar(ID);
    } catch (e) {
      if (ronda === S.ronda) error('No pude reiniciar la demo.', e, () => llegada({ reiniciar: true }), true);
      return;
    }
    if (ronda !== S.ronda) return;
  }
  cargar(ronda);
}

/* ---------- acciones ---------- */

/* El avance solo tras decidir: los botones que tenían el foco ya no están, así que el foco pasa al titular nuevo. */
function avanzar(id) {
  ir(siguiente(id));
  if (document.activeElement === document.body) enfocarTitulo();
}

async function decidir(h, d) {
  E.querySelectorAll('#acciones button').forEach(b => { b.disabled = true; });
  /* Manda que la persona siga en este hallazgo (y en esta llegada): volver a pintarlo mientras se guarda (llega la corrida
     del agente o la memoria) sube S.pantalla, pero no cuenta como irse. */
  const ronda = S.ronda, aqui = () => ronda === S.ronda && S.vista === h.id;
  vigilar('decision', 'Guardar la decisión', TOPE_MS, () => !E.querySelector('#acciones') || !!E.querySelector('#acciones button:not([disabled])'));
  try {
    const r = await api.decidir(h.id, d, ID);
    Object.assign(h, r || {}, { estado: r?.estado || (d === 'confirmar' ? 'confirmada' : 'descartada') });
  } catch (e) {
    if (aqui()) error('No pude guardar tu decisión.', e, () => ir(h.id));
    return;
  }
  if (h.tipo === 'codigo_dudoso') S.sinonimos = null;   // aprendió u olvidó: se vuelve a pedir al abrir el panel
  if (!aqui()) { muelle(); return; }
  const aprendio = h.tipo === 'codigo_dudoso' && h.estado === 'confirmada' && h.sinonimo_aprendido;
  /* El avance se programa antes de pintar: ni la escena ni la reacción del personaje lo pueden impedir. */
  clearTimeout(S.temp);
  S.temp = setTimeout(() => avanzar(h.id), aprendio ? AVANCE_APRENDI_MS : AVANCE_MS);
  try { ir(h.id); } catch (e) { console.warn('Guardé tu decisión, pero no pude mostrarla; sigo al siguiente igual.', e); }
  /* En pantallas bajas la respuesta queda bajo el muelle y se va antes de verla: se baja lo justo para que se lea. */
  const resp = E.querySelector('.resp'), fin = aprendio ? resp?.nextElementSibling || resp : resp;
  const sobra = fin ? fin.getBoundingClientRect().bottom - (E.getBoundingClientRect().bottom - 72) : 0;
  if (sobra > 0 && E.clientHeight) E.scrollBy?.({ top: sobra, behavior: 'smooth' });   // sin diseño (pruebas), nada
  sinDetener('La reacción del personaje 3D', () => vivos.get('lado:' + integranteDe(h)?.id)?.reaccionar(d === 'confirmar' ? 'si' : 'no'));
}

/* ---------- respaldo: nunca una pantalla quieta ---------- */

/* Si lo que se pidió no continúa en ms (la API no responde o algo se cortó entre un cambio y lo que venía después),
   aparece una salida al final de la escena. tipo: carga | decision | adjudicacion (res.salida); que: para la consola.
   sigue(): true si ya continuó o si la escena ya ofrece cómo seguir. Si la persona se fue a otra escena, nada. */
function vigilar(tipo, que, ms, sigue) {
  const ronda = S.ronda, vista = S.vista;
  setTimeout(() => {
    if (ronda !== S.ronda || S.vista !== vista || $('salidaq') || sigue()) return;
    console.warn(`${que} no continuó en ${ms / 1000} s; ofrezco una salida.`);
    const enCarga = tipo === 'carga';
    const html = res.salida(tipo, enCarga ? { seguir: S.listo, mirar: !S.listo } : { seguir: tipo === 'decision' });
    (E.querySelector(enCarga ? '.carga' : '.dice') || E).insertAdjacentHTML('beforeend', html);
  }, ms);
}

/* «Volver a mirar»: en la llegada, la parte de nuevo; en otra escena, la vuelve a pintar (los botones quedan como
   corresponde al estado de ahora). «Seguir →»: al siguiente hallazgo (o, en la llegada, al primero). */
function salidaLenta(r) {
  if (S.vista === 'carga') return S.listo ? ir(siguiente(null)) : llegada();
  if (r === 'seguir') return ir(siguiente(porId(S.vista)?.id ?? null));
  ir(S.vista);
}

async function pedirConsulta(h) {
  clearTimeout(S.temp);   // leer el borrador no debe cortarse por el avance automático
  S.consulta = { hid: h.id, estado: 'cargando' };
  pintarConsulta(h);
  let nuevo;
  try {
    nuevo = { hid: h.id, estado: 'listo', datos: await api.consulta(ID, h.id) };
  } catch (e) {
    nuevo = { hid: h.id, estado: 'error', error: e };
    console.error(e);
  }
  if (S.consulta?.hid !== h.id) return;
  S.consulta = nuevo;
  pintarConsulta(h);
  if (document.activeElement === document.body)   // el botón quedó deshabilitado mientras redactaba: el foco, al borrador
    E.querySelector('.consulta [data-accion=copiar-consulta], .consulta [data-accion=cerrar-consulta]')?.focus();
  E.querySelector('.consulta')?.scrollIntoView?.({ block: 'nearest', behavior: 'smooth' });
}

async function copiarConsulta() {
  const d = S.consulta?.datos;
  if (!d) return;
  const txt = `Para: ${d.oferente}\nAsunto: ${d.asunto}\n\n${d.cuerpo}`;
  let ok = false;
  try { await navigator.clipboard.writeText(txt); ok = true; } catch { /* sin portapapeles */ }
  const s = $('copiado');
  if (s) s.textContent = ok ? 'Copiado.' : 'No pude copiar: selecciona el texto y cópialo a mano.';
}

/* ---------- la consulta después del borrador: enviada, la respuesta y lo que cambió ---------- */

const porHallazgo = cs => Object.fromEntries((cs || []).map(k => [k.hallazgo_id, k]));

async function releerConsultas() {
  const ronda = S.ronda;
  try {
    const cs = await api.consultas(ID);
    if (ronda === S.ronda) S.consultas = porHallazgo(cs);
  } catch (e) { console.warn('Sin el estado de las consultas al oferente:', e); }
}

/* «Ya la envié»: la persona la mandó desde su correo; se registra con el asunto y el cuerpo del borrador. */
async function marcarEnviada(h) {
  const c = S.consulta, ronda = S.ronda;
  if (c?.hid !== h.id || c.estado !== 'listo') return;
  Object.assign(c, { estado: 'marcando', aviso: null });
  pintarConsulta(h);
  try {
    const k = await api.marcarConsultaEnviada(ID, h.id, c.datos.asunto, c.datos.cuerpo);
    if (ronda !== S.ronda) return;
    S.consultas[h.id] = k;
    alDia();
    if (S.consulta === c) S.consulta = null;
  } catch (e) {
    console.error(e);
    if (e?.status === 409) await releerConsultas();   // ya respondida en otra parte: al cerrar se ve como quedó
    if (S.consulta !== c) return;
    Object.assign(c, { estado: 'listo', aviso: textoError(e) });
    if (S.vista === h.id) { pintarConsulta(h); E.querySelector('[data-accion=consulta-enviada]')?.focus(); }
    return;
  }
  if (S.vista !== h.id) return;
  pintarConsulta(h);
  E.querySelector('#consultaP .consulta')?.focus({ preventScroll: true });
}

function abrirRespuesta(h) {
  clearTimeout(S.temp);
  S.consulta = { hid: h.id, estado: 'responde', texto: '', cantidad: '', precio: '', error: null };
  pintarConsulta(h);
  $('rTexto')?.focus();
  E.querySelector('.consulta')?.scrollIntoView?.({ block: 'nearest', behavior: 'smooth' });
}

/* Registra lo que respondió el oferente y vuelve a leer hallazgos y consultas (la corrección los recalcula).
   Si el hallazgo sigue, la escena se vuelve a pintar con sus cifras nuevas; si desapareció, queda como estaba,
   sin botones de decisión, con lo que cambió y «Seguir →» al siguiente. */
async function registrarRespuesta(h) {
  const c = S.consulta, ronda = S.ronda;
  if (c?.hid !== h.id || c.estado !== 'responde') return;   // sin doble envío
  c.error = resp.validar(c, h);
  if (c.error) { pintarConsulta(h); $(resp.campoId(c.error.campo))?.focus(); return; }
  const sigue = siguiente(h.id);
  c.estado = 'registrando';
  pintarConsulta(h);
  let r, hs = null, cs = null;
  try {
    r = await api.responderConsulta(ID, h.id, resp.cuerpo(c, h, S.preset));
    [hs, cs] = await Promise.all([api.getHallazgos(ID), api.consultas(ID)])
      .catch(e => { console.warn('Registré la respuesta, pero no pude releer los hallazgos:', e); return [null, null]; });
  } catch (e) {
    console.error(e);
    if (S.consulta !== c) return;
    Object.assign(c, { estado: 'responde', error: { campo: null, texto: textoError(e) } });
    if (S.vista === h.id) { pintarConsulta(h); E.querySelector('#rForm [type=submit]')?.focus(); }
    return;
  }
  alDia();
  if (ronda !== S.ronda) return;
  const d = r.hallazgo_despues;
  S.hallazgos = hs || (d ? S.hallazgos.map(x => (x.id === h.id ? { ...x, ...d } : x)) : S.hallazgos.filter(x => x.id !== h.id));
  if (cs) S.consultas = porHallazgo(cs); else S.consultas[h.id] = r.consulta;
  if (S.consulta !== c) return muelle();
  Object.assign(c, { estado: 'respondida', r, antes: { ...h, ...(r.hallazgo_antes || {}) }, sigue });
  /* Con otro id (p. ej. de cantidad baja a alta) no se cerró: lo que cambió se cuenta en el hallazgo nuevo. */
  if (r.hallazgo_cambio_id && porId(r.id_nuevo)) c.hid = r.id_nuevo;
  if (S.vista !== h.id) return muelle();
  const ahora = porId(c.hid);
  if (ahora) ir(c.hid);
  else {
    escenaHallazgo(c.antes, false);
    vivos.get('lado:' + integranteDe(c.antes)?.id)?.reaccionar('si');
  }
  $('rResultado')?.focus({ preventScroll: true });
  E.querySelector('#consultaP .consulta')?.scrollIntoView?.({ block: 'nearest', behavior: 'smooth' });
}

/* Antes de adjudicar: cuántas decisiones quedan sin revisar (la recomendación puede cambiar) y una confirmación con el
   nombre del oferente. Adjudicar queda a nombre de la persona: se pide un segundo clic, nunca uno solo. */
function avisoPendHTML() {
  const n = pendientes().length;
  if (!n) return '';
  return `<p class="aviso-pend" role="note"><b>${n === 1 ? 'Queda 1 decisión' : `Quedan ${n} decisiones`} sin revisar.</b> La recomendación puede cambiar cuando las resuelvas. <button class="saltar" data-accion="a-pendientes">Revisarlas primero →</button></p>`;
}
function confAdjHTML() {
  if (!S.confAdj) return '';
  const n = pendientes().length;
  return `<div class="conf-adj" role="group" aria-labelledby="confAdjT"><p id="confAdjT"><b>¿Adjudicar a ${esc(S.confAdj)}?</b> Queda registrada${api.autor() ? ` a nombre de ${esc(api.autor())}` : ''}${n ? ` con ${n === 1 ? '1 decisión pendiente' : `${n} decisiones pendientes`}` : ''}.</p>
    <div class="acc"><button class="si" data-accion="adjudicar-si">Sí, adjudicar</button><button data-accion="adjudicar-no">Cancelar</button></div></div>`;
}
function pintarConfAdj() {
  const c = $('confAdj');
  if (!c) return;
  c.innerHTML = confAdjHTML();
  E.querySelector('[data-accion=adjudicar]')?.toggleAttribute('hidden', !!S.confAdj);
}
function abrirConfAdj() {
  S.confAdj = $('aQuien')?.dataset.valor || null;
  pintarConfAdj();
  E.querySelector('[data-accion=adjudicar-si]')?.focus();
}
E.addEventListener('change', e => { if (S.confAdj && e.target.closest?.('#aQuien')) { S.confAdj = null; pintarConfAdj(); } });

async function adjudicar(oferente) {
  E.querySelectorAll('.acc button').forEach(b => { b.disabled = true; });
  vigilar('adjudicacion', 'Registrar la adjudicación', TOPE_MS, () => !E.querySelector('[data-accion=adjudicar]:disabled'));
  let r;
  try {
    r = await api.adjudicar(ID, oferente, S.preset);
  } catch (e) {
    error('No pude registrar la adjudicación.', e, () => ir('dell'));
    return;
  }
  S.adj = r?.oferente || oferente;
  if (S.estados.cady !== 'trabaja') S.estados.cady = 'listo';   // con la adjudicación, Cady deja de esperar en el muelle
  alDia();
  await ir('dell');
  sinDetener('Bajar al resultado', () => E.querySelector('.resp')?.scrollIntoView?.({ block: 'center' }));   // el resultado y el paso siguiente quedan al final de una escena larga
  E.querySelector('[data-accion=cady]')?.focus({ preventScroll: true });   // el botón que se apretó ya no está: el foco, al paso siguiente
}

function irAIntegrante(cid) {
  if (cid === 'dell' || cid === 'cady') return ir(cid);
  if (cid === 'uni' && S.lic && !S.lic.n_cotizaciones && !pendientes('uni').length) return ir('primera');
  const p = pendientes(cid);
  const h = p[0] || S.hallazgos.find(x => integranteDe(x)?.id === cid);
  ir(h ? h.id : 'vacio:' + cid);
}

E.addEventListener('click', e => {
  const b = e.target.closest('[data-accion]');
  if (!b || b.disabled) return;
  const h = porId(S.vista);
  switch (b.dataset.accion) {
    case 'como': {
      const como = $('como'), y0 = b.getBoundingClientRect().top;
      como.hidden = !como.hidden;
      b.setAttribute('aria-expanded', String(!como.hidden));
      /* Abierto, el lado deja de ir pegado y corre con la escena: si estaba más abajo, el panel
         quedaba fuera de la vista. Se deja el botón donde estaba, bajo el dedo. */
      E.scrollTop += b.getBoundingClientRect().top - y0;
      if (!como.hidden && $('aprendi')) cargarSinonimos();
      break;
    }
    case 'decidir': if (h) (b.dataset.d === 'descartar' && eleg.ofrece(h, api.MOCK) ? abrirElegir(h) : decidir(h, b.dataset.d)); break;
    case 'elegir-si': if (h) confirmarElegida(h); break;
    case 'elegir-ninguna': if (h) { S.elegir = null; decidir(h, 'descartar'); } break;
    case 'elegir-no': S.elegir = null; pintarElegir(); E.querySelector('#acciones [data-d=descartar]')?.focus(); break;
    case 'elegir-reintentar': if (h) abrirElegir(h); break;
    case 'despues': ir(siguiente(h ? h.id : null)); break;
    case 'consulta':   // el mismo botón abre el borrador y lo cierra: no lo vuelve a redactar
      if (h && S.consulta?.hid === h.id) { S.consulta = null; pintarConsulta(h); E.querySelector('[data-accion=consulta]')?.focus(); }
      else if (h) pedirConsulta(h);
      break;
    case 'copiar-consulta': copiarConsulta(); break;
    case 'cerrar-consulta': S.consulta = null; if (h) { pintarConsulta(h); E.querySelector('[data-accion=consulta], [data-accion=llego-respuesta]')?.focus(); } break;
    case 'consulta-enviada': if (h) marcarEnviada(h); break;
    case 'llego-respuesta': if (h) abrirRespuesta(h); break;
    case 'seguir-consulta': ir(S.consulta?.sigue ?? siguiente(null)); enfocarTitulo(); break;
    case 'preset': { const fijar = anclar(`[data-accion=preset][data-p="${b.dataset.p}"]`); S.preset = b.dataset.p; ir('dell').then(fijar); break; }
    case 'adjudicar': abrirConfAdj(); break;
    case 'adjudicar-si': if (S.confAdj) adjudicar(S.confAdj); break;
    case 'adjudicar-no': S.confAdj = null; pintarConfAdj(); E.querySelector('[data-accion=adjudicar]')?.focus(); break;
    case 'a-pendientes': ir(siguiente(null)); enfocarTitulo(); break;
    case 'dell': ir('dell'); enfocarTitulo(); break;
    case 'cady': ir('cady'); break;
    case 'regimen': S.cady.regimen = b.dataset.r; ir('cady'); break;
    case 'vista': S.cady.vista = b.dataset.v; ir('cady'); break;
    case 'autocad': abrirEnAutocad(); break;
    case 'autocad-conectar': conectarAutocad(); break;
    case 'autocad-reiniciar': reiniciarAutocad(); break;
    case 'reintentar': if (S.reintentar) S.reintentar(); break;
    case 'salida': salidaLenta(b.dataset.r); break;
    case 'salir-subida': ir(S.subir?.volver ?? siguiente(null)); break;
    case 'ver-nuevo': S.nuevos = S.subir.nuevos; ir(S.subir.primero); enfocarTitulo(); break;
    case 'sumar': abrirSubida(); break;
    case 'salir-creacion': if (S.crear?.volver) ir(S.crear.volver); else llegada(); break;
    case 'crear-modo': if (S.crear?.estado === 'elige') { modoCreacion(b.dataset.m === 'copia'); ir('crear'); $('cNombre')?.focus(); } break;
    case 'seguir-novedades': ir(S.novedades?.destino ?? siguiente(null)); enfocarTitulo(); break;
    case 'borrar': S.borrar = { estado: 'confirma' }; pintarBorrar('borrar-no'); break;
    case 'borrar-no': S.borrar = null; pintarBorrar('borrar'); break;
    case 'borrar-si': borrarLicitacion(); break;
    case 'registro': abrirRegistro(); break;
    case 'nombre': abrirRegistro('rQuien'); break;   // desde Dell, antes de adjudicar sin nombre
    case 'registro-todo': S.registro.todo = true; pintarRegistro(); break;
    case 'salir-registro': ir(S.registro?.volver ?? siguiente(null)); if (S.vista !== 'dell' && S.vista !== 'cady') enfocarTitulo(); break;
    case 'aprendi-reintentar': cargarSinonimos(); break;
    case 'olvidar': Object.assign(S.sinonimos, { olvidar: b.dataset.id, aviso: null }); pintarAprendi('olvidar-si'); break;
    case 'olvidar-no': S.sinonimos.olvidar = null; pintarAprendi('olvidar', b.dataset.id); break;
    case 'olvidar-si': olvidar(b.dataset.id); break;
    case 'cierre': abrirCierre(); break;
    case 'cierre-aumento': S.cierre.aumentos.push(cie.aumento0()); pintarCierre(`kA${S.cierre.aumentos.length - 1}Descripcion`); break;
    case 'cierre-quitar':
      S.cierre.aumentos.splice(+b.dataset.i, 1);
      if (/^a\d/.test(S.cierre.error?.campo || '')) S.cierre.error = null;
      pintarCierre('kAgregar');
      break;
    case 'cierre-corregir': Object.assign(S.cierre, cie.desdeGuardado(S.cierre.r.cierre), { estado: 'elige', error: null, r: null, guardado: false }); ir('cierre'); $('kMonto')?.focus(); break;
    case 'salir-cierre': ir(S.cierre?.volver ?? siguiente(null)); if (S.vista !== 'dell' && S.vista !== 'cady') enfocarTitulo(); break;
  }
});

E.addEventListener('change', e => {
  if (e.target.dataset.accion === 'lote') { S.cady.lote = e.target.dataset.valor; ir('cady'); }
  if (e.target.dataset.accion === 'vivienda') {   // otra vivienda: otro /inicio; la cabecera la nombra mientras calcula
    const k = S.cady, v = e.target.dataset.valor;
    Object.assign(k, { elegida: v, recolocar: true, fuera: null, vit: k.vits?.find(x => x.id === v) || k.vit });
    ir('cady');
  }
  if (e.target.dataset.accion === 'archivo') elegirArchivo(e.target.files?.[0]);
});

/* Sumar una cotización: el nombre se guarda al escribir (y se le quita el aviso); el formulario se envía con Enter o el botón. */
E.addEventListener('input', e => {
  if (e.target.dataset.accion !== 'nombre-oferente' || !S.subir) return;
  S.subir.oferente = e.target.value;
  if (S.subir.error?.campo === 'oferente') {
    S.subir.error = null;
    $('s-oferente-aviso')?.remove();
    e.target.removeAttribute('aria-invalid');
    e.target.removeAttribute('aria-describedby');
  }
});
E.addEventListener('submit', e => {
  if (e.target.dataset.accion === 'quien') { e.preventDefault(); guardarAutor(); return; }
  if (e.target.dataset.accion !== 'subir') return;
  e.preventDefault();
  enviarCotizacion();
});
/* El RUT de la subida: se guarda al escribir (y se le quita el aviso); al salir del campo queda con puntos y guion. */
E.addEventListener('input', e => {
  if (e.target.dataset.accion !== 'rut-oferente' || !S.subir) return;
  S.subir.rut = e.target.value;
  if (S.subir.error?.campo === 'rut') {
    S.subir.error = null;
    $('s-rut-aviso')?.remove();
    e.target.removeAttribute('aria-invalid');
    e.target.setAttribute('aria-describedby', 'sRutN');
  }
});
E.addEventListener('change', e => {
  if (e.target.dataset.accion !== 'rut-oferente' || !S.subir) return;
  const f = sub.rutFormato(e.target.value);
  if (f) S.subir.rut = e.target.value = f;
});
/* «Es otra»: la partida elegida en el selector y la búsqueda, que vuelve a pintar solo el selector. */
E.addEventListener('change', e => {
  const k = S.elegir;
  if (e.target.dataset.accion !== 'partida' || k?.estado !== 'elige') return;
  k.valor = e.target.dataset.valor;
  if (k.campo === 'partida') { Object.assign(k, { error: null, campo: null }); $('e-aviso')?.remove(); e.target.removeAttribute('aria-invalid'); e.target.removeAttribute('aria-describedby'); }
});
E.addEventListener('input', e => {
  const k = S.elegir, h = porId(S.vista);
  if (e.target.dataset.accion !== 'buscar-partida' || k?.estado !== 'elige' || !h) return;
  k.filtro = e.target.value;
  if (!eleg.opciones(k, h).some(p => p.codigo === k.valor)) k.valor = '';
  if (k.campo === 'partida') { Object.assign(k, { error: null, campo: null }); $('e-aviso')?.remove(); }
  $('eSel').innerHTML = eleg.lista(k, h);
});
/* La respuesta del oferente: lo escrito se guarda al escribir (y se le quita el aviso de ese campo); se registra con
   Enter en una cifra o con el botón. */
E.addEventListener('input', e => {
  const campo = e.target.dataset.campo, c = S.consulta;
  if (e.target.dataset.accion !== 'respuesta' || c?.estado !== 'responde') return;
  c[campo] = e.target.value;
  if (c.error?.campo === campo) {
    c.error = null;
    $(`r-${campo}-aviso`)?.remove();
    e.target.removeAttribute('aria-invalid');
    e.target.removeAttribute('aria-describedby');
  }
});
/* Crear una licitación: lo escrito se guarda al escribir (y se le quita el aviso); la región y el itemizado, al elegirlos. */
E.addEventListener('input', e => {
  const campo = { 'nombre-licitacion': 'nombre', 'obra-licitacion': 'obra' }[e.target.dataset.accion];
  if (!campo || !S.crear) return;
  S.crear[campo] = e.target.value;
  if (S.crear.error?.campo === campo) {
    S.crear.error = null;
    $(`c-${campo}-aviso`)?.remove();
    e.target.removeAttribute('aria-invalid');
    e.target.removeAttribute('aria-describedby');
  }
});
E.addEventListener('submit', e => {
  if (e.target.dataset.accion !== 'responder') return;
  e.preventDefault();
  const h = porId(S.vista);
  if (h) registrarRespuesta(h);
});
E.addEventListener('change', e => {
  if (!S.crear) return;
  if (e.target.dataset.accion === 'itemizado') elegirItemizado(e.target.files?.[0]);
  if (e.target.dataset.accion === 'region') {
    S.crear.region = e.target.dataset.valor;
    if (S.crear.error?.campo === 'region') { S.crear.error = null; pintarCrear('cRegion'); }
  }
});
E.addEventListener('submit', e => {
  if (e.target.dataset.accion !== 'crear') return;
  e.preventDefault();
  enviarLicitacion();
});
/* Cierre del contrato: lo escrito se guarda al escribir (y se le quita el aviso); bajo el monto final, la diferencia con
   lo adjudicado. Al salir de un monto se escribe con sus puntos; la partida de un aumento, al elegirla. */
E.addEventListener('input', e => {
  const t = e.target, k = S.cierre;
  if (t.dataset.accion !== 'cierre-campo' || !k) return;
  const x = t.dataset.i == null ? k : k.aumentos[+t.dataset.i], clave = t.dataset.i == null ? t.dataset.campo : `a${t.dataset.i}.${t.dataset.campo}`;
  if (!x) return;
  x[t.dataset.campo] = t.value;
  if (k.error?.campo === clave) {
    k.error = null;
    $(cie.avisoId(clave))?.remove();
    t.removeAttribute('aria-invalid');
    t.removeAttribute('aria-describedby');
  }
  if (t.id === 'kMonto') $('kMontoDif').textContent = cie.diferencia(k);
});
E.addEventListener('change', e => {
  const t = e.target, k = S.cierre;
  if (!k || k.estado !== 'elige') return;
  if (t.dataset.accion === 'cierre-partida') { const x = k.aumentos[+t.dataset.i]; if (x) x.partida = t.dataset.valor; }
  if (t.dataset.accion === 'cierre-campo' && t.dataset.campo === 'monto' && cie.pesos(t.value)) {
    t.value = cie.formatoPesos(t.value);
    (t.dataset.i == null ? k : k.aumentos[+t.dataset.i]).monto = t.value;
  }
});
E.addEventListener('submit', e => {
  if (e.target.dataset.accion !== 'cerrar-contrato') return;
  e.preventDefault();
  enviarCierre();
});
/* Soltar el archivo: en toda la escena (si no, el navegador lo abriría en lugar de la app); se marca la zona. */
const zonaSoltar = () => ((S.vista === 'subir' && S.subir?.estado === 'elige') || (S.vista === 'crear' && S.crear?.estado === 'elige')
  || (S.vista === 'historico' && S.historico?.estado === 'elige')
  || (S.vista === 'presupuesto' && ['elige', 'confirma'].includes(S.ppto?.estado))
  || (S.vista === 'respaldo' && ['elige', 'confirma'].includes(S.respaldo?.estado))
  ? E.querySelector('.soltar') : null);
E.addEventListener('dragover', e => { const z = zonaSoltar(); if (z) { e.preventDefault(); z.classList.add('encima'); } });
E.addEventListener('dragleave', e => { if (!E.contains(e.relatedTarget)) zonaSoltar()?.classList.remove('encima'); });
E.addEventListener('drop', e => {
  const z = zonaSoltar();
  if (!z) return;
  e.preventDefault();
  z.classList.remove('encima');
  (S.vista === 'crear' ? elegirItemizado : S.vista === 'historico' ? elegirArchivoHist : S.vista === 'presupuesto' ? elegirPpto
    : S.vista === 'respaldo' ? elegirCopia : elegirArchivo)(e.dataTransfer?.files?.[0]);
});

$('muelle').addEventListener('click', e => {
  const b = e.target.closest('[data-accion="muelle"]');
  if (b && !b.disabled) { irAIntegrante(b.dataset.id); if (S.vista !== 'dell' && S.vista !== 'cady') enfocarTitulo(); }
});

$('rep').addEventListener('click', () => llegada({ reiniciar: true }));
$('sumar').addEventListener('click', abrirSubida);
$('quien').addEventListener('click', () => abrirRegistro('rQuien'));

/* Elegir otra licitación abre su enlace: ?licitacion= cambia (se conserva ?mock=1) y todo parte de cero. */
$('obra').addEventListener('change', e => {
  if (e.target.dataset.accion !== 'licitacion') return;
  if (e.target.dataset.valor === CREAR || e.target.dataset.valor === COPIAR) {   // no es una licitación: la cabecera vuelve a mostrar la actual y Uni pide el itemizado (o el nombre de la copia)
    $('obra').innerHTML = licitacionesHTML(S.licitaciones);
    if (!abrirCreacion(e.target.dataset.valor === COPIAR)) $('licSel')?.focus();
    return;
  }
  const u = new URL(location.href);
  u.searchParams.set('licitacion', e.target.dataset.valor);
  location.assign(u.href);
});

conectarSelectores(E);
conectarSelectores($('obra'), document.documentElement);

/* La corrida del agente no gasta (es la última guardada). Si no hay (404) o falla, todo queda con lo fijo.
   Si llega con una escena ya pintada, esa escena se vuelve a pintar para sumarla. */
async function cargarAgente() {
  try {
    S.corrida = await api.agente(ID);
  } catch (e) {
    if (e?.status !== 404) console.warn('Sin la corrida del agente:', e);
    return;
  }
  if (S.listo && !['carga', 'cady', 'subir', 'crear', 'historico', 'cierre', 'invitados', 'bandeja', 'version', 'ronda', 'presupuesto', 'respaldo'].includes(S.vista)) ir(S.vista);
}

/* Si la lista falla (o, en modo ejemplo, trae una sola), la cabecera queda con el texto de siempre. */
async function cargarLicitaciones() {
  try {
    S.licitaciones = await api.licitaciones();
  } catch (e) {
    console.warn('Sin la lista de licitaciones:', e);
    return;
  }
  if (eligeLicitacion()) $('obra').innerHTML = licitacionesHTML(S.licitaciones);
  barra();
  /* En una creada, la escena vacía (lo que se hizo con el itemizado) y la de Dell suman «Borrar esta licitación». */
  if (creada() && S.listo && (S.vista === 'primera' || S.vista === 'dell')) ir(S.vista);
}

cargarAgente();
cargarMemoria();
cargarLicitaciones();
cargarCorreos();
llegada();
/* Mientras carga el 3D no se muestran los dibujos planos de respaldo (se veían un instante antes de los monos): su
   lugar queda reservado y vacío. Si el 3D no llega (sin WebGL, sin three) o tarda más de 6 s, aparecen los dibujos. */
document.body.classList.add('espera3d');
const fin3d = () => document.body.classList.remove('espera3d');
setTimeout(fin3d, 6000);
monos.preparar().then(ok => { if (ok) { vivir(); muelle(); } fin3d(); }, fin3d);
