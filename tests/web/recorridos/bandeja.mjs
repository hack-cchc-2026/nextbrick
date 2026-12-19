/* Lo que llega por correo (Uni): la bandeja vacía (cómo se enruta, «Volver →»), cada estado en palabras y en orden
   (primero los que esperan a la persona), asignar en la misma línea (validaciones, 400 y resultado con error simulados,
   409 y el procesado reales o simulados, que vuelve a leer hallazgos y contadores), el aviso en la escena vacía de Uni
   solo cuando hay correos esperando, y el registro. La bandeja es simulada salvo que el proceso de la prueba tenga
   INGESTA_SECRETO y el backend el mismo: entonces los correos llegan de verdad por POST /ingesta/correo (y quedan en la
   bandeja del backend: la API no tiene cómo borrarlos). En modo ejemplo: la bandeja vacía, que avisa que necesita la API,
   y las frases de cada estado. */
import { YO, latin1, ayudantesRegistro } from '../lib/registro.mjs';

const SECRETO = process.env.INGESTA_SECRETO || '';
const RE_ASIGNAR = /^POST \/api\/estudio\/ingesta\/bandeja\/[^/]+\/asignar$/;
const esperaB = c => c.estado === 'sin_licitacion' || c.estado === 'por_clasificar' || c.estado === 'error';   // los que esperan a la persona
const ordenB = cs => [...cs.filter(esperaB), ...cs.filter(c => !esperaB(c))];
const hace = s => new Date(Date.now() - s * 1000).toISOString().slice(0, 19) + '+00:00';
const b64 = x => Buffer.from(x).toString('base64');

/* La bandeja simulada, como la manda la API hoy (pública: remitente enmascarado, adjuntos sin números). */
const simulada = lic => [
  { id: 'c-proc', recibido_en: hace(240), remitente: 'v***@quebradaverde.cl', asunto: `Cotización [NB:${lic}]`,
    estado: 'procesado', motivo: null, licitacion_id: lic, oferente: 'Montajes Quebrada Verde', corrida_agente_id: 'k1', procesado_en: hace(239),
    adjuntos: [{ nombre: 'cotizacion.csv', tipo: 'text/csv', estado: 'cargado' }] },
  { id: 'c-sinlic', recibido_en: hace(60), remitente: 'v***@hidronorte.cl', asunto: 'Cotización red de agua', estado: 'sin_licitacion',
    motivo: 'El correo no trae el código de la licitación ([NB:<id>] en el asunto o cotizaciones+<id>@ en la dirección).', licitacion_id: null,
    oferente: null, corrida_agente_id: null, procesado_en: null, adjuntos: [{ nombre: 'cotizacion.csv', tipo: 'text/csv', estado: 'pendiente' }] },
  { id: 'c-sinadj', recibido_en: hace(180), remitente: 'v***@redessur.cl', asunto: 'Cotización', estado: 'sin_adjunto',
    motivo: 'El correo no trae adjuntos xlsx, csv ni pdf.', licitacion_id: null, oferente: null, corrida_agente_id: null, procesado_en: null,
    adjuntos: [{ nombre: 'firma.png', tipo: 'image/png', estado: 'omitido' }] },
  { id: 'c-error', recibido_en: hace(120), remitente: 'c***@instalasur.cl', asunto: `Cotización [NB:${lic}]`, estado: 'error',
    motivo: 'basura.csv: No se encontró una tabla de precios en el archivo', licitacion_id: lic, oferente: 'Instala Sur', corrida_agente_id: null,
    procesado_en: hace(119), adjuntos: [{ nombre: 'basura.csv', tipo: 'text/csv', estado: 'error' }] },
  { id: 'c-otro', recibido_en: hace(30), remitente: 'c***@aguasvalle.cl', asunto: 'Cotización [NB:no-existe]', estado: 'sin_licitacion',
    motivo: 'El código «no-existe» no corresponde a ninguna licitación.', licitacion_id: null, oferente: null, corrida_agente_id: null, procesado_en: null,
    adjuntos: [{ nombre: 'aguas.csv', tipo: 'text/csv', estado: 'pendiente' }] },
];
const procesar = (c, licitacion_id, oferente) => ({ ...c, estado: 'procesado', motivo: null, licitacion_id, oferente, procesado_en: hace(0),
  corrida_agente_id: 'k2', adjuntos: c.adjuntos.map(a => ({ ...a, estado: 'cargado' })) });

