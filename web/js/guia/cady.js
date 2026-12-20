/* Cady se presenta en el tutorial (contrato en web/js/guia/LEEME.md). Habla en la página del lote (?etapa=lote) y
   nunca tiene pendientes: siempre son dos globos. El primero dice qué hace y de dónde lo saca; el segundo, lo que la
   página muestra en esta obra, leído al pintarse:
   - sin vivienda, con los edificios de demostración (la compra de materiales de Lota): el detalle constructivo;
   - sin vivienda y sin demostración (modo ejemplo): por qué no hay nada que revisar;
   - con vivienda, sin adjudicar: lo que hará después de adjudicar;
   - con vivienda adjudicada: el veredicto y el plano;
   - si no pudo buscar el lote: lo dice.
   Si alguna vez la base la pone en la ficha, se presenta desde su tarjeta con un solo globo. Todos los títulos, en
   primera persona y con punto final; el segundo globo cierra diciendo que decide la persona. */

const NUMEROS = ['', 'un', 'dos', 'tres', 'cuatro'];

export default {
  id: 'cady',
  pasos: ({ pag, obra, util: u }) => {
    const hola = { titulo: 'Dibujo y verifico.',
      texto: 'Hola, soy Cady. Pongo la vivienda en su lote y reviso la norma: plan regulador, OGUC y aprobación Minvu. En un edificio, propongo alternativas para su detalle constructivo, con su fuente, y lo abro en AutoCAD.' };
    if (pag !== 'lote') return [{ ...hola, buscar: () => [u.$('#inicio #ap-cady')] }];

    const h1 = () => u.$('#inicio .rc-c > h1');
    const det = () => u.$('#inicio .rc-c > h1 + .rv-det');
    const demos = () => u.$('#inicio .lt-demos');
    const plano = () => u.$('#inicio .lt-plano');
    /* Lo que la página dice de esta obra, por lo que se ve. */
    const caso = () => demos() ? 'demos' : plano() ? 'plano'
      : /no hay una vivienda/i.test(u.txt(h1())) ? 'sin' : /espero la adjudicaci/i.test(u.txt(h1())) ? 'espera' : 'error';
    const esta = obra?.material ? 'Esta compra' : 'Esta licitación';

    return [{
      ...hola,
      /* Mi cabecera, con mi nombre y mi oficio (el caso de esta obra va en el segundo globo). */
      buscar: () => [u.$('#inicio .rc .rc-banda')]
    }, {
      titulo: () => ({
        demos: 'Aquí no encontré una vivienda.',
        sin: 'Aquí no encontré una vivienda.',
        espera: 'Espero que adjudiques.',
        plano: 'Revisé la vivienda en su lote.',
        error: 'No encontré el lote.'
      })[caso()],
      texto: () => {
        const c = caso();
        if (c === 'demos') {
          const n = u.$$('#inicio .lt-demos > li').length;
          const cuales = n === 1 ? 'un edificio de demostración, ficticio' : `${NUMEROS[n] || n} edificios de demostración, ficticios`;
          return `${esta} no trae vivienda ni lote, y no invento uno. Mientras, mira ${cuales}: para su detalle constructivo te propongo alternativas más económicas o más ecológicas. La elección es tuya.`;
        }
        if (c === 'sin') return `${esta} no trae vivienda ni lote, así que no invento uno ni te muestro uno de ejemplo. Qué comprar lo decides tú.`;
        if (c === 'espera') return 'La licitación adjudica partidas, no la vivienda. Cuando adjudiques con Dell, reviso qué le pide el lote: fundación, aislación o conexión sanitaria. Te marco lo que falta; qué hacer es tu decisión.';
        if (c === 'plano') return 'Arriba te digo si cabe, y abajo va el plano, en planta o en 3D. Más abajo, lo que no cumple con su norma y lo que le falta a la vivienda. Qué hacer con eso lo decides tú.';
        return 'No pude buscar el lote de esta obra. Cuando lo tenga, te digo si la vivienda cabe y qué le falta; lo que se haga lo decides tú.';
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
