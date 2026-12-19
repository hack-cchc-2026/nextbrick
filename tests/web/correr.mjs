/* La prueba de humo del front (web/) con jsdom, en modo ejemplo. Ver LEEME.md.

     node tests/web/correr.mjs

   Sale con 1 si algo falló. */
import { crearEntorno } from './entorno.mjs';
import humo from './humo.mjs';

const t = crearEntorno();
const t0 = Date.now();
try { await humo(t); } catch (e) { t.check(false, `la prueba se cortó: ${e.message}`); if (process.env.VER_PILA) console.log(e.stack); }
t.terminar();
console.log(`[humo · modo ejemplo] ${t.ok.length} ok, ${t.fallos.length} fallos (${Math.round((Date.now() - t0) / 1000)} s)`);
t.fallos.forEach(f => console.log('  FALLO:', f));
if (process.env.VER) t.ok.forEach(m => console.log('  ✓', m));
process.exit(t.fallos.length ? 1 : 0);
