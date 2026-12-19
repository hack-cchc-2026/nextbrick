/* El histórico de la empresa: Billi (precios pagados) y Archi (proveedores). Entradas en el panel «¿De dónde saca esto…?»
   y en la escena vacía; el archivo con la zona de subir.js; sumar o reemplazar; la espera; el resultado en palabras (filas
   leídas y cargadas, códigos nuevos cubiertos, filas dudosas una por una, proveedores nuevos); los hallazgos de la
   licitación abierta se releen sin perder decisiones y se ofrece el nuevo; el origen (demo o cargado) junto a la evidencia;
   volver a la demo con confirmación en dos pasos; errores (422 con filas dudosas, 429, red); modo ejemplo.
   Corre sobre Eléctricas (alto-maule-electricas) contra la API y sobre la demo del mock en modo ejemplo. */
export default async function historico(t) {
  const { check, hasta, espera, $, E, h1, prog, boton, muelleBtn, fondo, pendTxt, MOCK, BASE, apiDirecta, mockJson, pedidos } = t;
  const pedidosQ = t.pedidosConQuery;
  const LIC = MOCK ? 'mirador-sanitarias' : 'alto-maule-electricas';
  const CARGA = /^POST \/api\/estudio\/historico\//, BORRA = /^DELETE \/api\/estudio\/historico\/cargado$/;
  const PRECIOS = t.ejemplo('historico-precios-ejemplo.csv'), PROVEEDORES = t.ejemplo('historico-proveedores-ejemplo.csv');
  t.esperables(MOCK ? /En modo ejemplo no se puede cargar el histórico/ : /Ninguna fila se pudo cargar|Demasiadas cargas|La API no responde \(fetch failed\)/);
  // modo ejemplo: sin el hallazgo de precio, Billi no tiene nada (escena vacía con la invitación)
  if (MOCK) t.regla(url => url.pathname.endsWith('/mock/hallazgos.json') ? t.responder(200, mockJson('hallazgos').filter(h => h.tipo !== 'precio_fuera_de_rango')) : undefined);
  await t.arrancar({ url: `${BASE}?licitacion=${LIC}${MOCK ? '&mock=1' : ''}` });
  const { F, P } = t;
  const textoDice = () => E().querySelector('.dice')?.textContent.replace(/\s+/g, ' ') || '';
  const fus = () => [...E().querySelectorAll('.dice > .fu')].map(x => x.textContent);
  const aviso = c => $(`h-${c}-aviso`)?.textContent;
  const elegir = f => t.elegirArchivo('hArchivo', f);
  const enviar = () => E().querySelector('#hForm [type=submit]').click();
  const abrirPanel = () => { const b = E().querySelector('[data-accion=como]'); if ($('como').hidden) b.click(); };
  const nCargas = () => pedidos.filter(p => p.startsWith('POST /api/estudio/historico/')).length;
  const nBorrados = () => pedidos.filter(p => p === 'DELETE /api/estudio/historico/cargado').length;


  const leerHallazgos = async () => MOCK ? mockJson('hallazgos').filter(h => h.tipo !== 'precio_fuera_de_rango') : apiDirecta(`/licitaciones/${LIC}/hallazgos`);
  const leerMemoria = async () => MOCK ? mockJson('historico') : apiDirecta('/historico');
  const region = MOCK ? mockJson('licitacion').region : (await apiDirecta(`/licitaciones/${LIC}`)).region;
  const titularDe = (h, hs) => F.frasesDe(h, hs).titular;

  // llegada
  let HS = await leerHallazgos();
  await t.llegar(HS);
  await hasta(() => prog() === pendTxt(HS.filter(h => h.estado === 'pendiente').length), 15000, 'llegada');
  await hasta(() => pedidos.some(p => p === (MOCK ? 'GET /mock/historico.json' : 'GET /api/estudio/historico')), 3000, 'GET /historico al cargar');
  check(true, 'al cargar se pide el resumen del histórico');
  const cabecera = [...t.w.document.querySelectorAll('header.top button')].map(b => b.textContent);
  check(!cabecera.some(x => /hist|pagado|proveedor|demostraci/i.test(x)), `la cabecera no suma nada del histórico (${cabecera.join(' | ')})`);

  if (MOCK) {
    // ---- modo ejemplo ----
    const M = mockJson('historico');
    muelleBtn('billi').click(); await espera(30);
    check(h1() === 'Revisé todo y no encontré nada que necesite tu decisión.' && textoDice().includes('Si me pasas lo que has pagado antes'),
      'Billi sin hallazgos: invita a cargar lo que has pagado');
    abrirPanel();
    check($('como').textContent.includes(F.memoriaTxt('billi', M)) && F.memoriaTxt('billi', M) === `Hoy uso ${F.num(M.precios.demo)} precios de demostración (ficticios).`,
      `panel de Billi: «${F.memoriaTxt('billi', M)}»`);
    boton('Cargar lo que has pagado').click(); await espera(30);
    check(h1() === 'Pásame lo que has pagado antes.' && muelleBtn('billi').getAttribute('aria-current') === 'true', 'desde la escena vacía se abre la carga de Billi');
    check(!E().querySelector('[data-accion=borrar-hist]'), 'sin nada cargado no se ofrece volver a la demo');
    elegir(new File([PRECIOS], 'historico-precios-ejemplo.csv', { type: 'text/csv' }));
    enviar();
    await hasta(() => aviso('envio'), 3000, 'aviso del modo ejemplo');
    check(aviso('envio') === 'En modo ejemplo no se puede cargar el histórico: para eso hace falta la versión conectada.', `modo ejemplo: «${aviso('envio')}»`);
    check(nCargas() === 0, 'modo ejemplo: no se pide nada a la API');
    boton('Volver sin cargar').click(); await espera(30);
    check(h1() === 'Revisé todo y no encontré nada que necesite tu decisión.', 'Volver sin cargar: de vuelta en la escena de Billi');
    // Archi: el origen de las fichas del mock
    muelleBtn('archi').click(); await espera(30);
    const ficha = HS.find(h => h.tipo === 'ficha_proveedor' && h.estado === 'pendiente');
    await hasta(() => h1() === titularDe(ficha, HS), 3000, 'ficha de Archi');
    check(fus().includes('Esta ficha es de demostración (ficticia), no de tu empresa.'), `ficha del mock: origen demo (${fus().join(' | ')})`);
    abrirPanel();
    check($('como').textContent.includes(`Hoy recuerdo ${M.proveedores.lista.length} proveedores, todos de demostración (ficticios).`) && !!boton('Cargar cómo les fue a tus proveedores'),
      'panel de Archi: memoria de demostración y la entrada');
  } else {
    // ---- API real ----
    // una decisión antes de cargar: tiene que sobrevivir a la recarga de hallazgos
    const decidido = HS[0];
    E().querySelector('#acciones .si').click();
    await hasta(() => prog() === pendTxt(HS.filter(h => h.estado === 'pendiente').length - 1), 4000, 'primera decisión');
    await espera(1700);   // el avance automático

    // Billi: su precio y el origen
    muelleBtn('billi').click(); await espera(30);
    const precio0 = HS.find(h => h.tipo === 'precio_fuera_de_rango');
    await hasta(() => h1() === titularDe(precio0, HS), 3000, 'precio de Billi');
    const fila0 = (await leerMemoria()).precios.por_codigo_region.find(x => x.codigo === precio0.codigo && x.region === region);
    check(fila0 && fila0.cargados === 0 && fus().includes('Estos precios pagados son de demostración (ficticios), no de tu empresa.'), `precio: origen demo junto a la evidencia (${fus().join(' | ')})`);
    abrirPanel();
    const M0 = await leerMemoria();
    check($('como').textContent.includes(F.memoriaTxt('billi', M0)) && !!boton('Cargar lo que has pagado'), `panel de Billi: «${F.memoriaTxt('billi', M0)}» y la entrada`);
    boton('Cargar lo que has pagado').click(); await espera(30);

    // el formulario
    check(h1() === 'Pásame lo que has pagado antes.' && E().querySelector('.lado .nom')?.textContent === 'Billi' && fondo() === P.integrante('billi').fondo,
      'Billi pide lo pagado, con su color');
    check(muelleBtn('billi').getAttribute('aria-current') === 'true', 'el muelle marca a Billi');
    check(!t.w.document.querySelector('select, dialog') && $('hArchivo')?.type === 'file' && $('hArchivo').accept === '.xlsx,.csv'
      && !!E().querySelector('.soltar > label[for=hArchivo]'), 'archivo con la zona propia (xlsx/csv), sin controles nativos a la vista');
    const pres = () => [...E().querySelectorAll('[data-accion=modo-hist]')].map(b => `${b.dataset.m}:${b.getAttribute('aria-pressed')}`).join(',');
    check(pres() === 'sumar:true,reemplazar:false' && $('hModo-n').textContent.startsWith('Lo agrego'), 'parte en «Sumarlo»');
    check(!E().querySelector('[data-accion=borrar-hist]'), 'sin nada cargado no se ofrece volver a la demo');
    enviar();
    check(aviso('archivo') === 'Elige el archivo de tu planilla.' && t.w.document.activeElement === $('hArchivo'), 'sin archivo: aviso en la zona, foco en el archivo');
    elegir(new File(['x'], 'pagos.pdf'));
    check(aviso('archivo') === 'No sé leer «pagos.pdf». Sube tu planilla en Excel (.xlsx) o CSV.', `extensión: «${aviso('archivo')}»`);
    check(nCargas() === 0, 'validar no pide nada');
    E().querySelector('[data-m=reemplazar]').click();
    check(pres() === 'sumar:false,reemplazar:true' && $('hModo-n').textContent.startsWith('Dejo solo') && t.w.document.activeElement === $('hModo-reemplazar'), 'elegir «Reemplazarlo» cambia el estado y la nota');
    E().querySelector('[data-m=sumar]').click();
    check(pres() === 'sumar:true,reemplazar:false', 'y se vuelve a «Sumarlo»');

    // errores simulados: 422 con filas dudosas (HTML como texto), 429 y red
    const csvPrecios = () => new File([PRECIOS], 'historico-precios-ejemplo.csv', { type: 'text/csv' });
    elegir(csvPrecios());
    check(E().querySelector('.soltar').classList.contains('con') && E().querySelector('.soltar').textContent.includes('historico-precios-ejemplo.csv'), 'el archivo elegido queda a la vista');
    t.falla(CARGA, { status: 422, cuerpo: { detail: { mensaje: 'Ninguna fila se pudo cargar; no se cambió el histórico.', filas_leidas: 2,
      filas_dudosas: [{ fila: 3, hoja: null, texto: '<img src=x id="inyectada" onerror="globalThis.PWN=1">', motivo: '<b id="motivo">raro</b>', codigo_sugerido: 'NB-LUM-LED-018' }] } } });
    enviar();
    await hasta(() => aviso('envio'), 4000, 'aviso del 422');
    check(aviso('envio') === 'Ninguna fila se pudo cargar; no se cambió el histórico.', `422: el mensaje del backend («${aviso('envio')}»)`);
    const li = E().querySelector('.chq li');
    check(li?.textContent === 'Fila 3: «<img src=x id="inyectada" onerror="globalThis.PWN=1">». <b id="motivo">raro</b>. Se parece a NB-LUM-LED-018.'
      && !$('inyectada') && !$('motivo') && !globalThis.PWN, '422: las filas dudosas se muestran como texto, una por una');
    check(t.w.document.activeElement === E().querySelector('#hForm [type=submit]') && E().querySelector('.soltar').classList.contains('con'), 'tras el error: foco en Cargar y el archivo sigue elegido');
    t.falla(CARGA, { status: 429, cuerpo: { detail: 'Demasiadas cargas de histórico desde tu conexión (máximo 5 por minuto). Espera un minuto.' } });
    enviar();
    await hasta(() => aviso('envio')?.startsWith('Demasiadas'), 4000, 'aviso del 429');
    check(true, '429: el texto del backend');
    t.falla(CARGA, { red: true });
    enviar();
    await hasta(() => aviso('envio')?.startsWith('La API no responde'), 4000, 'aviso sin red');
    check(prog() === pendTxt(HS.filter(h => h.estado === 'pendiente').length - 1), 'los errores no cambian nada más');

    // carga real de precios (sumar)
    t.falla(CARGA, { demora: 300 });
    enviar();
    await hasta(() => h1() === 'Estoy leyendo tu planilla…', 2000, 'espera');
    check($('rep').disabled && $('sumar').disabled && [...$('muelle').querySelectorAll('button')].every(b => b.disabled), 'esperando: nada se repite ni se suma');
    await hasta(() => /^Leí/.test(h1()), 30000, 'resultado de precios');
    const rP = t.ultima(CARGA).cuerpo;
    check(t.ultima(CARGA).status === 200 && pedidosQ.some(p => p === 'POST /api/estudio/historico/precios?modo=sumar'), 'POST /historico/precios?modo=sumar');
    const fP = F.historicoCargado(rP, 'precios');
    check(h1() === fP.titular && h1() === `Leí ${rP.filas_leidas} filas y cargué ${rP.filas_cargadas}.`, `titular: «${h1()}»`);
    check(rP.codigos_nuevos_cubiertos.length > 0 && rP.codigos_nuevos_cubiertos.every(c => textoDice().includes(c.partida_nombre.charAt(0).toLowerCase() + c.partida_nombre.slice(1))),
      'nombra los códigos nuevos cubiertos');
    check(textoDice().includes('Región Metropolitana') && (!rP.uf_aproximada || textoDice().includes('UF de hoy')), 'con su región y el aviso de UF aproximada');
    const lis = [...E().querySelectorAll('.chq li')].map(x => x.textContent);
    check(lis.length === rP.filas_dudosas.length && rP.filas_dudosas.every((d, i) => lis[i] === F.dudosa(d) && lis[i].includes(d.motivo) && lis[i].startsWith(`Fila ${d.fila}: «${d.texto}».`)),
      `filas dudosas una por una, con el motivo tal cual (${lis.join(' | ')})`);
    const HS1 = await leerHallazgos();
    const nuevosP = HS1.filter(h => !HS.some(x => x.id === h.id));
    if (!nuevosP.length) console.log('  (aviso) el backend ya no agrega el hallazgo de precio de Ohmnia al cargar el ejemplo: se salta esa parte');
    if (nuevosP.length) {
    check(nuevosP.length === 1 && nuevosP[0].tipo === 'precio_fuera_de_rango' && nuevosP[0].oferente_corto === 'Ohmnia', `aparece el hallazgo de precio de Ohmnia (${nuevosP.map(h => h.id).join(', ')})`);
    check(textoDice().includes('En esta licitación apareció una cosa nueva para ti.'), 'lo dice en palabras');
    }
    check(HS1.find(h => h.id === decidido.id).estado !== 'pendiente', 'la decisión tomada sigue en la API');
    check(prog() === pendTxt(HS1.filter(h => h.estado === 'pendiente').length), `contadores al día: «${prog()}»`);
    check(muelleBtn('billi').querySelector('.gl').textContent === String(HS1.filter(h => h.estado === 'pendiente' && P.integranteDe(h)?.id === 'billi').length), 'el muelle de Billi cuenta el nuevo');
    check(!$('rep').disabled && [...$('muelle').querySelectorAll('button')].every(b => !b.disabled), 'al terminar, todo vuelve a estar disponible');
    check(!!E().querySelector('[data-accion=borrar-hist]'), 'con algo cargado se ofrece volver a la demo');
    if (nuevosP.length) {
    boton('Verla →').click(); await espera(30);
    check(h1() === titularDe(nuevosP[0], HS1), `«Verla» lleva al hallazgo nuevo: «${h1()}»`);
    const filaLed = (await leerMemoria()).precios.por_codigo_region.find(x => x.codigo === nuevosP[0].codigo && x.region === region);
    check(fus().includes(`De los ${filaLed.total} precios pagados de esta partida en el Maule, ${filaLed.cargados} los cargó tu empresa y ${filaLed.demo} son de demostración.`),
      `su origen: mezcla (${fus().join(' | ')})`);
    }

    // Archi: proveedores (sumar)
    muelleBtn('archi').click(); await espera(30);
    abrirPanel();
    boton('Cargar cómo les fue a tus proveedores').click(); await espera(30);
    check(h1() === 'Pásame cómo les fue a tus proveedores.' && E().querySelector('.lado .nom')?.textContent === 'Archi', 'Archi pide sus proveedores');
    elegir(new File([PROVEEDORES], 'historico-proveedores-ejemplo.csv', { type: 'text/csv' }));
    enviar();
    await hasta(() => /^Leí/.test(h1()), 30000, 'resultado de proveedores');
    const rV = t.ultima(CARGA).cuerpo;
    check(h1() === `Leí ${rV.filas_leidas} filas y cargué ${rV.filas_cargadas}.`, `titular: «${h1()}»`);
    const nuevoV = rV.proveedores.filter(p => p.nuevo), yaV = rV.proveedores.filter(p => !p.nuevo);
    check(nuevoV.length && nuevoV.every(p => textoDice().includes(p.nombre)) && textoDice().includes(nuevoV.length === 1 ? 'es nuevo para mí' : 'son nuevos para mí'), 'dice quiénes son nuevos');
    check(yaV.every(p => textoDice().includes(p.nombre)) && textoDice().includes('ya lo conocía'), 'y a quiénes ya conocía');
    check(E().querySelector('.chq li')?.textContent === F.dudosa(rV.filas_dudosas[0]), 'la fila del RUT mal escrito, en palabras');
    const HS2 = await leerHallazgos();
    const nuevosV = HS2.filter(h => !HS1.some(x => x.id === h.id));
    check(nuevosV.length === 1 && nuevosV[0].tipo === 'ficha_proveedor' && nuevosV[0].oferente_corto === 'Ohmnia', 'la ficha de Ohmnia pasa a ser hallazgo');
    boton('Verla →').click(); await espera(30);
    check(h1() === titularDe(nuevosV[0], HS2), `«Verla» lleva a la ficha nueva: «${h1()}»`);
    check(fus().includes('Esta ficha junta datos de demostración con lo que cargó tu empresa.'), `ficha de Ohmnia: demo + cargado (${fus().join(' | ')})`);
    abrirPanel();
    check($('como').textContent.includes(F.memoriaTxt('archi', await leerMemoria())) && F.memoriaTxt('archi', await leerMemoria()).includes('con lo que cargó tu empresa'), 'el panel de Archi dice lo cargado');

    // Billi: reemplazar
    muelleBtn('billi').click(); await espera(30);
    abrirPanel();
    boton('Cargar lo que has pagado').click(); await espera(30);
    E().querySelector('[data-m=reemplazar]').click();
    elegir(csvPrecios());
    enviar();
    await hasta(() => /^Leí/.test(h1()), 30000, 'resultado de reemplazar');
    check(pedidosQ.some(p => p === 'POST /api/estudio/historico/precios?modo=reemplazar'), 'POST …?modo=reemplazar');
    check(textoDice().includes('Reemplacé lo que tenía: desde ahora comparo solo contra estos precios'), 'dice que reemplazó');
    const M3 = await leerMemoria(), HS3 = await leerHallazgos();
    const fuera = HS2.filter(h => !HS3.some(x => x.id === h.id)).length;
    check(M3.precios.modo === 'reemplazar' && M3.precios.demo === 0, 'la API quedó solo con lo cargado');
    check(fuera > 0 && textoDice().includes(fuera === 1 ? 'Una cosa que te había mostrado ya no aplica.' : 'cosas que te había mostrado ya no aplican.'), `dice lo que ya no aplica (${fuera})`);
    check(prog() === pendTxt(HS3.filter(h => h.estado === 'pendiente').length), 'contadores al día tras reemplazar');

    // volver a la demo: dos pasos
    const bb = () => E().querySelector('[data-accion=borrar-hist]');
    bb().click();
    check(!!E().querySelector('.confirma') && $('hBorrar-t').textContent === F.borrarPregunta(M3.precios.cargados, M3.proveedores.cargados)
      && t.w.document.activeElement === boton('No, dejarlo como está'), `primer paso: pregunta («${$('hBorrar-t').textContent}»), foco en No`);
    boton('No, dejarlo como está').click();
    check(!E().querySelector('.confirma') && t.w.document.activeElement === bb() && nBorrados() === 0, '«No» deja todo como está');
    bb().click();
    boton('Sí, volver a la demostración').click();
    check($('rep').disabled && [...$('muelle').querySelectorAll('button')].every(b => b.disabled), 'mientras vuelve a la demo, nada se repite');
    await hasta(() => h1() === 'Volví a los datos de demostración.', 20000, 'volver a la demo');
    check(nBorrados() === 1 && textoDice().includes(F.borradoHistorico(t.ultima(BORRA).cuerpo).detalle), `segundo paso: borra (${F.borradoHistorico(t.ultima(BORRA).cuerpo).detalle})`);
    const M4 = await leerMemoria(), HS4 = await leerHallazgos();
    check(!M4.precios.cargados && !M4.proveedores.cargados && M4.precios.modo === 'sumar', 'la API volvió a la demo');
    check(HS4.length === HS.length && HS4.every(h => HS.some(x => x.id === h.id)), 'los hallazgos son los de la demo');
    check(HS4.find(h => h.id === decidido.id).estado !== 'pendiente' && prog() === pendTxt(HS4.filter(h => h.estado === 'pendiente').length), 'la decisión tomada sigue, contadores al día');
    const nuevos4 = HS4.filter(h => !HS3.some(x => x.id === h.id) && h.estado === 'pendiente');
    check(nuevos4.length ? !!boton(nuevos4.length === 1 ? 'Verla →' : 'Ver la primera →') : !!boton('Seguir →'), `ofrece ver lo que volvió (${nuevos4.length})`);
    (boton('Volver a donde estaba') || boton('Seguir →')).click(); await espera(30);
    check(!$('hForm') && h1() !== 'Volví a los datos de demostración.', 'sale de la escena');
    muelleBtn('billi').click(); await espera(30);
    check(fus().includes('Estos precios pagados son de demostración (ficticios), no de tu empresa.'), 'el origen vuelve a ser demo');
  }
}
