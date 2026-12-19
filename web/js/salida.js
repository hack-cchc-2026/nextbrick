/* La salida de emergencia: si la llegada, una decisión o la adjudicación no continúan en un tiempo razonable (la API no
   responde, o algo se cortó entre un cambio y lo que venía después), aparece al final de la escena una salida en vez de
   una pantalla quieta. Función pura que devuelve HTML: cuándo aparece y qué hace cada botón lo decide app.js
   (vigilar y salidaLenta). */

import { esc } from './frases.js';

const TEXTO = {
  carga: 'Esto está tardando más de lo normal.',
  decision: 'Todavía no logro guardar tu decisión.',
  adjudicacion: 'Todavía no logro guardar la adjudicación.'
};

/* que: carga | decision | adjudicacion. seguir: ofrecer «Seguir →» (la llegada ya trajo los datos, o hay otro
   hallazgo al que pasar); mirar: ofrecer «Volver a mirar» (volver a pedir o a pintar lo de esta escena). */
export function salida(que, { seguir = false, mirar = true } = {}) {
  const botones = [mirar && ['mirar', 'Volver a mirar'], seguir && ['seguir', 'Seguir →']].filter(Boolean);
  return `<div class="salidaq" id="salidaq"><p role="status">${esc(TEXTO[que] || TEXTO.carga)}</p>
    <div class="acc">${botones.map(([r, t], i) =>
      `<button type="button" class="${i ? 'saltar' : 'si'}" data-accion="salida" data-r="${r}">${esc(t)}</button>`).join('')}</div></div>`;
}
