/* Dell con el criterio integral: qué pondera de más y por qué recomienda a quien recomienda, con lo que el ranking
   integral trae de condiciones comerciales (alertas_comerciales) y presupuesto (vs_presupuesto). Funciones puras que
   devuelven texto plano: quien lo inserte en HTML lo escapa con esc(). Con otro criterio no dice nada (''). */

import { num, presetTxt } from './frases.js';

export const INTEGRAL = 'integral';

const corto = o => o?.oferente_corto || o?.oferente || '';
/* Las alertas que restan en el criterio integral (las de 0 puntos solo informan). */
const restan = o => (o?.alertas_comerciales || []).filter(a => a.puntos > 0);
const puntos = o => restan(o).reduce((s, a) => s + a.puntos, 0);
const minus = t => t.charAt(0).toLowerCase() + t.slice(1);
/* '23-12-2026' (como fecha la API en sus textos) → «23 de diciembre», como el resto de la app. */
const diaMes = (d, m, a) => new Date(Date.UTC(+a, +m - 1, +d, 12)).toLocaleDateString('es-CL', { day: 'numeric', month: 'long', timeZone: 'UTC' });
/* El texto de la API, con las fechas como las dice la app y punto final. */
const limpio = t => String(t ?? '').trim().replace(/\b(\d{2})-(\d{2})-(\d{4})\b/g, (_, d, m, a) => diaMes(d, m, a)).replace(/[.;:]?$/, '.');

/* «queda 1,5 % sobre el presupuesto»; '' si no hay presupuesto. Se mide con el precio ajustado, como pondera. */
function presupuesto(o) {
  const p = o?.vs_presupuesto?.diferencia_ajustado_pct;
  if (p == null) return '';
  if (Math.abs(p) < 0.5) return 'queda en el presupuesto';
  return `queda ${num(Math.abs(p), 1)} % ${p > 0 ? 'sobre' : 'bajo'} el presupuesto`;
}

/* Lo que pondera de más, en una frase. r: GET …/ranking?preset=integral. */
export function queMira(r) {
  if (r?.preset !== INTEGRAL) return '';
  const p = r.pesos?.condiciones;
  return `Con el criterio ${presetTxt(INTEGRAL).toLowerCase()} miro además las condiciones de cada oferta (anticipo, plazo, validez, garantías y lo que excluye) y cuánto se aleja del presupuesto${p ? `: eso pesa ${num(p)} % del puntaje` : ''}.`;
}

/* Por qué recomienda al primero y quién pierde más por sus condiciones (primero la oferta más baja, si pierde algo). */
export function porQue(r) {
  if (r?.preset !== INTEGRAL || (r.oferentes?.length || 0) < 2) return '';
  const os = [...r.oferentes].sort((a, b) => a.posicion - b.posicion), uno = os[0];
  const suyas = restan(uno), ppto = presupuesto(uno);
  let s = suyas.length
    ? `${corto(uno)} pierde algo por sus condiciones (${minus(limpio(suyas[0].texto).replace(/\.$/, ''))}), pero igual queda primero`
    : `${corto(uno)} no tiene reparos en sus condiciones`;
  s += ppto ? ` y ${ppto}.` : '.';
  const otros = os.slice(1).filter(o => puntos(o) > 0);
  const barata = otros.find(o => o.posicion_por_precio === 1);
  const pierde = barata || [...otros].sort((a, b) => puntos(b) - puntos(a))[0];
  if (pierde) s += ` ${corto(pierde)}${pierde === barata ? ', la oferta más baja,' : ''} pierde puntos por sus condiciones. ${restan(pierde).map(a => limpio(a.texto)).join(' ')}`;
  return s;
}
