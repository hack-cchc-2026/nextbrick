/* Cierre del contrato (paso 11): Archi pregunta cómo terminó la obra y cuenta qué cambia en su memoria, como HTML.
   Funciones puras: el estado vive en app.js (S.cierre) y las frases del resultado en frases.js (cierreTxt).
   Montos, fechas, días y el PPC son campos de texto con teclado numérico (sin controles del navegador); la partida de un
   aumento, con el selector propio. Todo dato pasa por esc(). */

import { esc, clp, num, cierreTxt } from './frases.js';
import { selector } from './selector.js';
import { limpio } from './subir.js';
import { cuando } from './registro.js';

const MAX_TEXTO = 200, MAX_NOTA = 1000, MAX_ATRASO = 3650;   // los límites de la API (cierre_api.CuerpoCierre)

/* Un aumento vacío, como lo escribe la persona. */
export const aumento0 = () => ({ descripcion: '', monto: '', motivo: '', partida: '' });

/* «$198.737.583», «198737583» o «198 737 583» → 198737583. null si no es un monto en pesos. */
export function pesos(t) {
  const s = String(t ?? '').replace(/[$\s.]/g, '');
  return /^\d+$/.test(s) ? Number(s) : null;
}
/* Un monto como se lee: «198.737.583». */
export const formatoPesos = t => num(pesos(t), 0);
/* Días: un entero, sin puntos ni letras. */
const entero = t => { const s = String(t ?? '').trim(); return /^\d+$/.test(s) ? Number(s) : null; };
/* El plan semanal cumplido: «85», «85 %» o «85,5» → 85.5. null en blanco; NaN si no es un número de 0 a 100. */
export function ppc(t) {
  const s = String(t ?? '').replace(/[\s%]/g, '').replace(',', '.');
  if (!s) return null;
  return /^\d+(\.\d+)?$/.test(s) && Number(s) <= 100 ? Number(s) : NaN;
}

const dos = n => String(n).padStart(2, '0');
const iso = d => `${d.getFullYear()}-${dos(d.getMonth() + 1)}-${dos(d.getDate())}`;
/* «30-11-2026», «30/11/2026», «30.11.26» o «2026-11-30» → '2026-11-30'. null si no es una fecha que exista. */
export function fecha(t) {
  const s = String(t ?? '').trim();
  let m = s.match(/^(\d{4})-(\d{1,2})-(\d{1,2})$/), a, me, d;
  if (m) [, a, me, d] = m.map(Number);
  else if ((m = s.match(/^(\d{1,2})[-/.](\d{1,2})[-/.](\d{2}|\d{4})$/))) [, d, me, a] = m.map(Number);
  else return null;
  if (a < 100) a += 2000;
  const f = new Date(a, me - 1, d);
  return f.getFullYear() === a && f.getMonth() === me - 1 && f.getDate() === d ? iso(f) : null;
}
/* '2026-11-30' → '30-11-2026': como se escribe en el campo. */
export const fechaCampo = f => f ? f.split('-').reverse().join('-') : '';

