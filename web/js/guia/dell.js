/* Dell se presenta en el tutorial (contrato en web/js/guia/LEEME.md).

   Dell no tiene pendientes (no presenta hallazgos: los pondera), así que habla siempre en la recomendación
   (?obra=…&etapa=recomendacion), en un solo globo: «Hola, soy Dell.», qué hace y de dónde lo saca (lo que encontraron
   los otros cuatro y el criterio que elige la persona), el caso que se ve con las cifras del ranking y que adjudica la
   persona. Ilumina la recomendación, el resumen y la fila de la que recomienda (o hasta la de la más barata, si no
   quedó primera). Todo lo que dice lo lee de la pantalla. Si alguna vez lo ponen en la ficha, se presenta desde su
   tarjeta. */

const MAX = 300;   // largo máximo de un globo
const cabe = (...xs) => xs.find(x => x && x.length <= MAX) || xs.at(-1);

export default {
  id: 'dell',
  pasos: ({ pag, obra, util: u }) => {
    const otros = u.lista(['uni', 'compi', 'billi', 'archi'].map(id => u.quien(id).nombre));
    const rk = () => u.ranking().filter(o => o.nombre);
    const primera = () => rk().find(o => o.pos === 1) || null;
    const nombre = o => u.sinPunto(o?.nombre);
    const hola = `Hola, soy Dell. Junto lo que encontraron ${otros} y ordeno las ofertas con tu criterio.`;

    if (pag !== 'recomendacion') return [{
      titulo: 'Pondero y recomiendo.',
      texto: `${hola.slice(0, -1)} y te digo cuál conviene. Adjudicas tú.`,
      buscar: () => [u.$('#inicio #ap-dell')]
    }];

    /* La obra ya adjudicada: lo que dice el panel, en su primera frase («Adjudicado a X, a nombre de Y»). */
    const adjudicada = () => u.txt(u.$('#inicio #adjudicar .fm-resp.fm-ok')).split('. ')[0];

    /* Qué recomienda y por qué, con las cifras de la fila; termina en que adjudica la persona. */
    function caso() {
      const l = rk(), uno = primera();
      const hecho = adjudicada();
      if (hecho) return cabe(`${hola} ${u.cita(hecho)}. Yo solo recomendé: adjudicó una persona.`, `${hola} Yo solo recomendé: adjudicó una persona.`);
      if (!l.length) return `${hola} Cuando lleguen las ofertas, aquí ves cuál recomiendo y por qué. Adjudicas tú.`;
      if (l.length === 1 || !uno) return `${hola} Por ahora solo cotizó ${nombre(uno || l[0])}: no tengo con quién compararla. Si te basta, la adjudicas tú.`;
      const b = u.masBarata(l);
      const det = u.txt(u.$('#inicio .rc-caja:not(.rc-lat) .rc-c > .rv-det'));
      const lota = obra?.lota && /nuevo d[ií]a/i.test(uno.nombre) ? ' Lota le adjudicó a la misma empresa.' : '';
      let ss;
      if (!b || b === uno || b.pos === 1) {
        const falta = /no cotiz/i.test(det) ? 'aun sumando lo que no cotizó' : 'aun con la cantidad completa';
        ss = uno.tachado
          ? [`Aquí recomiendo a ${nombre(uno)}: ${falta}, es la más baja, con ${uno.monto}.${lota}`,
            `Aquí recomiendo a ${nombre(uno)}: ${falta}, es la más baja.${lota}`,
            `Aquí recomiendo a ${nombre(uno)}: ${falta}, es la más baja.`]
          : [`Aquí recomiendo a ${nombre(uno)}, con ${uno.monto}: es la más baja.${lota}`,
            `Aquí recomiendo a ${nombre(uno)}: es la más baja.`];
      } else {
        const cae = b.tachado ? `completa pasa de ${b.tachado} a ${b.monto} y queda ${b.pos}.ª` : `con tu criterio queda ${b.pos}.ª`;
        ss = [`Aquí recomiendo a ${nombre(uno)}. La más baja era ${nombre(b)}, pero ${cae}.`,
          `Aquí recomiendo a ${nombre(uno)}: la más baja, ${nombre(b)}, queda ${b.pos}.ª.`];
      }
      return cabe(...ss.map(s => `${hola} ${s} Adjudicas tú.`));
    }

    return [{
      titulo: 'Pondero y recomiendo.',
      texto: caso,
      buscar: () => {
        if (adjudicada()) return [u.$('#inicio #adjudicar')];
        const l = rk(), b = u.masBarata(l), hasta = Math.max(1, b && primera() ? b.pos : 1);
        const filas = u.$$('#inicio .rc-rk > li').filter(li => Number(u.txt(li.querySelector('.rc-p'))) <= hasta);
        return [u.$('#inicio #rcT'), u.$('#inicio .rc-caja:not(.rc-lat) .rc-c > .rv-det'), ...filas];
      }
    }];
  }
};
