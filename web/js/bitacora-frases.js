/* Lo que hizo el agente, contado por cada integrante en primera persona, para los lugares que ya existen:
   el panel «¿De dónde saca esto X?», la frase del hallazgo y el párrafo de Dell (app.js).
   Entra una corrida de GET /licitaciones/{id}/agente (forma en api.js); sale texto plano:
   quien lo inserte en HTML lo escapa con esc(). Nada de aquí decide: solo cuenta.
   Al final, lo de la escena «Lo que hice solo» (bitacora.js): la corrida entera por integrante y las revisiones guardadas. */

import { num, palabra, lista } from './frases.js';

const plural = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;
const de = (pasos, herramienta) => pasos.filter(p => p.herramienta === herramienta);
const res = p => p?.resultado || {};

export const pasosDe = (corrida, cid) => (corrida?.pasos || []).filter(p => p.personaje === cid);

/* «ninguna cuadra», «una cuadra», «3 cuadran». */
const cuantasCuadran = n => !n ? 'ninguna cuadra' : n === 1 ? 'una cuadra' : `${n} cuadran`;

function leer(pasos) {
  const ps = de(pasos, 'leer_cotizacion');
  if (!ps.length) return [];
  const cuadran = ps.filter(p => res(p).cuadra).length;
  const out = [ps.length === 1 ? `Leí una cotización: ${cuadran ? 'cuadra' : 'no cuadra'} con su total.`
    : cuadran === ps.length ? `Leí las ${ps.length} cotizaciones: todas cuadran con su total.`
    : `Leí ${plural(ps.length, 'cotización', 'cotizaciones')}: ${cuantasCuadran(cuadran)} con su total.`];
  const dudosa = ps.flatMap(p => (res(p).lineas_dudosas || []).map(l => ({ ...l, oferente: res(p).oferente })))[0];
  if (dudosa) out.push(`En ${dudosa.oferente} no reconocí «${dudosa.texto_original}» con seguridad.`);
  return out;
}

function comparar(pasos) {
  const ps = de(pasos, 'comparar_con_oferentes');
  if (!ps.length) return [];
  const alertas = ps.flatMap(p => (res(p).alertas || []).map(a => ({ ...a, oferente: res(p).oferente || p.argumentos?.oferente })));
  const uno = ps.length === 1 && (res(ps[0]).oferente || ps[0].argumentos?.oferente);   // una cotización nueva: ella contra las demás
  const out = [`${uno ? `Comparé a ${uno} con los demás` : `Comparé a los ${ps.length} oferentes entre sí`}: ${plural(alertas.length, 'alerta', 'alertas')}.`];
  const mayor = alertas.filter(a => Number.isFinite(a.delta_pct))
    .sort((a, b) => Math.abs(b.delta_pct) - Math.abs(a.delta_pct))[0];
  if (mayor) out.push(`${mayor.oferente}: ${mayor.partida} está ${num(Math.abs(mayor.delta_pct), 0)} % ${mayor.delta_pct < 0 ? 'bajo' : 'sobre'} la mediana.`);
  return out;
}

function historico(pasos) {
  return de(pasos, 'precio_historico').map(p => {
    const r = res(p);
    if (r.historia_insuficiente || !r.mediana_uf) return `Busqué lo ya pagado por ${r.partida || r.codigo}: no hay historia suficiente, no estimo.`;
    return `Busqué lo ya pagado por ${r.partida || r.codigo}: mediana ${num(r.mediana_uf)} UF/${r.unidad} en ${plural(r.n_registros, 'registro', 'registros')}.`;
  });
}

