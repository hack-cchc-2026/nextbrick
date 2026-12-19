/* La consulta al oferente después del borrador, dentro de la escena del hallazgo: enviada, la respuesta que llegó y
   lo que cambió. Funciones puras que devuelven HTML: el estado vive en app.js (S.consulta y S.consultas).
   Los campos son de texto con estilo propio (las cifras con inputmode decimal, sin las flechas del navegador).
   Todo dato pasa por esc(). */

import { esc, pideRespuesta, consultaEnviada, consultaRespondida, respuestaOferente } from './frases.js';

/* Qué cifra corregida acepta cada tipo (estudio: respuesta_oferente._validar y correccion_oferente). */
const CORRIGE = {
  cantidad_baja: ['cantidad'], cantidad_alta: ['cantidad'], precio_fuera_de_rango: ['precio'],
  global_sin_desglose: ['cantidad', 'precio'], omision: ['cantidad', 'precio']
};
export const cifras = h => CORRIGE[h.tipo] || [];

/* Una cifra escrita a la chilena: «2.409», «2.409,5», «$130.000». '' → null; lo que no se entiende → NaN. */
export function numero(t) {
  let s = String(t ?? '').replace(/[\s$]/g, '');
  if (!s) return null;
  if (s.includes(',')) s = s.replace(/\./g, '').replace(',', '.');
  else if (/^\d{1,3}(\.\d{3})+$/.test(s)) s = s.replace(/\./g, '');
  return /^\d+(\.\d+)?$/.test(s) ? Number(s) : NaN;
}

/* El primer problema antes de registrar ({campo, texto}), o null. c: {texto, cantidad, precio}. */
export function validar(c, h) {
  if (!String(c.texto ?? '').trim()) return { campo: 'texto', texto: 'Escribe lo que respondió, aunque sea en una línea.' };
  const v = {};
  for (const campo of cifras(h)) {
    v[campo] = numero(c[campo]);
    if (v[campo] !== null && !(v[campo] > 0)) return { campo, texto: 'Escribe solo el número, mayor que cero: por ejemplo 2.409 o 130.000.' };
  }
  if (h.tipo === 'omision' && (v.cantidad === null) !== (v.precio === null))
    return { campo: v.cantidad === null ? 'cantidad' : 'precio', texto: 'Para sumar la partida necesito la cantidad y el precio unitario.' };
  if (h.tipo === 'global_sin_desglose' && v.precio !== null && v.cantidad === null)
    return { campo: 'cantidad', texto: 'Para desglosar el global necesito la cantidad.' };
  return null;
}

/* El cuerpo de POST …/consulta/respuesta. En una omisión con sus dos cifras, el oferente mandó la partida.
   criterio: el de Dell a la vista, para que el ranking de antes y después sea el que mira la persona. */
export function cuerpo(c, h, criterio) {
  const r = { texto: String(c.texto).trim() };
  if (criterio) r.criterio = criterio;
  const cant = cifras(h).includes('cantidad') ? numero(c.cantidad) : null;
  const pu = cifras(h).includes('precio') ? numero(c.precio) : null;
  if (cant !== null) r.cantidad_corregida = cant;
  if (pu !== null) r.precio_corregido = pu;
  if (h.tipo === 'omision' && cant !== null && pu !== null) r.adjunta_partida = true;
  return r;
}

/* Lo que queda en el hallazgo según GET …/consultas (k). mock: en modo ejemplo no se registran respuestas. */
export function estado(k, h, mock) {
  if (k?.estado === 'enviada') {
    const f = consultaEnviada(k, h);
    return `<section class="consulta" aria-label="Consulta al oferente" tabindex="-1"><div class="consulta-t">${esc(f.titulo)}</div><p>${esc(f.texto)}</p>
      ${mock ? '<div class="consulta-n">En modo ejemplo no puedo registrar la respuesta: para recalcular el hallazgo y el ranking necesito la API.</div>'
        : '<div class="acc"><button class="si" data-accion="llego-respuesta">Llegó la respuesta</button></div>'}</section>`;
  }
  if (k?.estado === 'respondida') {
    const f = consultaRespondida(k, h);
    return `<section class="consulta" aria-label="Consulta al oferente" tabindex="-1"><div class="consulta-t">${esc(f.titulo)}</div><p>${esc(f.texto)}</p>
      ${mock ? '' : '<div class="acc"><button data-accion="llego-respuesta">Llegó otra respuesta</button></div>'}</section>`;
  }
  return '';
}

