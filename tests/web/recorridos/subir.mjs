/* Sumar una cotización con Uni, desde Dell y con todo decidido: entrar y salir, los campos (propios, con etiqueta),
   validaciones sin pedir nada, soltar el archivo, modo ejemplo; contra la API: 422 real, red caída, la subida de
   estudio/ejemplos/cotizacion-ejemplo.csv con la cuadrilla trabajando, sus hallazgos nuevos, el reemplazo, errores
   simulados (429, 413, 504), una respuesta con avisos de lectura escapada y Dell con la oferta nueva.
   Subidas reales: 3 (el límite de la API es 3 por minuto: el entorno espera si hace falta). */
export default async function subir(t) {
  const { check, hasta, espera, $, E, h1, prog, boton, muelleBtn, fondo, pendTxt, MOCK, LIC, OFERENTE, apiDirecta, pedidos } = t;
  const SUB = new RegExp(`^POST /api/estudio/licitaciones/${LIC}/cotizaciones$`);
  t.esperables(/No se encontró una tabla de precios|No se pudo leer basura\.csv|No logro conectarme|Demasiadas cotizaciones|respondió (429|413|504)|En modo ejemplo no se pueden subir|Hubo demasiados pedidos seguidos|Algo falló de este lado|El archivo pesa demasiado|No pude hacerlo|No encontré lo que buscaba/);
  await t.arrancar();
  const { F, P, B } = t;
  let HS = structuredClone(t.esperado.hallazgos);
  const titularDe = h => F.frasesDe(h, HS).titular;
  await t.llegar(HS);
  await t.decidirTodos(HS);
  const ESTUDIO = ['uni', 'compi', 'billi', 'archi', 'dell'];
  const CSV = t.ejemplo('cotizacion-ejemplo.csv');

  await t.enDell();
  const sumar = $('sumar'), rep = $('rep');
  check(!sumar.hidden && !sumar.disabled && sumar.textContent === '＋ Sumar cotización' && sumar.getAttribute('aria-label') === 'Sumar cotización de un oferente' && sumar.nextElementSibling === rep && sumar.type === 'button',
    'cabecera: «＋ Sumar cotización» (aria-label completo) junto a «Repetir»');
  const pedSub = () => pedidos.filter(p => SUB.test(p)).length;
  const aviso = c => $(`s-${c}-aviso`)?.textContent;
  const enviar = () => E().querySelector('#sForm [type=submit]').click();
  const escribir = x => t.escribir('sOferente', x);
  const elegir = f => t.elegirArchivo('sArchivo', f);
  const zona = () => E().querySelector('.soltar');
  const csv = (nombre = 'cotizacion-ejemplo.csv') => new File([CSV], nombre, { type: 'text/csv' });
  const abrir = async () => { $('sumar').click(); await hasta(() => $('sForm'), 2000, 'formulario de subida'); };
  const submitAct = () => t.w.document.activeElement === E().querySelector('#sForm [type=submit]');

  // entrar y salir sin subir
  await abrir();
  check(h1() === 'Pásame la cotización y la leo junto a las demás.', `Uni pide la cotización: «${h1()}»`);
  check(E().querySelector('.lado .nom')?.textContent === 'Uni' && fondo() === P.integrante('uni').fondo, 'la recibe Uni, con su color');
  check(muelleBtn('uni').getAttribute('aria-current') === 'true', 'el muelle marca a Uni');
  check(t.w.document.activeElement === $('sOferente'), 'el foco parte en el nombre del oferente');
  escribir('Alguien');
  t.bajar();
  boton('Volver sin subir').click(); await t.enDell();
  check(!$('sForm') && t.scroll === 0, 'Volver sin subir: de vuelta en Dell, arriba');
  check(pedSub() === 0, 'salir no envía nada');
  await abrir();
  check($('sOferente').value === '' && !zona().classList.contains('con'), 'al volver a abrir, el formulario parte limpio');

  // los campos: propios, con etiqueta; el input de archivo es nativo pero no se ve
  check(E().querySelector('label[for=sOferente]')?.textContent === 'Nombre del oferente' && $('sOferente').type === 'text' && $('sOferente').maxLength === 80, 'nombre: etiqueta visible, texto, máx. 80');
  const fi = $('sArchivo');
  check(fi.type === 'file' && fi.accept === '.xlsx,.csv,.pdf' && !fi.hidden && !fi.disabled && fi.tabIndex === 0, 'archivo: input enfocable con el teclado, accept xlsx/csv/pdf');
  const nombreArchivo = fi.getAttribute('aria-labelledby').split(' ').map(i => $(i)?.textContent).join(' ');
  check(!!E().querySelector('.soltar > label[for=sArchivo]') && nombreArchivo.startsWith('Archivo de la cotización Suelta aquí el archivo o haz clic para elegirlo') && nombreArchivo.includes('hasta 4 MB'), `archivo: la zona es su <label> («${nombreArchivo}»)`);
  const css = (await import('node:fs')).readFileSync(t.WEB + 'css/app.css', 'utf8');
  check(/\.soltar input\{[^}]*opacity:0/.test(css) && css.includes('.soltar input:focus-visible+label'), 'CSS: el input de archivo no se ve; su foco se ve en la zona');
  t.sinNativos('subir');

  // validaciones antes de enviar: no piden nada
  enviar();
  check(aviso('oferente') === 'Escribe el nombre del oferente.' && $('sOferente').getAttribute('aria-invalid') === 'true'
    && $('sOferente').getAttribute('aria-describedby') === 's-oferente-aviso' && t.w.document.activeElement === $('sOferente'), 'vacío: aviso junto al nombre, con el foco ahí');
  escribir('   ');
  check(!aviso('oferente') && !$('sOferente').hasAttribute('aria-invalid'), 'escribir quita el aviso');
  enviar();
  check(aviso('oferente') === 'Escribe el nombre del oferente.', 'solo espacios cuenta como vacío');
  escribir('  Montajes   Quebrada Verde ');
  enviar();
  check(aviso('archivo') === 'Elige el archivo de la cotización.' && t.w.document.activeElement === $('sArchivo') && $('sArchivo').getAttribute('aria-invalid') === 'true', 'sin archivo: aviso en la zona, foco en el input');
  check($('sOferente').value === '  Montajes   Quebrada Verde ', 'el nombre escrito se conserva');
  elegir(new File(['x'], 'planos.dwg'));
  check(aviso('archivo') === 'No sé leer «planos.dwg». Sube la cotización en Excel (.xlsx), CSV o PDF.', `extensión: «${aviso('archivo')}»`);
  elegir(new File([new Uint8Array(4 * 1024 * 1024 + 1)], 'Oferta.PDF'));
  check(aviso('archivo') === '«Oferta.PDF» pesa 4,1 MB y lo máximo que puedo recibir son 4 MB. Prueba con una versión más liviana.', `más de 4 MB: «${aviso('archivo')}»`);
  check(!zona().classList.contains('con'), 'un archivo rechazado no queda elegido');
  elegir(new File([], 'vacia.csv'));
  check(aviso('archivo') === '«vacia.csv» está vacío.', 'archivo vacío');
  elegir(new File([new Uint8Array(4 * 1024 * 1024)], 'justo.xlsx'));
  check(!aviso('archivo') && zona().classList.contains('con') && zona().textContent.includes('justo.xlsx') && zona().textContent.includes('4 MB'), 'justo 4 MB se acepta: nombre y tamaño a la vista');
  check(t.w.document.activeElement === $('sArchivo'), 'tras elegir, el foco sigue en el archivo');
  const ov = new t.w.Event('dragover', { bubbles: true, cancelable: true });
  zona().querySelector('label').dispatchEvent(ov);
  check(ov.defaultPrevented && zona().classList.contains('encima'), 'arrastrar encima marca la zona');
  zona().dispatchEvent(new t.w.MouseEvent('dragleave', { bubbles: true, relatedTarget: null }));
  check(!zona().classList.contains('encima'), 'salir arrastrando la desmarca');
  const drop = new t.w.Event('drop', { bubbles: true, cancelable: true });
  Object.defineProperty(drop, 'dataTransfer', { value: { files: [csv()] } });
  E().querySelector('h1').dispatchEvent(drop);
  check(drop.defaultPrevented && zona().textContent.includes('cotizacion-ejemplo.csv') && zona().textContent.includes(F.peso(CSV.length)), `soltar elige el archivo (${F.peso(CSV.length)})`);
  // (Dell sí lee las versiones de cada oferente: GET …/cotizaciones/{oferente}/versiones)
  const escrituras = () => pedidos.filter(p => !p.startsWith('GET ') && p.includes('cotizaciones'));
  check(pedSub() === 0 && !escrituras().length, `las validaciones no mandan nada (${escrituras().join(', ')})`);

  if (MOCK) {
    enviar();
    await hasta(() => aviso('envio'), 3000, 'rechazo del modo ejemplo');
    check(aviso('envio') === 'En modo ejemplo no se pueden subir cotizaciones: para eso hace falta la versión conectada.', `modo ejemplo: «${aviso('envio')}»`);
    check(!pedidos.some(p => p.includes('/api/')), 'modo ejemplo: no llama a la API');
    check($('sOferente').value === '  Montajes   Quebrada Verde ' && zona().textContent.includes('cotizacion-ejemplo.csv'), 'tras el error, nombre y archivo siguen elegidos');
    check(submitAct(), 'el foco queda en «Leer la cotización»');
    check(prog() === 'Todo revisado' && !$('sumar').disabled, 'el error no cambia nada más');
    boton('Volver sin subir').click(); await t.enDell();
    return;
  }

  // error de la API (422 de verdad): el detail tal cual
  elegir(new File(['hola;chao\n'], 'basura.csv', { type: 'text/csv' }));
  enviar();
  await hasta(() => aviso('envio'), 30000, 'error 422');
  let u = t.ultima(SUB);
  check(u?.status === 422 && aviso('envio') === `${u.cuerpo.detail}.`.replace(/\.\.$/, '.'), `422: el detail tal cual («${aviso('envio')}»)`);
  check($('s-envio-aviso').getAttribute('role') === 'alert' && submitAct(), 'el error se anuncia y el foco queda en «Leer la cotización»');
  check($('sOferente').value === '  Montajes   Quebrada Verde ' && zona().textContent.includes('basura.csv'), 'tras el error, nombre y archivo siguen ahí');
  elegir(csv());
  check(!aviso('envio'), 'elegir otro archivo quita el error anterior');
  t.falla(SUB, { red: true });
  enviar();
  await hasta(() => aviso('envio'), 5000, 'error de red');
  check(aviso('envio') === 'No logro conectarme: revisa tu conexión a internet y vuelve a intentarlo.' && submitAct(), `sin red: «${aviso('envio')}»`);

  // la subida de verdad, con la cuadrilla trabajando mientras tanto
  const int0 = t.intervalos.size, n0 = pedSub(), cot0 = t.esperado.lic.n_cotizaciones;
  t.falla(SUB, { demora: 4200 });
  enviar();
  check(h1() === `Estoy leyendo la cotización de ${OFERENTE}…`, `esperando: «${h1()}»`);
  check(E().querySelector('.dice').getAttribute('aria-busy') === 'true' && !$('sForm') && t.w.document.activeElement === E().querySelector('h1'), 'esperando: sin formulario (no hay doble envío), foco en el titular');
  check($('sumar').disabled && $('rep').disabled, 'esperando: no se puede sumar otra ni repetir la llegada');
  check([...$('muelle').querySelectorAll('button')].every(b => b.disabled), 'esperando: el muelle queda deshabilitado');
  check(ESTUDIO.every(id => muelleBtn(id).dataset.e === 'trabaja') && muelleBtn('cady').dataset.e !== 'trabaja', 'esperando: trabajan los cinco del estudio; Cady no');
  check(E().querySelector('.lado .mono')?.dataset.e === 'trabaja', 'Uni trota mientras lee');
  check(t.intervalos.size === int0 + 1, 'un solo reloj para rotar las frases');
  rep.click(); sumar.click(); muelleBtn('dell').click();
  check(!!$('subirHace') && !$('cargaT'), 'los botones deshabilitados no hacen nada');
  const frases = new Set(), esperadas = new Set(ESTUDIO.map(id => { const c = P.integrante(id); return `${c.nombre}: ${c.haciendo.toLowerCase()}…`; }));
  await hasta(() => { const x = $('subirHace')?.textContent; if (x) frases.add(x); return /^Leí/.test(h1()); }, 60000, 'resultado de la subida');
  check(frases.size >= 2 && [...frases].every(x => esperadas.has(x)), `rotan lo que hacen los Brickies (${[...frases].join(' / ')})`);
  check(pedSub() - n0 === 1, 'una sola subida');
  check(t.intervalos.size === int0, 'al terminar, el reloj de las frases se limpia');
  u = t.ultima(SUB);
  const r = u.cuerpo, nNuevos = r.hallazgos_nuevos.length;
  check(u.status === 200 && r.oferente === OFERENTE && r.partidas_leidas > 0 && nNuevos > 0 && r.reemplazada === false,
    `la API leyó ${r.partidas_leidas} partidas y trajo ${nNuevos} hallazgos nuevos`);
  check(h1() === F.subida(r, nNuevos).titular && h1().startsWith(`Leí ${r.partidas_leidas} partidas de ${OFERENTE}. Encontré ${nNuevos}`), `resultado: «${h1()}»`);
  check(E().querySelector('.dice>p').textContent === F.subida(r, nNuevos).detalle && !E().querySelector('.dice h2'), `sin reemplazo ni avisos de lectura: «${E().querySelector('.dice>p').textContent}»`);
  check(t.w.document.activeElement === E().querySelector('h1'), 'el foco va al resultado');
  check(E().querySelector('.lado .mono')?.dataset.e === 'listo' && ESTUDIO.every(id => muelleBtn(id).dataset.e === 'listo'), 'los Brickies quedan listos');
  check(!$('sumar').disabled && !$('rep').disabled && [...$('muelle').querySelectorAll('button')].every(b => !b.disabled), 'al terminar, todo vuelve a estar disponible');
  const apiHs = await apiDirecta(`/licitaciones/${LIC}/hallazgos`), lic = await apiDirecta(`/licitaciones/${LIC}`);
  check(HS.every(h => apiHs.find(x => x.id === h.id)?.estado === h.estado), `las ${HS.length} decisiones previas siguen en la API`);
  check(r.hallazgos_nuevos.every(n => apiHs.find(x => x.id === n.id)?.estado === 'pendiente'), `los ${nNuevos} nuevos, pendientes en la API`);
  check(lic.n_cotizaciones === cot0 + 1 && lic.cotizaciones.some(c => c.oferente === OFERENTE), `la licitación ya tiene ${cot0 + 1} cotizaciones`);
  const pendApi = apiHs.filter(h => h.estado === 'pendiente').length;
  check(prog() === pendTxt(pendApi), `barra: «${prog()}» (la API tiene ${pendApi} pendientes)`);
  for (const id of ['uni', 'compi', 'billi', 'archi']) {
    const n = apiHs.filter(h => h.estado === 'pendiente' && P.integranteDe(h)?.id === id).length;
    check(muelleBtn(id).querySelector('.gl').textContent === String(n), `contador de ${id} = ${n}`);
  }
  HS = apiHs;
  const hice = B.loQueHice(r.corrida_agente, 'uni');
  E().querySelector('.lado [data-accion=como]').click();
  check(hice.every(l => $('como').textContent.includes(l)), `el panel de Uni usa la corrida de la respuesta (${hice.length} líneas)`);
  // ver la primera y decidir los pendientes
  const pendientes = HS.filter(h => h.estado === 'pendiente');
  boton(pendientes.length === 1 ? 'Verla →' : 'Ver la primera →').click();
  for (const [i, h] of pendientes.entries()) {
    await hasta(() => h1() === titularDe(h), 5000, `hallazgo nuevo ${i + 1}`);
    if (r.hallazgos_nuevos.some(n => n.id === h.id)) {
      check(E().querySelector('.cod').textContent.includes(OFERENTE) || h.oferente === OFERENTE, `hallazgo nuevo ${i + 1}: es de ${OFERENTE}`);
      const q = B.preguntaDe(r.corrida_agente, h.id);
      check(!q || E().querySelector('.te-pregunto')?.textContent === q.pregunta, `hallazgo nuevo ${i + 1}: pregunta de la corrida nueva${q ? '' : ' (no hay)'}`);
    }
    boton(F.frasesDe(h, HS).ok).click();
    h.estado = 'confirmada';
    await hasta(() => E().querySelector('.resp'), 3000, 'respuesta');
  }
  await t.enDell();
  check(prog() === 'Todo revisado', `tras los nuevos: «${prog()}»`);

  // la misma cotización otra vez: la reemplaza y lo ya decidido queda como estaba
  await abrir();
  escribir(OFERENTE); elegir(csv());
  enviar();
  await hasta(() => /^Leí/.test(h1()), 60000, 'reemplazo');
  const r2 = t.ultima(SUB).cuerpo, n2 = r2.hallazgos_nuevos.length;
  check(r2.reemplazada === true, 'la API la reemplazó');
  const hs2 = await apiDirecta(`/licitaciones/${LIC}/hallazgos`), pend2 = hs2.filter(h => h.estado === 'pendiente').length;
  // previos: lo que ya había de ese oferente (se conserva con sus decisiones al reemplazar)
  const deEl = hs2.filter(h => h.oferente === OFERENTE), previos = { n: deEl.length, pend: deEl.filter(h => h.estado === 'pendiente').length };
  const fr2 = F.subida(r2, pend2, previos);
  // desde #110 el reemplazo es una versión nueva: lo dice la línea de la versión (con «Ver qué cambió»), no el detalle
  check(h1() === fr2.titular && E().querySelector('.dice>p').textContent === fr2.detalle && !fr2.detalle.startsWith('Ya tenía'),
    `reemplazo (${n2} nuevos para la API): «${h1()}» «${E().querySelector('.dice>p').textContent}»`);
  check(r2.version === 2 && /^Esta es la segunda versión de .+\. Guardé la primera por si quieres volver a ella\./.test([...E().querySelectorAll('.dice p')].map(x => x.textContent).find(x => x.startsWith('Esta es')) || '')
    && !!boton('Ver qué cambió'), `el reemplazo queda como segunda versión, con «Ver qué cambió» (versión ${r2.version})`);
  check(pend2 === 0 && !boton('Ver la primera →') && !boton('Verla →') && !!boton('Seguir →') && prog() === 'Todo revisado', 'sin pendientes nuevos: solo «Seguir →»');
  boton('Seguir →').click(); await t.enDell();

  // errores sin respuesta de la API (simulados): 429 con y sin detail, 413 y 504 de la plataforma
  await abrir();
  escribir('Otra Constructora'); elegir(csv('otra.csv'));
  for (const [f, txt] of [
    [{ status: 429, cuerpo: { detail: 'Demasiadas cotizaciones subidas desde tu conexión (máximo 3 por minuto). Espera un minuto.' } },
      'Demasiadas cotizaciones subidas desde tu conexión (máximo 3 por minuto). Espera un minuto.'],
    [{ status: 429, texto: 'Too Many Requests' }, 'Se subieron demasiadas cotizaciones seguidas. Espera un minuto y vuelve a intentarlo.'],
    [{ status: 413, texto: 'Request Entity Too Large' }, 'El archivo pesa demasiado para subirlo: el máximo es 4 MB.'],
    [{ status: 504, texto: 'An error occurred' }, 'Algo falló de este lado y no alcancé a terminar. Vuelve a intentarlo en un momento.']]) {
    t.falla(SUB, f);
    enviar();
    await hasta(() => aviso('envio'), 3000, `error ${f.status}`);
    check(aviso('envio') === txt, `${f.status}${f.texto ? ' sin detail' : ''}: «${aviso('envio')}»`);
  }
  // respuesta con avisos de lectura y sin hallazgos (simulada): todo dato, escapado
  t.falla(SUB, { status: 200, cuerpo: { oferente: 'Otra <b id="inj">Constructora</b>', partidas_leidas: 1, reemplazada: false,
    avisos_lectura: ['Fila 4 sin precio: <img src=x onerror="globalThis.PWN=9">', 'Moneda en UF'], hallazgos_nuevos: [], corrida_agente: null } });
  enviar();
  await hasta(() => /^Leí/.test(h1()), 5000, 'resultado simulado');
  check(h1() === 'Leí 1 partida de Otra <b id="inj">Constructora</b> y no encontré nada que revisar.' && !$('inj'), `sin hallazgos: «${h1()}»`);
  check(E().querySelector('.dice>p').textContent === 'Queda en la comparación: Dell ya la considera en su recomendación.', 'sin hallazgos: queda en la comparación de Dell');
  check(E().querySelector('.dice h2')?.textContent === 'Al leerla noté'
    && [...E().querySelectorAll('.chq li')].map(li => li.textContent).join('|') === 'Fila 4 sin precio: <img src=x onerror="globalThis.PWN=9">|Moneda en UF'
    && !E().querySelector('.chq img') && !globalThis.PWN, 'avisos de lectura a la vista, como texto');
  boton('Seguir →').click(); await t.enDell();

  // Dell ya pondera con la oferta nueva
  const rk = await apiDirecta(`/licitaciones/${LIC}/ranking?preset=equilibrado`);
  await hasta(() => E().querySelectorAll('.rk .f').length === rk.oferentes.length, 3000, `ranking con ${rk.oferentes.length}`);
  check(rk.oferentes.length === cot0 + 1 && [...E().querySelectorAll('.rk .f .n')].some(n => n.firstChild.textContent === OFERENTE), `Dell muestra a ${OFERENTE} en el ranking`);
  check(!!t.opcion('aQuien', OFERENTE), `y se le puede adjudicar (${OFERENTE} en el selector)`);

  // «Repetir la llegada» borra lo subido
  $('rep').click();
  HS = structuredClone(t.esperado.hallazgos);
  await t.llegar(HS);
  const [l, hs] = await Promise.all([apiDirecta(`/licitaciones/${LIC}`), apiDirecta(`/licitaciones/${LIC}/hallazgos`)]);
  check(hs.length === HS.length && l.n_cotizaciones === cot0 && !l.cotizaciones.some(c => c.oferente === OFERENTE), `Repetir la llegada borra lo subido (${hs.length} hallazgos, ${l.n_cotizaciones} cotizaciones)`);
  void espera;
}
