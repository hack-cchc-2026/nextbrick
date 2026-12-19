/* Cady (pasos 07–10): lo que dice del lote, como HTML. Funciones puras: el estado vive en app.js (S.cady).
   Todo dato pasa por esc(); los enlaces, por enlace() (solo http(s)). Cady informa: no pide decisiones. */

import { esc, num } from './frases.js';
import { enlace } from './evidencia.js';
import { selector } from './selector.js';

export const REGIMENES = { general: 'Norma general', art_6_2_9: 'Art. 6.2.9' };

const VEREDICTOS = {
  cabe: q => `Revisé ${q} en el lote y cabe.`,
  cabe_con_complementos: q => `Revisé ${q} en el lote: cabe, con complementos.`,
  cabe_sujeto_a_confirmacion: q => `Revisé ${q} en el lote: cabe, pero hay cosas por confirmar.`,
  faltan_datos: q => `Me faltan datos para saber si ${q} cabe en este lote.`,
  no_cabe: q => `Revisé ${q} en el lote y no cabe.`
};

/* La vivienda por su nombre («el «Edificio 5 pisos (20 departamentos)»»), o «la vivienda» si no se sabe cuál es. */
export const laVivienda = vit => vit?.nombre ? `«${vit.nombre}»` : 'la vivienda';

/* El titular en primera persona, con la vivienda elegida; si el motor trae un veredicto nuevo, su propio titular. */
export const titular = (g, vit = null) => VEREDICTOS[g.veredicto]?.(laVivienda(vit)) || String(g.titular || '');

const ESTADOS = { cumple: 'Cumple', no_cumple: 'No cumple', requiere_complemento: 'Pide complemento',
  sin_dato: 'Sin dato', por_confirmar: 'Por confirmar' };

const UNIDADES = { m2: 'm²', coeficiente: '' };
const medida = (v, u) => {
  if (v == null || v === '') return '';
  if (u === 'zona') return `zona ${v}`;
  const n = typeof v === 'number' ? num(v) : String(v);
  return [n, UNIDADES[u] ?? u ?? ''].filter(Boolean).join(' ');
};

/* La historia del lote en una línea: su primera oración. */
const oraciones = s => String(s || '').split(/(?<=\.)\s+(?=[A-ZÁÉÍÓÚÑ¿«])/);
const primera = s => oraciones(s)[0];
/* Bajo el selector, lo que es el lote: si la historia parte con el veredicto («Aquí la VIT … cabe con la norma general.»),
   lo dice el titular (y la comparación entre regímenes): va la oración siguiente. */
export const loteEnUna = s => { const os = oraciones(s); return /\bcabe\b/i.test(os[0]) && os[1] ? os[1] : os[0]; };
/* Si la vivienda a la vista cabe en el lote, por su semáforo en /inicio (sin semáforo, nada). */
export const CABE = { verde: 'cabe', amarillo: 'cabe con complementos', gris: 'faltan datos', rojo: 'no cabe' };
/* «(aquí cabe)» en el nombre del lote vale para la vivienda de siempre: con el semáforo de la elegida, sobra. */
export const nombreLote = l => {
  const n = CABE[l.semaforo] ? l.nombre.replace(/\s*\(aquí cabe\)/, '') : l.nombre;
  return (n.startsWith(l.comuna) ? n : `${n} (${l.comuna})`) + (l.fuera_de_region ? ` · otra región (${l.region_nombre})` : '')
    + (CABE[l.semaforo] ? ` · ${CABE[l.semaforo]}` : '');
};

/* Los lotes de /inicio como los de /lotes, en su orden, marcados si son de otra región y con su semáforo para la vivienda
   pedida. lotes: GET /lotes, solo para la historia. */
export const lotesDeInicio = (ini, lotes = []) => (ini.lotes?.candidatos || []).map(c => ({ id: c.lote, nombre: c.nombre,
  comuna: c.comuna, historia: lotes.find(l => l.id === c.lote)?.historia, fuera_de_region: c.fuera_de_region, region_nombre: c.region_nombre,
  semaforo: c.semaforo }));

