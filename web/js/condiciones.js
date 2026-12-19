/* Lo que pide cada uno además del precio (Compi): las condiciones comerciales de todas las ofertas, una línea por
   condición en palabras (lo normal, quién se sale y quién no lo dice) y, al abrirla, lo que escribió cada oferente con
   la celda de donde salió. También la nota corta de cada fila de Dell (alertas_comerciales del ranking).
   Funciones puras que devuelven HTML: el estado vive en app.js (S.condiciones) y los datos vienen de GET …/condiciones.
   Quién se sale en plazo, validez, anticipo y exclusiones lo dicen los hallazgos de cada oferente (los mismos que
   presenta Compi, uno a uno); en lo demás, lo normal es lo que piden más. Todo dato pasa por esc(). */

import { esc, num, palabra } from './frases.js';
import { integrante } from './personajes.js';

/* Los hallazgos de condiciones (paso 04, de Compi): desde cada uno se ofrece ver las condiciones de todos. */
export const TIPOS = ['exclusion', 'validez_corta', 'anticipo_alto', 'plazo_mayor'];

const quien = o => o.oferente_corto || o.oferente;
/* «A, B y C»; «e» antes de i- o hi- («Aqua e Hidro Norte»). */
const y = xs => xs.length < 2 ? xs.join('')
  : `${xs.slice(0, -1).join(', ')} ${/^h?i[^aeiouáéíóú]/i.test(xs.at(-1)) ? 'e' : 'y'} ${xs.at(-1)}`;
const dias = n => `${num(n)} ${n === 1 ? 'día' : 'días'}`;
const pct = n => `${num(n)} %`;
/* '2027-01-08' → «8 de enero». */
const diaMes = f => new Date(`${String(f).slice(0, 10)}T12:00:00Z`).toLocaleDateString('es-CL', { day: 'numeric', month: 'long', timeZone: 'UTC' });
const sinPunto = s => String(s ?? '').trim().replace(/[.:;,]+$/, '');
const tiene = (o, tipo) => (o.hallazgos || []).filter(h => h.tipo === tipo);

/* La celda de origen: «COT-SC-2026-118.xlsx, hoja Cotización, fila 20»; en CSV y PDF, «línea». */
function celda(f) {
  if (!f?.archivo) return '';
  const hoja = f.hoja ? (/^página/i.test(f.hoja) ? f.hoja : `hoja ${f.hoja}`) : '';
  const fila = f.fila != null ? `${/\.(csv|pdf)$/i.test(f.archivo) ? 'línea' : 'fila'} ${num(f.fila)}` : '';
  return [f.archivo, hoja, fila].filter(Boolean).join(', ');
}

/* ---------- cada condición, en palabras ---------- */

/* El sujeto de «… dan 30 días»: «Todos» si todos lo dicen; si no, los nombres. */
const sujeto = (xs, todos) => (todos && xs.length > 1 ? { t: 'Todos', pl: true } : { t: y(xs.map(x => x.q)), pl: xs.length > 1 });
const mismo = xs => xs.every(x => x.v === xs[0].v);
const rango = (xs, fmt) => {
  const vs = xs.map(x => x.v), a = Math.min(...vs), b = Math.max(...vs);
  return a === b ? fmt(a) : `entre ${num(a)} y ${fmt(b)}`;
};
/* «Cordillera da 5 % de boleta de garantía; Aqua, 10 %.» */
const cadaUno = (xs, c) => `${xs[0].q} ${c.verbo[0]} ${c.fmt(xs[0].v)}${c.de}` + xs.slice(1).map(x => `; ${x.q}, ${c.fmt(x.v)}`).join('');
/* Lo que no dicen: «Faradio no dice la boleta de garantía.» */
function faltanTxt(faltan, nombre, total) {
  if (!faltan.length) return '';
  if (faltan.length === total && total > 1) return `Nadie dice ${nombre}.`;
  return `${y(faltan)} no ${faltan.length === 1 ? 'dice' : 'dicen'} ${nombre}.`;
}

