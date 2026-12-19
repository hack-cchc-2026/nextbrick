/* Ronda de mejor oferta, con Dell, antes de adjudicar: a quiénes se les pide (los primeros con el criterio elegido; se pueden
   quitar), hasta cuándo, el borrador de la solicitud para copiar (NextBrick no envía nada) y, al cerrarla, el ranking antes
   y después y cuánto bajó el total. Funciones puras que devuelven HTML: el estado vive en app.js (S.rondas: GET …/rondas y
   el ranking que mostró Dell; S.mejor: la escena) y las frases en frases.js. Todo dato pasa por esc(). */

import { esc, rondaInvitacion, rondaAbierta, rondaCerrada, diaMes, presetTxt } from './frases.js';
import { selector } from './selector.js';

export const INVITADOS = 3;   // rondas.OFERENTES_POR_DEFECTO: los que propone Dell
const DIAS = 21;              // la fecha límite se elige entre mañana y tres semanas más
const PLAZO = 3;              // la que propone: en tres días

const dos = n => String(n).padStart(2, '0');
/* 'aaaa-mm-dd' en la fecha de quien mira. */
export const iso = d => `${d.getFullYear()}-${dos(d.getMonth() + 1)}-${dos(d.getDate())}`;
const masDias = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
/* Las fechas que se pueden elegir (desde mañana) y la que se propone. */
export function fechas(hoy = new Date()) {
  return Array.from({ length: DIAS }, (_, i) => {
    const d = masDias(hoy, i + 1), t = d.toLocaleDateString('es-CL', { weekday: 'long', day: 'numeric', month: 'long' }).replace(',', '');
    return { valor: iso(d), texto: t.charAt(0).toUpperCase() + t.slice(1) };
  });
}
export const fechaPropuesta = (hoy = new Date()) => iso(masDias(hoy, PLAZO));

/* La ronda abierta, si hay. */
export const abierta = lista => (lista || []).find(r => r.estado === 'abierta') || null;

/* ---------- en la escena de Dell (antes de adjudicar) ---------- */

/* Un lugar que se llena cuando llegan las rondas, sin repintar la escena. */
export const lugar = html => `<div id="rondaP">${html}</div>`;
/* k: S.rondas = {lista, ranking}; nombres: oferente → corto; hoy: 'aaaa-mm-dd'. Sin lista (modo ejemplo o falló), nada. */
export function enDell(k, nombres, hoy) {
  if (!k?.lista) return '';
  const r = abierta(k.lista);
  if (r) return `<div class="ronda"><p>${esc(rondaAbierta(r, nombres, hoy))}</p>
    <div class="acc"><button data-accion="ronda-cerrar">Cerrar la ronda</button><button class="saltar" data-accion="ronda-ver">Ver la solicitud</button></div></div>`;
  const n = Math.min(INVITADOS, k.ranking?.length || 0);
  if ((k.ranking?.length || 0) < 2) return '';   // con una sola oferta no hay con quién competir
  return `<div class="ronda"><p>${esc(rondaInvitacion(n))}</p>
    <div class="acc"><button data-accion="ronda">Pedirles una mejor oferta</button></div></div>`;
}

/* ---------- la escena de la ronda ---------- */

const cod = (k, n) => `<div class="cod">Ronda de mejor oferta${n ? ` · ${esc(n)}` : ''}</div>`;

/* Lo de adentro del formulario: se vuelve a pintar solo. k: S.mejor = {candidatos: [{oferente, corto, posicion}],
   quitados: [oferente], fecha, error: {campo, texto}}. */
export function campos(k) {
  const aviso = campo => k.error?.campo === campo ? `<p class="aviso" id="m-${campo || 'envio'}-aviso" role="alert">${esc(k.error.texto)}</p>` : '';
  return `<div class="campo"><span class="campo-e" id="mQuienes-e">A quiénes se lo pido</span>
      <div class="crit" role="group" aria-labelledby="mQuienes-e">${k.candidatos.map((c, i) =>
        `<button type="button" id="mQ${i}" data-accion="ronda-quien" data-i="${i}" aria-pressed="${!k.quitados.includes(c.oferente)}">${esc(c.posicion)}.º ${esc(c.corto)}</button>`).join('')}</div>
      <small class="campo-n">Toca a quien no quieras invitar.</small>${aviso('quienes')}</div>
    <div class="campo">${selector({ id: 'mFecha', etiqueta: 'Hasta cuándo tienen plazo', accion: 'ronda-fecha', valor: k.fecha, opciones: fechas(k.hoy) })}${aviso('fecha')}</div>
    ${aviso(null)}
    <div class="acc"><button class="si" type="submit">Preparar la solicitud</button><button class="saltar" type="button" data-accion="salir-ronda">Volver sin pedir</button></div>`;
}

