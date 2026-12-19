/* Capa de datos. El resto del front no sabe si habla con la API o con el mock.
   Por defecto llama a /api/estudio/... (FastAPI: estudio/src/nextbrick_estudio/api.py) y a /api/cad/...
   (cad/src/nextbrick_cad/api.py). Con ?mock=1 en la URL lee ./mock/*.json (respuestas reales capturadas
   del backend recién reiniciado) y guarda decisiones, adjudicación y sinónimos en memoria. Nunca cae al mock solo.

   Contrato (forma de respuestas.py; el mock tiene exactamente la misma):

   GET  /licitaciones  →  [{id, nombre, obra, region, comuna, ficticio, n_cotizaciones, adjudicada}]
     las que se pueden elegir en la cabecera; el mock trae solo la suya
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
   GET  /licitaciones/{id}/cuadro.xlsx?criterio=precio|equilibrado|cumplimiento  →  descarga del cuadro comparativo
     (hojas Resumen, Partidas y Hallazgos); va en un <a download>. El mock no lo trae (cuadro() da null)
   GET  /licitaciones/{id}/informe.pdf?criterio=…  →  informe de adjudicación en PDF, para firmar (ranking, hallazgos con
     su decisión y bitácora del agente); también en un <a download>, y tampoco está en el mock (informe() da null)
   POST /licitaciones/{id}/adjudicacion {oferente}  →  {licitacion, oferente, registrada_en}
   POST /licitaciones/{id}/reiniciar  →  {ok: true}   borra decisiones, adjudicación y sinónimos aprendidos
   POST /licitaciones/{id}/cotizaciones  multipart: archivo (xlsx, csv o pdf) y oferente (1 a 80 caracteres)
     {oferente, partidas_leidas, reemplazada, avisos_lectura: [texto], hallazgos_nuevos: [Hallazgo],
      corrida_agente: {…como GET /agente}}
     Lee el archivo, lo suma a la licitación (si el oferente ya cotizó, reemplaza su cotización: reemplazada true),
     recalcula los hallazgos sin tocar las decisiones y espera una corrida del agente: ~8 s sin modelo, hasta ~50 s con él.
     La API acepta hasta 5 MB, pero Vercel corta los cuerpos sobre ~4,5 MB: el front no envía archivos de más de 4 MB.
     400 (falta oferente o archivo, formato no admitido), 413 (archivo grande), 422 (no se pudo leer una tabla de
     precios), 429 (más de 3 por minuto por IP). «Repetir la llegada» (POST …/reiniciar) borra lo subido.
   GET  /licitaciones/{id}/agente  →  última corrida del agente (404 si no hay); POST …?nueva=1 corre otra (~40 s). Se muestra en el panel de cada integrante, la pregunta del hallazgo y el párrafo de Dell (app.js + bitacora-frases.js)

   Errores: {detail} con 404 (no existe) o 422 (preset, decisión o consulta inválida).

   Histórico de la empresa (la memoria de Billi y Archi: estudio/src/nextbrick_estudio/historico_api.py). Hoy es de
   demostración (ficticio); la empresa puede cargar el suyo. Es de toda la API, no de una licitación: «Repetir la llegada»
   (POST …/reiniciar) no lo toca. Cargarlo o borrarlo recalcula los hallazgos (p. ej. uno de precio nuevo).

   POST /historico/precios?modo=sumar|reemplazar      multipart: archivo (xlsx o csv, hasta 4 MB)
     {modo, filas_leidas, filas_cargadas, precios_nuevos, n_filas_dudosas,
      filas_dudosas: [{fila, hoja, texto, motivo, codigo_sugerido}]   motivo: texto para personas, puede cambiar
      codigos_nuevos_cubiertos: [{codigo, region, partida_nombre, registros}]   los que ahora alcanzan historia suficiente
      uf_aproximada, uf_usada: {valor_clp, fecha, ficticio}}
     sumar agrega sin duplicar; reemplazar deja solo este archivo (sin la demo ni lo cargado antes)
   POST /historico/proveedores?modo=sumar|reemplazar  multipart: archivo
     {modo, filas_leidas, filas_cargadas, n_filas_dudosas, filas_dudosas, proveedores: [{rut, nombre, contratos, ppc, nuevo}]}
   GET  /historico
     {persistencia, min_registros_historia,
      precios: {modo, demo, cargados, vigentes, uf_aproximada,
                por_codigo_region: [{codigo, region, partida_nombre, demo, cargados, total, suficiente}]},
      proveedores: {modo, demo, cargados, lista: [{rut, nombre, contratos, ppc, origen: demo | cargado | demo+cargado}]}}
   DELETE /historico/cargado  →  {ok, precios_borrados, proveedores_borrados}   vuelve a la demo
     Errores: 400 (modo, archivo o encabezados), 413, 422 (ilegible; si ninguna fila sirvió, detail es un objeto
     {mensaje, filas_leidas, filas_dudosas}: llega en ErrorApi.datos), 429 (más de 5 escrituras por minuto), 503.

   Cady, pasos 07–10 (contrato completo y un ejemplo por ruta en cad/ejemplos/LEEME.md):

   GET  /api/cad/vit    →  [{id, nombre, fabricante, pisos, altura_total_m, unidades, huella_m, ficticio}]
   GET  /api/cad/lotes  →  [{id, nombre, comuna, zona, ficticio, historia}]
   POST /api/cad/verificar {vit, lote, regimen: 'ambos', svg: false, isometrico: false}
     {vit, lote, veredictos: {general, art_6_2_9}, comparacion,
      general | art_6_2_9: {regimen, comuna, zona, veredicto, titular,
        veredicto: cabe | cabe_con_complementos | cabe_sujeto_a_confirmacion | faltan_datos | no_cabe
        chequeos: [{id, titulo, frase, estado, valor, limite, unidad, fuente: {texto, url}}]
          estado: cumple | no_cumple | requiere_complemento | sin_dato | por_confirmar
        condiciones_regimen (solo art. 6.2.9): [{texto, frase, estado, valor, limite, unidad, fuente}]
        no_aplican (solo art. 6.2.9): [{titulo, motivo}]
        fichas: [{titulo, motivo: [texto], costo_minimo_uf, combinacion_mas_barata: [id], alternativas: [{id, titulo}]}]
        costo_complementos_uf, precios_ficticios, etiqueta_precios, origen_lote: {tipo, etiqueta}}}
     Sin svg la respuesta baja de ~210 KB a ~38 KB: el plano se pide aparte, como imagen.
   GET  /api/cad/svg?vit=&lote=&regimen=&vista=planta|isometrica  →  image/svg+xml (va en un <img>)
   GET  /api/cad/dxf?vit=&lote=&regimen=  →  descarga del DXF

   Errores: {detail} con 404 (VIT o lote desconocido), 422 (régimen inválido) o 500 (datos mal formados).
   Si el módulo no cargó, toda ruta /api/cad responde 503 {estado: 'pendiente', modulo: 'cad'}.
   El mock de cad (mock/cad/) tiene la misma forma, recortada a lo que usa la escena, y solo un lote. */

