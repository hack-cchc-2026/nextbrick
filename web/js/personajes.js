/* La cuadrilla: los 6 integrantes. Los dibujos planos de abajo son el respaldo sin WebGL (el 3D vive en
   monos/<id>.js) y viven solo aquí: para cambiarlos basta con reemplazar DIBUJO (o la función svg). */

const T = '#101014', P = '#F7F3E3', CAQUI = '#D9C48A', MADERA = '#8A5A2B';
const OJOS = (a, b, y, p = T) =>
  `<circle cx="${a}" cy="${y}" r="7.5" fill="#fff"/><circle cx="${b}" cy="${y}" r="7.5" fill="#fff"/>` +
  `<circle cx="${a + 1.5}" cy="${y + 1}" r="3.6" fill="${p}"/><circle cx="${b + 1.5}" cy="${y + 1}" r="3.6" fill="${p}"/>`;
const BOCA = (x, y, c = T) =>
  `<path d="M${x - 8} ${y}q8 7 16 0" fill="none" stroke="${c}" stroke-width="3.2" stroke-linecap="round"/>`;
/* Dos patitas que nacen en y0 (bajo el cuerpo, que las tapa) y llegan al suelo con su zapato. */
const PATAS = (y0, a = 40, b = 60) =>
  `<path d="M${a} ${y0}V90M${b} ${y0}V90" stroke="${T}" stroke-width="4.5" stroke-linecap="round"/>` +
  `<ellipse cx="${a + 2}" cy="93" rx="8" ry="4.5" fill="${T}"/><ellipse cx="${b + 2}" cy="93" rx="8" ry="4.5" fill="${T}"/>`;

