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
  const w = (nombre || '').split(/\s+/)[0].toLowerCase().replace(/[^\p{L}]/gu, '');   // «Pruebas, mediciones…» → «pruebas»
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
export const porUnidad = u => (UNIDADES[u] ? UNIDADES[u][2] : `por ${u}`);
const unos = u => (UNIDADES[u]?.[2].startsWith('la ') ? 'unas' : 'unos');   // «unas 2 unidades», «unos 120 metros»

const PALABRAS = ['cero', 'uno', 'dos', 'tres', 'cuatro', 'cinco', 'seis', 'siete', 'ocho', 'nueve', 'diez'];
export const palabra = n => PALABRAS[n] ?? String(n);
const ORDINALES = ['', 'primera', 'segunda', 'tercera', 'cuarta', 'quinta', 'sexta', 'séptima', 'octava', 'novena', 'décima'];
export const ordinal = n => ORDINALES[n] ?? `${n}.ª`;

export const lista = xs => xs.length < 2 ? xs.join('') : `${xs.slice(0, -1).join(', ')} y ${xs.at(-1)}`;
export const mayus = s => s.charAt(0).toUpperCase() + s.slice(1);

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

/* Una línea dudosa del itemizado del estudio (licitación creada desde la web): no es de un oferente, no se le consulta a nadie. */
export const ITEMIZADO = 'Itemizado del estudio';   // licitaciones_creadas.OFERENTE_ITEMIZADO
export const delItemizado = h => h?.oferente === ITEMIZADO;

/* Condiciones comerciales: días como los dice una persona, y la validez según contra qué se midió (la adjudicación probable
   o el mínimo de la empresa; solo lo dice su fuente). */
const dias = n => `${num(n)} ${n === 1 ? 'día' : 'días'}`;
const antesDeAdjudicar = h => (h.fuentes || []).some(f => /adjudicaci/i.test(f.texto || ''));
const suCotizacion = h => h.texto_original ? ` En su cotización dice: «${String(h.texto_original).trim().replace(/[.:;,]+$/, '')}».` : '';
/* Moneda e IVA: cómo venía la cotización (h.moneda_iva o, si no viene, lo que se sabe del hallazgo). */
const venia = h => {
  const m = h.moneda_iva || {};
  return { uf: (m.moneda_original || h.unidad) === 'UF', iva: m.iva_original === 'incluido', uf_usada: m.uf_usada };
};
/* «18 de diciembre» de una fecha 'aaaa-mm-dd'. */
const diaMes = f => new Date(`${f}T12:00:00Z`).toLocaleDateString('es-CL', { day: 'numeric', month: 'long', timeZone: 'UTC' });
/* Para las decisiones sobre condiciones comerciales: no cambian el precio ni el ranking, quedan para quien adjudica. */
const CONDICION = { rok: 'Confirmada. Queda anotada para quien adjudica.', rno: 'Descartada. No la cuento como problema de esta oferta.' };

