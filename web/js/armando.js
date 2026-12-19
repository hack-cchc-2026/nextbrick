/* Armando, el guía. La primera vez que alguien entra, recorre la pantalla por sectores (la licitación, la cuadrilla,
   quién habla, qué encontró, tus botones, el contador, quién decide, sumar una cotización, Dell y Cady) y en cada uno
   explica para qué sirve. Después se vuelve a llamar con el botón «Armando» de la cabecera, o con ?guia=1 en la URL.

   Vive aparte de app.js a propósito: solo lee la pantalla (ids y clases que ya existen) y, para mostrar a Dell, hace el
   mismo clic que haría la persona en el muelle. No cambia ninguna decisión ni llama a la API. Las pruebas de tests/web
   importan app.js y no cargan este archivo. */

const VISTO = 'nb.armando.visto.v1';
const $ = s => document.querySelector(s);
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const espera = ms => new Promise(r => setTimeout(r, ms));
const quieto = () => matchMedia('(prefers-reduced-motion: reduce)').matches;

/* Armando: un ladrillo de NextBrick con casco de obra y su huincha de medir. Mismo trazo que la cuadrilla. */
const T = '#101014';
export const ARMANDO = `<svg viewBox="0 0 100 100" aria-hidden="true">
  <path d="M38 74V90M60 74V90" stroke="${T}" stroke-width="4.5" stroke-linecap="round"/>
  <ellipse cx="40" cy="93" rx="8" ry="4.5" fill="${T}"/><ellipse cx="62" cy="93" rx="8" ry="4.5" fill="${T}"/>
  <path d="M80 52l12-14" stroke="${T}" stroke-width="4" stroke-linecap="round"/>
  <rect x="86" y="26" width="12" height="12" rx="3" fill="#F2C230" stroke="${T}" stroke-width="2"/>
  <rect x="14" y="30" width="72" height="46" rx="8" fill="#C4502F"/>
  <path d="M14 53h72M38 30v23M62 53v23" stroke="#F4EFE8" stroke-width="2.4" opacity=".55"/>
  <path d="M18 31a32 22 0 0 1 64 0z" fill="#F2C230"/><rect x="10" y="27" width="80" height="7" rx="3.5" fill="#F2C230" stroke="${T}" stroke-width="2"/>
  <path d="M50 10v17" stroke="${T}" stroke-width="2" opacity=".35"/>
  <circle cx="40" cy="45" r="7.5" fill="#fff"/><circle cx="60" cy="45" r="7.5" fill="#fff"/>
  <circle cx="41.5" cy="46" r="3.6" fill="${T}"/><circle cx="61.5" cy="46" r="3.6" fill="${T}"/>
  <path d="M42 62q8 7 16 0" fill="none" stroke="#fff" stroke-width="3.2" stroke-linecap="round"/>
</svg>`;

/* Los sectores, en el orden en que se recorren. sel: lo que se ilumina (si son varios, el rectángulo que los contiene).
   antes: lo que hay que tener en pantalla para mostrarlo. Si el sector no está (por ejemplo, ya no quedan decisiones),
   se salta. */
