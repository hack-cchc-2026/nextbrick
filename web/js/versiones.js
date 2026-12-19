/* Versiones de la cotización de un oferente: qué cambió cuando manda otra (lo cuenta Compi si solo cambian cantidades,
   Billi si cambia algún precio) y volver a la anterior, en dos pasos. También corregir a mano la moneda o el IVA con que
   Uni leyó una cotización (en el hallazgo iva_o_moneda). Funciones puras que devuelven HTML: el estado vive en app.js
   (S.version, S.norm) y las frases en frases.js. Todo dato pasa por esc(). */

import { esc, versionSubida, diffTxt, masPartidas, volverPregunta, volverHecho, ordinal, MONEDAS, IVAS, leidaTxt, normalizadaTxt, normalizadaCierre } from './frases.js';
import { selector } from './selector.js';

export { quienDiff } from './frases.js';   // quién cuenta el diff: Billi si cambia algún precio, Compi si solo cantidades

/* ---------- al sumar una cotización y en la escena de Dell ---------- */

/* Lo que suma el resultado de una subida con version > 1: la frase y el botón. {} si es la primera. */
export function enSubida(r, corto, enRonda = false) {
  const t = versionSubida(r, corto, enRonda);
  return t ? { p: `<p>${esc(t)}</p>`, boton: `<button data-accion="ver-version" data-oferente="${esc(r.oferente)}" data-de="${esc(r.version_anterior ?? r.version - 1)}" data-a="${esc(r.version)}">Ver qué cambió</button>` } : {};
}

/* Junto a un oferente del ranking de Dell: un lugar que se llena cuando llegan sus versiones (sin repintar la escena).
   v: lo que ya se sabía (o null). */
export const lugarFila = (oferente, v = null) => `<span class="ver" data-versiones="${esc(oferente)}">${enFila(v)}</span>`;
/* v: GET …/versiones del oferente (o null). Con más de una: «v2 · ver qué cambió» (o «v1 de 2» si volvió a una anterior). */
export function enFila(v) {
  const ns = (v?.versiones || []).map(x => x.numero);
  if (ns.length < 2) return '';
  const ultima = Math.max(...ns), de = Math.max(...ns.filter(n => n < ultima));
  const cual = v.vigente === ultima ? `v${v.vigente}` : `v${v.vigente} de ${ns.length}`;
  return ` · <button type="button" data-accion="ver-version" data-oferente="${esc(v.oferente)}" data-de="${esc(de)}" data-a="${esc(ultima)}">${esc(cual)} · ver qué cambió</button>`;
}

/* ---------- la escena: qué cambió ---------- */

const cod = k => `<div class="cod">${esc(k.oferente)} · versión ${esc(k.de)} → ${esc(k.a)}</div>`;

export function fallo(k, e) {
  return `<div class="dice">${cod(k)}<h1>No pude comparar las versiones.</h1><p class="aviso" role="alert">${esc(e?.message || 'Error desconocido.')}</p>
    <div class="acc"><button class="si" data-accion="ver-version" data-oferente="${esc(k.oferente)}" data-de="${esc(k.de)}" data-a="${esc(k.a)}">Reintentar</button><button class="saltar" data-accion="salir-version">Volver</button></div></div>`;
}

/* La otra versión a la que se puede ir: la anterior si rige la nueva; la nueva si ya se volvió a la anterior.
   Adjudicada (k.cerrada), ninguna: la API ya no cambia la vigente (409). */
export const destino = k => k.cerrada ? null : k.vigente === k.a ? k.de : k.vigente === k.de ? k.a : null;
const CERRADA = 'Ya está adjudicada: la versión que rige no cambia.';

/* Volver a otra versión, en dos pasos y en el mismo lugar: el botón va con «Seguir →»; la pregunta, justo antes. */
const confirmando = k => k.estado === 'confirma' || k.estado === 'volviendo';
const etiquetaVolver = (k, n) => n < k.vigente ? 'Volver a la versión anterior' : `Usar la ${ordinal(n)} versión`;
export function volverHTML(k) {
  const n = destino(k);
  if (n == null || !confirmando(k)) return '';
  const off = k.estado === 'volviendo' ? ' disabled' : '';
  return `<div class="confirma" role="group" aria-label="${esc(etiquetaVolver(k, n))}"><p>${esc(volverPregunta(k.corto, n, k.vigente))}</p>
    ${k.error ? `<p class="aviso" role="alert">${esc(k.error)}</p>` : ''}
    <div class="acc"><button class="si" data-accion="volver-version-si"${off}>${k.estado === 'volviendo' ? 'Volviendo…' : `Sí, vuelve a la ${esc(ordinal(n))}`}</button><button data-accion="volver-version-no"${off}>No</button></div></div>`;
}

/* Lo del final de la escena: la pregunta de volver (si se está confirmando) y los botones. Se vuelve a pintar solo. */
export function acciones(k) {
  const n = destino(k);
  const nota = k.cerrada ? `<div class="pesos"${k.error ? ' role="alert"' : ''}>${esc(k.error || CERRADA)}</div>` : '';
  return `${volverHTML(k)}${nota}<div class="acc"><button class="si" data-accion="salir-version"${k.estado === 'volviendo' ? ' disabled' : ''}>Seguir →</button>${n != null && !confirmando(k)
    ? `<button data-accion="volver-version">${esc(etiquetaVolver(k, n))}</button>` : ''}</div>`;
}