/* El primer problema antes de enviar ({campo, texto}), o null. hoy: 'aaaa-mm-dd' (la fecha de quien mira). */
export function validar(k, hoy = iso(new Date())) {
  const m = pesos(k.monto);
  if (!limpio(k.monto)) return { campo: 'monto', texto: 'Escribe cuánto se pagó en total al terminar la obra.' };
  if (!m) return { campo: 'monto', texto: 'Escribe el monto en pesos, solo con números (por ejemplo 198.737.583).' };
  const f = fecha(k.fecha);
  if (!limpio(k.fecha)) return { campo: 'fecha', texto: 'Escribe el día en que terminó la obra.' };
  if (!f) return { campo: 'fecha', texto: 'Escribe la fecha como día-mes-año, por ejemplo 30-11-2026.' };
  if (f > hoy) return { campo: 'fecha', texto: `La obra no puede haber terminado después de hoy (${fechaCampo(hoy)}).` };
  const a = entero(k.atraso);
  if (!limpio(k.atraso)) return { campo: 'atraso', texto: 'Escribe los días de atraso: 0 si terminó a tiempo.' };
  if (a == null) return { campo: 'atraso', texto: 'Escribe los días de atraso con números, sin decimales.' };
  if (a > MAX_ATRASO) return { campo: 'atraso', texto: `Son más de ${num(MAX_ATRASO)} días: revisa el número.` };
  if (Number.isNaN(ppc(k.ppc))) return { campo: 'ppc', texto: 'Escribe un número de 0 a 100, por ejemplo 85. Si no lo sabes, déjalo en blanco.' };
  for (const [i, x] of k.aumentos.entries()) {
    if (vacio(x)) continue;
    const de = `En el aumento ${i + 1}`;
    if (!limpio(x.descripcion)) return { campo: `a${i}.descripcion`, texto: `${de}, cuéntame qué se agregó.` };
    if (limpio(x.descripcion).length > MAX_TEXTO) return { campo: `a${i}.descripcion`, texto: `${de}, la descripción puede tener hasta ${MAX_TEXTO} caracteres.` };
    if (!pesos(x.monto)) return { campo: `a${i}.monto`, texto: `${de}, escribe cuánto costó, en pesos y solo con números.` };
    if (!limpio(x.motivo)) return { campo: `a${i}.motivo`, texto: `${de}, cuéntame por qué se pagó.` };
    if (limpio(x.motivo).length > MAX_TEXTO) return { campo: `a${i}.motivo`, texto: `${de}, el motivo puede tener hasta ${MAX_TEXTO} caracteres.` };
  }
  if (limpio(k.nota).length > MAX_NOTA) return { campo: 'nota', texto: `La nota puede tener hasta ${num(MAX_NOTA)} caracteres.` };
  return null;
}
const vacio = x => !limpio(x.descripcion) && !limpio(x.monto) && !limpio(x.motivo) && !x.partida;

/* El cuerpo de POST …/cierre, ya validado. Los aumentos en blanco no van. */
export function cuerpo(k) {
  return {
    monto_final_clp: pesos(k.monto), fecha_termino: fecha(k.fecha), atraso_dias: entero(k.atraso),
    aumentos: k.aumentos.filter(x => !vacio(x)).map(x => ({ partida_codigo: x.partida || null,
      descripcion: limpio(x.descripcion), monto_clp: pesos(x.monto), motivo: limpio(x.motivo) })),
    ppc: ppc(k.ppc), nota: limpio(k.nota) || null
  };
}

/* Para «Corregir el cierre»: el formulario con lo que quedó guardado. c: el `cierre` de la respuesta. */
export const desdeGuardado = c => ({
  monto: formatoPesos(c.monto_final_clp), fecha: fechaCampo(c.fecha_termino), atraso: String(c.atraso_dias), nota: c.nota || '',
  ppc: c.ppc != null ? num(c.ppc, 1) : '',
  aumentos: (c.aumentos || []).map(a => ({ descripcion: a.descripcion, monto: formatoPesos(a.monto_clp), motivo: a.motivo, partida: a.partida_codigo || '' }))
});

/* El id del control de cada campo ('monto', 'a0.descripcion'…): adonde va el foco cuando tiene un aviso. */
export const control = campo => {
  const m = String(campo).match(/^a(\d+)\.(\w+)$/);
  return m ? `kA${m[1]}${m[2].charAt(0).toUpperCase()}${m[2].slice(1)}` : `k${campo.charAt(0).toUpperCase()}${campo.slice(1)}`;
};

/* campo: 'monto' | 'fecha' | 'atraso' | 'ppc' | 'nota' | 'a0.motivo'… | null (lo que respondió la API). */
export const avisoId = campo => `k-${String(campo || 'envio').replace('.', '-')}-aviso`;
const aviso = (k, campo) => k.error && k.error.campo === campo
  ? `<p class="aviso" id="${avisoId(campo)}" role="alert">${esc(k.error.texto)}</p>` : '';
const invalido = (k, campo) => k.error?.campo === campo ? ` aria-invalid="true" aria-describedby="${avisoId(campo)}"` : '';