const params = typeof location !== 'undefined' ? new URLSearchParams(location.search) : new URLSearchParams();
export const MOCK = params.get('mock') === '1';

/* Error con mensaje para personas. status: código HTTP (0 si no hubo respuesta).
   detalle: el detail que mandó el backend (null si la respuesta no lo traía, p. ej. un 413 de Vercel).
   datos: el detail cuando es un objeto (p. ej. {mensaje, filas_dudosas} al cargar un histórico sin filas válidas). */
export class ErrorApi extends Error {
  constructor(mensaje, status, detalle = null, datos = null) { super(mensaje); this.name = 'ErrorApi'; this.status = status; this.detalle = detalle; this.datos = datos; }
}

function detalle(cuerpo) {
  const d = cuerpo?.detail;
  if (typeof d === 'string') return d;
  if (Array.isArray(d)) return d.map(x => x?.msg).filter(Boolean).join('; ');
  if (typeof d?.mensaje === 'string') return d.mensaje;
  if (cuerpo?.estado === 'pendiente' && cuerpo.modulo) return `El módulo ${cuerpo.modulo} todavía no está disponible en la API`;
  return null;
}

/* cuerpo: un objeto (va como JSON) o un FormData (multipart: el navegador pone el Content-Type con su boundary). */
async function http(metodo, ruta, cuerpo) {
  const form = cuerpo instanceof FormData;
  let r;
  try {
    r = await fetch(ruta, {
      method: metodo,
      headers: cuerpo && !form ? { 'Content-Type': 'application/json' } : undefined,
      body: form ? cuerpo : cuerpo ? JSON.stringify(cuerpo) : undefined
    });
  } catch (e) {
    throw new ErrorApi(`La API no responde (${e?.message || 'sin conexión'}).`, 0);
  }
  if (!r.ok) {
    let d = null, datos = null;
    try {
      const c = await r.json();
      d = detalle(c);
      if (c?.detail && typeof c.detail === 'object' && !Array.isArray(c.detail)) datos = c.detail;
    } catch { /* cuerpo no JSON */ }
    throw new ErrorApi(d ? `${d}.`.replace(/\.\.$/, '.') : `${metodo} ${ruta} respondió ${r.status}.`, r.status, d, datos);
  }
  return r.status === 204 ? null : r.json();
}
const estudio = (metodo, ruta, cuerpo) => http(metodo, '/api/estudio' + ruta, cuerpo);
const cad = (metodo, ruta, cuerpo) => http(metodo, '/api/cad' + ruta, cuerpo);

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
  async licitaciones() {
    const { id, nombre, obra, region, comuna, ficticio, n_cotizaciones } = await leer('licitacion');
    return [{ id, nombre, obra, region, comuna, ficticio, n_cotizaciones, adjudicada: !!estado.adjudicacion[id] }];
  },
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
  cuadro: () => null,
  informe: () => null,
  async adjudicar(id, oferente) {
    const l = await licitacionMock(id);
    if (!l.cotizaciones.some(c => c.oferente === oferente)) throw new ErrorApi(`${oferente} no cotizó en ${id}.`, 404);
    estado.adjudicacion[id] = { licitacion: id, oferente, registrada_en: new Date().toISOString().slice(0, 19) + '+00:00' };
    return { ...estado.adjudicacion[id] };
  },
  async subirCotizacion(id) {
    await licitacionMock(id);
    throw new ErrorApi('En modo ejemplo no se pueden subir cotizaciones: eso necesita la API.', 404);
  },
  async reiniciar(id) {
    await licitacionMock(id);
    delete estado.decisiones[id];
    delete estado.adjudicacion[id];
    return { ok: true };
  },
  cadVit: () => leer('cad/vit'),
  cadLotes: () => leer('cad/lotes'),
  async verificar(vit, lote) {
    const r = await leer('cad/verificar');
    if (lote !== r.lote) throw new ErrorApi(`En modo ejemplo solo está El Quisco (${r.lote}): los demás lotes necesitan la API.`, 404);
    if (vit !== r.vit) throw new ErrorApi(`En modo ejemplo solo está la VIT ${r.vit}.`, 404);
    return r;
  },
  plano: (vit, lote, regimen, vista) => `mock/cad/${vista}-${regimen}.svg`,
  dxf: () => null,
  async agente(id) { await licitacionMock(id); return leer('agente'); },
  async correrAgente(id) { await new Promise(ok => setTimeout(ok, 1500)); return { ...(await mock.agente(id)), desde_cache: false }; },
  /* El histórico del mock es el de demostración (GET /historico capturado sin nada cargado): no se carga ni se borra. */
  async cargarHistorico() {
    throw new ErrorApi('En modo ejemplo no se puede cargar el histórico: eso necesita la API.', 404);
  },
  historico: () => leer('historico'),
  borrarHistorico: async () => ({ ok: true, precios_borrados: 0, proveedores_borrados: 0 })
};