function fichas(pasos) {
  const ps = de(pasos, 'ficha_proveedor');
  if (!ps.length) return [];
  const out = [`Revisé el historial de ${plural(ps.length, 'proveedor', 'proveedores')}.`];
  ps.map(res).filter(r => (r.contratos || []).some(c => c.aumento_pct > 0)).slice(0, 2).forEach(r => {
    const n = r.contratos.filter(c => c.aumento_pct > 0).length;
    out.push(r.contratos.length === 1 ? `${r.oferente}: su único contrato terminó con aumento de obra.`
      : `${r.oferente}: ${n} de ${r.contratos.length} contratos ${n === 1 ? 'terminó' : 'terminaron'} con aumento de obra.`);
  });
  return out;
}

function ranking(pasos) {
  return de(pasos, 'ranking').map(p => {
    const lider = lideres(p)[0];
    return lider ? `Ordené con el criterio ${res(p).preset}: lidera ${lider.oferente} (${lider.puntaje} pts).` : p.resultado_resumido;
  });
}

const lideres = p => [...(res(p).oferentes || [])].sort((a, b) => a.posicion - b.posicion);

function cierre(pasos) {
  const out = [];
  const borradores = de(pasos, 'redactar_consulta').length;
  if (borradores) out.push(`Dejé ${plural(borradores, 'borrador', 'borradores')} de consulta al oferente, sin enviar.`);
  const preguntas = de(pasos, 'preguntar_a_la_persona').length;
  if (preguntas) out.push(`Te dejé ${plural(preguntas, 'pregunta', 'preguntas')} para confirmar.`);
  if (de(pasos, 'terminar').length) out.push('Cerré la revisión. No adjudico: eso lo decides tú.');
  return out;
}

/* Resumen del integrante: 2 a 4 líneas en primera persona, en el orden del trabajo. */
export function loQueHice(corrida, cid, max = 4) {
  const ps = pasosDe(corrida, cid);
  if (!ps.length) return [];
  const lineas = [
    ...(de(ps, 'listar_cotizaciones').length && !de(ps, 'leer_cotizacion').length ? [`Recibí ${plural(res(de(ps, 'listar_cotizaciones')[0]).cotizaciones?.length || 0, 'cotización', 'cotizaciones')}.`] : []),
    ...leer(ps), ...comparar(ps), ...historico(ps), ...fichas(ps), ...ranking(ps), ...cierre(ps)
  ];
  return (lineas.length ? lineas : ps.map(p => p.resultado_resumido)).slice(0, max);
}

/* Pregunta del agente para un hallazgo puntual (la persona responde con sus botones). */
export const preguntaDe = (corrida, hid) => (corrida?.preguntas || []).find(q => q.hallazgo_id === hid) || null;

/* Recomendación del agente para Dell, solo si el agente ordenó con el mismo criterio que está a la vista. */
export function recomendacionDe(corrida, preset) {
  if (!corrida?.recomendacion) return null;
  const p = (corrida.pasos || []).filter(x => x.herramienta === 'ranking').at(-1);
  const suyo = p ? res(p).preset : null;
  return !suyo || suyo === preset ? corrida.recomendacion : null;
}

/* Quién revisó, sin nombres de proveedor ni de modelo: con inteligencia artificial o en el orden de siempre. */
export function revisadoTxt(c) {
  if (c?.modo !== 'modelo') return 'Revisado por el agente en el orden de siempre, sin inteligencia artificial.';
  return 'Revisado por el agente con inteligencia artificial.';
}

/* ---------- «Lo que hice solo»: la corrida entera, contada por cada integrante (la escena de bitacora.js) ---------- */

/* «una pregunta», «cinco borradores», «12 líneas». art: el artículo del singular ('una' | 'un'). */
const cuenta = (n, uno, varios, art = 'una') => n === 1 ? `${art} ${uno}` : `${n <= 10 ? palabra(n) : num(n)} ${varios}`;
const bien = ps => ps.filter(p => !res(p).error);   // un paso con error no se cuenta: se dice aparte
const ETIQUETA = { exclusion: 'una exclusión', validez_corta: 'validez corta', anticipo_alto: 'anticipo alto', plazo_mayor: 'plazo mayor' };
const CANTIDAD = ['cantidad_baja', 'cantidad_alta'];
/* «Cañería PVC 110 mm» → «cañería PVC 110 mm» dentro de una frase (respeta siglas). */
const minus = t => t && !/^.[A-ZÁÉÍÓÚÑ]/.test(t) ? t.charAt(0).toLowerCase() + t.slice(1) : t || '';