/* Cada tipo: cómo se titula, se explica y qué botones lleva. */
const TIPOS = {
  codigo_dudoso(h) {
    if (delItemizado(h)) {
      const fila = h.fuente?.fila != null ? `la fila ${num(h.fuente.fila)} del itemizado` : 'una línea del itemizado';
      const cuanto = h.valor != null ? `, ${num(h.valor)} ${unidades(h.unidad, h.valor)}` : '';
      if (!h.codigo) return {
        titular: `No reconocí «${h.texto_original}» en el itemizado`,
        detalle: `Es ${fila}${cuanto}. No sé a qué partida corresponde, así que queda fuera de la comparación: las cotizaciones no se comparan en esa línea.`,
        ok: 'Dejarla fuera', no: 'Descartar',
        rok: 'Queda fuera de la comparación. Si la necesitas, corrige su descripción en el itemizado.',
        rno: 'Descartada. No te la vuelvo a mostrar.'
      };
      return {
        titular: `«${h.texto_original}» la tomé como ${nombreDe(h)}`,
        detalle: `Es ${fila}${cuanto}. Las demás líneas calzaron solas; esta no la había visto escrita así.`,
        ok: 'Sí, es esa', no: 'Es otra',
        rok: h.sinonimo_aprendido
          ? 'Aprendí esto. Queda en el diccionario: la próxima vez la reconozco sola.'
          : 'Confirmada. La dejo en la comparación con ese código.',
        rno: 'La saco de la comparación: sin su código, las cotizaciones no se comparan en esa línea.'
      };
    }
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
  },

  /* Condiciones comerciales (Compi, paso 04): lo que dice cada cotización contra lo que pide el estudio. No cambian el
     precio ni el ranking: la persona decide o consulta. */
  exclusion(h) {
    const pide = h.referencia != null ? `pide ${num(h.referencia)} ${unidades(h.unidad, h.referencia)}` : 'la pide';
    return {
      titular: `${corto(h)} deja fuera ${conArticulo(h)}`,
      detalle: `En sus condiciones excluye «${h.texto_original}», y el itemizado ${pide}. Si queda fuera, se paga después como aumento de obra.`,
      ok: 'Sí, la deja fuera', no: 'No, la incluye',
      rok: CONDICION.rok, rno: 'Descartada. La doy por incluida en su oferta.'
    };
  },

  validez_corta(h) {
    const adj = antesDeAdjudicar(h);
    return {
      codigo: 'Validez de la oferta',
      titular: adj ? `La oferta de ${corto(h)} vence antes de que alcances a adjudicar` : `La oferta de ${corto(h)} vale solo ${dias(h.valor)}`,
      detalle: (adj ? `Vale ${dias(h.valor)} desde que llegó, y la adjudicación probable es a los ${dias(h.referencia)}.`
        : `Tu empresa pide que dure al menos ${dias(h.referencia)}.`) + ` Si vence antes de adjudicar, puede cambiar el precio.${suCotizacion(h)}`,
      ok: 'Sí, vence antes', no: 'Alcanza igual',
      rok: 'Confirmada. Conviene pedirle que extienda la validez.', rno: CONDICION.rno
    };
  },

  anticipo_alto(h) {
    return {
      codigo: 'Forma de pago',
      titular: `${corto(h)} pide un ${num(h.valor)} % de anticipo`,
      detalle: `Es más que el ${num(h.referencia)} % que acepta la empresa como máximo: pagarías una parte grande antes de ver avance en obra.${suCotizacion(h)}`,
      ok: 'Sí, es alto', no: 'Lo acepto',
      rok: CONDICION.rok, rno: 'Descartada. Ese anticipo te sirve.'
    };
  },

  plazo_mayor(h) {
    const mas = h.valor - h.referencia, pct = h.delta_pct != null ? `, un ${num(Math.round(h.delta_pct))} %` : '';
    return {
      codigo: 'Plazo de ejecución',
      titular: `${corto(h)} pide ${dias(h.valor)} para la obra; el estudio considera ${num(h.referencia)}`,
      detalle: `Son ${dias(mas)} más${pct}. Si la obra no tiene esa holgura, el atraso se arrastra a lo que viene después.${suCotizacion(h)}`,
      ok: 'Sí, es mucho', no: 'Alcanza',
      rok: CONDICION.rok, rno: 'Descartada. Ese plazo te sirve.'
    };
  },

  /* Uni (paso 02): la cotización venía en UF o con IVA y la llevé a pesos netos (motivo normalizada), o creo que trae IVA
     sin decirlo (sospecha_iva: no la cambié). */
  iva_o_moneda(h) {
    const C = corto(h);
    if (h.motivo === 'sospecha_iva') return {
      codigo: 'Moneda e IVA',
      titular: `Creo que ${C} cotizó con IVA y no lo dice`,
      detalle: `Sus precios quedan ${h.delta_pct != null ? `un ${num(Math.abs(h.delta_pct), 1)} %` : 'casi un 19 %'} sobre los de los demás, justo lo que suma el IVA, y la cotización no dice si lo trae. Sin IVA serían ${clp(h.referencia)} en vez de ${clp(h.valor)}. No lo cambié: confírmalo con ${C}.`,
      ok: 'Sí, trae IVA', no: 'No, es neta',
      rok: 'Anotado: su oferta trae el IVA adentro. Para compararla bien, pídele la cotización neta.',
      rno: 'Anotado: la dejo como neta, tal como viene.'
    };
    const v = venia(h), u = v.uf_usada;
    const titular = v.uf && v.iva ? `${C} cotizó en UF y con IVA: la llevé a pesos netos`
      : v.uf ? `${C} cotizó en UF: la llevé a pesos para compararla`
      : v.iva ? `${C} cotizó con IVA incluido: se lo saqué para compararla`
      : `Llevé la cotización de ${C} a pesos netos para compararla`;
    const aUf = u?.valor_clp ? `, con la UF del ${u.fecha ? diaMes(u.fecha) : 'día'} ($${num(u.valor_clp, 2)}),` : '';
    const detalle = v.uf ? `Sus ${num(h.valor, 2)} UF${v.iva ? ' con IVA' : ''}${aUf} son ${clp(h.referencia)} netos.`
      : v.iva ? `Su total, ${clp(h.valor)}, trae el IVA${h.diferencia_clp ? ` (${clp(h.diferencia_clp)})` : ''}: sin él son ${clp(h.referencia)}.`
      : `Quedó en ${clp(h.referencia)} netos.`;
    return {
      codigo: 'Moneda e IVA',
      titular, detalle: `${detalle} Así la comparo con los demás.`,
      ok: 'Está bien', no: 'La leí mal',
      rok: 'Confirmada. Queda en pesos netos en la comparación.',
      rno: `Anotado. Para corregirla necesito saber cómo viene: pregúntale a ${C}.`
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
    consulta: h.tipo !== 'ficha_proveedor' && !delItemizado(h)   // una línea del itemizado no tiene oferente a quien preguntarle
  };
}

/* ---------- Dell: la recomendación ---------- */

export const PRESETS = ['precio', 'equilibrado', 'cumplimiento', 'integral'];   // integral: Dell explica con integral.js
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
   pendientes (si reemplazó la cotización de un oferente, los que ya decidiste conservan tu decisión). previos: al
   reemplazar sin nada nuevo (desde #103 hallazgos_nuevos trae solo lo que no estaba), {n, pend} de lo que ya tenía. */
export function subida(r, pend, previos = null) {
  const n = r.hallazgos_nuevos?.length || 0, p = r.partidas_leidas;
  const leidas = `Leí ${num(p)} ${p === 1 ? 'partida' : 'partidas'} de ${r.oferente}`;
  const reemplazo = r.reemplazada && !(r.version > 1) ? `Ya tenía una cotización de ${r.oferente}: la reemplacé por esta. ` : '';   // con versiones lo dice versionSubida
  if (!n && r.reemplazada && previos?.n) return {
    titular: `${leidas} y no encontré nada nuevo.`,
    detalle: reemplazo + (!previos.pend ? 'Lo que ya había encontrado en su cotización sigue como lo decidiste.'
      : `De lo que ya había encontrado en su cotización, ${previos.pend === 1 ? 'queda una cosa' : `quedan ${palabra(previos.pend)} cosas`} por decidir.`)
  };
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

/* Lo que respondió, tal cual, entre comillas; el punto de la frase solo si no trae uno (sin «….».). */
const dicho = u => { const t = String(u.resumen || u.texto || '').trim(); return `«${t}»${/[.!?…]$/.test(t) ? '' : '.'}`; };

export function consultaRespondida(k, h) {
  const u = k.ultima_respuesta || {}, c = u.correccion;
  const corr = c ? ` Corrigió ${c.cantidad && c.precio ? 'la partida a' : c.cantidad ? 'la cantidad a' : 'el precio unitario a'} ${cifraTxt(h.unidad, c.cantidad?.corregida, c.precio?.corregida)}.` : '';
  return {
    titulo: `Respondida${u.recibida_en ? ` el ${fecha(u.recibida_en)}` : ''}`,
    texto: `${corto(h)} respondió: ${dicho(u)}${corr}`
  };
}

/* Qué cambió al registrar la respuesta. r: lo que devuelve POST …/consulta/respuesta; h: el hallazgo como estaba.
   dice: lo que cambió en el hallazgo; ranking: cómo se movió el oferente (o ''); cita: lo que respondió;
   propuesta: si el modelo leyó la respuesta y el hallazgo sigue, lo que propone (la decisión es de la persona).
   La API dice si se cerró (cerrado) y si sigue con otro id (hallazgo_cambio_id: p. ej. de cantidad baja a alta); su nota
   dice lo mismo sin cifras: aquí se cuenta con esas marcas, en palabras del integrante. */
export function respuestaOferente(r, h) {
  const u = r.consulta?.ultima_respuesta || {}, c = u.correccion, d = r.hallazgo_despues, C = corto(h);
  const cant = c?.cantidad?.corregida, pu = c?.precio?.corregida;
  let dice;
  if (!c) dice = `Anoté lo que respondió ${C}. No trae una cifra nueva: el hallazgo queda como estaba.`;
  else if (r.hallazgo_cambio_id && d) dice = `Con ${cifraTxt(h.unidad, cant, pu)}, el hallazgo sigue, ahora de otra forma: ${frasesDe(d).titular}`;
  else if (r.cerrado ?? !d) {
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
  return { dice, ranking, cita: `${C} respondió: ${dicho(u)}`, propuesta };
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

/* ---------- Uni: lo que llega por correo ---------- */

/* El nombre del remitente («Hidro Norte <ventas@hidronorte.cl>» → «Hidro Norte»); '' si solo trae la dirección. */
export const nombreRemitente = c => String(c?.remitente ?? '').match(/^\s*"?([^"<]*?)"?\s*</)?.[1].trim() || '';
/* La dirección del remitente en palabras. La bandeja es pública y la API la enmascara: «v***@dominio.cl» → «alguien de
   dominio.cl»; «***» (sin correo) → ''. */
const direccion = c => {
  const s = String(c?.remitente ?? '').replace(/^.*<|>.*$/g, '').trim();
  if (/^\**$/.test(s)) return '';
  const m = s.match(/^[^@\s]*\*\*\*@(\S+)$/);
  return m ? `alguien de ${m[1]}` : s;
};
/* Cómo nombra Uni a quien mandó el correo: el oferente que reconoció, el nombre del remitente o su dirección. */
const deQuien = c => c.oferente || nombreRemitente(c) || direccion(c) || 'alguien sin nombre';
const cosas = n => `${num(n)} ${n === 1 ? 'cosa' : 'cosas'}`;

/* Una línea de la bandeja: {texto, nota}. lic: el nombre de su licitación (o ''). El motivo lo escribe la API para
   personas: va tal cual. */
export function correoTxt(c, lic) {
  const X = deQuien(c), para = lic ? ` para ${lic}` : '';
  // un correo con [NB:nueva] crea la licitación con su itemizado (correo.md): se dice eso, no «llegó la cotización»
  if (c.estado === 'procesado' && c.licitacion_creada)
    return { texto: `Este correo de ${X} creó la licitación ${lic || c.licitacion_id || 'nueva'}.`, nota: c.asunto ? `«${c.asunto}»` : '' };
  if (c.estado === 'procesado') {
    const cs = (c.adjuntos || []).filter(a => a.estado === 'cargado');
    const p = cs.reduce((s, a) => s + (a.partidas_leidas || 0), 0), n = cs.reduce((s, a) => s + (a.hallazgos_nuevos || 0), 0);
    const llego = cs.length > 1 ? `Llegaron ${palabra(cs.length)} cotizaciones de ${X}${para}` : `Llegó la cotización de ${X}${para}`;
    // la vista pública de la bandeja no trae los números de cada adjunto: sin ellos, no se inventan
    const cuenta = cs.some(a => a.partidas_leidas != null)
      ? `leí ${num(p)} ${p === 1 ? 'partida' : 'partidas'} y ${n ? `encontré ${cosas(n)}` : 'no encontré nada que revisar'}`
      : `${cs.length > 1 ? 'las sumé' : 'la sumé'} y los Brickies ya ${cs.length > 1 ? 'las revisaron' : 'la revisaron'}`;
    return { texto: `${llego}: ${cuenta}.`,
      nota: c.motivo ? `No pude leer todo: ${conPunto(c.motivo)}` : '' };
  }
  if (c.estado === 'sin_licitacion') {
    const archivos = (c.adjuntos || []).filter(a => a.estado === 'pendiente').map(a => a.nombre);
    return { texto: `No supe a qué licitación va este correo de ${X}.`,
      nota: [c.asunto ? `«${c.asunto}»` : 'Sin asunto', lista(archivos)].filter(Boolean).join(' · ') };
  }
  if (c.estado === 'por_clasificar') {
    const nota = [c.asunto ? `«${c.asunto}»` : 'Sin asunto', conPunto(c.motivo)].filter(Boolean).join(' · ');
    return c.clasificacion?.etiqueta === 'licitacion'
      ? { texto: `Este correo de ${X} parece una licitación nueva, no una cotización.`, nota }
      : { texto: `No supe si este correo de ${X} trae una cotización.`, nota };
  }
  if (c.estado === 'error') return { texto: `Llegó un correo de ${X}${para}, pero no pude leer la cotización.`, nota: conPunto(c.motivo) };
  if (c.estado === 'sin_adjunto') return { texto: `Llegó un correo de ${X} sin la cotización adjunta.`, nota: conPunto(c.motivo) };
  return { texto: `Llegó un correo de ${X}.`, nota: conPunto(c.motivo) };
}

/* Lo que dice Uni arriba de la bandeja. n: cuántos correos esperan que la persona los asigne; id: la licitación abierta. */
export function bandejaTxt(correos, n, id) {
  const ruta = `Para que llegue sola, el asunto del correo lleva [NB:${id}] (el código de esta licitación).`;
  if (!correos.length) return { titular: 'Todavía no llega nada por correo.',
    detalle: `Cuando un oferente mande su cotización por correo con [NB:${id}] en el asunto, la sumo sola a esta licitación y los Brickies la revisan. Si no trae el código, te pregunto a cuál va.`, ruta: '' };
  return { titular: 'Esto llegó por correo.',
    detalle: !n ? 'Lo más reciente primero.'
      : n === 1 ? 'Uno necesita que me digas a qué licitación va: está primero.'
      : `${mayus(palabra(n))} necesitan que me digas a qué licitación van: están primero.`,
    ruta };
}

/* El aviso discreto en la escena vacía de Uni: [texto, botón]. */
export const porAsignarTxt = n => n === 1 ? ['Llegó por correo una cotización que necesita tu ayuda.', 'Verla']
  : [`Llegaron por correo ${palabra(n)} cotizaciones que necesitan tu ayuda.`, 'Verlas'];

/* Lo que cuenta Uni al asignar un correo. r: el correo como quedó; lic: el nombre de la licitación; aqui: es la abierta;
   pend: cuántos hallazgos nuevos quedan pendientes en ella. */
export function asignadoTxt(r, lic, aqui, pend) {
  if (r.estado !== 'procesado') return 'Lo intenté, pero no pude leer la cotización. Te dejo el motivo arriba.';
  if (!aqui) return `Listo, la sumé a ${lic || r.licitacion_id}. La ves al abrir esa licitación.`;
  return `Listo, la sumé a esta licitación.${pend ? ` ${pend === 1 ? 'Hay una cosa nueva' : `Hay ${palabra(pend)} cosas nuevas`} para ti.` : ''}`;
}

/* ---------- desde tu última visita ---------- */

/* «Desde tu última visita pasaron tres cosas.» n: cuántas novedades. */
export const novedadesTxt = n => n === 1 ? 'Desde tu última visita pasó una cosa.' : `Desde tu última visita pasaron ${palabra(n)} cosas.`;
/* Cuándo pasó, con la hora de este computador: «hoy, 10:32», «ayer, 18:05», «12 dic., 09:10». '' si no es una fecha. */
export function cuandoTxt(iso, ahora = new Date()) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  const ayer = new Date(ahora);
  ayer.setDate(ayer.getDate() - 1);
  const dia = d.toDateString() === ahora.toDateString() ? 'hoy' : d.toDateString() === ayer.toDateString() ? 'ayer'
    : d.toLocaleDateString('es-CL', { day: 'numeric', month: 'short' });
  return `${dia}, ${d.toLocaleTimeString('es-CL', { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })}`;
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
    ppc: c.ppc != null ? `De lo que prometía hacer cada semana, cumplía el ${num(c.ppc, 1)} %: lo anoto en su historial.` : '',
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
  pedir: ['Les pediste a los Brickies', 'les pidió a los Brickies', 'Se les pidió a los Brickies'],
  ensenar: ['Le enseñaste a Uni', 'le enseñó a Uni', 'Se le enseñó a Uni'],
  olvidar: ['Le pediste a Uni que olvidara', 'le pidió a Uni que olvidara', 'Se le pidió a Uni que olvidara'],
  cerrar: ['Cerraste', 'cerró', 'Se cerró'], corregir: ['Corregiste', 'corrigió', 'Se corrigió'],
  preguntar: ['Le preguntaste a', 'le preguntó a', 'Se le preguntó a'], anotar: ['Anotaste', 'anotó', 'Se anotó'],
  asignar: ['Asignaste', 'asignó', 'Se asignó'],
  reabrir: ['Reabriste', 'reabrió', 'Se reabrió'], mover: ['Moviste', 'movió', 'Se movió'],
  poner: ['Le pusiste', 'le puso', 'Se le puso'], quitar: ['Quitaste', 'quitó', 'Se quitó'],
  guardar: ['Guardaste', 'guardó', 'Se guardó'], invitar: ['Invitaste', 'invitó', 'Se invitó'],
  recordar: ['Le pediste a Uni', 'le pidió a Uni', 'Se le pidió a Uni'], volver: ['Volviste', 'volvió', 'Se volvió'],
  vigente: ['Dejaste vigente', 'dejó vigente', 'Quedó vigente'], abrir: ['Abriste', 'abrió', 'Se abrió'],
  cargar: ['Cargaste', 'cargó', 'Se cargó'], recuperar: ['Recuperaste', 'recuperó', 'Se recuperó'],
  armar: ['Armaste', 'armó', 'Se armó'], crear: ['Creaste', 'creó', 'Se creó'], borrar: ['Borraste', 'borró', 'Se borró']
};
const SIN_NOMBRE = 'sin nombre';
/* Quien decidió sin escribir su nombre, en palabras (la API anota «sin nombre»). */
export const NADIE = 'alguien que no dejó su nombre';
const CORREO = 'correo', CORREOS = ['ingesta_correo', 'asignar_correo'];   // ingesta_correo.AUTOR_CORREO y sus acciones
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
    case 'exclusion': return `${C} deja fuera ${conArticulo(h)}`;
    case 'validez_corta': return `la oferta de ${C} vence antes de lo necesario`;
    case 'anticipo_alto': return `${C} pide un ${num(h.valor)} % de anticipo`;
    case 'plazo_mayor': return `${C} pide más plazo que el del estudio`;
    case 'iva_o_moneda': {
      if (h.motivo === 'sospecha_iva') return `${C} cotizó con IVA sin decirlo`;
      const v = venia(h);
      return `la cotización de ${C} venía ${v.uf && v.iva ? 'en UF y con IVA' : v.uf ? 'en UF' : v.iva ? 'con IVA' : 'en otra moneda'} y quedó en pesos netos`;
    }
    default: return null;
  }
}

/* Una decisión sobre un hallazgo. aprendio: el código que Uni aprendió (o undefined) / null si lo olvidó. */
function decision(e, h, di, aprendio, de = '') {
  const si = e.despues?.estado === 'confirmada';
  if (!h) return `${di(si ? VOZ.confirmar : VOZ.descartar)} un hallazgo${de ? ` sobre ${de}` : ''} que ya no está en la licitación`;
  if (h.tipo === 'ficha_proveedor') return `${di(si ? VOZ.considerar : VOZ.dejar)} el historial de ${corto(h)}`;
  const uni = aprendio ? `, y ${integrante('uni').nombre} lo aprendió` : aprendio === null ? `, y ${integrante('uni').nombre} lo olvidó` : '';
  if (h.tipo === 'codigo_dudoso' && !h.codigo)   // una línea del itemizado sin partida: confirmarla la deja fuera
    return si ? `${di(VOZ.dejar)} «${h.texto_original}» de la comparación` : `${di(VOZ.descartar)} el aviso de «${h.texto_original}»`;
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
  const d = e.despues || {};   // borro_cierre: se borró el cierre del contrato (y lo que sumó a la ficha y al histórico)
  if (d.borro_cierre) partes.push(`el cierre del contrato${d.cierre_oferente ? ` con ${d.cierre_oferente}` : ''}${d.aumento_obra_pct != null ? ` (${pctTxt(d.aumento_obra_pct)})` : ''}`);
  return `${di(VOZ.repetir)} la llegada` + (partes.length ? ` y se borró todo: ${lista(partes)}` : '; no había nada que borrar');
}

/* Dos eventos de la misma acción: el segundo llega justo después, del mismo autor. */
const juntos = (a, b) => b && a.autor === b.autor && Math.abs(new Date(b.fecha) - new Date(a.fecha)) <= 2000;

/* El oferente de un evento sobre un hallazgo que ya no está (una cifra nueva le cambia el id): el que trae el evento o,
   si no, el que va en el id (pipeline.id_alerta: «<licitación>-<tipo>-<oferente>-<código>…», en slug). nombres: los
   oferentes conocidos (de los hallazgos y de los eventos), {slug: como se nombran}. '' si no se sabe. */
const slug = s => String(s ?? '').normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '') || 'x';
function oferenteDe(e, nombres) {
  const d = e.despues?.oferente || e.antes?.oferente;
  if (d) return nombres.get(slug(d)) || d;
  const id = String(e.objetivo ?? ''), lic = slug(e.licitacion_id) + '-';
  if (!id.startsWith(lic)) return '';
  const resto = id.slice(lic.length).replace(/^[^-]*-/, '');   // sin la licitación ni el tipo
  let mejor = '', largo = 0;   // el slug más largo que calza («redes-del-sur» antes que «redes»)
  for (const [s, n] of nombres) if ((resto === s || resto.startsWith(s + '-')) && s.length > largo) [mejor, largo] = [n, s.length];
  return mejor;
}
const CON_OFERENTE = ['subir_cotizacion', 'cambiar_version_vigente', 'corregir_normalizacion', 'adjudicar', 'cerrar_contrato'];

