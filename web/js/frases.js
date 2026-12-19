/* Arma lo que dice cada integrante a partir de los campos del hallazgo.
   Nombres (partida_nombre, oferente_corto) y números vienen de la API: aquí solo se redacta.
   Todo lo que sale de aquí es texto plano: quien lo inserte en HTML lo escapa con esc(). */

import { integrante } from './personajes.js';

export const esc = v => String(v ?? '').replace(/[&<>"']/g, c =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

export const num = (v, decimales = 3) => Number(v).toLocaleString('es-CL', { maximumFractionDigits: decimales });
export const clp = v => '$' + num(Math.round(v));

/* Cómo la cuadrilla nombra a un oferente: el nombre corto que da la API. */
export const corto = h => h?.oferente_corto || h?.oferente || '';

/* Nombre de la partida dentro de una frase: «Cañería PVC 110 mm» → «cañería PVC 110 mm» (respeta siglas). */
const minus = s => (s && !/^.[A-ZÁÉÍÓÚÑ]/.test(s) ? s.charAt(0).toLowerCase() + s.slice(1) : s || '');
const nombreDe = h => minus(h.partida_nombre) || (h.codigo ? `la partida ${h.codigo}` : 'esa partida');

/* Artículo por la terminación de la primera palabra: regla del castellano, no una lista de partidas. */
function articulo(nombre) {
  const w = (nombre || '').split(/\s+/)[0].toLowerCase();
  if (!w || /^la partida$/.test(nombre)) return null;
  if (/as$/.test(w)) return 'las';
  if (/[oe]s$/.test(w)) return 'los';
  if (/ma$/.test(w)) return 'el';
  if (/(a|ión|dad|tad|ed|ud|umbre)$/.test(w)) return 'la';
  return 'el';
}
const conArticulo = h => {
  if (!h.partida_nombre) return nombreDe(h);
  const n = nombreDe(h), a = articulo(h.partida_nombre);
  return a ? `${a} ${n}` : n;
};
const PRONOMBRE = { el: 'lo', la: 'la', los: 'los', las: 'las' };

const UNIDADES = {
  ML: ['metro', 'metros', 'el metro'], M2: ['metro cuadrado', 'metros cuadrados', 'el metro cuadrado'],
  M3: ['metro cúbico', 'metros cúbicos', 'el metro cúbico'], UN: ['unidad', 'unidades', 'la unidad'],
  KG: ['kilo', 'kilos', 'el kilo'], GL: ['global', 'globales', 'el global']
};
const unidades = (u, n) => (UNIDADES[u] ? UNIDADES[u][n === 1 ? 0 : 1] : u);
const unaUnidad = u => (UNIDADES[u] ? UNIDADES[u][0] : u);
const porUnidad = u => (UNIDADES[u] ? UNIDADES[u][2] : `por ${u}`);
const unos = u => (UNIDADES[u]?.[2].startsWith('la ') ? 'unas' : 'unos');   // «unas 2 unidades», «unos 120 metros»

const PALABRAS = ['cero', 'uno', 'dos', 'tres', 'cuatro', 'cinco', 'seis', 'siete', 'ocho', 'nueve', 'diez'];
const palabra = n => PALABRAS[n] ?? String(n);
const ORDINALES = ['', 'primera', 'segunda', 'tercera', 'cuarta', 'quinta', 'sexta', 'séptima', 'octava', 'novena', 'décima'];
export const ordinal = n => ORDINALES[n] ?? `${n}.ª`;

const lista = xs => xs.length < 2 ? xs.join('') : `${xs.slice(0, -1).join(', ')} y ${xs.at(-1)}`;
const mayus = s => s.charAt(0).toUpperCase() + s.slice(1);

/* «unos 2.400»: redondea a la centena sobre mil, a la decena sobre cien. */
const aprox = v => num(v >= 1000 ? Math.round(v / 100) * 100 : v >= 100 ? Math.round(v / 10) * 10 : Math.round(v));

const esCantidad = h => h && (h.tipo === 'cantidad_baja' || h.tipo === 'cantidad_alta');
const sube = h => h.tipo === 'cantidad_alta' || (h.tipo !== 'cantidad_baja' && (h.delta_pct ?? h.valor - h.referencia) > 0);
/* «en 2 de sus 3 contratos contigo» / «en sus 2 contratos contigo» / «en su único contrato contigo» */
const deSus = (k, n) => n === 1 ? 'en su único contrato contigo' : k === n ? `en sus ${n} contratos contigo` : `en ${k} de sus ${n} contratos contigo`;

/* Cada tipo: cómo se titula, se explica y qué botones lleva. */
const TIPOS = {
  codigo_dudoso(h) {
    const calza = Math.abs(h.delta_pct ?? 0) <= 15;
    const otros = h.referencia != null ? `, unos ${aprox(h.referencia)}` : '';
    return {
      titular: `«${h.texto_original}» la tomé como ${nombreDe(h)}`,
      detalle: h.valor != null
        ? `Las demás líneas calzaron solas. Esta no la había visto escrita así; la cantidad, ${num(h.valor)} ${unidades(h.unidad, h.valor)}, ${calza ? 'calza' : 'no calza'} con lo que cotizan los demás en esa partida${otros}.`
        : 'Las demás líneas calzaron solas. Esta no la había visto escrita así.',
      ok: 'Sí, es esa', no: 'Es otra',
      rok: h.sinonimo_aprendido
        ? 'Aprendí esto. Queda en el diccionario: la próxima vez la reconozco sola.'
        : 'Confirmada. La dejo en la comparación con ese código.',
      rno: 'La saco de la comparación y te pido el código correcto.'
    };
  },

  cantidad(h, { anterior }) {
    const p = nombreDe(h), n = h.valor, otros = h.comparacion?.length ? h.comparacion.length - 1 : null;
    const tambien = esCantidad(anterior) && anterior.oferente === h.oferente && sube(anterior) === sube(h);
    const dif = h.diferencia_clp != null ? clp(h.diferencia_clp) : null;
    const losOtros = otros ? `los otros ${palabra(otros)}` : 'los demás';
    if (sube(h)) {
      return {
        titular: tambien
          ? `También cobra más ${p}: ${num(n)} ${unidades(h.unidad, n)} contra unos ${aprox(h.referencia)}`
          : `${corto(h)} cobra ${num(n)} ${unidades(h.unidad, n)} de ${p}. Los demás ven unos ${aprox(h.referencia)}`,
        detalle: dif ? `Son ${dif} por una cantidad que nadie más ve.`
          : `Es ${Math.round(Math.abs(h.delta_pct))} % más de lo que ven ${losOtros}.`
      };
    }
    return {
      titular: tambien
        ? `También midió menos ${p}: ${num(n)} ${unidades(h.unidad, n)} contra unos ${aprox(h.referencia)}`
        : `${corto(h)} midió ${num(n)} ${unidades(h.unidad, n)} de ${p}. Los demás, unos ${aprox(h.referencia)}`,
      detalle: !dif ? `Es ${Math.round(Math.abs(h.delta_pct))} % menos de lo que ven ${losOtros}.`
        : tambien ? `Faltan ${dif} a su propio precio unitario.`
        : `A su propio precio unitario le faltan ${dif} para cubrir la cantidad que ven ${losOtros}.`
    };
  },

  global_sin_desglose(h) {
    const pron = PRONOMBRE[articulo(h.partida_nombre)] || 'lo';
    const pide = h.referencia != null ? `: ${num(h.referencia)} ${unidades(h.unidad, h.referencia)}` : '';
    return {
      titular: `${corto(h)} cotizó ${conArticulo(h)} en un global, sin desglose`,
      detalle: `Un solo monto de ${clp(h.valor)}, y el itemizado ${pron} pide por ${unaUnidad(h.unidad)}${pide}. Así no se puede comparar ni controlar después en los estados de pago.`
    };
  },

  omision(h) {
    const dif = h.diferencia_clp ? ` A los precios de los demás son ${clp(h.diferencia_clp)}; si queda fuera, se pagan después como aumento de obra.`
      : ' Si queda fuera, se paga después como aumento de obra.';
    return {
      titular: `${corto(h)} no cotizó ${conArticulo(h)}`,
      detalle: `Los demás cotizan ${unos(h.unidad)} ${aprox(h.referencia)} ${unidades(h.unidad, h.referencia)}.${dif}`
    };
  },

  precio_fuera_de_rango(h) {
    const of = h.pu_ofertado ?? h.valor, med = h.pu_historico_mediana ?? h.referencia, r = of / med;
    const pct = Math.round(Math.abs(r - 1) * 100);
    const cuanto = r >= 3 ? 'a más del triple de' : r >= 2 ? 'a más del doble de'
      : r > 1 ? `un ${pct} % más caro que` : `un ${pct} % más barato que`;
    const n = h.contratos_referencia?.length || 0;
    return {
      titular: `${corto(h)} cobra ${conArticulo(h)} ${cuanto} lo que has pagado`,
      detalle: n === 1
        ? `En 1 contrato anterior pagaste ${clp(med)} ${porUnidad(h.unidad)}, en UF de hoy. Ofertó ${clp(of)}.`
        : `En ${n} contratos anteriores la mediana fue ${clp(med)} ${porUnidad(h.unidad)}, en UF de hoy. Ofertó ${clp(of)}.`
    };
  },

  ficha_proveedor(h, { todos }) {
    const cs = h.contratos || [], n = cs.length;
    const aum = cs.filter(c => c.aumento_pct > 0), atr = cs.filter(c => c.atraso_dias > 0);
    const C = corto(h);
    const titular = !n ? `${C} no tiene contratos anteriores contigo`
      : aum.length === 1 ? `${C} ya cobró un aumento de obra ${deSus(1, n)}`
      : aum.length ? `${C} ya cobró aumentos de obra ${deSus(aum.length, n)}`
      : atr.length ? `${C} se atrasó ${deSus(atr.length, n)}`
      : `${C} cumplió sin aumentos ni atrasos ${n === 1 ? 'en su único contrato contigo' : `en sus ${n} contratos contigo`}`;
    const bajas = todos.filter(x => esCantidad(x) && x.oferente === h.oferente && !sube(x) && x.estado !== 'descartada')
      .map(nombreDe);
    const pcts = lista(aum.map(c => `${num(c.aumento_pct)} %`));
    let detalle = aum.length === 1 ? `El aumento fue de ${pcts}` : aum.length ? `Los ${palabra(aum.length)} aumentos fueron de ${pcts}` : '';
    if (bajas.length) detalle += `${detalle ? ', y ahora' : 'Ahora'} vuelve a cubicar bajo la mediana: ${lista([...new Set(bajas)])}`;
    else if (!detalle && atr.length) {
      const dias = atr.reduce((a, c) => a + c.atraso_dias, 0);
      detalle = `Sumó ${num(dias)} ${dias === 1 ? 'día' : 'días'} de atraso${n > 1 ? ' en total' : ''}`;
      if (h.ppc != null) detalle += `, y en obra cumplió el ${num(h.ppc)} % de lo que planificó cada semana (PPC)`;
    } else if (!detalle) detalle = h.ppc != null
      ? `En obra cumplió el ${num(h.ppc)} % de lo que planificó cada semana (PPC)`
      : 'Nada en su historial cambia la lectura de esta oferta';
    return {
      codigo: `${n} ${n === 1 ? 'contrato anterior' : 'contratos anteriores'}`,
      titular, detalle: detalle + '.',
      ok: 'Tenerlo en cuenta', no: 'No aplica aquí',
      rok: 'Lo considero en el puntaje de cumplimiento.',
      rno: 'Lo dejo fuera de esta recomendación.'
    };
  }
};

/* Todo lo que se dice de un hallazgo. todos: la lista completa, en orden (da contexto: «También…»). */
export function frasesDe(h, todos = []) {
  const i = todos.findIndex(x => x.id === h.id);
  const ctx = { todos, anterior: i > 0 ? todos[i - 1] : null };
  const arma = TIPOS[h.tipo] || (esCantidad(h) ? TIPOS.cantidad : null);
  const f = arma ? arma(h, ctx) : {
    titular: `${corto(h)}: ${String(h.tipo).replace(/_/g, ' ')} en ${h.partida_nombre || h.codigo || 'una partida'}`,
    detalle: h.valor != null && h.referencia != null ? `Valor ${num(h.valor)} contra ${num(h.referencia)} de referencia.` : ''
  };
  return {
    codigo: f.codigo ?? h.codigo ?? '',
    oferente: h.oferente,
    titular: f.titular + '.',
    detalle: f.detalle,
    ok: f.ok || 'Confirmar', no: f.no || 'Descartar',
    rok: f.rok || 'Confirmada. Va marcada en el cuadro.',
    rno: f.rno || 'Descartada. Ajusto el umbral de esa partida.',
    consulta: h.tipo !== 'ficha_proveedor'
  };
}

/* ---------- Dell: la recomendación ---------- */

export const PRESETS = ['precio', 'equilibrado', 'cumplimiento'];
export const presetTxt = p => mayus(p);
export const pesosTxt = pesos => Object.entries(pesos || {}).map(([k, v]) => `${k.replace(/_/g, ' ')} ${num(v)} %`).join(' · ');

export function recomendacion(ranking) {
  const primero = ranking.oferentes.find(o => o.posicion === 1) || ranking.oferentes[0];
  if (ranking.oferentes.length === 1) return `Por ahora solo cotizó ${primero.oferente}.`;
  return primero ? `Con tu criterio, te recomendaría ${primero.oferente}.` : 'No tengo oferentes para recomendar.';
}

export function resumen(ranking, hallazgos) {
  if (ranking.oferentes.length === 1) return 'Con una sola oferta no tengo con quién compararla. Súmame otra cotización o, si te basta con esta, adjudícala.';
  const b = ranking.oferentes.find(o => o.posicion_por_precio === 1);
  if (!b) return '';
  const compi = integrante('compi').nombre, archi = integrante('archi').nombre;
  let s = `La oferta más baja es ${b.oferente} (${clp(b.ofertado)})`;
  const ajuste = b.ajustado !== b.ofertado;
  if (ajuste) s += `, pero ${compi} vio que cubicó ${b.ajustado > b.ofertado ? 'menos' : 'más'}. Con la cantidad completa queda en ${clp(b.ajustado)}`;
  const ficha = hallazgos.find(h => h.tipo === 'ficha_proveedor' && h.oferente === b.oferente && h.estado !== 'descartada');
  const aum = ficha ? (ficha.contratos || []).filter(c => c.aumento_pct > 0).length : 0;
  if (aum) {
    const n = ficha.contratos.length, en = aum === n ? `sus ${n}` : `${aum} de ${n}`;
    s += ajuste
      ? `, y ${archi} recuerda que ya cobró esa diferencia como aumento de obra en ${en} contratos`
      : `. ${archi} recuerda que ya cobró aumentos de obra en ${en} contratos`;
  }
  return s + '.';
}

/* ---------- Uni: una cotización que se suma desde la web ---------- */

/* «12 KB», «4,2 MB». Redondea hacia arriba: un archivo apenas sobre el límite no dice «4 MB». */
export const peso = b => b < 1024 * 1024 ? `${num(Math.max(1, Math.ceil(b / 1024)))} KB` : `${num(Math.ceil(b / 1024 / 1024 * 10) / 10, 1)} MB`;

/* Lo que cuenta Uni al terminar. r: la respuesta de POST …/cotizaciones; pend: cuántos de sus hallazgos siguen
   pendientes (si reemplazó la cotización de un oferente, los que ya decidiste conservan tu decisión). */
export function subida(r, pend) {
  const n = r.hallazgos_nuevos?.length || 0, p = r.partidas_leidas;
  const leidas = `Leí ${num(p)} ${p === 1 ? 'partida' : 'partidas'} de ${r.oferente}`;
  const reemplazo = r.reemplazada ? `Ya tenía una cotización de ${r.oferente}: la reemplacé por esta. ` : '';
  return {
    titular: n ? `${leidas}. Encontré ${n} ${n === 1 ? 'cosa' : 'cosas'} para ti.` : `${leidas} y no encontré nada que revisar.`,
    detalle: reemplazo + (!n ? `Queda en la comparación: ${integrante('dell').nombre} ya la considera en su recomendación.`
      : !pend ? (n === 1 ? 'Ya la habías revisado: queda como la decidiste.' : 'Ya las habías revisado: quedan como las decidiste.')
      : pend < n ? `Te muestro ${pend === 1 ? 'la que' : 'las que'} no habías revisado.`
      : n === 1 ? 'Te la muestro.' : 'Te las muestro una a una.')
  };
}

/* ---------- Uni: una licitación creada desde la web ---------- */

/* Lo que Uni ya hizo con el itemizado. l: la fila de GET /licitaciones (partidas: las que tienen código;
   partidas_dudosas: las que no reconoció y quedan fuera de la comparación). '' si no se sabe. */
export function itemizadoTxt(l) {
  if (l?.partidas == null) return '';
  const p = l.partidas, d = l.partidas_dudosas || 0;
  const s = `Ya ordené el itemizado: ${num(p)} ${p === 1 ? 'partida' : 'partidas'} con su código.`;
  return d ? `${s} ${d === 1 ? 'Una línea no la reconocí y queda' : `${mayus(palabra(d))} líneas no las reconocí y quedan`} fuera de la comparación.` : s;
}

/* ---------- Archi: el cierre del contrato ---------- */

/* «+15 %», «−3,5 %», «0 %»; «20 días de atraso» o «sin atraso». */
const pctTxt = p => `${p > 0 ? '+' : p < 0 ? '−' : ''}${num(Math.abs(p), 1)} %`;
const diasTxt = d => `${num(d)} ${d === 1 ? 'día' : 'días'}`;
const atrasoTxt = d => d ? `${diasTxt(d)} de atraso` : 'sin atraso';
/* '2026-11-30' → «30 de noviembre de 2026». */
const fechaLarga = f => new Date(`${f}T12:00:00Z`).toLocaleDateString('es-CL', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });

/* La ficha en pocas palabras: «1 de 4 contratos con aumento de obra y 20 días de atraso en total». */
function historia(f) {
  const cs = f?.contratos || [], n = cs.length;
  const aum = cs.filter(c => c.aumento_pct > 0).length, dias = cs.reduce((a, c) => a + (c.atraso_dias || 0), 0);
  if (!n) return 'sin contratos contigo';
  if (n === 1) return `su único contrato contigo, ${aum || dias ? `con ${lista([aum ? 'aumento de obra' : '', dias ? atrasoTxt(dias) : ''].filter(Boolean))}` : 'sin aumentos ni atrasos'}`;
  const sus = `sus ${num(n)} contratos contigo`;
  if (aum && dias) return `${aum} de ${num(n)} contratos con aumento de obra y ${atrasoTxt(dias)} en total`;
  if (aum) return `${aum} de ${num(n)} contratos con aumento de obra`;
  return dias ? `${atrasoTxt(dias)} en ${sus}` : `${sus} sin aumentos ni atrasos`;
}

const INDICADOR = { aumentos_de_obra: 'aumentos de obra', atraso: 'plazos', ppc: 'cumplimiento semanal' };
const puntos = p => num(Math.round(p * 100));
/* Cómo cambia lo que Dell pondera de su historial: «Dell le baja el puntaje: de 100 a 63 en aumentos de obra…». */
function pondera(antes, despues) {
  const a = Object.fromEntries((antes?.indicadores || []).map(i => [i.clave, i.puntaje]));
  const cs = (despues?.indicadores || []).filter(i => INDICADOR[i.clave] && a[i.clave] != null && puntos(a[i.clave]) !== puntos(i.puntaje));
  if (!cs.length) return '';
  const baja = cs.every(i => i.puntaje < a[i.clave]), sube = cs.every(i => i.puntaje > a[i.clave]);
  return `${integrante('dell').nombre} le ${baja ? 'baja' : sube ? 'sube' : 'cambia'} el puntaje: ${lista(cs.map(i => `de ${puntos(a[i.clave])} a ${puntos(i.puntaje)} en ${INDICADOR[i.clave]}`))}, sobre 100.`;
}

/* Lo que cuenta Archi al cerrar. r: la respuesta de POST o GET …/cierre; C: el nombre corto del proveedor. */
export function cierreTxt(r, C) {
  const c = r.cierre || {}, pct = r.aumento_obra_pct ?? c.aumento_obra_pct ?? 0, d = c.atraso_dias || 0;
  const antes = r.ficha_antes, despues = r.ficha_despues;
  const monto = pct > 0 ? `un ${num(pct, 1)} % sobre lo adjudicado` : pct < 0 ? `un ${num(-pct, 1)} % bajo lo adjudicado` : 'en lo adjudicado';
  const aum = c.aumentos || [], suman = aum.reduce((s, a) => s + (a.monto_clp || 0), 0);
  const cuales = aum.slice(0, 3).map(a => `${minus(a.descripcion)} (${minus(a.motivo)})`);
  if (aum.length > 3) cuales.push(`${palabra(aum.length - 3)} más`);
  let detalle = c.monto_adjudicado_clp != null ? `Adjudicaste ${clp(c.monto_adjudicado_clp)} y se pagaron ${clp(c.monto_final_clp)}.` : '';
  if (aum.length) detalle += ` ${aum.length === 1 ? 'El aumento que me contaste es de' : `Los ${palabra(aum.length)} aumentos que me contaste suman`} ${clp(suman)}: ${lista(cuales)}.`;
  const h = historia(despues), primero = !(antes?.contratos || []).length;
  const ficha = !despues ? ''
    : primero ? `Es el primer contrato de ${C} que anoto: ${h}.`
    : !antes.destaca && despues.destaca ? `${C} pasa de ficha limpia a tener historia: ${h}.`
    : antes.destaca && despues.destaca ? `${C} ya tenía historia y suma este contrato: ${h}.`
    : antes.destaca ? `${C} vuelve a quedar con ficha limpia: ${h}.`
    : `${C} sigue con ficha limpia: ${h}.`;
  const hallazgo = !despues ? ''
    : despues.destaca ? 'En la próxima licitación donde cotice, te lo muestro como hallazgo antes de que adjudiques.'
    : 'Su historial no cambia la lectura de sus ofertas: no te lo mostraré como hallazgo.';
  const billi = integrante('billi').nombre, n = r.precios_agregados?.length || 0, uf = c.uf;
  const enUf = uf?.fecha ? `, en UF del ${fechaLarga(uf.fecha)}${uf.aproximada ? ' (aproximada: no encontré la UF del día de término)' : ''}` : '';
  const repartidos = aum.some(a => a.partida_codigo) ? ' Los aumentos de una partida van repartidos en su precio.' : '';
  return {
    titular: `La obra con ${C} terminó ${monto} y ${d ? `con ${atrasoTxt(d)}` : 'a tiempo'}.`,
    detalle: detalle.trim(),
    ficha, hallazgo, pondera: pondera(antes, despues), billiNombre: billi,
    billi: n ? `Suma a su memoria ${n === 1 ? 'el precio' : `los ${num(n)} precios`} que pagaste en esta obra${enUf}.${repartidos}`
      : 'No suma precios: el contrato no traía partidas con precio unitario.',
    reemplazo: c.reemplaza_cierre_previo ? 'Reemplacé el cierre que tenía anotado.' : ''
  };
}

/* ---------- Archi: quién decidió qué ---------- */

/* Cada acción en tres voces: tú (lo decidiste en este navegador), alguien con nombre, o sin nombre (impersonal). */
const VOZ = {
  confirmar: ['Confirmaste', 'confirmó', 'Se confirmó'], descartar: ['Descartaste', 'descartó', 'Se descartó'],
  decir: ['Dijiste', 'dijo', 'Se dijo'], considerar: ['Tomaste en cuenta', 'tomó en cuenta', 'Se tomó en cuenta'],
  dejar: ['Dejaste fuera', 'dejó fuera', 'Se dejó fuera'], adjudicar: ['Adjudicaste', 'adjudicó', 'Se adjudicó'],
  cambiar: ['Cambiaste', 'cambió', 'Se cambió'], sumar: ['Sumaste', 'sumó', 'Se sumó'],
  reemplazar: ['Reemplazaste', 'reemplazó', 'Se reemplazó'], repetir: ['Repetiste', 'repitió', 'Se repitió'],
  pedir: ['Le pediste a la cuadrilla', 'le pidió a la cuadrilla', 'Se le pidió a la cuadrilla'],
  ensenar: ['Le enseñaste a Uni', 'le enseñó a Uni', 'Se le enseñó a Uni'],
  olvidar: ['Le pediste a Uni que olvidara', 'le pidió a Uni que olvidara', 'Se le pidió a Uni que olvidara'],
  cerrar: ['Cerraste', 'cerró', 'Se cerró'], corregir: ['Corregiste', 'corrigió', 'Se corrigió']
};
const SIN_NOMBRE = 'sin nombre';
const mismo = (a, b) => normalizado(a) === normalizado(b);
const normalizado = s => String(s ?? '').normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().trim();
const vozDe = (autor, yo) => !autor || autor === SIN_NOMBRE ? 2 : yo && mismo(autor, yo) ? 0 : 1;

/* Lo que dijo el hallazgo, como afirmación corta: «Redes cubicó menos en cañería PVC 110 mm». */
function afirmacion(h) {
  const C = corto(h), p = nombreDe(h);
  switch (h.tipo) {
    case 'cantidad_baja': return `${C} cubicó menos en ${p}`;
    case 'cantidad_alta': return `${C} cubicó de más en ${p}`;
    case 'omision': return `${C} no cotizó ${conArticulo(h)}`;
    case 'global_sin_desglose': return `${C} cotizó ${conArticulo(h)} en un global`;
    case 'precio_fuera_de_rango':
      return `${C} cobra ${conArticulo(h)} más ${(h.pu_ofertado ?? h.valor) >= (h.pu_historico_mediana ?? h.referencia) ? 'caro' : 'barato'} de lo que has pagado`;
    default: return null;
  }
}

/* Una decisión sobre un hallazgo. aprendio: el código que Uni aprendió (o undefined) / null si lo olvidó. */
function decision(e, h, di, aprendio) {
  const si = e.despues?.estado === 'confirmada';
  if (!h) return `${di(si ? VOZ.confirmar : VOZ.descartar)} un hallazgo que ya no está en la licitación`;
  if (h.tipo === 'ficha_proveedor') return `${di(si ? VOZ.considerar : VOZ.dejar)} el historial de ${corto(h)}`;
  const uni = aprendio ? `, y ${integrante('uni').nombre} lo aprendió` : aprendio === null ? `, y ${integrante('uni').nombre} lo olvidó` : '';
  if (h.tipo === 'codigo_dudoso')
    return `${di(si ? VOZ.confirmar : VOZ.decir)} que «${h.texto_original}» ${si ? 'es' : 'no es'} ${nombreDe(h)}${uni}`;
  const a = afirmacion(h);
  if (!a) return `${di(si ? VOZ.confirmar : VOZ.descartar)} un hallazgo de ${corto(h) || 'un oferente'}`;
  return si ? `${di(VOZ.confirmar)} que ${a}` : `${di(VOZ.descartar)} el aviso de que ${a}`;
}

function reinicio(e, di) {
  const a = e.antes || {}, n = a.cotizaciones_subidas || 0, partes = [];
  if (a.decisiones) partes.push(`${num(a.decisiones)} ${a.decisiones === 1 ? 'decisión' : 'decisiones'}`);
  if (a.adjudicacion) partes.push(`la adjudicación a ${a.adjudicacion}`);
  if (n) partes.push(n === 1 ? 'la cotización que se sumó' : `las ${num(n)} cotizaciones que se sumaron`);
  return `${di(VOZ.repetir)} la llegada` + (partes.length ? ` y se borró todo: ${lista(partes)}` : '; no había nada que borrar');
}

/* Dos eventos de la misma acción: el segundo llega justo después, del mismo autor. */
const juntos = (a, b) => b && a.autor === b.autor && Math.abs(new Date(b.fecha) - new Date(a.fecha)) <= 2000;

/* El registro en palabras, de lo más reciente a lo más antiguo: [{fecha, texto, autor, quien, reinicio}].
   eventos: los de GET …/auditoria (del más antiguo al más reciente). hallazgos: para nombrarlos como su escena.
   yo: el nombre con que decide quien mira (api.autor()). quien: 'tú', 'sin nombre' o el nombre cuando la frase no lo dice. */
export function registroLineas(eventos, { hallazgos = [], yo = '' } = {}) {
  const out = [], uni = integrante('uni').nombre;
  for (let i = 0; i < eventos.length; i++) {
    const e = eventos[i], sig = eventos[i + 1], v = vozDe(e.autor, yo);
    const di = voz => v === 1 ? `${e.autor} ${voz[1]}` : voz[v];
    const quienEs = v === 0 ? 'tú' : v === 2 ? SIN_NOMBRE : e.autor;
    let texto, enLaFrase = true;
    switch (e.accion) {
      case 'decidir_hallazgo': {
        const h = hallazgos.find(x => x.id === e.objetivo);
        let aprendio;
        if (h?.tipo === 'codigo_dudoso' && sig?.accion === 'corregir_codigo' && sig.objetivo === h.texto_original && juntos(e, sig)) {
          aprendio = sig.despues?.codigo ?? null;
          i++;
        }
        texto = decision(e, h, di, aprendio);
        break;
      }
      case 'corregir_codigo': {
        const cod = e.despues?.codigo, antes = e.antes?.codigo;
        texto = cod ? `${uni} aprendió que «${e.objetivo}» es ${cod}` : `${uni} olvidó que «${e.objetivo}» era ${antes || 'otra partida'}`;
        enLaFrase = false;
        break;
      }
      case 'adjudicar': {
        const previa = e.antes?.oferente;
        texto = previa && previa !== e.objetivo ? `${di(VOZ.cambiar)} la adjudicación de ${previa} a ${e.objetivo}` : `${di(VOZ.adjudicar)} a ${e.objetivo}`;
        break;
      }
      case 'reiniciar': texto = reinicio(e, di); break;
      case 'subir_cotizacion': {
        const d = e.despues || {}, p = d.partidas_leidas, n = d.hallazgos_nuevos || 0;
        texto = `${di(e.antes?.reemplazada ? VOZ.reemplazar : VOZ.sumar)} la cotización de ${e.objetivo}`;
        if (p != null) texto += `: ${uni} leyó ${num(p)} ${p === 1 ? 'partida' : 'partidas'}` + (n ? ` y la cuadrilla encontró ${num(n)} ${n === 1 ? 'cosa' : 'cosas'} para revisar` : '');
        if (sig?.accion === 'correr_agente' && juntos(e, sig)) i++;   // la revisión que sigue a la subida ya está dicha
        break;
      }
      case 'correr_agente': texto = `${di(VOZ.pedir)} otra revisión de toda la licitación`; break;
      case 'agregar_sinonimo': texto = `${di(VOZ.ensenar)} que «${e.objetivo}» es ${e.despues?.codigo}`; break;
      case 'borrar_sinonimo': texto = `${di(VOZ.olvidar)} «${e.objetivo}»`; break;
      case 'cerrar_contrato': {   // «Cerraste el contrato con Sanitaria Cordillera: +15 % y 20 días de atraso»
        const d = e.despues || {}, otra = e.antes?.reemplaza_cierre_previo;
        texto = `${di(otra ? VOZ.corregir : VOZ.cerrar)} ${otra ? 'el cierre del contrato' : 'el contrato'} con ${e.objetivo}`;
        if (d.aumento_obra_pct != null) texto += `: ${pctTxt(d.aumento_obra_pct)} y ${atrasoTxt(d.atraso_dias || 0)}`;
        break;
      }
      default: texto = `Quedó registrado: ${String(e.accion).replace(/_/g, ' ')}`; enLaFrase = false;
    }
    out.push({ fecha: e.fecha, texto, autor: e.autor, quien: enLaFrase && v === 1 ? '' : quienEs, reinicio: e.accion === 'reiniciar' });
  }
  return out.reverse();
}
