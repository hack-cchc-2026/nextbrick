/* Dibuja la evidencia de cada hallazgo como HTML. Todo dato pasa por esc(); los enlaces solo si son http(s). */

import { esc, num, clp, corto, adjudicacionesDe, suave } from './frases.js';

const fila = (nombre, pct, valor, destacada) =>
  `<div class="ev-f${destacada ? ' out' : ''}"><span class="ev-n">${esc(nombre)}</span>` +
  `<span class="ev-b"><i style="width:${Math.max(3, Math.min(100, pct)).toFixed(1)}%"></i></span>` +
  `<span class="ev-v">${esc(valor)}</span></div>`;

const mapa = (de, flecha, a) =>
  `<div class="ev ev-mapa"><span class="ev-de">${esc(de)}</span><span class="ev-fl">${esc(flecha)}</span><span class="ev-a">${esc(a)}</span></div>`;

const nota = txt => txt ? `<div class="ev-nota">${esc(txt)}</div>` : '';
/* Bajo este umbral la lectura se marca en color: es lo que más pesa para confirmar o corregir. */
const DUDOSA = 0.6;
const dudosa = c => c != null && c < DUDOSA
  ? `<div class="ev-dudosa"><b>Lectura dudosa</b> Uni está ${num(Math.round(c * 100))} % segura: revisa la fila antes de confirmar.</div>` : '';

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
      ? fila(corto(f), 0, 'no cotizó', true)
      : fila(corto(f), f.cantidad / mx * 100, `${num(f.cantidad)} ${h.unidad || 'UN'}`, f.oferente === h.oferente)).join('') +
    (falta ? fila(corto(h), 0, 'no cotizó', true) : '') +
    `</div>`;
}

/* Contra lo pagado (mediana histórica) o, sin precios pagados, contra la mediana de los otros oferentes. */
function precio(h) {
  const of = h.pu_ofertado ?? h.valor, med = h.pu_historico_mediana ?? h.pu_mediana_oferentes ?? h.referencia;
  const entreOtros = h.pu_historico_mediana == null && h.pu_mediana_oferentes != null;
  const k = +((h.fuentes || []).map(f => String(f.texto || '').match(/otros (\d+) oferentes/i)).find(Boolean)?.[1] || 0);
  const mx = Math.max(of, med, 1);
  return `<div class="ev ev-barras">` +
    fila(entreOtros ? corto(h) : 'Ofertado', of / mx * 100, clp(of), true) +
    fila(entreOtros ? (k ? `Mediana de los otros ${k}` : 'Mediana de los demás') : 'Pagado (mediana)', med / mx * 100, clp(med), false) +
    `</div>`;
}

/* El nombre de una licitación del historial público: «Lota 3017-18-LE26 · COMPRA DE MATERIALES PROYECTO 811 PMU-E -
   Readjudicada en Id» → sin la cola cortada de la fuente. */
const licitacionTxt = o => String(o || '').replace(/\s+-\s+Readjud\w*(\s.*)?$/i, '').split(' · ').map(suave).join(' · ');

/* Adjudicaciones públicas (Archi): primero las readjudicadas, una por fila; las demás se cuentan en una línea. */
function adjudicaciones(h) {
  const ad = adjudicacionesDe(h);
  if (!ad.total) return '';
  const re = (h.adjudicaciones || []).filter(a => a.readjudicada), resto = ad.total - re.length;
  const filas = re.map(a => `<tr><th>${esc(licitacionTxt(a.obra))}</th><td class="out">readjudicada a otro</td></tr>`).join('')
    + (resto ? `<tr><th>${re.length ? `Las otras ${esc(num(resto))}` : `${esc(num(resto))} ${resto === 1 ? 'adjudicación' : 'adjudicaciones'}`}</th><td>sin readjudicar</td></tr>` : '');
  return `<table class="ev ev-hist ev-adj">${filas}</table>` + nota(ad.resumen ? ad.resumen.replace(/([^.])$/, '$1.') : '');
}

function historial(h) {
  const cs = h.contratos || [];
  let s = cs.length ? `<table class="ev ev-hist">` + cs.map(c =>
    `<tr><th>${esc(c.obra)}</th><td class="${c.aumento_pct > 0 ? 'out' : ''}">${c.aumento_pct > 0 ? '+' + esc(num(c.aumento_pct)) : '0'} %</td>` +
    `<td>${c.atraso_dias > 0 ? `${esc(num(c.atraso_dias))} ${c.atraso_dias === 1 ? 'día' : 'días'} de atraso` : 'sin atraso'}</td></tr>`).join('') + `</table>` : '';
  const extra = [];
  if (h.ppc != null) extra.push(`Plan cumplido (PPC): ${num(h.ppc)} %${h.semanas_registradas ? ` en ${num(h.semanas_registradas)} semanas` : ''}`);
  if (h.cnc?.length) extra.push(`Causas de no cumplimiento: ${h.cnc.join(', ')}`);
  return s + nota(extra.join(' · ')) + adjudicaciones(h);
}