function uniTodo(ps, ctx) {
  const out = [], leidas = de(ps, 'leer_cotizacion').map(res), lista0 = res(de(ps, 'listar_cotizaciones')[0]);
  if (leidas.length === 1) {
    const r = leidas[0], n = r.n_lineas || 0, d = (r.lineas_dudosas || []).length;
    out.push(`Leí ${plural(n, 'línea', 'líneas')} de ${r.oferente} y ${d ? `reconocí ${num(n - d)}` : n === 1 ? 'la reconocí' : 'las reconocí todas'}.`
      + ({ true: ' Su total cuadra.', false: ' Su total no cuadra con lo que declara.' }[r.cuadra] ?? ' No trae un total para comparar.'));
  } else if (leidas.length) {
    const cuadran = leidas.filter(r => r.cuadra).length, d = leidas.reduce((s, r) => s + (r.lineas_dudosas || []).length, 0);
    out.push(`Leí las ${palabra(leidas.length)} cotizaciones: ${cuadran === leidas.length ? 'todas cuadran' : cuantasCuadran(cuadran)} con su total.`
      + (d ? ` No reconocí ${cuenta(d, 'línea', 'líneas')}.` : ''));
  } else if (lista0.cotizaciones) out.push(`Miré quién cotizó: ${cuenta(lista0.cotizaciones.length, 'cotización', 'cotizaciones')}.`);
  const ciclo = lista0.ciclo || {}, faltan = (ciclo.faltan || []).map(f => f.nombre);
  if (faltan.length) out.push(`Todavía no ${faltan.length === 1 ? 'cotiza' : 'cotizan'} ${lista(faltan)}; ${ciclo.estado === 'vencida' ? 'el plazo ya venció'
    : ciclo.dias_para_cierre === 0 ? 'la licitación cierra hoy' : ciclo.dias_para_cierre != null ? `la licitación cierra en ${plural(ciclo.dias_para_cierre, 'día', 'días')}` : 'la licitación sigue abierta'}.`);
  const item = (lista0.itemizado_dudosas || []).filter(x => x.estado === 'pendiente').length;
  if (item) out.push(`En el itemizado del estudio hay ${cuenta(item, 'línea', 'líneas')} que no reconocí.`);
  de(ps, 'versiones_cotizacion').map(res).filter(r => r.cambios).forEach(r => {
    const c = r.cambios, n = ['agregadas', 'quitadas', 'modificadas'].reduce((s, k) => s + (c.resumen?.[k] || 0), 0), pct = c.total?.diferencia_pct;
    out.push(`${r.oferente} mandó una versión nueva: cambiaron ${cuenta(n, 'partida', 'partidas')}${pct ? ` y el total ${pct > 0 ? 'subió' : 'bajó'} ${num(Math.abs(pct), 1)} %` : ''}.`);
  });
  return out;
}

