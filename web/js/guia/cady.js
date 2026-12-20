/* Cady se presenta en el tutorial (contrato en web/js/guia/LEEME.md). Guion PROVISORIO de la base: lo reescribe el
   dueño de Cady. */
export default {
  id: 'cady',
  pasos: ({ util: u }) => [{
    titulo: 'Hola, soy Cady.',
    texto: () => u.$('#inicio .lt-plano')
      ? 'Pongo la vivienda del proyecto en su lote y reviso la norma. Lo saco del plan regulador, la OGUC y la aprobación Minvu, y te dejo el plano en DXF para AutoCAD.'
      : 'Tomo el detalle constructivo de un edificio y propongo alternativas más económicas o más ecológicas. Lo saco de los planos del proyecto y de fuentes públicas (Minvu, Diario Oficial), y lo abro en AutoCAD. Aquí, dos edificios de demostración.'
  }]
};
