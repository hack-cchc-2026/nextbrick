/* «Lo que hice solo» (Dell, bitacora.js): la revisión que la cuadrilla hizo sola, contada por Dell. Lo puro: sin corrida,
   mientras busca, error, una revisión que no está, la última mientras llegan las anteriores, una anterior mientras llega
   y completa, por dónde llegó, cuánto tardó y con o sin modelo en palabras, y todo dato escapado. En modo ejemplo, la
   corrida capturada (mock/agente.json) desde el panel de Dell, sin anteriores. Contra la API: desde el resultado de una
   subida por la web (lee la última, la lista de revisiones y la auditoría; «Seguir →» al primer hallazgo nuevo), desde la
   novedad de una revisión que gatilló otra persona (Nico, directo a la API), una revisión anterior completa (Ana) y volver
   a la última, el panel de Dell, errores con Reintentar. Lo esperado sale de la corrida (bitacora-frases.js), nunca de
   textos fijos. Subidas reales: 3 (una por la web, dos directas). Reiniciar la demo borra las corridas, no la auditoría. */
export default async function bitacora(t) {
  const { check, hasta, $, E, h1, boton, muelleBtn, antes, fondo, MOCK, LIC, OFERENTE, BASE, apiDirecta, mockJson, pedidos } = t;
  t.esperables(/Se cayó el agente/);
  await t.arrancar();
  const { F, A, P, B, esperado } = t;
  const BT = await t.modulo('bitacora');
  const bitLis = () => [...E().querySelectorAll('#bDice .bit > li')];
  const bitAnteriores = () => [...E().querySelectorAll('#bDice [data-accion=bitacora-ver]')];
  const bitListo = gatillo => hasta(() => E().querySelector('#bDice h1')?.textContent === gatillo && !E().querySelector('#bDice .hace'), 15000, `bitácora «${gatillo}»`);
  const enDell = () => hasta(() => h1().startsWith('Con tu criterio'), 8000, 'Dell');

  /* La escena con el paso a paso de la corrida c. */
  const completa = (c, donde, { gatillo, quien = '', cotizaciones, sigue }) => {
    check(E().querySelector('.lado .nom')?.textContent === 'Dell' && fondo() === P.integrante('dell').fondo && muelleBtn('dell').getAttribute('aria-current') === 'true',
      `${donde}: la narra Dell, con su color y marcado en el muelle`);
    check(E().querySelector('#bDice .cod').textContent === `Lo que hice solo · ${F.cuandoTxt(c.creada_en)}`, `${donde}: «${E().querySelector('#bDice .cod').textContent}»`);
    check(h1() === gatillo, `${donde}: qué la gatilló («${h1()}»)`);
    const dur = B.duracionTxt(c.duracion_s);
    const p = E().querySelector('#bDice > p:not(.resp)')?.textContent;
    check(p === [quien, `Los Brickies partieron solos, sin que nadie se lo pidiera${dur ? `, y terminaron en ${dur}` : ''}.`].filter(Boolean).join(' '), `${donde}: partió sola y cuánto tardó («${p}»)`);
    const rel = B.relato(c, { cotizaciones }), lis = bitLis();
    check(rel.length >= 3 && lis.length === rel.length && rel.every((x, i) => lis[i].querySelector('b').textContent === P.integrante(x.cid).nombre
      && [...lis[i].querySelectorAll('p')].map(q => q.textContent).join('|') === x.lineas.join('|')),
      `${donde}: cada integrante cuenta lo suyo en primera persona (${rel.map(x => `${x.cid}: ${x.lineas.length}`).join(', ')})`);
    check(rel[0]?.cid === 'uni' && rel.at(-1)?.cid === 'dell' && !rel.some(x => x.cid === 'cady') && lis.every(li => li.querySelector('.bit-m[aria-hidden=true] img, .bit-m[aria-hidden=true] svg')),
      `${donde}: parte Uni, cierra Dell, Cady no está; cada uno con su retrato`);
    check(rel.flatMap(x => x.lineas).every(l => !/_|NB-[A-Z]{3}-|cotizacion:|\bnull\b|undefined|NaN/.test(l)), `${donde}: sin jerga ni restos de datos en las frases`);
    if (c.recomendacion) check(lis.at(-1).textContent.includes(c.recomendacion), `${donde}: Dell cierra con la recomendación`);
    check(E().querySelector('#bDice .resp')?.textContent === B.NO_HICE, `${donde}: «${B.NO_HICE}»`);
    const fu = E().querySelector('#bDice .bit ~ .fu')?.textContent || '';
    check(fu === [B.herramientasTxt(c), B.modoTxt(c)].filter(Boolean).join(' ') && fu.includes(`${c.pasos.length} pasos`), `${donde}: con qué y cómo («${fu}»)`);
    const acc = E().querySelector('#bDice > .acc');
    check(acc === E().querySelector('#bDice').lastElementChild && acc.textContent === `${sigue ? 'Seguir' : 'Volver'} →`, `${donde}: «${sigue ? 'Seguir' : 'Volver'} →» al final de la escena`);
    check(!t.w.document.querySelector('select, dialog, table') && !E().querySelector('[data-accion=decidir], [data-accion=adjudicar]'), `${donde}: sin controles nativos ni decisiones`);
  };

  /* Las anteriores: una por corrida de GET …/corridas (menos la elegida), de la más reciente a la más antigua. */
  const corridasApi = () => apiDirecta(`/licitaciones/${LIC}/corridas`);
  const lista = (d, elegida, donde) => {
    const otras = B.revisiones(d).filter(x => x.id !== elegida);
    const bs = bitAnteriores().filter(b => b.dataset.corrida);
    check(bs.length === Math.min(otras.length, 8) && otras.slice(0, 8).every((x, i) => bs[i].dataset.corrida === x.id && bs[i].textContent === B.cuandoLlegoTxt(x, F.cuandoTxt(x.fecha))),
      `${donde}: ${bs.length} revisiones anteriores, de la más reciente a la más antigua`);
    check(bs.every(b => b.tagName === 'BUTTON' && b.type === 'button'), `${donde}: cada anterior se abre con un botón propio`);
    if (!otras.length) check(E().textContent.includes('Antes de esta no había revisado esta licitación por mi cuenta.'), `${donde}: no hay anteriores y lo dice`);
    return otras;
  };

  // ---- lo puro ----
  {
    const ctx = { ultima: null, yo: '', retrato: () => '<svg></svg>', cotizaciones: 5, mock: false };
    const div = t.w.document.createElement('div'), pinta = (k, x = ctx) => { div.innerHTML = BT.cuerpo(k, x); return div; };
    const k = (o = {}) => ({ corrida: null, estado: 'listo', datos: { ultima: null, corridas: [], total: 0, eventos: [] }, error: null, sigue: false, vistas: {}, ...o });
    check(pinta(k()).querySelector('h1').textContent === 'Todavía no revisé esta licitación por mi cuenta.' && div.querySelector('.acc').textContent === 'Volver →'
      && /subas una cotización o llegue una por correo/.test(div.textContent) && !div.querySelector('.aviso'), 'puro: sin corrida dice qué la llena, sin error, y ofrece volver');
    check(pinta(k(), { ...ctx, adj: 'Aqua Montaje' }).querySelector('h1').textContent === 'No revisé esta licitación por mi cuenta.'
      && /Se adjudicó a Aqua Montaje/.test(div.textContent) && !/subas una cotización/.test(div.textContent), 'puro: adjudicada y sin corrida, dice qué pasó (no invita a subir)');
    check(pinta(k({ estado: 'cargando', datos: null })).querySelector('h1').textContent === 'Déjame revisar mis notas.', 'puro: mientras busca');
    const err = pinta(k({ estado: 'error', datos: null, error: { message: 'Se cayó.' } }));
    check(err.querySelector('h1').textContent === 'No pude abrir mis notas.' && err.querySelector('.aviso').textContent === 'Se cayó.' && err.querySelector('[data-accion=bitacora]').textContent === 'Reintentar', 'puro: error sin corrida, con Reintentar');
    const mala = { corrida_id: 'x1', creada_en: '2026-12-19T10:00:00+00:00', duracion_s: 3, modo: 'guion', alcance: 'cotizacion:<img src=x id="bimg" onerror="globalThis.PWN=11">',
      recomendacion: '<b id="brec">r</b>', preguntas: [], pasos: [{ n: 1, personaje: 'uni', herramienta: 'leer_cotizacion', pensamiento_corto: '', resultado_resumido: '',
        resultado: { oferente: '<i id="bof">O</i>', n_lineas: 3, lineas_dudosas: [], cuadra: true } }, { n: 2, personaje: 'dell', herramienta: 'terminar', resultado: { ok: true } }] };
    const ev = [{ fecha: '2026-12-19T09:00:00+00:00', accion: 'correr_agente', objetivo: 'x0', despues: { corrida_id: 'x0', modo: 'modelo', alcance: 'licitacion' }, autor: '<u id="baut">Ana</u>' }];
    const x0 = { corrida_id: 'x0', creada_en: '2026-12-19T09:00:00+00:00', canal: 'manual', alcance: 'licitacion', modo: 'modelo', resumen: '<s id="bres">r</s>', n_pasos: 4, n_preguntas: 1 };
    const lista1 = { ultima: mala, corridas: [{ ...x0, corrida_id: 'x1', creada_en: mala.creada_en, canal: null, n_pasos: 2, n_preguntas: 0 }, x0], total: 2, eventos: ev };
    const e1 = pinta(k({ datos: lista1 }));
    check(e1.querySelector('h1').textContent === 'Llegó la cotización de <img src=x id="bimg" onerror="globalThis.PWN=11">.' && !div.querySelector('#bimg, #brec, #bof, #baut, #bres') && !globalThis.PWN,
      'puro: oferente, recomendación, autor y resumen van como texto');
    const v0 = div.querySelector('[data-accion=bitacora-ver]');
    check(div.querySelector('h2').textContent === 'Revisiones anteriores' && v0?.dataset.corrida === 'x0' && v0.textContent === B.cuandoLlegoTxt({ canal: 'manual' }, F.cuandoTxt(x0.creada_en))
      && v0.textContent.endsWith(', me lo pediste tú') && v0.parentElement.querySelector('.bit-r').textContent === x0.resumen && v0.parentElement.querySelector('small').textContent === '4 pasos y una pregunta',
      `puro: la anterior dice cuándo, por dónde llegó, su resumen y cuántos pasos («${v0?.textContent}»)`);
    check(!/corrida|canal|modo|x0/i.test([...div.querySelectorAll('.bit-l li')].map(li => li.textContent.replace(x0.resumen, '')).join(' ')), 'puro: la lista habla de revisiones, sin ids ni jerga');
    check(B.gatilloTxt(B.gatillo({ corrida_id: 'c', canal: 'correo', alcance: 'cotizacion:Aqua' })) === 'Llegó por correo la cotización de Aqua.'
      && B.gatilloTxt(B.gatillo({ corrida_id: 'c', canal: 'subida', alcance: 'cotizacion:Aqua' })) === 'Llegó la cotización de Aqua por la web.', 'puro: por dónde llegó la revisión, desde su canal');
    const ve = pinta(k({ corrida: 'x0', datos: lista1, vistas: { x0: { estado: 'cargando' } } }));
    check(ve.querySelector('h1').textContent === '<u id="baut">Ana</u> pidió que revisara toda la licitación de nuevo.' && div.querySelector('.hace')?.textContent === 'Buscando el paso a paso de esta revisión…'
      && div.querySelector('.bit-ant [data-accion=bitacora-ver]')?.textContent === 'Ver la última' && div.querySelector('h2').textContent === 'Las otras revisiones'
      && div.querySelector('.bit-l [data-accion=bitacora-ver]')?.dataset.corrida === 'x1', 'puro: una anterior mientras llega: su resumen, volver a la última y las otras');
    const vc = pinta(k({ corrida: 'x0', datos: lista1, vistas: { x0: { estado: 'listo', corrida: { ...mala, corrida_id: 'x0', alcance: 'licitacion', canal: 'manual' } } } }));
    check(vc.querySelectorAll('.bit > li').length === 2 && !div.querySelector('.hace'), 'puro: una anterior completa, con el mismo paso a paso');
    const e2 = pinta(k({ corrida: 'nada', datos: lista1 }));
    check(e2.querySelector('h1').textContent === 'No encontré esa revisión en mis notas.' && div.querySelectorAll('[data-accion=bitacora-ver]').length === 2, 'puro: una revisión que no está, con las que sí');
    const e3 = pinta(k({ estado: 'cargando', datos: null }), { ...ctx, ultima: mala });
    check(e3.querySelectorAll('.bit > li').length === 2 && div.querySelector('.hace').textContent === 'Buscando en mis notas…', 'puro: la última se cuenta mientras llegan las anteriores');
    check(B.duracionTxt(0.4) === 'menos de un segundo' && B.duracionTxt(1) === 'un segundo' && B.duracionTxt(65) === 'un minuto y 5 segundos' && B.duracionTxt(null) === '', 'puro: cuánto tardó, en palabras');
    check(B.modoTxt({ modo: 'guion', aviso_modelo: 'x' }).startsWith('La inteligencia artificial no respondió') && B.modoTxt({ modo: 'modelo', terminado_por: 'max_iteraciones' }).includes('Se me acabaron los turnos')
      && !/openai|gpt|guion/i.test(B.modoTxt({ modo: 'modelo', proveedor: 'openai', modelo: 'gpt-x' })), 'puro: con o sin modelo, sin nombres de proveedor');
    const css = (await import('node:fs')).readFileSync(t.WEB + 'css/app.css', 'utf8');
    check(/\.bit li\{/.test(css) && !/\.bit[^{]*\{[^}]*sticky/.test(css), 'puro: el CSS de la escena es corto y sin sticky');
  }

  const hs0 = esperado.hallazgos;
  await t.llegar(hs0);

  // ---- modo ejemplo: la corrida capturada desde el panel de Dell; las anteriores necesitan la API ----
  if (MOCK) {
    await t.ir('dell');
    await hasta(() => E().querySelector('.lado .nom')?.textContent === 'Dell', 8000, 'Dell en modo ejemplo');
    E().querySelector('.lado [data-accion=como]').click();
    const n0 = pedidos.length;
    $('como').querySelector('[data-accion=bitacora]').click();
    const c = mockJson('agente');
    await bitListo('Revisé toda la licitación.');
    check(!pedidos.slice(n0).some(p => p.includes('/api/')), 'modo ejemplo: no pide nada a la API');
    completa(c, 'modo ejemplo', { gatillo: 'Revisé toda la licitación.', cotizaciones: esperado.lic.n_cotizaciones, sigue: false });
    check(E().querySelector('#bDice .bit ~ .fu').textContent.includes('La inteligencia artificial eligió qué revisar'), 'modo ejemplo: la corrida capturada usó modelo y lo dice sin nombrarlo');
    check(E().querySelector('#bDice h2')?.textContent === 'Revisiones anteriores' && E().querySelector('#bDice h2 + .fu')?.textContent === 'Antes de esta no había revisado esta licitación por mi cuenta.'
      && !bitAnteriores().length && !E().querySelector('#bDice .aviso'), 'modo ejemplo: sin anteriores, lo dice sin error');
    boton('Volver →').click();
    await hasta(() => E().querySelector('.lado .nom')?.textContent === 'Dell' && !E().querySelector('#bDice'), 5000, 'volver a Dell en modo ejemplo');
    return;
  }

  // ---- 1. desde el resultado de una subida por la web ----
  const SUB = new RegExp(`^POST /api/estudio/licitaciones/${LIC}/cotizaciones$`);
  $('sumar').click();
  await hasta(() => $('sForm'), 2000, 'formulario de subida');
  t.escribir('sOferente', OFERENTE);
  t.elegirArchivo('sArchivo', t.archivo('cotizacion-ejemplo.csv'));
  E().querySelector('#sForm [type=submit]').click();
  await hasta(() => /^Leí/.test(h1()), 60000, 'resultado de la subida');
  const sub = t.ultima(SUB);
  check(sub?.status === 200 && !!sub.cuerpo.corrida_agente, 'la subida trae la corrida del agente');
  const r = sub.cuerpo, lic = await apiDirecta(`/licitaciones/${LIC}`);
  const enlace = boton('Ver lo que hicieron los Brickies');
  check(!!enlace && antes(enlace, E().querySelector('.dice > .acc')), 'subida: «Ver lo que hicieron los Brickies» antes de las acciones');
  let n0 = pedidos.length;
  enlace.click();
  const c1 = r.corrida_agente, gat1 = `Llegó la cotización de ${OFERENTE} por la web.`;
  check(t.w.document.activeElement === E().querySelector('h1') && !!E().querySelector('#bDice'), 'subida: abre la escena con el foco en el titular');
  await bitListo(gat1);
  check([`GET /api/estudio/licitaciones/${LIC}/agente`, `GET /api/estudio/licitaciones/${LIC}/corridas`, `GET /api/estudio/licitaciones/${LIC}/auditoria`]
    .every(q => pedidos.slice(n0).includes(q)) && !pedidos.slice(n0).some(q => q.startsWith('POST')), 'subida: lee la última, la lista de revisiones y la auditoría; no corre nada');
  completa(c1, 'subida', { gatillo: gat1, cotizaciones: lic.n_cotizaciones, sigue: true });
  const leer = c1.pasos.find(p => p.herramienta === 'leer_cotizacion').resultado, uni = bitLis()[0].querySelector('p').textContent;
  check(uni.startsWith(`Leí ${leer.n_lineas} líneas de ${OFERENTE} y `), `subida: Uni con sus números («${uni}»)`);
  const compi = bitLis().find(li => li.querySelector('b').textContent === 'Compi')?.querySelector('p').textContent || '';
  check(compi.startsWith(`Comparé ${OFERENTE} con las otras ${F.palabra(lic.n_cotizaciones - 1)} ofertas y encontré `), `subida: Compi contra las otras ofertas («${compi}»)`);
  lista({ corridas: (await corridasApi()).corridas }, c1.corrida_id, 'subida');
  boton('Seguir →').click();
  let hs = await apiDirecta(`/licitaciones/${LIC}/hallazgos`);
  const nuevo = hs.find(h => h.id === r.hallazgos_nuevos[0]?.id);
  await hasta(() => nuevo && h1() === F.frasesDe(nuevo, hs).titular, 5000, 'el primer hallazgo nuevo');
  check(E().querySelector('.cod').textContent.includes(OFERENTE), `subida: «Seguir →» lleva al primer hallazgo nuevo, de ${OFERENTE}`);

  // ---- 2. la novedad de una revisión: otra persona sube un oferente nuevo directo a la API ----
  /* Un oferente nuevo en cada corrida: la novedad corrida_agente solo sale si la revisión vio hallazgos que ninguna
     corrida anterior había visto. Reiniciar borra las corridas: Ana sube antes otra, para que haya una anterior. */
  const OF_BIT = `Hidráulica Bitácora ${Date.now() % 100000}`, OF_ANA = `Sanitarios Ana ${Date.now() % 100000}`;
  const novedadesApi = desde => apiDirecta(`/licitaciones/${LIC}/novedades${desde ? `?desde=${encodeURIComponent(desde)}` : ''}`);
  const subirDirecto = async (autor, oferente, nombre) => {
    await t.turno(`POST /api/estudio/licitaciones/${LIC}/cotizaciones`);
    const fd = new FormData();
    fd.append('oferente', oferente);
    fd.append('archivo', t.archivo('cotizacion-ejemplo.csv', nombre));
    const rr = await globalThis.fetch(`${BASE}api/estudio/licitaciones/${LIC}/cotizaciones`, { method: 'POST', headers: { 'X-Autor': autor }, body: fd });
    check(rr.ok, `${autor} sube ${oferente} directo a la API (${rr.status})`);
    return (await rr.json()).corrida_agente;
  };
  await apiDirecta(`/licitaciones/${LIC}/reiniciar`, 'POST');
  check((await corridasApi()).total === 0, 'reiniciar la demo borra las revisiones');
  const cAna = await subirDirecto('Ana', OF_ANA, 'ana.csv');
  t.almacen.setItem(`nextbrick.visto.${LIC}`, (await novedadesApi(null)).hasta || '1970-01-01T00:00:00+00:00');
  /* Las fechas van al segundo y la API cuenta lo posterior a «desde»: si la subida cae en el mismo segundo que la última
     novedad vista (la corrida de la subida de arriba, que sin modelo tarda menos de un segundo), no sale. */
  await t.espera(1100);
  const c = await subirDirecto('Nico', OF_BIT, 'hb.csv'), nv = await novedadesApi(t.almacen.getItem(`nextbrick.visto.${LIC}`));
  const nc = nv.novedades.find(n => n.tipo === 'corrida_agente');
  check(nc?.enlace?.corrida_id === c?.corrida_id, `la API trae la revisión como novedad (${nv.novedades.map(n => n.tipo).join(', ')})`);
  await t.abrirPagina(`${BASE}?licitacion=${LIC}`);
  await hasta(() => h1() === F.novedadesTxt(nv.novedades.length), 15000, 'novedades con la revisión');
  const items = () => [...E().querySelectorAll('.dice .chq li')];
  const li = items().find(x => x.querySelector('b').textContent === nc.titulo), b = li?.querySelector('[data-accion=bitacora]');
  check(b?.textContent === 'Ver lo que hicieron los Brickies' && b.dataset.corrida === c.corrida_id && items().filter(x => x.querySelector('[data-accion=bitacora]')).length === 1,
    'novedades: solo la de la revisión trae «Ver lo que hicieron los Brickies», con su corrida');
  b.click();
  const gatillo = `Llegó la cotización de ${OF_BIT} por la web.`, lic2 = await apiDirecta(`/licitaciones/${LIC}`);
  await bitListo(gatillo);
  check(t.almacen.getItem(`nextbrick.visto.${LIC}`) === nv.hasta, 'novedades: abrir la revisión las da por vistas');
  completa(c, 'novedad', { gatillo, quien: 'La subió Nico.', cotizaciones: lic2.n_cotizaciones, sigue: true });
  const cs = await corridasApi(), evs = await apiDirecta(`/licitaciones/${LIC}/auditoria`);
  const otras = lista({ corridas: cs.corridas, eventos: evs }, c.corrida_id, 'novedad');
  check(cs.total === 2 && cs.corridas[0].canal === 'subida' && otras[0]?.id === cAna?.corrida_id, `novedad: la de Ana queda entre las anteriores (${cs.total} revisiones)`);

  // una anterior: se ve completa, igual que la última (GET …/corridas/{id}); «Ver la última» vuelve
  n0 = pedidos.length;
  bitAnteriores().find(b => b.dataset.corrida === cAna.corrida_id).click();
  const gatAna = `Llegó la cotización de ${OF_ANA} por la web.`;
  await bitListo(gatAna);
  check(t.w.document.activeElement === E().querySelector('h1') && pedidos.slice(n0).includes(`GET /api/estudio/licitaciones/${LIC}/corridas/${cAna.corrida_id}`), 'anterior: pide esa revisión y deja el foco en el titular');
  completa(cAna, 'anterior', { gatillo: gatAna, quien: 'La subió Ana.', cotizaciones: lic2.n_cotizaciones, sigue: true });
  check(E().querySelector('#bDice h2').textContent === 'Las otras revisiones' && bitAnteriores().filter(b => b.dataset.corrida)[0]?.dataset.corrida === c.corrida_id
    && bitAnteriores().filter(b => b.dataset.corrida)[0].parentElement.querySelector('small').textContent.startsWith('La última'), 'anterior: la lista ofrece la última');
  E().querySelector('#bDice .bit-ant [data-accion=bitacora-ver]').click();
  await bitListo(gatillo);
  check(bitLis().length > 0 && E().querySelector('#bDice h2').textContent === 'Revisiones anteriores', '«Ver la última» vuelve a la última');

  // «Seguir →» lleva a donde iban las novedades: el primer hallazgo pendiente
  hs = await apiDirecta(`/licitaciones/${LIC}/hallazgos`);
  const p0 = hs.find(h => h.estado === 'pendiente');
  boton('Seguir →').click();
  await hasta(() => h1() === F.frasesDe(p0, hs).titular, 5000, 'seguir desde la bitácora');
  check(t.w.document.activeElement === E().querySelector('h1'), '«Seguir →» lleva al primer hallazgo, con el foco en el titular');

  // ---- 3. la entrada permanente: el panel de Dell; «Volver →» deja a Dell donde estaba ----
  await t.ir('dell');
  await enDell();
  E().querySelector('.lado [data-accion=como]').click();
  const entrada = $('como').querySelector('[data-accion=bitacora]');
  check(entrada?.textContent === 'Ver lo que hicimos' && $('como').textContent.includes('Lo que hice solo'), 'panel de Dell: «Lo que hice solo» con «Ver lo que hicimos»');
  check(E().querySelectorAll('[data-accion=bitacora]').length === 1, 'una sola entrada permanente en la escena');
  entrada.click();
  await bitListo(gatillo);
  check(!$('como').querySelector('[data-accion=bitacora]'), 'en la escena, el panel de Dell no se ofrece a sí mismo');
  completa(c, 'panel', { gatillo, quien: 'La subió Nico.', cotizaciones: lic2.n_cotizaciones, sigue: false });
  boton('Volver →').click();
  await enDell();

  // ---- 4. errores: la API no da la última ni la auditoría → queda la corrida que ya tenía la app, con aviso y Reintentar ----
  t.falla(new RegExp(`^GET /api/estudio/licitaciones/${LIC}/agente$`), { status: 500, cuerpo: { detail: 'Se cayó el agente' } });
  t.falla(new RegExp(`^GET /api/estudio/licitaciones/${LIC}/corridas$`), { status: 500, cuerpo: { detail: 'Se cayó la lista' } });
  E().querySelector('.lado [data-accion=como]').click();
  $('como').querySelector('[data-accion=bitacora]').click();
  await hasta(() => E().querySelector('#bDice .aviso'), 5000, 'error de la bitácora');
  check(h1() === `Llegó la cotización de ${OF_BIT} por la web.` && bitLis().length > 0, `error: igual cuenta la última que ya tenía, con su canal («${h1()}»)`);
  check(E().querySelector('#bDice .aviso').textContent.startsWith('No pude ver las revisiones anteriores. Se cayó el agente.') && E().querySelector('#bDice .aviso').getAttribute('role') === 'alert',
    `error: lo dice («${E().querySelector('#bDice .aviso').textContent}»)`);
  n0 = pedidos.length;
  boton('Reintentar').click();
  await hasta(() => bitAnteriores().length && !E().querySelector('#bDice .aviso'), 8000, 'reintentar la bitácora');
  check(t.w.document.activeElement === E().querySelector('h1') && !!boton('Volver →') && pedidos.slice(n0).includes(`GET /api/estudio/licitaciones/${LIC}/corridas`), 'reintentar: lee de nuevo, sin perder a dónde se vuelve');
  boton('Volver →').click();
  await enDell();
}
