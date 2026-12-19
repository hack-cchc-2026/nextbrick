/* Arma lo que dice cada integrante a partir de los campos del hallazgo.
   Nombres (partida_nombre, oferente_corto) y números vienen de la API: aquí solo se redacta.
   Todo lo que sale de aquí es texto plano: quien lo inserte en HTML lo escapa con esc(). */

import { integrante } from './personajes.js';

export const esc = v => String(v ?? '').replace(/[&<>"']/g, c =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

export const num = (v, decimales = 3) => Number(v).toLocaleString('es-CL', { maximumFractionDigits: decimales });
export const clp = v => '$' + num(Math.round(v));

/* Un texto escrito todo en mayúsculas (como llegan los datos públicos de Mercado Público). */
const gritado = s => !!s && s === s.toUpperCase() && /[A-ZÁÉÍÓÚÑ]{3}/.test(s);

/* La razón social en mayúsculas, como la diría una persona: «COMERCIALIZADORA NUEVO DÍA SPA» → «Comercializadora Nuevo
   Día». Sin el tipo de sociedad y con mayúscula inicial; las letras, tal cual (no agrega tildes). Un nombre que ya viene
   escrito con mayúsculas y minúsculas no se toca. */
const SOCIEDAD = /[\s,]+(LIMITADA|LTDA\.?|SPA|S\.\s?P\.\s?A\.?|S\.\s?A\.?|EIRL|E\.I\.R\.L\.?)$/;
const MENORES = new Set(['de', 'del', 'la', 'las', 'los', 'el', 'y', 'e', 'en']);
export function nombreCorto(nombre) {
  const s = String(nombre ?? '').trim();
  if (!gritado(s)) return s;
  let x = s;
  while (SOCIEDAD.test(x) && x.replace(SOCIEDAD, '').trim()) x = x.replace(SOCIEDAD, '').trim();
  return x.toLowerCase().split(/\s+/).map((w, i) => i && MENORES.has(w) ? w : w.charAt(0).toUpperCase() + w.slice(1)).join(' ');
}

/* Cómo la cuadrilla nombra a un oferente: el nombre corto que da la API; si la API no lo acorta (trae la razón social
   entera, en mayúsculas), la razón social como la diría una persona. */
export const corto = h => {
  const c = h?.oferente_corto, o = h?.oferente;
  return c && c !== o ? c : nombreCorto(o || c || '');
};

/* Una partida escrita toda en mayúsculas, en minúsculas para leerla dentro de una frase. Quedan en mayúsculas las siglas
   pegadas a un número («KN 95», «CA 24») y las palabras con guion («PMU-E»): «ARRIENDO ESMERIL ANGULAR DE 7"» →
   «arriendo esmeril angular de 7"». */
const CONECTORES = new Set(['de', 'del', 'la', 'las', 'los', 'el', 'y', 'o', 'en', 'con', 'para', 'por', 'a', 'al', 'x']);
const MEDIDAS = new Set(['mm', 'cm', 'kg', 'mt', 'lt', 'gr', 'ml', 'un', 'kw']);
export function suave(s) {
  s = String(s ?? '').replace(/\s+/g, ' ').trim();
  if (!gritado(s)) return s;
  const ws = s.split(/(\s+)/);
  return ws.map((w, i) => {
    if (!w.trim()) return w;
    const sig = ws.slice(i + 1).find(x => x.trim()) || '';
    const letras = w.replace(/[^\p{L}]/gu, '');
    const sigla = letras.length === 2 && !CONECTORES.has(letras.toLowerCase()) && !MEDIDAS.has(letras.toLowerCase()) && /^\d/.test(sig);
    return sigla || /\p{L}-\p{L}/u.test(w) ? w : w.toLowerCase();
  }).join('');
}
/* Un nombre de partida muy largo se corta en su primera pausa («ARRIENDO DE GENERADOR …: VOLTAJE …» → hasta los dos
   puntos), si lo que queda todavía la nombra. */
function breve(s) {
  if (!s || s.length <= 48) return s;
  const m = s.match(/^(.{14,}?)\s*[:;,]\s/);
  return m ? m[1] : s;
}

/* Nombre de la partida dentro de una frase: «Cañería PVC 110 mm» → «cañería PVC 110 mm» (respeta siglas). */
const minus = s => (s && !/^.[A-ZÁÉÍÓÚÑ]/.test(s) ? s.charAt(0).toLowerCase() + s.slice(1) : s || '');
const nombreDe = h => minus(breve(suave(h.partida_nombre))) || (h.codigo ? `la partida ${h.codigo}` : 'esa partida');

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
/* Un itemizado sin columna de unidad (formularios de materiales) trae unidad null: se cuenta en unidades, nunca «null». */
const formas = u => UNIDADES[u] || (u ? null : UNIDADES.UN);
const unidades = (u, n) => (formas(u) ? formas(u)[n === 1 ? 0 : 1] : u);
const unaUnidad = u => (formas(u) ? formas(u)[0] : u);
export const porUnidad = u => (formas(u) ? formas(u)[2] : `por ${u}`);
const unos = u => (formas(u)?.[2].startsWith('la ') ? 'unas' : 'unos');   // «unas 2 unidades», «unos 120 metros»
/* «38 unidades» / «$3.800 la unidad». */
const cifra = (n, u, f = num) => `${f(n)} ${unidades(u, n)}`;
const conPor = (txt, u) => `${txt} ${porUnidad(u)}`;

const PALABRAS = ['cero', 'uno', 'dos', 'tres', 'cuatro', 'cinco', 'seis', 'siete', 'ocho', 'nueve', 'diez'];
export const palabra = n => PALABRAS[n] ?? String(n);

export const lista = xs => xs.length < 2 ? xs.join('') : `${xs.slice(0, -1).join(', ')} y ${xs.at(-1)}`;
export const mayus = s => s.charAt(0).toUpperCase() + s.slice(1);

/* «unos 2.400»: redondea a la centena sobre mil, a la decena sobre cien. */
const aprox = v => num(v >= 1000 ? Math.round(v / 100) * 100 : v >= 100 ? Math.round(v / 10) * 10 : Math.round(v));

const esCantidad = h => h && (h.tipo === 'cantidad_baja' || h.tipo === 'cantidad_alta');
const sube = h => h.tipo === 'cantidad_alta' || (h.tipo !== 'cantidad_baja' && (h.delta_pct ?? h.valor - h.referencia) > 0);
/* «en 2 de sus 3 contratos contigo» / «en sus 2 contratos contigo» / «en su único contrato contigo» */
const deSus = (k, n) => n === 1 ? 'en su único contrato contigo' : k === n ? `en sus ${n} contratos contigo` : `en ${k} de sus ${n} contratos contigo`;

/* Precio ofertado contra una mediana: «a más del doble de», «a menos de un tercio de», «un 12 % más barato que». */
function cuanto(of, med) {
  const r = of / med, pct = Math.round(Math.abs(r - 1) * 100);
  return r >= 3 ? 'a más del triple de' : r >= 2 ? 'a más del doble de'
    : r <= 1 / 3 ? 'a menos de un tercio de' : r <= 0.5 ? 'a menos de la mitad de'
    : r > 1 ? `un ${pct} % más caro que` : `un ${pct} % más barato que`;
}
/* Billi compara contra lo pagado en contratos anteriores o, si no hay precios pagados (una licitación nueva, como la de
   datos públicos), contra la mediana de los otros oferentes de la misma licitación. */
const entreOferentes = h => h.pu_historico_mediana == null && (h.pu_mediana_oferentes != null
  || (h.fuentes || []).some(f => /otros \d+ oferentes/i.test(f.texto || '')));
const otrosOferentes = h => +((h.fuentes || []).map(f => String(f.texto || '').match(/otros (\d+) oferentes/i)).find(Boolean)?.[1] || 0);
const medianaDe = h => h.pu_historico_mediana ?? h.pu_mediana_oferentes ?? h.referencia;
/* Contra qué compara, al final de la frase: «… lo que has pagado» / «… lo que cobran los demás». */
const contraQue = h => entreOferentes(h) ? 'lo que cobran los demás' : 'lo que has pagado';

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

/* Las adjudicaciones públicas de un proveedor (Archi): {total, readj, motivo, resumen}. h.resumen_readjudicaciones lo
   escribe la API («3 de sus 13 adjudicaciones se readjudicaron a otro proveedor (el motivo no está en el dato público)»):
   el paréntesis es el motivo y va tal cual. */
export function adjudicacionesDe(h) {
  const xs = h?.adjudicaciones || [];
  const total = xs.length, readj = h?.readjudicadas ?? xs.filter(a => a.readjudicada).length;
  const resumen = String(h?.resumen_readjudicaciones || '').trim();
  const motivo = resumen.match(/\(([^)]+)\)\s*\.?$/)?.[1] || '';
  return { total, readj, motivo, resumen };
}
/* La etiqueta corta, igual que el historial del ranking de Dell. */
export const etiquetaAdjudicaciones = ({ total, readj }) => readj
  ? `${num(readj)} de ${num(total)} adjudicaciones readjudicadas a otro`
  : `${num(total)} ${total === 1 ? 'adjudicación' : 'adjudicaciones'}, ninguna readjudicada`;
/* Una línea que no calzó con ninguna partida: ¿será una que ese mismo oferente «no cotizó», escrita de otra forma?
   Busca entre sus omisiones la que comparte palabras con el texto (y mejor si la cantidad es la misma que cotizan los demás). */
const VACIAS = new Set(['de', 'del', 'la', 'el', 'los', 'las', 'en', 'con', 'para', 'por', 'y', 'o', 'a', 'un', 'una']);
const palabrasDe = t => new Set(String(t || '').normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()
  .split(/[^a-z0-9]+/).filter(w => w && !VACIAS.has(w)));
function partidaProbable(h, todos) {
  const mias = palabrasDe(h.texto_original);
  let mejor = null;
  for (const o of todos) {
    if (o.tipo !== 'omision' || o.oferente !== h.oferente || o.estado === 'descartada' || !o.partida_nombre) continue;
    const comunes = [...palabrasDe(o.partida_nombre)].filter(w => mias.has(w)).length;
    const igual = h.valor != null && h.valor === o.referencia;
    if (comunes < 2 && !(comunes === 1 && igual)) continue;
    const puntos = comunes * 2 + (igual ? 1 : 0);
    if (!mejor || puntos > mejor.puntos) mejor = { o, puntos };
  }
  return mejor?.o || null;
}

/* Precio fuera de rango sin historia pagada: la API lo midió contra la mediana de los otros oferentes de la misma
   licitación (pu_mediana_oferentes, sin pu_historico_mediana). No se dice «lo que has pagado». */
export const contraOferentes = h => h?.pu_mediana_oferentes != null && h?.pu_historico_mediana == null;
const PRECIO_DEMAS = 'lo que cobran los demás';

/* Cada tipo: cómo se titula, se explica y qué botones lleva. */
const TIPOS = {
  codigo_dudoso(h, { todos = [] } = {}) {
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
    if (!h.codigo) {   // no calzó con ninguna partida: no se «tomó como» nada
      const son = h.valor != null ? `Son ${num(h.valor)} ${unidades(h.unidad, h.valor)}. No` : 'No';
      const o = partidaProbable(h, todos), C = corto(h);
      const titular = `No reconocí «${h.texto_original}» en la cotización de ${C}`;
      if (!o) return {
        titular,
        detalle: `${son} calza con ninguna partida del itemizado, así que queda fuera de la comparación.`,
        ok: 'Dejarla fuera', no: 'Descartar',
        rok: `Queda fuera de la comparación. Si es una partida del itemizado, pídele a ${C} que la cotice con ese nombre.`,
        rno: 'Descartada. No te la vuelvo a mostrar.'
      };
      const cuanto = o.referencia != null ? `, ${o.referencia === 1 ? '' : `${unos(o.unidad)} `}${aprox(o.referencia)} ${unidades(o.unidad, o.referencia)}` : '';
      return {
        titular,
        detalle: `${son} calza con ninguna partida del itemizado. Creo que es «${o.partida_nombre}»: así la cotizan los demás${cuanto}, y ${C} no cotizó nada con ese nombre. Por ahora queda fuera de la comparación y esa partida le cuenta como no cotizada.`,
        ok: 'Sí, es esa', no: 'Es otra',
        rok: `Anotado: es «${o.partida_nombre}» con otro nombre. Todavía no las puedo unir sola: pídele a ${C} que la cotice con el nombre del itemizado.`,
        rno: 'Anotado: es otra cosa. Queda fuera de la comparación.'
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
    const dif = h.diferencia_clp ? ` A los precios de los demás, son ${clp(h.diferencia_clp)} que se pagarían aparte si queda fuera.`
      : ' Si queda fuera, se paga aparte.';
    /* Cuántos sí la cotizan y si todos piden lo mismo (entonces la cifra va sin «unos»). */
    const otros = (h.comparacion || []).filter(f => !f.omitio && f.oferente !== h.oferente);
    const iguales = otros.length > 0 && otros.every(f => f.cantidad === otros[0].cantidad);
    const quienes = otros.length ? `Los otros ${palabra(otros.length)}` : 'Los demás';
    const cuantos = iguales ? cifra(otros[0].cantidad, h.unidad)
      : `${unos(h.unidad)} ${cifra(h.referencia, h.unidad, aprox)}`;
    return {
      titular: `${corto(h)} no cotizó ${conArticulo(h)}`,
      detalle: `${quienes} sí ${PRONOMBRE[articulo(h.partida_nombre)] || 'la'} ${otros.length === 1 ? 'cotiza' : 'cotizan'}: ${cuantos}.${dif}`
    };
  },

  precio_fuera_de_rango(h) {
    const of = h.pu_ofertado ?? h.valor, med = medianaDe(h);
    const titular = `${corto(h)} cobra ${conArticulo(h)} ${cuanto(of, med)} ${contraQue(h)}`;
    if (entreOferentes(h)) {
      const k = otrosOferentes(h);
      return {
        titular,
        detalle: `En esta licitación, la mediana de ${k ? `los otros ${palabra(k)} oferentes` : 'los demás oferentes'} es ${conPor(clp(med), h.unidad)}; ${corto(h)} ofertó ${conPor(clp(of), h.unidad)}. No hay precios pagados con que comparar, así que lo comparo con las demás ofertas. Si es otra unidad o un error al digitar, confírmalo con ${corto(h)}.`
      };
    }
    const n = h.contratos_referencia?.length || 0;
    return {
      titular,
      detalle: n === 1
        ? `En 1 contrato anterior pagaste ${conPor(clp(med), h.unidad)}, en UF de hoy. Ofertó ${clp(of)}.`
        : n ? `En ${n} contratos anteriores la mediana fue ${conPor(clp(med), h.unidad)}, en UF de hoy. Ofertó ${clp(of)}.`
        : `La mediana de lo que has pagado es ${conPor(clp(med), h.unidad)}, en UF de hoy. Ofertó ${clp(of)}.`
    };
  },

  ficha_proveedor(h, { todos }) {
    const cs = h.contratos || [], n = cs.length;
    const aum = cs.filter(c => c.aumento_pct > 0), atr = cs.filter(c => c.atraso_dias > 0);
    const C = corto(h);
    /* Adjudicaciones de datos públicos (no son contratos contigo, y por eso no vienen en contratos): cuántas se
       readjudicaron a otro proveedor. El dato no dice por qué: nunca se lee como incumplimiento. */
    const ad = adjudicacionesDe(h);
    if (!n && ad.total) {
      const { total, readj } = ad;
      return {
        codigo: etiquetaAdjudicaciones(ad),
        titular: readj
          ? `De las ${num(total)} adjudicaciones de ${C}, ${num(readj)} se ${readj === 1 ? 'readjudicó' : 'readjudicaron'} a otro proveedor`
          : `${C} tiene ${num(total)} ${total === 1 ? 'adjudicación' : 'adjudicaciones'} y ninguna se readjudicó a otro proveedor`,
        detalle: readj
          ? `${mayus(ad.motivo || 'el motivo no está en el dato público')}: puede ser por la empresa o por otra causa, así que no lo leo como un incumplimiento. Tenlo en cuenta al comparar su oferta.`
          : 'Nada en su historial público cambia la lectura de esta oferta.',
        ok: 'Tenerlo en cuenta', no: 'No aplica aquí',
        rok: 'Anotado: queda a la vista de quien adjudica.',
        rno: 'Descartado: no lo tomo en cuenta para esta oferta.'
      };
    }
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
    /* Con contratos y además adjudicaciones públicas readjudicadas: se suma, sin cambiar la lectura de los contratos. */
    if (ad.readj) detalle += `. Además, ${ad.readj} de sus ${ad.total} adjudicaciones públicas se ${ad.readj === 1 ? 'readjudicó' : 'readjudicaron'} a otro proveedor (${ad.motivo || 'el motivo no está en el dato público'})`;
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

export const PRESETS = ['precio', 'equilibrado', 'cumplimiento', 'integral'];
export const presetTxt = p => mayus(p);
export const pesosTxt = pesos => Object.entries(pesos || {}).map(([k, v]) => `${k.replace(/_/g, ' ')} ${num(v)} %`).join(' · ');

export function recomendacion(ranking) {
  const primero = ranking.oferentes.find(o => o.posicion === 1) || ranking.oferentes[0];
  if (ranking.oferentes.length === 1) return `Por ahora solo cotizó ${corto(primero)}.`;
  return primero ? `Con tu criterio, te recomendaría ${corto(primero)}.` : 'No tengo oferentes para recomendar.';
}

export function resumen(ranking, hallazgos) {
  if (ranking.oferentes.length === 1) return 'Con una sola oferta no tengo con quién compararla. Súmame otra cotización o, si te basta con esta, adjudícala.';
  const b = ranking.oferentes.find(o => o.posicion_por_precio === 1);
  if (!b) return '';
  const compi = integrante('compi').nombre, archi = integrante('archi').nombre;
  let s = `La oferta más baja es ${corto(b)} (${clp(b.ofertado)})`;
  const ajuste = b.ajustado !== b.ofertado;
  /* Si lo que la ajusta son partidas que no cotizó (y no cantidades), se dice eso: no «cubicó menos». */
  const vigentes = hallazgos.filter(h => h.oferente === b.oferente && h.estado !== 'descartada');
  const omite = vigentes.filter(h => h.tipo === 'omision').length, mide = vigentes.some(esCantidad);
  if (ajuste && omite && !mide && b.ajustado > b.ofertado)
    s += `, pero ${compi} vio que no cotizó ${omite === 1 ? 'una partida' : `${palabra(omite)} partidas`}. Con ${omite === 1 ? 'ella' : 'ellas'}, a los precios de los demás, queda en ${clp(b.ajustado)}`;
  else if (ajuste) s += `, pero ${compi} vio que cubicó ${b.ajustado > b.ofertado ? 'menos' : 'más'}. Con la cantidad completa queda en ${clp(b.ajustado)}`;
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
    precio_fuera_de_rango: `Si corrigió el precio unitario, anótalo y lo vuelvo a comparar con ${entreOferentes(h) ? 'los demás oferentes' : 'lo que has pagado'}.`,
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

/* El borrador de la consulta (POST …/consulta) con la plantilla del backend, retocado donde los datos reales la dejan
   mal: sin unidad («$5.857 por , que…», «mediana de 38 .»), un precio bajo el rango dicho «sobre el rango», «fila» en un
   CSV y una línea sin partida candidata («¿corresponde a la partida?»). Solo cambia esos trozos exactos; lo demás va
   tal cual. d: {asunto, cuerpo, …}; h: el hallazgo. */
export function borradorPulido(d, h) {
  if (!d || typeof d.cuerpo !== 'string') return d;
  let t = d.cuerpo.replace(/ por , /g, ', ').replace(/(\d) \./g, '$1.').replace(/(\.(?:csv|pdf), )fila (\d)/gi, '$1línea $2');
  const of = h?.pu_ofertado ?? h?.valor, med = h ? medianaDe(h) : null;
  if (h?.tipo === 'precio_fuera_de_rango' && of != null && med != null && of < med) t = t.replace('queda sobre el rango', 'queda bajo el rango');
  if (h?.tipo === 'codigo_dudoso' && !h.codigo)
    t = t.replace('¿Nos confirman que corresponde a la partida? Si es otro material o diámetro, les pedimos indicarlo.',
      '¿Nos indican a qué ítem del itemizado corresponde?');
  return { ...d, cuerpo: t };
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
      precio_fuera_de_rango: `ya no se sale de ${contraQue(h)}`, omision: `ya cotiza ${conArticulo(h)}`,
      global_sin_desglose: `ya cotiza ${conArticulo(h)} por ${unaUnidad(h.unidad)}`
    }[h.tipo] || 'ya no aparece en la revisión';
    dice = `Con ${cifraTxt(h.unidad, cant, pu)}, ${C} ${ya}. Este hallazgo se cierra.`;
  } else if (esCantidad(d)) {
    dice = `Con ${num(d.valor)} ${unidades(d.unidad, d.valor)}, ${C} sigue ${sube(d) ? 'cobrando más' : 'midiendo menos'} que los demás: ellos ven unos ${aprox(d.referencia)}.`;
  } else if (d.tipo === 'precio_fuera_de_rango') {
    const of = d.pu_ofertado ?? d.valor;
    dice = `Sigue fuera de rango: con ${conPor(clp(of), d.unidad)}, ${C} cobra ${cuanto(of, medianaDe(d))} ${contraQue(d)}.`;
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
const deQuien = c => (c.oferente ? lista(String(c.oferente).split(/\s*;\s*/).filter(Boolean).map(nombreCorto)) : '')
  || nombreRemitente(c) || direccion(c) || 'alguien sin nombre';
const cosas = n => `${num(n)} ${n === 1 ? 'cosa' : 'cosas'}`;

/* Una línea de la bandeja: {texto, nota}. lic: el nombre de su licitación (o ''). El motivo lo escribe la API para
   personas: va tal cual. */
export function correoTxt(c, lic, { yaNoEsta = false } = {}) {
  const X = deQuien(c), para = lic ? ` para ${lic}` : '';
  // un correo con [NB:nueva] crea la licitación con su itemizado (correo.md): se dice eso, no «llegó la cotización». Puede
  // traer además las cotizaciones (adjuntos «Cotización de X»): entonces c.oferente las junta con «; » y se cuentan aparte.
  if (c.estado === 'procesado' && c.licitacion_creada) {
    const cots = (c.adjuntos || []).filter(a => a.estado === 'cargado' && /^Cotización de /.test(a.resultado || ''));
    const ofs = [...new Set(cots.map(a => a.resultado.replace(/^Cotización de /, '').trim()))].map(nombreCorto);
    if (yaNoEsta) return { texto: 'Este correo creó una licitación que ya no está en tus obras.', nota: c.asunto ? `«${c.asunto}»` : '' };
    const nombre = lic ? `«${lic}»` : 'nueva';
    const remite = nombreRemitente(c) || direccion(c);
    return {
      texto: cots.length
        ? `Este correo creó la licitación ${nombre} con su itemizado y ${cots.length === 1 ? 'una cotización' : `${palabra(cots.length)} cotizaciones`}.`
        : `Este correo creó la licitación ${nombre} con su itemizado.`,
      nota: [ofs.length ? `Cotizan ${lista(ofs)}` : '', remite ? `Lo mandó ${remite}` : '', c.asunto ? `«${c.asunto}»` : ''].filter(Boolean).join(' · ')
    };
  }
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

/* Lo que dice Uni arriba de la bandeja. n: cuántos correos esperan que la persona los asigne. */
export function bandejaTxt(correos, n) {
  const ruta = 'Para que llegue sola, el asunto del correo lleva [NB:<código de la obra>]; el código es el final de la dirección de su ficha (?obra=…).';
  if (!correos.length) return { titular: 'Todavía no llega nada por correo.',
    detalle: 'Cuando un oferente mande su cotización por correo con [NB:<código de la obra>] en el asunto, la sumo sola a esa obra y los Brickies la revisan. Si no trae el código, te pregunto a cuál va.', ruta: '' };
  return { titular: 'Esto llegó por correo.',
    detalle: !n ? 'Lo más reciente primero.'
      : n === 1 ? 'Uno necesita que me digas a qué licitación va: está primero.'
      : `${mayus(palabra(n))} necesitan que me digas a qué licitación van: están primero.`,
    ruta };
}

/* Lo que cuenta Uni al asignar un correo. r: el correo como quedó; lic: el nombre de la obra; pend: cuántos hallazgos
   nuevos quedan pendientes en ella. */
export function asignadoTxt(r, lic, pend) {
  if (r.estado !== 'procesado') return 'Lo intenté, pero no pude leer la cotización. Te dejo el motivo arriba.';
  return `Listo, la sumé a ${lic || r.licitacion_id}.${pend ? ` ${pend === 1 ? 'Hay una cosa nueva' : `Hay ${palabra(pend)} cosas nuevas`} para ti.` : ''}`;
}

const conPunto = s => (s = String(s ?? '').trim()) && !/[.!?…]$/.test(s) ? s + '.' : s;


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
