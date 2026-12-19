/* Doble de prueba de web/js/monos3d.js para jsdom (recorrido avance; lo sirve avance-cargador-3d.mjs). jsdom no tiene
   WebGL, así que el 3D real nunca está listo y app.js nunca llama a montar, reaccionar ni estado. Este doble dice que sí
   está listo cuando la prueba lo pide (globalThis.__mono3d) y hace fallar lo que se le indique, para comprobar que nada
   del 3D detiene el flujo. Sin globalThis.__mono3d se comporta como el 3D real en jsdom: preparar() y listo() dan false.
   globalThis.__mono3d = {falla: {montar, reaccionar, estado, mover, destruir, retrato}: bool, llamadas: {nombre: n}} */
const cfg = () => globalThis.__mono3d || null;
function paso(nombre) {
  const c = cfg();
  if (!c) return;
  c.llamadas = c.llamadas || {};
  c.llamadas[nombre] = (c.llamadas[nombre] || 0) + 1;
  if (c.falla?.[nombre]) throw new Error(`3D de prueba: ${nombre} falló a propósito`);
}
export const listo = () => !!cfg();
export const fallas = () => ({});
export const preparar = async () => !!cfg();
export function retrato() { paso('retrato'); return null; }
export function montar() {
  paso('montar');
  return {
    reaccionar() { paso('reaccionar'); },
    estado() { paso('estado'); },
    entrar() {},
    mover() { paso('mover'); },
    destruir() { paso('destruir'); }
  };
}
