/* Lo que hizo el agente, contado por cada integrante en primera persona.
   Entra una corrida de GET /licitaciones/{id}/agente (forma en api.js); sale texto plano:
   quien lo inserte en HTML lo escapa con esc(). Nada de aquí decide: solo cuenta. */

import { num } from './frases.js';

const plural = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;
const de = (pasos, herramienta) => pasos.filter(p => p.herramienta === herramienta);
const res = p => p?.resultado || {};

export const pasosDe = (corrida, cid) => (corrida?.pasos || []).filter(p => p.personaje === cid);

function leer(pasos) {
  const ps = de(pasos, 'leer_cotizacion');
  if (!ps.length) return [];
  const cuadran = ps.filter(p => res(p).cuadra).length;
  const out = [cuadran === ps.length
    ? `Leí las ${ps.length} cotizaciones: todas cuadran con su total.`
    : `Leí ${plural(ps.length, 'cotización', 'cotizaciones')}: ${cuadran} cuadran con su total.`];
  const dudosa = ps.flatMap(p => (res(p).lineas_dudosas || []).map(l => ({ ...l, oferente: res(p).oferente })))[0];
  if (dudosa) out.push(`En ${dudosa.oferente} no reconocí «${dudosa.texto_original}» con seguridad.`);
  return out;
}

function comparar(pasos) {
  const ps = de(pasos, 'comparar_con_oferentes');
  if (!ps.length) return [];
  const alertas = ps.flatMap(p => (res(p).alertas || []).map(a => ({ ...a, oferente: res(p).oferente || p.argumentos?.oferente })));
  const out = [`Comparé a los ${ps.length} oferentes entre sí: ${plural(alertas.length, 'alerta', 'alertas')}.`];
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
    out.push(`${r.oferente}: ${n} de ${r.contratos.length} contratos terminaron con aumento de obra.`);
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

/* Lo que el agente ya dejó hecho sobre este hallazgo (hoy: el borrador de consulta). */
export function sobreHallazgo(corrida, hid) {
  const borrador = (corrida?.pasos || []).some(p => p.herramienta === 'redactar_consulta' && p.argumentos?.hallazgo_id === hid);
  return borrador ? 'Ya dejé redactado un borrador de consulta para este caso; no se envía solo.' : null;
}

/* Quién lidera según el ranking que miró el agente (para la nota de Dell). */
export function liderDelAgente(corrida) {
  const p = (corrida?.pasos || []).filter(x => x.herramienta === 'ranking').at(-1);
  return p ? { oferente: lideres(p)[0]?.oferente || null, preset: res(p).preset || null } : null;
}

export const modoTxt = c => c?.modo === 'modelo'
  ? `con modelo${c.proveedor ? ` (${c.proveedor}${c.modelo ? ` · ${c.modelo}` : ''})` : ''}`
  : 'en modo guion, sin modelo';

export const duracionTxt = c => Number.isFinite(c?.duracion_s) ? `${num(c.duracion_s, 0)} s` : '';
