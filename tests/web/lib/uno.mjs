/* Corre un recorrido en este proceso (cada recorrido necesita su propio app.js y sus globals).
   Uso: node lib/uno.mjs <recorrido> --mock | --api <url>. Lo llama correr.mjs; sirve solo para depurar uno. */
import { crearEntorno } from './entorno.mjs';
import { opciones } from './opciones.mjs';

const { modo, base, nombres } = opciones(process.argv.slice(2));
const nombre = nombres[0];
const t = crearEntorno({ modo, base, nombre });
const t0 = Date.now();
try {
  const { default: recorrido } = await import(`../recorridos/${nombre}.mjs`);
  await recorrido(t);
} catch (e) {
  t.check(false, `el recorrido se cortó: ${e.message}`);
  if (process.env.VER_PILA) {
    console.log(e.stack);
    try { console.log(`  escena: «${t.h1()}» · ${t.E().textContent.replace(/\s+/g, ' ').slice(0, 400)}`); } catch {}
  }
}
await t.terminar();
const s = Math.round((Date.now() - t0) / 1000);
console.log(`[${nombre} · ${modo}] ${t.ok.length} ok, ${t.fallos.length} fallos (${s} s)`);
t.fallos.forEach(f => console.log('  FALLO:', f));
if (process.env.VER) t.ok.filter(m => new RegExp(process.env.VER, 'i').test(m)).forEach(m => console.log('  ✓', m));
console.log('@@resultado ' + JSON.stringify({ nombre, modo, ok: t.ok.length, fallos: t.fallos, s }));
process.exit(t.fallos.length ? 1 : 0);