/* ---------- API real ---------- */

const enc = encodeURIComponent;
const query = o => new URLSearchParams(o).toString();
const real = {
  licitaciones: () => estudio('GET', '/licitaciones'),
  getLicitacion: id => estudio('GET', `/licitaciones/${enc(id)}`),
  getHallazgos: id => estudio('GET', `/licitaciones/${enc(id)}/hallazgos`),
  decidir: (hallazgoId, decision) => estudio('POST', `/hallazgos/${enc(hallazgoId)}/decision`, { decision }),
  consulta: (id, hallazgoId) => estudio('POST', `/licitaciones/${enc(id)}/hallazgos/${enc(hallazgoId)}/consulta`),
  getRanking: (id, preset) => estudio('GET', `/licitaciones/${enc(id)}/ranking?preset=${enc(preset)}`),
  cuadro: (id, criterio) => `/api/estudio/licitaciones/${enc(id)}/cuadro.xlsx?${query({ criterio })}`,
  informe: (id, criterio) => `/api/estudio/licitaciones/${enc(id)}/informe.pdf?${query({ criterio })}`,
  adjudicar: (id, oferente) => estudio('POST', `/licitaciones/${enc(id)}/adjudicacion`, { oferente }),
  reiniciar: id => estudio('POST', `/licitaciones/${enc(id)}/reiniciar`),
  subirCotizacion(id, archivo, oferente) {
    const f = new FormData();
    f.append('oferente', oferente);
    f.append('archivo', archivo, archivo.name);
    return estudio('POST', `/licitaciones/${enc(id)}/cotizaciones`, f);
  },
  cadVit: () => cad('GET', '/vit'),
  cadLotes: () => cad('GET', '/lotes'),
  verificar: (vit, lote) => cad('POST', '/verificar', { vit, lote, regimen: 'ambos', svg: false, isometrico: false }),
  plano: (vit, lote, regimen, vista) => `/api/cad/svg?${query({ vit, lote, regimen, vista })}`,
  dxf: (vit, lote, regimen) => `/api/cad/dxf?${query({ vit, lote, regimen })}`,
  agente: id => estudio('GET', `/licitaciones/${enc(id)}/agente`),
  correrAgente: id => estudio('POST', `/licitaciones/${enc(id)}/agente?nueva=1`),
  cargarHistorico(tipo, archivo, modo) {
    const f = new FormData();
    f.append('archivo', archivo, archivo.name);
    return estudio('POST', `/historico/${enc(tipo)}?${query({ modo })}`, f);
  },
  historico: () => estudio('GET', '/historico'),
  borrarHistorico: () => estudio('DELETE', '/historico/cargado')
};

