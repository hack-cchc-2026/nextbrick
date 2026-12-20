/* Billi se presenta en el tutorial (contrato en web/js/guia/LEEME.md). Guion PROVISORIO de la base: lo reescribe el
   dueño de Billi. */
export default {
  id: 'billi',
  pasos: ({ h, util: u }) => [{
    titulo: 'Hola, soy Billi.',
    texto: h && u.contraOferentes(h)
      ? 'Comparo cada precio con el de los otros oferentes. Lo saco de las cotizaciones de esta misma compra, porque aquí no hay precios pagados antes.'
      : 'Comparo cada precio con lo que la empresa ya pagó o con el de los otros oferentes. Lo saco de tus contratos anteriores y de las cotizaciones de esta obra.'
  }]
};
