/* Compi se presenta en el tutorial (contrato en web/js/guia/LEEME.md).

   Un solo globo: «Hola, soy Compi.», qué hace y de dónde lo saca (lo que cotiza cada oferente contra el itemizado; no
   necesita compras anteriores), el caso que se ve con sus cifras y que decide la persona. Sin pendiente suyo, habla desde
   su tarjeta de la ficha. Las cifras salen del hallazgo (ctx.h); lo que depende de la pantalla (si ya se decidió) se lee
   al pintar. */

const MAX = 300;
const PALABRA = ['cero', 'uno', 'dos', 'tres', 'cuatro', 'cinco', 'seis', 'siete', 'ocho', 'nueve', 'diez'];
const enPalabra = n => PALABRA[n] || String(n);
const CONDICION = ['validez_corta', 'anticipo_alto', 'plazo_mayor', 'exclusion'];
/* Si el texto no cabe en el globo, se caen las frases del medio (la primera y la última quedan siempre). */
const ajusta = partes => {
  const xs = partes.filter(Boolean);
  while (xs.length > 2 && xs.join(' ').length > MAX) xs.splice(xs.length - 2, 1);
  return xs.join(' ');
};

/* Lo que encontré, con las cifras del hallazgo: [frase con cifras, detalle que se puede caer si no cabe]. */
function caso(h, u) {
  const of = u.oferenteDe(h), it = u.partida(h, 40), ref = h.referencia, dif = h.diferencia_clp;
  const otros = (h.comparacion || []).filter(x => !x.omitio && x.oferente !== h.oferente).length || u.nOtros(h);
  switch (h.tipo) {
    case 'omision':
      return [`Aquí, ${of} no cotizó esta partida y ${otros ? `los otros ${enPalabra(otros)}` : 'los demás'} sí${dif ? `: serían ${u.clp(dif)} aparte` : ''}.`];
    case 'cantidad_baja': case 'cantidad_alta': {
      const sube = h.tipo === 'cantidad_alta';
      const plata = !dif ? '' : sube ? `Son ${u.clp(Math.abs(dif))} por una cantidad que nadie más ve.`
        : `A su propio precio, le faltan ${u.clp(Math.abs(dif))}.`;
      return [`Aquí, ${of} cotizó ${u.cantidad(h.valor, h.unidad)} de ${it}; los demás, unos ${u.cantidad(Math.round(ref), h.unidad)}.`, plata];
    }
    case 'global_sin_desglose':
      return [`Aquí, ${of} cotizó ${it} en un solo monto de ${u.clp(h.valor)}${ref != null ? `, y el itemizado pide ${u.cantidad(ref, h.unidad)}` : ''}.`, 'Así no se puede comparar.'];
    case 'exclusion':
      return [`Aquí, ${of} deja fuera ${it} en sus condiciones, y esa partida está en el itemizado.`];
    case 'validez_corta':
      return [`Aquí, la oferta de ${of} vale ${u.num(h.valor)} días; se pide que dure al menos ${u.num(ref)}.`];
    case 'anticipo_alto':
      return [`Aquí, ${of} pide ${u.num(h.valor)} % de anticipo; el máximo que se acepta es ${u.num(ref)} %.`];
    case 'plazo_mayor':
      return [`Aquí, ${of} pide ${u.num(h.valor)} días de plazo; el estudio considera ${u.num(ref)}.`];
  }
  return [`${u.sinPunto(u.txt(u.$('#inicio .rv-main h1')) || `${of}: ${it}`)}.`];
}

export default {
  id: 'compi',
  pasos: ({ pag, h, util: u }) => {
    const mio = pag === 'pendiente' && h && u.integranteDe(h)?.id === 'compi';
    const condicion = mio && CONDICION.includes(h.tipo);
    const hace = condicion
      ? 'Hola, soy Compi. Comparo las condiciones de cada oferta (plazo, validez, anticipo y lo que deja fuera) con lo que pide el estudio.'
      : 'Hola, soy Compi. Comparo lo que cotiza cada oferente, partida por partida, contra el itemizado.';

    if (!mio) return [{
      titulo: 'Comparo cantidades.',
      texto: () => {
        if (pag === 'pendiente') return `${hace} Lo que encontré yo está en mi tarjeta de la ficha de la obra.`;
        const cierre = u.sinCotizaciones() ? 'Aquí espero la primera cotización.'
          : /ya decidiste/i.test(u.txt(u.$('#inicio #ap-compi .fi-nada'))) ? 'Lo que encontré en esta obra ya lo decidiste tú.'
          : 'En esta obra no encontré nada que mostrarte.';
        return ajusta([hace, 'No necesito compras anteriores.', cierre]);
      },
      buscar: () => pag === 'pendiente' ? [u.$('#inicio .rv-lado')] : u.sector('compi', pag)
    }];

    const [encontre, detalle] = caso(h, u);
    const decidido = () => u.suyo('compi') && !u.rv.abierto() && u.rv.respuesta();
    return [{
      titulo: condicion ? 'Comparo condiciones.' : 'Comparo cantidades.',
      texto: () => {
        if (!u.suyo('compi')) return `${hace} Lo que encontré yo está en mi tarjeta de la ficha de la obra.`;
        const cierre = decidido() ? `Decidiste tú: ${u.cita(u.rv.respuesta())}.`
          : !u.rv.abierto() ? 'La decisión es tuya.'
          : condicion ? 'Si te sirve, lo decides tú.' : 'Tú confirmas o descartas.';
        return ajusta([hace, encontre, detalle, cierre]);
      },
      buscar: () => u.suyo('compi') ? u.$$('#inicio .rv-main :is(h1, .rv-det, .rv-ev, .fm-de, .fm-resp, .rv-acc:not([hidden]))') : [u.$('#inicio .rv-lado')]
    }];
  }
};
