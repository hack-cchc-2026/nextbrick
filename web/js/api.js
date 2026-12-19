/* Capa de datos. El resto del front no sabe si habla con la API o con el mock.
   Por defecto llama a /api/estudio/... (FastAPI: estudio/src/nextbrick_estudio/api.py).
   Con ?mock=1 en la URL lee ./mock/*.json (respuestas reales capturadas del backend recién
   reiniciado) y guarda decisiones, adjudicación y sinónimos en memoria. Nunca cae al mock solo.

   Contrato (forma de respuestas.py; el mock tiene exactamente la misma):

   GET  /licitaciones/{id}
     {id, nombre, obra, n_cotizaciones, region, comuna, ficticio,
      pasos: {'02'..'06': 'pendiente'|'trabajando'|'listo'}   hoy el backend procesa síncrono: todo 'listo'
      uf_del_dia: {fecha, valor_clp, fuente: {texto, url}, ficticio},
      cotizaciones: [{oferente, oferente_corto, rut, archivo, recibido_en, hash, n_lineas, lineas_dudosas,
                      neto_ofertado, total_declarado, avisos_lectura}],
      adjudicacion: null | {licitacion, oferente, registrada_en}}

   GET  /licitaciones/{id}/hallazgos  →  [Hallazgo]
     Hallazgo: {id, paso, tipo, codigo, oferente, oferente_corto, partida_nombre,
                valor, referencia, delta_pct, unidad,
                fuente: {archivo, hoja, fila}        origen de la línea
                fuentes: [{texto, url}]              citas de «De dónde lo saqué»
                estado: 'pendiente'|'confirmada'|'descartada', pilar,
                referencia_publica: null | {codigo, unidad, min_uf, mediana_uf, max_uf, n, incluye_proxy, nota,
                                            fuentes: [{region, anio, uf_unidad, documento, url, pagina, proxy}]}}
     Según tipo (valor / referencia / unidad, y extras):
       codigo_dudoso          cantidad de la línea / mediana de los demás en ese código / unidad
                              + texto_original, confianza, sinonimo_aprendido: null | {texto, texto_normalizado,
                                codigo, partida_nombre}
       cantidad_baja|_alta    cantidad del oferente / mediana de los demás / unidad
                              + comparacion: [{oferente, oferente_corto, cantidad, omitio}], diferencia_clp
       omision                null / mediana de los demás / unidad
                              + comparacion (incluye al que omitió: cantidad 0, omitio: true), diferencia_clp
       global_sin_desglose    monto del global (CLP) / cantidad que pide el itemizado / unidad del itemizado
       precio_fuera_de_rango  P.U. ofertado / mediana histórica (CLP por unidad) / unidad
                              + pu_ofertado, pu_historico_mediana, contratos_referencia: [obra]
       ficha_proveedor        contratos con aumento / contratos anteriores / 'contratos'  (codigo: null)
                              + rut, ficticio, contratos: [{obra, aumento_pct, atraso_dias, partidas_con_aumento}],
                                ppc, semanas_registradas, cnc: [texto], cnc_detalle, indicadores: [{clave, pilar,
                                puntaje, explicacion, fuente}]

   POST /hallazgos/{hid}/decision {decision: 'confirmar'|'descartar'}  →  el Hallazgo con su nuevo estado
     (en codigo_dudoso confirmado trae sinonimo_aprendido: lo que entró al diccionario)
   POST /licitaciones/{id}/hallazgos/{hid}/consulta  →  borrador, no envía ni cambia nada
     {hallazgo_id, oferente, asunto, cuerpo, generado_por: 'plantilla'|'modelo', cifras_citadas: [..]}
     422 si el tipo no amerita consulta (ficha_proveedor)
   GET  /licitaciones/{id}/ranking?preset=precio|equilibrado|cumplimiento
     {preset, pesos: {criterio: %}, pilares, nota_pilares, sin_datos: [..],
      oferentes: [{oferente, oferente_corto, ofertado, ajustado, puntaje, posicion, posicion_por_precio,
                   posicion_ajustado, historial, sin_historia, por_criterio, por_pilar}]}
   POST /licitaciones/{id}/adjudicacion {oferente}  →  {licitacion, oferente, registrada_en}
   POST /licitaciones/{id}/reiniciar  →  {ok: true}   borra decisiones, adjudicación y sinónimos aprendidos
   GET  /licitaciones/{id}/agente  →  última corrida del agente (404 si no hay); POST …?nueva=1 corre otra (~40 s). Vista: bitacora.js

   Errores: {detail} con 404 (no existe) o 422 (preset, decisión o consulta inválida). */

