/* Billi: el presupuesto del estudio («Pásame tu presupuesto») y cómo queda cada oferta frente a él, como HTML.
   Funciones puras: el estado vive en app.js (S.presupuesto: GET …/presupuesto; S.ppto: la carga en curso) y las frases,
   aquí mismo. La zona del archivo es la de subir.js, con su propio tipo. Todo dato pasa por esc().

   Contra qué se compara: solo contra el presupuesto de la persona (lo que cargó o lo que traía su itemizado). El de las
   demo es ficticio (origen demo_ficticio): Billi lo dice y no compara contra él. */

import { esc, num, clp, porUnidad } from './frases.js';
import { zona, errorArchivo as errorDe } from './subir.js';

const ARCHIVO = { id: 'pArchivo', accion: 'archivo-presupuesto', extensiones: ['.xlsx', '.csv'], formatos: 'Excel (.xlsx) o CSV',
  falta: 'Elige la planilla de tu presupuesto.', sube: 'Sube tu presupuesto' };
export const errorArchivo = f => errorDe(f, ARCHIVO);

const PROPIOS = ['cargado', 'itemizado', 'mixto'];
/* p: GET …/presupuesto (o el resumen {total, origen} de GET /licitaciones/{id}). */
export const propio = p => !!p?.total && PROPIOS.includes(p.origen);
const nDe = (p, origen) => (p?.partidas || []).filter(x => x.origen === origen).length;
/* Lo que cargó la persona (lo que se reemplaza o se quita). Con lo que traía el itemizado no hay nada que quitar. */
export const cargado = p => nDe(p, 'cargado') > 0;

/* ---------- frases ---------- */

const lista = xs => xs.length < 2 ? xs.join('') : `${xs.slice(0, -1).join(', ')} y ${xs.at(-1)}`;
const cuantas = (n, una, varias) => `${num(n)} ${n === 1 ? una : varias}`;
const corto = o => o?.oferente_corto || o?.oferente || '';

/* «$182 millones», «$9,5 millones»; bajo un millón, el monto entero. */
export function millones(v) {
  if (Math.abs(v) < 1e6) return clp(v);
  const m = num(v / 1e6, Math.abs(v) < 1e7 ? 1 : 0);
  return `$${m} ${m === '1' ? 'millón' : 'millones'}`;
}
const pct = p => num(Math.abs(p), Math.abs(p) < 10 ? 1 : 0);
/* «4 % bajo tu presupuesto», «1,5 % sobre» (sin «tu presupuesto» si ya se nombró), «justo en tu presupuesto». */
export function frente(p, nombrar = true) {
  if (p == null) return '';
  if (Math.abs(p) < 0.5) return nombrar ? 'justo en tu presupuesto' : 'justo en lo presupuestado';
  return `${pct(p)} % ${p > 0 ? 'sobre' : 'bajo'}${nombrar ? ' tu presupuesto' : ''}`;
}
/* Con la cantidad completa (lo que Compi ajustó) puede quedar distinto: se dice solo si cambia. */
function conAjuste(o, a) {
  if (a == null || o == null || Math.abs(a - o) < 0.5) return '';
  return ` (${frente(a, false)} con la cantidad completa)`;
}
/* vs: {diferencia_pct, diferencia_ajustado_pct} del ranking, o vs_presupuesto y vs_presupuesto_ajustado de …/presupuesto. */
const quedaTxt = (o, vs, ajustado, nombrar) => `${corto(o)} queda ${frente(vs.diferencia_pct, nombrar)}${conAjuste(vs.diferencia_pct, ajustado)}`;

/* «Tu presupuesto suma $182 millones en 13 partidas.» */
export const sumaTxt = p => `Tu presupuesto suma ${millones(p.total)} en ${cuantas(p.partidas_con_presupuesto ?? 0, 'partida', 'partidas')}.`;

/* Lo que hay que saber para leer la comparación: si no cubre todo el itemizado, si una parte es de la demo. */
function notas(p) {
  const n = p.partidas_con_presupuesto, m = p.partidas_itemizado, d = nDe(p, 'demo_ficticio');
  const xs = [];
  if (n != null && m && n < m) xs.push(`Cubre ${num(n)} de las ${num(m)} partidas del itemizado: las demás no entran en la suma, así que las ofertas se ven más caras de lo que son.`);
  if (d) xs.push(`${d === 1 ? 'Una de esas partidas no venía' : `${num(d)} de esas partidas no venían`} en lo que me pasaste: para ${d === 1 ? 'ella' : 'ellas'} uso el presupuesto de demostración, que es ficticio.`);
  return xs;
}