/* Si ningún lote de la región sirve para la vivienda pero hay lotes en otras regiones: /inicio no los mezcla, así que
   Cady pide /comparar y busca el primero de otra región donde quepa. ini: /inicio; filas: las de /comparar. */
const SIRVE = ['verde', 'amarillo'];
export const buscarFuera = ini => !!ini?.lotes?.hay_en_region && ini.lotes.otras_regiones > 0
  && !(ini.lotes.candidatos || []).some(c => SIRVE.includes(c.semaforo));
export const fueraQueSirve = filas => (filas || []).find(f => f.fuera_de_region && SIRVE.includes(f.semaforo)) || null;

/* La vivienda: nombre, fabricante y pisos. */
const textoVit = v => `${v.nombre} · ${v.fabricante}${v.pisos ? ` · ${v.pisos === 1 ? '1 piso' : `${v.pisos} pisos`}` : ''}`;

/* Bajo el título, en breve y en primera persona: si la licitación está adjudicada, qué tiene que ver con una vivienda y
   con qué vivienda trabajo (las frase_corta de /inicio; la frase entera de la relación va en el panel). Si /inicio no
   respondió, que se sepa que no son su región ni sus precios. */
function contexto(k) {
  if (k.ini?.caido) return '<div class="pesos">No pude leer la licitación: uso la vivienda y los lotes de siempre, sin su región ni sus precios.</div>';
  const i = k.inicio;
  if (!i) return '';
  const t = [i.licitacion?.adjudicacion_frase, i.relacion?.frase_corta ?? primera(i.relacion?.frase),
    i.proyecto_tipo?.frase_corta, ...(i.avisos || [])].filter(Boolean).join(' ');
  return t ? `<div class="pesos">${esc(t)}</div>` : '';
}

/* En el panel «¿De dónde saca esto Cady?»: la relación con la licitación, entera. */
export const deLaLicitacion = k => k.inicio?.relacion?.frase
  ? `<div><b>De esta licitación</b>${esc(k.inicio.relacion.frase)}</div>` : '';

const uf = v => `${num(v, 2)} UF`;

export function espera() {
  return `<div class="dice"><div class="cod">La vivienda en el lote</div>
    <h1>Espero la adjudicación para revisar la vivienda del proyecto en su lote.</h1>
    <p>La licitación adjudica partidas, no la vivienda. La vivienda del proyecto ya está definida y su sistema está aprobado por el Minvu, así que no la muevo ni le cambio piezas. Cuando adjudiques con Dell, reviso qué le pide el lote según el plan regulador, la OGUC y la aprobación Minvu, y qué materiales o complementos hacen falta: fundación, aislación o conexión sanitaria. Te muestro el plano y te dejo descargar el DXF.</p>
    <div class="acc"><button class="si" data-accion="dell">Ir a adjudicar con Dell →</button><button class="saltar" data-accion="despues">Seguir →</button></div></div>`;
}

/* Lote y régimen: el lote en un selector (son muchos), el régimen con los botones de los presets de Dell. Debajo, lo que
   dice /inicio de los lotes (un aviso si la región de la licitación no tiene), cómo los ordena si parte del criterio no
   se mide en un lote (pesos.frase, con el «integral») y, con el resultado r, si el lote es de otra región (salvo que la región
   no tenga lotes: eso ya lo dijo el aviso). */
function selectores(k, r = null) {
  const l = k.lotes?.find(x => x.id === k.lote), m = k.inicio?.lotes, otra = r?.licitacion?.aviso_region;
  const pesos = k.inicio?.pesos?.no_aplican?.length ? k.inicio.pesos.frase : '';
  const vits = k.vits?.length > 1 ? selector({ id: 'cVit', etiqueta: 'Vivienda', accion: 'vivienda', valor: k.vitId,
    opciones: k.vits.map(v => ({ valor: v.id, texto: textoVit(v) })) }) : '';
  return `<div class="crit" role="group" aria-label="${vits ? 'Vivienda, lote y régimen' : 'Lote y régimen'}">${vits}${selector({ id: 'cLote', etiqueta: 'Lote', accion: 'lote', valor: k.lote,
      opciones: (k.lotes || []).map(x => ({ valor: x.id, texto: nombreLote(x) })) })}
      ${Object.entries(REGIMENES).map(([r, txt]) =>
        `<button id="cR-${esc(r)}" data-accion="regimen" data-r="${esc(r)}" aria-pressed="${r === k.regimen}">${esc(txt)}</button>`).join('')}</div>
    ${m?.mensaje ? `<p class="lotes ${m.hay_en_region === false ? 'aviso' : 'pesos'}">${esc(m.mensaje)}</p>` : ''}
    ${enOtraRegion(k)}
    ${pesos ? `<p class="lotes pesos">${esc(pesos)}</p>` : ''}
    ${l?.historia ? `<div class="pesos una" title="${esc(l.historia)}">${esc(loteEnUna(l.historia))}</div>` : ''}
    ${otra && m?.hay_en_region !== false ? `<div class="pesos">${esc(otra)}</div>` : ''}`;
}