/* Una condición con número. c: {valor(o), falta(o)?, sale(o)?, fmt, verbo: [sg, pl], de, nombre}. Con sale (hay hallazgos
   de esa condición), lo normal es el resto; sin él, lo que piden más. */
function numerica(os, c) {
  const falta = c.falta || (o => c.valor(o) == null);
  const con = os.filter(o => c.valor(o) != null).map(o => ({ q: quien(o), v: Number(c.valor(o)), sale: !!c.sale?.(o) }));
  const faltan = os.filter(falta).map(quien), todos = !faltan.length && con.length === os.length;
  const salen = con.filter(x => x.sale), resto = con.filter(x => !x.sale);
  const verbo = s => c.verbo[s.pl ? 1 : 0];
  let t = '';
  if (con.length && !salen.length) {
    const s = sujeto(resto, todos);
    if (mismo(resto)) t = `${s.t} ${verbo(s)} ${c.fmt(resto[0].v)}${c.de}.`;
    else if (!c.sale) {   // sin hallazgos: lo que piden más y quién se sale de eso
      const veces = new Map();
      resto.forEach(x => veces.set(x.v, (veces.get(x.v) || 0) + 1));
      const [moda, n] = [...veces].sort((a, b) => b[1] - a[1])[0];
      const unica = [...veces.values()].filter(k => k === n).length === 1;
      t = todos && n > 1 && unica
        ? `Todos ${c.verbo[1]} ${c.fmt(moda)}${c.de}, salvo ${y(resto.filter(x => x.v !== moda).map(x => `${x.q}: ${num(x.v)}`))}.`
        : resto.length <= 3 ? `${cadaUno(resto, c)}.` : `${s.t} ${verbo(s)} ${rango(resto, c.fmt)}${c.de}.`;
    } else t = `${s.t} ${verbo(s)} ${rango(resto, c.fmt)}${c.de}.`;
  } else if (salen.length) {
    const ss = sujeto(salen, false);
    const dicen = salen.length === 1 ? `${salen[0].q} ${c.verbo[0]} ${c.fmt(salen[0].v)}${c.de}` : `${ss.t} ${c.verbo[1]} ${rango(salen, c.fmt)}${c.de}`;
    if (!resto.length) t = `${salen.length === 1 ? dicen : cadaUno(salen, c)}.`;
    else if (todos && mismo(resto) && resto.length > 1) t = `Todos ${c.verbo[1]} ${c.fmt(resto[0].v)}${c.de}, salvo ${y(salen.map(x => `${x.q}: ${num(x.v)}`))}.`;
    else t = `${dicen}; ${resto.length === 1 ? resto[0].q : 'el resto'}, ${rango(resto, c.fmt)}.`;
  }
  return [t, faltanTxt(faltan, c.nombre, os.length)].filter(Boolean).join(' ');
}

/* Una condición en palabras (forma de pago, reajuste, IVA). c: {clase(o) → {clave, sg, pl, corta} | null, nombre}. */
function categorica(os, c) {
  const grupos = new Map(), faltan = [];
  for (const o of os) {
    const k = c.clase(o);
    if (!k) { faltan.push(quien(o)); continue; }
    if (!grupos.has(k.clave)) grupos.set(k.clave, { ...k, qs: [] });
    grupos.get(k.clave).qs.push(quien(o));
  }
  const gs = [...grupos.values()].sort((a, b) => b.qs.length - a.qs.length);   // sort es estable: empate, el primero que apareció
  const todos = !faltan.length && os.length > 1;
  const dice = g => `${y(g.qs)} ${g.qs.length > 1 ? g.pl : g.sg}`;
  let t = '';
  if (gs.length === 1) t = todos ? `Todos ${gs[0].pl}.` : `${dice(gs[0])}.`;
  else if (gs.length) t = todos && gs[0].qs.length > 1 && gs[0].qs.length > gs[1].qs.length
    ? `Todos ${gs[0].pl}, salvo ${y(gs.slice(1).flatMap(g => g.qs.map(q => `${q}: ${g.corta}`)))}.`
    : `${dice(gs[0])}; ${gs.slice(1).map(g => `${y(g.qs)}, ${g.corta}`).join('; ')}.`;
  return [t, faltanTxt(faltan, c.nombre, os.length)].filter(Boolean).join(' ');
}

