/* Cady (pasos 07–10): lo que dice del lote, como HTML. Funciones puras: el estado vive en inicio.js (K).
   Todo dato pasa por esc(); los enlaces, por enlace() (solo http(s)). Cady informa: no pide decisiones. */


export const REGIMENES = { general: 'Norma general', art_6_2_9: 'Art. 6.2.9' };

const VEREDICTOS = {
  cabe: q => `Revisé ${q} en el lote y cabe.`,
  cabe_con_complementos: q => `Revisé ${q} en el lote: cabe, con complementos.`,
  cabe_sujeto_a_confirmacion: q => `Revisé ${q} en el lote: cabe, pero hay cosas por confirmar.`,
  faltan_datos: q => `Me faltan datos para saber si ${q} cabe en este lote.`,
  no_cabe: q => `Revisé ${q} en el lote y no cabe.`
};

/* La vivienda por su nombre («el «Edificio 5 pisos (20 departamentos)»»), o «la vivienda» si no se sabe cuál es. */
export const laVivienda = vit => vit?.nombre ? `«${vit.nombre}»` : 'la vivienda';

/* El titular en primera persona, con la vivienda elegida; si el motor trae un veredicto nuevo, su propio titular. */
export const titular = (g, vit = null) => VEREDICTOS[g.veredicto]?.(laVivienda(vit)) || String(g.titular || '');

/* Si la vivienda a la vista cabe en el lote, por su semáforo en /inicio (sin semáforo, nada). */
export const CABE = { verde: 'cabe', amarillo: 'cabe con complementos', gris: 'faltan datos', rojo: 'no cabe' };

