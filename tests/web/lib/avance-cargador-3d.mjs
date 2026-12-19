/* Cargador de Node para el recorrido avance (lo registra el recorrido antes de abrir la página): web/js/monos3d.js se sirve
   con el doble avance-mono3d-falso.mjs. Cada recorrido corre en su propio proceso: no toca a los demás.
   load es síncrono para servir a module.registerHooks (Node 22.15+) y también a module.register (en Node 26, obsoleto). */
import fs from 'node:fs';
const FALSO = fs.readFileSync(new URL('./avance-mono3d-falso.mjs', import.meta.url), 'utf8');
export function load(url, ctx, next) {
  if (/\/web\/js\/monos3d\.js(\?.*)?$/.test(url)) return { format: 'module', source: FALSO, shortCircuit: true };
  return next(url, ctx);
}