/* Un campo de texto. nota: la ayuda bajo el campo (su id va en aria-describedby si no hay aviso). numerico: teclado de números. */
function campo(k, { nombre, etiqueta, valor, opcional = false, numerico = false, max = MAX_TEXTO, nota = '', i = null, extra = '' }) {
  const clave = i == null ? nombre : `a${i}.${nombre}`, id = control(clave), notaId = `${id}-n`;
  const describe = k.error?.campo === clave ? invalido(k, clave) : nota ? ` aria-describedby="${notaId}"` : '';
  return `<div class="campo"><label class="campo-e" for="${id}">${esc(etiqueta)}${opcional ? ' <small>(opcional)</small>' : ''}</label>
      <input type="text" id="${id}" data-accion="cierre-campo" data-campo="${esc(nombre)}"${i == null ? '' : ` data-i="${i}"`} maxlength="${max}"
        autocomplete="off" spellcheck="${numerico ? 'false' : 'true'}"${numerico ? ' inputmode="numeric"' : ''} value="${esc(valor)}"${describe}>
      ${nota ? `<small class="campo-n" id="${notaId}">${esc(nota)}</small>` : ''}${extra}${aviso(k, clave)}</div>`;
}

/* Bajo el monto final: cuánto se aleja de lo adjudicado, mientras se escribe. '' si no se sabe. */
export function diferencia(k) {
  const m = pesos(k.monto), adj = k.adjudicado;
  if (!m || !adj) return '';
  const d = m - adj, pct = d / adj * 100;
  if (!d) return 'Justo lo adjudicado.';
  return `${clp(Math.abs(d))} ${d > 0 ? 'más' : 'menos'} que lo adjudicado: ${d > 0 ? '+' : '−'}${num(Math.abs(pct), 1)} %.`;
}

/* Un aumento de obra. partidas: las del contrato [{codigo, partida}]; sin ellas, no se pregunta la partida. */
function aumentoHTML(k, x, i, partidas) {
  const partida = partidas?.length ? `<div class="campo">${selector({ id: `kA${i}Partida`, etiqueta: '¿De qué partida? (opcional)', accion: 'cierre-partida',
    valor: x.partida, attrs: ` data-i="${i}"`, opciones: [{ valor: '', texto: 'De ninguna en particular' },
      ...partidas.map(p => ({ valor: p.codigo, texto: p.partida || p.codigo }))] })}</div>` : '';
  return `<div class="aum" role="group" aria-labelledby="kA${i}-t"><b class="campo-e" id="kA${i}-t">Aumento ${i + 1}</b>
      ${campo(k, { nombre: 'descripcion', etiqueta: 'Qué se agregó', valor: x.descripcion, i })}
      ${campo(k, { nombre: 'monto', etiqueta: 'Cuánto costó', valor: x.monto, numerico: true, max: 20, i, nota: 'En pesos.' })}
      ${campo(k, { nombre: 'motivo', etiqueta: 'Por qué se pagó', valor: x.motivo, i })}
      ${partida}
      <div class="fu"><button type="button" data-accion="cierre-quitar" data-i="${i}">Quitar este aumento</button></div></div>`;
}

/* Lo de adentro del formulario: se vuelve a pintar solo, sin repetir la entrada de la escena. */
export function campos(k) {
  const adj = k.adjudicado ? `Adjudicaste ${clp(k.adjudicado)}.` : '';
  return `${campo(k, { nombre: 'monto', etiqueta: 'Cuánto se pagó en total', valor: k.monto, numerico: true, max: 20, nota: [adj, 'En pesos, con los aumentos incluidos.'].filter(Boolean).join(' '),
      extra: `<small class="campo-n" id="kMontoDif" aria-live="polite">${esc(diferencia(k))}</small>` })}
    ${campo(k, { nombre: 'fecha', etiqueta: 'Cuándo terminó', valor: k.fecha, numerico: true, max: 10, nota: 'Día-mes-año, por ejemplo 30-11-2026.' })}
    ${campo(k, { nombre: 'atraso', etiqueta: 'Días de atraso', valor: k.atraso, numerico: true, max: 4, nota: '0 si terminó a tiempo.' })}
    ${campo(k, { nombre: 'ppc', etiqueta: 'De lo que prometía hacer cada semana, ¿cuánto cumplía?', opcional: true, valor: k.ppc, numerico: true, max: 6, nota: 'De 0 a 100 %.' })}
    <div class="campo"><span class="campo-e">Aumentos de obra <small>(si hubo)</small></span>
      <small class="campo-n">${k.aumentos.length ? 'Uno por cada aumento que se pagó: qué fue, cuánto y por qué.' : 'Si se pagó algo fuera de lo adjudicado, agrégalo: así sé qué partidas crecieron.'}</small></div>
    ${k.aumentos.map((x, i) => aumentoHTML(k, x, i, k.partidas)).join('')}
    <div class="acc"><button type="button" id="kAgregar" data-accion="cierre-aumento">＋ Agregar un aumento</button></div>
    ${campo(k, { nombre: 'nota', etiqueta: 'Algo más que quieras que recuerde', valor: k.nota, opcional: true, max: MAX_NOTA })}
    ${aviso(k, null)}
    <div class="acc"><button class="si" type="submit">Guardar el cierre</button><button class="saltar" type="button" data-accion="salir-cierre">Volver sin cerrar</button></div>`;
}