/* Con la vivienda elegida ningún lote de la región sirve, pero en otra región sí: Cady lo dice y ofrece verlo en la página
   de cruce (aquí no se mezclan lotes de otra región). k.fuera: {fila de /comparar, url de /match} o null. */
function enOtraRegion(k) {
  const f = k.fuera?.fila;
  if (!f || !k.inicio?.lotes) return '';
  const region = k.inicio.lotes.region_nombre ? `la Región de ${k.inicio.lotes.region_nombre}` : 'la región de la licitación';
  const dice = `Con ${laVivienda(k.vit)}, ningún lote de ${region} sirve. En ${f.comuna}, en otra región, sí ${CABE[f.semaforo]}`;
  return `<p class="lotes aviso">${esc(dice)}${k.fuera.url
    ? `: <a href="${esc(k.fuera.url)}" target="_blank" rel="noopener">te lo muestro en la página donde los cruzo todos</a> (en otra pestaña).` : '.'}</p>`;
}

const cabecera = k => `<div class="cod">La vivienda en el lote${k.vit ? ` · VIT ${esc(k.vit.nombre)} (${esc(k.vit.fabricante)})` : ''}</div>`;

export function cargando(k) {
  return `<div class="dice" aria-busy="true">${cabecera(k)}
    <h1>Estoy revisando ${esc(laVivienda(k.vit))} en el lote…</h1>${contexto(k)}${k.lotes ? selectores(k) : ''}</div>`;
}

/* El /verificar del lote falló: los selectores quedan, para elegir otro lote o reintentar. */
export function fallo(k, e) {
  return `<div class="dice">${cabecera(k)}<h1>No pude revisar ${esc(laVivienda(k.vit))} en este lote.</h1>${contexto(k)}${selectores(k)}
    <div class="acc" role="alert"><p>${esc(e?.message || 'Error desconocido')}</p><button class="si" data-accion="reintentar">Reintentar</button></div></div>`;
}

/* La región aprobada trae sus códigos en valor y limite, y su nombre en valor_texto y limite_texto (si vienen). */
const regiones = c => [c.valor_texto && `Lote: ${c.valor_texto}`, c.limite_texto && `aprobada para: ${c.limite_texto}`]
  .filter(Boolean).join(' · ');

function chequeo(c) {
  const v = medida(c.valor, c.unidad), lim = medida(c.limite, c.unidad);
  const cifras = regiones(c) || (v && lim ? `${v} · límite ${lim}` : c.unidad ? v : '');   // un valor suelto sin unidad (un código) no dice nada
  const fuente = c.fuente?.texto ? `Fuente: ${enlace(c.fuente.texto, c.fuente.url)}` : '';
  return `<li><span class="est ${esc(c.estado)}">${esc(ESTADOS[c.estado] || c.estado)}</span><b>${esc(c.titulo || c.texto)}</b>
    <p>${esc(c.frase)}</p>${cifras || fuente ? `<small>${[esc(cifras), fuente].filter(Boolean).join(' · ')}</small>` : ''}</li>`;
}