/* Una frase para todas las ofertas: cuántas quedan bajo y cuál es la más baja (o la más cercana, si todas se pasan). */
function ofertasTxt(os) {
  const bajo = os.filter(o => o.vs_presupuesto.diferencia_pct < -0.5);
  const orden = [...os].sort((a, b) => a.vs_presupuesto.diferencia_pct - b.vs_presupuesto.diferencia_pct), primera = orden[0];
  if (os.length === 1) return `${quedaTxt(primera, primera.vs_presupuesto, primera.vs_presupuesto_ajustado?.diferencia_pct)}.`;
  if (bajo.length === os.length) return `Todas las ofertas quedan bajo tu presupuesto. La más baja, ${corto(primera)}, queda ${frente(primera.vs_presupuesto.diferencia_pct)}.`;
  if (!bajo.length) return `Todas las ofertas quedan sobre tu presupuesto. La más cercana, ${corto(primera)}, queda ${frente(primera.vs_presupuesto.diferencia_pct)}.`;
  if (bajo.length === 1) return `Solo una de las ${num(os.length)} ofertas queda bajo tu presupuesto: ${corto(primera)}, ${frente(primera.vs_presupuesto.diferencia_pct, false)}.`;
  return `${num(bajo.length)} de ${num(os.length)} ofertas quedan bajo tu presupuesto. La más baja, ${corto(primera)}, queda ${frente(primera.vs_presupuesto.diferencia_pct)}.`;
}

/* Una barra por oferente, con el estilo de la evidencia: el monto ofertado; marcada si se pasa del presupuesto. */
function barras(os, total) {
  const mx = Math.max(total, ...os.map(o => o.ofertado || 0), 1);
  return `<div class="ev ev-barras">${os.map(o => {
    const d = o.vs_presupuesto.diferencia_pct;
    return `<div class="ev-f${d > 0.5 ? ' out' : ''}"><span class="ev-n">${esc(corto(o))}</span>`
      + `<span class="ev-b"><i style="width:${Math.max(3, Math.min(100, (o.ofertado || 0) / mx * 100)).toFixed(1)}%"></i></span>`
      + `<span class="ev-v">${esc(`${millones(o.ofertado)} · ${Math.abs(d) < 0.5 ? 'justo' : `${pct(d)} % ${d > 0 ? 'sobre' : 'bajo'}`}`)}</span></div>`;
  }).join('')}</div>`;
}

/* Partidas donde todos los que cotizaron se pasan: apunta a un presupuesto bajo, no a un oferente caro. */
function alertas(p) {
  const as = p.alertas_presupuesto || [];
  if (!as.length) return '';
  return `<h2>Donde quizás estimaste bajo</h2><ul class="chq">${as.map(a => `<li><b>${esc(a.partida || a.codigo)}</b><p>${esc(
    `Los ${num(a.n_oferentes)} que la cotizaron quedan sobre tu presupuesto; el más cercano, ${frente(a.desviacion_min_pct, false)}.`)}</p></li>`).join('')}</ul>`;
}

/* Cómo queda cada oferta. Sin cotizaciones, lo dice. */
function comparacion(p) {
  const os = (p.oferentes || []).filter(o => o.vs_presupuesto);
  const ns = notas(p).map(t => `<p>${esc(t)}</p>`).join('');
  if (!os.length) return `${ns}<p>Cuando lleguen las cotizaciones, te digo cómo queda cada una frente a él.</p>`;
  return `${ns}<h2>Cómo queda cada oferta</h2><p>${esc(ofertasTxt(os))}</p>${barras(os, p.total)}
    <div class="pesos">Tu presupuesto es costo directo; cada oferta trae además sus gastos generales y utilidades.</div>${alertas(p)}`;
}

/* ---------- en el panel de Billi, en su hallazgo de precio y en Dell ---------- */

/* En el panel «¿De dónde saca esto Billi?»: qué presupuesto tiene hoy y la entrada. p null (no llegó o modo ejemplo): nada. */
export function panel(p, entra) {
  if (!p) return '';
  const texto = propio(p)
    ? `${sumaTxt(p)}${p.origen === 'itemizado' ? ' Es el que venía en tu itemizado.' : ''} Con él te digo cómo queda cada oferta.`
    : p.total ? 'Todavía no me pasas tu presupuesto. La demostración trae uno ficticio y no comparo las ofertas contra él.'
    : 'Todavía no me pasas tu presupuesto.';
  const boton = entra ? ` <button data-accion="presupuesto">${propio(p) ? 'Ver tu presupuesto' : 'Pásame tu presupuesto'}</button>` : '';
  return `<div><b>Tu presupuesto</b>${esc(texto)}${boton}</div>`;
}