const PASOS = [
  { id: 'hola', titulo: 'Hola, soy Armando.',
    texto: 'Te muestro cómo se usa NextBrick en dos minutos. NextBrick revisa las cotizaciones de un subcontrato antes de que adjudiques: una cuadrilla las lee, las compara con las demás y con lo que tu empresa ya pagó, y te pregunta lo que no puede resolver sola.',
    aprende: 'Tú decides y adjudicas. NextBrick propone y cita de dónde sacó cada cosa.' },
  { id: 'obra', sel: ['#obra'], titulo: 'La licitación que estás revisando',
    texto: 'Aquí ves el subcontrato: la especialidad y la obra. Si hay más de una licitación, haz clic en el nombre para cambiar, copiar una o crear una nueva con su itemizado.',
    aprende: 'Cada licitación es un subcontrato con sus oferentes. Todo lo que ves abajo es de esta licitación.' },
  { id: 'muelle', sel: ['#muelle'], titulo: 'La cuadrilla: seis integrantes, una tarea cada uno',
    texto: 'Uni ordena y codifica cada línea. Compi compara cantidades y condiciones. Billi compara precios con lo que ya pagaste. Archi recuerda cómo le fue a la empresa con cada proveedor. Dell pondera y recomienda. Cady, después de adjudicar, revisa si la vivienda cabe en el lote.',
    aprende: 'El número sobre cada uno es cuántas decisiones te deja. Haz clic en un integrante para ir a sus pendientes.' },
  { id: 'lado', sel: ['.escena .lado'], antes: hallazgo, titulo: 'Quién te está hablando',
    texto: 'El integrante de turno se queda a la izquierda, con su nombre y su tarea. La pantalla toma su color, así siempre sabes quién te habla.',
    aprende: 'Abre «¿De dónde saca esto?» para ver qué mira, de dónde saca la información y cuándo te avisa. Revísalo antes de decidir algo importante.' },
  { id: 'dice', sel: ['.escena .dice .cod', '.escena .dice h1', '.escena .dice > p', '.escena .dice .fu'], antes: hallazgo, titulo: 'Lo que encontró, en una frase',
    texto: 'Arriba, el código NextBrick de la partida y el oferente. Al medio, el hallazgo en grande. Debajo, la evidencia: el archivo, la hoja y la fila de donde salió.',
    aprende: 'Si la evidencia no te convence, abre el archivo del oferente en esa fila. Nada de lo que dice NextBrick sale sin su fuente.' },
  { id: 'acciones', sel: ['#acciones'], antes: hallazgo, titulo: 'Aquí decides tú',
    texto: 'Confirmas o descartas lo que te propone. «Preguntarle al oferente» arma un borrador de consulta que tú copias y envías: NextBrick no manda nada solo. «Verlo después» lo deja pendiente y pasa al siguiente.',
    aprende: 'Cuando corriges a Uni, aprende el sinónimo y la próxima vez no te vuelve a preguntar.' },
  { id: 'prog', sel: ['#prog'], titulo: 'Cuánto te falta',
    texto: 'El contador dice cuántas decisiones te esperan en toda la licitación. Cuando llega a «Todo revisado», Dell ya puede recomendar con todo resuelto.',
    aprende: 'No hace falta hacerlo de una vez: lo pendiente queda guardado para cuando vuelvas.' },
  { id: 'quien', sel: ['#quien'], titulo: 'Firma tus decisiones',
    texto: 'Escribe tu nombre una vez. Archi anota quién decidió qué y cuándo, y lo puedes revisar en «Ver quién decidió qué».',
    aprende: 'Ese registro sirve para explicar la adjudicación al mandante o a quien te reemplace.' },
  { id: 'sumar', sel: ['#sumar'], titulo: '¿Llegó otra cotización?',
    texto: 'Súmala aquí en Excel, CSV o PDF. Uni la lee al llegar y la cuadrilla la vuelve a cruzar con las demás.',
    aprende: 'Para una demo segura, sube Excel o CSV: se leen sin depender del modelo de lenguaje.' },
  { id: 'dell', sel: ['.escena .dice'], antes: () => integranteEnPantalla('dell'), titulo: 'Dell recomienda. Tú adjudicas.',
    texto: 'Dell pondera lo que encontraron los demás con el criterio del mandante y ordena las ofertas. Explica por qué la más barata no siempre queda primera. Desde aquí descargas el cuadro comparativo en Excel y el informe de adjudicación en PDF.',
    aprende: 'Cambia el criterio para ver cómo se mueve el ranking. Dell nunca adjudica: ese botón es tuyo.' },
  { id: 'cady', sel: ['#muelle .m[data-id="cady"]'], titulo: 'Después de adjudicar: Cady',
    texto: 'Cady toma la vivienda adjudicada y la pone en el lote. Revisa el plan regulador, la OGUC y la aprobación Minvu, te muestra el plano y te deja descargar el DXF.',
    aprende: 'Cuando algo hay que confirmarlo con la Dirección de Obras, Cady lo dice en vez de suponerlo.' },
  { id: 'fin', sel: ['#armandoBtn', '#masBtn'], titulo: 'Listo. Ya puedes partir.',
    texto: 'Empieza por la primera decisión que te espera. Si te pierdes, haz clic en «Armando» aquí arriba (en el teléfono, dentro de «⋯») y te vuelvo a mostrar todo.',
    aprende: '«↻ Repetir» vuelve a mostrar la llegada de las cotizaciones desde cero.' }
];