/* Primero lo que no cumple; lo que cumple, plegado en una línea. */
function chequeos(g) {
  const todos = [...(g.chequeos || []), ...(g.condiciones_regimen || [])];
  const falla = todos.filter(c => c.estado !== 'cumple'), ok = todos.filter(c => c.estado === 'cumple');
  const noAplican = (g.no_aplican || []).map(x => x.titulo);
  return `<h2>Lo que revisé</h2>
    ${falla.length ? `<ul class="chq">${falla.map(chequeo).join('')}</ul>` : ''}
    ${ok.length ? `<details class="ev refpub"><summary>${ok.length === 1 ? '1 norma cumple' : `${ok.length} normas cumplen`}</summary>
      <ul class="chq">${ok.map(chequeo).join('')}</ul></details>` : ''}
    ${noAplican.length ? `<div class="pesos">Con este régimen no se aplican: ${esc(noAplican.join(', '))}.</div>` : ''}`;
}

function complementos(g) {
  const fichas = g.fichas || [];
  if (!fichas.length) return `<h2>Complementos</h2><div class="pesos">El lote no le pide complementos a la vivienda.</div>`;
  const ficticio = g.precios_ficticios ? ` <small>${esc(g.etiqueta_precios || 'precios de ejemplo (ficticios)')}</small>` : '';
  const costo = v => v == null ? 'sin precio' : uf(v);
  return `<h2>Complementos</h2><ul class="chq">${fichas.map(f => {
    const barata = (f.alternativas || []).filter(a => (f.combinacion_mas_barata || []).includes(a.id)).map(a => a.titulo);
    return `<li><span class="uf">desde ${esc(costo(f.costo_minimo_uf))}${ficticio}</span><b>${esc(f.titulo)}</b>
      <p>${esc((f.motivo || []).join(' '))}</p>${barata.length ? `<small>La alternativa más barata: ${esc(barata.join(' + '))}</small>` : ''}</li>`;
  }).join('')}</ul>
    <div class="pesos">Total: ${esc(costo(g.costo_complementos_uf))}${ficticio}, sumando la alternativa más barata de cada uno.</div>`;
}

/* Abrir en AutoCAD: lo que va pasando con el pedido, en palabras de Cady. p: S.autocad.pedido (null: nada que decir).
   estado: enviando | esperando (falta NBRUN, o AutoCAD lo toma solo) | pasos (el modo un clic del puente: p.paso) |
   abierto (el puente abrió AutoCAD con la lámina ya dibujada) | sin_abrir (no pudo abrirlo: p.error, lo que dijo) |
   dibujado (p.escucha: si AutoCAD quedó atento a lo próximo; 'libre': dibuja y suelta; null: no se sabe) | tarde | error (p.error).
   p.movido: lo último que AutoCAD verificó después (NBMUEVE o NBVERIFICA), si el puente lo cuenta.
   La instrucción del puente solo se muestra si hay que escribir un comando: con NBESCUCHA (o teclas) AutoCAD lo toma solo. */