/* «26 de diciembre» de la fecha de cierre ('2026-12-26T18:00:00-03:00', en la hora de Chile: se lee tal como viene);
   con la hora si se pide: «26 de diciembre a las 18:00». */
const CIERRE = /^(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2})/;
function plazoCierre(iso, conHora) {
  const m = String(iso ?? '').match(CIERRE);
  return !m ? '' : diaMes(m[1]) + (conHora ? ` a las ${m[2]}` : '');
}
/* Plazo y estado de la recepción (PATCH /licitaciones/{id}): antes → después {estado, fecha_cierre}. */
function cicloTxt(e, di) {
  const a = e.antes || {}, d = e.despues || {};
  const fa = a.fecha_cierre, fd = d.fecha_cierre, movio = fa !== fd;
  const conHora = !!fa && !!fd && String(fa).slice(0, 10) === String(fd).slice(0, 10);   // mismo día: cambió la hora
  if (d.estado === 'cerrada' && a.estado !== 'cerrada') return `${di(VOZ.cerrar)} la recepción de cotizaciones`;
  if (a.estado === 'cerrada' && d.estado !== 'cerrada')
    return `${di(VOZ.reabrir)} la recepción de cotizaciones` + (movio && fd ? `, hasta el ${plazoCierre(fd, conHora)}` : '');
  if (!movio) return `${di(VOZ.guardar)} el plazo para cotizar, sin cambios`;
  if (!fd) return `${di(VOZ.quitar)} la fecha de cierre: la recepción queda abierta sin plazo`;
  if (!fa) return `${di(VOZ.poner)} plazo a la recepción de cotizaciones: hasta el ${plazoCierre(fd, true)}`;
  return `${di(VOZ.mover)} el plazo para cotizar del ${plazoCierre(fa, conHora)} al ${plazoCierre(fd, conHora)}`;
}