/* k: S.version = {oferente, corto, de, a, vigente, diff, cerrada, estado: listo | confirma | volviendo | vuelto, error, desde, neto}. */
export function escena(k) {
  if (k.estado === 'vuelto') {
    const f = volverHecho(k.corto, k.vigente, k.desde, k.neto);
    return `<div class="dice">${cod(k)}<h1>${esc(f.titular)}</h1><p>${esc(f.detalle)}</p>
      <div class="acc"><button class="si" data-accion="salir-version">Seguir →</button></div></div>`;
  }
  const f = diffTxt(k.diff, k.corto);
  const lista = (t, xs) => `<p>${esc(t)}</p><ul class="chq">${xs.map(x => `<li><p>${esc(x)}</p></li>`).join('')}</ul>`;
  const hallazgos = [f.resueltos && lista(f.resueltos.titulo, f.resueltos.lista), f.aparecidos && lista(f.aparecidos.titulo, f.aparecidos.lista)].filter(Boolean).join('');
  const rige = k.vigente !== k.a ? `<div class="pesos">Hoy rige la ${esc(ordinal(k.vigente))} versión.</div>` : '';
  return `<div class="dice">${cod(k)}
    <h1>${esc(f.titular)}</h1><p>${esc(f.detalle)}</p>
    ${f.partidas.length ? `<h2>Lo que cambió</h2><ul class="chq">${f.partidas.map(x => `<li><b>${esc(x.nombre)}</b><p>${esc(x.texto)}</p></li>`).join('')}</ul>${f.mas ? `<div class="fu">${esc(masPartidas(f.mas))}</div>` : ''}` : ''}
    <h2>Lo que vieron los Brickies</h2>${hallazgos || `<p>${esc(f.igual)}</p>`}${rige}
    <div id="volverV">${acciones(k)}</div></div>`;
}

/* ---------- moneda e IVA a mano (hallazgo iva_o_moneda) ---------- */

/* La moneda y el IVA con que se leyó: del hallazgo (moneda_iva) o, si no lo trae, de la cotización en GET /licitaciones/{id}. */
export const leida = (h, cot) => ({ moneda: h.moneda_iva?.moneda_original ?? cot?.moneda_original ?? 'CLP', iva: h.moneda_iva?.iva_original ?? cot?.iva_original ?? 'desconocido' });

/* El formulario está abierto: mientras tanto es lo único principal de la escena (los botones de decidir se esconden). */
export const abierta = n => n?.estado === 'elige' || n?.estado === 'enviando';

/* La corrección hizo desaparecer el hallazgo: el titular y el detalle de lo que quedó. */
export const cerrada = (h, n) => normalizadaCierre(h.oferente_corto || h.oferente, n.cot, n.netoAntes);

/* El primer problema antes de enviar ({campo, texto}), o null. */
export const validar = (n, antes) => n.moneda === antes.moneda && n.iva === antes.iva
  ? { campo: null, texto: 'Es lo mismo con que la leí: cambia la moneda o el IVA.' } : null;

/* El cuerpo de POST …/normalizacion: solo lo que cambió. */
export const cuerpo = (n, antes) => Object.fromEntries([['moneda', n.moneda], ['iva', n.iva]].filter(([c, v]) => v !== antes[c]));

/* n: S.norm de este hallazgo (o null): {estado: elige | enviando | listo, moneda, iva, error, cot, netoAntes, cerrado}.
   cot: la cotización del oferente en S.lic (para decir cómo se leyó). */
export function normalizacion(h, n, cot) {
  const antes = leida(h, cot), corto = h.oferente_corto || h.oferente;
  const entrada = `<div class="fu">La leí ${esc(leidaTxt(antes.moneda, antes.iva))}. ¿La leí mal? <button type="button" data-accion="norm" data-foco="nMoneda">Está en otra moneda</button> · <button type="button" data-accion="norm" data-foco="nIva">El IVA es otro</button></div>`;
  /* Si el hallazgo desapareció, el titular y el detalle ya dicen lo que quedó (normalizadaCierre): aquí solo el cierre. */
  if (n?.estado === 'listo') return n.cerrado
    ? `<div class="resp" id="normOk" tabindex="-1">${esc(normalizadaCierre(corto, n.cot, n.netoAntes).listo)}</div><div class="acc"><button class="si" data-accion="seguir-norm">Seguir →</button></div>`
    : `<div class="resp" id="normOk" tabindex="-1">${esc(normalizadaTxt(n.cot, n.netoAntes))}</div>${entrada}`;
  if (!n) return entrada;
  const off = n.estado === 'enviando' ? ' disabled' : '';
  return `<form class="subir norm" data-accion="normalizar" novalidate aria-label="Corregir la moneda o el IVA">
    <p>Dime cómo viene la cotización de ${esc(corto)} y la vuelvo a leer. Los Brickies recalculan todo y queda anotado a tu nombre.</p>
    <div class="campo">${selector({ id: 'nMoneda', etiqueta: 'Moneda', accion: 'norm-moneda', valor: n.moneda, opciones: MONEDAS.map(([valor, texto]) => ({ valor, texto })) })}</div>
    <div class="campo">${selector({ id: 'nIva', etiqueta: 'IVA', accion: 'norm-iva', valor: n.iva, opciones: IVAS.map(([valor, texto]) => ({ valor, texto })) })}</div>
    ${n.error ? `<p class="aviso" id="n-aviso" role="alert">${esc(n.error.texto)}</p>` : ''}
    <div class="acc"><button class="si" type="submit"${off}>${n.estado === 'enviando' ? 'Leyéndola de nuevo…' : 'Volver a leerla'}</button><button class="saltar" type="button" data-accion="norm-no"${off}>Cancelar</button></div></form>`;
}