const SOLO = /NBESCUCHA|Enviado/;
/* «use "Abrir en AutoCAD"»: el consejo del puente para quien no está en esta escena; aquí ese botón es el que se apretó. */
const CIRCULAR = /Abrir en AutoCAD/;
const punto = s => String(s || '').trim().replace(/([^.…!?])$/, '$1.');
const PASOS = {
  abriendo: 'Estoy abriendo AutoCAD con la lámina. No escribas en AutoCAD mientras tanto…',
  cargando: 'Estoy cargando Brickies en AutoCAD. No escribas en AutoCAD mientras tanto…',
  dibujando: 'Lo estoy dibujando en AutoCAD…',
  escuchando: 'Ya está dibujado. Estoy dejando AutoCAD atento a lo próximo que mandes…'
};
/* Lo que hay que hacer cuando falla cada paso del modo un clic (o de dibuja y suelta). */
const POR_PASO = {
  abriendo: 'AutoCAD no terminó de abrir la lámina. Cuando esté abierto, vuelve a intentarlo.',
  cargando: 'No pude cargar Brickies en AutoCAD. Si apareció un aviso de seguridad, elige «Cargar»; si no, cárgalo tú (APPLOAD → nextbrick.lsp) y vuelve a intentarlo.',
  dibujando: 'AutoCAD no terminó de dibujarlo. Escribe NBRUN en AutoCAD.',
  escuchando: 'Ya está dibujado en AutoCAD, pero AutoCAD no quedó atento a lo próximo: para eso, escribe NBESCUCHA en AutoCAD.'
};
/* Por qué falló, si el puente lo dice: vale para cualquier paso. El primero que calza. */
const CAUSAS = [
  [/hace un momento/, 'El intento anterior falló hace un momento. Espera unos segundos y vuelve a intentarlo.'],
  [/Accesibilidad/, 'Este computador no me deja escribir en AutoCAD. Dale permiso en Ajustes del Sistema → Privacidad y seguridad → Accesibilidad a la app donde corre el programa que me conecta con AutoCAD, y vuelve a intentarlo.'],
  [/diálogo|aviso abierto/, 'AutoCAD tiene una ventana de aviso abierta y no escribí nada. Ciérrala y vuelve a intentarlo.'],
  [/no quedó al frente/, 'AutoCAD no quedó al frente y no escribí nada. Déjalo a la vista y vuelve a intentarlo.'],
  [/no está abierto|ninguna ventana/, 'AutoCAD se cerró antes de terminar. Ábrelo y vuelve a intentarlo.']
];
/* Un puente anterior a la 1.4 no dice qué paso falló: se deduce de su texto. */
const PASO_EN_TEXTO = [[/confirmó que cargó/, 'cargando'], [/no terminó de abrir/, 'abriendo'], [/no terminó de dibujar/, 'dibujando']];
/* txt: el paso_txt del puente; fallido: su paso_fallido (puente 1.4), o null para deducirlo del texto. */
export const fallaUnClic = (txt, fallido = null) => {
  const t = String(txt || '');
  const causa = CAUSAS.find(([re]) => re.test(t));
  if (causa) return causa[1];
  const paso = fallido ?? PASO_EN_TEXTO.find(([re]) => re.test(t))?.[1];
  const dijo = /no lo dibujó:\s*(.+)/.exec(t)?.[1];   // AutoCAD respondió con un error propio: se dice tal cual
  if (paso === 'dibujando' && dijo && !/no terminó de dibujar/.test(t)) return punto(dijo);   // autocadTxt antepone «No lo pude dibujar…»
  return POR_PASO[paso] || `No pude terminar en AutoCAD. ${punto(t.replace(/^No se pudo \([^)]*\):\s*/, '')) || 'AutoCAD no lo dibujó.'}`;
};
/* El paso en que va el pedido: en el puente 1.4, el de su lista que está en curso; si no, el que dice. */
export const pasoEnCurso = r => (r.pasos || []).find(x => x.estado === 'en_curso')?.id || r.paso;
/* Si AutoCAD quedó atento tras dibujar. Puente 1.4: escuchando y modo (en dibuja y suelta queda libre, y es lo esperado);
   uno anterior: su texto. true | false | 'libre' | null (no se sabe, o el modo manual, que nunca lo deja atento). */
export const escuchaTras = (r, v14) => v14
  ? r.escuchando ? true : r.modo === 'teclas' ? 'libre' : r.modo === 'un_clic' ? false : null
  : /no quedó escuchando/.test(r.paso_txt || '') ? false : /quedó escuchando/.test(r.paso_txt || '') ? true : null;
/* El puente cuenta su versión del contrato desde la 1.4 (version_puente en /autocad/estado). */
export const puente14 = info => parseFloat(info?.version_puente) >= 1.4;
/* Con AutoCAD cerrado, el puente intentó abrirlo y no pudo (no está instalado donde lo busca, o macOS no lo abrió). */
const sinAbrir = err => /No encontré AutoCAD/.test(String(err || ''))
  ? 'No encontré AutoCAD en este computador. Ábrelo y vuelve a intentarlo; si igual no lo encuentro, descarga el DXF y ábrelo en AutoCAD.'
  : 'No pude abrir AutoCAD. Ábrelo y vuelve a intentarlo.';
const AHORA = { cabe: 'cabe', cabe_con_complementos: 'cabe, con complementos', cabe_sujeto_a_confirmacion: 'cabe, pero hay cosas por confirmar',
  faltan_datos: 'me faltan datos para saber si cabe', no_cabe: 'no cabe' };