export default async function bandeja(t) {
  const { check, hasta, espera, $, E, h1, prog, boton, muelleBtn, fondo, pendTxt, MOCK, LIC, BASE, apiDirecta, pedidos, autores,
    aria, opcion, elegirClic, valorDe, escribir } = t;
  t.esperables(/Falta el nombre del oferente|no hay nada que asignar/);

  // GET /ingesta/bandeja simulado (null: la API), POST …/asignar simulados y Uni sin hallazgos (para ver su escena vacía)
  let bandejaSim = MOCK ? null : () => [];   // desde la carga: correos reales de corridas anteriores no cuentan
  let sinUni = false;
  const asignarSim = [];   // {status, cuerpo (o función del cuerpo enviado), demora}
  const enviadosAsignar = [];   // [ruta, cuerpo] de cada POST …/asignar, simulado o real
  t.regla((url, o, clave) => clave === 'GET /api/estudio/ingesta/bandeja' && bandejaSim ? t.responder(200, bandejaSim()) : undefined);
  t.regla(async (url, o, clave) => {
    if (!RE_ASIGNAR.test(clave)) return;
    const cuerpo = JSON.parse(o.body);
    enviadosAsignar.push([url.pathname, cuerpo]);
    const f = asignarSim.shift();
    if (!f) return;
    if (f.demora) await espera(f.demora);
    return t.responder(f.status, typeof f.cuerpo === 'function' ? f.cuerpo(cuerpo) : f.cuerpo);
  });
  t.regla(async (url, o, clave) => {
    if (!sinUni || clave !== `GET /api/estudio/licitaciones/${LIC}/hallazgos`) return;
    const hs = await (await t.nativeFetch(url, o)).json();
    return t.responder(200, hs.filter(h => h.tipo !== 'codigo_dudoso'));
  });

  await t.arrancar({ autor: YO });
  const { F, P, A, esperado } = t;
  const { R, regLineas, esperadoRegistro, enRegistro, sinTablas } = await ayudantesRegistro(t);
  const HS = structuredClone(esperado.hallazgos);
  await t.llegar(HS);

  const asignarPosts = () => pedidos.filter(p => RE_ASIGNAR.test(p)).length;
  const lineasB = () => [...E().querySelectorAll('.correos > li')];
  const textoB = li => li.querySelector(':scope > p').textContent;
  const lineaDe = x => lineasB().find(li => textoB(li) === x);
  const avisoB = () => E().querySelector('#bForm .aviso')?.textContent || '';
  const enviarB = () => E().querySelector('#bForm [type=submit]').click();
  const avisoUni = () => [...E().querySelectorAll('.dice .fu')].find(d => d.querySelector('[data-accion=bandeja]'));
  const sinNativosB = msg => check(!E().querySelector('select, dialog, textarea, input:not([type=text]), table, [style*=sticky]'), `${msg}: sin tablas, <select>, <dialog> ni sticky`);
  const accionesAlFinal = msg => {
    const u = E().querySelector('.dice').lastElementChild;
    check(u.matches('.acc') && u.querySelector('button')?.textContent === 'Volver →', `${msg}: «Volver →» al final, no pegado`);
  };
  const enBandeja = msg => hasta(() => E().querySelector('#bLista') && !E().querySelector('#bLista .hace'), 6000, msg);
  /* Desde la escena a la vista: el panel «¿De dónde saca esto Uni?» y «Ver lo que llegó». */
  async function abrirDesdePanel(msg) {
    if (muelleBtn('uni').getAttribute('aria-current') !== 'true') { muelleBtn('uni').click(); await espera(30); }
    if ($('como').hidden) boton('¿De dónde saca esto Uni?').click();
    const b = $('como').querySelector('[data-accion=bandeja]');
    check(b?.textContent === 'Ver lo que llegó' && $('como').textContent.includes('Lo que llega por correo'), `${msg}: el panel de Uni ofrece «Ver lo que llegó»`);
    b.click();
    check(h1() === 'Déjame revisar el correo.' && E().querySelector('.cod').textContent === 'Lo que llega por correo', `${msg}: mientras revisa, Uni lo dice`);
    await enBandeja(msg);
  }

  // las frases de cada estado (funciones puras; en los dos modos)
  {
    const sim = simulada(LIC), de = id => sim.find(c => c.id === id);
    check(F.correoTxt(de('c-sinlic'), '').texto === 'No supe a qué licitación va este correo de alguien de hidronorte.cl.' && F.correoTxt(de('c-sinlic'), '').nota === '«Cotización red de agua» · cotizacion.csv', 'remitente enmascarado: «alguien de hidronorte.cl», con el asunto y el archivo');
    check(F.correoTxt({ ...de('c-sinlic'), remitente: 'Hidro Norte <ventas@hidronorte.cl>' }, '').texto === 'No supe a qué licitación va este correo de Hidro Norte.', 'remitente con nombre (backend anterior a #100): el nombre');
    check(F.correoTxt({ remitente: '***', estado: 'sin_adjunto' }, '').texto === 'Llegó un correo de alguien sin nombre sin la cotización adjunta.', 'remitente «***»: «alguien sin nombre»');
    check(F.correoTxt(de('c-proc'), 'Sanitarias').texto === 'Llegó la cotización de Montajes Quebrada Verde para Sanitarias: la sumé y los Brickies ya la revisaron.', 'procesado sin números (vista pública): no los inventa');
    const conNumeros = { ...de('c-proc'), adjuntos: [{ ...de('c-proc').adjuntos[0], partidas_leidas: 1, hallazgos_nuevos: 1 }] };
    check(F.correoTxt(conNumeros, 'Sanitarias').texto.endsWith('leí 1 partida y encontré 1 cosa.'), 'con números (backend anterior): «leí 1 partida y encontré 1 cosa»');
    check(F.correoTxt(de('c-error'), 'Sanitarias').nota === 'basura.csv: No se encontró una tabla de precios en el archivo.', 'error: el motivo tal cual, con punto');
    const porClasificar = { ...de('c-sinlic'), estado: 'por_clasificar', motivo: 'Parece una licitación; para crearla, reenvíala con [NB:nueva] en el asunto.', clasificacion: { etiqueta: 'licitacion', metodo: 'heuristica', razon: '' } };
    check(F.correoTxt(porClasificar, '').texto === 'Este correo de alguien de hidronorte.cl parece una licitación nueva, no una cotización.' && F.correoTxt(porClasificar, '').nota.endsWith('[NB:nueva] en el asunto.'), 'por_clasificar que parece licitación: lo dice, con el motivo');
    check(F.correoTxt({ ...de('c-proc'), licitacion_creada: true }, 'Sanitarias').texto === 'Este correo de Montajes Quebrada Verde creó la licitación Sanitarias.', 'procesado que creó la licitación: «creó la licitación»');
    check(F.porAsignarTxt(1).join('|') === 'Llegó por correo una cotización que necesita tu ayuda.|Verla' && F.porAsignarTxt(2).join('|') === 'Llegaron por correo dos cotizaciones que necesitan tu ayuda.|Verlas', 'el aviso en singular y plural');
    check(F.asignadoTxt({ estado: 'procesado', licitacion_id: 'x' }, 'Eléctricas', false, 0) === 'Listo, la sumé a Eléctricas. La ves al abrir esa licitación.', 'asignado a otra licitación: dónde verla');
  }

  // 1. vacía: Uni lo dice y cuenta cómo se enruta (en modo ejemplo, además, que necesita la API)
  muelleBtn('uni').click(); await espera(30);
  const desde = h1();
  const gets0 = pedidos.filter(p => p === 'GET /api/estudio/ingesta/bandeja').length;
  await abrirDesdePanel('vacía');
  const vac = F.bandejaTxt([], 0, LIC);
  check(h1() === 'Todavía no llega nada por correo.' && vac.titular === h1(), `vacía: «${h1()}»`);
  check(E().querySelector('#bLista p').textContent === vac.detalle && vac.detalle.includes(`[NB:${LIC}] en el asunto`), `vacía: cómo se enruta («${vac.detalle.slice(0, 80)}…»)`);
  check(!E().querySelector('.correos') && !boton('Asignar'), 'vacía: sin lista ni «Asignar»');
  check(E().querySelector('.lado .nom')?.textContent === 'Uni' && fondo() === P.integrante('uni').fondo && muelleBtn('uni').getAttribute('aria-current') === 'true', 'la bandeja la cuenta Uni, con su color y marcado en el muelle');
  check(!$('como').querySelector('[data-accion=bandeja]'), 'en la bandeja, el panel de Uni no se ofrece a sí mismo');
  const mockTxt = [...E().querySelectorAll('.pesos')].some(p => p.textContent === 'En modo ejemplo no llegan correos: para eso hace falta la versión conectada.');
  check(mockTxt === MOCK, `modo ejemplo: ${MOCK ? 'avisa que necesita la API' : 'no dice nada del modo ejemplo'}`);
  sinNativosB('bandeja vacía'); accionesAlFinal('bandeja vacía');
  check(MOCK ? pedidos.filter(p => p.includes('/ingesta/')).length === 0 : pedidos.filter(p => p === 'GET /api/estudio/ingesta/bandeja').length === gets0 + 1, MOCK ? 'modo ejemplo: no pide nada a la API' : 'abrirla pide GET /ingesta/bandeja');
  if (MOCK) check(await A.asignarCorreo('x', LIC, 'y').then(() => false, e => e.message === 'En modo ejemplo no llegan correos: para eso hace falta la versión conectada.'), 'modo ejemplo: asignar avisa que necesita la API');
  boton('Volver →').click(); await espera(30);
  check(h1() === desde, `«Volver →» regresa a donde estaba («${h1().slice(0, 40)}»)`);
  // En modo ejemplo api.js no pide la bandeja (siempre vacía) ni deja a Uni sin hallazgos: hasta aquí.
  if (MOCK) return;

  // la escena vacía de Uni, sin correos esperando: sin aviso
  sinUni = true;
  const HSu = HS.filter(h => h.tipo !== 'codigo_dudoso');
  $('rep').click();
  await t.llegar(HSu);
  muelleBtn('uni').click(); await espera(30);
  check(h1() === 'Revisé todo y no encontré nada que necesite tu decisión.' && !avisoUni(), 'escena vacía de Uni sin correos esperando: sin aviso');

  // 2. llegan correos: de verdad por el webhook (con INGESTA_SECRETO en la prueba y en el backend) o simulados
  const licitaciones = await apiDirecta('/licitaciones');
  const nombreDe = id => licitaciones.find(l => l.id === id)?.nombre || id || '';
  const NOMBRE = nombreDe(LIC);
  const correoReal = async cuerpo => {
    await t.turno('POST /api/estudio/ingesta/correo');
    const r = await t.nativeFetch(`${BASE}api/estudio/ingesta/correo`, { method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Ingesta-Secreto': SECRETO }, body: JSON.stringify(cuerpo) });
    return { status: r.status, cuerpo: await r.json().catch(() => null) };
  };
  bandejaSim = null;
  let real = false;
  const CSV = t.ejemplo('cotizacion-ejemplo.csv').toString('base64');
  if (SECRETO) {
    const a = await correoReal({ de: 'Hidro Norte <ventas@hidronorte.cl>', asunto: 'Cotización red de agua', adjuntos: [{ nombre: 'cotizacion.csv', tipo: 'text/csv', contenido_base64: CSV }] });
    real = a.status === 200;
    check(real || a.status === 503, `webhook con secreto: ${a.status}${a.status === 503 ? ' (el backend no tiene INGESTA_SECRETO)' : ''}`);
  }
  console.log(`  bandeja: ${real ? 'correos reales por el webhook' : `simulada (${SECRETO ? 'el backend no tiene INGESTA_SECRETO' : 'la prueba no tiene INGESTA_SECRETO'})`}`);
  let sim = null;
  if (real) {
    const r = [
      await correoReal({ de: 'Redes Sur <ventas@redessur.cl>', asunto: 'Cotización', adjuntos: [{ nombre: 'firma.png', tipo: 'image/png', contenido_base64: b64('png') }] }),
      await correoReal({ de: 'Instala Sur <cotiza@instalasur.cl>', asunto: `Cotización [NB:${LIC}]`, adjuntos: [{ nombre: 'basura.csv', tipo: 'text/csv', contenido_base64: b64('hola;mundo\n1;2\n') }] }),
      await correoReal({ de: 'Montajes Quebrada Verde <ventas@quebradaverde.cl>', asunto: `Cotización [NB:${LIC}]`, adjuntos: [{ nombre: 'cotizacion.csv', tipo: 'text/csv', contenido_base64: CSV }] }),
      await correoReal({ de: 'contacto@aguasvalle.cl', asunto: 'Cotización [NB:no-existe]', adjuntos: [{ nombre: 'aguas.csv', tipo: 'text/csv', contenido_base64: CSV }] }),
    ];
    check(r.map(x => x.cuerpo?.estado).join() === 'sin_adjunto,error,procesado,sin_licitacion', `el webhook dejó cada estado (${r.map(x => x.cuerpo?.estado).join()})`);
  } else {
    sim = simulada(LIC);
    bandejaSim = () => structuredClone(sim);
  }
  const bandejaApi = async () => real ? apiDirecta('/ingesta/bandeja') : bandejaSim();
  const reemplazar = (id, c) => { if (sim) sim[sim.findIndex(x => x.id === id)] = c; };
  let cs = await bandejaApi();
  // la bandeja es pública (#100): el remitente llega enmascarado («v***@hidronorte.cl») y sin el nombre.
  // Con correos reales de corridas anteriores, se toma el más reciente de cada uno (la API los manda así).
  const hidro = cs.find(c => c.remitente.includes('hidronorte.cl') && c.estado === 'sin_licitacion');
  const aguas = cs.find(c => c.remitente.includes('aguasvalle.cl') && c.estado === 'sin_licitacion');
  const error = cs.find(c => c.estado === 'error' && c.oferente === 'Instala Sur');
  const proc = cs.find(c => c.estado === 'procesado' && c.oferente === 'Montajes Quebrada Verde');
  const sinAdj = cs.find(c => c.estado === 'sin_adjunto');
  if (!check(hidro && aguas && error && proc && sinAdj, 'la bandeja trae los cinco correos de la prueba')) throw new Error('faltan correos en la bandeja');
  const oculto = hidro.remitente.includes('***');
  check(oculto && !aguas.remitente.includes('contacto@'), `la bandeja enmascara el remitente («${hidro.remitente}», «${aguas.remitente}»)`);

  // 3. la escena vacía de Uni todavía no sabe (no se volvió a mirar); al abrir la bandeja, sí
  await abrirDesdePanel('con correos');
  check(h1() === 'Esto llegó por correo.', `con correos: «${h1()}»`);
  const n = cs.filter(esperaB).length, f = F.bandejaTxt(cs, n, LIC);
  check(E().querySelector('#bLista > p').textContent === f.detalle && f.detalle.endsWith(n === 1 ? 'está primero.' : 'están primero.'), `con pendientes: «${f.detalle}»`);
  const vistos = lineasB().map(li => [textoB(li), [...li.querySelectorAll(':scope > small')].map(s => s.textContent)]);
  const esper = ordenB(cs).map(c => F.correoTxt(c, c.licitacion_id ? nombreDe(c.licitacion_id) : ''));
  check(JSON.stringify(vistos.map(v => v[0])) === JSON.stringify(esper.map(x => x.texto)), `una línea por correo, en palabras y en orden (${vistos.length})`);
  check(vistos.every((v, i) => JSON.stringify(v[1]) === JSON.stringify([esper[i].nota, R.cuando(ordenB(cs)[i].recibido_en)].filter(Boolean))), 'cada línea con su nota y la hora en que llegó');
  const pide = lineasB().map(li => li.classList.contains('pide'));
  check(pide.slice(0, n).every(Boolean) && !pide.slice(n).some(Boolean), `primero y destacados los ${n} que esperan a la persona`);
  check(lineasB().filter(li => li.querySelector('[data-accion=asignar]')).length === n && lineasB().slice(n).every(li => !li.querySelector('[data-accion=asignar]')), '«Asignar» solo en los que esperan');
  const hTxt = F.correoTxt(hidro, '').texto, aTxt = F.correoTxt(aguas, '').texto;
  check(hTxt === 'No supe a qué licitación va este correo de alguien de hidronorte.cl.' && lineaDe(hTxt)?.querySelector('small').textContent === '«Cotización red de agua» · cotizacion.csv', `sin_licitacion: «${hTxt}»`);
  check(aTxt === 'No supe a qué licitación va este correo de alguien de aguasvalle.cl.', `sin nombre de remitente: el dominio («${aTxt}»)`);
  const eTxt = F.correoTxt(error, NOMBRE);
  check(eTxt.texto === `Llegó un correo de Instala Sur para ${NOMBRE}, pero no pude leer la cotización.` && !!lineaDe(eTxt.texto) && eTxt.nota === (/[.!?…]$/.test(error.motivo) ? error.motivo : error.motivo + '.'), `error con su motivo tal cual: «${eTxt.nota.slice(0, 70)}»`);
  const sTxt = F.correoTxt(sinAdj, '');
  check(sTxt.texto === 'Llegó un correo de alguien de redessur.cl sin la cotización adjunta.' && sTxt.nota === 'El correo no trae adjuntos xlsx, csv ni pdf.' && !!lineaDe(sTxt.texto), `sin_adjunto con su motivo: «${sTxt.texto}»`);
  const pTxt = F.correoTxt(proc, NOMBRE).texto;
  check(pTxt === `Llegó la cotización de Montajes Quebrada Verde para ${NOMBRE}: la sumé y los Brickies ya la revisaron.` && !!lineaDe(pTxt), `procesado: «${pTxt}»`);
  check(f.ruta.includes(`[NB:${LIC}]`) && [...E().querySelectorAll('.pesos')].some(p => p.textContent === f.ruta), 'con correos: recuerda cómo se enruta');
  sinNativosB('bandeja con correos'); accionesAlFinal('bandeja con correos'); sinTablas('bandeja con correos');
  boton('Volver →').click(); await espera(30);
  const [tAviso, bAviso] = F.porAsignarTxt(n);
  check(avisoUni()?.textContent === `${tAviso} ${bAviso}` && avisoUni().querySelector('button').textContent === bAviso, `escena vacía de Uni con correos esperando: «${avisoUni()?.textContent}»`);
  check(avisoUni()?.nextElementSibling?.matches('.acc'), 'el aviso va antes de las acciones, discreto');
  avisoUni().querySelector('button').click();
  await enBandeja('bandeja desde el aviso');
  check(h1() === 'Esto llegó por correo.', 'el aviso abre la bandeja');

  // 4. asignar, en la misma línea: validaciones y 400 simulado
  const n0 = asignarPosts();
  lineaDe(hTxt).querySelector('[data-accion=asignar]').click();
  const form = lineaDe(hTxt)?.querySelector('#bForm');
  check(!!form && t.w.document.activeElement === $('bLic'), 'Asignar abre el formulario en la misma línea, con el foco en la licitación');
  aria('bLic', '¿A qué licitación va?', ['', ...licitaciones.map(l => l.id)], '', 'licitación del correo');
  const lic0 = licitaciones.find(l => l.id === LIC);
  check(opcion('bLic', LIC)?.textContent === `${lic0.nombre} · ${lic0.obra}`, `opción con nombre y obra («${opcion('bLic', LIC)?.textContent}»)`);
  check($('bOferente').value === '' && $('bOferente').type === 'text', 'remitente enmascarado: el oferente parte en blanco');
  check(form.lastElementChild.matches('.acc') && form.lastElementChild.firstElementChild.type === 'submit' && form.lastElementChild.textContent.includes('Cancelar'), 'las acciones del formulario van al final');
  sinNativosB('asignar');
  enviarB();
  check(avisoB() === 'Elige a qué licitación va.' && t.w.document.activeElement === $('bLic') && $('bLic').getAttribute('aria-invalid') === 'true', `sin licitación: «${avisoB()}», con el foco ahí`);
  elegirClic('bLic', LIC);
  check(!avisoB() && valorDe('bLic') === LIC && !$('bLic').hasAttribute('aria-invalid'), 'al elegirla se quita el aviso');
  escribir('bOferente', '   '); enviarB();
  check(avisoB() === 'Escribe el nombre del oferente.' && t.w.document.activeElement === $('bOferente'), `sin oferente: «${avisoB()}»`);
  escribir('bOferente', 'x'.repeat(81)); enviarB();
  check(avisoB() === 'El nombre puede tener hasta 80 caracteres.' && $('bOferente').maxLength === 80, `oferente largo: «${avisoB()}»`);
  escribir('bOferente', 'Hidro Norte');
  check(asignarPosts() === n0, 'las validaciones no piden nada a la API');
  asignarSim.push({ status: 400, cuerpo: { detail: 'Falta el nombre del oferente (campo «oferente»).' } });
  enviarB();
  await hasta(() => avisoB(), 4000, '400');
  check($('b-oferente-aviso')?.textContent === 'Falta el nombre del oferente (campo «oferente»).' && t.w.document.activeElement === $('bOferente') && valorDe('bLic') === LIC && $('bOferente').value === 'Hidro Norte', '400: el detail en el oferente, conservando lo escrito');
  boton('Cancelar').click();
  check(!$('bForm') && t.w.document.activeElement === lineaDe(hTxt).querySelector('[data-accion=asignar]'), 'Cancelar cierra el formulario y deja el foco en su «Asignar»');

  // 5. 409: el correo se procesó en otra parte mientras estaba abierto
  lineaDe(aTxt).querySelector('[data-accion=asignar]').click();
  check($('bOferente').value === '' && valorDe('bLic') === '', 'sin nombre de remitente ni licitación: oferente en blanco y licitación a elegir');
  elegirClic('bLic', LIC); escribir('bOferente', 'Aguas del Valle');
  const DET409 = 'El correo está «procesado»: no hay nada que asignar.';
  if (real) await apiDirecta(`/ingesta/bandeja/${aguas.id}/asignar`, 'POST', { licitacion_id: LIC, oferente: 'Aguas del Valle' });
  else {
    asignarSim.push({ status: 409, cuerpo: { detail: DET409 } });
    reemplazar(aguas.id, procesar(aguas, LIC, 'Aguas del Valle'));
  }
  enviarB();
  await hasta(() => E().querySelector('#bAsignado'), real ? 60000 : 4000, '409');
  if (real) check(t.ultima(RE_ASIGNAR)?.status === 409 && t.ultima(RE_ASIGNAR).cuerpo?.detail === DET409, `409 real («${t.ultima(RE_ASIGNAR)?.cuerpo?.detail}»)`);
  cs = await bandejaApi();
  const aguasYa = cs.find(c => c.id === aguas.id), aYaTxt = F.correoTxt(aguasYa, NOMBRE).texto;
  check(aguasYa.estado === 'procesado' && !!lineaDe(aYaTxt) && lineaDe(aYaTxt).querySelector('#bAsignado .aviso')?.textContent === DET409, `409: la bandeja de nuevo y el detail en su línea («${aYaTxt}»)`);
  check(!$('bForm') && t.w.document.activeElement === $('bAsignado'), '409: sin formulario, el foco en lo que pasó');

  // 6. el resultado con error (200, simulado): queda esperando, con su motivo
  lineaDe(eTxt.texto).querySelector('[data-accion=asignar]').click();
  check(valorDe('bLic') === LIC && $('bOferente').value === 'Instala Sur', 'un correo con error parte con su licitación y su oferente');
  const malo = { ...error, motivo: 'otra.csv: No se pudo leer otra.csv: no tiene filas' };
  asignarSim.push({ status: 200, cuerpo: malo });
  enviarB();
  await hasta(() => E().querySelector('#bAsignado'), 4000, 'resultado con error');
  const mTxt = F.correoTxt(malo, NOMBRE);
  check(lineaDe(mTxt.texto)?.querySelector('small').textContent === mTxt.nota && lineaDe(mTxt.texto).querySelector('#bAsignado .aviso')?.textContent === 'Lo intenté, pero no pude leer la cotización. Te dejo el motivo arriba.', 'error al asignar: el motivo nuevo en la línea y Uni lo dice');
  check(!!lineaDe(mTxt.texto).querySelector('[data-accion=asignar]'), 'y sigue con «Asignar»');
  reemplazar(error.id, malo);

  // 7. asignar de verdad a la licitación abierta: vuelve a leer hallazgos y contadores
  const antesIds = new Set(HSu.map(h => h.id));   // lo que sabe la escena: la última llegada, sin las partidas dudosas
  const nGetH = pedidos.filter(p => p === `GET /api/estudio/licitaciones/${LIC}/hallazgos`).length;
  lineaDe(hTxt).querySelector('[data-accion=asignar]').click();
  elegirClic('bLic', LIC);
  escribir('bOferente', 'Hidro Norte');   // con el remitente enmascarado, el nombre lo escribe la persona
  if (!real) asignarSim.push({ status: 200, demora: 400, cuerpo: b => procesar(hidro, b.licitacion_id, b.oferente) });
  const p0 = pedidos.length;
  enviarB();
  const enviar = E().querySelector('#bForm [type=submit]');
  check(E().querySelector('#bForm')?.getAttribute('aria-busy') === 'true' && enviar.textContent === 'Leyendo…' && enviar.disabled, 'mientras lee: «Leyendo…», sin doble envío');
  check(E().querySelector('#bForm .hace')?.textContent.startsWith('Estoy leyendo la cotización de Hidro Norte.') && muelleBtn('dell').disabled && $('rep').disabled && lineasB().every(li => !li.querySelector('[data-accion=asignar]:not(:disabled)')), 'mientras lee: Uni lo dice, y no se repite la llegada ni se asigna otro');
  enviarB();
  await hasta(() => E().querySelector('#bAsignado'), real ? 90000 : 4000, 'asignado');
  check(asignarPosts() === n0 + 4, `un solo POST por envío (${asignarPosts() - n0} de 4)`);
  const r = real ? t.ultima(RE_ASIGNAR).cuerpo : procesar(hidro, LIC, 'Hidro Norte');
  reemplazar(hidro.id, r);
  if (real) check(t.ultima(RE_ASIGNAR).status === 200 && r.estado === 'procesado' && r.licitacion_id === LIC && r.oferente === 'Hidro Norte', `la API lo procesó (${r.estado}, ${r.oferente})`);
  const [rutaA, cuerpoA] = enviadosAsignar.at(-1);
  check(rutaA === `/api/estudio/ingesta/bandeja/${hidro.id}/asignar` && cuerpoA.licitacion_id === LIC && cuerpoA.oferente === 'Hidro Norte' && Object.keys(cuerpoA).length === 2, `cuerpo {licitacion_id, oferente}: ${JSON.stringify(cuerpoA)}`);
  check(autores.findLast(a => a[0] === `POST ${rutaA}`)?.[1] === latin1(YO), 'asignar lleva X-Autor');
  check(pedidos.filter(p => p === `GET /api/estudio/licitaciones/${LIC}/hallazgos`).length === nGetH + 1 && pedidos.slice(p0).includes(`GET /api/estudio/licitaciones/${LIC}`), 'tras asignar a la abierta, vuelve a leer la licitación y sus hallazgos');
  const hsAhora = (await apiDirecta(`/licitaciones/${LIC}/hallazgos`)).filter(h => h.tipo !== 'codigo_dudoso');
  const nuevos = hsAhora.filter(h => !antesIds.has(h.id) && h.estado === 'pendiente');
  const txtA = lineaDe(F.correoTxt(r, NOMBRE).texto)?.querySelector('#bAsignado')?.textContent;
  check(txtA?.startsWith('Listo, la sumé a esta licitación.') && txtA === F.asignadoTxt(r, NOMBRE, true, nuevos.length) + (nuevos.length ? (nuevos.length === 1 ? 'Verla →' : 'Ver la primera →') : ''), `asignado: «${txtA}»`);
  if (real) check(nuevos.length > 0, `la cotización de Hidro Norte trajo hallazgos nuevos (${nuevos.length})`);
  const pendientes = hsAhora.filter(h => h.estado === 'pendiente');
  check(prog() === pendTxt(pendientes.length), `la cabecera cuenta los pendientes de nuevo («${prog()}»)`);
  const nCompi = pendientes.filter(h => P.integranteDe(h)?.id === 'compi').length;
  check(muelleBtn('compi').getAttribute('aria-label') === (nCompi ? `Compi, ${nCompi} ${nCompi === 1 ? 'pendiente' : 'pendientes'}` : 'Compi'), `el muelle también («${muelleBtn('compi').getAttribute('aria-label')}»)`);
  cs = await bandejaApi();
  check(h1() === 'Esto llegó por correo.' && E().querySelector('#bLista > p').textContent === F.bandejaTxt(cs, cs.filter(esperaB).length, LIC).detalle, `tras asignar, el conteo de arriba se actualiza («${E().querySelector('#bLista > p').textContent}»)`);
  if (nuevos.length) {
    boton(nuevos.length === 1 ? 'Verla →' : 'Ver la primera →').click(); await espera(30);
    check(h1() === F.frasesDe(nuevos[0], hsAhora).titular, `«Ver la primera →» lleva al hallazgo nuevo («${h1().slice(0, 50)}»)`);
  } else check(!boton('Ver la primera →') && !boton('Verla →'), 'sin hallazgos nuevos: no ofrece verlos');
  // el registro lo cuenta en palabras
  if (real) {
    $('quien').click();
    await enRegistro();
    const { lineas } = await esperadoRegistro(), vistas = regLineas();
    check(JSON.stringify(vistas) === JSON.stringify(lineas), `registro: las líneas son las de la API en palabras (${vistas.length})`);
    check(vistas.some(v => v[0].startsWith('Asignaste a esta licitación el correo de Hidro Norte: Uni leyó')) && vistas.some(v => v[0].startsWith('Llegó por correo la cotización de Montajes Quebrada Verde: Uni leyó')), 'registro: la llegada por correo y la asignación, en palabras');
    check(!vistas.some(v => v[0].startsWith('Quedó registrado')) && !vistas.some(v => v[0].includes('les pidió a los Brickies')), 'registro: sin acciones en crudo ni revisiones repetidas');
    boton('Volver →').click(); await espera(30);
  }

  // 8. sin correos esperando, el aviso desaparece
  bandejaSim = () => simulada(LIC).filter(c => !esperaB(c));
  if (E().querySelector('#bLista')) { boton('Volver →').click(); await espera(30); }
  await abrirDesdePanel('sin pendientes');
  check(E().querySelector('#bLista > p').textContent === 'Lo más reciente primero.' && !boton('Asignar'), 'sin pendientes: «Lo más reciente primero.» y nada que asignar');
  boton('Volver →').click(); await espera(30);
  muelleBtn('uni').click(); await espera(30);
  check(!avisoUni(), 'escena vacía de Uni sin correos esperando: el aviso ya no está');

  // «Repetir la llegada» borra lo que llegó por correo a la licitación (la bandeja del backend queda: no hay cómo borrarla)
  bandejaSim = null; sinUni = false;
  $('rep').click();
  await t.llegar(HS);
  // (Hidro Norte también cotiza en la demo: la que llegó por correo reemplazaba la suya)
  const cots = x => JSON.stringify(x.cotizaciones.map(c => [c.oferente, c.neto_ofertado]));
  const l = await apiDirecta(`/licitaciones/${LIC}`);
  check(cots(l) === cots(esperado.lic), `Repetir la llegada deja las cotizaciones de la demo, sin las que llegaron por correo (${l.n_cotizaciones})`);
}