function compiTodo(ps, ctx) {
  const rs = de(ps, 'comparar_con_oferentes').map(res);
  if (!rs.length) return [];
  /* Las condiciones comerciales (exclusión, validez, anticipo, plazo) vienen en la misma lista, pero las cuenta Dell. */
  const alertas = rs.flatMap(r => (r.alertas || []).filter(a => !ETIQUETA[a.tipo]).map(a => ({ ...a, oferente: r.oferente })));
  const hallo = alertas.length ? `encontré ${cuenta(alertas.length, 'diferencia', 'diferencias')}` : 'no encontré diferencias';
  const otras = (ctx.cotizaciones || 0) - 1;
  const out = [rs.length === 1
    ? `Comparé ${rs[0].oferente} con ${otras === 1 ? 'la otra oferta' : otras > 1 ? `las otras ${palabra(otras)} ofertas` : 'las demás ofertas'} y ${hallo}.`
    : `Comparé las ${palabra(rs.length)} ofertas entre sí y ${hallo}.`];
  const mayor = alertas.filter(a => CANTIDAD.includes(a.tipo) && Number.isFinite(a.delta_pct))
    .sort((a, b) => Math.abs(b.delta_pct) - Math.abs(a.delta_pct))[0];
  if (mayor) out.push(`La más grande: ${rs.length === 1 ? '' : `${mayor.oferente}, `}${minus(mayor.partida)}, ${num(Math.abs(mayor.delta_pct), 0)} % ${mayor.delta_pct < 0 ? 'bajo' : 'sobre'} lo que cotizan los demás.`);
  return out;
}

function billiTodo(ps) {
  const out = [], hs = de(ps, 'precio_historico');
  if (hs.length) out.push(historico(hs.slice(0, 1))[0] + (hs.length > 1 ? ` Y busqué ${cuenta(hs.length - 1, 'partida más', 'partidas más')}.` : ''));
  de(ps, 'presupuesto').map(res).forEach(r => {
    if (r.total_presupuesto_clp == null) return out.push('No hay presupuesto del estudio para comparar las ofertas.');
    const os = r.oferentes || [], bajo = os.filter(o => o.vs_presupuesto?.diferencia_pct < 0);
    out.push(`Comparé ${os.length === 1 ? 'la oferta' : `las ${palabra(os.length)} ofertas`} con el presupuesto${r.ficticio ? ' de ejemplo' : ''}: `
      + (!bajo.length ? `${os.length === 1 ? 'queda' : 'todas quedan'} sobre él.` : bajo.length === 1 ? `solo ${bajo[0].oferente} queda bajo él.` : `${palabra(bajo.length)} quedan bajo él.`)
      + ((r.alertas_presupuesto || []).length ? ` En ${cuenta(r.alertas_presupuesto.length, 'partida', 'partidas')} el presupuesto se queda corto.` : ''));
  });
  return out;
}

function archiTodo(ps) {
  const rs = de(ps, 'ficha_proveedor').map(res);
  if (!rs.length) return [];
  if (rs.length > 1) return [`Revisé el historial de ${cuenta(rs.length, 'proveedor', 'proveedores', 'un')}.`, ...fichas(ps).slice(1, 3)];
  const r = rs[0], cs = r.contratos || [], con = cs.filter(c => c.aumento_pct > 0).length, cierre = (r.cierres_reales || [])[0];
  const out = [r.sin_historia || !cs.length ? `No tengo contratos anteriores con ${r.oferente}.`
    : cs.length === 1 ? `Revisé el historial de ${r.oferente}: su único contrato ${con ? 'terminó' : 'no terminó'} con aumento de obra.`
    : `Revisé el historial de ${r.oferente}: ${con ? `${con} de ${cs.length} contratos ${con === 1 ? 'terminó' : 'terminaron'}` : `ninguno de sus ${cs.length} contratos terminó`} con aumento de obra.`];
  if (cierre) out.push(`El último que cerramos con ellos, ${cierre.obra}, terminó con ${num(cierre.aumento_obra_pct, 1)} % de aumento y ${plural(cierre.atraso_dias || 0, 'día', 'días')} de atraso.`);
  return out;
}