/* La moneda y el IVA que dijo la persona (POST …/normalizacion): {moneda: 'CLP'|'UF', iva: 'incluido'|'neto'|'exento'|
   'desconocido', neto_ofertado}. Se dice lo que cambió (o todo, si no cambió nada). */
const IVA = { incluido: 'con IVA', neto: 'sin IVA', exento: 'exenta de IVA' };
function monedaIvaTxt(e, di) {
  const a = e.antes || {}, d = e.despues || {}, todo = a.moneda === d.moneda && a.iva === d.iva;
  const venia = [], dudas = (todo || a.iva !== d.iva) && d.iva === 'desconocido';
  if ((todo || a.moneda !== d.moneda) && d.moneda) venia.push(d.moneda === 'UF' ? 'en UF' : 'en pesos');
  if ((todo || a.iva !== d.iva) && IVA[d.iva]) venia.push(IVA[d.iva]);
  const dice = [venia.length ? `venía ${lista(venia)}` : '', dudas ? 'no dice si trae IVA' : ''].filter(Boolean).join(' y ');
  let t = `${di(VOZ.decir)} que la cotización de ${e.objetivo} ${dice || 'venía como se leyó'}`;
  if (d.neto_ofertado != null && a.neto_ofertado != null && Math.round(d.neto_ofertado) !== Math.round(a.neto_ofertado))
    t += `: quedó en ${millones(d.neto_ofertado)} netos`;
  return t;
}

/* El presupuesto del estudio (PUT …/presupuesto): cargarlo, reemplazarlo o quitarlo (una lista vacía). */
function presupuestoTxt(e, di) {
  const a = e.antes || {}, d = e.despues || {}, n = d.partidas_cargadas || 0;
  if (!n) return `${di(VOZ.quitar)} el presupuesto que se había cargado y se volvió al de antes`;
  const ya = a.origen === 'cargado' || a.origen === 'mixto';
  return `${di(ya ? VOZ.reemplazar : VOZ.cargar)} el presupuesto del estudio: ${num(n)} ${n === 1 ? 'partida' : 'partidas'}` +
    (d.total != null ? `, ${millones(d.total)} en total` : '') + (d.archivo ? `, desde ${d.archivo}` : '');
}

/* Una partida del catálogo de Uni (las que conoce): agregarla, corregirla o quitarla. {nombre, unidad, especialidad}. */
function catalogoTxt(e, di) {
  const a = e.antes || {}, d = e.despues || {}, cod = e.objetivo;
  if (e.accion === 'agregar_partida') return `${di(VOZ.ensenar)} una partida nueva: ${cod}, ${minus(d.nombre) || 'sin nombre'}${d.unidad ? ` (en ${d.unidad})` : ''}`;
  if (e.accion === 'borrar_partida') return `${di(VOZ.quitar)} la partida ${cod}${a.nombre ? ` (${minus(a.nombre)})` : ''} del catálogo`;
  const cambios = [];
  if (d.nombre !== a.nombre) cambios.push(`ahora se llama ${minus(d.nombre)}`);
  if (d.unidad !== a.unidad) cambios.push(`se mide en ${d.unidad}`);
  if (d.especialidad !== a.especialidad) cambios.push(`es de ${minus(d.especialidad)}`);
  return `${di(VOZ.corregir)} la partida ${cod} del catálogo${cambios.length ? `: ${lista(cambios)}` : ''}`;
}

/* La ronda de mejor oferta (rondas.js): abrirla y cerrarla. objetivo: su número. */
const rondaTxt = n => n > 1 ? `la ${ordinal(n)} ronda de mejor oferta` : 'la ronda de mejor oferta';
function abrirRondaTxt(e, di) {
  const d = e.despues || {}, n = Number(e.objetivo) || 1, os = d.oferentes || [];
  const con = os.length > 3 ? ` con ${palabra(os.length)} oferentes` : os.length ? ` con ${lista(os)}` : '';
  return `${di(VOZ.abrir)} ${n > 1 ? rondaTxt(n) : 'una ronda de mejor oferta'}${con}` + (d.fecha_limite ? `, hasta el ${diaMes(String(d.fecha_limite).slice(0, 10))}` : '');
}
function cerrarRondaTxt(e, di) {
  const a = e.antes || {}, d = e.despues || {}, r = d.respondieron, ah = d.ahorro_total_clp;
  const partes = [];
  if (r != null) partes.push(!r ? 'nadie mejoró su oferta' : `${r === 1 ? 'respondió uno' : `respondieron ${palabra(r)}`}${ah > 0 ? ` y bajaron ${millones(ah)} en total` : ''}`);
  if (d.lider && a.lider && d.lider !== a.lider) partes.push(`ahora va primero ${d.lider}, antes ${a.lider}`);
  return `${di(VOZ.cerrar)} ${rondaTxt(Number(e.objetivo) || 1)}${partes.length ? `: ${partes.join('; ')}` : ''}`;
}