const PERIODO = [[/quincena/i, 'quincenales'], [/semana/i, 'semanales'], [/mensual|cada mes/i, 'mensuales']];
function formaPago(o) {
  const t = sinPunto(o.forma_pago?.valor ?? o.forma_pago?.texto);
  if (!t) return null;
  const p = PERIODO.find(([re]) => re.test(t))?.[1];
  return p ? { clave: p, sg: `cobra con estados de pago ${p}`, pl: `cobran con estados de pago ${p}`, corta: p }
    : { clave: t.toLowerCase(), sg: `propone «${t}»`, pl: `proponen «${t}»`, corta: `«${t}»` };
}
function reajuste(o) {
  const v = String(o.reajuste?.valor ?? '').trim();
  if (!v) return null;
  if (/^ninguno$/i.test(v)) return { clave: 'ninguno', sg: 'cobra precios fijos, sin reajuste', pl: 'cobran precios fijos, sin reajuste', corta: 'precios fijos' };
  const segun = /^(uf|ipc)$/i.test(v) ? `según ${/^uf$/i.test(v) ? 'la' : 'el'} ${v.toUpperCase()}` : `según ${v}`;
  return { clave: v.toLowerCase(), sg: `reajusta ${segun}`, pl: `reajustan ${segun}`, corta: segun };
}
function iva(o) {
  const v = o.iva_incluido?.valor;
  if (v == null) return null;
  return v ? { clave: 'con', sg: 'cotiza con IVA incluido', pl: 'cotizan con IVA incluido', corta: 'con IVA incluido' }
    : { clave: 'sin', sg: 'cotiza sin IVA', pl: 'cotizan sin IVA', corta: 'sin IVA' };
}

/* «retiro de residuos a botadero autorizado» (la partida del itemizado, del hallazgo) o, sin él, lo que escribió. */
const minus = s => (s && !/^.[A-ZÁÉÍÓÚÑ]/.test(s) ? s.charAt(0).toLowerCase() + s.slice(1) : s || '');
function excluidas(o, hallazgos) {
  const hs = tiene(o, 'exclusion').map(x => hallazgos.find(h => h.id === x.id)).filter(Boolean);
  if (hs.length) return [...new Set(hs.map(h => minus(h.partida_nombre) || h.codigo))];
  return (o.exclusiones || []).filter(e => e.pide_el_itemizado?.length).map(e => sinPunto(e.texto));
}

function exclusiones(os, hallazgos) {
  const salen = os.filter(o => tiene(o, 'exclusion').length || (o.exclusiones || []).some(e => e.pide_el_itemizado?.length));
  const partes = [];
  const de = o => `${quien(o)}: ${y(excluidas(o, hallazgos))}`;
  if (!salen.length) partes.push(os.length > 1 ? 'Nadie deja fuera partidas del itemizado.' : `${quien(os[0])} no deja fuera partidas del itemizado.`);
  else if (salen.length < os.length) partes.push(`Nadie deja fuera partidas del itemizado, salvo ${salen.map(de).join('; ')}.`);
  else partes.push(`${os.length > 1 ? 'Todos dejan' : `${quien(os[0])} deja`} fuera partidas del itemizado. ${salen.map(de).join('; ')}.`);
  /* Lo que excluyen y el itemizado no pide: no se paga aparte, pero conviene saberlo. */
  const otras = os.map(o => ({ o, ts: (o.exclusiones || []).filter(e => !e.pide_el_itemizado?.length).map(e => sinPunto(e.texto)) })).filter(x => x.ts.length);
  for (const { o, ts } of otras)
    partes.push(`${quien(o)} ${salen.includes(o) ? 'también excluye' : 'excluye'} ${y(ts)}, que el itemizado no pide.`);
  const notas = os.filter(o => o.exclusiones_texto?.length).map(quien);
  if (notas.length) partes.push(`${y(notas)} ${notas.length === 1 ? 'deja una nota' : 'dejan notas'} que no supe leer como exclusión.`);
  return partes.join(' ');
}

