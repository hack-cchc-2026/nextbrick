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

/* Precio ofertado contra la mediana de lo pagado: «a más del doble de», «un 12 % más barato que». */
function cuanto(of, med) {
  const r = of / med, pct = Math.round(Math.abs(r - 1) * 100);
  return r >= 3 ? 'a más del triple de' : r >= 2 ? 'a más del doble de'
    : r > 1 ? `un ${pct} % más caro que` : `un ${pct} % más barato que`;
}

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
    const of = h.pu_ofertado ?? h.valor, med = h.pu_historico_mediana ?? h.referencia;
    const n = h.contratos_referencia?.length || 0;
    return {
      titular: `${corto(h)} cobra ${conArticulo(h)} ${cuanto(of, med)} lo que has pagado`,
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
  return primero ? `Con tu criterio, te recomendaría ${primero.oferente}.` : 'No tengo oferentes para recomendar.';
}

export function resumen(ranking, hallazgos) {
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

/* ---------- la respuesta del oferente: lo que dice el integrante del hallazgo ---------- */

/* «19 de diciembre», en la hora de Chile. */
const fecha = iso => iso ? new Date(iso).toLocaleDateString('es-CL', { day: 'numeric', month: 'long', timeZone: 'America/Santiago' }) : '';
const cifraTxt = (u, cant, pu) => [cant != null ? `${num(cant)} ${unidades(u, cant)}` : '', pu != null ? `${clp(pu)} ${porUnidad(u)}` : '']
  .filter(Boolean).join(' a ');

/* El formulario de «Llegó la respuesta»: qué pregunta el integrante y cómo se llaman los campos que aplican. */
export function pideRespuesta(h) {
  const C = corto(h), u = h.unidad;
  const ayuda = {
    cantidad_baja: 'Si corrigió la cantidad, anótala y vuelvo a medir contra los demás.',
    precio_fuera_de_rango: 'Si corrigió el precio unitario, anótalo y lo vuelvo a comparar con lo que has pagado.',
    global_sin_desglose: 'Si desglosó el global, anota la cantidad. El precio unitario es opcional: si no viene, reparto el monto del global.',
    omision: `Si te mandó ${conArticulo(h)}, anota la cantidad y el precio unitario: necesito los dos para sumarla.`,
    codigo_dudoso: 'Anoto lo que te dijo. La partida la decides tú.'
  };
  ayuda.cantidad_alta = ayuda.cantidad_baja;
  return {
    titular: `¿Qué te respondió ${C}?`,
    detalle: (ayuda[h.tipo] || 'Anoto lo que te dijo.') + (h.tipo in ayuda && h.tipo !== 'codigo_dudoso' ? ' Si no corrigió nada, deja las cifras en blanco.' : ''),
    texto: `Lo que respondió ${C}`,
    cantidad: esCantidad(h) ? `Cantidad total de ${nombreDe(h)}, en ${unidades(u, 2)}` : `Cantidad, en ${unidades(u, 2)}`,
    precio: `Precio unitario, en pesos por ${unaUnidad(u)}`
  };
}

/* El estado que queda en el hallazgo. k: la consulta (GET …/consultas o la respuesta de «Ya la envié»). */
export const consultaEnviada = (k, h) => ({
  titulo: 'Enviada, esperando respuesta',
  texto: `Le mandaste la consulta a ${corto(h)}${k.enviada_en ? ` el ${fecha(k.enviada_en)}` : ''}. Cuando te responda, cuéntame qué dijo y vuelvo a revisar.`
});

export function consultaRespondida(k, h) {
  const u = k.ultima_respuesta || {}, c = u.correccion;
  const corr = c ? ` Corrigió ${c.cantidad && c.precio ? 'la partida a' : c.cantidad ? 'la cantidad a' : 'el precio unitario a'} ${cifraTxt(h.unidad, c.cantidad?.corregida, c.precio?.corregida)}.` : '';
  return {
    titulo: `Respondida${u.recibida_en ? ` el ${fecha(u.recibida_en)}` : ''}`,
    texto: `${corto(h)} respondió: «${u.resumen || u.texto || ''}».${corr}`
  };
}

/* Qué cambió al registrar la respuesta. r: lo que devuelve POST …/consulta/respuesta; h: el hallazgo como estaba.
   dice: lo que cambió en el hallazgo; ranking: cómo se movió el oferente (o ''); cita: lo que respondió;
   propuesta: si el modelo leyó la respuesta y el hallazgo sigue, lo que propone (la decisión es de la persona). */
export function respuestaOferente(r, h) {
  const u = r.consulta?.ultima_respuesta || {}, c = u.correccion, d = r.hallazgo_despues, C = corto(h);
  const cant = c?.cantidad?.corregida, pu = c?.precio?.corregida;
  let dice;
  if (!c) dice = `Anoté lo que respondió ${C}. No trae una cifra nueva: el hallazgo queda como estaba.`;
  else if (!d) {
    const ya = {
      cantidad_baja: 'ya no cubica menos', cantidad_alta: 'ya no cubica más que los demás',
      precio_fuera_de_rango: 'ya no se sale de lo que has pagado', omision: `ya cotiza ${conArticulo(h)}`,
      global_sin_desglose: `ya cotiza ${conArticulo(h)} por ${unaUnidad(h.unidad)}`
    }[h.tipo] || 'ya no aparece en la revisión';
    dice = `Con ${cifraTxt(h.unidad, cant, pu)}, ${C} ${ya}. Este hallazgo se cierra.`;
  } else if (esCantidad(d)) {
    dice = `Con ${num(d.valor)} ${unidades(d.unidad, d.valor)}, ${C} sigue ${sube(d) ? 'cobrando más' : 'midiendo menos'} que los demás: ellos ven unos ${aprox(d.referencia)}.`;
  } else if (d.tipo === 'precio_fuera_de_rango') {
    const of = d.pu_ofertado ?? d.valor;
    dice = `Sigue fuera de rango: con ${clp(of)} ${porUnidad(d.unidad)}, ${C} cobra ${cuanto(of, d.pu_historico_mediana ?? d.referencia)} lo que has pagado.`;
  } else dice = `Con la cifra corregida el hallazgo sigue abierto: ${frasesDe(d).titular}`;

  let ranking = '';
  const a = r.ranking?.antes?.find(o => o.oferente === h.oferente), b = r.ranking?.despues?.find(o => o.oferente === h.oferente);
  if (a && b) {
    ranking = a.posicion !== b.posicion
      ? `${C} pasa de ${a.posicion}.º a ${b.posicion}.º en el ranking con criterio ${r.ranking.preset}.`
      : `En el ranking con criterio ${r.ranking.preset}, ${C} sigue ${a.posicion}.º.`;
    if (a.ofertado !== b.ofertado) ranking += ` Su oferta pasa de ${clp(a.ofertado)} a ${clp(b.ofertado)}.`;
  }
  const propuesta = d && u.resumen_por === 'modelo' && u.propone_resuelto != null
    ? `Leyendo su respuesta, creo que ${u.propone_resuelto ? 'lo aclara' : 'no lo aclara'}${u.motivo_propuesta ? `: ${minus(u.motivo_propuesta).replace(/\.$/, '')}` : ''}. Decides tú.` : '';
  return { dice, ranking, cita: `${C} respondió: «${u.resumen || u.texto || ''}».`, propuesta };
}