/* El nombre de una licitación para el registro: «Sanitarias de Mirador del Puerto». */
const licitacionTxt = (id, ls = []) => { const l = ls?.find(x => x.id === id); return l ? (l.obra ? `${l.nombre} de ${l.obra}` : l.nombre) : ''; };
const RESTAURAR = { reemplazar: ', encima de lo que tenía', sobre_demo: ', encima de la demostración' };

/* El registro en palabras, de lo más reciente a lo más antiguo: [{fecha, texto, autor, quien, reinicio}].
   eventos: los de GET …/auditoria (del más antiguo al más reciente). hallazgos: para nombrarlos como su escena.
   yo: el nombre con que decide quien mira (api.autor()). quien: 'tú', NADIE o el nombre cuando la frase no lo dice. */
export function registroLineas(eventos, { hallazgos = [], yo = '', licitaciones = [] } = {}) {
  const out = [], uni = integrante('uni').nombre, nombres = new Map();
  for (const x of eventos) if (CON_OFERENTE.includes(x.accion) && x.objetivo) nombres.set(slug(x.objetivo), x.objetivo);
  for (const h of hallazgos) if (h.oferente) nombres.set(slug(h.oferente), corto(h));
  for (let i = 0; i < eventos.length; i++) {
    const e = eventos[i], sig = eventos[i + 1], v = vozDe(e.autor, yo);
    const di = voz => v === 1 ? `${e.autor} ${voz[1]}` : voz[v];
    const quienEs = v === 0 ? 'tú' : v === 2 ? NADIE : e.autor;
    let texto, enLaFrase = true;
    switch (e.accion) {
      case 'decidir_hallazgo': {
        const h = hallazgos.find(x => x.id === e.objetivo);
        let aprendio;
        if (h?.tipo === 'codigo_dudoso' && sig?.accion === 'corregir_codigo' && sig.objetivo === h.texto_original && juntos(e, sig)) {
          aprendio = sig.despues?.codigo ?? null;
          i++;
        }
        texto = decision(e, h, di, aprendio, h ? '' : oferenteDe(e, nombres));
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
        texto = d.version > 1 ? `${di(VOZ.sumar)} la ${ordinal(d.version)} versión de la cotización de ${e.objetivo}`
          : `${di(e.antes?.reemplazada ? VOZ.reemplazar : VOZ.sumar)} la cotización de ${e.objetivo}`;
        if (p != null) texto += `: ${uni} leyó ${num(p)} ${p === 1 ? 'partida' : 'partidas'}` + (n ? ` y los Brickies encontraron ${num(n)} ${n === 1 ? 'cosa' : 'cosas'} para revisar` : '');
        if (sig?.accion === 'correr_agente' && juntos(e, sig)) i++;   // la revisión que sigue a la subida ya está dicha
        break;
      }
      case 'correr_agente':
        if (e.autor === CORREO && CORREOS.includes(sig?.accion) && Math.abs(new Date(sig.fecha) - new Date(e.fecha)) <= 2000) continue;   // la revisión que sigue a un correo ya está dicha
        texto = `${di(VOZ.pedir)} otra revisión de toda la licitación`; break;
      case 'ingesta_correo': case 'asignar_correo': {   // «Llegó por correo la cotización de Hidro Norte: Uni leyó…»
        const d = e.despues || {}, p = d.partidas_leidas || 0, n = d.hallazgos_nuevos || 0;
        texto = e.accion === 'asignar_correo' ? `${di(VOZ.asignar)} a esta licitación el correo de ${d.oferente || 'un oferente'}` : `Llegó por correo la cotización de ${d.oferente || 'un oferente'}`;
        texto += d.estado === 'procesado' ? `: ${uni} leyó ${num(p)} ${p === 1 ? 'partida' : 'partidas'}` + (n ? ` y los Brickies encontraron ${num(n)} ${n === 1 ? 'cosa' : 'cosas'} para revisar` : '')
          : `, pero ${uni} no pudo leerla`;
        break;
      }
      /* La consulta al oferente: el hallazgo puede ya no estar (una cifra nueva lo cierra o le cambia el id). */
      case 'enviar_consulta': {
        const h = hallazgos.find(x => x.id === e.objetivo);
        texto = `${di(VOZ.preguntar)} ${h ? `${corto(h)} por ${nombreDe(h)}` : `${oferenteDe(e, nombres) || 'un oferente'} por uno de sus hallazgos`}`;
        break;
      }
      case 'registrar_respuesta': {
        const h = hallazgos.find(x => x.id === e.objetivo), d = e.despues || {};
        texto = `${di(VOZ.anotar)} la respuesta de ${h ? corto(h) : oferenteDe(e, nombres) || 'un oferente'}`;
        if (d.cantidad_corregida != null) texto += `: corrigió la cantidad a ${num(d.cantidad_corregida)}${h?.unidad ? ' ' + unidades(h.unidad, d.cantidad_corregida) : ''}`;
        else if (d.precio_corregido != null) texto += `: corrigió el precio unitario a ${clp(d.precio_corregido)}`;
        break;
      }
      case 'agregar_sinonimo': {
        const antes = e.antes?.codigo;
        texto = `${di(VOZ.ensenar)} que «${e.objetivo}» es ${e.despues?.codigo}` + (antes && antes !== e.despues?.codigo ? ` (antes lo leía como ${antes})` : '');
        break;
      }
      case 'borrar_sinonimo': texto = `${di(VOZ.olvidar)} «${e.objetivo}»`; break;
      case 'cerrar_contrato': {   // «Cerraste el contrato con Sanitaria Cordillera: +15 % y 20 días de atraso»
        const d = e.despues || {}, otra = e.antes?.reemplaza_cierre_previo;
        texto = `${di(otra ? VOZ.corregir : VOZ.cerrar)} ${otra ? 'el cierre del contrato' : 'el contrato'} con ${e.objetivo}`;
        if (d.aumento_obra_pct != null) texto += `: ${pctTxt(d.aumento_obra_pct)} y ${atrasoTxt(d.atraso_dias || 0)}`;
        break;
      }
      /* El plazo y los invitados (invitados.js). */
      case 'cambiar_ciclo_licitacion': texto = cicloTxt(e, di); break;
      case 'invitar_oferente': {   // invitar a varios de una vez deja un evento por cada uno: van en una línea
        const os = [e.objetivo];
        while (eventos[i + 1]?.accion === 'invitar_oferente' && juntos(eventos[i], eventos[i + 1])) os.push(eventos[++i].objetivo);
        texto = `${di(VOZ.invitar)} a cotizar a ${lista(os)}`;
        break;
      }
      case 'declinar_invitacion': {
        const m = String(e.despues?.motivo ?? '').trim();
        texto = `${di(VOZ.anotar)} que ${e.objetivo} no va a cotizar` + (m && m !== 'Sin motivo informado' ? `: «${m.length > 140 ? m.slice(0, 139) + '…' : m}»` : '');
        break;
      }
      case 'quitar_invitado': texto = `${di(VOZ.quitar)} a ${e.objetivo} de los invitados`; break;
      case 'registrar_recordatorio': {
        const n = e.despues?.recordatorios || 1;
        texto = `${di(VOZ.recordar)} un recordatorio para ${e.objetivo}` + (n > 1 ? `, y ya van ${palabra(n)}` : '');
        break;
      }
      /* Versiones de una cotización, ronda de mejor oferta y moneda/IVA (versiones.js y rondas.js). */
      case 'cambiar_version_vigente': {
        const a = e.antes?.version, d = e.despues?.version;
        texto = a != null && d < a ? `${di(VOZ.volver)} a la ${ordinal(d)} versión de la cotización de ${e.objetivo}`
          : `${di(VOZ.vigente)} la ${ordinal(d)} versión de la cotización de ${e.objetivo}`;
        break;
      }
      case 'abrir_ronda': texto = abrirRondaTxt(e, di); break;
      case 'cerrar_ronda': texto = cerrarRondaTxt(e, di); break;
      case 'corregir_normalizacion': texto = monedaIvaTxt(e, di); break;
      case 'cargar_presupuesto': texto = presupuestoTxt(e, di); break;
      /* La licitación misma: crearla, copiarla, recuperarla de una copia guardada o borrarla. */
      case 'crear_licitacion': {
        const d = e.despues || {}, p = d.partidas;
        texto = `${di(VOZ.crear)} esta licitación` + (d.archivo_itemizado ? ` con el itemizado ${d.archivo_itemizado}` : '') +
          (p ? `: ${num(p)} ${p === 1 ? 'partida' : 'partidas'}` : '');
        break;
      }
      case 'copiar_licitacion': {
        const p = e.despues?.partidas, de = licitacionTxt(e.objetivo, licitaciones);
        texto = `${di(VOZ.armar)} esta licitación como copia de ${de || 'otra licitación'}` + (p ? `, con ${num(p)} ${p === 1 ? 'partida' : 'partidas'}` : '');
        break;
      }
      case 'restaurar_respaldo': texto = `${di(VOZ.recuperar)} esta licitación desde una copia guardada${RESTAURAR[e.antes?.modo] || ''}`; break;
      case 'borrar_licitacion': texto = `${di(VOZ.borrar)} la licitación${e.antes?.nombre ? ` ${e.antes.nombre}` : ''}`; break;
      case 'agregar_partida': case 'actualizar_partida': case 'borrar_partida': texto = catalogoTxt(e, di); break;
      default: texto = `Quedó registrado: ${String(e.accion).replace(/_/g, ' ')}`; enLaFrase = false;
    }
    out.push({ fecha: e.fecha, texto, autor: e.autor, quien: enLaFrase && v === 1 ? '' : quienEs, reinicio: e.accion === 'reiniciar' });
  }
  return out.reverse();
}