const ID = { texto: 'rTexto', cantidad: 'rCantidad', precio: 'rPrecio' };
export const campoId = campo => ID[campo];
const avisoId = campo => `r-${campo || 'envio'}-aviso`;
const aviso = (c, campo) => c.error && c.error.campo === campo
  ? `<p class="aviso" id="${avisoId(campo)}" role="alert">${esc(c.error.texto)}</p>` : '';
const invalido = (c, campo) => c.error?.campo === campo ? ` aria-invalid="true" aria-describedby="${avisoId(campo)}"` : '';

function cifraHTML(c, h, campo, etiqueta) {
  const opcional = h.tipo === 'global_sin_desglose' && campo === 'precio' ? ' (opcional)' : '';
  return `<div class="campo"><label class="campo-e" for="${ID[campo]}">${esc(etiqueta + opcional)}</label>
      <input type="text" id="${ID[campo]}" data-accion="respuesta" data-campo="${campo}" inputmode="decimal" autocomplete="off" spellcheck="false"
        value="${esc(c[campo])}"${invalido(c, campo)}${c.estado === 'registrando' ? ' disabled' : ''}>${aviso(c, campo)}</div>`;
}

/* «Llegó la respuesta»: lo que dijo y la cifra corregida que aplique a ese tipo. c.estado: responde | registrando. */
export function formulario(c, h) {
  const f = pideRespuesta(h), ocupado = c.estado === 'registrando', cs = cifras(h);
  return `<section class="consulta" aria-label="Respuesta del oferente"${ocupado ? ' aria-busy="true"' : ''}>
    <div class="consulta-t">${esc(f.titular)}</div><p>${esc(f.detalle)}</p>
    <form id="rForm" class="responde" data-accion="responder" novalidate>
      <div class="campo"><label class="campo-e" for="rTexto">${esc(f.texto)}</label>
        <textarea id="rTexto" data-accion="respuesta" data-campo="texto" rows="4" spellcheck="true"${invalido(c, 'texto')}${ocupado ? ' disabled' : ''}>${esc(c.texto)}</textarea>${aviso(c, 'texto')}</div>
      ${cs.length ? `<div class="cifras">${cs.map(campo => cifraHTML(c, h, campo, f[campo])).join('')}</div>` : ''}
      ${aviso(c, null)}
      <div class="acc"><button class="si" type="submit"${ocupado ? ' disabled' : ''}>${ocupado ? 'Revisando…' : 'Registrar la respuesta'}</button><button type="button" data-accion="cerrar-consulta"${ocupado ? ' disabled' : ''}>Cancelar</button></div>
    </form></section>`;
}

/* Lo que cambió, en palabras del integrante. c.r: la respuesta de la API; c.antes: el hallazgo como estaba;
   cerrado: el hallazgo ya no aparece, y lo único que queda es seguir con el siguiente. */
export function resultado(c, cerrado) {
  const f = respuestaOferente(c.r, c.antes);
  return `<section class="consulta" aria-label="Lo que cambió con la respuesta">
    <div class="resp" id="rResultado" tabindex="-1">${esc(f.dice)}</div>
    ${f.ranking ? `<p>${esc(f.ranking)}</p>` : ''}${f.propuesta ? `<p>${esc(f.propuesta)}</p>` : ''}
    <div class="consulta-n">${esc(f.cita)}</div>
    <div class="acc">${cerrado ? '<button class="si" data-accion="seguir-consulta">Seguir →</button>' : '<button data-accion="cerrar-consulta">Cerrar</button>'}</div>
  </section>`;
}
