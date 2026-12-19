/* El entorno de la prueba de humo: web/index.html en jsdom, en modo ejemplo (?mock=1), con web/ servido desde el disco.

   jsdom no ejecuta <script type="module">: cada página se abre con un documento nuevo y se importa web/js/inicio.js
   con Node (con un ?pagina=n para que corra de nuevo), con window, document, location y lo demás del documento puestos
   como globals. api.js y los otros módulos se cargan una vez por proceso, así que lo que el mock guarda en memoria
   (las decisiones) sigue de una página a la otra, como en el navegador al seguir un enlace. */
import { JSDOM } from 'jsdom';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

export const REPO = path.resolve(fileURLToPath(new URL('../../', import.meta.url))) + '/';
export const WEB = REPO + 'web/';
const ORIGEN = 'http://nextbrick.prueba/';
const TIPOS = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.svg': 'image/svg+xml' };
export const espera = ms => new Promise(r => setTimeout(r, ms));

export function crearEntorno() {
  const ok = [], fallos = [];
  const t = { ok, fallos, WEB, espera };
  t.check = (cond, msg) => { (cond ? ok : fallos).push(msg); if (!cond) console.log('  ✗', msg); return !!cond; };
  t.hasta = async (fn, ms = 8000, msg = 'condición') => {
    for (const fin = Date.now() + ms; Date.now() < fin; await espera(30)) { try { const v = fn(); if (v) return v; } catch { /* sigue */ } }
    throw new Error('timeout esperando: ' + msg);
  };
  t.mockJson = n => JSON.parse(fs.readFileSync(WEB + `mock/${n}.json`, 'utf8'));

  /* fetch: todo se sirve desde web/ en el disco. reglas: fn(url) → cuerpo JSON (lo reemplaza) o undefined. */
  const reglas = [];
  t.regla = fn => reglas.push(fn);
  t.pedidos = [];
  globalThis.fetch = async (u, o = {}) => {
    const url = new URL(u, t.w.location.href);
    t.pedidos.push(`${(o.method || 'GET').toUpperCase()} ${url.pathname}`);
    for (const fn of reglas) { const c = fn(url); if (c !== undefined) return new Response(JSON.stringify(c), { headers: { 'Content-Type': 'application/json' } }); }
    if (url.origin + '/' !== ORIGEN || url.pathname.startsWith('/api/')) return new Response('{"detail":"sin API en la prueba"}', { status: 503 });
    const f = path.resolve(WEB, decodeURIComponent(url.pathname).replace(/^\/+/, '') || 'index.html');
    if (!f.startsWith(WEB) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) return new Response('no existe', { status: 404 });
    return new Response(fs.readFileSync(f), { headers: { 'Content-Type': TIPOS[path.extname(f)] || 'application/octet-stream' } });
  };

  /* Errores en consola: los de la app cuentan; los de jsdom que no hace layout ni WebGL, no. */
  const errores = [], esperables = [/getContext|Not implemented|WebGL|three/i];
  t.esperables = (...res) => esperables.push(...res);
  const ce = console.error;
  console.error = (...a) => { errores.push(a.map(String).join(' ')); };

  /* localStorage y sessionStorage: uno solo por proceso, como el del navegador entre páginas. La sesión de la demo
     ya está: se entra directo, sin la entrada. */
  const almacen = () => { const d = new Map(); return { getItem: k => d.has(String(k)) ? d.get(String(k)) : null,
    setItem: (k, v) => { d.set(String(k), String(v)); }, removeItem: k => { d.delete(String(k)); }, clear: () => d.clear(),
    key: i => [...d.keys()][i] ?? null, get length() { return d.size; } }; };
  const local = almacen(), sesion = almacen();
  local.setItem('nb.sesion.v1', JSON.stringify({ nombre: 'Prueba', empresa: '' }));

  const html = fs.readFileSync(WEB + 'index.html', 'utf8');
  let paginas = 0;
  /* Abre la página en ?mock=1 + q (p. ej. '&obra=x') e importa inicio.js de nuevo. */
  t.abrir = async (q = '') => {
    const dom = new JSDOM(html, { url: `${ORIGEN}?mock=1${q}`, pretendToBeVisual: true });
    const w = dom.window;
    t.w = w;
    Object.defineProperty(w, 'localStorage', { configurable: true, value: local });
    Object.defineProperty(w, 'sessionStorage', { configurable: true, value: sesion });
    w.matchMedia = () => ({ matches: false, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {} });
    w.Element.prototype.scrollIntoView = () => {};
    w.HTMLElement.prototype.focus = function () { this.ownerDocument.__foco = this; };
    w.scrollTo = () => {};
    const g = { window: w, document: w.document, location: w.location, history: w.history, localStorage: local, sessionStorage: sesion,
      navigator: { clipboard: { writeText: async () => {} }, userAgent: 'jsdom' }, matchMedia: w.matchMedia,
      requestAnimationFrame: f => setTimeout(() => f(Date.now()), 16), cancelAnimationFrame: x => clearTimeout(x),
      getComputedStyle: w.getComputedStyle.bind(w), addEventListener: w.addEventListener.bind(w), removeEventListener: w.removeEventListener.bind(w),
      innerWidth: 1280, innerHeight: 800, scrollTo: () => {},
      CSS: { escape: x => String(x).replace(/[^\w-]/g, c => '\\' + c), supports: () => false } };
    for (const k of ['Event', 'CustomEvent', 'KeyboardEvent', 'MouseEvent', 'FocusEvent', 'Node', 'Element', 'HTMLElement', 'MutationObserver', 'DOMParser'])
      g[k] = w[k];
    for (const [k, v] of Object.entries(g)) Object.defineProperty(globalThis, k, { configurable: true, writable: true, value: v });
    await import(pathToFileURL(WEB + 'js/inicio.js').href + (paginas++ ? `?pagina=${paginas}` : ''));
  };
  t.modulo = n => import(pathToFileURL(WEB + `js/${n}.js`).href);

  t.$ = s => t.w.document.querySelector(s);
  t.$$ = s => [...t.w.document.querySelectorAll(s)];
  t.texto = s => (t.$(s)?.textContent || '').replace(/\s+/g, ' ').trim();
  t.sinNativos = donde => t.check(!t.$('select, dialog, input[type=checkbox], input[type=radio], input[type=date]'), `${donde}: sin controles nativos`);
  /* El selector propio (web/js/selector.js): abre con clic y elige la opción con ese valor. */
  t.elegir = (id, valor) => { t.$('#' + id).click(); t.$(`#${id}-l [data-valor="${valor}"]`).click(); };

  t.terminar = () => {
    console.error = ce;
    const malos = errores.filter(e => !esperables.some(re => re.test(e)));
    t.check(!malos.length, `sin errores en consola (${errores.length} de jsdom)`);
    malos.slice(0, 5).forEach(e => console.log('   consola:', e.slice(0, 300)));
  };
  return t;
}