const params = typeof location !== 'undefined' ? new URLSearchParams(location.search) : new URLSearchParams();
export const MOCK = params.get('mock') === '1';

const BASE = '/api/estudio';

/* Error con mensaje para personas. status: código HTTP (0 si no hubo respuesta). */
export class ErrorApi extends Error {
  constructor(mensaje, status) { super(mensaje); this.name = 'ErrorApi'; this.status = status; }
}

function detalle(cuerpo) {
  const d = cuerpo?.detail;
  if (typeof d === 'string') return d;
  if (Array.isArray(d)) return d.map(x => x?.msg).filter(Boolean).join('; ');
  if (cuerpo?.estado === 'pendiente' && cuerpo.modulo) return `El módulo ${cuerpo.modulo} todavía no está disponible en la API`;
  return null;
}

async function http(metodo, ruta, cuerpo) {
  let r;
  try {
    r = await fetch(BASE + ruta, {
      method: metodo,
      headers: cuerpo ? { 'Content-Type': 'application/json' } : undefined,
      body: cuerpo ? JSON.stringify(cuerpo) : undefined
    });
  } catch (e) {
    throw new ErrorApi(`La API no responde (${e?.message || 'sin conexión'}).`, 0);
  }
  if (!r.ok) {
    let d = null;
    try { d = detalle(await r.json()); } catch { /* cuerpo no JSON */ }
    throw new ErrorApi(d ? `${d}.`.replace(/\.\.$/, '.') : `${metodo} ${ruta} respondió ${r.status}.`, r.status);
  }
  return r.status === 204 ? null : r.json();
}

/* ---------- mock ---------- */

const cache = {};
const estado = { decisiones: {}, adjudicacion: {} };

async function leer(nombre) {
  if (!cache[nombre]) {
    const r = await fetch(`mock/${nombre}.json`);
    if (!r.ok) throw new ErrorApi(`No pude leer mock/${nombre}.json (${r.status}).`, r.status);
    cache[nombre] = await r.json();
  }
  return structuredClone(cache[nombre]);
}

const normalizar = s => String(s).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/\s+/g, ' ').trim();
const sinonimo = h => ({ texto: h.texto_original, texto_normalizado: normalizar(h.texto_original),
  codigo: h.codigo, partida_nombre: h.partida_nombre });

/* El hallazgo como lo devolvería la API después de las decisiones guardadas. */
function conDecision(h, id) {
  const e = estado.decisiones[id]?.[h.id] || h.estado;
  const out = { ...h, estado: e };
  if (h.tipo === 'codigo_dudoso') out.sinonimo_aprendido = e === 'confirmada' && h.codigo ? sinonimo(h) : null;
  return out;
}

async function licitacionMock(id) {
  const l = await leer('licitacion');
  if (id !== l.id) throw new ErrorApi(`No existe la licitación ${id}.`, 404);
  return l;
}