/* Las nueve líneas. r: GET …/condiciones; os: los oferentes con condiciones leídas; hallazgos: S.hallazgos. */
function lineas(r, os, hallazgos) {
  const u = r.umbrales || {}, adj = r.adjudicacion_probable;
  const validez = (() => {
    const t = [numerica(os, { valor: o => o.validez?.dias, falta: o => o.validez == null, sale: o => tiene(o, 'validez_corta').length,
      fmt: dias, verbo: ['da', 'dan'], de: ' de validez', nombre: 'la validez' })];
    const conFecha = os.filter(o => o.validez && o.validez.dias == null && o.validez.vence_el);
    conFecha.forEach(o => t.push(`${quien(o)} la da hasta el ${diaMes(o.validez.vence_el)}.`));
    const salen = os.filter(o => tiene(o, 'validez_corta').length);
    const antes = salen.filter(o => adj && o.validez?.vence_el && o.validez.vence_el < adj);
    if (antes.length === 1) t.push(`La oferta de ${quien(antes[0])} vence el ${diaMes(antes[0].validez.vence_el)}, antes de la adjudicación probable del ${diaMes(adj)}.`);
    else if (antes.length) t.push(`Las de ${y(antes.map(quien))} vencen antes de la adjudicación probable del ${diaMes(adj)}.`);
    if (salen.length > antes.length && u.validez_minima_dias != null) t.push(`Tu empresa pide al menos ${dias(u.validez_minima_dias)}.`);
    return t.filter(Boolean).join(' ');
  })();
  const anticipo = numerica(os, { valor: o => o.anticipo_pct?.valor, sale: o => tiene(o, 'anticipo_alto').length,
    fmt: pct, verbo: ['pide', 'piden'], de: ' de anticipo', nombre: 'el anticipo' })
    + (os.some(o => tiene(o, 'anticipo_alto').length) && u.anticipo_maximo_pct != null ? ` Tu empresa acepta hasta ${pct(u.anticipo_maximo_pct)}.` : '');
  const sinIva = os.filter(o => o.iva_incluido?.valor === true
    && hallazgos.some(h => h.tipo === 'iva_o_moneda' && h.oferente === o.oferente && h.motivo !== 'sospecha_iva'));
  return [
    { clave: 'plazo', titulo: 'Plazo', dato: o => o.plazo_dias, tipo: 'plazo_mayor',
      texto: (r.plazo_estudio_dias != null ? `El estudio considera ${dias(r.plazo_estudio_dias)}. ` : '')
        + numerica(os, { valor: o => o.plazo_dias?.valor, sale: o => tiene(o, 'plazo_mayor').length,
          fmt: dias, verbo: ['pide', 'piden'], de: '', nombre: 'el plazo' }) },
    { clave: 'validez', titulo: 'Validez de la oferta', dato: o => o.validez, tipo: 'validez_corta', texto: validez },
    { clave: 'forma_pago', titulo: 'Forma de pago', dato: o => o.forma_pago, texto: categorica(os, { clase: formaPago, nombre: 'la forma de pago' }) },
    { clave: 'anticipo', titulo: 'Anticipo', dato: o => o.anticipo_pct, tipo: 'anticipo_alto', texto: anticipo },
    { clave: 'retencion', titulo: 'Retención', dato: o => o.retencion_pct,
      texto: numerica(os, { valor: o => o.retencion_pct?.valor, fmt: pct, verbo: ['retiene', 'retienen'], de: '', nombre: 'la retención' }) },
    { clave: 'garantia', titulo: 'Boleta de garantía', dato: o => o.garantia_pct,
      texto: numerica(os, { valor: o => o.garantia_pct?.valor, fmt: pct, verbo: ['da', 'dan'], de: ' de boleta de garantía', nombre: 'la boleta de garantía' }) },
    { clave: 'reajuste', titulo: 'Reajuste', dato: o => o.reajuste, texto: categorica(os, { clase: reajuste, nombre: 'si reajusta' }) },
    { clave: 'iva', titulo: 'IVA', dato: o => o.iva_incluido,
      texto: categorica(os, { clase: iva, nombre: 'si trae IVA' }) + (sinIva.length
        ? ` ${integrante('uni').nombre} ${sinIva.length === 1 ? 'le sacó el IVA para compararla' : 'les sacó el IVA para compararlas'} con las demás.` : '') },
    { clave: 'exclusiones', titulo: 'Lo que deja fuera', exclusiones: true, tipo: 'exclusion', texto: exclusiones(os, hallazgos) }
  ];
}