export function formulario(k) {
  return `<div class="dice">${cod(k)}
    <h1>Les pido una mejor oferta a los que van adelante.</h1>
    <p>Con el criterio ${esc(presetTxt(k.preset).toLowerCase())}, estos son los primeros. Quita a quien no quieras invitar y dime hasta cuándo tienen plazo. Yo redacto la solicitud; la mandas tú.</p>
    <form id="mForm" class="subir" data-accion="abrir-ronda" novalidate>${campos(k)}</form></div>`;
}

export function trabajando(k, texto) {
  return `<div class="dice" aria-busy="true">${cod(k)}<h1>${esc(texto)}</h1><p class="hace">Un momento.</p></div>`;
}

export function fallo(k, e) {
  return `<div class="dice">${cod(k, k.ronda?.numero ? `ronda ${k.ronda.numero}` : '')}<h1>No pude cerrar la ronda.</h1><p class="aviso" role="alert">${esc(e?.message || 'Error desconocido.')}</p>
    <div class="acc"><button class="si" data-accion="ronda-cerrar">Reintentar</button><button class="saltar" data-accion="salir-ronda">Volver</button></div></div>`;
}

/* La ronda abierta: el borrador para copiar. recien: se acaba de abrir. nombres: oferente → corto. */
export function solicitud(k, nombres) {
  const r = k.ronda, s = r.solicitud || {}, para = r.oferentes.map(o => nombres[o] || o);
  const titulo = k.recien ? `Listo. La ronda queda abierta hasta el ${diaMes(r.fecha_limite)}.` : `La ronda está abierta hasta el ${diaMes(r.fecha_limite)}.`;
  return `<div class="dice">${cod(k, `ronda ${r.numero}`)}
    <h1>${esc(titulo)}</h1>
    <p>Cuando manden su versión nueva, súbela como cualquier cotización: la cuento en la ronda y te digo qué cambió.</p>
    <section class="consulta" aria-label="Borrador de la solicitud de mejor oferta">
      <div class="consulta-t">Borrador de la solicitud. NextBrick no envía nada: lo revisas, lo copias y lo mandas tú a cada uno.</div>
      <dl><dt>Para</dt><dd>${esc(para.join(', '))}</dd><dt>Asunto</dt><dd>${esc(s.asunto)}</dd></dl>
      <div class="consulta-c">${esc(s.cuerpo)}</div>
      <div class="consulta-n">${s.generado_por === 'modelo' ? 'Lo redactó la inteligencia artificial; revisa que diga lo que quieres.' : 'Plantilla con la fecha límite de la ronda.'}</div>
      <div class="acc"><button class="si" data-accion="ronda-copiar">Copiar</button><span class="copiado" id="mCopiado" role="status"></span></div>
    </section>
    <div class="acc"><button class="si" data-accion="salir-ronda">Volver a la recomendación →</button></div></div>`;
}

/* La ronda cerrada: lo que cuenta Dell. r: la respuesta de POST …/cerrar (o la ronda cerrada de GET …/rondas). */
export function resultado(k, nombres) {
  const r = k.ronda, f = rondaCerrada(r.resultado || {}, nombres);
  return `<div class="dice">${cod(k, `ronda ${r.numero}`)}
    <h1>${esc(f.titular)}</h1><p>${esc(f.detalle)}</p>
    <h2>Cómo quedó cada uno</h2>
    <ul class="chq">${f.filas.map(x => `<li><b>${esc(nombres[x.nombre] || x.nombre)}</b><p>${esc(x.texto)}</p></li>`).join('')}</ul>
    <div class="pesos">Con el criterio ${esc(presetTxt(r.preset).toLowerCase())}, el mismo con que se abrió la ronda.</div>
    <div class="acc"><button class="si" data-accion="salir-ronda">Volver a la recomendación →</button></div></div>`;
}
