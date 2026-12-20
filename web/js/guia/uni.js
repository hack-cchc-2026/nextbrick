/* Uni se presenta en el tutorial (contrato en web/js/guia/LEEME.md).

   Un solo globo: «Hola, soy Uni.», qué hace y de dónde lo saca (las cotizaciones como llegan y el itemizado), el caso
   que se ve con lo que dice la pantalla (cómo venía escrita la línea, qué partida cree que es) y que la respuesta es de
   la persona. Sin pendiente suyo, habla desde su tarjeta de la ficha. Uni no decide: asume, sigue y pregunta.
   Lo que lee la pantalla va dentro de texto y buscar. */

const ITEMIZADO = 'Itemizado del estudio';
const MAX = 300;
const HOLA = 'Hola, soy Uni. Leo cada cotización como llega y le pongo a cada línea el código de su partida.';

/* La primera versión que quepa (los textos con nombres de partida largos se acortan, no se cortan). */
const cabe = (...xs) => xs.find(x => x && x.length <= MAX) || xs.at(-1);

export default {
  id: 'uni',
  pasos: ({ pag, h, util: u }) => [{
    titulo: 'Ordeno y codifico.',
    texto: () => {
      if (pag !== 'pendiente' || !h) {
        const yo = `${HOLA.slice(0, -1)}, según el itemizado. Así se pueden comparar.`;
        if (pag !== 'ficha') return yo;
        return `${yo} ${u.sinCotizaciones() ? 'Aquí espero la primera cotización.' : 'Aquí calzaron todas las líneas. Si una no calza, te pregunto.'}`;
      }
      return caso(h, u);
    },
    buscar: () => {
      if (pag !== 'pendiente' || !h) return u.sector('uni', pag);
      return u.suyo('uni')
        ? u.$$('#inicio .rv-main :is(h1, .rv-det, .rv-ev, .fm-de, .rv-acc:not([hidden]), .fm-resp.fm-ok)')
        : [u.$('#inicio .rv-lado')];
    }
  }]
};

/* Hola + el caso que se ve, en primera persona. */
function caso(h, u) {
  if (!u.suyo('uni')) return `${HOLA} Lo que encontré yo está en mi tarjeta de la ficha de la obra.`;
  const of = u.oferenteDe(h), escrito = h.texto_original ? `«${u.sinPunto(h.texto_original)}»` : 'esta línea';
  const quien = h.oferente === ITEMIZADO ? 'el itemizado dice' : `${of} escribió`;
  const aqui = t => cabe(...t.map(x => `${HOLA} ${x}`));

  if (!u.rv.abierto()) {
    /* Lo que se ve debajo es lo que anoté con tu respuesta: no se cita como si fueran tus palabras. */
    return u.rv.respuesta()
      ? aqui([`Aquí, ${quien} ${escrito} y te pregunté. Debajo queda lo que anoté. La respuesta la diste tú.`,
        'Aquí ya me respondiste: debajo queda lo que anoté. La respuesta la diste tú.'])
      : aqui(['Yo pregunto; la respuesta es tuya.']);
  }
  const decides = 'La respuesta es tuya.';

  if (h.tipo === 'iva_o_moneda') {
    if (h.motivo === 'sospecha_iva') {
      /* El porcentaje, tal como lo dice la página. */
      const det = u.txt(u.$('#inicio .rv-main .rv-det'));
      const pct = (det.match(/\bun ([\d.,]+ %)/) || [])[1] || (h.delta_pct != null ? `${u.num(Math.abs(h.delta_pct))} %` : '');
      const sin = h.referencia != null ? ` Sin IVA serían ${u.clp(h.referencia)}.` : '';
      const sobre = pct ? `un ${pct}` : 'cerca de un 19 %';
      return aqui([`Aquí, ${of} no dice si cotizó con IVA, pero sus precios quedan ${sobre} sobre los demás.${sin} No la cambié. ${decides}`,
        `Aquí, ${of} no dice si cotizó con IVA, pero sus precios quedan ${sobre} sobre los demás. ${decides}`,
        `Creo que ${of} cotizó con IVA y no lo dice. ${decides}`]);
    }
    const t = u.txt(u.$('#inicio .rv-main h1'));
    const como = /UF/.test(t) && /IVA/.test(t) ? 'en UF y con IVA' : /UF/.test(t) ? 'en UF' : /IVA/.test(t) ? 'con IVA' : 'distinto';
    const quedo = h.referencia != null ? `: ${u.clp(h.referencia)}` : '';
    return aqui([`Aquí, ${of} cotizó ${como}. La llevé a pesos netos para compararla${quedo}. Si la leí mal, me lo dices. ${decides}`,
      `Llevé la cotización de ${of} a pesos netos para compararla${quedo}. ${decides}`]);
  }

  /* codigo_dudoso con código: la asumí y sigo. */
  if (h.codigo) {
    const p = u.partida(h, 60);
    return aqui([`Aquí, ${quien} ${escrito}: la tomé como ${p}, pero nunca la había visto escrita así. ${decides}`,
      `Aquí la tomé como ${p}, pero no la había visto escrita así. ${decides}`]);
  }
  /* Sin código: la partida que creo que es, tal como la dice la página. */
  const cree = (u.txt(u.$('#inicio .rv-main .rv-det')).match(/Creo que es «([^»]+)»/) || [])[1];
  if (cree) return aqui([
    `Aquí, ${quien} ${escrito}: creo que es «${cree}», pero no estoy seguro. ${decides}`,
    `Aquí creo que es «${cree}», pero no estoy seguro. ${decides}`]);
  if (h.oferente === ITEMIZADO) return aqui([
    `Aquí, ${quien} ${escrito} y no sé a qué partida corresponde. No adivino: queda fuera de la comparación. ${decides}`,
    `No sé a qué partida corresponde esta línea: queda fuera de la comparación. ${decides}`]);
  return aqui([
    `Aquí, ${quien} ${escrito} y no calza con ninguna partida. No adivino: queda fuera de la comparación. ${decides}`,
    `Esta línea no calza con ninguna partida: queda fuera de la comparación. ${decides}`]);
}
