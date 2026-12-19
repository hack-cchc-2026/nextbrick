/* Arma lo que dice cada integrante a partir de los campos del hallazgo.
   Todo lo que sale de aquí es texto plano: quien lo inserte en HTML lo escapa con esc(). */

import { integrante } from './personajes.js';

export const esc = v => String(v ?? '').replace(/[&<>"']/g, c =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

export const num = v => Number(v).toLocaleString('es-CL');
export const clp = v => '$' + num(Math.round(v));

/* Nombre corto con el que la cuadrilla habla de cada oferente. */
const CORTO = {
  'Sanitaria Cordillera': 'Cordillera', 'Redes del Pacífico': 'Redes', 'Aqua Montaje': 'Aqua'
};
export const corto = oferente => CORTO[oferente] || oferente;

/* Cómo se nombra cada partida del diccionario NextBrick.
   nombre: la descripción completa; breve: cómo se dice al pasar; art: artículo de «breve». */
const PARTIDAS = {
  'NB-APF-PPR-032': { nombre: 'cañería PPR de 32 mm en agua fría', breve: 'PPR 32', art: 'el' },
  'NB-ALC-PVC-110': { nombre: 'cañería de PVC 110 en alcantarillado', breve: 'PVC 110', art: 'el' },
  'NB-MED-CU-032': { nombre: 'cañería de cobre en medidores', breve: 'cobre en medidores', art: 'el' },
  'NB-ART-INS-000': { nombre: 'artefactos sanitarios instalados', breve: 'artefactos', art: 'los' },
  'NB-RSE-ACE-100': { nombre: 'red de acero D=100', breve: 'acero D=100', art: 'el' }
};
const partida = codigo => PARTIDAS[codigo] || { nombre: `la partida ${codigo}`, breve: codigo, art: null };
const conArticulo = p => p.art ? `${p.art} ${p.breve}` : p.breve;

const UNIDADES = {
  ML: ['metro', 'metros', 'el metro'], M2: ['metro cuadrado', 'metros cuadrados', 'el metro cuadrado'],
  M3: ['metro cúbico', 'metros cúbicos', 'el metro cúbico'], UN: ['unidad', 'unidades', 'la unidad'],
  KG: ['kilo', 'kilos', 'el kilo'], GL: ['global', 'globales', 'el global']
};
const unidades = (u, n) => (UNIDADES[u] ? UNIDADES[u][n === 1 ? 0 : 1] : u);
const unaUnidad = u => (UNIDADES[u] ? UNIDADES[u][0] : u);
const porUnidad = u => (UNIDADES[u] ? UNIDADES[u][2] : `por ${u}`);

const PALABRAS = ['cero', 'uno', 'dos', 'tres', 'cuatro', 'cinco', 'seis', 'siete', 'ocho', 'nueve', 'diez'];
const palabra = n => PALABRAS[n] ?? String(n);
const ORDINALES = ['', 'primera', 'segunda', 'tercera', 'cuarta', 'quinta', 'sexta', 'séptima', 'octava', 'novena', 'décima'];
export const ordinal = n => ORDINALES[n] ?? `${n}.ª`;

const lista = xs => xs.length < 2 ? xs.join('') : `${xs.slice(0, -1).join(', ')} y ${xs.at(-1)}`;
const mayus = s => s.charAt(0).toUpperCase() + s.slice(1);

/* «unos 2.400»: redondea a la centena sobre mil, a la decena sobre cien. */
const aprox = v => num(v >= 1000 ? Math.round(v / 100) * 100 : v >= 100 ? Math.round(v / 10) * 10 : Math.round(v));

const esCantidad = h => h && h.tipo.startsWith('cantidad');
const sube = h => (h.delta_pct ?? h.valor - h.referencia) > 0;

/* Cada tipo: cómo se titula, se explica y qué botones lleva. */
const TIPOS = {
  codigo_dudoso(h) {
    const calza = Math.abs(h.delta_pct ?? 0) <= 15;
    return {
      titular: `«${h.texto_original}» la tomé como ${partida(h.codigo).nombre}`,
      detalle: `Las demás líneas calzaron solas. Esta no la había visto escrita así; la cantidad (${num(h.valor)} ${h.unidad}) ${calza ? 'calza' : 'no calza'} con esa partida en los demás.`,
      ok: 'Sí, es esa', no: 'Es otra',
      rok: 'Anotado en el diccionario. No lo vuelvo a preguntar.',
      rno: 'La saco de la comparación y te pido el código correcto.'
    };
  },

  cantidad(h, { anterior }) {
    const p = partida(h.codigo), n = h.valor, otros = (h.comparacion?.length || 1) - 1;
    const tambien = esCantidad(anterior) && anterior.oferente === h.oferente && sube(anterior) === sube(h);
    const dif = h.diferencia_clp != null ? clp(h.diferencia_clp) : null;
    if (sube(h)) {
      return {
        titular: tambien
          ? `También cobra más ${p.breve}: ${num(n)} ${unidades(h.unidad, n)} contra unos ${aprox(h.referencia)}`
          : `${corto(h.oferente)} cobra ${num(n)} ${unidades(h.unidad, n)} de ${p.breve}. Los demás ven unos ${aprox(h.referencia)}`,
        detalle: dif ? `Son ${dif} por una cantidad que nadie más ve.`
          : `Es ${Math.round(Math.abs(h.delta_pct))} % más de lo que ven los otros ${palabra(otros)}.`
      };
    }
    return {
      titular: tambien
        ? `También midió menos ${p.breve}: ${num(n)} ${unidades(h.unidad, n)} contra unos ${aprox(h.referencia)}`
        : `${corto(h.oferente)} midió ${num(n)} ${unidades(h.unidad, n)} de ${p.breve}. Los demás, unos ${aprox(h.referencia)}`,
      detalle: !dif ? `Es ${Math.round(Math.abs(h.delta_pct))} % menos de lo que ven los otros ${palabra(otros)}.`
        : tambien ? `Faltan ${dif} a su propio precio unitario.`
        : `A su propio precio unitario le faltan ${dif} para cubrir la cantidad que ven los otros ${palabra(otros)}.`
    };
  },

  global_sin_desglose(h) {
    const p = partida(h.codigo);
    const pron = p.art === 'los' ? 'los' : p.art === 'las' ? 'las' : p.art === 'la' ? 'la' : 'lo';
    return {
      titular: `${corto(h.oferente)} cotizó ${conArticulo(p)} en un global, sin desglose`,
      detalle: `El itemizado ${pron} pide por ${unaUnidad(h.unidad)}. Así no se puede comparar ni controlar después en los estados de pago.`
    };
  },

  omision(h) {
    const p = partida(h.codigo);
    return {
      titular: `${corto(h.oferente)} no cotizó ${conArticulo(p)}`,
      detalle: `Los demás cotizan unos ${aprox(h.referencia)} ${unidades(h.unidad, h.referencia)}. Si queda fuera, se paga después como aumento de obra.`
    };
  },

  precio_fuera_de_rango(h) {
    const p = partida(h.codigo);
    const of = h.pu_ofertado ?? h.valor, med = h.pu_historico_mediana ?? h.referencia, r = of / med;
    const pct = Math.round(Math.abs(r - 1) * 100);
    const cuanto = r >= 3 ? 'a más del triple de' : r >= 2 ? 'a más del doble de'
      : r > 1 ? `un ${pct} % más caro que` : `un ${pct} % más barato que`;
    const n = h.contratos_referencia?.length || 0;
    return {
      titular: `${corto(h.oferente)} cobra ${conArticulo(p)} ${cuanto} lo que has pagado`,
      detalle: n === 1
        ? `En 1 contrato anterior pagaste ${clp(med)} ${porUnidad(h.unidad)}, en UF de hoy.`
        : `En ${n} contratos anteriores la mediana fue ${clp(med)} ${porUnidad(h.unidad)}, en UF de hoy.`
    };
  },

  ficha_proveedor(h, { todos }) {
    const cs = h.contratos || [], n = cs.length;
    const aum = cs.filter(c => c.aumento_pct > 0), atr = cs.filter(c => c.atraso_dias > 0);
    const C = corto(h.oferente);
    const titular = aum.length === 1 ? `${C} ya cobró un aumento de obra en 1 de sus ${n} contratos contigo`
      : aum.length ? `${C} ya cobró aumentos de obra en ${aum.length} de sus ${n} contratos contigo`
      : atr.length ? `${C} se atrasó en ${atr.length} de sus ${n} contratos contigo`
      : `${C} cumplió sin aumentos ni atrasos en sus ${n} contratos contigo`;
    const bajas = todos.filter(x => esCantidad(x) && x.oferente === h.oferente && !sube(x) && x.estado !== 'descartada')
      .map(x => partida(x.codigo).breve);
    const pcts = lista(aum.map(c => `${num(c.aumento_pct)} %`));
    let detalle = aum.length === 1 ? `El aumento fue de ${pcts}` : aum.length ? `Los ${palabra(aum.length)} aumentos fueron de ${pcts}` : '';
    if (bajas.length) detalle += `${detalle ? ', y ahora' : 'Ahora'} vuelve a cubicar bajo la mediana: ${lista([...new Set(bajas)])}`;
    else if (!detalle) detalle = atr.length ? `Sumó ${num(atr.reduce((a, c) => a + c.atraso_dias, 0))} días de atraso en total` : 'Nada en su historial cambia la lectura de esta oferta';
    return {
      codigo: `${n} ${n === 1 ? 'contrato anterior' : 'contratos anteriores'}`,
      titular, detalle: detalle + '.',
      ok: 'Tenerlo en cuenta', no: 'No aplica aquí',
      rok: 'Lo considero en el puntaje de cumplimiento.',
      rno: 'Lo dejo fuera de esta recomendación.'
    };
  }
};

function fuenteTxt(h) {
  const f = h.fuente || {};
  if (h.tipo === 'ficha_proveedor') return 'cierres de contrato registrados al terminar cada obra';
  let s = f.archivo || 'archivo sin nombre';
  if (f.hoja) s += `, hoja ${f.hoja}`;
  if (f.fila != null) s += `, ${/\.csv$/i.test(f.archivo || '') ? 'línea' : 'fila'} ${f.fila}`;
  if (esCantidad(h) || h.tipo === 'omision') {
    const otros = (h.comparacion?.length || 1) - 1;
    if (otros > 0) s += ` · comparado con las otras ${otros} cotizaciones`;
  }
  if (h.tipo === 'global_sin_desglose') s += ' · itemizado del estudio';
  if (h.tipo === 'precio_fuera_de_rango' && h.contratos_referencia?.length) s += ` · contratos ${lista(h.contratos_referencia)}`;
  return s;
}

/* Todo lo que se muestra de un hallazgo. todos: la lista completa, en orden (da contexto: «También…»). */
export function frasesDe(h, todos = []) {
  const i = todos.findIndex(x => x.id === h.id);
  const ctx = { todos, anterior: i > 0 ? todos[i - 1] : null };
  const arma = TIPOS[h.tipo] || (esCantidad(h) ? TIPOS.cantidad : null);
  const f = arma ? arma(h, ctx) : {
    titular: `${corto(h.oferente)}: ${h.tipo.replace(/_/g, ' ')} en ${h.codigo ?? 'una partida'}`,
    detalle: `Valor ${num(h.valor)} contra ${num(h.referencia)} de referencia.`
  };
  return {
    codigo: f.codigo ?? h.codigo ?? '',
    oferente: h.oferente,
    titular: f.titular + '.',
    detalle: f.detalle,
    fuente: fuenteTxt(h),
    ok: f.ok || 'Confirmar', no: f.no || 'Descartar',
    rok: f.rok || 'Confirmada. Va marcada en el cuadro.',
    rno: f.rno || 'Descartada. Ajusto el umbral de esa partida.'
  };
}

/* ---------- Dell: la recomendación ---------- */

export const PRESETS = ['precio', 'equilibrado', 'cumplimiento'];
export const presetTxt = p => mayus(p);
export const pesosTxt = pesos => Object.entries(pesos).map(([k, v]) => `${k.replace(/_/g, ' ')} ${v} %`).join(' · ');

export function recomendacion(ranking) {
  const primero = ranking.oferentes.find(o => o.posicion === 1) || ranking.oferentes[0];
  return primero ? `Con tu criterio, adjudicaría a ${primero.oferente}.` : 'No tengo oferentes para recomendar.';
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
    const n = ficha.contratos.length;
    s += ajuste
      ? `, y ${archi} recuerda que ya cobró esa diferencia como aumento de obra en ${aum} de ${n} contratos`
      : `. ${archi} recuerda que ya cobró aumentos de obra en ${aum} de ${n} contratos`;
  }
  return s + '.';
}
