/* Lo común a todos los recorridos del front con jsdom: arranque del documento, globals que app.js espera del navegador,
   interceptor de fetch (sirve web/ desde el disco, simula fallas, espera los límites por minuto de la API y anota
   pedidos y respuestas), check/hasta, y ayudantes de la escena (selector propio, muelle, decidir hallazgos).

   jsdom no ejecuta <script type="module">: se crea el documento con web/index.html y se importa web/js/app.js con Node,
   con window, document, location y localStorage del documento puestos como globals.

   Un recorrido es un módulo de recorridos/ que exporta `default async function (t)`, con t = crearEntorno(...).
   Lo esperado sale de las respuestas de la API (o de web/mock/*.json en modo ejemplo), no de textos fijos, salvo las
   frases propias del front. */
import { JSDOM } from 'jsdom';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { createHash } from 'node:crypto';
import { fileURLToPath, pathToFileURL } from 'node:url';

export const REPO = path.resolve(fileURLToPath(new URL('../../../', import.meta.url))) + '/';
export const WEB = REPO + 'web/';
export const LIC = 'mirador-sanitarias';
export const VIT = 'baumax-pequeno-condominio-3p';
export const OFERENTE = 'Montajes Quebrada Verde';   // el de estudio/ejemplos/cotizacion-ejemplo.csv
/* Sin backend, la página vive en un origen inventado: todo lo que no es /api/ se sirve desde web/ en el disco. */
const ORIGEN_EJEMPLO = 'http://nextbrick.prueba/';

/* Límites por IP y por minuto de la API (estudio/src/nextbrick_estudio): pedidos reales de más se responden 429.
   Antes de mandar uno, se espera a que haya cupo, contando también lo que mandaron los recorridos anteriores
   (en un archivo del directorio temporal, por backend). Las respuestas simuladas no gastan cupo. */
const LIMITES = [
  { grupo: 'subidas', max: 3, re: /^POST \/api\/estudio\/licitaciones\/[^/]+\/cotizaciones$/ },
  { grupo: 'crear', max: 5, re: /^POST \/api\/estudio\/licitaciones(\/[^/]+\/copiar)?$/ },
  { grupo: 'borradores', max: 10, re: /^POST \/api\/estudio\/licitaciones\/[^/]+\/hallazgos\/[^/]+\/consulta$/ },
  { grupo: 'respuestas', max: 10, re: /^POST \/api\/estudio\/licitaciones\/[^/]+\/hallazgos\/[^/]+\/consulta\/(enviada|respuesta)$/ },
  { grupo: 'historico', max: 5, re: /^(POST|DELETE) \/api\/estudio\/historico/ },
  { grupo: 'agente', max: 3, re: /^POST \/api\/estudio\/licitaciones\/[^/]+\/agente$/ },   // solo ?nueva=1 cuenta; se cuenta igual
  { grupo: 'invitados', max: 10, re: /^POST \/api\/estudio\/licitaciones\/[^/]+\/invitados(\/[^/]+\/recordatorio)?$/ },
  { grupo: 'rondas', max: 10, re: /^POST \/api\/estudio\/licitaciones\/[^/]+\/rondas$/ },
  { grupo: 'presupuesto', max: 5, re: /^PUT \/api\/estudio\/licitaciones\/[^/]+\/presupuesto$/ },
  { grupo: 'respaldo', max: 5, re: /^POST \/api\/estudio\/licitaciones\/respaldo$/ },
  { grupo: 'catalogo', max: 10, re: /^(POST|PATCH|DELETE) \/api\/estudio\/catalogo(\/.*)?$/ },
  { grupo: 'correos', max: 20, re: /^POST \/api\/estudio\/ingesta\/correo$/ },
  { grupo: 'asignar', max: 3, re: /^POST \/api\/estudio\/ingesta\/bandeja\/[^/]+\/asignar$/ },
];
const VENTANA = 61500;

const TIPOS = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css',
  '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png', '.ico': 'image/x-icon', '.txt': 'text/plain' };

export const espera = ms => new Promise(r => setTimeout(r, ms));
const nativeFetch = globalThis.fetch;

