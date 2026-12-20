/* Dell se presenta en el tutorial (contrato en web/js/guia/LEEME.md).

   Dell no tiene pendientes (no presenta hallazgos: los pondera), así que habla siempre en la recomendación
   (?obra=…&etapa=recomendacion), en dos globos:
   1. «Pondero y recomiendo.» (el texto parte con «Hola, soy Dell.»): qué hace y de dónde lo saca (lo que encontraron los otros cuatro y el criterio que elige la
      persona). Ilumina su columna: la banda, la recomendación, el criterio y el ranking.
   2. El caso que se ve, con las cifras del ranking, y que adjudica la persona. Ilumina la recomendación, el resumen y
      la fila de la que recomienda (o hasta la de la más barata, si no quedó primera).
   Todo lo que dice lo lee de la pantalla; el número de globos depende solo de ctx.pag. Si alguna vez lo ponen en la
   ficha, se presenta en un solo globo desde su tarjeta. */

const MAX = 230;   // largo máximo de un globo

export default {
  id: 'dell',
  pasos: ({ pag, obra, util: u }) => {
    const otros = u.lista(['uni', 'compi', 'billi', 'archi'].map(id => u.quien(id).nombre));
    const rk = () => u.ranking().filter(o => o.nombre);
    const primera = () => rk().find(o => o.pos === 1) || null;
    const nombre = o => u.sinPunto(o?.nombre);

    if (pag !== 'recomendacion') return [{
      titulo: 'Pondero y recomiendo.',
      texto: `Hola, soy Dell. Junto lo que encontraron ${otros}, ordeno las ofertas con el criterio que elijas y te digo cuál conviene. Adjudicas tú.`,
      buscar: () => [u.$('#inicio #ap-dell')]
    }];

    const hola = {
      titulo: 'Pondero y recomiendo.',
      texto: () => rk().length
        ? `Hola, soy Dell. Junto lo que encontraron ${otros} y ordeno las ofertas con el criterio que eliges. Te digo cuál conviene y por qué.`
        : `Hola, soy Dell. Cuando lleguen las ofertas, junto lo que encontraron ${otros}, las ordeno con el criterio que elijas y te digo cuál conviene.`,
      buscar: () => [u.$('#inicio .rc-caja:not(.rc-lat) .rc-banda'), u.$('#inicio #rcT'), u.$('#inicio .rc-caja:not(.rc-lat) .rc-crit'), u.$('#inicio .rc-rk')]
    };

    /* La obra ya adjudicada: lo que dice el panel, en su primera frase («Adjudicado a X, a nombre de Y»). */
    const adjudicada = () => u.txt(u.$('#inicio #adjudicar .fm-resp.fm-ok')).split('. ')[0];

    /* Qué recomienda y por qué, con las cifras de la fila; termina en que adjudica la persona. */
    function caso() {
      const l = rk(), uno = primera();
      const hecho = adjudicada();
      if (hecho) return `${u.cita(hecho)}. Yo solo recomendé: adjudicó una persona.`;
      if (!l.length) return 'Cuando lleguen, aquí ves cuál recomiendo y por qué. Nunca adjudico: eso lo decides tú.';
      if (l.length === 1 || !uno) return `Por ahora solo cotizó ${nombre(uno || l[0])}: no tengo con quién compararla. Si te basta con esta, la adjudicas tú.`;
      const b = u.masBarata(l);
      const det = u.txt(u.$('#inicio .rc-caja:not(.rc-lat) .rc-c > .rv-det'));
      let s;
      if (!b || b === uno || b.pos === 1) {
        const falta = /no cotiz/i.test(det) ? 'Aun sumando lo que no cotizó' : 'Aun con la cantidad completa';
        s = uno.tachado
          ? `Es ${nombre(uno)}. ${falta}, sigue primera: ${uno.tachado} pasa a ${uno.monto}.`
          : `Es ${nombre(uno)}, con ${uno.monto}. Cada puesto trae su historial y su puntaje.`;
        if (obra?.lota && /nuevo d[ií]a/i.test(uno.nombre)) s += ' Lota le adjudicó esta compra a la misma empresa.';
      } else {
        s = `Recomiendo a ${nombre(uno)}. La más baja era ${nombre(b)}, pero `
          + (b.tachado ? `completa pasa de ${b.tachado} a ${b.monto} y queda ${b.pos}.ª.` : `con tu criterio queda ${b.pos}.ª.`);
      }
      /* Si quedan decisiones sin revisar (el aviso del panel) y cabe, lo dice: recomienda con lo que hay. */
      const n = Number((u.txt(u.$('#inicio #adjudicar .aviso-pend b')).match(/\d+/) || [])[0]) || 0;
      const pend = n ? ` Con ${n === 1 ? '1 decisión' : `${n} decisiones`} sin revisar, recomiendo con lo que hay.` : '';
      const fin = ' Adjudicas tú.';
      return (s + pend + fin).length <= MAX ? s + pend + fin : s + fin;
    }

    const recomiendo = {
      titulo: () => {
        const l = rk(), uno = primera(), b = u.masBarata(l);
        if (adjudicada()) return 'Recomendé y ya se adjudicó.';
        if (!l.length) return 'Todavía no tengo ofertas.';
        if (l.length === 1 || !uno) return 'Tengo una sola oferta.';
        return !b || b === uno || b.pos === 1 ? 'Recomiendo la oferta más baja.' : 'No recomiendo la más baja.';
      },
      texto: caso,
      buscar: () => {
        if (adjudicada()) return [u.$('#inicio #adjudicar')];
        const l = rk(), b = u.masBarata(l), hasta = Math.max(1, b && primera() ? b.pos : 1);
        const filas = u.$$('#inicio .rc-rk > li').filter(li => Number(u.txt(li.querySelector('.rc-p'))) <= hasta);
        return [u.$('#inicio #rcT'), u.$('#inicio .rc-caja:not(.rc-lat) .rc-c > .rv-det'), ...filas];
      }
    };

    return [hola, recomiendo];
  }
};
