/* Dibuja la evidencia de cada hallazgo como HTML. Todo dato pasa por esc(). */

import { esc, num, clp, corto } from './frases.js';

const fila = (nombre, pct, valor, destacada) =>
  `<div class="ev-f${destacada ? ' out' : ''}"><span class="ev-n">${esc(nombre)}</span>` +
  `<span class="ev-b"><i style="width:${Math.max(3, Math.min(100, pct)).toFixed(1)}%"></i></span>` +
  `<span class="ev-v">${esc(valor)}</span></div>`;

const mapa = (de, flecha, a) =>
  `<div class="ev ev-mapa"><span class="ev-de">${esc(de)}</span><span class="ev-fl">${esc(flecha)}</span><span class="ev-a">${esc(a)}</span></div>`;

function barras(h) {
  const filas = h.comparacion || [];
  if (!filas.length) return '';
  const mx = Math.max(...filas.map(f => f.cantidad), 1);
  return `<div class="ev ev-barras">` +
    filas.map(f => fila(corto(f.oferente), f.cantidad / mx * 100, `${num(f.cantidad)} ${h.unidad}`, f.oferente === h.oferente)).join('') +
    `</div>`;
}

function precio(h) {
  const of = h.pu_ofertado ?? h.valor, med = h.pu_historico_mediana ?? h.referencia;
  const mx = Math.max(of, med, 1);
  return `<div class="ev ev-barras">` +
    fila('Ofertado', of / mx * 100, clp(of), true) +
    fila('Pagado (mediana)', med / mx * 100, clp(med), false) +
    `</div>`;
}

function historial(h) {
  const cs = h.contratos || [];
  let s = cs.length ? `<table class="ev ev-hist">` + cs.map(c =>
    `<tr><th>${esc(c.obra)}</th><td class="${c.aumento_pct > 0 ? 'out' : ''}">${c.aumento_pct > 0 ? '+' + esc(num(c.aumento_pct)) : '0'} %</td>` +
    `<td>${esc(num(c.atraso_dias))} días de atraso</td></tr>`).join('') + `</table>` : '';
  const extra = [];
  if (h.ppc != null) extra.push(`Plan cumplido (PPC): ${num(h.ppc)} %`);
  if (h.cnc?.length) extra.push(`Causas de no cumplimiento: ${h.cnc.join(', ')}`);
  if (extra.length) s += `<div class="ev-nota">${esc(extra.join(' · '))}</div>`;
  return s;
}

export function evidencia(h) {
  switch (h.tipo) {
    case 'codigo_dudoso': return mapa(h.texto_original, 'la leí como', h.codigo);
    case 'global_sin_desglose': return mapa(`1 GL · ${clp(h.valor)}`, 'el itemizado pide', `${num(h.referencia)} ${h.unidad}`);
    case 'precio_fuera_de_rango': return precio(h);
    case 'ficha_proveedor': return historial(h);
    default: return h.comparacion ? barras(h) : '';
  }
}
