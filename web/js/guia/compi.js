/* Compi se presenta en el tutorial (contrato en web/js/guia/LEEME.md).

   Globo 1, siempre: qué hago y de dónde lo saco. Compi no necesita compras anteriores: mide cada oferta contra las demás
   y contra el itemizado, así que sirve desde la primera licitación. Si habla desde su tarjeta de la ficha (no tiene
   hallazgos en la obra), cierra con lo que dice la tarjeta.
   Globo 2, solo sobre un pendiente suyo: lo que encontré, con las cifras de la pantalla, de qué archivo y fila sale, y
   que la decisión es de la persona. Las cifras salen del hallazgo (ctx.h); lo que depende de la pantalla (si ya se
   decidió, la fuente) se lee al pintar. */

const MAX = 230;
const PALABRA = ['cero', 'uno', 'dos', 'tres', 'cuatro', 'cinco', 'seis', 'siete', 'ocho', 'nueve', 'diez'];
const enPalabra = n => PALABRA[n] || String(n);
const CONDICION = ['validez_corta', 'anticipo_alto', 'plazo_mayor', 'exclusion'];
/* Si el texto no cabe en el globo, se caen las frases del medio (la primera y la última quedan siempre). */
const ajusta = partes => {
  const xs = partes.filter(Boolean);
  while (xs.length > 2 && xs.join(' ').length > MAX) xs.splice(xs.length - 2, 1);
  return xs.join(' ');
};

/* Lo que encontré, con las cifras del hallazgo: [título, frase con cifras]. */
function caso(h, u) {
  const of = u.oferenteDe(h), it = u.partida(h, 40), ref = h.referencia, dif = h.diferencia_clp;
  const otros = (h.comparacion || []).filter(x => !x.omitio && x.oferente !== h.oferente).length || u.nOtros(h);
  switch (h.tipo) {
    case 'omision':
      return ['Encontré una partida sin cotizar.',
        `${of} no cotizó esta partida; ${otros ? `los otros ${enPalabra(otros)}` : 'los demás'} sí.${dif ? ` A los precios de los demás, se pagarían ${u.clp(dif)} aparte.` : ''}`];
    case 'cantidad_baja': case 'cantidad_alta': {
      const sube = h.tipo === 'cantidad_alta';
      const plata = !dif ? '' : sube ? ` Son ${u.clp(Math.abs(dif))} por una cantidad que nadie más ve.`
        : ` A su propio precio, le faltan ${u.clp(Math.abs(dif))} para la cantidad de los demás.`;
      return [sube ? 'Encontré una cantidad de más.' : 'Encontré una cantidad corta.',
        `${of} cotizó ${u.cantidad(h.valor, h.unidad)} de ${it}; los demás, unos ${u.cantidad(Math.round(ref), h.unidad)}.${plata}`];
    }
    case 'global_sin_desglose':
      return ['Encontré un global sin desglose.',
        `${of} cotizó ${it} en un solo monto de ${u.clp(h.valor)}${ref != null ? `, y el itemizado pide ${u.cantidad(ref, h.unidad)}` : ''}. Así no se puede comparar.`];
    case 'exclusion':
      return ['Encontré algo que queda fuera.', `${of} deja fuera ${it} en sus condiciones, y esa partida está en el itemizado.`];
    case 'validez_corta':
      return ['Encontré una oferta que vence pronto.', `La oferta de ${of} vale ${u.num(h.valor)} días; se pide que dure al menos ${u.num(ref)}.`];
    case 'anticipo_alto':
      return ['Encontré un anticipo alto.', `${of} pide ${u.num(h.valor)} % de anticipo; el máximo que se acepta es ${u.num(ref)} %.`];
    case 'plazo_mayor':
      return ['Encontré un plazo más largo.', `${of} pide ${u.num(h.valor)} días de plazo; el estudio considera ${u.num(ref)}.`];
  }
  return ['Esto encontré.', `${u.sinPunto(u.txt(u.$('#inicio .rv-main h1')) || `${of}: ${it}`)}.`];
}

export default {
  id: 'compi',
  pasos: ({ pag, h, util: u }) => {
    const mio = pag === 'pendiente' && h && u.integranteDe(h)?.id === 'compi';
    const condicion = mio && CONDICION.includes(h.tipo);
    const hace = condicion
      ? 'Hola, soy Compi. Comparo las condiciones de cada oferta (plazo, validez, anticipo y lo que deja fuera) con lo que pide el estudio.'
      : 'Hola, soy Compi. Pongo lado a lado lo que cotiza cada oferente, partida por partida, contra el itemizado.';
    const fuente = 'Uso solo estas cotizaciones: no necesito compras anteriores.';

    const hola = {
      titulo: 'Comparo cantidades.',
      texto: () => {
        if (pag !== 'ficha') return `${hace} ${fuente}`;
        const cierre = u.sinCotizaciones() ? 'Aquí espero la primera cotización.'
          : /ya decidiste/i.test(u.txt(u.$('#inicio #ap-compi .fi-nada'))) ? 'Lo que encontré en esta obra ya lo decidiste tú.'
          : 'En esta obra no encontré nada que mostrarte.';
        return ajusta([hace, fuente, cierre]);
      },
      /* En un pendiente: mi columna (mi nombre, mi oficio y lo que encontré en la obra); en la ficha, mi tarjeta. */
      buscar: () => pag === 'pendiente' ? [u.$('#inicio .rv-lado')] : u.sector('compi', pag)
    };
    if (!mio) return [hola];

    const [titulo, encontre] = caso(h, u);
    const decidido = () => u.suyo('compi') && !u.rv.abierto() && u.rv.respuesta();
    return [hola, {
      titulo: () => decidido() ? 'Esto ya lo decidiste.' : titulo,
      texto: () => {
        if (!u.suyo('compi')) return encontre;
        const f = u.fuenteDe(h);
        const saque = !f ? '' : `Lo saqué ${/^el /.test(f) ? `del ${f.slice(3)}` : `de ${f}`}.`.replace(/, y (?=[\w-]+\.\w+\.$)/, ', y de ');
        const cierre = decidido() ? `Decidiste tú: ${u.cita(u.rv.respuesta())}.`
          : !u.rv.abierto() ? 'La decisión es tuya.'
          : condicion ? 'Yo comparo; si te sirve, lo decides tú.' : 'Yo mido; tú confirmas o descartas.';
        return ajusta([encontre, saque, cierre]);
      },
      buscar: () => u.suyo('compi') ? u.$$('#inicio .rv-main :is(h1, .rv-det, .rv-ev, .fm-de, .fm-resp, .rv-acc:not([hidden]))') : [u.$('#inicio .rv-lado')]
    }];
  }
};