function dellTodo(ps, corrida) {
  const out = [];
  de(ps, 'condiciones_comerciales').map(res).forEach(r => {
    const os = r.oferentes || [], con = os.filter(o => (o.hallazgos || []).length);
    out.push(`Leí las condiciones de ${os.length === 1 ? os[0].oferente : `las ${palabra(os.length)} ofertas`}: `
      + (con.length ? `${lista(con.map(o => `${lista(o.hallazgos.map(h => ETIQUETA[h.tipo] || h.tipo.replace(/_/g, ' ')))}${os.length === 1 ? '' : ` en ${o.oferente}`}`))}.` : 'nada fuera de lo normal.'));
  });
  de(ps, 'consultas_registradas').map(res).forEach(r => {
    const cs = r.consultas || [], n = cs.filter(c => c.estado === 'respondida').length;
    out.push(cs.length ? `Miré las consultas a los oferentes: ${cuenta(cs.length, 'consulta', 'consultas')}, ${n === 1 ? 'una respondida' : `${palabra(n)} respondidas`}.` : 'Todavía no hay consultas a los oferentes.');
  });
  de(ps, 'ranking').forEach(p => {
    const l = lideres(p)[0];
    if (l) out.push(`Ordené las ofertas con el criterio ${String(res(p).preset).toLowerCase()}: queda primero ${l.oferente}, con ${num(l.puntaje)} puntos.`);
  });
  if (corrida.recomendacion && de(ps, 'terminar').length) out.push(corrida.recomendacion);
  return out;
}

const TODO = { uni: uniTodo, compi: compiTodo, billi: billiTodo, archi: archiTodo, dell: dellTodo };

/* Lo que hizo cada integrante en la corrida: [{cid, lineas}], en el orden en que entró a trabajar y Dell al final (cierra).
   Los borradores y las preguntas los cuenta quien los dejó. ctx.cotizaciones: cuántas había (para «las otras cinco»). */
export function relato(corrida, ctx = {}) {
  const pasos = corrida?.pasos || [], orden = [...new Set(pasos.map(p => p.personaje))].filter(c => c !== 'cady');
  const n = res(pasos.find(p => p.herramienta === 'listar_cotizaciones')).cotizaciones?.length ?? ctx.cotizaciones;
  return [...orden.filter(c => c !== 'dell'), ...orden.filter(c => c === 'dell')].map(cid => {
    const todos = pasosDe(corrida, cid), ps = bien(todos);
    const lineas = (TODO[cid]?.(ps, cid === 'dell' ? corrida : { cotizaciones: n }) || []);
    const borradores = de(ps, 'redactar_consulta').length, preguntas = (corrida.preguntas || []).filter(q => q.personaje === cid);
    if (borradores) lineas.push(`Dejé ${cuenta(borradores, 'borrador', 'borradores', 'un')} de consulta para el oferente, sin enviar.`);
    /* La pregunta misma (con archivo, fila y código) va en su hallazgo (preguntaDe): aquí solo se cuenta. */
    if (preguntas.length) lineas.push(`Te dejé ${preguntas.length === 1 ? 'una pregunta' : `${palabra(preguntas.length)} preguntas`}: ${preguntas.length === 1 ? 'la ves' : 'las ves'} cuando llegues a ${preguntas.length === 1 ? 'ese hallazgo' : 'esos hallazgos'}.`);
    if (todos.length > ps.length) lineas.push(`${todos.length - ps.length === 1 ? 'Una consulta me falló' : 'Algunas consultas me fallaron'} y seguí con lo demás.`);
    if (!lineas.length) lineas.push(...todos.map(p => p.pensamiento_corto).filter(Boolean).slice(0, 2));
    return { cid, lineas };
  }).filter(x => x.lineas.length);
}

/* Las herramientas en palabras, en el orden en que se usaron: «la lectura de cada cotización, la comparación…». */
const HERRAMIENTA = { listar_cotizaciones: 'la lista de quién cotizó', leer_cotizacion: 'la lectura de cada cotización',
  comparar_con_oferentes: 'la comparación entre ofertas', condiciones_comerciales: 'las condiciones comerciales',
  precio_historico: 'lo ya pagado', ficha_proveedor: 'el historial de cada proveedor', redactar_consulta: 'los borradores de consulta',
  consultas_registradas: 'las consultas enviadas', presupuesto: 'el presupuesto del estudio', versiones_cotizacion: 'las versiones de cada cotización',
  preguntar_a_la_persona: 'las preguntas para ti', ranking: 'el ranking' };