/* ---------- Billi y Archi: el histórico que carga la empresa ---------- */

/* Región por su código ('07'): con artículo, para decir «en el Maule». */
const REGIONES = { '01': 'Tarapacá', '02': 'Antofagasta', '03': 'Atacama', '04': 'Coquimbo', '05': 'Valparaíso',
  '06': "O'Higgins", '07': 'el Maule', '08': 'el Biobío', '09': 'La Araucanía', '10': 'Los Lagos', '11': 'Aysén',
  '12': 'Magallanes', '13': 'la Región Metropolitana', '14': 'Los Ríos', '15': 'Arica y Parinacota', '16': 'Ñuble' };
const enRegion = r => REGIONES[r] ? `en ${REGIONES[r]}` : r ? `en la región ${r}` : '';
const conPunto = s => (s = String(s ?? '').trim()) && !/[.!?…]$/.test(s) ? s + '.' : s;
const cuantos = (n, uno, varios) => `${num(n)} ${n === 1 ? uno : varios}`;

/* Una fila que no se cargó. El motivo lo escribe la API para personas y puede cambiar: va tal cual. */
export const dudosa = d => `Fila ${num(d.fila)}${d.hoja ? ` de la hoja ${d.hoja}` : ''}: «${d.texto}». ${conPunto(d.motivo)}` +
  (d.codigo_sugerido ? ` Se parece a ${d.codigo_sugerido}.` : '');
/* La API manda hasta unas cuantas filas dudosas; si hubo más, se dice cuántas faltan. */
export const otrasDudosas = (total, mostradas) => total > mostradas
  ? `Y ${cuantos(total - mostradas, 'fila más', 'filas más')} con problemas que no te muestro aquí.` : '';

/* Lo que cuenta Billi (precios) o Archi (proveedores) al terminar. r: la respuesta de POST /historico/{tipo}. */
export function historicoCargado(r, tipo) {
  const l = r.filas_leidas, c = r.filas_cargadas;
  const titular = c === l ? `Leí ${cuantos(l, 'fila', 'filas')} y ${l === 1 ? 'la cargué' : 'las cargué todas'}.`
    : `Leí ${cuantos(l, 'fila', 'filas')} y cargué ${num(c)}.`;
  const partes = [];
  if (r.modo === 'reemplazar') partes.push(tipo === 'precios'
    ? 'Reemplacé lo que tenía: desde ahora comparo solo contra estos precios, sin los de demostración.'
    : 'Reemplacé lo que tenía: desde ahora recuerdo solo a estos proveedores, sin las fichas de demostración.');
  if (tipo === 'precios') {
    const cs = r.codigos_nuevos_cubiertos || [];
    partes.push(cs.length
      ? `Ahora tengo historia suficiente para comparar ${lista(cs.map(x => [minus(x.partida_nombre) || x.codigo, enRegion(x.region)].filter(Boolean).join(' ')))}.`
      : 'Ninguna partida pasó a tener historia suficiente: lo que cargué se suma a las que ya la tenían.');
    if (r.uf_aproximada) partes.push('Los precios en pesos los llevé a UF con la UF de hoy: son aproximados.');
  } else {
    const ps = r.proveedores || [], nombre = p => p.nombre || p.rut;
    const nuevos = ps.filter(p => p.nuevo).map(nombre), ya = ps.filter(p => !p.nuevo).map(nombre);
    if (nuevos.length) partes.push(`${lista(nuevos)} ${nuevos.length === 1 ? 'es nuevo' : 'son nuevos'} para mí.`);
    if (ya.length) partes.push(`A ${lista(ya)} ya ${ya.length === 1 ? 'lo conocía: le sumé' : 'los conocía: les sumé'} lo que me pasaste.`);
  }
  return { titular, detalle: partes.join(' ') };
}

/* Qué cambió en la licitación abierta. k: {nuevos, pend, fuera, dellAntes, dell} o null si no se pudo releer. */
export function cambiosHistorico(k) {
  if (!k) return 'No pude volver a mirar esta licitación con la memoria nueva. Repite la llegada para verla.';
  const partes = [];
  if (k.nuevos) partes.push(k.nuevos === 1 ? 'En esta licitación apareció una cosa nueva para ti.'
    : `En esta licitación aparecieron ${palabra(k.nuevos)} cosas nuevas para ti.`);
  if (k.fuera) partes.push(k.fuera === 1 ? 'Una cosa que te había mostrado ya no aplica.'
    : `${mayus(palabra(k.fuera))} cosas que te había mostrado ya no aplican.`);
  if (!partes.length) partes.push('En esta licitación no cambió nada de lo que encontramos.');
  if (k.dell && k.dellAntes && k.dell !== k.dellAntes)
    partes.push(`Con esto, ${integrante('dell').nombre} ahora recomendaría a ${k.dell} (antes, a ${k.dellAntes}).`);
  return partes.join(' ');
}

const cargadoTxt = (p, v) => lista([p ? cuantos(p, 'precio pagado', 'precios pagados') : '',
  v ? cuantos(v, 'proveedor', 'proveedores') : ''].filter(Boolean));

/* La confirmación de volver a la demo. p, v: cuántos precios y proveedores cargó la empresa. */
export const borrarPregunta = (p, v) => `Borro lo que cargó tu empresa${p || v ? ` (${cargadoTxt(p, v)})` : ''} y los Brickies vuelven a los datos de demostración. Para recuperarlo tendrías que volver a cargar las planillas. ¿Sigo?`;

/* r: la respuesta de DELETE /historico/cargado. */
export function borradoHistorico(r) {
  const p = r?.precios_borrados || 0, v = r?.proveedores_borrados || 0;
  return { titular: 'Volví a los datos de demostración.',
    detalle: p || v ? `Borré ${cargadoTxt(p, v)} que había cargado tu empresa.` : 'No había nada cargado por tu empresa.' };
}