/* opciones: {modo: 'mock'|'api', base: URL del backend (solo api), nombre: el del recorrido} */
export function crearEntorno({ modo, base, nombre = 'recorrido' }) {
  const MOCK = modo === 'mock';
  const BASE = MOCK ? ORIGEN_EJEMPLO : new URL(base).href.replace(/\/?$/, '/');
  const ok = [], fallos = [];
  const t = { modo, MOCK, BASE, WEB, REPO, LIC, VIT, OFERENTE, nombre, ok, fallos, nativeFetch, espera };

  // ---- check y hasta ----
  t.check = (cond, msg) => { (cond ? ok : fallos).push(msg); if (!cond) console.log('  ✗', msg); return !!cond; };
  let enEspera = 0;   // esperas por los límites de la API en curso: ese tiempo no cuenta para los plazos de hasta()
  t.hasta = async (fn, ms = 15000, msg = 'condición') => {
    let corre = 0, antes = Date.now();
    while (corre < ms) {
      try { const v = fn(); if (v) return v; } catch {}
      await espera(30);
      const ahora = Date.now();
      if (!enEspera) corre += ahora - antes;
      antes = ahora;
    }
    throw new Error('timeout esperando: ' + msg);
  };

  // ---- límites por minuto, compartidos entre procesos ----
  const archivoCupos = path.join(os.tmpdir(), `nextbrick-web-pruebas-${createHash('sha1').update(BASE).digest('hex').slice(0, 10)}.json`);
  const leerCupos = () => { try { return JSON.parse(fs.readFileSync(archivoCupos, 'utf8')); } catch { return {}; } };
  t.turno = async clave => {
    const l = LIMITES.find(x => x.re.test(clave));
    if (!l || MOCK) return;
    for (;;) {
      const c = leerCupos(), ahora = Date.now();
      const usados = (c[l.grupo] || []).filter(x => x > ahora - VENTANA);
      if (usados.length < l.max) {
        c[l.grupo] = [...usados, ahora];
        fs.writeFileSync(archivoCupos, JSON.stringify(c));
        return;
      }
      const ms = usados[usados.length - l.max] + VENTANA - ahora;
      console.log(`  (espero ${Math.ceil(ms / 1000)} s: la API acepta ${l.max} por minuto en «${l.grupo}»)`);
      enEspera++;
      try { await espera(ms); } finally { enEspera--; }
    }
  };

  // ---- la API directa (lo esperado), sin pasar por el espía de pedidos ----
  t.apiDirecta = async (ruta, metodo = 'GET', cuerpo) => {
    await t.turno(`${metodo} /api/estudio${ruta.split('?')[0]}`);
    const r = await nativeFetch(`${BASE}api/estudio${ruta}`, { method: metodo,
      headers: cuerpo ? { 'Content-Type': 'application/json' } : undefined, body: cuerpo ? JSON.stringify(cuerpo) : undefined });
    if (!r.ok) throw new Error(`${metodo} ${ruta} → ${r.status}`);
    return r.json();
  };
  t.mockJson = n => JSON.parse(fs.readFileSync(WEB + `mock/${n}.json`, 'utf8'));
  t.cadLotes = async () => MOCK ? t.mockJson('cad/lotes') : (await nativeFetch(`${BASE}api/cad/lotes`)).json();
  t.cadDirecta = async (lote, extra = {}) => {
    if (MOCK) return t.mockJson('cad/verificar');
    const r = await nativeFetch(`${BASE}api/cad/verificar`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ vit: VIT, lote, regimen: 'ambos', svg: false, isometrico: false, ...extra }) });
    if (!r.ok) throw new Error(`verificar ${lote} → ${r.status}`);
    return r.json();
  };
  /* El backend local vuelve al estado de la demo: las dos demos reiniciadas y sin licitaciones creadas. */
  t.reiniciarBackend = async () => {
    if (MOCK) return;
    const m = await t.apiDirecta('/historico');
    if (m.precios?.cargados || m.proveedores?.cargados || m.precios?.modo !== 'sumar' || m.proveedores?.modo !== 'sumar')
      await t.apiDirecta('/historico/cargado', 'DELETE');
    for (const l of await t.apiDirecta('/licitaciones')) {
      if (l.demo === false) await nativeFetch(`${BASE}api/estudio/licitaciones/${encodeURIComponent(l.id)}`, { method: 'DELETE' });
      else await t.apiDirecta(`/licitaciones/${encodeURIComponent(l.id)}/reiniciar`, 'POST');
    }
  };
  t.ejemplo = n => fs.readFileSync(REPO + `estudio/ejemplos/${n}`);
  t.archivo = (n, nombre = n, tipo = 'text/csv') => new File([t.ejemplo(n)], nombre, { type: tipo });

  // ---- interceptor de fetch ----
  const pedidos = [], conQuery = [], autores = [], respuestas = [], reglas = [];
  t.pedidos = pedidos;       // 'MÉTODO /ruta' de todo lo que pide la página
  t.pedidosConQuery = conQuery;   // lo mismo con ?query
  t.autores = autores;       // [MÉTODO /ruta, X-Autor] de cada escritura
  t.respuestas = respuestas; // escrituras reales: {clave, status, enviado, cuerpo}
  const responder = (status, cuerpo) => new Response(JSON.stringify(cuerpo), { status, headers: { 'Content-Type': 'application/json' } });
  t.responder = responder;
  /* Una regla: fn(url, o, clave) → Response (simulada), o undefined para seguir. Las del recorrido van primero. */
  t.regla = fn => reglas.push(fn);
  /* Cola de respuestas simuladas para los pedidos cuya clave 'MÉTODO /ruta' calza con re: {red} | {status, cuerpo} |
     {status, texto} | {demora} (espera y deja pasar el pedido real). Cada una se usa una vez. */
  const colas = [];
  t.falla = (re, ...rs) => { let c = colas.find(x => String(x.re) === String(re)); if (!c) colas.push(c = { re, rs: [] }); c.rs.push(...rs); };
  t.ultima = re => [...respuestas].reverse().find(r => re.test(r.clave));
  const estatico = url => {
    const rel = decodeURIComponent(url.pathname).replace(/^\/+/, '') || 'index.html';
    const f = path.resolve(WEB, rel);
    if (!f.startsWith(WEB) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) return new Response('no existe', { status: 404 });
    return new Response(fs.readFileSync(f), { status: 200, headers: { 'Content-Type': TIPOS[path.extname(f)] || 'application/octet-stream' } });
  };
  globalThis.fetch = async (u, o = {}) => {
    const url = new URL(u, t.w.location.href), metodo = (o.method || 'GET').toUpperCase(), clave = `${metodo} ${url.pathname}`;
    pedidos.push(clave); conQuery.push(clave + url.search);
    if (metodo !== 'GET') autores.push([clave, o.headers?.['X-Autor'] ?? null]);
    for (const fn of reglas) { const r = await fn(url, o, clave); if (r) return r; }
    const c = colas.find(x => x.re.test(clave) && x.rs.length);
    if (c) {
      const f = c.rs.shift();
      if (f.red) throw new TypeError('fetch failed');
      if (f.demora) await espera(f.demora);
      else return f.texto != null ? new Response(f.texto, { status: f.status }) : responder(f.status, f.cuerpo);
    }
    const propio = url.origin + '/' === new URL(BASE).origin + '/';
    if (propio && !url.pathname.startsWith('/api/')) return estatico(url);
    if (propio && MOCK) return responder(503, { detail: 'En modo ejemplo no hay API (la prueba no la levanta)' });
    if (propio) await t.turno(clave);
    const r = await nativeFetch(url, o);
    if (propio && metodo !== 'GET') {
      let enviado = null; try { enviado = typeof o.body === 'string' ? JSON.parse(o.body) : null; } catch {}
      respuestas.push({ clave, status: r.status, enviado, cuerpo: await r.clone().json().catch(() => null) });
    }
    return r;
  };

  // ---- relojes: el de las frases de la subida se tiene que limpiar al terminar ----
  const intervalos = new Set();
  t.intervalos = intervalos;
  {
    const sI = globalThis.setInterval, cI = globalThis.clearInterval;
    globalThis.setInterval = (fn, ms, ...a) => { const x = sI(fn, ms, ...a); intervalos.add(x); return x; };
    globalThis.clearInterval = x => { intervalos.delete(x); return cI(x); };
  }

  // ---- consola: los errores que la app escribe; cada recorrido dice cuáles espera ----
  const errores = [], esperables = [/getContext|Not implemented/];
  t.errores = errores;
  t.esperables = (...res) => esperables.push(...res);
  const ce = console.error;
  console.error = (...a) => { errores.push(a.map(String).join(' ')); };
  const cw = console.warn;
  console.warn = (...a) => { if (process.env.VER_AVISOS) cw(...a); };

  // ---- el documento ----
  const html = fs.readFileSync(WEB + 'index.html', 'utf8');
  t.navegaciones = [];   // location.assign/replace no existen en jsdom: se anotan y el recorrido abre la URL si quiere
  const conEspia = loc => {
    const x = { assign: u => { t.navegaciones.push(String(u)); }, replace: u => { t.navegaciones.push(String(u)); }, reload: () => {}, toString: () => loc.href };
    for (const k of ['href', 'search', 'origin', 'pathname', 'hash', 'host', 'hostname', 'port', 'protocol'])
      Object.defineProperty(x, k, { get: () => loc[k], enumerable: true });
    return x;
  };
  t.copiado = null;
  Object.defineProperty(globalThis, 'navigator', { configurable: true,
    value: { clipboard: { writeText: async x => { t.copiado = x; } }, userAgent: 'jsdom' } });
  /* localStorage: uno solo para todo el proceso (el de jsdom es por documento), como el de un navegador que recarga. */
  const datos = new Map();
  t.almacen = {
    getItem: k => datos.has(String(k)) ? datos.get(String(k)) : null,
    setItem: (k, v) => { datos.set(String(k), String(v)); },
    removeItem: k => { datos.delete(String(k)); },
    clear: () => datos.clear(),
    key: i => [...datos.keys()][i] ?? null,
    get length() { return datos.size; },
  };
  Object.defineProperty(globalThis, 'localStorage', { configurable: true, value: t.almacen });
  let paginas = 0;
  /* Abre la página en url (por omisión, la raíz; en modo ejemplo con ?mock=1) e importa app.js de nuevo: estado nuevo,
     como al recargar. Los demás módulos (api.js, frases.js…) se cargan una vez por proceso. localStorage sigue. */
  t.abrirPagina = async (url = BASE + (MOCK ? '?mock=1' : '')) => {
    const dom = new JSDOM(html, { url, pretendToBeVisual: true });
    const w = dom.window;
    t.w = w;
    globalThis.window = w; globalThis.document = w.document; globalThis.location = conEspia(w.location);
    globalThis.Event = w.Event; globalThis.MutationObserver = w.MutationObserver;
    Object.defineProperty(w, 'localStorage', { configurable: true, value: t.almacen });
    // .escena hace scroll (overflow-y:auto); jsdom no hace layout: se espía scrollTop
    t.scroll = 0;
    Object.defineProperty(w.document.getElementById('escena'), 'scrollTop', { configurable: true, get: () => t.scroll, set: v => { t.scroll = v; } });
    const p0 = pedidos.length;
    await import(pathToFileURL(WEB + 'js/app.js').href + (paginas++ ? `?pagina=${paginas}` : ''));
    return p0;
  };
  /* El primer documento: estado del backend al empezar y los módulos del front a mano. */
  t.arrancar = async ({ url, autor, reiniciar = true } = {}) => {
    if (reiniciar) await t.reiniciarBackend();
    t.esperado = {
      hallazgos: MOCK ? t.mockJson('hallazgos') : await t.apiDirecta(`/licitaciones/${LIC}/hallazgos`),
      lic: MOCK ? t.mockJson('licitacion') : await t.apiDirecta(`/licitaciones/${LIC}`),
      ranking: async p => MOCK ? t.mockJson('ranking')[p] : t.apiDirecta(`/licitaciones/${LIC}/ranking?preset=${p}`),
    };
    t.almacen.clear();
    if (autor) t.almacen.setItem('nextbrick.autor', autor);   // api.js lo lee al importarse
    await t.abrirPagina(url);
    const m = n => import(pathToFileURL(WEB + `js/${n}.js`).href);
    [t.F, t.A, t.C, t.P, t.B] = await Promise.all(['frases', 'api', 'cad', 'personajes', 'bitacora-frases'].map(m));
    t.modulo = m;
  };

  // ---- la escena ----
  t.$ = id => t.w.document.getElementById(id);
  t.E = () => t.$('escena');
  t.h1 = () => t.E().querySelector('h1')?.textContent || '';
  t.prog = () => t.$('prog').textContent;
  t.boton = txt => [...t.E().querySelectorAll('button')].find(b => b.textContent.trim() === txt);
  t.muelleBtn = id => t.$('muelle').querySelector(`[data-id="${id}"]`);
  t.fondo = () => t.w.document.body.style.getPropertyValue('--bg');
  t.pendTxt = n => n ? `${n} ${n === 1 ? 'decisión te espera' : 'decisiones te esperan'}` : 'Todo revisado';
  t.bajar = () => { t.scroll = 400; };
  t.antes = (a, b) => !!(a && b && (a.compareDocumentPosition(b) & t.w.Node.DOCUMENT_POSITION_FOLLOWING));
  t.ir = async id => { t.muelleBtn(id).click(); await espera(30); };
  t.escribir = (id, v) => { const i = t.$(id); i.value = v; i.dispatchEvent(new t.w.Event('input', { bubbles: true })); };
  t.elegirArchivo = (id, f) => { const i = t.$(id); Object.defineProperty(i, 'files', { configurable: true, value: [f] }); i.dispatchEvent(new t.w.Event('change', { bubbles: true })); };
  t.cadPedidos = () => pedidos.filter(p => p.includes('/api/cad/') || p.includes('/mock/cad/'));
  t.nVerificar = () => pedidos.filter(p => p === 'POST /api/cad/verificar' || p === 'GET /mock/cad/verificar.json').length;
  t.titularDe = (h, hs) => t.F.frasesDe(h, hs).titular;
  t.enDell = () => t.hasta(() => t.h1().startsWith('Con tu criterio'), 6000, 'Dell');
  t.sinNativos = (donde, sel = 'select, dialog') => t.check(!t.w.document.querySelector(sel), `${donde}: sin controles nativos (${sel})`);

  // ---- selector propio (js/selector.js) ----
  t.opcionesDe = id => [...(t.$(id + '-l')?.querySelectorAll('[role=option]') || [])];
  t.opcion = (id, v) => t.opcionesDe(id).find(o => o.dataset.valor === v);
  t.valorDe = id => t.$(id)?.dataset.valor;
  t.expandido = id => t.$(id)?.getAttribute('aria-expanded') === 'true';
  t.activaDe = id => { const a = t.$(id)?.getAttribute('aria-activedescendant'); return a ? t.$(a) : null; };
  t.tecla = (id, key, extra = {}) => { const ev = new t.w.KeyboardEvent('keydown', { key, bubbles: true, cancelable: true, ...extra }); t.$(id).dispatchEvent(ev); return ev; };
  t.elegirClic = (id, v) => { t.$(id).click(); t.opcion(id, v).click(); };
  t.elegirTeclado = (id, v) => {
    t.$(id).focus(); t.tecla(id, 'ArrowDown');
    const destino = t.opcionesDe(id).findIndex(o => o.dataset.valor === v);
    t.tecla(id, 'Home');
    for (let i = 0; i < destino; i++) t.tecla(id, 'ArrowDown');
    t.tecla(id, 'Enter');
  };
  t.cambiosDe = id => { const n = { v: 0 }; t.$(id).addEventListener('change', () => n.v++); return n; };
  /* Roles ARIA del patrón select-only combobox y coherencia del estado. */
  t.aria = (id, etiqueta, valores, valor, donde) => {
    const { check, $ } = t, b = $(id), l = $(id + '-l'), os = t.opcionesDe(id);
    check(b?.tagName === 'BUTTON' && b.type === 'button' && b.getAttribute('role') === 'combobox' && b.getAttribute('aria-haspopup') === 'listbox', `${donde}: botón con role=combobox`);
    check(b?.getAttribute('aria-controls') === l?.id && l?.getAttribute('role') === 'listbox', `${donde}: aria-controls apunta a la lista role=listbox`);
    check($(b?.getAttribute('aria-labelledby'))?.textContent === etiqueta && l?.getAttribute('aria-labelledby') === b?.getAttribute('aria-labelledby'), `${donde}: etiqueta «${etiqueta}» asociada al botón y a la lista`);
    check(b?.getAttribute('aria-expanded') === 'false' && l?.hidden && !b?.hasAttribute('aria-activedescendant'), `${donde}: parte cerrado`);
    check(os.length === valores.length && os.every((o, i) => o.getAttribute('role') === 'option' && o.dataset.valor === valores[i] && o.id), `${donde}: ${valores.length} opciones role=option con id (${os.map(o => o.dataset.valor).join(', ')})`);
    const sel = os.filter(o => o.getAttribute('aria-selected') === 'true');
    check(sel.length === 1 && sel[0].dataset.valor === valor && b.dataset.valor === valor && b.querySelector('.sel-v')?.textContent === sel[0].textContent, `${donde}: una opción aria-selected, la de data-valor (${valor})`);
    check(!t.w.document.querySelector('select'), `${donde}: sin <select> nativo`);
  };

  // ---- la llegada y las decisiones ----
  /* Espera el primer hallazgo pendiente (o, si la API contó novedades, pasa por su escena con «Seguir →»). */
  t.llegar = async (hs, ms = 12000) => {
    await t.hasta(() => t.h1() === t.titularDe(hs[0], hs) || t.boton('Seguir →') && t.E().querySelector('[data-accion=seguir-novedades]'), ms, 'el primer hallazgo');
    if (t.h1() !== t.titularDe(hs[0], hs)) {
      t.E().querySelector('[data-accion=seguir-novedades]').click();
      await t.hasta(() => t.h1() === t.titularDe(hs[0], hs), 4000, 'el primer hallazgo tras las novedades');
    }
  };
  /* Las decisiones de la demo para los 9 hallazgos de siempre; los demás (condiciones comerciales, presupuesto, …)
     se confirman. */
  t.DECISIONES = ['confirmar', 'descartar', 'confirmar', 'confirmar', 'descartar', 'confirmar', 'confirmar', 'confirmar', 'descartar'];
  t.decisionDe = i => t.DECISIONES[i] || 'confirmar';
  /* Decide con los botones, en orden, todos los hallazgos de hs (los que trae la API), desde el primero a la vista.
     Marca h.estado en hs. cadaUno(h, i, f) corre con el hallazgo a la vista, antes del clic. */
  t.decidirTodos = async (hs, { cadaUno } = {}) => {
    for (let i = 0; i < hs.length; i++) {
      const h = hs[i];
      await t.hasta(() => t.h1() === t.titularDe(h, hs), 6000, `hallazgo ${i + 1} (${h.tipo})`);
      const f = t.F.frasesDe(h, hs), d = t.decisionDe(i);
      if (cadaUno) await cadaUno(h, i, f, d);
      const b = t.boton(d === 'confirmar' ? f.ok : f.no);
      if (!t.check(!!b, `hallazgo ${i + 1} (${h.tipo}): botón «${d === 'confirmar' ? f.ok : f.no}»`)) throw new Error(`sin el botón del hallazgo ${i + 1}`);
      b.click();
      await t.hasta(() => t.E().querySelector('.resp'), 4000, 'respuesta');
      h.estado = d === 'confirmar' ? 'confirmada' : 'descartada';
    }
  };

  // ---- al terminar ----
  t.terminar = async () => {
    const inesperados = errores.filter(e => !esperables.some(re => re.test(e)));
    t.check(inesperados.length === 0, `sin errores inesperados en consola (${errores.length} registrados)`);
    inesperados.slice(0, 5).forEach(e => console.log('   consola:', e.slice(0, 300)));
    console.error = ce; console.warn = cw;
    try { await t.reiniciarBackend(); } catch (e) { console.log('  (no pude dejar el backend reiniciado:', e.message + ')'); }
  };
  return t;
}