/* Bajo el hallazgo de precio de Billi: cómo queda ese oferente en esa partida. '' sin presupuesto propio para ella. */
export function partida(h, p) {
  if (h.tipo !== 'precio_fuera_de_rango' || !p) return '';
  const x = (p.partidas || []).find(y => y.codigo === h.codigo);
  if (!x?.pu_estimado_clp || !PROPIOS.includes(x.origen)) return '';
  const d = x.oferentes?.find(o => o.oferente === h.oferente)?.desviacion_pct;
  return `<div class="fu">${esc(`Tu presupuesto para esta partida es ${clp(x.pu_estimado_clp)} ${porUnidad(x.unidad)}${d != null ? `: ${corto(h)} queda ${frente(d, false)}` : ''}.`)}</div>`;
}

/* En Dell, tras la recomendación: cómo queda cada oferta, en el orden del ranking. r: GET …/ranking; p: el presupuesto. */
export function dell(r, p) {
  if (!propio(p)) return '';
  const os = [...r.oferentes].sort((a, b) => a.posicion - b.posicion).filter(o => o.vs_presupuesto);
  if (!os.length) return '';
  return `<p>${esc(`Frente a tu presupuesto de ${millones(p.total)}, ${lista(os.map(o => quedaTxt(o, o.vs_presupuesto, o.vs_presupuesto.diferencia_ajustado_pct, false)))}.`)}</p>`;
}

/* ---------- la escena: cargar, ver, reemplazar o quitar ---------- */

/* campo: 'archivo' | null (lo que respondió la API). */
const avisoId = campo => `p-${campo || 'envio'}-aviso`;
const aviso = (k, campo) => k.error && k.error.campo === campo
  ? `<p class="aviso" id="${avisoId(campo)}" role="alert">${esc(k.error.texto)}</p>` : '';
const invalido = (k, campo) => k.error?.campo === campo ? ` aria-invalid="true" aria-describedby="${avisoId(campo)}"` : '';

/* Lo de adentro del formulario: se vuelve a pintar solo. Con un presupuesto cargado, leer otro pide confirmar (dos pasos). */
export function campos(k, p) {
  const acc = k.estado === 'confirma'
    ? `<div class="confirma" role="group" aria-labelledby="pConfirma-t"><p id="pConfirma-t">${esc(`Ya tengo el presupuesto que me pasaste (${cuantas(nDe(p, 'cargado'), 'partida', 'partidas')}). Si leo «${k.archivo?.name}», lo reemplazo. ¿Sigo?`)}</p>
        <div class="acc"><button class="si" type="submit">Sí, reemplazarlo</button><button class="saltar" type="button" data-accion="presupuesto-no">No, dejarlo como está</button></div></div>`
    : `<div class="acc"><button class="si" type="submit">Leer el presupuesto</button><button class="saltar" type="button" data-accion="salir-presupuesto">Volver sin cargar</button></div>`;
  return `<div class="campo"><span class="campo-e" id="pArchivo-e">Planilla con tu presupuesto</span>${zona(k.archivo, ARCHIVO, invalido(k, 'archivo'))}${aviso(k, 'archivo')}</div>
    ${aviso(k, null)}${acc}`;
}

/* Quitar lo cargado: discreto, con su propia confirmación en dos pasos. Solo si hay algo cargado. */
export function quitar(k, p) {
  if (!cargado(p)) return '';
  if (k.quitar === 'quitando') return `<p class="pesos" role="status">Quitando tu presupuesto…</p>`;
  if (k.quitar === 'confirma') return `<div class="confirma" role="group" aria-labelledby="pQuitar-t">
      <p id="pQuitar-t">${esc(`Quito el presupuesto que me pasaste (${cuantas(nDe(p, 'cargado'), 'partida', 'partidas')}) y vuelvo a lo que había antes. Para recuperarlo tendrías que pasármelo de nuevo. ¿Sigo?`)}</p>${k.quitarError ? `<p class="aviso" role="alert">${esc(k.quitarError)}</p>` : ''}
      <div class="acc"><button class="si" data-accion="quitar-presupuesto-si">Sí, quitarlo</button><button class="saltar" data-accion="quitar-presupuesto-no">No, dejarlo</button></div></div>`;
  return `<div class="acc"><button class="saltar" data-accion="quitar-presupuesto">Quitar mi presupuesto</button></div>`;
}