const DIBUJO = {
  // diccionario gordo con lentes: lomo a la izquierda, cantos de hojas a la derecha
  uni: c => `${PATAS(66)}<rect x="16" y="8" width="68" height="66" rx="10" fill="${c}"/><rect x="16" y="8" width="11" height="66" rx="5" fill="${T}" opacity=".22"/>` +
    `<path d="M77 13h5v56h-5z" fill="${P}"/><rect x="38" y="58" width="28" height="7" rx="3.5" fill="#fff" opacity=".8"/>${OJOS(42, 64, 32)}` +
    `<g fill="none" stroke="${T}" stroke-width="3"><circle cx="42" cy="32" r="11"/><circle cx="64" cy="32" r="11"/><path d="M50 29q3-3 6 0M31 30h-5M75 30h5"/></g>${BOCA(53, 48)}`,
  // balanza de dos platillos sobre un cuerpo de cúpula
  compi: c => `${PATAS(74)}<path d="M50 20v30" stroke="${T}" stroke-width="6"/><path d="M16 22l-8 15M16 22l8 15M84 22l-8 15M84 22l8 15" stroke="${T}" stroke-width="2"/>` +
    `<rect x="12" y="16" width="76" height="6" rx="3" fill="${T}"/><circle cx="50" cy="15" r="5" fill="${c}"/>` +
    `<path d="M5 37h22a11 7 0 0 1-22 0zM73 37h22a11 7 0 0 1-22 0z" fill="${c}"/><path d="M20 80a30 34 0 0 1 60 0z" fill="${c}"/>${OJOS(40, 60, 62)}${BOCA(50, 72)}`,
  // tira de papel impresa que sale de su rollo, con corte en zigzag
  billi: c => `${PATAS(66)}<path d="M18 12a8 8 0 0 1 8-8h48a8 8 0 0 1 8 8v60l-8-6-8 6-8-6-8 6-8-6-8 6-8-6-8 6z" fill="${c}"/>` +
    `<rect x="14" y="2" width="72" height="10" rx="5" fill="${T}" opacity=".3"/>${OJOS(38, 62, 30)}${BOCA(50, 44)}` +
    `<path d="M34 54h32M34 61h20" stroke="${T}" stroke-width="3" stroke-linecap="round" opacity=".35"/>`,
  // arqueólogo: cuerpo redondo, sombrero de explorador y su brocha
  archi: c => `${PATAS(74)}<path d="M80 66l11-22" stroke="${MADERA}" stroke-width="5" stroke-linecap="round"/><path d="M87 45l4-13 7 3-5 12z" fill="${P}" stroke="${T}" stroke-width="1.5"/>` +
    `<ellipse cx="50" cy="56" rx="29" ry="25" fill="${c}"/><path d="M32 34a18 17 0 0 1 36 0z" fill="${CAQUI}"/><rect x="32" y="28" width="36" height="5" fill="${MADERA}"/>` +
    `<ellipse cx="50" cy="35" rx="35" ry="6" fill="${CAQUI}"/>${OJOS(40, 60, 52)}${BOCA(50, 66)}`,
  // martillo de juez con peluca blanca: la cabeza es el cuerpo, el mango sale hacia arriba
  dell: c => `${PATAS(70)}<path d="M54 40L78 8" stroke="${MADERA}" stroke-width="7" stroke-linecap="round"/>` +
    `<rect x="18" y="36" width="64" height="36" rx="10" fill="${c}"/><rect x="13" y="33" width="10" height="42" rx="4" fill="#3A3A44"/><rect x="77" y="33" width="10" height="42" rx="4" fill="#3A3A44"/>` +
    `<path d="M24 42a26 17 0 0 1 52 0z" fill="#fff"/><g fill="#fff" stroke="#D8D6CE" stroke-width="1.5"><circle cx="14" cy="44" r="6"/><circle cx="14" cy="55" r="6"/><circle cx="14" cy="66" r="6"/><circle cx="86" cy="44" r="6"/><circle cx="86" cy="55" r="6"/><circle cx="86" cy="66" r="6"/></g>` +
    `${OJOS(39, 61, 53)}${BOCA(50, 63, '#fff')}`,
  // letra A de dibujo técnico, gorda y con su hueco, y el cursor de CAD (cruz con cuadradito lima)
  cady: c => `${PATAS(76, 27, 71)}<path d="M14 78L37 4H63L86 78H65L57 64H43L35 78zM40.5 36H59.5L50 15z" fill="${c}" fill-rule="evenodd" stroke="${c}" stroke-width="6" stroke-linejoin="round"/>` +
    `${OJOS(41, 59, 42)}${BOCA(50, 54, '#fff')}<path d="M64 20H90M77 7V33" stroke="${T}" stroke-width="3" stroke-linecap="round"/><rect x="72" y="15" width="10" height="10" rx="1.5" fill="#C9F26B" stroke="${T}" stroke-width="2.5"/>`,
  // Armando, el guía: un ladrillo de obra con casco amarillo y su huincha de medir
  armando: c => `${PATAS(74)}<path d="M80 52l12-14" stroke="${T}" stroke-width="4" stroke-linecap="round"/>` +
    `<rect x="86" y="26" width="12" height="12" rx="3" fill="#F2C230" stroke="${T}" stroke-width="2"/>` +
    `<rect x="14" y="30" width="72" height="46" rx="8" fill="${c}"/><path d="M14 53h72M38 30v23M62 53v23" stroke="${P}" stroke-width="2.4" opacity=".55"/>` +
    `<path d="M18 31a32 22 0 0 1 64 0z" fill="#F2C230"/><rect x="10" y="27" width="80" height="7" rx="3.5" fill="#F2C230" stroke="${T}" stroke-width="2"/>` +
    `${OJOS(40, 60, 45)}${BOCA(50, 62, '#fff')}`
};

/* pasos: qué pasos del estudio atiende (para la escena de carga).
   tipos: qué tipos de hallazgo del paso 04 son suyos (compi y billi comparten paso). Las condiciones comerciales
   (exclusion, validez_corta, anticipo_alto, plazo_mayor) son de Compi: como sus cantidades, miden cada oferta contra lo
   que pide el estudio y no necesitan historia; Billi es la memoria de precios y Dell no presenta hallazgos (las pondera
   en su ranking). iva_o_moneda es del paso 02: de Uni, que lee cada cotización tal como llega. */
