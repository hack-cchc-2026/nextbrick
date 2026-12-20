/* Billi se presenta en el tutorial (contrato en web/js/guia/LEEME.md).

   Billi revisa cada precio unitario. Con historia, lo compara con lo que la empresa ya pagó en otras obras (en UF de
   hoy); sin historia (una compra nueva, como la de Lota), con la mediana de los otros oferentes de la misma compra. Nunca
   dice «lo que ya pagaste» si no hay precios pagados. Avisa y muestra la prueba; decide la persona.

   Globo 1, siempre: quién es, qué revisa y contra qué lo compara.
   Globo 2, solo sobre un pendiente: el caso de la pantalla con sus cifras y quién decide.
   El número de globos depende solo de ctx (pendiente con hallazgo: 2; ficha: 1); lo que se lee de la pantalla va dentro
   de las funciones. */

const LEJOS = r => r >= 2 || r <= 0.5;   // tan lejos que puede ser otra unidad o un error al digitar

export default {
  id: 'billi',
  pasos: ({ pag, h, obra, util: u }) => {
    const mio = () => h?.tipo === 'precio_fuera_de_rango' && u.suyo('billi');
    /* Contra qué compara: lo dice el hallazgo; sin hallazgo, en Lota se sabe que no hay precios pagados. */
    const contraDemas = () => (h?.tipo === 'precio_fuera_de_rango' ? u.contraOferentes(h) : !!obra?.lota);

    const hola = {
      titulo: 'Comparo precios.',
      texto: () => {
        if (pag === 'ficha') {
          const que = obra?.lota
            ? 'Hola, soy Billi. Reviso el precio unitario de cada partida y lo comparo con lo que cobran los demás oferentes.'
            : 'Hola, soy Billi. Reviso el precio unitario de cada partida y lo comparo con lo que ya pagaste en otras obras o, si no hay historia, con lo que cobran los demás oferentes.';
          return `${que} ${u.sinCotizaciones() ? 'Aquí todavía no hay cotizaciones.' : 'En esta obra no encontré precios fuera de rango.'}`;
        }
        return contraDemas()
          ? 'Hola, soy Billi. Reviso el precio unitario de cada partida. En esta compra no hay precios pagados antes, así que lo comparo con lo que cobran los demás oferentes y te aviso si uno se aleja mucho.'
          : 'Hola, soy Billi. Reviso el precio unitario de cada partida y lo comparo con lo que tu empresa ya pagó en otras obras, llevado a UF de hoy. Si una partida no tiene historia, te lo digo y no adivino.';
      },
      /* Sobre un pendiente suyo: lo que escribió de este caso (titular y explicación). */
      buscar: () => pag === 'pendiente' && mio() ? u.$$('#inicio .rv-main :is(h1, .rv-det)') : u.sector('billi', pag)
    };
    if (pag !== 'pendiente' || !h) return [hola];

    const cifras = () => {
      const pu = h.pu_ofertado ?? h.valor, med = h.pu_mediana_oferentes ?? h.pu_historico_mediana ?? h.referencia;
      return pu != null && med ? { pu, med, r: pu / med } : null;
    };
    return [hola, {
      titulo: () => {
        const c = cifras();
        if (!mio() || !c) return 'Estos son los precios que marqué.';
        return `Marqué un precio ${LEJOS(c.r) ? 'mucho ' : ''}más ${c.r > 1 ? 'alto' : 'bajo'}.`;
      },
      texto: () => {
        const c = cifras();
        if (!mio() || !c) return 'Están a la izquierda. En cada uno te muestro las cifras y de dónde las saqué. Tú eliges qué hacer con cada uno.';
        const of = u.oferenteDe(h), n = u.nOtros(h);
        const caso = u.contraOferentes(h)
          ? `Aquí, ${of} cobra ${u.clp(c.pu)} y la mediana de ${n ? `los otros ${n} oferentes` : 'los demás oferentes'} es ${u.clp(c.med)}.`
          : `Aquí, ${of} cobra ${u.clp(c.pu)}; lo que ya pagaste en otras obras (mediana, en UF de hoy) es ${u.clp(c.med)}.`;
        const duda = LEJOS(c.r) ? ' Puede ser otra unidad o un error al digitar.' : '';
        const cierre = !u.rv.abierto() ? ' Este ya lo decidiste tú.'
          : u.rv.boton('[data-r="consulta"]') ? ' Tú eliges si lo confirmas, lo descartas o se lo preguntas al oferente.'
          : ' Tú eliges si lo confirmas o lo descartas.';
        return caso + duda + cierre;
      },
      /* La prueba (las barras) y los botones con que decide la persona. */
      buscar: () => mio() ? u.$$('#inicio .rv-main :is(.rv-ev, .rv-acc)') : [u.$('#inicio .rv-lado')]
    }];
  }
};