const G = { abierto: false, i: 0, pasos: [], volverA: null, foco: null, pidiendo: 0 };

/* ---------- lo que hay en pantalla ---------- */

const visible = el => !!el && !el.closest('[hidden]') && el.getClientRects().length > 0;
const objetivos = p => (p.sel || []).flatMap(s => [...document.querySelectorAll(s)]).filter(visible);
const listo = () => {
  const b = [...document.querySelectorAll('#muelle .m')];
  return b.length > 0 && b.some(x => !x.disabled);
};
const actualId = () => $('#muelle .m[aria-current="true"]')?.dataset.id || null;

async function hasta(cond, ms = 3000) {
  const fin = Date.now() + ms;
  while (Date.now() < fin) { if (cond()) return true; await espera(80); }
  return cond();
}

/* Para los sectores del hallazgo: si la pantalla no muestra uno con decisión, va al primer integrante con pendientes. */
async function hallazgo() {
  if ($('#acciones [data-accion="decidir"]')) return;
  const b = $('#muelle .m.pend:not([disabled])');
  if (!b) return;
  b.click();
  await hasta(() => $('#acciones [data-accion="decidir"]'));
}

async function integranteEnPantalla(id) {
  if (actualId() === id) return;
  const b = $(`#muelle .m[data-id="${id}"]:not([disabled])`);
  if (!b) return;
  b.click();
  await hasta(() => actualId() === id && $('.escena .dice'));
  await espera(250);   // que termine de llegar la escena antes de iluminarla
}

/* ---------- la capa ---------- */

function capa() {
  let v = $('#armando');
  if (v) return v;
  v = document.createElement('div');
  v.id = 'armando';
  v.hidden = true;
  v.innerHTML = `<div class="arm-foco" aria-hidden="true"></div>
    <div class="arm-tarjeta" role="dialog" aria-modal="true" aria-labelledby="armT" aria-describedby="armX"></div>`;
  document.body.append(v);
  v.addEventListener('click', e => {
    const a = e.target.closest('[data-arm]')?.dataset.arm;
    if (a === 'sig') mover(+1);
    else if (a === 'ant') mover(-1);
    else if (a === 'fin') cerrar();
  });
  v.addEventListener('keydown', teclas);
  return v;
}

function tarjetaHTML(p, n, total) {
  const primero = p.id === 'hola', ultimo = n === total;
  const puntos = Array.from({ length: total }, (_, k) => `<i${k + 1 === n ? ' class="on"' : ''}></i>`).join('');
  return `<div class="arm-cab"><span class="arm-mono">${ARMANDO}</span>
      <span><b>Armando</b><small>${primero ? 'tu guía en NextBrick' : `Paso ${n - 1} de ${total - 1}`}</small></span></div>
    <h2 id="armT" tabindex="-1">${esc(p.titulo)}</h2>
    <p id="armX">${esc(p.texto)}</p>
    <p class="arm-aprende"><b>${primero ? 'Lo importante' : 'Para qué te sirve'}</b>${esc(p.aprende)}</p>
    <div class="arm-pie">
      ${primero ? '' : `<span class="arm-puntos" aria-hidden="true">${puntos}</span>`}
      ${ultimo ? '' : `<button type="button" class="arm-salto" data-arm="fin">${primero ? 'Ahora no' : 'Saltar la guía'}</button>`}
      ${primero ? '' : '<button type="button" data-arm="ant">← Atrás</button>'}
      <button type="button" class="arm-si" data-arm="${ultimo ? 'fin' : 'sig'}">${primero ? 'Muéstrame cómo' : ultimo ? 'Empezar' : 'Siguiente →'}</button>
    </div>`;
}

