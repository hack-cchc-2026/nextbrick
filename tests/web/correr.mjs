/* Las pruebas de flujo del front (web/) con jsdom. Ver LEEME.md.

     node tests/web/correr.mjs --mock                          modo ejemplo: sin backend, con web/mock/
     node tests/web/correr.mjs --api http://127.0.0.1:8000     contra un backend local (escribe y reinicia las demos)
     node tests/web/correr.mjs --mock cady autocad             solo esos recorridos

   Cada recorrido corre en su propio proceso (lib/uno.mjs). En modo ejemplo van en paralelo; contra la API, uno tras
   otro (comparten el backend y sus límites por minuto). «autocad» enciende el puente en 127.0.0.1:8765: corre solo,
   al final. Sale con 1 si algo falló. */
import { spawn } from 'node:child_process';
import os from 'node:os';
import { fileURLToPath } from 'node:url';
import { opciones } from './lib/opciones.mjs';

export const RECORRIDOS = ['llegada', 'subir', 'crear', 'novedades', 'auditoria', 'respuesta', 'cierre', 'historico', 'cady', 'invitados', 'versiones', 'ronda', 'moneda', 'integral', 'elegir', 'condiciones', 'bitacora', 'bandeja', 'presupuesto', 'respaldo', 'catalogo', 'sinonimos', 'telefono', 'tipos', 'avance', 'autocad'];
const SOLO = new Set(['autocad']);   // no se cruza con ningún otro

let op;
try { op = opciones(process.argv.slice(2)); } catch (e) { console.error(e.message); process.exit(2); }
const { modo, base, forzar } = op;
const desconocidos = op.nombres.filter(n => !RECORRIDOS.includes(n));
if (desconocidos.length) { console.error(`No conozco: ${desconocidos.join(', ')}. Hay: ${RECORRIDOS.join(', ')}.`); process.exit(2); }
const elegidos = op.nombres.length ? RECORRIDOS.filter(n => op.nombres.includes(n)) : RECORRIDOS;

// antes de empezar: el backend responde y el puerto del puente está libre
if (modo === 'api') {
  const salud = new URL('api/salud', new URL(base).href.replace(/\/?$/, '/'));
  const r = await fetch(salud).catch(e => ({ ok: false, status: e.cause?.code || e.message }));
  if (!r.ok) { console.error(`El backend no responde en ${salud} (${r.status}). ¿Está corriendo?`); process.exit(2); }
}
if (elegidos.some(n => n === 'cady' || n === 'autocad')) {
  const ocupado = await fetch('http://127.0.0.1:8765/autocad/estado').then(() => true, () => false);
  if (ocupado) { console.error('Hay algo escuchando en 127.0.0.1:8765 (¿el puente de AutoCAD?): apágalo; cady y autocad lo necesitan libre.'); process.exit(2); }
}

const UNO = fileURLToPath(new URL('./lib/uno.mjs', import.meta.url));
const args = modo === 'api' ? ['--api', base, ...(forzar ? ['--forzar'] : [])] : ['--mock'];
const enParalelo = modo === 'mock';

/* Corre uno y devuelve {nombre, ok, fallos, s}. En paralelo, la salida se muestra entera al terminar. */
function correrUno(nombre) {
  return new Promise(listo => {
    const h = spawn(process.execPath, [UNO, nombre, ...args], { stdio: ['ignore', 'pipe', 'pipe'] });
    let salida = '';
    const tomar = d => { salida += d; if (!enParalelo) process.stdout.write(String(d).replace(/^@@resultado .*\n?/m, '')); };
    h.stdout.on('data', tomar); h.stderr.on('data', tomar);
    h.on('close', codigo => {
      if (enParalelo) process.stdout.write(salida.replace(/^@@resultado .*\n?/m, ''));
      const m = salida.match(/^@@resultado (.*)$/m);
      listo(m ? JSON.parse(m[1]) : { nombre, ok: 0, fallos: [`el proceso terminó sin resultado (código ${codigo})`], s: 0 });
    });
  });
}

console.log(`Pruebas del front · ${modo === 'api' ? `contra ${base}` : 'modo ejemplo'} · ${elegidos.join(', ')}\n`);
const t0 = Date.now();
const resultados = {};
const comunes = elegidos.filter(n => !SOLO.has(n)), solos = elegidos.filter(n => SOLO.has(n));
if (enParalelo) {
  const cola = [...comunes];
  const n = Math.max(1, Math.min(4, Math.floor(os.availableParallelism() / 2)));
  await Promise.all(Array.from({ length: n }, async () => {
    while (cola.length) { const x = cola.shift(); resultados[x] = await correrUno(x); }
  }));
} else for (const x of comunes) resultados[x] = await correrUno(x);
for (const x of solos) resultados[x] = await correrUno(x);

// resumen
const filas = elegidos.map(n => resultados[n]);
const ancho = Math.max(...elegidos.map(n => n.length));
console.log(`\n${'recorrido'.padEnd(ancho)}   ok  fallos     s`);
for (const r of filas) console.log(`${r.nombre.padEnd(ancho)} ${String(r.ok).padStart(4)}  ${String(r.fallos.length).padStart(6)} ${String(r.s).padStart(5)}`);
const ok = filas.reduce((a, r) => a + r.ok, 0), fallos = filas.reduce((a, r) => a + r.fallos.length, 0);
console.log(`${'total'.padEnd(ancho)} ${String(ok).padStart(4)}  ${String(fallos).padStart(6)} ${String(Math.round((Date.now() - t0) / 1000)).padStart(5)}`);
if (fallos) {
  console.log('\nFallos:');
  for (const r of filas) r.fallos.forEach(f => console.log(`  [${r.nombre}] ${f}`));
}
process.exit(fallos ? 1 : 0);