export function herramientasTxt(corrida) {
  const usadas = [...new Set((corrida?.pasos || []).map(p => HERRAMIENTA[p.herramienta]).filter(Boolean))];
  const n = (corrida?.pasos || []).length;
  return usadas.length ? `Usé ${lista(usadas)}: ${plural(n, 'paso', 'pasos')} en total.` : '';
}

/* Con o sin modelo de lenguaje, y si se cortó antes de terminar. Sin nombres de proveedor ni de modelo. */
export function modoTxt(c) {
  if (!c) return '';
  if (c.modo === 'modelo') {
    const corte = { error_modelo: ' La inteligencia artificial dejó de responder a mitad de camino: esto es lo que alcancé.',
      max_iteraciones: ' Se me acabaron los turnos antes de cerrar: esto es lo que alcancé.',
      sin_terminar: ' No alcancé a cerrar la revisión: esto es lo que hice.' }[c.terminado_por] || '';
    return `La inteligencia artificial eligió qué revisar y en qué orden; cada cifra sale de los cálculos de la cuadrilla.${corte}`;
  }
  return c.aviso_modelo ? 'La inteligencia artificial no respondió, así que seguí el orden de siempre, sin ella.' : 'Seguí el orden de siempre, sin inteligencia artificial.';
}

/* «8 segundos», «menos de un segundo», «1 minuto y 5 segundos»; '' si no se sabe. */
export function duracionTxt(s) {
  if (!Number.isFinite(s)) return '';
  if (s < 1) return 'menos de un segundo';
  const t = Math.round(s), m = Math.floor(t / 60), r = t % 60;
  const seg = r === 1 ? 'un segundo' : `${r} segundos`;
  return !m ? seg : `${m === 1 ? 'un minuto' : `${m} minutos`}${r ? ` y ${seg}` : ''}`;
}

export const NO_HICE = 'No adjudiqué ni le escribí a nadie: eso lo decides tú.';

/* ---------- las revisiones guardadas: GET …/corridas (la lista) y la auditoría (quién subió la cotización) ---------- */

const CORREO = ['ingesta_correo', 'asignar_correo'];
const cerca = (a, b, s) => Math.abs(new Date(a.fecha) - new Date(b.fecha)) <= s * 1000;
const oferenteDe = alcance => String(alcance || '').startsWith('cotizacion:') ? String(alcance).slice(11) : null;
const POR = { subida: 'web', correo: 'correo', manual: 'persona' };

/* Por dónde llegó, para la lista de revisiones: «al subir una cotización», «llegó por correo», «me lo pediste tú». */
export const CANAL = { subida: 'al subir una cotización', correo: 'llegó por correo', manual: 'me lo pediste tú' };

/* Qué gatilló la corrida e (un correr_agente de la auditoría): {por: 'web' | 'correo' | 'persona' | null, oferente, autor}.
   La subida desde la web deja su evento justo antes; el correo deja el suyo cerca y la corrida queda a nombre de «correo». */
function gatilloAuditoria(e, eventos, i) {
  const d = e.despues || {}, of = oferenteDe(d.alcance);
  if (e.autor === 'correo') {
    const c = eventos.find(x => CORREO.includes(x.accion) && x.despues?.estado === 'procesado' && cerca(x, e, 120));
    return { por: 'correo', oferente: c?.despues?.oferente || of, autor: null };
  }
  const p = eventos[i - 1];
  if (p?.accion === 'subir_cotizacion' && p.autor === e.autor && cerca(p, e, 120)) return { por: 'web', oferente: p.objetivo || of, autor: e.autor };
  return of ? { por: null, oferente: of, autor: null } : { por: 'persona', oferente: null, autor: e.autor };
}

