/* Dibuja la evidencia de cada hallazgo como HTML. Todo dato pasa por esc(); los enlaces solo si son http(s). */

import { esc, num, clp, corto } from './frases.js';

const fila = (nombre, pct, valor, destacada) =>
  `<div class="ev-f${destacada ? ' out' : ''}"><span class="ev-n">${esc(nombre)}</span>` +
  `<span class="ev-b"><i style="width:${Math.max(3, Math.min(100, pct)).toFixed(1)}%"></i></span>` +
  `<span class="ev-v">${esc(valor)}</span></div>`;

const mapa = (de, flecha, a) =>
  `<div class="ev ev-mapa"><span class="ev-de">${esc(de)}</span><span class="ev-fl">${esc(flecha)}</span><span class="ev-a">${esc(a)}</span></div>`;

const nota = txt => txt ? `<div class="ev-nota">${esc(txt)}</div>` : '';

const urlSegura = u => (typeof u === 'string' && /^https?:\/\//i.test(u) ? u : null);
export const enlace = (texto, url) => {
  const u = urlSegura(url);
  return u ? `<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(texto)}</a>` : esc(texto);
};

function barras(h) {
  const filas = h.comparacion || [];
  if (!filas.length) return '';
  const mx = Math.max(...filas.map(f => f.cantidad), 1);
  // La API trae al que omitió con omitio: true; si viniera sin él, se agrega al final.
  const falta = h.tipo === 'omision' && !filas.some(f => f.oferente === h.oferente);
  return `<div class="ev ev-barras">` +
    filas.map(f => f.omitio
      ? fila(f.oferente_corto || f.oferente, 0, 'no cotizó', true)
      : fila(f.oferente_corto || f.oferente, f.cantidad / mx * 100, `${num(f.cantidad)} ${h.unidad}`, f.oferente === h.oferente)).join('') +
    (falta ? fila(corto(h), 0, 'no cotizó', true) : '') +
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
    `<td>${esc(num(c.atraso_dias))} ${c.atraso_dias === 1 ? 'día' : 'días'} de atraso</td></tr>`).join('') + `</table>` : '';
  const extra = [];
  if (h.ppc != null) extra.push(`Plan cumplido (PPC): ${num(h.ppc)} %${h.semanas_registradas ? ` en ${num(h.semanas_registradas)} semanas` : ''}`);
  if (h.cnc?.length) extra.push(`Causas de no cumplimiento: ${h.cnc.join(', ')}`);
  return s + nota(extra.join(' · '));
}

export function evidencia(h) {
  switch (h.tipo) {
    case 'codigo_dudoso':
      return mapa(h.texto_original, 'la leí como', h.codigo) +
        nota([h.partida_nombre, h.confianza != null ? `seguridad de la lectura: ${num(Math.round(h.confianza * 100))} %` : null].filter(Boolean).join(' · '));
    case 'global_sin_desglose': return mapa(`1 GL · ${clp(h.valor)}`, 'el itemizado pide', `${num(h.referencia)} ${h.unidad}`);
    case 'precio_fuera_de_rango': return precio(h);
    case 'ficha_proveedor': return historial(h);
    default: return h.comparacion ? barras(h) : '';
  }
}

/* Lo que entró al diccionario al confirmar una partida dudosa (paso 09). */
export function aprendido(s) {
  if (!s) return '';
  return mapa(s.texto, 'ahora es', s.codigo) + nota(s.partida_nombre ? `${s.partida_nombre} · diccionario de partidas NextBrick` : 'Diccionario de partidas NextBrick');
}

const uf = v => num(v, 4);

/* Precios públicos MINVU/SERVIU: solo respaldo, no entran a las alertas ni al ranking. */
export function referenciaPublica(h) {
  const r = h.referencia_publica;
  if (!r) return '';
  const u = r.unidad || h.unidad || '';
  const fuentes = (r.fuentes || []).map(f => {
    const quien = [f.region, f.anio].filter(x => x != null && x !== '').join(', ');
    const txt = `${f.documento || 'Documento sin nombre'}${f.pagina ? `, ${f.pagina}` : ''}`;
    return `<li>${quien ? `<b>${esc(quien)}</b> · ` : ''}${esc(uf(f.uf_unidad))} UF · ${enlace(txt, f.url)}${f.proxy ? ' <i>(aproximado)</i>' : ''}</li>`;
  }).join('');
  /* Plegada en una línea: los botones de decisión van antes. Solo Billi (precio) la muestra abierta. */
  const abierta = h.tipo === 'precio_fuera_de_rango' ? ' open' : '';
  return `<details class="ev refpub"${abierta}>
    <summary>Referencia pública SERVIU: mediana ${esc(uf(r.mediana_uf))} UF por ${esc(u)}</summary>
    <div class="refpub-r"><span><small>mín.</small>${esc(uf(r.min_uf))}</span><span class="med"><small>mediana</small>${esc(uf(r.mediana_uf))}</span><span><small>máx.</small>${esc(uf(r.max_uf))}</span><span class="u">UF por ${esc(u)} · ${esc(num(r.n))} ${r.n === 1 ? 'tabla' : 'tablas'}</span></div>
    <p>Son precios de vivienda social, sin gastos generales ni utilidades: sirven de referencia, no son precio de mercado.</p>
    ${nota(r.nota + (r.incluye_proxy ? '. Incluye valores aproximados (proxy).' : ''))}
    ${fuentes ? `<div class="refpub-f">${r.fuentes.length === 1 ? 'Fuente' : `Fuentes (${esc(num(r.fuentes.length))})`}</div><ul>${fuentes}</ul>` : ''}
  </details>`;
}

/* «De dónde lo saqué»: el origen de la línea y las citas del hallazgo (sin repetir), con enlace si hay url. */
export function deDonde(h) {
  const f = h.fuente || {};
  const partes = [];
  if (h.tipo !== 'ficha_proveedor' && f.archivo) {
    let s = f.archivo;
    if (f.hoja) s += `, hoja ${f.hoja}`;
    if (f.fila != null) s += `, ${/\.csv$/i.test(f.archivo) ? 'línea' : 'fila'} ${f.fila}`;
    partes.push(esc(s));
  }
  const vistas = new Set();
  for (const c of h.fuentes || []) {
    const clave = `${c.texto}|${c.url || ''}`;
    if (!c.texto || vistas.has(clave)) continue;
    vistas.add(clave);
    partes.push(enlace(c.texto, c.url));
  }
  if (!partes.length && f.archivo) partes.push(esc(f.archivo));
  return `De dónde lo saqué: ${partes.join(' · ') || 'sin fuente registrada'}`;
}
