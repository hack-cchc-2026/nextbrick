/* El tutorial. Con el botón «Tutorial» (o ?guia=1) cada Brickie se presenta a sí mismo sobre una obra de verdad: la
   compra de materiales de Lota (3017-14-LE26) si está y tiene cotizaciones; si no, la obra con más Brickies con pendientes.

   CADA BRICKIE SE PRESENTA: parte directo en Uni, sin saludo, correo, «Tus obras» ni ficha. Cada paso tiene una VOZ (un
   Brickie o Armando): el personaje grande junto al globo es esa voz en 3D, y la cabecera del globo dice su nombre, con su
   color, y su oficio. Orden: Uni, Compi, Billi, Archi (cada uno sobre un pendiente suyo, el más ilustrativo; si no tiene,
   desde su tarjeta de la ficha), Dell (la recomendación) y Cady (su etapa), con un globo cada uno (la flecha pasa al
   siguiente Brickie); cierra Armando: 7 pasos.
   El guion de cada Brickie vive en SU archivo, web/js/guia/<id>.js (contrato en web/js/guia/LEEME.md); aquí solo se
   cargan, se arma el plan y se muestran. Los pasos largos de antes (hola, correo, obra, linea, equipo, hace, fuente,
   decide, pregunta, dell, barata, criterio, adjudica, cady…) siguen en PASOS, con la voz de Armando.

   En algunos pasos ACCIONA la interfaz para mostrarla (se ve el control apretado): abre el borrador de «Preguntarle
   al oferente» sin enviarlo, cambia el criterio de Dell y lo devuelve, abre la lista de oferentes a adjudicar sin
   confirmar. Al dejar el paso (con → o ←, Escape o al salir) lo deshace. Nunca decide, descarta, adjudica, envía ni
   reinicia: eso lo hace la persona, que puede hacer clic dentro del sector iluminado en medio del recorrido; si la
   página cambia por eso, la guía se reubica en el paso que corresponde.

   El plan (qué pasos y en qué página) se arma una vez al partir y queda en sessionStorage con el paso actual: el
   «3 de 7» no cambia y la guía sigue al pasar de página o al recargar (F5 a mitad: vuelve el mismo paso, con su voz).
   Se avanza con →, Espacio, Enter o AvPág y se retrocede con ← o RePág, también de una página a otra; sirve con un
   pasador de diapositivas. Al cambiar de página, quien habla aprieta el enlace que lleva allá y dice adónde va («Te
   dejo con Compi.»); en la página nueva ya está el que sigue. Una tecla que llega mientras tanto queda guardada (una
   sola) y se aplica al llegar. Escape cierra.

   En «Crear» y «Correos» el botón muestra el guion corto de esa página (GUIONES), con Armando. La primera vez, en «Tus
   obras», Armando solo ASOMA en una esquina y ofrece el recorrido; si nadie le hace caso, se va solo.

   Armando y los Brickies son monos 3D (web/js/monos/<id>.js, el renderer de monos3d.js); si el 3D no está, se usa su
   dibujo plano de personajes.js. Hay un solo mono a la vez: al cambiar de voz, el anterior se va (se encoge) y se
   desmonta antes de que entre el siguiente. Armando no tiene pendientes. */

import * as monos from './monos3d.js';
import * as api from './api.js';
import { corto } from './frases.js';
import { svg, CUADRILLA, GUIA, integranteDe } from './personajes.js';

/* Los guiones de cada Brickie (web/js/guia/<id>.js). Se cargan aparte: si uno falla, ese Brickie se presenta con lo
   básico (su nombre y su oficio) y el resto sigue. */
const VOCES = ['uni', 'compi', 'billi', 'archi', 'dell', 'cady'];
const CARGAR = {
  uni: () => import('./guia/uni.js'), compi: () => import('./guia/compi.js'), billi: () => import('./guia/billi.js'),
  archi: () => import('./guia/archi.js'), dell: () => import('./guia/dell.js'), cady: () => import('./guia/cady.js')
};
const GUION = {};
let guionesListos = null;
const cargarGuiones = () => guionesListos ??= Promise.all(VOCES.map(async id => {
  try {
    const m = (await CARGAR[id]()).default;
    if (!m || typeof m.pasos !== 'function') throw new Error(`guia/${id}.js no exporta { id, pasos(ctx) }`);
    GUION[id] = m;
  } catch (e) { console.warn(`El guion de ${id} no cargó: se presenta con lo básico.`, e); }
}));