/* El foco es un rectángulo con una sombra enorme: oscurece todo menos el sector. Sin sector, se achica al centro. */
function ubicar() {
  if (!G.abierto) return;
  const p = G.pasos[G.i], v = $('#armando'), f = v.querySelector('.arm-foco'), t = v.querySelector('.arm-tarjeta');
  const els = objetivos(p);
  const W = innerWidth, H = innerHeight, M = 12, pad = 8;
  let r = null;
  if (els.length) {
    /* Lo que vive dentro de la escena (que hace scroll) se recorta a lo visible de la escena, sin pisar el muelle. */
    const rs = els.map(e => {
      const q = e.getBoundingClientRect(), c = e.closest('.escena')?.getBoundingClientRect();
      return c ? { left: q.left, right: q.right, top: Math.max(q.top, c.top), bottom: Math.min(q.bottom, c.bottom) } : q;
    });
    const x1 = Math.max(4, Math.min(...rs.map(q => q.left)) - pad), y1 = Math.max(4, Math.min(...rs.map(q => q.top)) - pad);
    const x2 = Math.min(W - 4, Math.max(...rs.map(q => q.right)) + pad), y2 = Math.min(H - 4, Math.max(...rs.map(q => q.bottom)) + pad);
    r = { x: x1, y: y1, w: x2 - x1, h: y2 - y1 };
  }
  Object.assign(f.style, r
    ? { left: `${r.x}px`, top: `${r.y}px`, width: `${r.w}px`, height: `${r.h}px`, opacity: 1 }
    : { left: `${W / 2}px`, top: `${H / 2}px`, width: '0px', height: '0px', opacity: 1 });
  v.classList.toggle('sin-sector', !r);

  /* La tarjeta: centrada si no hay sector; si no, abajo o arriba del sector (donde quepa), o al costado si es alto. */
  const tw = t.offsetWidth, th = t.offsetHeight;
  let x, y;
  if (!r) { x = (W - tw) / 2; y = (H - th) / 2; }
  else if (W < 700) { x = M; y = r.y + r.h / 2 > H / 2 ? M : H - th - M; }
  else if (r.y + r.h + M + th <= H - M) { x = r.x + r.w / 2 - tw / 2; y = r.y + r.h + M; }
  else if (r.y - M - th >= M) { x = r.x + r.w / 2 - tw / 2; y = r.y - M - th; }
  else if (r.x + r.w + M + tw <= W - M) { x = r.x + r.w + M; y = r.y + r.h / 2 - th / 2; }
  else if (r.x - M - tw >= M) { x = r.x - M - tw; y = r.y + r.h / 2 - th / 2; }
  else { x = (W - tw) / 2; y = H - th - M; }
  t.style.left = `${Math.round(Math.max(M, Math.min(x, W - tw - M)))}px`;
  t.style.top = `${Math.round(Math.max(M, Math.min(y, H - th - M)))}px`;
}