const PIDE = 'Me sirve una planilla con el código o la descripción de cada partida y su precio unitario estimado, en pesos o en UF.';

/* k: S.ppto; p: el presupuesto de hoy. Con uno propio se ve en palabras y se puede reemplazar; si no, se pide. */
export function formulario(k, p) {
  const tiene = propio(p);
  const intro = tiene ? comparacion(p) + `<h2>¿Me pasas otro?</h2><p>${esc(`${cargado(p) ? 'Si me pasas otro, reemplazo este.' : 'Si me pasas una planilla, uso sus precios en lugar de los del itemizado.'} ${PIDE}`)}</p>`
    : `<p>${esc(`Con él te digo cómo queda cada oferta frente a lo que estimaste. ${PIDE}`)}</p>`;
  return `<div class="dice"><div class="cod">Tu presupuesto</div>
    <h1>${esc(tiene ? sumaTxt(p) : 'Pásame tu presupuesto.')}</h1>${intro}
    <form id="pForm" class="subir" data-accion="cargar-presupuesto" novalidate>${campos(k, p)}</form>
    <div id="pQuitar">${quitar(k, p)}</div></div>`;
}

export function leyendo(k) {
  return `<div class="dice" aria-busy="true"><div class="cod">Tu presupuesto · ${esc(k.archivo?.name)}</div>
    <h1>Estoy leyendo tu presupuesto…</h1>
    <p class="hace">Busco cada partida del itemizado y el precio que estimaste.</p></div>`;
}

/* Por qué no usé una fila. motivo: el de la API (presupuesto_carga.desde_archivo); si cambia, va tal cual. */
const MOTIVO = {
  'sin código NextBrick confiable': () => 'No reconocí la partida con seguridad.',
  'no está en el itemizado': d => `La leí como ${d.codigo}, pero esa partida no está en el itemizado de esta licitación.`,
  'precio no positivo': () => 'El precio no es mayor que cero.'
};
const fila = d => `Fila ${num(d.fila)}: «${d.texto}». ${MOTIVO[d.motivo]?.(d) || d.motivo || ''}`.trim();
const MAX_FILAS = 8;

/* k.r: la respuesta de PUT …/presupuesto (el presupuesto nuevo, con partidas_cargadas e ignoradas). */
export function resultado(k) {
  const r = k.r, ign = r.ignoradas || [], n = r.partidas_cargadas;
  const leidas = `Leí «${k.archivo?.name}» y usé ${cuantas(n, 'partida', 'partidas')}${ign.length ? `; ${cuantas(ign.length, 'fila no la usé', 'filas no las usé')}` : ''}.`;
  const vistas = ign.slice(0, MAX_FILAS);
  return `<div class="dice"><div class="cod">Tu presupuesto · ${esc(k.archivo?.name)}</div>
    <h1>${esc(sumaTxt(r))}</h1><p>${esc(leidas + (k.reemplazo ? ' Reemplacé el que me habías pasado.' : ''))}</p>
    ${comparacion(r)}
    ${vistas.length ? `<h2>Filas que no usé</h2><ul class="chq">${vistas.map(d => `<li><p>${esc(fila(d))}</p></li>`).join('')}</ul>` : ''}
    ${ign.length > vistas.length ? `<p class="pesos">${esc(`Y ${cuantas(ign.length - vistas.length, 'fila más', 'filas más')} que no usé.`)}</p>` : ''}
    <div class="acc"><button class="si" data-accion="salir-presupuesto">Seguir →</button></div></div>`;
}

/* p: el presupuesto que quedó después de quitar lo cargado. */
export function quitado(p) {
  const queda = propio(p) ? `Vuelvo al que venía en tu itemizado: ${sumaTxt(p).charAt(0).toLowerCase()}${sumaTxt(p).slice(1)}`
    : p?.total ? 'Vuelvo al presupuesto de demostración, que es ficticio: no comparo las ofertas contra él.'
    : 'Ya no tengo un presupuesto contra el cual comparar las ofertas.';
  return `<div class="dice"><div class="cod">Tu presupuesto</div>
    <h1>Quité tu presupuesto.</h1><p>${esc(queda)}</p>
    <div class="acc"><button class="si" data-accion="salir-presupuesto">Seguir →</button><button class="saltar" data-accion="presupuesto">Pasarme otro</button></div></div>`;
}
