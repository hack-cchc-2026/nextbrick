/* «Es otra» en la línea dudosa: Uni pregunta cuál es y deja elegirla entre las partidas del itemizado con el selector
   propio y una búsqueda (sin tildes ni mayúsculas, «no encuentro», volver); itemizado caído y Reintentar; sin elegir;
   422 de la decisión; «Aprendiéndola…», lo que aprende (API, auditoría, registro de Archi, «Lo que aprendí») y el avance
   a lo nuevo; «Ninguna: déjala fuera». Además el RUT de la subida: campo propio y opcional, dígito verificador, formato
   al salir, 400 de RUT junto al campo, 409 real si otra ventana adjudica, y la subida real con RUT que la API guarda.
   Las funciones puras de elegir.js y subir.js (RUT) en los dos modos. En modo ejemplo «Es otra» descarta como antes. */
import fs from 'node:fs';

export default async function elegir(t) {
  const { check, hasta, espera, $, E, h1, prog, boton, muelleBtn, pendTxt, antes, MOCK, LIC, OFERENTE, WEB, apiDirecta, mockJson, pedidos } = t;
  const { aria, opcionesDe, valorDe, elegirTeclado } = t;
  t.esperables(MOCK ? /En modo ejemplo no se pueden subir cotizaciones|En modo ejemplo no se puede elegir otra partida/
    : /falla simulada|no está en el catálogo|ya está adjudicada|ya no recibe cotizaciones|RUT inválido/);
  // lo que manda la app en POST …/decision y el RUT de POST …/cotizaciones (también cuando la respuesta es simulada)
  const decisiones = [];
  let rutEnviado;
  t.regla((url, o, clave) => {
    if (/^POST .*\/decision$/.test(clave)) decisiones.push(JSON.parse(o.body));
    if (/^POST .*\/cotizaciones$/.test(clave)) rutEnviado = o.body?.get?.('rut') ?? null;
  });
  const PRESUP = /^GET \/api\/estudio\/licitaciones\/[^/]+\/presupuesto$/, DECIDE = /^POST .*\/decision$/, SUBE = /^POST .*\/cotizaciones$/;
  await t.arrancar();
  const { F, A } = t;
  const EL = await t.modulo('elegir'), SUB = await t.modulo('subir');

  const minuscula = s => (s && !/^.[A-ZÁÉÍÓÚÑ]/.test(s) ? s.charAt(0).toLowerCase() + s.slice(1) : s || '');
  const leerHS = async () => MOCK ? mockJson('hallazgos') : apiDirecta(`/licitaciones/${LIC}/hallazgos`);
  /* Una página nueva, como la primera visita de este navegador (sin novedades que contar), en la línea dudosa. */
  const enLaDudosa = async (etiqueta, nueva = true) => {
    if (nueva) { t.almacen.clear(); await t.abrirPagina(); }
    const hs = await leerHS(), hd = hs.find(h => h.tipo === 'codigo_dudoso');
    await hasta(() => h1() === F.frasesDe(hd, hs).titular, 10000, `la línea dudosa (${etiqueta})`);
    return { hs, hd };
  };
  const pedHallazgos = () => pedidos.filter(p => p === `GET /api/estudio/licitaciones/${LIC}/hallazgos`).length;
  const nSubidas = () => pedidos.filter(p => SUBE.test(p)).length;
  const escribir = (id, v) => t.escribir(id, v);
  const salir = id => $(id).dispatchEvent(new t.w.Event('change', { bubbles: true }));
  const csv = () => new File([t.ejemplo('cotizacion-ejemplo.csv')], 'cotizacion-ejemplo.csv', { type: 'text/csv' });
  const enviar = () => E().querySelector('#sForm [type=submit]').click();

  // ---- elegir.js, sin la página: de dónde salen las opciones y qué dice según el origen de la línea dudosa ----
  const hItem = { id: 'x', tipo: 'codigo_dudoso', estado: 'pendiente', oferente: F.ITEMIZADO, codigo: 'NB-ALC-PVC-075', partida_nombre: 'Cañería PVC 75 mm', texto_original: 'Tubo pvc 75' };
  const hSin = { ...hItem, codigo: null, partida_nombre: null }, hCot = { ...hItem, oferente: 'Aqua Montajes' };
  check(EL.ofrece(hItem, false) && EL.ofrece(hCot, false) && !EL.ofrece(hSin, false) && !EL.ofrece(hItem, true) && !EL.ofrece({ ...hCot, estado: 'confirmada' }, false),
    'elegir: solo con código sugerido, pendiente y con la API');
  check(EL.delCatalogo(hItem) && !EL.delCatalogo(hCot), 'elegir: la línea del itemizado elige del catálogo; la de una cotización, del itemizado');
  const pan = (e, h) => new t.w.DOMParser().parseFromString(`<div>${EL.panel({ hid: 'x', valor: '', filtro: '', ...e }, h)}</div>`, 'text/html').body.textContent.replace(/\s+/g, ' ');
  check(pan({ estado: 'cargando' }, hItem).includes('Elígela entre las partidas del catálogo') && pan({ estado: 'cargando' }, hItem).includes('Buscando las partidas del catálogo…')
    && pan({ estado: 'elige', partidas: [] }, hItem).includes('No tengo otras partidas en el catálogo para ofrecerte.')
    && pan({ estado: 'error', error: 'x.' }, hCot).includes('No pude traer las partidas del itemizado. x.'), 'elegir: los textos nombran el catálogo o el itemizado');
  check(EL.frases({ rno: 'antes' }, hItem, null, false).rno === 'No es ninguna partida del catálogo: la dejo fuera de la comparación.'
    && EL.frases({ rno: 'antes' }, hSin, null, false).rno === 'antes' && EL.frases({ rno: 'antes' }, hCot, null, true).rno === 'antes', 'elegir: «Ninguna» se cuenta según el origen; sin código o en modo ejemplo, lo de siempre');
  if (!MOCK) {
    const cat = await A.partidasCatalogo(), crudo = await apiDirecta('/catalogo');
    check(cat.length === crudo.partidas.length && cat.every((p, i) => p.codigo === crudo.partidas[i].codigo && p.partida === crudo.partidas[i].nombre), `api: partidasCatalogo trae las ${cat.length} del catálogo`);
  } else check(await A.partidasCatalogo() === null, 'mock: partidasCatalogo da null');
  // subir.js: el RUT
  check(SUB.digitoRut('76123456') === '0' && SUB.digitoRut('11111111') === '1' && SUB.digitoRut('12345678') === '5', 'RUT: dígito verificador (módulo 11)');
  const conK = [...Array(40)].map((_, i) => String(10000000 + i)).find(c => SUB.digitoRut(c) === 'K');
  check(SUB.rutFormato(`${conK}-k`) === `${conK.slice(0, 2)}.${conK.slice(2, 5)}.${conK.slice(5)}-K` && SUB.rutFormato('9.876.543-3') === '9.876.543-3' && SUB.rutFormato('9.876.543-2') === null
    && SUB.rutFormato('') === '' && SUB.rutFormato('7.654.321-6') === '7.654.321-6', `RUT: formato chileno, con K y con cuerpo de 7 dígitos (${conK}-K)`);

  /* El campo RUT de la subida: propio, opcional, validado con dígito verificador antes de enviar (en los dos modos). */
  const rutSubida = async () => {
    $('sumar').click();
    await hasta(() => $('sForm'), 2000, 'formulario de subida (RUT)');
    const nSub = nSubidas();
    check($('sRut')?.type === 'text' && E().querySelector('label[for=sRut]')?.textContent === 'RUT del oferente (opcional)'
      && $('sRut').getAttribute('aria-describedby') === 'sRutN' && $('sRutN').textContent.includes('76.123.456-0'), 'RUT: campo de texto propio, opcional, con ayuda y un ejemplo válido');
    check(antes($('sOferente'), $('sRut')) && antes($('sRut'), $('sArchivo')), 'RUT: entre el nombre y el archivo');
    t.sinNativos('subida con RUT');
    escribir('sOferente', OFERENTE); t.elegirArchivo('sArchivo', csv());
    for (const [x, msg] of [['123', 'Escribe el RUT como 76.123.456-0, o déjalo en blanco.'],
      ['76.123.456-7', 'El dígito verificador no calza con el RUT. Revísalo o déjalo en blanco.'],
      ['76-123-456-0', 'Escribe el RUT como 76.123.456-0, o déjalo en blanco.']]) {
      escribir('sRut', x); enviar();
      check($('s-rut-aviso')?.textContent === msg && $('sRut').getAttribute('aria-invalid') === 'true'
        && $('sRut').getAttribute('aria-describedby') === 's-rut-aviso sRutN' && t.w.document.activeElement === $('sRut'), `RUT «${x}»: «${$('s-rut-aviso')?.textContent}», con el foco ahí`);
    }
    check(nSubidas() === nSub, 'un RUT malo no envía nada');
    escribir('sRut', '761234560');
    check(!$('s-rut-aviso') && !$('sRut').hasAttribute('aria-invalid') && $('sRut').getAttribute('aria-describedby') === 'sRutN', 'escribir quita el aviso del RUT');
    salir('sRut');
    check($('sRut').value === '76.123.456-0', `al salir del campo queda con puntos y guion («${$('sRut').value}»)`);
    check($('sOferente').value === OFERENTE && E().querySelector('.soltar').classList.contains('con'), 'el nombre y el archivo siguen elegidos');
  };

  const { hs: hs0, hd } = await enLaDudosa('al llegar', false);
  check(!!boton('Es otra') && !!boton('Sí, es esa'), 'la línea dudosa ofrece «Sí, es esa» y «Es otra»');

  // ---- modo ejemplo: «Es otra» descarta como antes; el RUT se valida igual y la subida avisa ----
  if (MOCK) {
    boton('Es otra').click();
    await hasta(() => E().querySelector('.resp'), 3000, 'mock: «Es otra»');
    check(!E().querySelector('.elige') && !pedidos.some(p => p.includes('presupuesto')), 'modo ejemplo: «Es otra» descarta como antes, sin pedir el itemizado');
    check(E().querySelector('.resp').textContent === F.frasesDe(hd, hs0).rno, `modo ejemplo: Uni responde como antes («${E().querySelector('.resp').textContent}»)`);
    let e1;
    try { await A.decidir(hd.id, 'confirmar', LIC, 'NB-ALC-PVC-110'); } catch (e) { e1 = e; }
    check(e1?.message === 'En modo ejemplo no se puede elegir otra partida: para eso hace falta la versión conectada.', `mock: decidir con codigo avisa («${e1?.message}»)`);
    check(await A.partidasLicitacion(LIC) === null, 'mock: partidasLicitacion da null (no se ofrece)');
    await espera(1700);
    await rutSubida();
    enviar();
    await hasta(() => $('s-envio-aviso'), 3000, 'mock: subir');
    check($('s-envio-aviso').textContent === 'En modo ejemplo no se pueden subir cotizaciones: para eso hace falta la versión conectada.', 'modo ejemplo: con un RUT válido, la subida avisa que necesita la API');
    boton('Volver sin subir').click();
    return;
  }

  // ---- «Es otra»: el itemizado caído, Reintentar, el selector y la búsqueda ----
  const ppto = await apiDirecta(`/licitaciones/${LIC}/presupuesto`);
  const opc = ppto.partidas.filter(p => p.codigo !== hd.codigo);
  const nDec = decisiones.length;
  t.falla(PRESUP, { status: 500, cuerpo: { detail: 'falla simulada' } });
  boton('Es otra').click();
  await hasta(() => E().querySelector('.elige [role=alert]'), 3000, 'falla del itemizado');
  check(E().querySelector('.elige [role=alert]').textContent === 'No pude traer las partidas del itemizado. falla simulada.', `itemizado caído: «${E().querySelector('.elige [role=alert]').textContent}»`);
  check(decisiones.length === nDec && !E().querySelector('.resp') && prog() === pendTxt(hs0.length), '«Es otra» no decide nada: pregunta cuál es');
  check(t.w.document.activeElement === boton('Reintentar') && !!boton('Ninguna: déjala fuera'), 'el error deja reintentar (con el foco) o dejarla fuera');
  boton('Reintentar').click();
  await hasta(() => $('ePartida'), 3000, 'selector de partidas');
  check(E().querySelector('#acciones [data-d=descartar]').getAttribute('aria-expanded') === 'true', '«Es otra» queda marcado como abierto');
  check(E().querySelector('.elige-t').textContent === '¿Cuál es, entonces? Elígela entre las partidas del itemizado y la aprendo para la próxima.', 'Uni pregunta en primera persona');
  aria('ePartida', 'Partida correcta', ['', ...opc.map(p => p.codigo)], '', 'selector de partida');
  check(opcionesDe('ePartida')[0].textContent === 'Elige la partida' && opcionesDe('ePartida').slice(1).every((o, i) => o.textContent === opc[i].partida),
    `las ${opc.length} partidas del itemizado (sin la que sugirió Uni), por su nombre`);
  check(E().querySelector('label[for=eBuscar]')?.textContent === 'Busca por nombre o código' && $('eBuscar').type === 'text' && t.w.document.activeElement === $('eBuscar'),
    `con ${opc.length} partidas hay búsqueda, con el foco`);
  check(antes($('acciones'), E().querySelector('.elige')) && antes(E().querySelector('.elige'), E().querySelector('.refpub')), 'el panel va bajo los botones del hallazgo, en la escena');
  check(!/\.elige[^{]*\{[^}]*sticky/.test(fs.readFileSync(WEB + 'css/app.css', 'utf8')), 'CSS: el panel no es sticky');
  t.sinNativos('elegir la partida');
  boton('Volver').click();
  check(!E().querySelector('.elige') && t.w.document.activeElement === E().querySelector('#acciones [data-d=descartar]')
    && E().querySelector('#acciones [data-d=descartar]').getAttribute('aria-expanded') === 'false', 'Volver cierra y devuelve el foco a «Es otra»');
  boton('Es otra').click();
  await hasta(() => $('ePartida'), 3000, 'selector de partidas otra vez');
  boton('Es esta').click();
  check($('e-aviso')?.textContent === 'Elige la partida correcta, o «Ninguna» si no está en el itemizado.' && $('ePartida').getAttribute('aria-invalid') === 'true'
    && t.w.document.activeElement === $('ePartida') && decisiones.length === nDec, 'sin elegir: aviso en el selector, con el foco, sin enviar nada');
  $('eBuscar').focus();
  escribir('eBuscar', '110');
  const con = x => opc.filter(p => p.partida.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().includes(x) || p.codigo.toLowerCase().includes(x)).map(p => p.codigo);
  check(opcionesDe('ePartida').slice(1).map(o => o.dataset.valor).join() === con('110').join() && !$('e-aviso'), `buscar «110»: ${con('110').length} partidas, y se va el aviso`);
  check(t.w.document.activeElement === $('eBuscar') && $('eBuscar').value === '110', 'buscar no le quita el foco a la búsqueda');
  escribir('eBuscar', 'CANERIA ppr');
  check(opcionesDe('ePartida').slice(1).map(o => o.dataset.valor).join() === con('caneria ppr').join() && con('caneria ppr').length >= 2, `la búsqueda no distingue tildes ni mayúsculas (${con('caneria ppr').length} cañerías PPR)`);
  escribir('eBuscar', 'zzz');
  check(!$('ePartida') && $('eSel').textContent === 'No encuentro ninguna partida con «zzz».', 'sin resultados lo dice');
  escribir('eBuscar', '');
  check(opcionesDe('ePartida').length === opc.length + 1, 'sin texto vuelven todas');
  escribir('eBuscar', 'pvc 110');
  elegirTeclado('ePartida', 'NB-ALC-PVC-110');
  check(valorDe('ePartida') === 'NB-ALC-PVC-110', 'se elige con el teclado');

  // ---- 422 y la partida elegida ----
  t.falla(DECIDE, { status: 422, cuerpo: { detail: 'El código NB-ALC-PVC-110 no está en el catálogo NextBrick.' } });
  boton('Es esta').click();
  await hasta(() => $('e-aviso'), 3000, '422 de la decisión');
  check($('e-aviso').textContent === 'No pude guardarla. El código NB-ALC-PVC-110 no está en el catálogo NextBrick.' && t.w.document.activeElement === boton('Es esta')
    && !E().querySelector('#acciones button:disabled'), `422: «${$('e-aviso').textContent}», y todo vuelve a estar disponible`);
  check(JSON.stringify(decisiones.at(-1)) === JSON.stringify({ decision: 'confirmar', codigo: 'NB-ALC-PVC-110' }), `manda ${JSON.stringify(decisiones.at(-1))}`);
  check(valorDe('ePartida') === 'NB-ALC-PVC-110' && $('eBuscar').value === 'pvc 110', 'tras el error, lo elegido y lo buscado siguen');
  const nH = pedHallazgos(), t0 = Date.now();
  boton('Es esta').click();
  check(boton('Aprendiéndola…')?.disabled && E().querySelector('#acciones button').disabled, 'mientras guarda: «Aprendiéndola…» y los botones deshabilitados');
  await hasta(() => E().querySelector('.resp'), 6000, 'aprendió la partida elegida');
  const hsApi = await apiDirecta(`/licitaciones/${LIC}/hallazgos`), hn = hsApi.find(x => x.id === hd.id);
  check(hn.estado === 'confirmada' && hn.codigo === 'NB-ALC-PVC-110' && hn.sinonimo_aprendido?.codigo === 'NB-ALC-PVC-110', 'la API confirmó la línea con la partida elegida y aprendió el sinónimo');
  check(pedHallazgos() === nH + 1, 'relee los hallazgos (la línea entra a la comparación)');
  const nuevos = hsApi.filter(x => !hs0.some(y => y.id === x.id) && x.estado === 'pendiente');
  check(h1() === `«${hd.texto_original}» no era ${minuscula(hd.partida_nombre)}: es ${minuscula(hn.partida_nombre)}.`, `titular: «${h1()}»`);
  const resp = E().querySelector('.resp').textContent;
  check(resp.startsWith(`Aprendí que «${hd.texto_original}» es ${minuscula(hn.partida_nombre)}. La próxima vez la reconozco sola.`), `Uni cuenta qué aprendió («${resp}»)`);
  check(nuevos.length ? resp.includes(`los Brickies vieron ${nuevos.length === 1 ? 'una cosa nueva' : `${nuevos.length} cosas nuevas`}`) : !/nueva/.test(resp), `y los ${nuevos.length} hallazgos nuevos que aparecieron`);
  const ev = [...E().querySelectorAll('.ev-mapa')].at(-1)?.textContent || '';
  check(ev.includes(hd.texto_original) && ev.includes('NB-ALC-PVC-110') && !E().querySelector('.elige'), 'muestra lo aprendido con el código elegido; el panel se cierra');
  check(prog() === pendTxt(hsApi.filter(x => x.estado === 'pendiente').length), `la barra cuenta lo nuevo («${prog()}»)`);
  if (nuevos.length) {
    await hasta(() => h1() === F.frasesDe(nuevos[0], hsApi).titular, 6000, 'avanza a lo nuevo');
    check(Date.now() - t0 >= 2600 + 1500 - 150, `avanza solo, primero a lo nuevo (${Date.now() - t0} ms)`);
  }
  const aud = await apiDirecta(`/licitaciones/${LIC}/auditoria`);
  check(aud.some(e => e.accion === 'corregir_codigo' && e.objetivo === hd.texto_original && e.despues?.codigo === 'NB-ALC-PVC-110'), 'la auditoría anota el código elegido');
  check(F.registroLineas(aud, { hallazgos: hsApi }).some(l => l.texto.includes(`«${hd.texto_original}» es ${minuscula(hn.partida_nombre)}, y Uni lo aprendió`)), 'Archi lo cuenta con la partida elegida');
  // de vuelta en la línea: sigue contando lo que eligió la persona; su panel lo muestra en lo que aprendió
  muelleBtn('uni').click();
  await hasta(() => h1().startsWith(`«${hd.texto_original}» no era`), 3000, 'de vuelta en la línea');
  E().querySelector('.lado [data-accion=como]').click();
  await hasta(() => $('aprendi')?.textContent.includes('NB-ALC-PVC-110'), 3000, 'lo que aprendí');
  check($('aprendi').textContent.includes(`«${hd.texto_original}» → NB-ALC-PVC-110`), 'el panel de Uni lo tiene en «Lo que aprendí»');

  // ---- «Ninguna»: la deja fuera ----
  await apiDirecta(`/licitaciones/${LIC}/reiniciar`, 'POST');
  const b = await enLaDudosa('«Ninguna»');
  boton('Es otra').click();
  await hasta(() => $('ePartida'), 3000, 'selector para «Ninguna»');
  boton('Ninguna: déjala fuera').click();
  await hasta(() => E().querySelector('.resp'), 3000, '«Ninguna»');
  check(E().querySelector('.resp').textContent === 'No es ninguna partida del itemizado: la dejo fuera de la comparación.' && !E().querySelector('.elige'), `«Ninguna»: «${E().querySelector('.resp').textContent}»`);
  check(JSON.stringify(decisiones.at(-1)) === JSON.stringify({ decision: 'descartar' }), 'descarta sin código');
  check((await apiDirecta(`/licitaciones/${LIC}/hallazgos`)).find(x => x.id === b.hd.id).estado === 'descartada', 'la API la dejó descartada');
  await espera(1700);

  // ---- la subida: RUT, 400 de RUT y 409 real tras adjudicar en otra ventana ----
  await rutSubida();
  t.falla(SUBE, { status: 400, cuerpo: { detail: 'RUT inválido: 76.123.456-0 (formato 76.123.456-7).' } });
  enviar();
  await hasta(() => $('s-rut-aviso'), 3000, '400 de RUT');
  check($('s-rut-aviso').textContent === 'RUT inválido: 76.123.456-0 (formato 76.123.456-7).' && t.w.document.activeElement === $('sRut') && rutEnviado === '76.123.456-0', 'un 400 de RUT queda junto al RUT, con el foco');
  const otro = (await apiDirecta(`/licitaciones/${LIC}`)).cotizaciones[0].oferente;
  await apiDirecta(`/licitaciones/${LIC}/adjudicacion`, 'POST', { oferente: otro });   // otra ventana adjudica
  enviar();
  await hasta(() => $('s-envio-aviso'), 5000, '409');
  check(t.ultima(SUBE)?.status === 409, `la API respondió ${t.ultima(SUBE)?.status}`);
  check($('s-envio-aviso').textContent === 'La licitación ya está adjudicada: no recibo más cotizaciones.', `409: «${$('s-envio-aviso').textContent}»`);
  check(!E().querySelector('#sForm [type=submit]') && t.w.document.activeElement === boton('Volver a donde estaba'), 'tras el 409 no se ofrece reintentar: «Volver a donde estaba», con el foco');
  await hasta(() => prog() === `Adjudicada a ${otro}`, 3000, 'la cabecera se entera');
  check($('sumar').hidden && muelleBtn('cady').dataset.e === 'listo', 'la cabecera deja de ofrecer sumar y Cady deja de esperar');
  const n409 = nSubidas();
  E().querySelector('#sForm').dispatchEvent(new t.w.Event('submit', { bubbles: true, cancelable: true }));
  check(nSubidas() === n409, 'Enter en el formulario no reintenta');
  boton('Volver a donde estaba').click();
  await hasta(() => !$('sForm'), 2000, 'vuelve');

  // ---- la subida real con RUT: lo manda, la API lo guarda y el resultado usa hallazgos_nuevos ----
  await apiDirecta(`/licitaciones/${LIC}/reiniciar`, 'POST');
  await enLaDudosa('subida con RUT');
  $('sumar').click();
  await hasta(() => $('sForm'), 2000, 'formulario (subida con RUT)');
  escribir('sOferente', OFERENTE); escribir('sRut', '76123456-0'); t.elegirArchivo('sArchivo', csv());
  enviar();
  await hasta(() => /^Leí/.test(h1()), 60000, 'subida con RUT');
  const sub = t.ultima(SUBE), r = sub.cuerpo, n = r.hallazgos_nuevos.length;
  check(sub.status === 200 && rutEnviado === '76.123.456-0', `manda el RUT con puntos y guion (${rutEnviado})`);
  check((await apiDirecta(`/licitaciones/${LIC}`)).cotizaciones.find(c => c.oferente === OFERENTE)?.rut === '76.123.456-0', 'la API lo guardó en la cotización');
  check(h1() === `Leí ${F.num(r.partidas_leidas)} partidas de ${r.oferente}. Encontré ${n} ${n === 1 ? 'cosa' : 'cosas'} para ti.` && n > 0, `el resultado cuenta los ${n} hallazgos nuevos reales («${h1()}»)`);
  boton(n === 1 ? 'Verla →' : 'Ver la primera →').click();
  const hsR = await apiDirecta(`/licitaciones/${LIC}/hallazgos`);
  await hasta(() => h1() === F.frasesDe(hsR.find(x => x.id === r.hallazgos_nuevos[0].id), hsR).titular, 4000, 'el primero nuevo');
  check(true, 'lleva al primero de los nuevos');
}
