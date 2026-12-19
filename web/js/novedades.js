/* Desde tu última visita: lo que pasó en la licitación mientras la persona no estaba (otra persona adjudicó, llegó una
   cotización por correo, respondió un oferente…), contado en una escena corta al llegar, antes del primer hallazgo.
   Funciones puras que devuelven HTML: el estado vive en app.js (S.novedades) y hasta dónde vio este navegador, en
   api.js (ultimaVisita). Los títulos y detalles vienen listos de la API: solo pasan por esc(). */

import { esc, novedadesTxt, cuandoTxt } from './frases.js';
import { integranteDe } from './personajes.js';
import { enlace } from './bitacora.js';

const MAX = 8;   // las más recientes; si hubo más, se dice cuántas quedaron fuera
/* Quién cuenta cada tipo; corrida_agente es de toda la cuadrilla y las consultas, del integrante de su hallazgo. */
const DE_TIPO = { licitacion_creada: 'uni', cotizacion_recibida: 'uni', adjudicacion: 'dell', cierre: 'archi' };

/* El id del integrante que las cuenta: si todas son de uno mismo, ese; si no, Uni. */
export function quien(lista, hallazgos = []) {
  const ids = new Set(lista.map(n => {
    if (DE_TIPO[n.tipo]) return DE_TIPO[n.tipo];
    const h = hallazgos.find(x => x.id === n.enlace?.hallazgo_id);   // corrida_agente no trae hallazgo, y el de una consulta puede haberse cerrado
    return h ? integranteDe(h)?.id ?? null : null;
  }));
  return ids.size === 1 && !ids.has(null) ? [...ids][0] : 'uni';
}

/* k: {lista, hasta}: GET …/novedades, de la más antigua a la más nueva. cod: el nombre de la licitación. */
export function escena(k, cod) {
  const vistas = k.lista.slice(-MAX), fuera = k.lista.length - vistas.length;
  return `<div class="dice"><div class="cod">${esc(cod)}</div>
    <h1>${esc(novedadesTxt(k.lista.length))}</h1>
    ${fuera ? `<p>Te cuento las ${esc(vistas.length)} más recientes.</p>` : ''}
    <ul class="chq">${vistas.map(n => `<li><b>${esc(n.titulo)}</b>${n.detalle ? `<p>${esc(n.detalle)}</p>` : ''}<small>${esc(cuandoTxt(n.fecha))}</small>${
      n.tipo === 'corrida_agente' && n.enlace?.corrida_id ? enlace('Ver lo que hicieron los Brickies', n.enlace.corrida_id) : ''}</li>`).join('')}</ul>
    <div class="acc"><button class="si" data-accion="seguir-novedades">Seguir →</button></div></div>`;
}
