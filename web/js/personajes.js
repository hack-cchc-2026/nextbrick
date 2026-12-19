/* La cuadrilla: los 5 integrantes. Los dibujos son provisorios y viven solo aquí:
   para cambiarlos basta con reemplazar DIBUJO (o la función svg). */

const OJOS = (a, b, y, p = '#101014') =>
  `<circle cx="${a}" cy="${y}" r="7.5" fill="#fff"/><circle cx="${b}" cy="${y}" r="7.5" fill="#fff"/>` +
  `<circle cx="${a + 1.5}" cy="${y + 1}" r="3.6" fill="${p}"/><circle cx="${b + 1.5}" cy="${y + 1}" r="3.6" fill="${p}"/>`;
const BOCA = (x, y, c = '#101014') =>
  `<path d="M${x - 8} ${y}q8 7 16 0" fill="none" stroke="${c}" stroke-width="3.2" stroke-linecap="round"/>`;

const DIBUJO = {
  plomada: c => `<path d="M50 3v10" stroke="#101014" stroke-width="3" stroke-linecap="round"/><path d="M50 97C32 72 14 56 14 40a36 30 0 0 1 72 0c0 16-18 32-36 57z" fill="${c}"/>${OJOS(38, 62, 40)}${BOCA(50, 54)}`,
  huincha: c => `<rect x="82" y="58" width="16" height="12" rx="3" fill="#fff" stroke="#101014" stroke-width="2.5"/><rect x="10" y="14" width="76" height="72" rx="27" fill="${c}"/>${OJOS(36, 60, 42)}${BOCA(48, 58)}`,
  boleta: c => `<path d="M14 18a8 8 0 0 1 8-8h56a8 8 0 0 1 8 8v72l-9-8-9 8-9-8-9 8-9-8-9 8-9-8-9 8z" fill="${c}"/>${OJOS(38, 62, 36)}${BOCA(50, 50)}<path d="M34 66h32" stroke="#101014" stroke-width="3" stroke-linecap="round" opacity=".35"/>`,
  libro: c => `<rect x="14" y="8" width="72" height="84" rx="13" fill="${c}"/><path d="M14 21a13 13 0 0 1 13-13h3v84h-3a13 13 0 0 1-13-13z" fill="#101014" opacity=".28"/><path d="M66 8v22l7-6 7 6V8z" fill="#fff"/>${OJOS(46, 68, 48)}${BOCA(57, 62)}`,
  nivel: c => `<rect x="2" y="30" width="96" height="42" rx="21" fill="${c}"/><rect x="36" y="38" width="28" height="15" rx="7.5" fill="#C9F26B"/><circle cx="50" cy="45.5" r="4.2" fill="#101014"/>${OJOS(18, 82, 46)}${BOCA(50, 62, '#fff')}`
};

/* pasos: qué pasos del estudio atiende (para la escena de carga).
   tipos: qué tipos de hallazgo del paso 04 son suyos (huincha y boleta comparten paso). */
export const CUADRILLA = [
  { id: 'plomada', nombre: 'Plomada', rol: 'Ordena y codifica', color: '#FF5A36', fondo: '#FFE1D7',
    pasos: ['02', '03'], tipos: null, haciendo: 'Ordenando las líneas',
    mira: 'Las cotizaciones tal como llegan (Excel y CSV) y el itemizado del estudio.',
    fuente: 'El diccionario de partidas NextBrick, que crece con cada corrección.',
    avisa: 'Cuando no reconoce una partida con seguridad. La asume, sigue y te pide confirmarla.' },
  { id: 'huincha', nombre: 'Huincha', rol: 'Compara cantidades', color: '#F2A900', fondo: '#FFEFBF',
    pasos: ['04'], tipos: ['cantidad_baja', 'cantidad_alta', 'global_sin_desglose', 'omision'], haciendo: 'Midiendo contra los demás',
    mira: 'La cantidad de cada partida en los 5 oferentes.',
    fuente: 'Las mismas cotizaciones. No necesita historia: sirve desde la primera licitación.',
    avisa: 'Cuando una cantidad se sale del rango de las demás o una partida viene en global.' },
  { id: 'boleta', nombre: 'Boleta', rol: 'Compara precios', color: '#149E5C', fondo: '#D5F3E3',
    pasos: ['04'], tipos: ['precio_fuera_de_rango'], haciendo: 'Revisando lo ya pagado',
    mira: 'Cada precio unitario ofertado.',
    fuente: 'Lo que la empresa pagó en contratos anteriores, llevado a UF de hoy.',
    avisa: 'Cuando un precio se sale de la historia. Si una partida no tiene historia, lo dice y no estima.' },
  { id: 'libro', nombre: 'Libro', rol: 'Recuerda al proveedor', color: '#2F6BFF', fondo: '#DCE6FF',
    pasos: ['05'], tipos: null, haciendo: 'Buscando contratos anteriores',
    mira: 'Quién está ofertando.',
    fuente: 'El cierre de contratos anteriores: aumentos de obra y atrasos.',
    avisa: 'Cuando el historial del proveedor cambia la lectura de su oferta.' },
  { id: 'nivel', nombre: 'Nivel', rol: 'Pondera y recomienda', color: '#101014', fondo: '#EDECE6',
    pasos: ['06'], tipos: null, haciendo: 'Ponderando con tu criterio',
    mira: 'Lo que encontraron los otros cuatro.',
    fuente: 'Los criterios que el mandante fijó para esta obra.',
    avisa: 'Siempre: entrega la recomendación explicada. Nunca adjudica.' }
];

export const NEUTRO = { color: '#101014', fondo: '#F2F1EC' };

export const integrante = id => CUADRILLA.find(c => c.id === id);

/* Qué integrante presenta un hallazgo: por paso y, si el paso es compartido, por tipo. */
export function integranteDe(h) {
  const candidatos = CUADRILLA.filter(c => c.pasos.includes(h.paso));
  return candidatos.find(c => c.tipos && c.tipos.includes(h.tipo))
    || candidatos.find(c => !c.tipos)
    || candidatos[0]
    || null;
}

export function svg(id, attrs = '') {
  const c = integrante(id);
  return `<svg viewBox="0 0 100 100" aria-hidden="true" ${attrs}>${DIBUJO[id](c.color)}</svg>`;
}