/* Qué gatilló la corrida c (completa o de la lista): manda su canal; la auditoría, si está, dice además quién la subió o pidió. */
export function gatillo(c, eventos = null) {
  const evs = eventos || [], i = evs.findIndex(e => e.accion === 'correr_agente' && (e.despues?.corrida_id || e.objetivo) === c?.corrida_id);
  const a = i >= 0 ? gatilloAuditoria(evs[i], evs, i) : { por: null, oferente: null, autor: null };
  const por = POR[c?.canal] ?? a.por;
  return { por, oferente: a.oferente || oferenteDe(c?.alcance), autor: por === a.por ? a.autor : null };
}

/* Lo que da GET …/corridas de una corrida completa (la última, si la lista no llegó). */
const resumenDe = c => ({ corrida_id: c.corrida_id, creada_en: c.creada_en, canal: c.canal ?? null, alcance: c.alcance, modo: c.modo,
  resumen: c.resumen || '', n_pasos: (c.pasos || []).length, n_preguntas: (c.preguntas || []).length });

/* Las revisiones, de la más reciente a la más antigua: [{id, fecha, canal, gatillo, resumen, n_pasos, n_preguntas, ultima}].
   d: {ultima, corridas, eventos} de api.bitacora (corridas y eventos pueden ser null si no se pudieron leer). */
export function revisiones(d) {
  const lista = [...(d?.corridas || [])], u = d?.ultima;
  if (u && !lista.some(x => x.corrida_id === u.corrida_id)) lista.push(resumenDe(u));
  return lista.map(x => ({ id: x.corrida_id, fecha: x.creada_en, canal: x.canal ?? null, gatillo: gatillo(x, d?.eventos),
    resumen: x.resumen || '', n_pasos: x.n_pasos ?? null, n_preguntas: x.n_preguntas ?? null }))
    .sort((a, b) => new Date(b.fecha) - new Date(a.fecha))
    .map((r, i) => ({ ...r, ultima: u ? r.id === u.corrida_id : i === 0 }));
}

/* Una revisión en la lista: «Hoy, 10:32, al subir una cotización». cuando: cuandoTxt(fecha). */
export function cuandoLlegoTxt(r, cuando) {
  const t = [cuando, CANAL[r.canal]].filter(Boolean).join(', ') || 'Una revisión';
  return t.charAt(0).toUpperCase() + t.slice(1);
}

/* «26 pasos y una pregunta», «4 pasos, sin preguntas»; '' si no se sabe. */
export function pasosTxt(r) {
  if (!Number.isFinite(r?.n_pasos)) return '';
  const q = r.n_preguntas;
  return `${plural(r.n_pasos, 'paso', 'pasos')}${!Number.isFinite(q) ? '' : !q ? ', sin preguntas' : ` y ${q === 1 ? 'una pregunta' : `${palabra(q)} preguntas`}`}`;
}

/* Qué la gatilló, en una frase: «Llegó la cotización de Montajes Quebrada Verde por la web.» yo: el nombre de quien mira. */
export function gatilloTxt(g, yo = '') {
  if (!g) return 'Revisé toda la licitación.';
  if (g.por === 'correo') return g.oferente ? `Llegó por correo la cotización de ${g.oferente}.` : 'Llegó una cotización por correo.';
  if (g.oferente) return `Llegó la cotización de ${g.oferente}${g.por === 'web' ? ' por la web' : ''}.`;
  if (g.por === 'persona') return !g.autor || g.autor === yo ? 'Me pediste que revisara toda la licitación de nuevo.'
    : g.autor === 'sin nombre' ? 'Alguien pidió que revisara toda la licitación de nuevo.'
    : `${g.autor} pidió que revisara toda la licitación de nuevo.`;
  return 'Revisé toda la licitación.';
}

/* Quién la subió, si se sabe: «La subiste tú.», «La subió Nico.»; '' si no. */
export function quienSubioTxt(g, yo = '') {
  if (g?.por !== 'web' || !g.autor || g.autor === 'sin nombre') return '';
  return g.autor === yo ? 'La subiste tú.' : `La subió ${g.autor}.`;
}