/* «4 m a la izquierda», «girada 90°», «desplazada 3 m», «a la mejor posición»: el paso, como lo hizo la persona. */
const movida = mov => {
  const g = /^girada (.+)/.exec(mov), d = /^desplazada (.+)/.exec(mov);
  return g ? `Probaste la casa girada ${g[1]}` : d ? `Probaste la casa ${d[1]}` : `Probaste la casa ${mov}`;
};
/* Dónde quedó respecto de la mejor posición: lo último de la línea de NBMUEVE («… · quedó a 4 m a la izquierda de la
   mejor posición»), si lo trae. */
const dondeQuedo = linea => {
  const cola = String(linea || '').split(' · ').slice(2).pop() || '';
  return /mejor posición|ninguna posición/.test(cola) ? punto(cola.charAt(0).toUpperCase() + cola.slice(1)) : '';
};
/* m: ultimo del puente. Tras mover (puente 1.4), movimiento, cambio y linea dicen el paso y qué cambió; sin ellos (una
   verificación, o un puente anterior), lo que no cumple. */
/* «Probaste», no «moviste»: la vivienda del proyecto ya está emplazada; probar posiciones sirve para el estudio,
   antes del permiso. */
const movidoTxt = m => {
  const que = m.accion !== 'mover' ? 'Revisé la casa tal como está en AutoCAD'
    : m.movimiento ? `${movida(m.movimiento)} en AutoCAD` : 'Probaste otra posición de la casa en AutoCAD';
  const det = m.cambio ? `Lo que cambió: ${punto(m.cambio)}`
    : m.movimiento ? 'Con ese paso no cambió ninguna medida.'
    : m.no_cumple?.length ? `No cumple: ${punto(m.no_cumple.join(', '))}` : '';
  return [`${que}: ahora ${AHORA[m.veredicto] || m.veredicto_txt || m.veredicto}.`, det, dondeQuedo(m.linea)].filter(Boolean).join(' ');
};
export function autocadTxt(p) {
  if (!p) return '';
  if (p.movido) return movidoTxt(p.movido);
  if (p.estado === 'dibujado') return p.escucha === true ? 'Ya está dibujado en AutoCAD, y AutoCAD quedó atento: lo próximo que mandes se dibuja solo.'
    : p.escucha === 'libre' ? 'Ya está dibujado en AutoCAD, y AutoCAD quedó libre: puedes seguir usándolo.'
    : p.escucha === false ? 'Ya está dibujado en AutoCAD, pero AutoCAD no quedó atento a lo próximo: para eso, escribe NBESCUCHA en AutoCAD.'
    : 'Ya está dibujado en AutoCAD.';
  if (p.estado === 'abierto') return 'Abrí AutoCAD con la lámina ya dibujada. Si estaba cerrado, tarda unos segundos en aparecer.';
  if (p.estado === 'sin_abrir') return sinAbrir(p.error);
  if (p.estado === 'pasos') return PASOS[p.paso] || 'Enviándolo a AutoCAD…';
  if (p.estado === 'tarde') return 'Esperé dos minutos y AutoCAD no lo tomó.';
  if (p.estado === 'error') return `No lo pude dibujar en AutoCAD. ${punto(p.error)}`;
  if (p.estado === 'esperando' && p.instruccion && CIRCULAR.test(p.instruccion)) return 'AutoCAD no está abierto. Ábrelo y vuelve a intentarlo.';
  if (p.estado === 'esperando' && p.instruccion && !SOLO.test(p.instruccion)) return punto(p.instruccion);
  return 'Enviándolo a AutoCAD…';
}

/* El botón y su estado en la misma línea; sin puente, nada. a: S.autocad. Mientras se envía, aria-disabled (no disabled:
   un botón desactivado pierde el foco) y app.js no manda otro. */