/* Condiciones comerciales: lo que pide el oferente contra lo que pide el estudio (o la empresa), en dos barras. */
const DIAS = { validez_corta: 'días', plazo_mayor: 'días', anticipo_alto: '%' };
function condicion(h) {
  const u = DIAS[h.tipo], txt = v => u === '%' ? `${num(v)} %` : `${num(v)} ${v === 1 ? 'día' : 'días'}`;
  const ref = h.tipo === 'plazo_mayor' ? 'Plazo del estudio' : h.tipo === 'anticipo_alto' ? 'Máximo de la empresa'
    : (h.fuentes || []).some(f => /adjudicaci/i.test(f.texto || '')) ? 'Hasta adjudicar' : 'Mínimo de la empresa';
  if (h.valor == null || h.referencia == null) return '';
  const mx = Math.max(h.valor, h.referencia, 1);
  return `<div class="ev ev-barras">` + fila(corto(h), h.valor / mx * 100, txt(h.valor), true) +
    fila(ref, h.referencia / mx * 100, txt(h.referencia), false) + `</div>`;
}

/* Moneda e IVA: lo que decía la cotización y en qué quedó (o, si es sospecha, en qué quedaría sin IVA). */
function moneda(h) {
  const m = h.moneda_iva || {};   // la UF usada y su fuente van en «De dónde lo saqué»
  if (h.motivo === 'sospecha_iva') return mapa(clp(h.valor), 'sin IVA serían', clp(h.referencia));
  const de = (m.moneda_original || h.unidad) === 'UF' ? `${num(h.valor, 2)} UF` : clp(h.valor);
  return mapa(`${de}${m.iva_original === 'incluido' ? ' con IVA' : ''}`, 'quedó en', `${clp(h.referencia)} neto`);
}

export function evidencia(h) {
  switch (h.tipo) {
    case 'codigo_dudoso':
      if (!h.codigo) return mapa(h.texto_original, 'no calza con', 'ninguna partida');
      return mapa(h.texto_original, 'la leí como', h.codigo) + (h.estado && h.estado !== 'pendiente' ? '' : dudosa(h.confianza)) +
        nota([h.partida_nombre, h.confianza != null && h.confianza >= DUDOSA ? `seguridad de la lectura: ${num(Math.round(h.confianza * 100))} %` : null].filter(Boolean).join(' · '));
    case 'global_sin_desglose': return mapa(`1 GL · ${clp(h.valor)}`, 'el itemizado pide', `${num(h.referencia)} ${h.unidad || 'UN'}`);
    case 'precio_fuera_de_rango': return precio(h);
    case 'ficha_proveedor': return historial(h);
    case 'exclusion': return mapa(h.texto_original, 'deja fuera', [h.referencia != null ? `${num(h.referencia)} ${h.unidad || 'UN'}` : '', h.codigo].filter(Boolean).join(' · '));
    case 'validez_corta': case 'anticipo_alto': case 'plazo_mayor': return condicion(h);
    case 'iva_o_moneda': return moneda(h);
    default: return h.comparacion ? barras(h) : '';
  }
}

/* «De dónde lo saqué»: el origen de la línea y las citas del hallazgo (sin repetir), con enlace si hay url. */
export function deDonde(h) {
  const f = h.fuente || {};
  const partes = [];
  /* Solo el archivo (un hallazgo de la cotización entera, como moneda e IVA): si una cita ya lo nombra, no se repite. */
  const soloArchivo = f.hoja == null && f.fila == null && (h.fuentes || []).some(c => String(c.texto || '').startsWith(f.archivo));
  if (h.tipo !== 'ficha_proveedor' && f.archivo && !soloArchivo) {
    let s = f.archivo;
    if (f.hoja) s += /^página/i.test(f.hoja) ? `, ${f.hoja}` : `, hoja ${f.hoja}`;   // de un PDF llega «página N»
    if (f.fila != null) s += `, ${/\.(csv|pdf)$/i.test(f.archivo) ? 'línea' : 'fila'} ${f.fila}`;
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