const VISTO = 'nb.armando.visto.v1';
const RECORRE = 'nb.armando.recorrido.v3';   // {obra, plan, i, cola, pos, hs, correo, hecho, preset0, presetX, antes}
const PRESET = 'nb.preset';                  // el criterio de Dell (inicio.js)
const LOTA = 'licitacion-materiales-proyecto-807-pmu-e-lota-66b9ac';
const LOTA_RESPALDO = 'lota-807-respaldo';   // copia ya cargada, por si falla el correo en vivo   // id fijo de la obra real (reinicio_demo)
const ITEMIZADO = 'Itemizado del estudio';
const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const espera = ms => new Promise(r => setTimeout(r, ms));
const quieto = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const telefono = () => innerWidth < 700;
const normal = t => String(t ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
const sinPunto = t => String(t || '').replace(/\.+$/, '');
const txt = el => (el?.textContent || '').replace(/\s*[→←]\s*$/, '').replace(/^\s*[→←]\s*/, '').replace(/\s+/g, ' ').trim();
const num = v => Number(v).toLocaleString('es-CL', { maximumFractionDigits: 2 });
const clp = v => '$' + Math.round(Number(v)).toLocaleString('es-CL');
const lista = (xs, y = 'y') => xs.length < 2 ? xs.join('') : `${xs.slice(0, -1).join(', ')} ${y} ${xs.at(-1)}`;
const mayus = s => s ? s.charAt(0).toUpperCase() + s.slice(1) : s;
const val = x => typeof x === 'function' ? x() : x;
const presetActual = () => { try { return sessionStorage.getItem(PRESET) || 'equilibrado'; } catch { return 'equilibrado'; } };

/* Tiempos (ms): deben calzar con app.css (#armando). MIRA: lo mínimo que se ve un paso antes de aplicar una tecla
   guardada (si se aprieta → dos veces rápido, el paso del medio alcanza a verse). APRIETA: lo que dura el gesto de
   apretar un control. */
const CAMINA = 700, CAMBIA = 150, ASOMA_SE_VA = 20000, MIRA = 320, APRIETA = 280, MUDA = 220;

const GESTOS = ['salta', 'si'];
const REVISAN = ['uni', 'compi', 'billi', 'archi'];
const quien = id => CUADRILLA.find(c => c.id === id);
/* Quién habla en un paso: un Brickie o Armando (por omisión). */
const vozDe = e => (e?.voz && (e.voz === GUIA.id || quien(e.voz)) ? e.voz : GUIA.id);
const fichaVoz = id => quien(id) || GUIA;
/* «Uni ordena y codifica.»: el nombre y su oficio, como una frase. */
const oficio = c => `${c.nombre} ${c.rol.charAt(0).toLowerCase()}${c.rol.slice(1)}.`;

/* ---------- las páginas (inicio.js) ---------- */

/* Qué página es, por la URL (las mismas reglas de inicio.js). */
function pagina(s = location.search) {
  const q = new URLSearchParams(s);
  if (q.has('correos')) return 'correos';
  if (!q.get('obra')) return q.has('crear') ? 'crear' : 'obras';
  if (q.get('p')) return 'pendiente';
  return { recomendacion: 'recomendacion', lote: 'lote' }[q.get('etapa')] || 'ficha';
}
/* Las direcciones de inicio.js (con ?mock=1 si se está en modo ejemplo). */
function url(q = {}) {
  const u = new URL(location.href);
  u.search = ''; u.hash = '';
  if (api.MOCK) u.searchParams.set('mock', '1');
  for (const [k, v] of Object.entries(q)) u.searchParams.set(k, v);
  return u.pathname + u.search;
}
const aqui = () => location.pathname + location.search;

const enInicio = () => document.body.classList.contains('en-inicio') && !document.body.classList.contains('en-intro');
/* La página terminó de cargar: su título ya no dice «Cargando…» y no hay nada leyéndose. */
const paginaLista = () => {
  const h = $('#inicio h1');
  return enInicio() && !!h && !h.textContent.trim().endsWith('…') && !$('#inicio [aria-busy="true"]');
};

/* El Brickie del pendiente que se ve (su nombre en el costado de la página). */
const brickieEnPantalla = () => CUADRILLA.find(c => c.nombre === txt($('#inicio .rv-lado h2')))?.id || null;

/* ¿La página que se ve es la de este paso? Un pendiente cuenta si es el mismo o si es otro del mismo Brickie (la persona
   decidió y la página pasó sola al siguiente). */
function enSuPagina(e, s = location.search) {
  if (!e) return false;
  const q = new URLSearchParams(s);
  if (pagina(s) !== e.pag) return false;
  if (e.obra && q.get('obra') !== e.obra) return false;
  if (e.pag !== 'pendiente') return true;
  if (q.get('p') === e.p) return true;
  return s === location.search && !!e.b && brickieEnPantalla() === e.b;
}
/* ¿Este enlace lleva a la página del paso? (para apretarlo antes de ir) */
function llevaA(a, e) {
  let u;
  try { u = new URL(a.getAttribute('href'), location.href); } catch { return false; }
  if (u.origin !== location.origin || u.pathname !== location.pathname) return false;
  const q = new URLSearchParams(u.search);
  if (pagina(u.search) !== e.pag || (e.obra && q.get('obra') !== e.obra)) return false;
  return e.pag !== 'pendiente' || q.get('p') === e.p;
}

/* ---------- lo que se ve en pantalla ---------- */

const visible = el => !!el && el.isConnected && !el.closest('[hidden]') && el.getClientRects().length > 0;

/* Lo que se ve en la página de un pendiente. */
const rv = {
  suyo: c => txt($('#inicio .rv-lado h2')) === c.nombre && !!$('#inicio .rv-main h1'),
  /* La primera fuente, corta: el archivo y la fila («cot-b.csv, línea 14»), sin la cita que sigue a los dos puntos. */
  fuente: () => (($('#inicio .rv-main .fm-de')?.textContent || '').replace(/^\s*De dónde lo saqué:\s*/, '').split(' · ')[0] || '').split(': ')[0].trim(),
  boton: s => txt($(`#inicio .rv-acc ${s}`)),
  abierto: () => !!$('#inicio .rv-acc [data-d]'),
  respuesta: () => txt($('#inicio .rv-main .fm-resp.fm-ok'))
};
const sinCotizaciones = () => /^0 cotizaci/.test(txt($('#inicio .fi-datos')));
const cita = t => t && t.length <= 110 ? `«${t.replace(/\.$/, '')}»` : 'lo que ves aquí';

/* Lo que se ve en el ranking de Dell: cada fila con su nombre, puesto, montos y puntaje. */
function ranking() {
  return $$('#inicio .rc-rk > li').map(li => {
    const m = li.querySelector('.rc-m'), s = m?.querySelector('s');
    return {
      nombre: txt(li.querySelector('.rc-n b')), pos: Number(txt(li.querySelector('.rc-p'))) || 0,
      porPrecio: Number((txt(li.querySelector('.rc-n small')).match(/era (\d+)\.º por precio/) || [])[1]) || 0,
      tachado: txt(s), monto: s ? txt(m).replace(txt(s), '').trim() : txt(m), pts: txt(li.querySelector('.rc-pt'))
    };
  });
}
const masBarata = rk => rk.find(o => o.porPrecio === 1) || (rk.some(o => o.porPrecio) ? null : rk.find(o => o.pos === 1));
const presetEn = () => $('#inicio .rc-caja:not(.rc-lat) .rc-crit [aria-pressed="true"]');

/* ---------- cómo se nombran las cosas ---------- */

/* La razón social sin la sociedad: «COMERCIALIZADORA NUEVO DÍA SPA» → «COMERCIALIZADORA NUEVO DÍA». */
const SOCIEDAD = /[\s,]+(s\.?\s?p\.?\s?a\.?|ltda\.?|limitada|s\.\s?a\.?|sa|e\.?i\.?r\.?l\.?|y\s+c[ií]a\.?)\s*$/i;
function empresa(n) {
  let s = String(n || '').trim();
  for (let k = 0; k < 2; k++) s = s.replace(SOCIEDAD, '').trim();
  return s || String(n || '').trim();
}
/* El mismo nombre que muestra la página (frases.js): corto y legible, no la razón social en mayúsculas. */
const oferenteDe = h => corto(h) || empresa(h?.oferente);

/* El nombre de una partida para una frase: si viene todo en mayúsculas, en minúsculas salvo siglas cortas y medidas
   («CONCRETO ASFÁLTICO CA 24» → «Concreto asfáltico CA 24»); si es muy largo, cortado en una palabra. */
const CORTAS = new Set(['de', 'del', 'en', 'y', 'o', 'u', 'e', 'a', 'la', 'el', 'los', 'las', 'con', 'por', 'para', 'sin', 'al']);
function partida(h, max = 66) {
  let n = String(h?.partida_nombre || '').replace(/\s+/g, ' ').trim();
  if (!n) return h?.codigo ? `la partida ${h.codigo}` : 'esa línea';
  if (n === n.toUpperCase() && /\p{Lu}{4}/u.test(n))
    n = mayus(n.split(' ').map(w => /\d/.test(w) || (/^\p{Lu}{1,3}$/u.test(w) && !CORTAS.has(w.toLowerCase())) ? w : w.toLowerCase()).join(' '));
  if (n.length > max) n = n.slice(0, max).replace(/\s+\S*$/, '').replace(/[\s,;:(-]+$/, '') + '…';
  return `«${n}»`;
}
const UNIDAD = { UN: ['unidad', 'unidades'], M2: ['m²', 'm²'], M3: ['m³', 'm³'], ML: ['metro', 'metros'], M: ['metro', 'metros'], KG: ['kilo', 'kilos'], GL: ['global', 'globales'] };
const cantidad = (n, u) => { const x = UNIDAD[String(u || '').toUpperCase()]; return `${num(n)}${x ? ` ${x[n === 1 ? 0 : 1]}` : u ? ` ${String(u).toLowerCase()}` : ''}`; };
const textoDeFuentes = h => (h?.fuentes || []).map(f => f.texto || '').join(' · ');
/* ¿Billi comparó contra los otros oferentes (sin precios pagados) o contra lo que la empresa pagó? */
const contraOferentes = h => h?.pu_mediana_oferentes != null || /otros \d+ oferentes|sin precios pagados/i.test(textoDeFuentes(h));
const nOtros = h => Number((textoDeFuentes(h).match(/otros (\d+) oferentes/) || [])[1]) || 0;
function readjudicadas(h) {
  const adj = h?.adjudicaciones || [];
  return { n: adj.length, k: h?.readjudicadas ?? adj.filter(a => a.readjudicada).length };
}

/* Qué encontró, con las cifras de la obra. */
function encontro(h, c) {
  if (!h) return '';
  const of = oferenteDe(h), it = partida(h);
  switch (h.tipo) {
    case 'codigo_dudoso': {
      const seg = h.confianza != null && h.confianza > 0 ? `, con ${Math.round(h.confianza * 100)} % de seguridad` : '';
      if (h.oferente === ITEMIZADO) return h.codigo
        ? `En el itemizado, «${h.texto_original}» la leyó como ${it}${seg}. Te pide confirmarlo.`
        : `En el itemizado, «${h.texto_original}» no calza con ninguna partida conocida. No adivina: te la deja a ti.`;
      return h.codigo
        ? `${of} escribió «${h.texto_original}» y Uni la leyó como ${it}${seg}. Te pide confirmarlo antes de comparar.`
        : `${of} escribió «${h.texto_original}» y Uni no la pudo emparejar con ninguna línea del itemizado. No adivina: te la deja a ti.`;
    }
    case 'iva_o_moneda': {
      const m = h.moneda_iva || {};
      if (h.motivo === 'sospecha_iva') return `Sospecha que ${of} cotizó con IVA: el total ${clp(h.valor)}, sin IVA, sería ${clp(h.referencia)}. Te pregunta antes de corregir.`;
      const como = [(m.moneda_original || h.unidad) === 'UF' ? 'en UF' : '', m.iva_original === 'incluido' ? 'con IVA' : ''].filter(Boolean).join(' y ');
      return `La cotización de ${of} venía ${como || 'en otra moneda'}; Uni la llevó a pesos netos: ${clp(h.referencia)}.`;
    }
    case 'omision': {
      const otros = (h.comparacion || []).filter(x => !x.omitio && x.oferente !== h.oferente).length;
      const pide = h.unidad && h.referencia != null ? `El itemizado pide ${cantidad(h.referencia, h.unidad)}` : 'El itemizado la pide';
      return `${of} no cotizó ${it}. ${pide}${otros ? ` y otros ${otros} oferentes sí la cotizaron` : ''}.`;
    }
    case 'cantidad_baja': case 'cantidad_alta':
      return `${of} cotizó ${cantidad(h.valor, h.unidad)} de ${it}; los demás cotizan unos ${cantidad(Math.round(h.referencia), h.unidad)}.`;
    case 'exclusion':
      return `${of} deja fuera ${it}${h.texto_original && h.texto_original.length <= 90 ? `. Lo dice su cotización: «${sinPunto(h.texto_original)}»` : ''}.`;
    case 'global_sin_desglose':
      return `${of} cotizó ${it} como un global de ${clp(h.valor)}, sin desglose. El itemizado pide ${cantidad(h.referencia, h.unidad)}.`;
    case 'validez_corta':
      return `La oferta de ${of} vale ${num(h.valor)} días; ${/adjudicaci/i.test(textoDeFuentes(h)) ? `adjudicar tomaría unos ${num(h.referencia)}` : `la empresa pide al menos ${num(h.referencia)}`}.`;
    case 'anticipo_alto':
      return `${of} pide ${num(h.valor)} % de anticipo; el máximo de la empresa es ${num(h.referencia)} %.`;
    case 'plazo_mayor':
      return `${of} ofrece ${num(h.valor)} días de plazo; el estudio pide ${num(h.referencia)}.`;
    case 'precio_fuera_de_rango': {
      const pu = h.pu_ofertado ?? h.valor, med = h.pu_mediana_oferentes ?? h.pu_historico_mediana ?? h.referencia;
      if (pu == null || !med) break;
      const r = pu / med, cuanto = r < 1 ? `un ${Math.round((1 - r) * 100)} % menos` : r >= 2 ? `${num(Math.round(r * 10) / 10)} veces eso` : `un ${Math.round((r - 1) * 100)} % más`;
      const n = nOtros(h);
      return contraOferentes(h)
        ? `${of} cobra ${clp(pu)} por ${it}. La mediana de ${n ? `los otros ${n} oferentes` : 'los otros oferentes'} es ${clp(med)}: cobra ${cuanto}.`
        : `${of} cobra ${clp(pu)} por ${it}. Lo que ya pagaste en otras obras (mediana, en UF de hoy) es ${clp(med)}: cobra ${cuanto}.`;
    }
    case 'ficha_proveedor': {
      const { n, k } = readjudicadas(h), cs = h.contratos || [];
      const lota = G.R?.obra?.lota ? ' (datos públicos de Mercado Público)' : '';
      if (n && k) return `${of}: en el historial de adjudicaciones que cargaste${lota}, ${k} de sus ${n} adjudicaciones se readjudicaron a otro proveedor. El motivo no está en el dato público.`;
      if (n) return `${of} tiene ${n} adjudicaciones en el historial que cargaste, ninguna readjudicada.`;
      if (cs.length) {
        const malos = cs.filter(x => x.aumento_pct > 0 || x.atraso_dias > 0).length;
        return malos ? `En ${malos} de sus ${cs.length} contratos contigo, ${of} terminó con aumentos de obra o atrasos.`
          : `${of} cerró sus ${cs.length} contratos contigo sin aumentos ni atrasos.`;
      }
      break;
    }
  }
  const t = txt($('#inicio .rv-main h1'));
  return t && rv.suyo(c) ? `Encontró esto: ${cita(t)}.` : '';
}

/* Qué hace cada uno que revisa, en una frase (según lo que revisó en esta obra). */
function hace(c, h) {
  switch (c.id) {
    case 'uni': return h?.tipo === 'iva_o_moneda' ? 'Lee cada cotización como llega y la lleva a pesos netos, sin IVA.'
      : 'Lee cada cotización como llega y empareja cada línea con el itemizado.';
    case 'compi': return /validez|anticipo|plazo/.test(h?.tipo || '') ? 'Revisa las condiciones de cada oferta: plazo, validez y anticipo.'
      : 'Pone lado a lado lo que cotiza cada oferente contra lo que pide el itemizado.';
    case 'billi': return h && contraOferentes(h) ? 'Compara cada precio con el de los otros oferentes: esta compra no trae precios pagados con que comparar.'
      : 'Compara cada precio con lo que la empresa ya pagó en otras obras, llevado a UF de hoy.';
    case 'archi': return h && readjudicadas(h).n ? 'Mira el historial de cada oferente.' : 'Recuerda cómo le fue antes a cada oferente.';
  }
  return '';
}
/* Hace en la ficha (sin pendiente a la vista). */
const HACE_FICHA = {
  uni: 'Lee cada cotización como llega y empareja cada línea con el itemizado.',
  compi: 'Pone lado a lado lo que cotiza cada oferente contra lo que pide el itemizado.',
  billi: 'Compara cada precio con el de los demás o con lo que ya pagaste.',
  archi: 'Recuerda cómo le fue antes a cada oferente.'
};

/* La prueba que muestra (el paso «de dónde lo saca»). */
function prueba(h) {
  const barras = !!$('#inicio .rv-main .rv-ev .ev-barras');
  if (!txt($('#inicio .rv-main .rv-ev'))) return '';
  const of = oferenteDe(h);
  switch (h?.tipo) {
    case 'codigo_dudoso': return h.codigo ? 'Arriba, cómo venía escrita y cómo la leyó.' : 'Arriba, cómo venía escrita y que no calza con ninguna partida.';
    case 'omision': return barras ? `Las barras son lo que cotizó cada oferente en esa línea; ${of} aparece sin cotizarla.` : 'Arriba, lo que cotizó cada oferente en esa línea.';
    case 'cantidad_baja': case 'cantidad_alta': return barras ? `Las barras son lo que cotizó cada oferente; la de ${of} se sale del resto.` : 'Arriba, lo que cotizó cada oferente.';
    case 'precio_fuera_de_rango': return barras ? `Las barras: su precio y la mediana ${contraOferentes(h) ? 'de los demás' : 'de lo pagado'}.` : 'Arriba, su precio junto a la mediana.';
    case 'ficha_proveedor': return 'Arriba, lo que dice su historial.';
    case 'iva_o_moneda': return 'Arriba, cómo venía y en qué quedó.';
    case 'validez_corta': case 'anticipo_alto': case 'plazo_mayor': return 'Arriba, su condición junto a lo que pide la empresa.';
  }
  return 'Arriba, la prueba.';
}
function fuenteDe(h) {
  const fila = h?.tipo === 'omision' && (textoDeFuentes(h).match(/Itemizado del estudio, fila (\d+)/) || [])[1];
  if (fila && h?.fuente?.archivo) return `el itemizado, fila ${fila}, y ${h.fuente.archivo}`;
  const f = rv.fuente();
  if (f && !/^sin fuente/i.test(f)) return f;
  const a = h?.fuente || {};
  if (!a.archivo) return '';
  return a.fila != null ? `${a.archivo}, ${/\.(csv|pdf)$/i.test(a.archivo) ? 'línea' : 'fila'} ${a.fila}` : a.archivo;
}

/* ---------- los pasos ---------- */

/* Cada paso: buscar() los elementos que se iluminan (si no están, el paso sale igual, sin iluminar nada), titulo y texto
   (texto o función que lee la pantalla). accion(): lo que Armando aprieta al llegar; deshacer(): lo deja como estaba al
   irse. Los de un Brickie se arman con su ficha (c). */
const PASOS = {
  hola: (c, R) => ({ saludo: true, titulo: 'Hola, soy Armando.',
    texto: () => {
      const o = R?.obra;
      const correo = R?.correo ? ' Partamos por el correo que la trajo.' : '';
      if (!o) return 'Te presento a los seis Brickies. Cada uno hace una sola cosa, y tú decides.';
      if (o.lota) return `Te presento a los seis Brickies con una compra real de la Municipalidad de Lota: los materiales del proyecto 807 PMU-E (Mercado Público 3017-14-LE26).${correo}`;
      return `Te presento a los seis Brickies trabajando en ${o.ficticio ? 'una obra de ejemplo' : 'una obra'}: ${o.nombre}. Cada uno hace una sola cosa, y tú decides.${correo}`;
    } }),
  sinobras: () => ({ titulo: 'Todavía no hay obras.',
    texto: 'Cuando tengas una con cotizaciones, te muestro a cada Brickie trabajando en ella.' }),

  /* La bandeja: el correo que creó la obra. */
  correo: (c, R) => {
    const linea = () => {
      const k = R?.correo; if (!k) return null;
      const ls = $$('#inicio .bj-c');
      return ls.find(li => k.asunto && li.textContent.includes(k.asunto)) || ls.find(li => R.obra && li.textContent.includes(R.obra.nombre)) || null;
    };
    return { buscar: () => [linea()], titulo: 'Así llegó: un solo correo.',
      texto: () => {
        const k = R?.correo || {}, codigo = /\[NB:(nueva|licitacion)\]/i.test(k.asunto || '') ? 'El asunto lleva «[NB:nueva]»: con eso' : 'Con el código de obra nueva,';
        const its = k.partidas ? ` (${k.partidas} líneas)` : '';
        if (k.cots) return `${codigo} Uni creó la obra con el itemizado${its} y leyó las ${k.cots} cotizaciones que venían en el mismo correo: ${k.n} adjuntos, sin digitar nada.`;
        return `${codigo} Uni creó la obra con el itemizado${its}. Las cotizaciones llegaron después.`;
      } };
  },

  obra: (c, R) => {
    const fila = () => $(`#inicio .in-obra[data-obra="${CSS.escape(R.obra.id)}"]`);
    return { buscar: () => [fila()], titulo: () => `${sinPunto(txt(fila()?.querySelector('.in-tit')) || R.obra.nombre)}.`,
      texto: () => {
        const f = fila(), n = txt(f?.querySelector('.in-cifras'));
        const os = $$(`#inicio .in-obra[data-obra="${CSS.escape(R.obra.id)}"] .in-origen li`).map(txt);
        const total = Number((n.match(/^\d+/) || [])[0]) || 0;
        const origen = os.length === 1 && Number((os[0].match(/^\d+/) || [])[0]) === total ? `, todas ${os[0].replace(/^\d+\s*/, '')}` : os.length > 1 ? ` (${lista(os)})` : '';
        const quienes = $$(`#inicio .in-obra[data-obra="${CSS.escape(R.obra.id)}"] .in-quien .in-nom`).map(txt);
        return [!n ? '' : /^0\b/.test(n) ? 'Todavía no tiene cotizaciones.' : `Tiene ${n}${origen}.`,
          quienes.length ? `Cada mono es un Brickie con lo que dejó para que decidas: ${lista(quienes)}.` : 'No hay nada pendiente.', 'Entremos.'].filter(Boolean).join(' ');
      } };
  },
  linea: () => ({ buscar: () => [$('#inicio .fi-cab h1'), $('#inicio .fi-datos'), $('#inicio .in-linea')], titulo: 'Esta es su ficha.',
    texto: () => {
      const d = txt($('#inicio .fi-datos')), lugar = txt($('#inicio .fi-cab .in-lugar'));
      const ps = sinPunto(d).split(' · ').filter(Boolean), adj = ps.some(x => /^adjudicada/i.test(x));
      const datos = sinCotizaciones() ? 'Todavía no tiene cotizaciones. '
        : ps.length ? `${mayus(lista(ps.filter(x => !/^adjudicada/i.test(x))))}.${adj ? ' Ya está adjudicada.' : ''} ` : '';
      const donde = lugar.split(' · ').filter(x => x && !/^[a-z_]+$/.test(x)).join(', ');   // sin la especialidad en clave («climatizacion»)
      return `${donde ? `${sinPunto(donde)}. ` : ''}${datos}La línea dice en qué va: cotizaciones, revisión, recomendación, adjudicación y lote.`;
    } }),
  equipo: (c, R) => ({ buscar: () => [$('#inicio .fi-grid')], titulo: 'Seis Brickies, seis oficios.',
    texto: R?.obra?.material
      ? 'Uni, Compi, Billi y Archi revisan cada cotización. Dell junta lo que encontraron y recomienda. Cady trabaja con viviendas: en esta compra no tiene nada que revisar. Veamos uno por uno.'
      : 'Uni, Compi, Billi y Archi revisan cada cotización. Dell junta lo que encontraron y recomienda. Cady revisa el lote después de adjudicar. Uno por uno.' }),
  /* Un Brickie sin pendientes ni decisiones: desde su tarjeta de la ficha. */
  tarjeta: c => ({ buscar: () => [$(`#inicio #ap-${c.id}`)], titulo: oficio(c),
    texto: () => `${HACE_FICHA[c.id]} ${sinCotizaciones() ? 'Aquí espera la primera cotización.'
      : /ya decidiste/i.test(txt($(`#inicio #ap-${c.id} .fi-nada`))) ? 'En esta obra, lo que encontró ya lo decidiste tú.' : 'En esta obra no encontró nada que mostrarte.'}` }),

  /* Un Brickie con un pendiente: qué hace y qué encontró, de dónde lo saca y qué decides tú. */
  hace: c => ({ buscar: () => rv.suyo(c) ? $$('#inicio .rv-main :is(.fm-cod, h1, .rv-det)') : [$('#inicio .rv-lado')],
    titulo: oficio(c),
    texto: () => { const h = hActual(); return `${hace(c, h)} ${rv.suyo(c) ? encontro(h, c) : ''}`.trim(); } }),
  fuente: c => ({ buscar: () => rv.suyo(c) ? $$('#inicio .rv-main :is(.rv-ev, .fm-de)') : [],
    titulo: 'De dónde lo saca.',
    texto: () => {
      const h = hActual(), f = rv.suyo(c) ? fuenteDe(h) : '';
      const cierre = h?.tipo === 'precio_fuera_de_rango' ? 'Puede ser un error o una unidad distinta: por eso lo mira una persona.'
        : h?.tipo === 'ficha_proveedor' && readjudicadas(h).k ? 'No dice que haya incumplido: dice lo que pasó.' : 'No inventa nada.';
      return `${rv.suyo(c) ? prueba(h) : ''} ${f ? `Debajo, la fuente: ${sinPunto(f)}.` : 'Debajo, de dónde lo sacó.'} ${cierre}`.trim();
    },
    accion: () => abrirDetalles(true), deshacer: () => abrirDetalles(false) }),
  decide: c => ({ buscar: () => rv.suyo(c) ? [$('#inicio .rv-acc:not([hidden])'), $('#inicio .rv-main .fm-resp.fm-ok')] : [],
    titulo: () => rv.suyo(c) && !rv.abierto() && rv.respuesta() ? 'Esto ya lo decidiste.' : 'Y aquí decides tú.',
    texto: () => {
      if (!rv.suyo(c)) return `${c.nombre} avisa y muestra la prueba; la decisión es de la persona.`;
      if (!rv.abierto()) return rv.respuesta() ? `${cita(rv.respuesta())}. ${c.nombre} avisó y mostró la prueba; decidiste tú.` : `${c.nombre} avisa y muestra la prueba; la decisión es tuya.`;
      const ops = [rv.boton('[data-d=confirmar]'), rv.boton('[data-d=descartar]'), rv.boton('[data-mn=abrir]')].filter(Boolean).map(t => `«${t}»`);
      const h = hActual(), pregunta = $('#inicio .rv-acc [data-r=consulta]') ? ', o le preguntas al oferente' : '';
      if (h?.tipo === 'ficha_proveedor') return `${lista(ops, 'o')}. Tú decides si su historial pesa en esta compra.`;
      return `${lista(ops, 'o')}${pregunta}. ${c.nombre} avisa y muestra la prueba; no decide por ti.`;
    } }),
  /* «Preguntarle al oferente»: Armando abre el borrador, sin enviarlo; al irse, lo cierra. */
  pregunta: c => ({ buscar: () => [$('#inicio .rv-acc:not([hidden])'), $('#inicio #rvConsulta .consulta')],
    titulo: 'Si tienes dudas, pregúntale.',
    texto: () => {
      const h = hActual(), of = oferenteDe(h), k = $('#inicio #rvConsulta .consulta');
      if (k && k.getAttribute('role') === 'alert') return 'No pude armar el borrador ahora. Igual puedes escribirle tú desde tu correo.';
      if (k && !k.hasAttribute('aria-busy') && k.querySelector('.consulta-c'))
        return `Este es el borrador para ${of}, con las cifras de la prueba. Brickies no le escribe a nadie: lo revisas, lo copias y lo mandas tú. Al seguir, lo cierro.`;
      if (!$('#inicio .rv-acc [data-r=consulta]')) return `${c.nombre} también te arma un borrador para preguntarle al oferente. Brickies no le escribe a nadie: lo mandas tú.`;
      return `${h?.tipo === 'omision' ? `Si no sabes por qué ${of} no la cotizó` : 'Si no sabes qué pasó'}, ${c.nombre} te arma un borrador para preguntarle. Lo abro, sin enviarlo.`;
    },
    accion: async () => {
      if ($('#inicio #rvConsulta .consulta')) return;
      const b = $('#inicio .rv-acc [data-r=consulta]');
      if (!b) return;
      await apretar(b);
      await hasta(() => { const k = $('#inicio #rvConsulta .consulta'); return k && !k.hasAttribute('aria-busy'); }, 15000);
    },
    deshacer: () => cerrarConsulta() }),

  dell: (c, R) => ({ buscar: () => [$('#inicio .rc-caja:not(.rc-lat) .rc-banda'), $('#inicio #rcT'), $('#inicio .rc-caja:not(.rc-lat) .rc-c > .rv-det')],
    titulo: oficio(quien('dell')),
    texto: () => {
      const rk = ranking(), uno = rk.find(o => o.pos === 1)?.nombre, p = txt(presetEn());
      if (!rk.length) return 'Junta lo que encontraron los otros cuatro y ordena las ofertas. Cuando haya ofertas, te recomienda una.';
      const lota = R?.obra?.lota && /nuevo d[ií]a/i.test(uno || '') ? ' Es la misma empresa a la que la Municipalidad de Lota le adjudicó esta compra.' : '';
      return `Junta lo que encontraron los otros cuatro y ordena las ${rk.length} ofertas${p ? ` con el criterio «${p}»` : ''}. Recomienda ${sinPunto(uno)}.${lota}`;
    } }),
  barata: () => ({ buscar: () => [$('#inicio .rc-rk')],
    titulo: () => { const rk = ranking(), b = masBarata(rk); return rk.length > 1 && b?.pos === 1 ? 'Aquí la más barata también gana.' : 'La más barata no siempre gana.'; },
    texto: () => {
      const rk = ranking();
      if (!rk.length) return 'Todavía no hay ofertas que ordenar. Cuando lleguen, aquí ves el puesto de cada una y por qué.';
      if (rk.length < 2) return 'Con una sola oferta no hay con quién comparar. Cuando lleguen más, aquí las ves ordenadas.';
      const b = masBarata(rk);
      if (!b) return 'Cada fila trae su monto, su historial y su puntaje: precio, cantidades, condiciones e historial.';
      const completa = b.tachado ? ` Como no cotizó todo, Dell la compara completa: pasa de ${b.tachado} a ${b.monto}.` : '';
      if (b.pos === 1) return `${sinPunto(b.nombre)} es la más barata y queda primera.${completa} El puntaje junta precio, cantidades, condiciones e historial.`;
      return `${sinPunto(b.nombre)} era la más barata, pero queda ${b.pos}.ª.${completa} Cada puesto viene explicado.`;
    } }),
  /* El criterio: Armando aprieta otro y Dell vuelve a ordenar; al irse, lo devuelve. */
  criterio: () => ({ buscar: () => [$('#inicio .rc-caja:not(.rc-lat) .rc-crit'), $('#inicio .rc-rk')], titulo: 'Tú eliges qué pesa más.',
    texto: () => {
      const R = G.R || {}, ahora = presetActual(), x = R.presetX, p0 = R.preset0;
      const nombre = p => txt($(`#inicio .rc-crit [data-preset="${p}"]`)) || p;
      if (!x || ahora !== x || x === p0 || !R.antes) {
        const ps = $$('#inicio .rc-caja:not(.rc-lat) .rc-crit [data-preset]').map(b => `«${txt(b)}»`);
        return `${ps.length ? `${lista(ps)}: ` : ''}si cambias el criterio, Dell vuelve a ordenar y explica cada puesto.${x && x !== p0 ? ` Mira: aprieto «${nombre(x)}».` : ''}`;
      }
      const antes = R.antes, rk = ranking(), uno0 = antes.find(o => o.pos === 1)?.nombre, uno = rk.find(o => o.pos === 1)?.nombre;
      const orden = l => l.slice().sort((a, b) => a.pos - b.pos).map(o => o.nombre).join('|');
      const puntos = l => l.map(o => `${o.nombre}:${o.pts}`).sort().join('|');
      const vuelvo = ` Al seguir, vuelvo a «${nombre(p0)}».`;
      if (uno && uno !== uno0) return `Con «${nombre(x)}», ${sinPunto(uno)} pasa al primer lugar y ${sinPunto(uno0)} baja. Cada puesto viene explicado.${vuelvo}`;
      if (orden(rk) !== orden(antes)) return `Con «${nombre(x)}» cambia el orden, pero ${sinPunto(uno)} sigue primera.${vuelvo}`;
      if (puntos(rk) !== puntos(antes)) return `Con «${nombre(x)}» cambian los puntajes, pero el orden se mantiene: ${sinPunto(uno)} sigue primera.${vuelvo}`;
      return `Con «${nombre(x)}» el orden no cambia: ${sinPunto(uno)} sigue primera.${vuelvo}`;
    },
    accion: async () => {
      const R = G.R;
      if (!R || !$('#inicio .rc-rk li')) return;
      if (!R.preset0) R.preset0 = presetActual();
      const rk = ranking(), b = masBarata(rk), p0 = R.preset0;
      const x = R.presetX || (b && b.pos !== 1 && p0 !== 'precio' ? 'precio' : p0 !== 'integral' ? 'integral' : 'precio');
      R.presetX = x;
      if (presetActual() === x) { guardarR(); return; }   // ya estaba (se recargó la página en este paso)
      R.antes = rk;
      guardarR();
      const boton = $(`#inicio [data-preset="${x}"]`);
      if (!boton) return;
      await apretar(boton);
      await hasta(() => $(`#inicio [data-preset="${x}"]`)?.getAttribute('aria-pressed') === 'true' && $('#inicio .rc-rk li'), 8000);
    },
    deshacer: async ({ saliendo } = {}) => {
      const R = G.R, p0 = R?.preset0;
      if (!p0) return;
      R.preset0 = R.presetX = R.antes = null;
      guardarR();
      if (presetActual() === p0) return;
      const b = !saliendo && pagina() === 'recomendacion' && $(`#inicio [data-preset="${p0}"]`);
      if (!b) { try { sessionStorage.setItem(PRESET, p0); } catch { /* sigue */ } return; }
      await apretar(b, { mirar: false });
      await hasta(() => $(`#inicio [data-preset="${p0}"]`)?.getAttribute('aria-pressed') === 'true' && $('#inicio .rc-rk li'), 8000);
    } }),
  /* Adjudicar: Armando abre la lista de oferentes, sin elegir ni confirmar. */
  adjudica: () => ({ buscar: () => [$('#inicio #adjudicar'), visible($('#rcQuien-l')) ? $('#rcQuien-l') : null],
    titulo: () => $('#inicio #adjudicar .rc-adj') || !$('#inicio #adjudicar .fm-resp.fm-ok') ? 'Adjudicar es cosa tuya.' : 'Adjudicaste tú.',
    texto: () => {
      const hecho = txt($('#inicio #adjudicar .fm-resp.fm-ok'));
      if (hecho) return `${cita(hecho.split('. ')[0])}. Ni Dell ni nadie adjudica por ti.`;
      if (!$('#inicio #adjudicar .rc-adj')) return 'Cuando haya ofertas, eliges una y confirmas. Ni Dell ni nadie adjudica por ti.';
      const pend = $('#inicio #adjudicar .aviso-pend') ? ' Si quedan decisiones sin revisar, te avisa antes.' : '';
      return `Eliges el oferente en esta lista y confirmas con «Adjudicar». Ni Dell ni nadie adjudica por ti.${pend}`;
    },
    accion: async () => {
      const b = $('#inicio #rcQuien');
      if (!b || b.disabled || b.getAttribute('aria-expanded') === 'true') return;
      await apretar(b);
      await hasta(() => b.getAttribute('aria-expanded') === 'true', 1500);
    },
    deshacer: () => { const b = $('#inicio #rcQuien'); if (b?.getAttribute('aria-expanded') === 'true') b.click(); } }),

  /* Cady en una compra de materiales: no hay vivienda que poner en un lote; lo dice desde la línea de la obra. */
  cadyNo: () => ({ buscar: () => [$('#inicio .in-linea li:last-child')], titulo: oficio(quien('cady')),
    texto: 'Cuando se licita una obra de viviendas, después de adjudicar Cady pone la vivienda en su lote y revisa la norma. Esta es una compra de materiales, sin vivienda: aquí Cady no tiene nada que revisar.' }),
  /* Cady sin adjudicar: lo que hará. Adjudicada: el lote, la norma y el DXF. */
  cady: () => ({ buscar: () => $('#inicio .lt-plano') ? [$('#inicio .rc-c > h1'), $('#inicio .lt-plano')] : [$('#inicio .rc .rc-caja:last-child')],
    titulo: oficio(quien('cady')),
    texto: () => $('#inicio .lt-plano') ? `Pone la vivienda del proyecto en su lote y revisa el plan regulador y la norma. Arriba te dice si cabe: ${cita(txt($('#inicio .rc-c > h1')))}.`
      : 'Después de adjudicar, revisa la vivienda del proyecto en su lote: plan regulador, OGUC y aprobación Minvu. No la mueve: te marca lo que falta y te deja el plano en DXF.' }),
  norma: () => ({ buscar: () => [$('#inicio .lt-dos')], titulo: 'Lo que hay que confirmar.',
    texto: 'Lo que no cumple sale primero, con la norma de donde viene. Al lado, lo que el lote le pide a la vivienda.' }),
  dxf: () => ({ buscar: () => [$('#inicio .rc-c > .fm-acc a[download]')], titulo: 'Y te lo llevas en DXF.',
    texto: 'Lo abres en AutoCAD con la vivienda en su lote.' }),
  fin: () => ({ buscar: () => [$('#armandoBtn')], titulo: 'Esos son los seis Brickies.',
    texto: 'Uni ordena, Compi y Billi comparan, Archi recuerda, Dell recomienda y Cady dibuja. Cada uno te muestra de dónde lo saca. Tú decides. Si me necesitas, estoy aquí arriba.' }),

  /* Un Brickie se presenta: el paso k de su guion (web/js/guia/<id>.js), leído cada vez con lo que hay en pantalla. */
  voz: (c, R, e) => pasoDeGuion(e),

  /* Los guiones cortos de «Crear» y «Correos». */
  partir: () => ({ buscar: () => [$('#inicio .cr-modo')], titulo: 'Partes de un itemizado o de otra obra.',
    texto: 'Si se parece a una que ya tienes, la copias y te ahorras el itemizado.' }),
  campos: () => ({ buscar: () => [$('#inicio #crForm')], titulo: 'Uni ordena el itemizado.',
    texto: 'Le pone a cada línea su código. Al crearla, te llevo a su ficha para sumar la primera cotización.' }),
  correos: () => ({ buscar: () => [$('#inicio .bj-lista') || $('#inicio #bLista')], titulo: 'Lo que llega por correo.',
    texto: 'Uni suma sola las cotizaciones que traen el código de la obra en el asunto. Las que no, te pregunta a cuál van.' }),
  asignar: () => ({ buscar: () => [$('#inicio .bj-c.pide')], titulo: 'Tú le dices a cuál va.',
    texto: 'Con «Asignar» eliges la licitación y el oferente; Uni la lee y los Brickies la revisan.' })
};
const GUIONES = { crear: ['partir', 'campos'], correos: ['correos', 'asignar'] };

/* ---------- los guiones de los Brickies (web/js/guia/<id>.js; contrato en web/js/guia/LEEME.md) ---------- */

/* Lo que se ilumina por omisión cuando habla un Brickie en esa página. */
function sector(id, pag) {
  if (pag === 'ficha') return [$(`#inicio #ap-${id}`)];
  if (pag === 'pendiente') return rv.suyo(quien(id)) ? $$('#inicio .rv-main :is(.fm-cod, h1, .rv-det, .rv-ev, .fm-de)') : [$('#inicio .rv-lado')];
  if (pag === 'recomendacion') return [$('#inicio .rc-caja:not(.rc-lat) .rc-banda'), $('#inicio #rcT'), $('#inicio .rc-rk')];
  if (pag === 'lote') return $('#inicio .lt-demos') ? [$('#inicio .lt-demos')] : $('#inicio .lt-plano') ? [$('#inicio .rc-c > h1'), $('#inicio .lt-plano')] : [$('#inicio .rc .rc-caja:last-child')];
  return [];
}

/* Las ayudas que reciben los guiones en ctx.util (documentadas en web/js/guia/LEEME.md). */
const UTIL = Object.freeze({
  $, $$, txt, esc, clp, num, sinPunto, lista, mayus, cita, cantidad,
  oferenteDe, partida, readjudicadas, contraOferentes, nOtros,
  encontro: (h, id) => encontro(h, quien(id)),
  fuenteDe, prueba, ranking, masBarata, criterio: () => txt(presetEn()), sinCotizaciones,
  rv, suyo: id => rv.suyo(quien(id)), sector, quien, integranteDe,
  apretar, hasta, espera, abrirDetalles
});

/* Lo que recibe pasos(ctx): igual al armar el plan (para contar los pasos) y al mostrar cada globo. */
function ctxDe(id, pag, h, obra = G.R?.obra) {
  const o = obra ? { id: obra.id, nombre: obra.nombre, lota: !!obra.lota, material: !!obra.material } : null;
  return { id, yo: quien(id), pag, h: h || null, obra: o, util: UTIL };
}

/* Si el guion de un Brickie no cargó o falló: se presenta con su nombre y su oficio. */
const respaldo = id => { const c = quien(id); return { titulo: `Hola, soy ${c.nombre}.`, texto: `${c.rol}. ${c.mira}` }; };

/* El paso (uno solo) del guion de un Brickie con ese ctx. */
function pasosDe(id, ctx) {
  let ps = null;
  try { ps = GUION[id]?.pasos(ctx); } catch (e) { console.warn(`El guion de ${id} falló.`, e); }
  ps = (Array.isArray(ps) ? ps : ps ? [ps] : []).filter(p => p && typeof p === 'object' && (p.titulo || p.texto)).slice(0, 1);
  return ps.length ? ps : [respaldo(id)];
}

/* Un texto del guion (string o función) sin que un error rompa el globo. */
const leer = (x, otro = '') => { try { const v = val(x); return v == null || v === '' ? otro : String(v); } catch (e) { console.warn(e); return otro; } };
const elementos = r => (r == null ? [] : r instanceof Element ? [r] : typeof r[Symbol.iterator] === 'function' ? [...r] : []).filter(Boolean);

/* El paso de un Brickie: el k de su guion, leído con lo que hay en pantalla. */
function pasoDeGuion(e) {
  const id = e.b, ctx = ctxDe(id, e.pag, e.pag === 'pendiente' ? hActual() : null);
  const ps = pasosDe(id, ctx), p = ps[Math.min(e.k || 0, ps.length - 1)], r = respaldo(id);
  return {
    titulo: () => leer(p.titulo, r.titulo), texto: () => leer(p.texto, r.texto),
    buscar: () => { try { return p.buscar ? elementos(p.buscar()) : sector(id, e.pag); } catch (err) { console.warn(err); return sector(id, e.pag); } },
    ...(p.accion ? { accion: p.accion } : {}), ...(p.deshacer ? { deshacer: p.deshacer } : {})
  };
}

/* Qué dice quien habla cuando cambia de página (mientras carga): si es otro el que sigue, se lo deja. */
function destino(e) {
  if (!e) return 'Un momento.';
  const sigue = vozDe(e);
  if (sigue !== GUIA.id) return sigue === G.voz ? 'Ya llego.' : `Te dejo con ${quien(sigue).nombre}.`;
  if (e.pag === 'pendiente' && e.b) return `Vamos con ${quien(e.b).nombre}.`;
  return { obras: 'Vamos a «Tus obras».', correos: 'Vamos a los correos.', ficha: 'Vamos a la ficha de la obra.',
    recomendacion: 'Vamos con Dell.', lote: 'Vamos con Cady.' }[e.pag] || 'Un momento.';
}

/* El hallazgo del pendiente que se ve (el del plan o, si la persona pasó a otro, el que está en pantalla). */
const hActual = () => G.hs[new URLSearchParams(location.search).get('p')] || G.hs[G.plan[G.i]?.p] || null;
/* Si el pendiente que se ve no está entre los que guardó el plan, lo pide a la API (GET) para contar su caso. */
async function asegurarH() {
  const q = new URLSearchParams(location.search), p = q.get('p'), obra = q.get('obra');
  if (!p || !obra || G.hs[p]) return;
  try {
    const hs = await Promise.race([api.getHallazgos(obra), espera(6000).then(() => null)]);
    for (const h of hs || []) if (!G.hs[h.id]) G.hs[h.id] = compacto(h);
  } catch { /* sin él, el texto lee la pantalla */ }
}

/* «De dónde lo saqué» y la evidencia: si vienen plegados (<details>), Armando los abre al mostrarlos y los cierra al irse. */
async function abrirDetalles(abrir) {
  const ds = $$('#inicio .rv-main :is(.rv-ev, .fm-de) details, #inicio .rv-main details:is(.rv-ev, .fm-de)');
  if (abrir) {
    const cerrados = ds.filter(d => !d.open);
    if (!cerrados.length) return;
    const s = cerrados[0].querySelector('summary');
    if (s) await apretar(s, { clic: false });
    cerrados.forEach(d => { d.open = true; d.dataset.armando = '1'; });
  } else ds.filter(d => d.dataset.armando).forEach(d => { d.open = false; delete d.dataset.armando; });
}

/* Cierra el borrador que abrió Armando (si todavía se está redactando, lo cierra cuando llega). */
function cerrarConsulta() {
  const p = new URLSearchParams(location.search).get('p');
  const cerrar = () => { const x = $('#inicio #rvConsulta [data-accion=cerrar-consulta]'); if (x) { x.click(); return true; } return false; };
  if (cerrar() || !$('#inicio #rvConsulta .consulta[aria-busy]')) return;
  hasta(() => new URLSearchParams(location.search).get('p') !== p || cerrar(), 15000);
}

/* ---------- el plan del recorrido ---------- */

/* Lo que se guarda de un hallazgo para contar su caso. */
const CAMPOS_H = ['id', 'paso', 'tipo', 'codigo', 'oferente', 'oferente_corto', 'partida_nombre', 'valor', 'referencia', 'unidad', 'fuente',
  'fuentes', 'estado', 'texto_original', 'confianza', 'pu_ofertado', 'pu_mediana_oferentes', 'pu_historico_mediana', 'moneda_iva', 'motivo',
  'diferencia_clp', 'readjudicadas', 'resumen_readjudicaciones', 'delta_pct'];
function compacto(h) {
  const x = {};
  for (const k of CAMPOS_H) if (h[k] != null) x[k] = h[k];
  if (h.comparacion) x.comparacion = h.comparacion.map(c => ({ oferente: c.oferente, omitio: !!c.omitio, ...(c.cantidad != null ? { cantidad: c.cantidad } : {}) }));
  /* contratos_referencia: solo cuántos son (la API trae la lista). */
  const cr = h.contratos_referencia;
  if (cr != null) x.contratos_referencia = Array.isArray(cr) ? cr.length : Number(cr) || 0;
  if (h.adjudicaciones) x.adjudicaciones = h.adjudicaciones.map(a => ({ readjudicada: !!a.readjudicada }));
  if (h.contratos) x.contratos = h.contratos.map(c => ({ aumento_pct: c.aumento_pct, atraso_dias: c.atraso_dias }));
  return x;
}

/* La obra del recorrido: la de Lota si tiene cotizaciones; si no, Los Coigües; si no, la que tiene más Brickies con
   pendientes. Devuelve la licitación y sus hallazgos. */
async function laObra() {
  const ls = await api.licitaciones().catch(() => []);
  const nombre = l => normal(`${l.obra || ''} ${l.nombre || ''}`);
  const lota = ls.filter(l => l.id === LOTA || /\blota\b/.test(nombre(l))).sort((a, b) => (b.id === LOTA) - (a.id === LOTA));
  const coig = ls.filter(l => /coig/.test(nombre(l)));
  const pref = [...lota, ...coig].find(l => l.n_cotizaciones > 0);
  const leer = l => api.getHallazgos(l.id).then(hs => ({ l, hs: hs || [] }), () => ({ l, hs: [] }));
  if (pref) return leer(pref);
  const con = ls.filter(l => l.n_cotizaciones > 0);
  const cand = await Promise.all((con.length ? con : ls).slice(0, 40).map(leer));
  const puntos = x => new Set(x.hs.filter(h => h.estado === 'pendiente').map(h => integranteDe(h)?.id).filter(Boolean)).size * 1000 + (x.l.n_cotizaciones || 0);
  return cand.sort((a, b) => puntos(b) - puntos(a))[0] || null;
}

/* El pendiente más ilustrativo de cada uno que revisa (si no tiene pendientes, uno ya decidido). */
function elegir(hs, uno) {
  const por = b => hs.filter(h => integranteDe(h)?.id === b);
  const sinCodigo = new Set(hs.filter(h => h.tipo === 'codigo_dudoso' && !h.codigo && h.estado === 'pendiente').map(h => h.oferente));
  const nota = {
    uni: h => (h.tipo === 'codigo_dudoso' && h.oferente !== ITEMIZADO ? 2 : h.tipo === 'iva_o_moneda' ? 1 : 0),
    /* Una omisión real (no la que sale porque Uni no emparejó una línea), mejor de la oferta que recomienda Dell y
       mientras más plata deje fuera. */
    compi: h => (h.tipo === 'omision' || /^cantidad/.test(h.tipo) ? 4 : 1) * 1e12 - (sinCodigo.has(h.oferente) ? 3e12 : 0)
      + (uno && h.oferente === uno ? 1e10 : 0) + (h.diferencia_clp || 0),
    /* El precio más lejos de la mediana, en plata por unidad. */
    billi: h => Math.abs((h.pu_ofertado ?? h.valor ?? 0) - (h.pu_mediana_oferentes ?? h.pu_historico_mediana ?? h.referencia ?? 0)),
    archi: h => readjudicadas(h).k * 10 + (h.contratos || []).filter(c => c.aumento_pct > 0 || c.atraso_dias > 0).length
  };
  const r = {};
  for (const b of REVISAN) {
    const xs = por(b), pend = xs.filter(h => h.estado === 'pendiente'), otros = xs.filter(h => h.estado && h.estado !== 'pendiente');
    const pool = pend.length ? pend : otros;
    if (pool.length) r[b] = pool.slice().sort((a, x) => nota[b](x) - nota[b](a))[0];
  }
  return r;
}

async function armarPlan() {
  const [x] = await Promise.all([laObra(), cargarGuiones()]), o = url();
  if (!x) return { obra: null, plan: [{ id: 'hola', pag: 'obras', url: o }, { id: 'sinobras', pag: 'obras', url: o }], hs: {} };
  const l = x.l, id = l.id;
  const porCorreo = l.origen === 'correo' || (l.cotizaciones_por_origen?.correo > 0);
  const [rk, bandeja] = await Promise.all([
    l.n_cotizaciones > 1 ? api.getRanking(id, presetActual()).catch(() => null) : null,
    porCorreo && !api.MOCK ? api.bandeja().catch(() => []) : []
  ]);
  const uno = (rk?.oferentes || []).find(r => r.posicion === 1)?.oferente || null;
  /* El correo que creó la obra (o, si no, el primero que le trajo algo). */
  const cs = (bandeja || []).filter(k => k.licitacion_id === id && k.estado === 'procesado');
  const k = cs.find(k => k.licitacion_creada || (k.adjuntos || []).some(a => /licitaci[oó]n creada/i.test(a.resultado || ''))) || null;
  const correo = k ? {
    asunto: k.asunto || '', n: (k.adjuntos || []).length,
    partidas: (k.adjuntos || []).find(a => /licitaci[oó]n creada/i.test(a.resultado || ''))?.partidas_leidas || l.partidas || 0,
    cots: (k.adjuntos || []).filter(a => /^cotizaci[oó]n/i.test(a.resultado || '') && a.estado === 'cargado').length
  } : null;
  const nombre = l.obra || l.nombre;
  const esLota = id === LOTA || id === LOTA_RESPALDO;   // la que llega por correo o su copia de respaldo: los mismos datos reales
  const obra = { id, nombre, lota: esLota, material: esLota || /\bmateriales?\b/.test(normal(`${l.obra || ''} ${l.nombre || ''}`)),
    ficticio: !!l.ficticio };

  const f = url({ obra: id }), rc = url({ obra: id, etapa: 'recomendacion' }), lt = url({ obra: id, etapa: 'lote' });
  const P = (pid, pag, u, extra = {}) => ({ id: pid, pag, url: u, ...(pag === 'obras' || pag === 'correos' ? {} : { obra: id }), ...extra });
  /* Cada Brickie se presenta (parte directo en Uni, sin saludo, correo, «Tus obras» ni ficha, para no gastar tiempo de
     la presentación): su globo, en su página, con su voz. Cierra Armando en la página de Cady. */
  await cargarGuiones();
  const plan = [];
  const elegidos = elegir(x.hs, uno), hs = {};
  const suyos = (b, pag, u, extra = {}, h = null) => {
    const n = pasosDe(b, ctxDe(b, pag, h, obra)).length;
    for (let k = 0; k < n; k++) plan.push(P('voz', pag, u, { b, voz: b, k, ...extra }));
  };
  for (const b of REVISAN) {
    const h = elegidos[b];
    if (!h) { suyos(b, 'ficha', f); continue; }
    hs[h.id] = compacto(h);
    suyos(b, 'pendiente', url({ obra: id, p: h.id }), { p: h.id }, hs[h.id]);
  }
  suyos('dell', 'recomendacion', rc);
  suyos('cady', 'lote', lt);
  plan.push(P('fin', 'lote', lt, { voz: GUIA.id }));
  return { obra, plan, hs, correo };
}

function leerR() {
  try { const R = JSON.parse(sessionStorage.getItem(RECORRE)); return R && Array.isArray(R.plan) && R.plan.every(e => e.pag && PASOS[e.id]) ? R : null; }
  catch { return null; }
}
function guardarR() {
  try {
    if (!G.R) { sessionStorage.removeItem(RECORRE); return; }
    G.R.hs = Object.fromEntries(Object.entries(G.hs).filter(([k]) => G.plan.some(e => e.p === k)));
    sessionStorage.setItem(RECORRE, JSON.stringify({ ...G.R, plan: G.plan, i: G.i, cola: G.cola, pos: G.pos, hecho: G.hecho }));
  } catch { /* sin almacenamiento, la guía no sigue al cambiar de página */ }
}
const olvidarR = () => { try { sessionStorage.removeItem(RECORRE); } catch { /* sigue */ } };

/* modo: null (cerrado), 'asoma' (ofrece la guía en una esquina) o 'guia' (el recorrido o un guion corto).
   vista: 'paso' (un paso del plan), 'yendo' (cambiando de página o armando el plan) o 'perdido' (la persona fue a una
   página sin pasos). R: el recorrido (null en un guion corto). plan: los pasos. hs: los hallazgos que cuenta.
   ocupado: mostrando un paso, accionando o cambiando de página (las teclas se guardan en cola, una sola).
   hecho: el paso cuya acción está a la vista (para deshacerla al irse). apunta: el control que va a apretar.
   voz: quién habla ahora (un Brickie o 'armando'); monoId: de quién es el mono montado; salto: el próximo movimiento
   del mono es sin caminar (acaba de entrar otro personaje). */
const G = { modo: null, vista: 'paso', i: 0, R: null, plan: [], hs: {}, cola: 0, ocupado: false, esperando: false, navegando: false,
  foco: null, pidiendo: 0, hecho: null, apunta: null, url: '', mono: null, monoId: null, voz: 'armando', salto: false, pos: null,
  gesto: 0, reloj: 0, chao: 0, asomaT: 0 };

const paso = e => PASOS[e.id](quien(e.b), G.R, e);

/* ---------- lo que hay en pantalla ---------- */

const objetivos = p => (p?.buscar ? p.buscar() : []).filter(visible);

async function hasta(cond, ms = 3000) {
  const fin = Date.now() + ms;
  while (Date.now() < fin) { try { if (cond()) return true; } catch { /* sigue */ } await espera(80); }
  try { return !!cond(); } catch { return false; }
}

/* El rectángulo de unos elementos (lo que vive dentro de #inicio, que hace scroll, se recorta a lo visible). */
function rectDe(els) {
  if (!els.length) return null;
  const W = innerWidth, H = innerHeight, pad = 8;
  const rs = els.map(e => {
    const q = e.getBoundingClientRect(), c = e.closest('#inicio')?.getBoundingClientRect();
    return c && getComputedStyle(e).position !== 'fixed' ? { left: q.left, right: q.right, top: Math.max(q.top, c.top), bottom: Math.min(q.bottom, c.bottom) } : q;
  });
  const x1 = Math.max(4, Math.min(...rs.map(q => q.left)) - pad), y1 = Math.max(4, Math.min(...rs.map(q => q.top)) - pad);
  const x2 = Math.min(W - 4, Math.max(...rs.map(q => q.right)) + pad), y2 = Math.min(H - 4, Math.max(...rs.map(q => q.bottom)) + pad);
  if (x2 - x1 < 8 || y2 - y1 < 8) return null;
  return { x: x1, y: y1, w: x2 - x1, h: y2 - y1 };
}

/* Deja el sector a la vista dentro de #inicio: si cabe, centrado (queda aire para Armando y el globo); si no, desde
   arriba. Si ya se ve entero, no se mueve. */
function encuadrar(els) {
  const cont = $('#inicio');
  els = els.filter(e => cont?.contains(e) && getComputedStyle(e).position !== 'fixed');
  if (!els.length) return;
  const rs = els.map(e => e.getBoundingClientRect()), c = cont.getBoundingClientRect();
  const arriba = Math.min(...rs.map(r => r.top)), abajo = Math.max(...rs.map(r => r.bottom));
  const v0 = Math.max(c.top, 0), v1 = Math.min(c.bottom, innerHeight), alto = v1 - v0, h = abajo - arriba;
  if (arriba >= v0 + 8 && abajo <= v1 - 8 && h <= alto * 0.75) return;
  const d = h <= alto * 0.6 ? arriba + h / 2 - (v0 + alto * 0.45) : arriba - v0 - 16;
  if (Math.abs(d) > 4) cont.scrollBy({ top: d, behavior: quieto() ? 'auto' : 'smooth' });
}

/* ---------- la capa ---------- */

function capa() {
  let v = $('#armando');
  if (v) return v;
  v = document.createElement('div');
  v.id = 'armando';
  v.hidden = true;
  v.innerHTML = `<div class="arm-foco" aria-hidden="true"></div><div class="arm-tapa" aria-hidden="true"></div>
    <div class="arm-yo" aria-hidden="true"><div class="arm-mono"></div></div>
    <div class="arm-globo" role="dialog" aria-labelledby="armQ armT" aria-describedby="armX"></div>`;
  document.body.append(v);
  /* Si el globo cambia de tamaño (el texto se relee, llega la letra), se vuelve a acomodar: nunca queda texto afuera. */
  if (typeof ResizeObserver !== 'undefined') new ResizeObserver(() => { if (G.modo === 'guia') reubicar(); }).observe(v.querySelector('.arm-globo'));
  /* Lo oscuro (la tapa) recibe los clics y avanza; el sector iluminado los deja pasar a la página: quien presenta puede
     confirmar, adjudicar o abrir algo en medio del recorrido. */
  v.addEventListener('click', e => {
    const a = e.target.closest('[data-arm]')?.dataset.arm;
    if (a === 'sig') mover(+1);
    else if (a === 'ant') mover(-1);
    else if (a === 'fin') cerrar();
    else if (a === 'guia') empezar(1);
    else if (G.modo === 'guia' && e.target.closest('.arm-tapa, .arm-yo')) mover(+1);   // clic en lo oscuro: sigue
    else if (G.modo === 'asoma' && e.target.closest('.arm-yo')) empezar(1);             // clic en Armando: acepta
  });
  v.addEventListener('keydown', e => {
    if (G.modo === 'asoma' && e.key === 'Escape') { e.preventDefault(); cerrar(); }
  });
  return v;
}

/* El mono de quien habla (Armando o un Brickie) en 3D, con el mismo renderer de los Brickies, o, si no hay, su dibujo
   plano. Uno solo a la vez: el anterior se desmonta (libera su escena) antes de montar el siguiente. */
async function montarMono(id = G.voz) {
  const caja = $('#armando .arm-mono');
  if (G.monoId === id && caja.firstChild) return;
  try { G.mono?.destruir(); } catch (e) { console.warn(e); }
  G.mono = null;
  G.monoId = id;
  caja.innerHTML = svg(id);
  let ok = false;
  try { ok = await Promise.race([monos.preparar(), espera(3000).then(() => false)]); } catch { ok = false; }
  if (!ok || !G.modo || G.monoId !== id || G.mono) return;
  try { G.mono = monos.montar(caja, id, { guia: true }); } catch (e) { console.warn(`${fichaVoz(id).nombre} sigue en plano.`, e); G.mono = null; }
  if (!G.mono) caja.innerHTML = svg(id);
}

/* Texto sobre un color: blanco si se lee bien (contraste 4,5:1), si no, tinta. */
function sobre(hex) {
  const l = c => { c /= 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
  const [r, g, b] = [1, 3, 5].map(k => parseInt(String(hex).slice(k, k + 2), 16) || 0);
  const L = 0.2126 * l(r) + 0.7152 * l(g) + 0.0722 * l(b);
  return 1.05 / (L + 0.05) >= 4.5 ? '#fff' : '#101014';
}
/* El color de quien habla: la cabecera y el borde del globo. */
function pintarVoz(id) {
  const v = capa(), c = fichaVoz(id);
  v.style.setProperty('--voz', c.color);
  v.style.setProperty('--voz-txt', sobre(c.color));
  v.dataset.voz = id;
}

/* Cambia quién habla. Si había otro personaje, se va (se encoge) y entra el nuevo en el lugar del paso: nunca hay dos
   monos a la vez. */
async function ponerVoz(id) {
  const v = capa(), yo = v.querySelector('.arm-yo'), caja = v.querySelector('.arm-mono');
  pintarVoz(id);
  if (G.monoId === id && caja.firstChild) { G.voz = id; return; }
  const habia = !!caja.firstChild && !!G.monoId && !!G.pos;
  G.voz = id;
  if (habia) {
    if (!quieto()) { yo.classList.add('muda'); await espera(MUDA); }
    if (G.voz !== id) return;
    G.salto = true;
  }
  await Promise.race([montarMono(id), espera(700)]);
}

const mono = (f, ...a) => { try { G.mono?.[f]?.(...a); } catch (e) { console.warn(e); } };

/* La cabecera del globo: quién habla (su nombre con su color y su oficio) y en qué paso va. */
function cabHTML(n, total) {
  const c = fichaVoz(G.voz);
  return `<div class="arm-cab"><b id="armQ" class="arm-quien">${esc(c.nombre)}</b><span class="arm-rol">${esc(c.rol)}</span>${n && total > 1 ? `<span class="arm-n" aria-label="Paso ${n} de ${total}">${n} de ${total}</span>` : ''}</div>`;
}

function globoHTML(p, n, total) {
  const primero = n === 1 && p.saludo, ultimo = n === total;
  return `${cabHTML(n, total)}
    <h2 id="armT" tabindex="-1">${esc(val(p.titulo))}</h2>
    <p id="armX">${esc(val(p.texto))}</p>
    <div class="arm-pie">
      ${ultimo ? '<span class="arm-hueco"></span>' : `<button type="button" class="arm-salto" data-arm="fin">${primero ? 'Ahora no' : 'Salir'}</button>`}
      ${n > 1 ? '<button type="button" class="arm-ant" data-arm="ant" aria-label="Paso anterior">←</button>' : ''}
      <button type="button" class="arm-si" data-arm="${ultimo ? 'fin' : 'sig'}">${primero ? 'Vamos →' : ultimo ? 'Terminar' : 'Siguiente →'}</button>
    </div>`;
}
/* Mientras cambia de página o arma el plan: adónde va, sin botones de avanzar (la tecla queda guardada). */
const yendoHTML = (titulo, n, total) => `${cabHTML(n, total)}
    <h2 id="armT" tabindex="-1">${esc(titulo)}</h2>
    <p id="armX" class="arm-va">Un momento<span aria-hidden="true"><i>.</i><i>.</i><i>.</i></span></p>
    <div class="arm-pie"><button type="button" class="arm-salto" data-arm="fin">Salir</button><span class="arm-hueco"></span></div>`;
const perdidoHTML = (i, total) => `${cabHTML(i + 1, total)}
    <h2 id="armT" tabindex="-1">Aquí no tengo qué mostrarte.</h2>
    <p id="armX">Íbamos en el paso ${i + 1}${G.plan[i]?.voz && G.plan[i].voz !== GUIA.id ? `, con ${esc(quien(G.plan[i].voz).nombre)}` : ''}. ¿Volvemos?</p>
    <div class="arm-pie"><button type="button" class="arm-salto" data-arm="fin">Salir</button>
      <button type="button" class="arm-si" data-arm="sig">Seguir →</button></div>`;

const asomaHTML = () => `<h2 id="armT" tabindex="-1">Hola, soy Armando.</h2>
    <p id="armX">Los seis Brickies se presentan con una obra de verdad. ¿Te los muestro?</p>
    <div class="arm-pie"><button type="button" class="arm-salto" data-arm="fin">Ahora no</button>
      <button type="button" class="arm-si" data-arm="guia">Muéstrame →</button></div>`;

/* ---------- dónde se para Armando y dónde va el globo ---------- */

/* Formas del grupo Armando + globo, relativas a su esquina: el globo a su derecha o izquierda (a la altura de la
   cabeza), o encima de él. a: caja de Armando; b: caja del globo; cola: hacia dónde apunta la punta del globo. */
function formas(A, bw, bh) {
  const g = 6, cab = A * 0.36, ay = Math.max(0, bh / 2 - cab), by = ay + cab - bh / 2;
  const fila = [
    { cola: 'izq', a: { x: 0, y: ay }, b: { x: A + g, y: by } },
    { cola: 'der', a: { x: bw + g, y: ay }, b: { x: 0, y: by } }
  ];
  const col = [
    { cola: 'abajo', a: { x: bw * 0.18, y: bh + g }, b: { x: 0, y: 0 } },
    { cola: 'abajo', a: { x: bw * 0.82 - A, y: bh + g }, b: { x: 0, y: 0 } }
  ];
  return (telefono() ? fila : [...fila, ...col]).map(f => ({
    ...f, w: Math.max(f.a.x + A, f.b.x + bw), h: Math.max(f.a.y + A, f.b.y + bh)
  }));
}

const choque = (a, b) => Math.max(0, Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x)) * Math.max(0, Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y));

/* Busca dónde ponerse junto al sector sin taparlo: abajo, arriba, a la derecha o a la izquierda, con el mono lo más
   cerca posible del centro del sector y, si cabe, bajo la barra de arriba (sin tapar el logo). Si nada calza, se queda
   con lo que menos tape. choca: cuánto del sector tapan el globo y el mono (px²). Si ninguna forma cabe en la pantalla,
   usa la más baja, pegada arriba. */
function lugar(r, A, bw, bh, { sobreBarra = false } = {}) {
  const W = innerWidth, H = innerHeight, M = 12, mejor = { pts: Infinity };
  const barra = sobreBarra ? 0 : Math.round($('.top')?.getBoundingClientRect().bottom || 0);
  const fs = formas(A, bw, bh), caben = fs.filter(f => f.w <= W - 2 * M && f.h <= H - 2 * M);
  for (const f of caben.length ? caben : [fs.filter(f => f.w <= W - 2 * M).sort((x, y) => x.h - y.h)[0] || fs[0]]) {
    const cx = f.a.x + A / 2, cy = f.a.y + A / 2;
    const arriba = barra > M && f.h <= H - M - barra - 4 ? barra + 4 : M;
    const lados = r ? [
      [r.x + r.w / 2 - cx, r.y + r.h + M], [r.x + r.w / 2 - cx, r.y - M - f.h],
      [r.x + r.w + M, r.y + r.h / 2 - cy], [r.x - M - f.w, r.y + r.h / 2 - cy]
    ] : [[(W - f.w) / 2, (H - f.h) / 2]];
    for (const [x0, y0] of lados) {
      const x = Math.max(M, Math.min(x0, W - f.w - M)), y = Math.max(arriba, Math.min(y0, H - f.h - M));
      const a = { x: x + f.a.x, y: y + f.a.y, w: A, h: A }, b = { x: x + f.b.x, y: y + f.b.y, w: bw, h: bh };
      let pts = 0, choca = 0;
      if (r) {
        const dx = Math.max(r.x - (a.x + A), 0, a.x - (r.x + r.w)), dy = Math.max(r.y - (a.y + A), 0, a.y - (r.y + r.h));
        choca = choque(a, r) + choque(b, r);
        pts = choca * 4 + Math.hypot(dx, dy);
      }
      if (pts < mejor.pts) Object.assign(mejor, { pts, choca, f, a, b });
    }
  }
  return mejor.f ? mejor : null;
}

/* El sector sin la parte que tapan el globo y el mono: se recorta por el lado donde están (arriba, abajo o a un lado),
   dejando lo más grande que quede libre. */
function recortar(r, l, A) {
  const g = { x: Math.min(l.a.x, l.b.x), y: Math.min(l.a.y, l.b.y) };
  g.r = Math.max(l.a.x + A, l.b.x + l.b.w); g.b = Math.max(l.a.y + A, l.b.y + l.b.h);
  const ops = [
    { x: r.x, y: Math.max(r.y, g.b + 8), w: r.w, h: r.y + r.h - Math.max(r.y, g.b + 8) },   // queda lo de abajo
    { x: r.x, y: r.y, w: r.w, h: Math.min(r.y + r.h, g.y - 8) - r.y },                     // queda lo de arriba
    { x: Math.max(r.x, g.r + 8), y: r.y, w: r.x + r.w - Math.max(r.x, g.r + 8), h: r.h },   // queda lo de la derecha
    { x: r.x, y: r.y, w: Math.min(r.x + r.w, g.x - 8) - r.x, h: r.h }                      // queda lo de la izquierda
  ].filter(o => o.w >= 60 && o.h >= 40 && !choque(o, l.b) && !choque(o, { ...l.a, w: A, h: A }));
  return ops.sort((p, q) => q.w * q.h - p.w * p.h)[0] || r;
}

/* Lleva a Armando a (x, y): si es lejos, trota hacia allá girado hacia donde camina; al llegar, hace su gesto. */
function caminar(x, y, { gesto = true } = {}) {
  const yo = $('#armando .arm-yo'), antes = G.pos;
  G.pos = { x, y };
  if (G.salto) {   // acaba de cambiar el personaje: aparece ya en su lugar y vuelve a crecer
    G.salto = false;
    clearTimeout(G.reloj);
    yo.style.transition = 'none';
    yo.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px)`;
    void yo.offsetWidth;
    yo.style.transition = '';
    requestAnimationFrame(() => yo.classList.remove('muda'));
    mono('estado', 'espera');
    if (gesto) setTimeout(() => mono('reaccionar', 'salta'), quieto() ? 0 : MUDA + 120);
    return;
  }
  yo.classList.remove('muda');
  yo.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px)`;
  if (!antes || quieto()) return;
  const d = Math.hypot(x - antes.x, y - antes.y);
  if (d < 40) return;
  clearTimeout(G.reloj);
  mono('estado', 'trabaja');
  mono('rumbo', Math.abs(x - antes.x) > 30 ? Math.sign(x - antes.x) : 0);
  G.reloj = setTimeout(() => {
    mono('estado', 'espera');
    mono('rumbo', 0);
    if (gesto) mono('reaccionar', GESTOS[G.gesto++ % GESTOS.length]);
  }, CAMINA);
}

/* El sector que se ilumina ahora: el control que va a apretar, o lo que explica el paso. */
function sectorAhora() {
  if (G.apunta) return visible(G.apunta) ? rectDe([G.apunta]) : null;
  if (G.vista !== 'paso') return null;
  const e = G.plan[G.i];
  return e ? rectDe(objetivos(paso(e))) : null;
}

function ubicar({ gesto = false } = {}) {
  if (!G.modo) return;
  const v = $('#armando'), f = v.querySelector('.arm-foco'), b = v.querySelector('.arm-globo'), tapa = v.querySelector('.arm-tapa');
  const W = innerWidth, H = innerHeight, M = 12, tel = telefono();

  if (G.modo === 'asoma') {   // abajo a la izquierda
    const A = tel ? 76 : 112;
    v.style.setProperty('--a', `${A}px`);
    b.style.width = `${Math.min(250, W - 2 * M - A - 6)}px`;
    const piso = H - M;
    const ax = M, ay = piso - A, bw = b.offsetWidth, bh = b.offsetHeight;
    const bx = ax + A + 6, by = Math.max(M, piso - bh);
    b.className = 'arm-globo cola-izq' + (b.classList.contains('cambia') ? ' cambia' : '');
    Object.assign(b.style, { left: `${bx}px`, top: `${by}px` });
    b.style.setProperty('--cola', `${Math.max(18, Math.min(bh - 18, ay + A * 0.36 - by))}px`);
    caminar(ax, ay, { gesto: false });
    mono('mirar', ax + A + 200, ay - 80);
    return;
  }

  let r = sectorAhora();
  const A = tel ? 96 : H < 820 ? 156 : W >= 1600 ? 220 : 184;   // el que habla se luce: a 1280×720 cabe junto al globo; a 1920×1080, más grande
  v.style.setProperty('--a', `${A}px`);
  /* El globo, de su ancho normal y bajo la barra de arriba; si así tapa el sector, más ancho (y más bajo) y, si hace
     falta, también sobre la barra, hasta que no lo tape. */
  const base = tel ? W - 2 * M - A - 6 : W >= 1600 ? 420 : 350;
  const anchos = tel ? [base] : [base, base + 100, base + 190].filter((w, k) => !k || w + A + 6 + 2 * M <= W);
  let l = null, ancho = base;
  probar: for (const sobreBarra of [false, true]) for (const w of anchos) {
    b.style.width = `${w}px`;
    const x = lugar(r, A, b.offsetWidth, b.offsetHeight, { sobreBarra });
    if (x && (!l || x.choca < l.choca - 400)) { l = x; ancho = w; }
    if (l && l.choca < 400) break probar;
  }
  if (b.style.width !== `${ancho}px`) b.style.width = `${ancho}px`;
  if (!l) return;
  /* Si igual tapa algo (el sector es más grande que el espacio libre), ilumina solo lo que queda a la vista. */
  if (r && l.choca >= 400) r = recortar(r, l, A);
  Object.assign(f.style, r
    ? { left: `${r.x}px`, top: `${r.y}px`, width: `${r.w}px`, height: `${r.h}px` }
    : { left: `${W / 2}px`, top: `${H / 2}px`, width: '0px', height: '0px' });
  v.classList.toggle('sin-sector', !r);
  /* La tapa cubre todo menos el sector: ahí los clics llegan a la página. */
  tapa.style.clipPath = r ? `path(evenodd, "M0 0H${W}V${H}H0Z M${Math.round(r.x)} ${Math.round(r.y)}h${Math.round(r.w)}v${Math.round(r.h)}h${-Math.round(r.w)}Z")` : 'none';
  const cambia = b.classList.contains('cambia');
  b.className = `arm-globo cola-${l.f.cola}` + (cambia ? ' cambia' : '');
  Object.assign(b.style, { left: `${Math.round(l.b.x)}px`, top: `${Math.round(l.b.y)}px` });
  b.style.setProperty('--cola', `${Math.round(l.f.cola === 'abajo' ? l.a.x + A / 2 - l.b.x : l.a.y + A * 0.36 - l.b.y)}px`);
  caminar(l.a.x, l.a.y, { gesto });
  if (r) mono('mirar', r.x + r.w / 2, r.y + r.h / 2); else mono('mirar');
}

/* Aprieta un control de la página: lo ilumina, Armando lo mira y se ve apretado; después hace clic (clic: false solo
   lo muestra, p. ej. el enlace de la página a la que va). */
async function apretar(el, { clic = true, mirar = true } = {}) {
  if (!visible(el)) return false;
  if (mirar) {
    G.apunta = el;
    ubicar();
    await espera(quieto() ? 0 : CAMINA * 0.7);
  }
  el.classList.add('arm-aprieta');
  mono('reaccionar', 'si');
  await espera(quieto() ? 60 : APRIETA);
  el.classList.remove('arm-aprieta');
  G.apunta = null;
  if (clic && el.isConnected) el.click();
  return true;
}

/* ---------- el recorrido ---------- */

/* Deja como estaba lo que accionó el paso anterior (saliendo: se va de la página, basta con dejar el estado guardado). */
async function deshacerPaso(op = {}) {
  const k = G.hecho;
  if (k == null) return;
  G.hecho = null;
  const e = G.plan[k];
  try { if (e) await paso(e).deshacer?.(op); } catch (err) { console.warn('Armando no pudo deshacer.', err); }
}

/* Muestra el paso i. Si es de otra página, va para allá (la guía sigue al llegar). sinAccion: se vuelve a mostrar el
   mismo paso porque la página cambió sola (no se repite lo que apretó). */
async function mostrar(i, { sinAccion = false } = {}) {
  const e = G.plan[i];
  if (!e) return;
  if (!enSuPagina(e)) return navegar(i);
  const pedido = ++G.pidiendo;
  G.ocupado = true;
  G.vista = 'paso';
  if (G.hecho != null && G.hecho !== i) await deshacerPaso();
  if (pedido !== G.pidiendo || G.modo !== 'guia') return;
  G.i = i;
  guardarR();
  const v = capa(), b = v.querySelector('.arm-globo');
  b.classList.add('cambia');
  /* El paso se lee DESPUÉS de tener el hallazgo que se ve (si se llegó directo a otro pendiente del mismo Brickie, su
     guion necesita ese hallazgo para decir lo que corresponde a este globo). */
  if (e.pag === 'pendiente') await asegurarH();
  if (pedido !== G.pidiendo || G.modo !== 'guia') return;
  const p = paso(e);
  /* La página puede seguir pintando lo que se explica (el ranking, el plano): se espera un poco. */
  if (p.buscar) await hasta(() => objetivos(p).length > 0, 1500);
  if (pedido !== G.pidiendo || G.modo !== 'guia') return;
  encuadrar(objetivos(p));
  await Promise.all([espera(quieto() ? 0 : CAMBIA), ponerVoz(vozDe(e))]);
  if (pedido !== G.pidiendo || G.modo !== 'guia') return;
  b.setAttribute('aria-modal', 'true');
  b.innerHTML = globoHTML(p, i + 1, G.plan.length);
  G.url = location.href;
  ubicar({ gesto: true });
  requestAnimationFrame(() => b.classList.remove('cambia'));
  b.querySelector('#armT').focus({ preventScroll: true });
  if (p.accion && !(sinAccion && G.hecho === i)) {
    await espera(quieto() ? 0 : CAMINA);
    if (pedido !== G.pidiendo || G.modo !== 'guia') return;
    G.hecho = i;
    guardarR();
    try { await p.accion(); } catch (err) { console.warn('Armando no pudo apretar.', err); }
    if (pedido !== G.pidiendo || G.modo !== 'guia') return;
    G.url = location.href;
    encuadrar(objetivos(p));
    refrescar(true);
    if (!document.activeElement?.closest?.('#armando')) b.querySelector('#armT')?.focus({ preventScroll: true });
  }
  /* Lo que se apretó mientras tanto, de a una tecla, cuando el paso ya se vio. */
  setTimeout(() => {
    if (pedido !== G.pidiendo || G.modo !== 'guia') return;
    G.ocupado = false;
    if (G.cola) { const d = Math.sign(G.cola); G.cola = 0; mover(d); }
  }, quieto() ? 0 : MIRA);
}

/* → / ←: un paso. Si se está mostrando otro o cambiando de página, la tecla queda guardada (una sola: otra tecla no
   salta dos pasos de sorpresa). */
function mover(d) {
  if (G.esperando || (G.modo === 'guia' && G.ocupado)) {
    G.cola = d;
    if (G.R && (G.navegando || G.esperando)) guardarR();
    return;
  }
  if (G.modo !== 'guia') return;
  if (G.vista === 'perdido') return navegar(d > 0 ? G.i : Math.max(0, G.i - 1));
  const j = G.i + d;
  if (j < 0) return;
  if (j >= G.plan.length) return cerrar();
  mostrar(j);
}

/* Cambiar de página con la guía abierta: Armando aprieta el enlace que lleva allá (si está a la vista), dice adónde va y
   el paso queda guardado; la guía sigue allá. Entre dos pendientes de la misma obra cambia sin recargar (como el
   «Siguiente →» de la página). Es solo navegar: nada se decide ni se manda. */
async function navegar(i) {
  if (!G.R) return cerrar();
  const pedido = ++G.pidiendo, e = G.plan[i], desde = G.i;
  G.ocupado = G.navegando = true;
  await deshacerPaso({ saliendo: !(e.pag === 'pendiente' && pagina() === 'pendiente') });
  if (pedido !== G.pidiendo || G.modo !== 'guia') return;
  G.i = i;
  guardarR();
  const enlace = $$('#inicio a[href], .top a[href]').filter(visible).find(a => llevaA(a, e));
  /* Entre pendientes de la misma obra: sin recargar (inicio.js repinta con «atrás/adelante» del navegador). */
  if (e.pag === 'pendiente' && pagina() === 'pendiente' && new URLSearchParams(location.search).get('obra') === e.obra) {
    if (enlace) await apretar(enlace, { clic: false });
    history.pushState({ p: e.p }, '', e.url);
    dispatchEvent(new PopStateEvent('popstate', { state: { p: e.p } }));
    await hasta(() => enSuPagina(e) && paginaLista(), 8000);
    if (pedido !== G.pidiendo || G.modo !== 'guia') return;
    G.navegando = false;
    return mostrar(i);
  }
  yendo(destino(e), i, { hacia: i >= desde ? 1 : -1, apunta: enlace });
  if (enlace) await apretar(enlace, { clic: false });
  else await espera(quieto() ? 0 : 250);
  if (pedido !== G.pidiendo || G.modo !== 'guia') return;
  guardarR();
  location.href = e.url;
}

/* El globo de «voy para allá»: mientras arma el plan o cambia de página. */
function yendo(titulo, i = null, { hacia = 0, apunta = null } = {}) {
  const v = capa(), b = v.querySelector('.arm-globo');
  G.vista = 'yendo';
  G.ocupado = true;
  pintarVoz(G.voz);
  b.removeAttribute('aria-modal');
  b.innerHTML = yendoHTML(titulo, i == null ? 0 : i + 1, G.plan.length);
  G.apunta = apunta && visible(apunta) ? apunta : null;
  ubicar();
  if (!G.apunta && hacia && G.pos && !quieto()) {   // trota hacia el lado al que va
    const A = $('#armando .arm-yo').offsetWidth;
    caminar(hacia > 0 ? Math.min(innerWidth - A - 24, G.pos.x + 160) : Math.max(24, G.pos.x - 160), G.pos.y, { gesto: false });
  }
  b.classList.remove('cambia');
}

/* La persona fue a una página donde el recorrido no tiene pasos: Armando ofrece volver al paso donde iban. */
function perdido(i) {
  const v = capa(), b = v.querySelector('.arm-globo');
  G.vista = 'perdido';
  G.i = i;
  G.ocupado = false;
  b.setAttribute('aria-modal', 'true');
  b.innerHTML = perdidoHTML(i, G.plan.length);
  G.url = location.href;
  ubicar();
  b.classList.remove('cambia');
  b.querySelector('#armT').focus({ preventScroll: true });
}

/* La página cambió sin que Armando la moviera (la persona decidió y pasó sola al siguiente pendiente, eligió otro, o
   volvió con «atrás»): sigue en el paso de esta página más cercano al que iba. */
function reubicarse() {
  G.url = location.href;
  const e = G.plan[G.i];
  const adoptar = x => {
    if (x.pag !== 'pendiente') return;
    const p = new URLSearchParams(location.search).get('p');
    if (!p || p === x.p) return;
    for (const y of G.plan) if (y.b === x.b && y.pag === 'pendiente') Object.assign(y, { p, url: aqui() });
  };
  if (e && enSuPagina(e)) { adoptar(e); return mostrar(G.i, { sinAccion: true }); }
  const ks = G.plan.map((x, k) => (enSuPagina(x) ? k : -1)).filter(k => k >= 0);
  if (!ks.length) return perdido(G.i);
  const j = ks.reduce((a, k) => (Math.abs(k - G.i) < Math.abs(a - G.i) ? k : a));
  adoptar(G.plan[j]);
  G.hecho = null;   // lo que había abierto se fue con la página
  return mostrar(j);
}

/* La página se repintó (una decisión, el criterio, el borrador): el texto se vuelve a leer y Armando se reacomoda. */
let refrescoT = 0;
function programarRefresco() {
  if (G.modo !== 'guia') return;
  clearTimeout(refrescoT);
  refrescoT = setTimeout(() => refrescar(), 160);
}
function refrescar(forzar = false) {
  if (G.modo !== 'guia' || G.vista === 'yendo' || (G.ocupado && !forzar) || G.navegando) return;
  if (G.vista === 'perdido') {
    if (location.href !== G.url && G.plan.some(x => enSuPagina(x))) reubicarse();
    return;
  }
  const e = G.plan[G.i];
  if (!e) return;
  if (location.href !== G.url || !enSuPagina(e)) { if (paginaLista()) reubicarse(); return; }
  const p = paso(e), b = $('#armando .arm-globo'), t = b.querySelector('#armT'), x = b.querySelector('#armX');
  const nt = val(p.titulo), nx = val(p.texto);
  if (t && t.textContent !== nt) t.textContent = nt;
  if (x && x.textContent !== nx) x.textContent = nx;
  ubicar();
}

function teclas(e) {
  if (G.modo !== 'guia' && !G.esperando) return;
  if (e.target.closest?.('input, textarea, select, [contenteditable=""], [contenteditable="true"]')) return;
  if (e.altKey || e.ctrlKey || e.metaKey) return;
  const enBoton = !!e.target.closest?.('#armando button');
  if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); cerrar(); return; }
  const d = { ArrowRight: 1, PageDown: 1, ArrowLeft: -1, PageUp: -1 }[e.key]
    ?? ((e.key === 'Enter' || e.key === ' ') && !enBoton ? 1 : 0);   // en un botón del globo, Enter y Espacio lo aprietan
  if (d) {
    e.preventDefault(); e.stopPropagation();
    if (!e.repeat) mover(d);
    return;
  }
  if (e.key === 'Tab' && G.modo === 'guia') {   // el foco no sale del globo
    const globo = $('#armando .arm-globo'), bs = [...globo.querySelectorAll('button')];
    if (!bs.length) return;
    const k = bs.indexOf(document.activeElement);
    if (!globo.contains(document.activeElement)) { e.preventDefault(); bs[0].focus(); }
    else if (e.shiftKey && k <= 0) { e.preventDefault(); bs.at(-1).focus(); }
    else if (!e.shiftKey && k === bs.length - 1) { e.preventDefault(); bs[0].focus(); }
  }
}

function activar(modo) {
  clearTimeout(G.asomaT);
  G.chao++;
  const v = capa();
  v.classList.remove('chao', 'asoma');
  v.classList.toggle('asoma', modo === 'asoma');
  G.modo = modo;
  v.hidden = false;
  return v;
}

/* Abre la capa de la guía. desde: dónde estaba Armando en la página anterior (camina desde ahí). */
function abrirCapa(desde = null) {
  if (G.modo !== 'guia') G.foco = document.activeElement;
  const v = activar('guia');
  document.body.classList.add('con-armando');
  montarMono();   // el 3D llega cuando esté; mientras, su dibujo plano
  if (desde && !G.pos) {
    const yo = v.querySelector('.arm-yo');
    yo.style.transform = `translate(${Math.round(desde.x)}px, ${Math.round(desde.y)}px)`;
    void yo.offsetWidth;
    G.pos = desde;
  }
  return v;
}

/* El botón «Tutorial», ?guia=1 o «Muéstrame» de la esquina. En «Crear» y «Correos», el guion corto de esa página; en
   las demás, el recorrido de los seis Brickies, que parte en «Tus obras». desde: 0 con saludo, 1 sin él. Con el
   recorrido abierto, vuelve a empezar. */
async function empezar(desde = 0) {
  if (G.esperando) return;
  if (G.modo === 'guia' && G.R) { if (G.vista === 'paso' && !G.ocupado) mostrar(0); return; }
  if (G.modo === 'guia') return;
  const venia = G.modo === 'asoma';
  const corto = GUIONES[pagina()];
  if (corto) {
    if (!venia) await hasta(paginaLista, 30000);
    if (G.modo === 'guia') return;
    G.R = null;
    G.plan = corto.map(id => ({ id, pag: pagina(), url: aqui() }));
    G.cola = 0; G.i = 0; G.hecho = null; G.voz = GUIA.id;
    abrirCapa();
    return mostrar(0);
  }
  G.esperando = true;   // mientras se arma el plan, las teclas se guardan
  G.cola = 0;
  clearTimeout(G.asomaT);
  G.plan = [];
  if (!venia) G.voz = 'uni';   // el recorrido parte en Uni: es quien aparece mientras se arma (desde la esquina sigue Armando)
  abrirCapa();
  yendo('Déjame ver tus obras.');
  let R;
  try { R = await armarPlan(); } catch (e) { console.warn('Armando no pudo armar el recorrido.', e); G.esperando = false; G.R = null; return cerrar(); }
  if (!G.esperando) return;   // se cerró mientras tanto
  G.R = R; G.plan = R.plan; G.hs = { ...(R.hs || {}) }; G.hecho = null; G.i = 0;
  delete R.hs;
  const i = Math.min(desde, G.plan.length - 1);
  if (!enSuPagina(G.plan[i])) { G.esperando = false; return navegar(i); }
  await hasta(paginaLista, 30000);
  if (!G.esperando) return;
  G.esperando = false;
  await mostrar(i);
}

export const abrir = () => empezar(0);

/* Al llegar a una página con el recorrido abierto: dice adónde llegó mientras carga y sigue en el paso guardado. Si la
   página no es la de ese paso (la persona siguió un enlace, o volvió con «atrás»), busca el paso más cercano de esta
   página; si no hay, ofrece volver. */
async function seguirRecorrido(R) {
  G.esperando = true;
  G.R = R; G.plan = R.plan; G.hs = { ...(R.hs || {}) }; G.cola = Math.sign(R.cola || 0); G.hecho = R.hecho ?? null;
  let i = Math.min(R.i ?? 0, G.plan.length - 1);
  G.i = i;
  G.voz = vozDe(G.plan[i]);   // llega ya el que va a hablar
  cargarGuiones();
  abrirCapa(R.pos);
  yendo(destino(G.plan[i]), i);
  await hasta(paginaLista, 30000);
  if (!G.esperando) return;
  G.esperando = false;
  G.navegando = false;
  if (!enSuPagina(G.plan[i])) {
    G.hecho = null;
    const ks = G.plan.map((e, k) => (enSuPagina(e) ? k : -1)).filter(k => k >= 0);
    if (!ks.length) return perdido(i);
    i = ks.reduce((a, k) => (Math.abs(k - i) < Math.abs(a - i) ? k : a));
  }
  await cargarGuiones();
  const e = G.plan[i], p = new URLSearchParams(location.search).get('p');
  if (e.pag === 'pendiente' && p && p !== e.p) for (const y of G.plan) if (y.b === e.b && y.pag === 'pendiente') Object.assign(y, { p, url: aqui() });
  await mostrar(i);
}

/* La primera vez: asoma en la esquina y ofrece la guía, sin tapar nada. */
async function asomar() {
  await hasta(paginaLista, 30000);
  await espera(900);
  if (G.modo || G.esperando || !enInicio()) return;
  G.voz = GUIA.id;
  const v = activar('asoma'), b = v.querySelector('.arm-globo');
  pintarVoz(G.voz);
  b.removeAttribute('aria-modal');
  b.classList.add('cambia');
  b.innerHTML = asomaHTML();
  await montarMono();
  if (G.modo !== 'asoma') return;
  G.pos = null;
  ubicar();
  setTimeout(() => b.classList.remove('cambia'), quieto() ? 0 : 500);
  /* Si nadie le hace caso, se va solo (no vuelve a salir; queda el botón). */
  const irse = () => {
    if (G.modo !== 'asoma') return;
    if (v.matches(':hover') || v.contains(document.activeElement)) { G.asomaT = setTimeout(irse, 4000); return; }
    cerrar();
  };
  G.asomaT = setTimeout(irse, ASOMA_SE_VA);
}

export function cerrar() {
  G.esperando = false;
  if (G.hecho != null) deshacerPaso({ saliendo: false });   // lo que abrió (el borrador, la lista, el criterio) vuelve
  if (!G.modo) {   // aún no se mostraba (cargando la página o armando el plan): solo se olvida el recorrido
    G.R = null; G.cola = 0;
    olvidarR();
    return;
  }
  const eraGuia = G.modo === 'guia';
  G.modo = null;
  G.R = null; G.cola = 0; G.ocupado = false; G.navegando = false; G.apunta = null; G.vista = 'paso';
  olvidarR();
  G.pidiendo++;
  clearTimeout(G.asomaT); clearTimeout(G.reloj); clearTimeout(refrescoT);
  try { localStorage.setItem(VISTO, new Date().toISOString()); } catch { /* sin almacenamiento, la guía vuelve a salir */ }
  const v = $('#armando');
  document.body.classList.remove('con-armando');
  v.classList.add('chao');
  v.querySelector('.arm-tapa').style.clipPath = 'none';
  /* Se despide: un saltito y se va trotando hacia el borde más cercano. */
  const chao = ++G.chao, limpiar = () => {
    if (chao !== G.chao) return;
    v.hidden = true;
    v.classList.remove('chao', 'asoma', 'sin-sector');
    G.mono?.destruir(); G.mono = null; G.monoId = null; G.pos = null; G.salto = false;
    v.querySelector('.arm-yo').classList.remove('muda');
    v.querySelector('.arm-mono').replaceChildren();
  };
  if (quieto() || !G.pos) limpiar();
  else {
    mono('estado', 'espera');
    mono('mirar');
    mono('reaccionar', 'salta');
    setTimeout(() => {
      if (chao !== G.chao || !G.pos) return;
      const A = v.querySelector('.arm-yo').offsetWidth, dir = G.pos.x + A / 2 > innerWidth / 2 ? 1 : -1;
      mono('rumbo', dir); mono('estado', 'trabaja');
      v.querySelector('.arm-yo').style.transform = `translate(${dir > 0 ? innerWidth + 20 : -A - 20}px, ${G.pos.y}px)`;
      setTimeout(limpiar, CAMINA + 100);
    }, 520);
  }
  if (eraGuia) {
    const btn = $('#armandoBtn');
    (visible(btn) ? btn : G.foco)?.focus?.({ preventScroll: true });
  }
}

/* ---------- arranque ---------- */

function boton() {
  if ($('#armandoBtn')) return;
  const b = document.createElement('button');
  b.id = 'armandoBtn';
  b.type = 'button';
  b.setAttribute('aria-label', 'Tutorial: los seis Brickies se presentan');
  b.innerHTML = `<span class="arm-mini" aria-hidden="true">${svg('armando')}</span>Tutorial`;
  b.addEventListener('click', abrir);
  $('.top > span:last-child')?.append(b);
  /* Con el 3D listo, el botón lleva su retrato. */
  monos.preparar().then(ok => {
    const src = ok && monos.retrato('armando');
    if (src) b.querySelector('.arm-mini').innerHTML = `<img src="${src}" alt="" width="24" height="24">`;
  }, () => {});
}

let cuadro = 0;
const reubicar = () => { if (G.modo && !cuadro) cuadro = requestAnimationFrame(() => { cuadro = 0; ubicar(); }); };
addEventListener('resize', reubicar);
document.addEventListener('scroll', reubicar, true);
document.addEventListener('keydown', teclas, true);
/* Volver con «atrás» desde la caché del navegador deja la página como estaba al irse: se recarga para seguir bien. */
addEventListener('pageshow', e => { if (e.persisted && leerR()) location.reload(); });
/* La página cambia sola (una decisión, «atrás», el criterio, el borrador): Armando relee y se reacomoda. */
addEventListener('popstate', () => { if (G.modo === 'guia' && !G.navegando) programarRefresco(); });

function vigilar() {
  const v = $('#inicio');
  if (!v || typeof MutationObserver === 'undefined') return;
  new MutationObserver(() => programarRefresco()).observe(v, { childList: true, subtree: true });
}

function iniciar() {
  boton();
  let visto = null;
  try { visto = localStorage.getItem(VISTO); } catch { /* sigue */ }
  const R = leerR();
  const q = new URLSearchParams(location.search);
  if (R && !q.has('guia')) G.esperando = true;   // desde ya: las teclas que lleguen mientras carga se guardan
  iniciarEn(q, visto, R);
}

/* ?guia=1 arranca el recorrido desde el saludo; un recorrido abierto sigue donde iba; la primera vez, asoma solo en
   «Tus obras». Nunca en la entrada: espera a que la persona entre (body.en-inicio). */
async function iniciarEn(q, visto, R) {
  const pag = pagina();
  if (!(await hasta(() => $('#inicio'), 10000))) { G.esperando = false; return; }
  vigilar();
  if (!q.has('guia') && !R && (pag !== 'obras' || visto)) return;
  if (!(await hasta(enInicio, 30 * 60000))) { G.esperando = false; return; }
  if (q.has('guia')) { G.esperando = false; olvidarR(); return abrir(); }
  if (R) return seguirRecorrido(R);
  asomar();
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', iniciar);
else iniciar();