/* Con qué memoria trabaja hoy Billi o Archi. m: GET /historico (null si no llegó: no se dice nada). */
export function memoriaTxt(id, m) {
  if (id === 'billi' && m?.precios) {
    const { modo, demo, cargados } = m.precios;
    if (modo === 'reemplazar') return `Hoy uso solo ${cuantos(cargados, 'precio que cargó', 'precios que cargó')} tu empresa.`;
    if (!cargados) return `Hoy uso ${cuantos(demo, 'precio', 'precios')} de demostración (ficticios).`;
    return `Hoy uso ${cuantos(demo, 'precio', 'precios')} de demostración y ${cuantos(cargados, 'que cargó', 'que cargó')} tu empresa.`;
  }
  if (id === 'archi' && m?.proveedores) {
    const ls = m.proveedores.lista || [], suyos = ls.filter(p => p.origen !== 'demo').length;
    if (m.proveedores.modo === 'reemplazar') return `Hoy recuerdo solo ${cuantos(suyos, 'proveedor que cargó', 'proveedores que cargó')} tu empresa.`;
    if (!suyos) return `Hoy recuerdo ${cuantos(ls.length, 'proveedor', 'proveedores')}, todos de demostración (ficticios).`;
    return `Hoy recuerdo ${cuantos(ls.length, 'proveedor', 'proveedores')}: ${num(suyos)} con lo que cargó tu empresa y ${num(ls.length - suyos)} solo de demostración.`;
  }
  return '';
}

/* De dónde viene la evidencia de Billi (precios pagados de esa partida en la región de la licitación) y de Archi
   (la ficha del proveedor): el hallazgo lo trae en origen_dato (demo | cargado | mixto). Si es mixto, GET /historico (m)
   dice cuántos precios de cada lado; sin él, se dice sin cifras. '' si el hallazgo no lo trae. */
export function origenDe(h, m, region) {
  const o = h.origen_dato;
  if (h.tipo === 'precio_fuera_de_rango') {
    if (o === 'demo') return 'Estos precios pagados son de demostración (ficticios), no de tu empresa.';
    if (o === 'cargado') return 'Estos precios pagados los cargó tu empresa.';
    if (o !== 'mixto') return '';
    const f = (m?.precios?.por_codigo_region || []).find(x => x.codigo === h.codigo && x.region === region);
    return f?.cargados && f.demo
      ? `De los ${num(f.total)} precios pagados de esta partida ${enRegion(region)}, ${num(f.cargados)} los cargó tu empresa y ${num(f.demo)} son de demostración.`
      : 'Estos precios pagados juntan los que cargó tu empresa con otros de demostración.';
  }
  if (h.tipo === 'ficha_proveedor') {
    return o === 'demo' ? 'Esta ficha es de demostración (ficticia), no de tu empresa.'
      : o === 'cargado' ? 'Esta ficha la cargó tu empresa.'
      : o === 'mixto' ? 'Esta ficha junta datos de demostración con lo que cargó tu empresa.' : '';
  }
  return '';
}

/* ---------- versiones de una cotización, ronda de mejor oferta y moneda/IVA (versiones.js y rondas.js) ---------- */

/* «$4,2 millones» desde el millón; bajo eso, el monto exacto. Sin signo: quien lo usa dice si sube o baja. */
export function millones(v) {
  const a = Math.abs(v), m = Math.round(a / 1e5) / 10;
  return a < 1e6 ? clp(a) : `$${num(m, 1)} ${m === 1 ? 'millón' : 'millones'}`;
}
export { diaMes };   // la de arriba («22 de diciembre» de 'aaaa-mm-dd'): la usan la ronda y rondas.js

/* Las unidades del diff vienen como las de las líneas ('m', 'un', 'm3'): a las del itemizado. */
const unidadDe = u => { const k = String(u ?? '').toUpperCase(); return k === 'M' ? 'ML' : k === 'U' ? 'UN' : k; };
const posicionTxt = p => p ? `${num(p)}.º` : '';

/* Una cotización que llega por segunda (o tercera) vez: lo que dice Uni al sumarla. enRonda: cuenta para la ronda abierta. */
export const versionSubida = (r, corto, enRonda = false) => r?.version > 1
  ? `Esta es la ${ordinal(r.version)} versión de ${corto}. Guardé la ${ordinal(r.version_anterior ?? r.version - 1)} por si quieres volver a ella.${enRonda ? ' Cuenta para la ronda de mejor oferta.' : ''}`
  : '';

/* Qué cambió en una partida del diff: cantidad, precio o los dos. */
const cambioCantidad = f => f.cambio !== 'modificada' || (f.cantidad_de != null && f.cantidad_a != null && Math.abs(f.cantidad_a - f.cantidad_de) > 1e-6);
const cambioPrecio = f => f.cambio === 'modificada' && (f.pu_de == null || f.pu_a == null ? f.total_de !== f.total_a : Math.abs(f.pu_a - f.pu_de) > 0.5);
/* Quién cuenta el diff: Compi si solo cambian cantidades (o partidas que entran o salen); si cambia algún precio, Billi. */
export const quienDiff = d => (d.partidas || []).some(cambioPrecio) ? 'billi' : (d.partidas || []).some(cambioCantidad) ? 'compi' : 'billi';

function partidaTxt(f) {
  const u = unidadDe(f.unidad), dif = f.diferencia_total_clp, plata = dif ? `: ${millones(dif)} ${dif < 0 ? 'menos' : 'más'}` : '';
  if (f.cambio === 'agregada') return `La agregó${f.cantidad_a != null ? `: ${num(f.cantidad_a)} ${unidades(u, f.cantidad_a)}` : ''}${f.pu_a != null ? ` a ${clp(f.pu_a)} ${porUnidad(u)}` : ''}${f.total_a ? `, ${millones(f.total_a)}` : ''}.`;
  if (f.cambio === 'quitada') return `La quitó${f.total_de ? `: eran ${millones(f.total_de)}` : ''}.`;
  const q = cambioCantidad(f), p = cambioPrecio(f) && f.pu_de != null && f.pu_a != null;
  const cant = q ? `ahora cotiza ${num(f.cantidad_a)} ${unidades(u, f.cantidad_a)} en vez de ${num(f.cantidad_de)}` : '';
  const precio = p ? `${f.pu_a < f.pu_de ? 'bajó' : 'subió'} el precio de ${clp(f.pu_de)} a ${clp(f.pu_a)} ${porUnidad(u)}` : '';
  if (!cant && !precio) return `El total ${f.total_a < f.total_de ? 'bajó' : 'subió'} de ${clp(f.total_de)} a ${clp(f.total_a)}.`;
  return mayus(lista([cant, precio].filter(Boolean))) + plata + '.';
}

/* Cómo se nombra cada tipo de hallazgo en una lista corta. */
const HALLAZGO = { codigo_dudoso: 'una partida que no reconocí', cantidad_baja: 'menos cantidad que los demás',
  cantidad_alta: 'más cantidad que los demás', omision: 'una partida que no cotizó', global_sin_desglose: 'un global sin desglose',
  precio_fuera_de_rango: 'un precio fuera de lo que has pagado', ficha_proveedor: 'su historial', iva_o_moneda: 'la moneda o el IVA',
  exclusion: 'una exclusión en sus condiciones', validez_corta: 'una validez corta', plazo_mayor: 'un plazo más largo', anticipo_alto: 'un anticipo alto' };
const hallazgoTxt = x => `${mayus(HALLAZGO[x.tipo] || String(x.tipo).replace(/_/g, ' '))}${x.partida ? `: ${minus(x.partida)}` : x.texto_original ? `: «${x.texto_original}»` : ''}.`;

export const MAX_PARTIDAS_DIFF = 6;
/* El diff en palabras. d: GET …/versiones/diff; corto: cómo se nombra al oferente. partidas: las que cambiaron, las de más
   plata primero (hasta MAX_PARTIDAS_DIFF), con {nombre, texto}; mas: cuántas quedaron fuera. */