/* k: S.cierre; quien: {oferente, corto} del adjudicado. */
export function formulario(k, quien) {
  return `<div class="dice"><div class="cod">Cierre del contrato · ${esc(quien.oferente)}</div>
    <h1>Cuéntame cómo terminó la obra con ${esc(quien.corto)}.</h1>
    <p>Lo comparo con lo adjudicado y lo sumo a lo que recuerdo de ${esc(quien.corto)}. Así la próxima licitación lo ve.</p>
    <form id="kForm" class="subir" data-accion="cerrar-contrato" novalidate>${campos(k)}</form></div>`;
}

export function cargando(quien) {
  return `<div class="dice" aria-busy="true"><div class="cod">Cierre del contrato · ${esc(quien.oferente)}</div>
    <h1>Déjame ver si ya anoté cómo terminó.</h1><p class="hace">Buscando en mis notas…</p></div>`;
}

export function guardando(quien) {
  return `<div class="dice" aria-busy="true"><div class="cod">Cierre del contrato · ${esc(quien.oferente)}</div>
    <h1>Anotando cómo terminó la obra con ${esc(quien.corto)}…</h1><p class="hace">Lo comparo con lo adjudicado y con lo que recuerdo.</p></div>`;
}

/* Sin poder saber si ya hay cierre (no es un 404): se reintenta. */
export function fallo(quien, e) {
  return `<div class="dice"><div class="cod">Cierre del contrato · ${esc(quien.oferente)}</div>
    <h1>No pude revisar mis notas.</h1><p class="aviso" role="alert">${esc(e?.message || 'Error desconocido.')}</p>
    <div class="acc"><button class="si" data-accion="cierre">Reintentar</button><button class="saltar" data-accion="salir-cierre">Volver</button></div></div>`;
}

/* La respuesta de POST o GET …/cierre en palabras de Archi. guardado: venía de antes (GET), no se acaba de anotar. */
export function resultado(k, quien) {
  const r = k.r, c = r.cierre || {}, f = cierreTxt(r, quien.corto), avisos = c.avisos || [];
  const anotado = k.guardado ? `Lo anoté ${cuando(c.registrado_en)}${c.autor && c.autor !== 'sin nombre' ? `, a nombre de ${c.autor}` : ''}.` : '';
  return `<div class="dice"><div class="cod">Cierre del contrato · ${esc(c.oferente || quien.oferente)}</div>
    <h1>${esc(f.titular)}</h1><p>${esc(f.detalle)}</p>
    <h2>Lo que recuerdo de ${esc(quien.corto)}</h2>
    ${[f.ficha, f.ppc, f.hallazgo, f.pondera].filter(Boolean).map(t => `<p>${esc(t)}</p>`).join('')}
    <h2>Lo que guarda ${esc(f.billiNombre)}</h2><p>${esc(f.billi)}</p>
    ${c.nota ? `<p>Tu nota: «${esc(c.nota)}».</p>` : ''}
    ${avisos.length ? `<h2>Al anotarlo noté</h2><ul class="chq">${avisos.map(a => `<li><p>${esc(a)}</p></li>`).join('')}</ul>` : ''}
    ${anotado || f.reemplazo ? `<div class="pesos">${esc([f.reemplazo, anotado].filter(Boolean).join(' '))}</div>` : ''}
    <div class="acc"><button class="si" data-accion="salir-cierre">Volver →</button><button class="saltar" data-accion="cierre-corregir">Corregir el cierre</button></div></div>`;
}