const fuente = MOCK ? mock : real;

export const licitaciones = () => fuente.licitaciones();
export const getLicitacion = id => fuente.getLicitacion(id);
export const getHallazgos = id => fuente.getHallazgos(id);
/* id de la licitación: la API no lo necesita (el id del hallazgo basta); el mock lo usa para guardar. */
export const decidir = (hallazgoId, decision, id) => fuente.decidir(hallazgoId, decision, id);
export const consulta = (id, hallazgoId) => fuente.consulta(id, hallazgoId);
export const getRanking = (id, preset) => fuente.getRanking(id, preset);
/* URL del cuadro comparativo en Excel con ese criterio (para un <a download>); null en modo ejemplo. */
export const cuadro = (id, criterio) => fuente.cuadro(id, criterio);
/* URL del informe de adjudicación en PDF con ese criterio; null en modo ejemplo. */
export const informe = (id, criterio) => fuente.informe(id, criterio);
export const adjudicar = (id, oferente) => fuente.adjudicar(id, oferente);
export const reiniciar = id => fuente.reiniciar(id);
/* archivo: un File (el front ya validó extensión y tamaño). Tarda lo que tarda la corrida del agente. */
export const subirCotizacion = (id, archivo, oferente) => fuente.subirCotizacion(id, archivo, oferente);

/* Cady: lo que calcula el motor no cambia mientras corre la demo. Se guarda la promesa de cada pedido (también
   la que va en camino) y se olvida si falla, para que Reintentar vuelva a pedir. Un /verificar por lote trae
   los dos regímenes: cambiar de régimen o volver a un lote no pide nada. */
const memo = new Map();
function recordar(clave, pedir) {
  if (!memo.has(clave)) memo.set(clave, pedir().catch(e => { memo.delete(clave); throw e; }));
  return memo.get(clave);
}
export const cadVit = () => recordar('vit', fuente.cadVit);
export const cadLotes = () => recordar('lotes', fuente.cadLotes);
export const verificar = (vit, lote) => recordar(`verificar|${vit}|${lote}`, () => fuente.verificar(vit, lote));
/* URL del plano (para un <img>) y del DXF; null si no hay (el mock no trae DXF). */
export const plano = (vit, lote, regimen, vista) => fuente.plano(vit, lote, regimen, vista);
export const dxf = (vit, lote, regimen) => fuente.dxf(vit, lote, regimen);
/* Agente: última corrida guardada (no gasta) y corrida nueva (~40 s, gasta llamadas al modelo). */
export const agente = id => fuente.agente(id);
export const correrAgente = id => fuente.correrAgente(id);
/* Histórico de la empresa. tipo: 'precios' (Billi) | 'proveedores' (Archi); modo: 'sumar' | 'reemplazar';
   archivo: un File (el front ya validó extensión y tamaño). historico(): qué hay hoy, demo y cargado.
   borrarHistorico(): vuelve a la demo. En modo ejemplo, cargar avisa que necesita la API. */
export const cargarHistorico = (tipo, archivo, modo) => fuente.cargarHistorico(tipo, archivo, modo);
export const historico = () => fuente.historico();
export const borrarHistorico = () => fuente.borrarHistorico();
