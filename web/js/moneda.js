/* Corregir a mano la moneda o el IVA con que Uni leyó una cotización (hallazgo iva_o_moneda), en la página del pendiente
   (inicio.js, ?obra=&p=). Funciones puras: el estado vive en inicio.js (R.norm) y las frases en frases.js. Los
   controles son el selector propio (selector.js). Todo dato pasa por esc().
   La llamada: POST …/cotizaciones/{oferente}/normalizacion con solo lo que cambió (api.corregirMoneda). */

import { esc, MONEDAS, IVAS, leidaTxt, normalizadaTxt, normalizadaCierre } from './frases.js';
import { selector } from './selector.js';

/* La moneda y el IVA con que se leyó: del hallazgo (moneda_iva) o, si no lo trae, de la cotización en GET /licitaciones/{id}. */
export const leida = (h, cot) => ({ moneda: h.moneda_iva?.moneda_original ?? cot?.moneda_original ?? 'CLP', iva: h.moneda_iva?.iva_original ?? cot?.iva_original ?? 'desconocido' });

/* El formulario está abierto: mientras tanto, los botones de decidir se esconden. */
export const abierta = n => n?.estado === 'elige' || n?.estado === 'enviando';

/* El primer problema antes de enviar ({texto}), o null. */
export const validar = (n, antes) => n.moneda === antes.moneda && n.iva === antes.iva
  ? { texto: 'Es lo mismo con que la leí: cambia la moneda o el IVA.' } : null;

/* El cuerpo de POST …/normalizacion: solo lo que cambió. */
export const cuerpo = (n, antes) => Object.fromEntries([['moneda', n.moneda], ['iva', n.iva]].filter(([c, v]) => v !== antes[c]));

/* La corrección hizo desaparecer el hallazgo: titular, detalle y cierre de lo que quedó. */
export const cerrada = (h, n) => normalizadaCierre(h.oferente_corto || h.oferente, n.cot, n.netoAntes);

/* Lo que va bajo la evidencia del pendiente. n: R.norm de este hallazgo (o null): {estado: elige | enviando | listo,
   moneda, iva, error, cot, netoAntes, cerrado}. cot: la cotización del oferente (para decir cómo se leyó). */
export function panel(h, n, cot) {
  const antes = leida(h, cot), corto = h.oferente_corto || h.oferente;
  const entrada = `<p class="mn-leida">La leí ${esc(leidaTxt(antes.moneda, antes.iva))}. ¿La leí mal?</p>`;
  if (n?.estado === 'listo') return n.cerrado ? '' : `<div class="fm-resp fm-ok" id="mnOk" tabindex="-1">${esc(normalizadaTxt(n.cot, n.netoAntes))}</div>${entrada}`;
  if (!abierta(n)) return entrada;
  const off = n.estado === 'enviando' ? ' disabled' : '';
  return `<form class="mn-form" id="mnForm" novalidate aria-labelledby="mnT">
    <h2 id="mnT">Corregir la moneda o el IVA</h2>
    <p>Dime cómo viene la cotización de ${esc(corto)} y la vuelvo a leer. Los Brickies recalculan los hallazgos y el ranking, y queda anotado a tu nombre.</p>
    <div class="mn-campos">
      <div class="campo">${selector({ id: 'mnMoneda', etiqueta: 'Moneda', accion: 'mn-moneda', valor: n.moneda, opciones: MONEDAS.map(([valor, texto]) => ({ valor, texto })) })}</div>
      <div class="campo">${selector({ id: 'mnIva', etiqueta: 'IVA', accion: 'mn-iva', valor: n.iva, opciones: IVAS.map(([valor, texto]) => ({ valor, texto })) })}</div>
    </div>
    ${n.error ? `<p class="fm-resp fm-error" id="mnAviso" role="alert">${esc(n.error.texto)}</p>` : ''}
    <div class="fm-acc"><button class="fm-si" type="submit"${off}>${n.estado === 'enviando' ? 'Leyéndola de nuevo…' : 'Volver a leerla'}</button><button class="fm-saltar" type="button" data-mn="no"${off}>Cancelar</button></div></form>`;
}