export function diffTxt(d, corto) {
  const t = d.total || {}, r = d.resumen || {}, dif = t.diferencia_clp;
  const titular = dif == null ? `${corto} mandó otra versión.` : !Math.round(dif) ? `${corto} mandó otra versión con el mismo total.`
    : `${corto} ${dif < 0 ? 'bajó' : 'subió'} su oferta en ${millones(dif)}.`;
  const n = (r.agregadas || 0) + (r.quitadas || 0) + (r.modificadas || 0), total = n + (r.sin_cambio || 0);
  const queda = t.a != null && dif ? ` Queda en ${clp(t.a)}${t.diferencia_pct ? `, un ${num(Math.abs(t.diferencia_pct), 1)} % ${dif < 0 ? 'menos' : 'más'}` : ''}.` : '';
  const detalle = `Comparé la ${ordinal(d.a.numero)} versión con la ${ordinal(d.de.numero)}, partida por partida: ${!n ? 'no cambió ninguna' : n === 1 ? `cambió una de ${palabra(total)}` : `cambiaron ${palabra(n)} de ${palabra(total)}`}.${queda}`;
  const orden = [...(d.partidas || [])].sort((x, y) => Math.abs(y.diferencia_total_clp ?? y.total_a ?? y.total_de ?? 0) - Math.abs(x.diferencia_total_clp ?? x.total_a ?? x.total_de ?? 0));
  const partidas = orden.slice(0, MAX_PARTIDAS_DIFF).map(f => ({ nombre: f.partida || f.descripcion || f.codigo || 'Sin nombre', texto: partidaTxt(f) }));
  const h = d.hallazgos || {}, res = h.resueltos || [], apa = h.aparecidos || [];
  return {
    titular, detalle, partidas, mas: Math.max(0, orden.length - partidas.length),
    resueltos: res.length ? { titulo: res.length === 1 ? 'Se resolvió una cosa que te había mostrado:' : `Se resolvieron ${palabra(res.length)} cosas que te había mostrado:`, lista: res.map(hallazgoTxt) } : null,
    aparecidos: apa.length ? { titulo: apa.length === 1 ? 'Apareció una cosa nueva:' : `Aparecieron ${palabra(apa.length)} cosas nuevas:`, lista: apa.map(hallazgoTxt) } : null,
    igual: res.length || apa.length ? '' : h.aviso ? conPunto(h.aviso) : h.se_mantienen ? `Lo que te había mostrado de ${corto} sigue igual.` : `De ${corto} no hay nada que revisar, ni antes ni ahora.`
  };
}
export const masPartidas = n => !n ? '' : n === 1 ? 'Y una partida más, con cambios más chicos.' : `Y ${palabra(n)} partidas más, con cambios más chicos.`;

/* Volver a otra versión: la pregunta (en dos pasos) y lo que se dice al terminar. */
export const volverPregunta = (corto, a, desde) => `¿Vuelvo a la ${ordinal(a)} versión de ${corto}? La ${ordinal(desde)} queda guardada y los Brickies revisan todo con la ${ordinal(a)}.`;
export const volverHecho = (corto, a, desde, neto) => ({
  titular: `Listo: ${corto} vuelve a su ${ordinal(a)} versión.`,
  detalle: `La ${ordinal(desde)} queda guardada. Los Brickies ya revisaron la licitación con la ${ordinal(a)}${neto != null ? `: su oferta vuelve a ${clp(neto)}` : ''}.`
});

/* Dell, antes de adjudicar: la invitación a pedir una mejor oferta (n: cuántos invitaría). */
export const rondaInvitacion = n => `Antes de adjudicar, puedo pedirles a ${n === 1 ? 'quien va primero' : `los ${palabra(n)} primeros`} que mejoren su oferta.`;
/* Una ronda abierta: hasta cuándo y quiénes faltan. nombres: oferente → corto. hoy: 'aaaa-mm-dd'. */
export function rondaAbierta(r, nombres, hoy) {
  const resp = new Set((r.respuestas || []).map(x => x.oferente)), faltan = r.oferentes.filter(o => !resp.has(o)), ya = r.oferentes.filter(o => resp.has(o));
  const c = os => lista(os.map(o => nombres[o] || o));
  const cuando = `${String(r.fecha_limite).slice(0, 10) < hoy ? 'La ronda venció el' : 'Hay una ronda abierta hasta el'} ${diaMes(r.fecha_limite)}`;
  const estado = !ya.length ? `esperando a ${faltan.length === 1 ? c(faltan) : palabra(faltan.length)}`
    : !faltan.length ? (ya.length === 1 ? `ya respondió ${c(ya)}` : 'ya respondieron todos')
    : `${ya.length === 1 ? 'respondió' : 'respondieron'} ${c(ya)}; ${faltan.length === 1 ? 'falta' : 'faltan'} ${c(faltan)}`;
  return `${cuando}: ${estado}.`;
}
/* Lo que cuenta Dell al cerrar la ronda. res: el `resultado` de POST …/rondas/{n}/cerrar. */
export function rondaCerrada(res, nombres) {
  const c = o => nombres[o] || o, a = res.ahorro_total_clp || 0;
  const total = !res.respondieron ? 'Nadie mandó una oferta nueva.' : !Math.round(a) ? 'La ronda no cambió el total.'
    : `La ronda ${a > 0 ? 'bajó' : 'subió'} el total en ${millones(a)}.`;
  const lider = !res.lider_despues ? '' : res.lider_despues === res.lider_antes ? ` ${c(res.lider_despues)} sigue primero.`
    : ` Ahora va primero ${c(res.lider_despues)}; antes iba ${c(res.lider_antes)}.`;
  const filas = (res.oferentes || []).map(f => {
    const pos = f.posicion_antes === f.posicion_despues ? `Sigue ${posicionTxt(f.posicion_despues)}`
      : `Pasó del ${posicionTxt(f.posicion_antes)} al ${posicionTxt(f.posicion_despues)} lugar`;
    const ah = f.ahorro_clp, cuanto = ah ? `${ah > 0 ? 'bajó' : 'subió'} ${millones(ah)}` : 'dejó el mismo total';
    return { nombre: f.oferente, texto: f.respondio ? `Mandó su ${ordinal(f.version_despues)} versión y ${cuanto}. ${pos}.` : `No mandó una oferta nueva. ${pos}.` };
  });
  const mejor = res.ahorro_mejor_oferta_clp > 0 ? `La oferta más baja pasó de ${clp(res.mejor_oferta_antes_clp)} a ${clp(res.mejor_oferta_despues_clp)}.` : '';
  return { titular: total + lider, detalle: `${res.respondieron === res.invitados ? (res.invitados === 1 ? 'Respondió el invitado.' : 'Respondieron todos los invitados.')
    : !res.respondieron ? (res.invitados === 1 ? 'El invitado no respondió.' : `Ninguno de los ${palabra(res.invitados)} invitados respondió.`) : `${res.respondieron === 1 ? 'Respondió uno' : `Respondieron ${palabra(res.respondieron)}`} de ${palabra(res.invitados)}.`}${mejor ? ` ${mejor}` : ''}`, filas };
}

/* Moneda e IVA: cómo se nombra cada valor y lo que se dice al corregirlos. */
export const MONEDAS = [['CLP', 'En pesos'], ['UF', 'En UF']];
export const IVAS = [['neto', 'Sin IVA (neto)'], ['incluido', 'Con IVA incluido'], ['exento', 'Exenta de IVA'], ['desconocido', 'No lo dice']];
const MONEDA_TXT = { CLP: 'en pesos', UF: 'en UF' };
const IVA_TXT = { neto: 'sin IVA', incluido: 'con el IVA incluido', exento: 'exenta de IVA', desconocido: 'sin que diga si trae IVA' };
export const leidaTxt = (moneda, iva) => [MONEDA_TXT[moneda], IVA_TXT[iva]].filter(Boolean).join(' y ');
export function normalizadaTxt(cot, netoAntes) {
  const neto = cot?.neto_ofertado;
  const plata = neto == null ? '' : ` Su oferta neta queda en ${clp(neto)}${netoAntes != null && Math.round(netoAntes) !== Math.round(neto) ? `; antes, ${clp(netoAntes)}` : ''}.`;
  return `Listo: ahora la leo ${leidaTxt(cot?.moneda_original, cot?.iva_original)}.${plata} Recalculé los hallazgos y el ranking.`;
}
/* Cuando la corrección hace desaparecer el hallazgo (en pesos y sin IVA que sacar): lo que quedó, en vez de lo que se había leído. */
export function normalizadaCierre(corto, cot, netoAntes) {
  const neto = cot?.neto_ofertado;
  const plata = neto == null ? '' : `Su oferta neta queda en ${clp(neto)}${netoAntes != null && Math.round(netoAntes) !== Math.round(neto) ? `; antes, ${clp(netoAntes)}` : ''}. `;
  return {
    titular: `Ahora leo la cotización de ${corto} ${leidaTxt(cot?.moneda_original, cot?.iva_original)}: queda tal como viene`,
    detalle: `${plata}Recalculé los hallazgos y el ranking, y quedó anotado a tu nombre.`,
    listo: 'Con esto ya no hay nada que revisar en su moneda ni en su IVA.'
  };
}