export const CUADRILLA = [
  { id: 'uni', nombre: 'Uni', rol: 'Ordena y codifica', color: '#FF5A36', fondo: '#FFE1D7',
    pasos: ['02', '03'], tipos: null, haciendo: 'Ordenando las líneas',
    mira: 'Las cotizaciones tal como llegan (Excel y CSV) y el itemizado del estudio.',
    fuente: 'El diccionario de partidas de Brickies, que crece con cada corrección.',
    avisa: 'Cuando no reconoce una partida con seguridad: la asume, sigue y te pide confirmarla. También cuando una cotización viene en UF o con IVA y la lleva a pesos netos.' },
  { id: 'compi', nombre: 'Compi', rol: 'Compara cantidades', color: '#F2A900', fondo: '#FFEFBF',
    pasos: ['04'], tipos: ['cantidad_baja', 'cantidad_alta', 'global_sin_desglose', 'omision',
      'exclusion', 'validez_corta', 'anticipo_alto', 'plazo_mayor'], haciendo: 'Midiendo contra los demás',
    mira: 'La cantidad de cada partida en todos los oferentes, y las condiciones de cada oferta: plazo, validez, anticipo y lo que deja fuera.',
    fuente: 'Las mismas cotizaciones y lo que pide el estudio. No necesita historia: sirve desde la primera licitación.',
    avisa: 'Cuando una cantidad se sale del rango de las demás, una partida viene en global o una condición de la oferta se aparta de lo que pide el estudio.' },
  { id: 'billi', nombre: 'Billi', rol: 'Compara precios', color: '#149E5C', fondo: '#D5F3E3',
    pasos: ['04'], tipos: ['precio_fuera_de_rango'], haciendo: 'Revisando lo ya pagado',
    mira: 'Cada precio unitario ofertado.',
    fuente: 'Lo que la empresa pagó en contratos anteriores, llevado a UF de hoy.',
    avisa: 'Cuando un precio se sale de la historia. Si una partida no tiene historia, lo dice y no estima.' },
  { id: 'archi', nombre: 'Archi', rol: 'Recuerda al proveedor', color: '#2F6BFF', fondo: '#DCE6FF',
    pasos: ['05'], tipos: null, haciendo: 'Buscando contratos anteriores',
    mira: 'Quién está ofertando.',
    fuente: 'El cierre de contratos anteriores: aumentos de obra y atrasos.',
    avisa: 'Cuando el historial del proveedor cambia la lectura de su oferta.' },
  { id: 'dell', nombre: 'Dell', rol: 'Pondera y recomienda', color: '#101014', fondo: '#CCCED6',
    pasos: ['06'], tipos: null, haciendo: 'Ponderando con tu criterio',
    mira: 'Lo que encontraron los otros cuatro.',
    fuente: 'Los criterios que el mandante fijó para esta obra.',
    avisa: 'Siempre: entrega la recomendación explicada. Nunca adjudica.' },
  { id: 'cady', nombre: 'Cady', rol: 'Dibuja y verifica el lote', color: '#C8102E', fondo: '#F8D7DC',
    pasos: ['07', '08', '09', '10'], tipos: null, haciendo: 'Revisando la vivienda en su lote',
    mira: 'La vivienda tipo del proyecto y el lote donde se va a construir.',
    fuente: 'El plan regulador de la comuna, la OGUC y la aprobación Minvu de la vivienda.',
    avisa: 'Cuando la vivienda no cabe, cuando el lote pide otro material o complemento (fundación, aislación, conexión sanitaria) o cuando algo hay que confirmarlo con la Dirección de Obras.' }
];

export const NEUTRO = { color: '#101014', fondo: '#F2F1EC' };

/* Armando no es de la cuadrilla: es el guía (js/armando.js). No decide ni tiene pendientes, así que no va en CUADRILLA
   ni en el muelle; vive aquí para tener su color, su dibujo de respaldo y su forma 3D (monos/armando.js). */
export const GUIA = { id: 'armando', nombre: 'Armando', rol: 'Te muestra a los Brickies', color: '#C4502F', fondo: '#F4EFE8' };

export const integrante = id => CUADRILLA.find(c => c.id === id) || (id === GUIA.id ? GUIA : undefined);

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
