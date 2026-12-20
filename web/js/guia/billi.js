/* Billi se presenta en el tutorial (contrato en web/js/guia/LEEME.md).

   Billi revisa cada precio unitario. Con historia, lo compara con lo que la empresa ya pagó en otras obras (en UF de
   hoy); sin historia (una compra nueva, como la de Lota), con la mediana de los otros oferentes de la misma compra. Nunca
   dice «lo que ya pagaste» si no hay precios pagados. Avisa y muestra la prueba; decide la persona.

   Un solo globo: «Hola, soy Billi.», qué revisa y contra qué lo compara, el caso de la pantalla con sus cifras y quién
   decide. Sin pendiente, desde su tarjeta de la ficha. Lo que se lee de la pantalla va dentro de las funciones. */

const LEJOS = r => r >= 2 || r <= 0.5;   // tan lejos que puede ser otra unidad o un error al digitar

export default {
  id: 'billi',
  pasos: ({ pag, h, obra, util: u }) => {
    const mio = () => h?.tipo === 'precio_fuera_de_rango' && u.suyo('billi');
    /* Contra qué compara: lo dice el hallazgo; sin hallazgo, en Lota se sabe que no hay precios pagados. */
    const contraDemas = () => (h?.tipo === 'precio_fuera_de_rango' ? u.contraOferentes(h) : !!obra?.lota);
    const hace = () => contraDemas()
      ? 'Hola, soy Billi. Comparo cada precio unitario con el de los demás oferentes.'
      : 'Hola, soy Billi. Comparo cada precio unitario con lo que ya pagaste en otras obras, en UF de hoy.';
    const cifras = () => {
      if (!h) return null;
      const pu = h.pu_ofertado ?? h.valor, med = h.pu_mediana_oferentes ?? h.pu_historico_mediana ?? h.referencia;
      return pu != null && med ? { pu, med, r: pu / med } : null;
    };

    return [{
      titulo: 'Comparo precios.',
      texto: () => {
        if (pag === 'ficha' || !h) {
          const que = obra?.lota ? hace()
            : 'Hola, soy Billi. Comparo cada precio unitario con lo que ya pagaste en otras obras o, si no hay historia, con el de los demás oferentes.';
          return `${que} ${u.sinCotizaciones() ? 'Aquí todavía no hay cotizaciones.' : 'En esta obra no encontré precios fuera de rango.'}`;
        }
        const c = cifras();
        if (!mio() || !c) return `${hace()} Mis pendientes están a la izquierda, cada uno con sus cifras. Tú eliges qué hacer.`;
        const of = u.oferenteDe(h), n = u.nOtros(h);
        const duda = LEJOS(c.r) ? ': puede ser otra unidad o un error al digitar.' : '.';
        const aqui = u.contraOferentes(h)
          ? `Aquí, ${of} cobra ${u.clp(c.pu)} y la mediana de ${n ? `los otros ${n}` : 'los demás'} es ${u.clp(c.med)}${duda}`
          : `Aquí, ${of} cobra ${u.clp(c.pu)}; lo que ya pagaste (mediana, en UF de hoy) es ${u.clp(c.med)}${duda}`;
        const cierre = !u.rv.abierto() ? 'Este ya lo decidiste tú.' : 'Tú eliges qué hacer.';
        return `${hace()} ${aqui} ${cierre}`;
      },
      /* La prueba (las barras) y los botones con que decide la persona. */
      buscar: () => pag !== 'pendiente' || !h ? u.sector('billi', pag)
        : mio() ? u.$$('#inicio .rv-main :is(.rv-ev, .rv-acc)') : [u.$('#inicio .rv-lado')]
    }];
  }
};
