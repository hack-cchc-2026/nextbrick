/* Cady se presenta en el tutorial (contrato en web/js/guia/LEEME.md). Habla en la página del lote (?etapa=lote) y
   nunca tiene pendientes: un solo globo con «Hola, soy Cady.», qué hace y de dónde lo saca, y lo que la página muestra
   en esta obra, leído al pintarse:
   - sin vivienda, con los edificios de demostración (la compra de materiales de Lota): el detalle constructivo;
   - sin vivienda y sin demostración (modo ejemplo): por qué no hay nada que revisar;
   - con vivienda, sin adjudicar: lo que hará después de adjudicar;
   - con vivienda adjudicada: el veredicto y el plano;
   - si no pudo buscar el lote: lo dice.
   Cierra diciendo que decide la persona. Si alguna vez la base la pone en la ficha, se presenta desde su tarjeta. */

const NUMEROS = ['', 'un', 'dos', 'tres', 'cuatro'];
const HOLA = 'Hola, soy Cady. Pongo la vivienda en su lote y reviso la norma, y en un edificio propongo alternativas para su detalle constructivo, con su fuente.';

export default {
  id: 'cady',
  pasos: ({ pag, obra, util: u }) => {
    if (pag !== 'lote') return [{ titulo: 'Dibujo y verifico.', texto: `${HOLA} La elección es tuya.`, buscar: () => [u.$('#inicio #ap-cady')] }];

    const h1 = () => u.$('#inicio .rc-c > h1');
    const det = () => u.$('#inicio .rc-c > h1 + .rv-det');
    const demos = () => u.$('#inicio .lt-demos');
    const plano = () => u.$('#inicio .lt-plano');
    /* Lo que la página dice de esta obra, por lo que se ve. */
    const caso = () => demos() ? 'demos' : plano() ? 'plano'
      : /no hay una vivienda/i.test(u.txt(h1())) ? 'sin' : /espero la adjudicaci/i.test(u.txt(h1())) ? 'espera' : 'error';
    const esta = obra?.material ? 'Esta compra' : 'Esta licitación';

    return [{
      titulo: 'Dibujo y verifico.',
      texto: () => {
        const c = caso();
        if (c === 'demos') {
          const n = u.$$('#inicio .lt-demos > li').length;
          const cuales = n === 1 ? 'un edificio de demostración' : `${NUMEROS[n] || n} edificios de demostración`;
          return `${HOLA} ${esta} no trae vivienda: mira ${cuales}. La elección es tuya.`;
        }
        if (c === 'sin') return `${HOLA} ${esta} no trae vivienda ni lote, y no invento uno. Qué comprar lo decides tú.`;
        if (c === 'espera') return `${HOLA} Cuando adjudiques, reviso qué le pide el lote a la vivienda y te marco lo que falta. Qué hacer lo decides tú.`;
        if (c === 'plano') return `${HOLA} Arriba te digo si cabe; abajo va el plano, con lo que no cumple. Qué hacer lo decides tú.`;
        return `${HOLA} No pude buscar el lote de esta obra. Cuando lo tenga, te digo si la vivienda cabe; lo que se haga lo decides tú.`;
      },
      buscar: () => ({
        demos: [u.$('#inicio .rc-c > h2.lt-h2'), demos()],
        sin: [h1(), det()],
        espera: [h1(), det()],
        plano: [h1(), plano()],
        error: [h1()]
      })[caso()]
    }];
  }
};
