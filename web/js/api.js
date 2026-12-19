/* Capa de datos. El resto del front no sabe si habla con el mock o con la API.
   MOCK = true: lee ./mock/*.json, simula el avance de los pasos y guarda decisiones en memoria.
   MOCK = false: llama a /api/estudio/... (FastAPI).

   Hallazgo: {id, paso, tipo, codigo, oferente, valor, referencia, delta_pct, unidad,
              fuente: {archivo, hoja, fila}, estado}
   Qué son valor / referencia / unidad según el tipo:
     codigo_dudoso          cantidad de la línea / mediana de los demás para ese código / unidad
                            + texto_original, confianza
     cantidad_*             cantidad del oferente / mediana de los demás / unidad
                            + comparacion: [{oferente, cantidad}], diferencia_clp (a su propio P.U.)
     global_sin_desglose    monto del global (CLP) / cantidad que pide el itemizado / unidad del itemizado
     precio_fuera_de_rango  P.U. ofertado / mediana histórica (CLP por unidad) / unidad
                            + pu_ofertado, pu_historico_mediana, contratos_referencia: [..]
     ficha_proveedor        contratos con aumento de obra / contratos anteriores / 'contratos'
                            + contratos: [{obra, aumento_pct, atraso_dias}], ppc, cnc: [..] */

export const MOCK = true;

const BASE = '/api/estudio';

async function http(metodo, ruta, cuerpo) {
  const r = await fetch(BASE + ruta, {
    method: metodo,
    headers: cuerpo ? { 'Content-Type': 'application/json' } : undefined,
    body: cuerpo ? JSON.stringify(cuerpo) : undefined
  });
  if (!r.ok) throw new Error(`${metodo} ${ruta} respondió ${r.status}`);
  return r.status === 204 ? null : r.json();
}

/* ---------- mock ---------- */

const ESPERA_INICIAL = 600, DURACION_PASO = 1300;
const cache = {};
const estado = { inicio: {}, decisiones: {}, adjudicacion: {} };

async function leer(nombre) {
  if (!cache[nombre]) {
    const r = await fetch(`mock/${nombre}.json`);
    if (!r.ok) throw new Error(`No pude leer mock/${nombre}.json (${r.status})`);
    cache[nombre] = await r.json();
  }
  return structuredClone(cache[nombre]);
}

/* Los pasos pasan a «trabajando» y a «listo» de a uno, según el tiempo desde la llegada. */
function pasosSimulados(pasos, id) {
  estado.inicio[id] ??= Date.now();
  const t = Date.now() - estado.inicio[id] - ESPERA_INICIAL;
  const out = {};
  Object.keys(pasos).sort().forEach((p, i) => {
    out[p] = t >= (i + 1) * DURACION_PASO ? 'listo' : t >= i * DURACION_PASO ? 'trabajando' : 'pendiente';
  });
  return out;
}

const mock = {
  async getLicitacion(id) {
    const l = await leer('licitacion');
    return { ...l, id, pasos: pasosSimulados(l.pasos, id) };
  },
  async getHallazgos(id) {
    const hs = await leer('hallazgos');
    const dec = estado.decisiones[id] || {};
    return hs.map(h => ({ ...h, estado: dec[h.id] || h.estado }));
  },
  async decidir(hallazgoId, decision, id) {
    if (decision !== 'confirmar' && decision !== 'descartar') throw new Error(`Decisión desconocida: ${decision}`);
    const hs = await leer('hallazgos');
    const h = hs.find(x => x.id === hallazgoId);
    if (!h) throw new Error(`No existe el hallazgo ${hallazgoId}`);
    (estado.decisiones[id] ??= {})[hallazgoId] = decision === 'confirmar' ? 'confirmada' : 'descartada';
    return { ...h, estado: estado.decisiones[id][hallazgoId] };
  },
  async getRanking(id, preset) {
    const todos = await leer('ranking');
    if (!todos[preset]) throw new Error(`Preset desconocido: ${preset}`);
    return todos[preset];
  },
  async adjudicar(id, oferente) {
    estado.adjudicacion[id] = oferente;
    return { licitacion: id, oferente };
  },
  async reiniciar(id) {
    delete estado.inicio[id];
    delete estado.decisiones[id];
    delete estado.adjudicacion[id];
  }
};

/* ---------- API real ---------- */

const enc = encodeURIComponent;
const real = {
  getLicitacion: id => http('GET', `/licitaciones/${enc(id)}`),
  getHallazgos: id => http('GET', `/licitaciones/${enc(id)}/hallazgos`),
  decidir: (hallazgoId, decision) => http('POST', `/hallazgos/${enc(hallazgoId)}/decision`, { decision }),
  getRanking: (id, preset) => http('GET', `/licitaciones/${enc(id)}/ranking?preset=${enc(preset)}`),
  adjudicar: (id, oferente) => http('POST', `/licitaciones/${enc(id)}/adjudicacion`, { oferente }),
  /* La API no tiene cómo «volver a llegar»: repetir la llegada solo vuelve a mostrar la carga. */
  reiniciar: async () => {}
};

const fuente = MOCK ? mock : real;

export const getLicitacion = id => fuente.getLicitacion(id);
export const getHallazgos = id => fuente.getHallazgos(id);
/* id de la licitación: solo lo usa el mock para guardar la decisión en memoria. */
export const decidir = (hallazgoId, decision, id) => fuente.decidir(hallazgoId, decision, id);
export const getRanking = (id, preset) => fuente.getRanking(id, preset);
export const adjudicar = (id, oferente) => fuente.adjudicar(id, oferente);
export const reiniciar = id => fuente.reiniciar(id);