async function mostrar(i, dir = 1) {
  const pedido = ++G.pidiendo;
  const v = capa();
  /* Busca el siguiente sector que esté en pantalla (antes, lo prepara); los que no están se saltan. */
  for (; i >= 0 && i < G.pasos.length; i += dir) {
    const p = G.pasos[i];
    v.classList.add('moviendo');
    if (p.antes) await p.antes();
    if (pedido !== G.pidiendo || !G.abierto) return;
    if (!p.sel || objetivos(p).length) break;
  }
  if (i < 0 || i >= G.pasos.length) return dir > 0 ? cerrar() : mostrar(0, 1);
  G.i = i;
  const p = G.pasos[i];
  const el = objetivos(p)[0];
  if (el && !p.sel[0].startsWith('#muelle') && !p.sel[0].startsWith('#armando')) el.scrollIntoView({ block: 'nearest', behavior: quieto() ? 'auto' : 'smooth' });
  const visibles = G.pasos.filter((q, k) => k === 0 || !q.sel || q.antes || objetivos(q).length || k === i);
  v.querySelector('.arm-tarjeta').innerHTML = tarjetaHTML(p, Math.max(1, visibles.indexOf(p) + 1), visibles.length);
  await espera(quieto() ? 0 : 60);
  ubicar();
  v.classList.remove('moviendo');
  v.querySelector('#armT').focus({ preventScroll: true });
}

function mover(d) { if (G.abierto) mostrar(G.i + d, d); }

function teclas(e) {
  if (e.key === 'Escape') { e.preventDefault(); cerrar(); return; }
  if (e.key === 'ArrowRight') { e.preventDefault(); mover(+1); return; }
  if (e.key === 'ArrowLeft') { e.preventDefault(); mover(-1); return; }
  if (e.key === 'Tab') {   // el foco no sale de la tarjeta
    const bs = [...$('#armando .arm-tarjeta').querySelectorAll('button')];
    if (!bs.length) return;
    const i = bs.indexOf(document.activeElement);
    if (e.shiftKey && i <= 0) { e.preventDefault(); bs.at(-1).focus(); }
    else if (!e.shiftKey && i === bs.length - 1) { e.preventDefault(); bs[0].focus(); }
  }
}

export async function abrir() {
  if (G.abierto) return;
  await hasta(listo, 30000);
  G.abierto = true;
  G.foco = document.activeElement;
  G.volverA = actualId();
  G.pasos = PASOS;
  const v = capa();
  v.hidden = false;
  document.body.classList.add('con-armando');
  mostrar(0, 1);
}

export function cerrar() {
  if (!G.abierto) return;
  G.abierto = false;
  G.pidiendo++;
  try { localStorage.setItem(VISTO, new Date().toISOString()); } catch { /* sin almacenamiento, la guía vuelve a salir */ }
  $('#armando').hidden = true;
  document.body.classList.remove('con-armando');
  /* Vuelve con quien estaba la persona antes de la guía. */
  if (G.volverA && actualId() !== G.volverA) $(`#muelle .m[data-id="${G.volverA}"]:not([disabled])`)?.click();
  ($('#armandoBtn') || G.foco)?.focus?.();
}

/* ---------- arranque ---------- */

function boton() {
  if ($('#armandoBtn')) return;
  const b = document.createElement('button');
  b.id = 'armandoBtn';
  b.type = 'button';
  b.setAttribute('aria-label', 'Abrir la guía de Armando: cómo se usa NextBrick');
  b.innerHTML = `<span class="arm-mini" aria-hidden="true">${ARMANDO}</span>Armando`;
  b.addEventListener('click', abrir);
  const rep = $('#rep');
  rep ? rep.before(b) : $('.top > span:last-child')?.append(b);
}

addEventListener('resize', () => ubicar());
document.addEventListener('scroll', () => ubicar(), true);

function iniciar() {
  boton();
  let visto = null;
  try { visto = localStorage.getItem(VISTO); } catch { /* sigue */ }
  const pide = new URLSearchParams(location.search).has('guia');
  /* En la portada de obras (inicio.js) no sale: sale al entrar por primera vez a una licitación. */
  if (document.body.classList.contains('en-inicio') || document.body.classList.contains('en-intro') || !new URLSearchParams(location.search).has('licitacion')) return;
  const accion = document.body.dataset.accion || new URLSearchParams(location.search).get('accion');
  if (accion && !accion.startsWith('ver-') && accion !== 'revisar') return;   // entra a sumar, crear o copiar: no se cruza con el formulario
  if (pide || !visto) abrir();
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', iniciar);
else iniciar();
