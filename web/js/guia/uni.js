/* Uni se presenta en el tutorial (contrato en web/js/guia/LEEME.md).

   Globo 1, siempre: quién es, qué hace y de dónde saca la información (las cotizaciones como llegan, el itemizado y el
   diccionario de partidas de Brickies). En un pendiente ilumina su tarjeta de la izquierda; en la ficha, su tarjeta.
   Globo 2, solo sobre un pendiente suyo: el caso que se ve, con lo que dice la pantalla (cómo venía escrita la línea,
   qué partida cree que es) y los botones con que decide la persona. Uni no decide: asume, sigue y pregunta.

   El número de globos depende solo de ctx (pendiente con hallazgo: 2; si no, 1). Lo que lee la pantalla va dentro de
   titulo, texto y buscar. */

const ITEMIZADO = 'Itemizado del estudio';
const MAX = 230;

/* La primera frase que quepa (los textos largos con nombres de partida largos se acortan, no se cortan). */
const cabe = (...xs) => xs.find(x => x && x.length <= MAX) || xs.at(-1);

export default {
  id: 'uni',
  pasos: ({ pag, h, util: u }) => {
    const hola = {
      titulo: 'Ordeno y codifico.',
      texto: () => {
        const yo = 'Hola, soy Uni. Leo cada cotización como llega y le pongo a cada línea el código de su partida, según el itemizado y el diccionario de Brickies. Así se pueden comparar.';
        if (pag !== 'ficha') return yo;
        if (u.sinCotizaciones()) return `${yo} Aquí espero la primera cotización.`;
        return `${yo} Aquí calzaron todas las líneas.`;
      },
      buscar: () => pag === 'pendiente' ? [u.$('#inicio .rv-lado')] : u.sector('uni', pag)
    };
    if (pag !== 'pendiente' || !h) return [hola];

    return [hola, {
      titulo: () => {
        if (!u.suyo('uni')) return 'Este pendiente no es mío.';
        if (!u.rv.abierto() && u.rv.respuesta()) return 'Esto ya me lo respondiste.';
        if (h.tipo === 'iva_o_moneda') return h.motivo === 'sospecha_iva' ? 'Creo que esta trae IVA.' : 'La llevé a pesos netos.';
        if (h.codigo) return 'Esta línea la asumí.';
        return h.oferente === ITEMIZADO ? 'No reconozco esta línea del itemizado.' : 'No reconocí esta línea.';
      },
      texto: () => caso(h, u),
      buscar: () => u.suyo('uni')
        ? u.$$('#inicio .rv-main :is(h1, .rv-det, .rv-ev, .fm-de, .rv-acc:not([hidden]), .fm-resp.fm-ok)')
        : [u.$('#inicio .rv-lado')]
    }];
  }
};

/* El caso que se ve, en primera persona. */
function caso(h, u) {
  if (!u.suyo('uni')) return 'Lo que encontré yo está en mi tarjeta de la ficha de la obra.';
  const of = u.oferenteDe(h), escrito = h.texto_original ? `«${u.sinPunto(h.texto_original)}»` : 'esta línea';
  const quien = h.oferente === ITEMIZADO ? 'El itemizado dice' : `${of} escribió`;

  if (!u.rv.abierto()) {
    /* Lo que se ve debajo es lo que anoté con tu respuesta: no se cita como si fueran tus palabras. */
    return u.rv.respuesta() ? cabe(`${quien} ${escrito} y te pregunté. Ya me respondiste: debajo queda lo que anoté. La respuesta la diste tú.`,
      'Ya me respondiste: debajo queda lo que anoté. La respuesta la diste tú.')
      : 'Yo pregunto; la respuesta es tuya.';
  }

  /* Los botones como se ven en la página. */
  const si = u.rv.boton('[data-d=confirmar]'), no = u.rv.boton('[data-d=descartar]');
  const decides = si && no ? `La respuesta es tuya: «${si}» o «${no}».` : 'La respuesta es tuya.';

  if (h.tipo === 'iva_o_moneda') {
    if (h.motivo === 'sospecha_iva') {
      /* El porcentaje, tal como lo dice la página (ctx.h no trae delta_pct). */
      const det = u.txt(u.$('#inicio .rv-main .rv-det'));
      const pct = (det.match(/\bun ([\d.,]+ %)/) || [])[1] || (h.delta_pct != null ? `${u.num(Math.abs(h.delta_pct))} %` : '');
      const sin = h.referencia != null ? ` Sin IVA serían ${u.clp(h.referencia)}.` : '';
      return cabe(`${of} no dice si cotizó con IVA, pero sus precios quedan ${pct ? `un ${pct}` : 'cerca de un 19 %'} sobre los demás.${sin} No la cambié. ${decides}`,
        `${of} no dice si cotizó con IVA, pero sus precios quedan ${pct ? `un ${pct}` : 'cerca de un 19 %'} sobre los demás. No la cambié. ${decides}`,
        `Creo que ${of} cotizó con IVA y no lo dice. No la cambié. ${decides}`);
    }
    const t = u.txt(u.$('#inicio .rv-main h1'));
    const como = /UF/.test(t) && /IVA/.test(t) ? 'en UF y con IVA' : /UF/.test(t) ? 'en UF' : /IVA/.test(t) ? 'con IVA' : '';
    const quedo = h.referencia != null ? `: ${u.clp(h.referencia)}` : '';
    return cabe(`${of} cotizó ${como ? `${como}. La llevé` : 'distinto. La llevé'} a pesos netos para compararla con las demás${quedo}. Si la leí mal, me lo dices. ${decides}`,
      `Llevé la cotización de ${of} a pesos netos para compararla${quedo}. ${decides}`);
  }

  /* codigo_dudoso */
  if (h.codigo) {
    const p = u.partida(h, 60);
    return cabe(`${quien} ${escrito}. La tomé como ${p}, pero nunca la había visto escrita así. Sigo con ella y te pido confirmarla. ${decides}`,
      `${quien} ${escrito}. La tomé como ${p}, pero no la había visto escrita así. ${decides}`,
      `La tomé como ${p}, pero no la había visto escrita así. ${decides}`);
  }
  /* Sin código: la partida que creo que es, tal como la dice la página. */
  const cree = (u.txt(u.$('#inicio .rv-main .rv-det')).match(/Creo que es «([^»]+)»/) || [])[1];
  if (cree) return cabe(
    `${quien} ${escrito}. Creo que es «${cree}», como la cotizan los demás, pero no estoy seguro: por ahora queda fuera de la comparación. ${decides}`,
    `${quien} ${escrito}. Creo que es «${cree}», pero no estoy seguro: por ahora queda fuera de la comparación. ${decides}`,
    `Creo que es «${cree}», pero no estoy seguro: por ahora queda fuera de la comparación. ${decides}`);
  if (h.oferente === ITEMIZADO) return cabe(
    `${quien} ${escrito} y no sé a qué partida corresponde. No adivino: queda fuera de la comparación. ${decides}`,
    `No sé a qué partida corresponde esta línea. Queda fuera de la comparación. ${decides}`);
  return cabe(
    `${quien} ${escrito} y no calza con ninguna partida del itemizado. No adivino: queda fuera de la comparación. ${decides}`,
    `No reconocí ${escrito} en ninguna partida del itemizado. Queda fuera de la comparación. ${decides}`,
    `Esta línea no calza con ninguna partida del itemizado. Queda fuera de la comparación. ${decides}`);
}