const ACAD_AVISO = {
  esperando: 'Tu navegador te va a preguntar si esta página puede conectarse con este computador. Dile que sí.',
  bloqueado: 'Tu navegador tiene bloqueada la conexión con este computador. Haz clic en el candado de la barra de direcciones, permite el acceso a las apps de este dispositivo y recarga la página.',
  apagado: 'No encontré el programa que me conecta con AutoCAD en este computador. Enciéndelo y vuelve a intentarlo.',
  sin_respuesta: 'No alcancé a conectarme. Vuelve a intentarlo y acepta el aviso de tu navegador.',
};
/* Con el navegador a punto de preguntar por el permiso (a.permiso), Cady no pregunta sola: ofrece conectar. */
function autocadConectar(a) {
  const t = a.conectando ? ACAD_AVISO.esperando : ACAD_AVISO[a.aviso] || '¿Tienes AutoCAD en este computador?';
  return `<div class="acc"><button class="chica" id="acadC" data-accion="autocad-conectar" aria-disabled="${!!a.conectando}">Conectar con AutoCAD</button>
    <span class="acad-e" id="acadE" role="status">${esc(t)}</span></div>`;
}
export function autocad(a) {
  if (!a?.hay) return a?.permiso || a?.conectando || a?.aviso ? autocadConectar(a) : '';
  return `<div class="acc"><button id="acadB" data-accion="autocad" aria-disabled="${a.pedido?.estado === 'enviando'}">Abrir en AutoCAD</button>
    <button class="saltar" id="acadR" data-accion="autocad-reiniciar" title="Descarta lo que quedó pedido a AutoCAD y lo suelta. No borra el dibujo.">Reiniciar demo</button>
    <span class="acad-e" id="acadE" role="status">${esc(autocadTxt(a.pedido) || a.nota || '')}</span></div>`;
}

/* La página de cruce de cad (/api/cad/match) en otra pestaña, con la vivienda, el lote y el régimen a la vista: ahí se
   prueban otras VIT y otros lotes. Sin URL (modo ejemplo), nada. */
export const probarOtra = url => url
  ? `<div class="fu">¿Estás estudiando otro proyecto? Antes del permiso se puede probar otra vivienda u otro predio: <a href="${esc(url)}" target="_blank" rel="noopener">te abro la página donde los cruzo todos</a> (en otra pestaña), partiendo de este lote y este régimen.</div>` : '';

/* La escena con el resultado. r: el /verificar «ambos» del lote; plano y dxf: URLs de la vista actual (dxf puede ser null);
   a: el puente de AutoCAD (S.autocad), que pone su botón al final; match: URL de la página de cruce (null: no se ofrece). */
export function informe(k, r, plano, dxf, a, match = null) {
  const g = r[k.regimen];
  const motor = String(g.titular || '');
  const diceMas = motor.replace(/\.$/, '').toLowerCase() !== String(g.veredicto).replace(/_/g, ' ');
  const difieren = r.veredictos && r.veredictos.general !== r.veredictos.art_6_2_9;
  const vista = k.vista;
  const fu = [dxf ? `<a href="${esc(dxf)}" download>Descargar DXF</a> para abrir en AutoCAD` : '', esc(g.origen_lote?.etiqueta)].filter(Boolean);
  return `<div class="dice">${cabecera(k)}
    <h1>${esc(titular(g, k.vit))}</h1>${diceMas && motor !== titular(g, k.vit) ? `<p>${esc(motor)}</p>` : ''}${contexto(k)}
    ${selectores(k, r)}
    ${difieren ? `<div class="pesos">${esc(r.comparacion)}</div>` : ''}
    <figure class="plano"><div class="crit" role="group" aria-label="Vista del plano">
      <button id="cV-planta" data-accion="vista" data-v="planta" aria-pressed="${vista === 'planta'}">Planta</button>
      <button id="cV-isometrica" data-accion="vista" data-v="isometrica" aria-pressed="${vista === 'isometrica'}">Vista 3D</button></div>
      <div class="plano-v"><img src="${esc(plano)}" alt="${esc(`${vista === 'planta' ? 'Planta' : 'Vista 3D'} de la vivienda en el lote, ${REGIMENES[k.regimen]}`)}" loading="lazy" decoding="async"></div>
      <figcaption class="desliza">Desliza el dibujo hacia el lado para verlo entero.</figcaption></figure>
    ${chequeos(g)}${complementos(g)}
    ${fu.length ? `<div class="fu">${fu.join(' · ')}</div>` : ''}${probarOtra(match)}
    <div class="acad" id="acad">${autocad(a)}</div>
  </div>`;
}
