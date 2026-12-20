/* Dell se presenta en el tutorial (contrato en web/js/guia/LEEME.md). Guion PROVISORIO de la base: lo reescribe el
   dueño de Dell. */
export default {
  id: 'dell',
  pasos: ({ util: u }) => [{
    titulo: 'Hola, soy Dell.',
    texto: () => {
      const uno = u.ranking().find(o => o.pos === 1)?.nombre;
      return `Ordeno las ofertas y recomiendo una${uno ? `: aquí, ${u.sinPunto(uno)}` : ''}. Lo saco de lo que encontraron Uni, Compi, Billi y Archi, con el criterio que tú eliges. Adjudicas tú.`;
    }
  }]
};