/* ---------- HTML ---------- */

/* El botón al hallazgo de esa condición, si está entre los de la licitación. */
function alHallazgo(o, tipo, hallazgos) {
  const h = tipo && tiene(o, tipo).map(x => hallazgos.find(h => h.id === x.id)).find(Boolean);
  return h ? ` <button type="button" data-accion="cond-hallazgo" data-id="${esc(h.id)}">Ver el hallazgo</button>` : '';
}

/* Lo que escribió cada oferente, con su celda. */
function filas(l, os, hallazgos) {
  return os.map(o => {
    let dicho;
    if (l.exclusiones) {
      const xs = [...(o.exclusiones || []), ...(o.exclusiones_texto || [])];
      dicho = xs.length ? xs.map(e => `<p>«${esc(sinPunto(e.texto))}»</p><small>${esc(celda(e.fuente))}${e.codigos ? '' : ' · no supe leerla como exclusión'}</small>`).join('')
        : '<p>No deja nada fuera.</p>';
    } else {
      const d = l.dato(o);
      dicho = d ? `<p>«${esc(sinPunto(d.texto))}»</p><small>${esc(celda(d.fuente))}</small>` : '<p>No lo dice en su cotización.</p>';
    }
    return `<li><b>${esc(quien(o))}</b>${dicho}${alHallazgo(o, l.tipo, hallazgos)}</li>`;
  }).join('');
}

const lineaHTML = (l, os, hallazgos) => `<details class="cond" data-cond="${esc(l.clave)}"><summary><b>${esc(l.titulo)}</b><span>${esc(l.texto)}</span></summary>
    <ul class="chq">${filas(l, os, hallazgos)}</ul></details>`;

/* La escena. r: GET …/condiciones; hallazgos: S.hallazgos (para nombrar las partidas excluidas e ir a cada hallazgo). */
export function escena(r, cod, hallazgos = []) {
  const os = (r.oferentes || []).filter(o => o.leidas), sin = (r.oferentes || []).filter(o => !o.leidas).map(quien);
  const n = (r.oferentes || []).length;
  const intro = !n ? 'Todavía no llega ninguna cotización: no tengo condiciones que comparar.'
    : !os.length ? `No encontré condiciones en ${n === 1 ? 'la cotización' : 'ninguna de las cotizaciones'}: ni plazo, ni validez, ni forma de pago.`
    : `Leí las condiciones de ${n === 1 ? 'la única oferta' : `las ${palabra(n)} ofertas`}.${n > 1 ? ' En cada una te digo lo normal y quién se sale.' : ''}`
      + (sin.length ? ` En la de ${y(sin)} no encontré condiciones.` : '');
  return `<div class="dice"><div class="cod">Condiciones comerciales · ${esc(cod)}</div>
    <h1 id="condT" tabindex="-1">Lo que pide cada uno además del precio.</h1><p>${esc(intro)}</p>
    ${os.length ? `<div class="conds">${lineas(r, os, hallazgos).map(l => lineaHTML(l, os, hallazgos)).join('')}</div>
    <div class="fu">Al abrir cada línea, te muestro lo que escribió cada uno y la celda de donde lo saqué.</div>` : ''}
    <div class="acc"><button class="si" data-accion="cond-volver">Volver →</button></div></div>`;
}

