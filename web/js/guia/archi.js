/* Archi se presenta en el tutorial (contrato en web/js/guia/LEEME.md). Guion PROVISORIO de la base: lo reescribe el
   dueño de Archi. */
export default {
  id: 'archi',
  pasos: ({ h, util: u }) => [{
    titulo: 'Hola, soy Archi.',
    texto: h && u.readjudicadas(h).n
      ? 'Miro el historial de cada oferente. Lo saco de las adjudicaciones públicas de Mercado Público y de tus contratos anteriores.'
      : 'Recuerdo cómo le fue antes a cada oferente. Lo saco de tus contratos anteriores y de los datos públicos de Mercado Público.'
  }]
};