const mock = {
  async getLicitacion(id) {
    const l = await licitacionMock(id);
    return { ...l, adjudicacion: estado.adjudicacion[id] || null };
  },
  async getHallazgos(id) {
    await licitacionMock(id);
    return (await leer('hallazgos')).map(h => conDecision(h, id));
  },
  async decidir(hallazgoId, decision, id) {
    if (decision !== 'confirmar' && decision !== 'descartar')
      throw new ErrorApi("Input should be 'confirmar' or 'descartar'.", 422);
    const h = (await leer('hallazgos')).find(x => x.id === hallazgoId);
    if (!h) throw new ErrorApi(`No existe el hallazgo ${hallazgoId}.`, 404);
    (estado.decisiones[id] ??= {})[hallazgoId] = decision === 'confirmar' ? 'confirmada' : 'descartada';
    return conDecision(h, id);
  },
  async consulta(id, hallazgoId) {
    await licitacionMock(id);
    const h = (await leer('hallazgos')).find(x => x.id === hallazgoId);
    if (!h) throw new ErrorApi(`No existe el hallazgo ${hallazgoId} en ${id}.`, 404);
    const c = (await leer('consultas'))[hallazgoId];
    if (!c) throw new ErrorApi(`El hallazgo ${hallazgoId} (${h.tipo}) no amerita consulta al oferente.`, 422);
    return c;
  },
  /* El ranking del mock es el capturado sin decisiones: no recalcula al descartar cantidades. */
  async getRanking(id, preset) {
    await licitacionMock(id);
    const todos = await leer('ranking');
    if (!todos[preset]) throw new ErrorApi(`Preset desconocido: ${preset}. Usa uno de ${Object.keys(todos).join(', ')}.`, 422);
    return todos[preset];
  },
  async adjudicar(id, oferente) {
    const l = await licitacionMock(id);
    if (!l.cotizaciones.some(c => c.oferente === oferente)) throw new ErrorApi(`${oferente} no cotizó en ${id}.`, 404);
    estado.adjudicacion[id] = { licitacion: id, oferente, registrada_en: new Date().toISOString().slice(0, 19) + '+00:00' };
    return { ...estado.adjudicacion[id] };
  },
  async reiniciar(id) {
    await licitacionMock(id);
    delete estado.decisiones[id];
    delete estado.adjudicacion[id];
    return { ok: true };
  },
  async agente(id) { await licitacionMock(id); return leer('agente'); },
  async correrAgente(id) { await new Promise(ok => setTimeout(ok, 1500)); return { ...(await mock.agente(id)), desde_cache: false }; }
};

/* ---------- API real ---------- */

const enc = encodeURIComponent;
const real = {
  getLicitacion: id => http('GET', `/licitaciones/${enc(id)}`),
  getHallazgos: id => http('GET', `/licitaciones/${enc(id)}/hallazgos`),
  decidir: (hallazgoId, decision) => http('POST', `/hallazgos/${enc(hallazgoId)}/decision`, { decision }),
  consulta: (id, hallazgoId) => http('POST', `/licitaciones/${enc(id)}/hallazgos/${enc(hallazgoId)}/consulta`),
  getRanking: (id, preset) => http('GET', `/licitaciones/${enc(id)}/ranking?preset=${enc(preset)}`),
  adjudicar: (id, oferente) => http('POST', `/licitaciones/${enc(id)}/adjudicacion`, { oferente }),
  reiniciar: id => http('POST', `/licitaciones/${enc(id)}/reiniciar`),
  agente: id => http('GET', `/licitaciones/${enc(id)}/agente`),
  correrAgente: id => http('POST', `/licitaciones/${enc(id)}/agente?nueva=1`)
};

const fuente = MOCK ? mock : real;

export const getLicitacion = id => fuente.getLicitacion(id);
export const getHallazgos = id => fuente.getHallazgos(id);
/* id de la licitación: la API no lo necesita (el id del hallazgo basta); el mock lo usa para guardar. */
export const decidir = (hallazgoId, decision, id) => fuente.decidir(hallazgoId, decision, id);
export const consulta = (id, hallazgoId) => fuente.consulta(id, hallazgoId);
export const getRanking = (id, preset) => fuente.getRanking(id, preset);
export const adjudicar = (id, oferente) => fuente.adjudicar(id, oferente);
export const reiniciar = id => fuente.reiniciar(id);
export const agente = id => fuente.agente(id);
export const correrAgente = id => fuente.correrAgente(id);