export function cargando(cod) {
  return `<div class="dice" aria-busy="true"><div class="cod">Condiciones comerciales · ${esc(cod)}</div>
    <h1>Déjame juntar lo que pide cada uno.</h1><p class="hace">Releyendo las condiciones de cada cotización…</p></div>`;
}

export function fallo(cod, e) {
  return `<div class="dice"><div class="cod">Condiciones comerciales · ${esc(cod)}</div>
    <h1>No pude juntar las condiciones de las ofertas.</h1><p class="aviso" role="alert">${esc(e?.message || 'Error desconocido.')}</p>
    <div class="acc"><button class="si" data-accion="condiciones">Reintentar</button><button class="saltar" data-accion="cond-volver">Volver</button></div></div>`;
}

/* ---------- las entradas ---------- */

const boton = '<button type="button" data-accion="condiciones">Ver las condiciones de todos</button>';
/* Bajo un hallazgo de condiciones. */
export const desdeHallazgo = h => TIPOS.includes(h?.tipo) ? `<div class="fu">${boton}, para ver cómo se compara con las demás ofertas.</div>` : '';
/* Junto al ranking de Dell. */
export const desdeDell = () => `<div class="fu"><button type="button" data-accion="condiciones">Ver lo que pide cada uno además del precio</button>: plazo, validez, anticipo y lo que deja fuera.</div>`;
/* En el panel «¿De dónde saca esto Compi?». aqui: ya se está en la escena. */
export const panel = aqui => `<div><b>Lo que pide cada uno</b>Además de las cantidades, comparo el plazo, la validez, la forma de pago, el anticipo y lo que deja fuera cada oferta.${aqui ? '' : ` ${boton}`}</div>`;

/* ---------- Dell: la nota de cada fila ---------- */

/* Lo que pesa de las condiciones de un oferente, en pocas palabras: «Condiciones: pide 30 % de anticipo.» o ''.
   o: un oferente del ranking (alertas_comerciales: [{tipo, texto, impacto, puntos}]); las cifras salen de sus hallazgos.
   Las alertas de presupuesto (sobre_presupuesto, baja_temeraria) hablan del precio: no van aquí. */
export function notaDell(o, hallazgos = []) {
  const de = tipo => hallazgos.filter(h => h.tipo === tipo && h.oferente === o.oferente);
  const frase = {
    anticipo_alto: () => { const h = de('anticipo_alto')[0]; return h?.valor != null ? `pide ${pct(h.valor)} de anticipo` : 'pide mucho anticipo'; },
    plazo_mayor: () => { const h = de('plazo_mayor')[0]; return h?.valor != null ? `pide ${dias(h.valor)} de plazo` : 'pide más plazo que el estudio'; },
    validez_corta: () => { const h = de('validez_corta')[0];
      return !h || (h.fuentes || []).some(f => /adjudicaci/i.test(f.texto || '')) ? 'su oferta vence antes de adjudicar' : `su oferta vale solo ${dias(h.valor)}`; },
    exclusion: () => { const ps = [...new Set(de('exclusion').map(h => minus(h.partida_nombre) || h.codigo).filter(Boolean))];
      return ps.length === 1 ? `deja fuera ${ps[0]}` : ps.length ? `deja fuera ${palabra(ps.length)} partidas` : 'deja partidas fuera'; },
    retencion_baja: () => 'ofrece poca retención',
    garantia_baja: () => 'ofrece poca boleta de garantía'
  };
  const fs = [...new Set((o.alertas_comerciales || []).map(a => a.tipo))].filter(t => frase[t]).map(t => frase[t]());
  return fs.length ? `Condiciones: ${y(fs)}.` : '';
}
