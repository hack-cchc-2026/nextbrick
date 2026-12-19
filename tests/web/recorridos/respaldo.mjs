/* La copia de la licitación (Archi). En el panel: qué guarda, la descarga (el respaldo de la API) y «Recuperar una copia».
   Recuperarla tras perderla (una decisión, la copia, reiniciar): validaciones del archivo (formato, JSON roto, JSON ajeno,
   sin enviar nada); la copia de otra licitación lo advierte; la de una creada que ya no está va con ?reemplazar=1 (409
   simulado); 400 real si una copia de creada no trae su definición; red caída y vuelta al primer paso; la recuperación real
   sobre la demo en dos pasos, el resultado en palabras, la decisión que vuelve y «Ver cómo quedó →». En modo ejemplo no se
   ofrece y la API del mock avisa. Al terminar no quedan licitaciones creadas por la restauración (se comprueba). */
export default async function respaldo(t) {
  const { check, hasta, espera, $, E, h1, prog, boton, muelleBtn, fondo, pendTxt, MOCK, BASE, LIC, apiDirecta, pedidos } = t;
  const POST = /^POST \/api\/estudio\/licitaciones\/respaldo$/;
  t.esperables(/respaldo respondió|no se pisa|debe traer su «definicion»|No logro conectarme|Hubo demasiados pedidos seguidos|Algo falló de este lado|El archivo pesa demasiado|No pude hacerlo|No encontré lo que buscaba/);
  const URL_LIC = `${BASE}?licitacion=${LIC}${MOCK ? '&mock=1' : ''}`;
  await t.arrancar({ url: URL_LIC });
  const { A, P, esperado } = t;
  const Rsp = await t.modulo('respaldo');
  const hs = structuredClone(esperado.hallazgos);
  const doc = () => t.w.document;

  const panelDe = async id => {
    muelleBtn(id).click(); await espera(40);
    const b = E().querySelector('[data-accion=como]');
    if (b.getAttribute('aria-expanded') !== 'true') b.click();
    return $('como');
  };
  const enPanel = txt => [...($('como')?.querySelectorAll('button') || [])].find(b => b.textContent.trim() === txt);
  const enviar = () => E().querySelector('#rpForm [type=submit]').click();
  const aviso = id => $(id)?.textContent;
  const posts = () => pedidos.filter(p => POST.test(p)).length;
  const elegido = () => E().querySelector('.soltar.con b')?.textContent;
  /* elegirCopia lee el archivo (asíncrono) y vuelve a pintar el formulario: se espera el input nuevo. */
  const elegir = async f => { const viejo = $('rpArchivo'); t.elegirArchivo('rpArchivo', f); await hasta(() => $('rpArchivo') !== viejo, 2000, `leer ${f.name}`); };
  const json = (x, nombre) => new File([JSON.stringify(x)], nombre, { type: 'application/json' });

  await t.llegar(hs);

  // funciones puras
  check(Rsp.nombreArchivo('x', new Date(2026, 0, 5)) === 'nextbrick-x-2026-01-05.json', 'el nombre del archivo lleva la fecha');
  check(Rsp.leer('no').error === 'No pude leer este archivo: no es una copia de NextBrick.'
    && /^Este archivo no es una copia de NextBrick/.test(Rsp.leer('{"formato":"nextbrick-respaldo","licitacion":{"id":"a"}}').error)
    && Rsp.leer('{"formato":"nextbrick-respaldo","licitacion":{"id":"a","demo":true},"secciones":{}}').info?.nombre === 'a', 'leer: JSON roto, sin secciones y una copia mínima');
  check(Rsp.alGuardarla(null) === 'cuando guardaste la copia' && Rsp.alGuardarla('no es fecha') === 'cuando guardaste la copia', 'sin fecha: «cuando guardaste la copia»');
  check(Rsp.panel(null, LIC, true) === '', 'sin URL de copia (modo ejemplo): el panel no la nombra');

  if (MOCK) {
    // ---- modo ejemplo: no se ofrece y la API del mock avisa ----
    check(A.respaldo(LIC) === null, 'mock: respaldo() da null');
    let e;
    try { await A.restaurarRespaldo({}, true); } catch (x) { e = x; }
    check(e?.message === 'En modo ejemplo no se pueden recuperar copias: para eso hace falta la versión conectada.', 'mock: recuperar avisa');
    await panelDe('archi');
    check(!$('como').textContent.includes('Una copia de esta licitación') && !$('como').querySelector('a[download]') && !enPanel('Recuperar una copia'),
      'modo ejemplo: Archi no ofrece copias');
    check(!!enPanel('Ver quién decidió qué'), 'modo ejemplo: el resto del panel de Archi sigue');
    check(!pedidos.some(p => /respaldo/.test(p)), 'modo ejemplo: no pide respaldos');
    return;
  }

  // ---- API real ----
  try {
    // 1. el panel de Archi: qué guarda y la descarga
    await panelDe('archi');
    const a = $('como').querySelector('a[download]');
    check(a?.textContent === 'Guardar una copia de esta licitación' && new URL(a.href).pathname === `/api/estudio/licitaciones/${LIC}/respaldo`
      && a.getAttribute('download') === Rsp.nombreArchivo(LIC), `panel de Archi: descarga «${a?.getAttribute('download')}»`);
    check($('como').textContent.includes('Guardo en un archivo todo lo de aquí: las cotizaciones que se subieron') && $('como').textContent.includes('El histórico de la empresa no va')
      && !!enPanel('Recuperar una copia'), 'panel de Archi: dice qué incluye la copia y ofrece recuperarla');
    const copia0 = await (await t.nativeFetch(new URL(a.href, BASE))).json();
    check(copia0.formato === 'nextbrick-respaldo' && copia0.licitacion.id === LIC && copia0.licitacion.demo === true, 'la descarga es el respaldo de la API');

    // 2. una decisión, la copia, se pierde (reiniciar) y se vuelve a abrir
    const h0 = hs[0];
    await apiDirecta(`/hallazgos/${encodeURIComponent(h0.id)}/decision`, 'POST', { decision: 'confirmar' });
    const copia = await apiDirecta(`/licitaciones/${LIC}/respaldo`);
    await apiDirecta(`/licitaciones/${LIC}/reiniciar`, 'POST');
    check((await apiDirecta(`/licitaciones/${LIC}/hallazgos`)).find(h => h.id === h0.id).estado === 'pendiente', 'reiniciar: la decisión se perdió');
    await t.abrirPagina(URL_LIC);
    await t.llegar(hs);
    const N = hs.filter(h => h.estado === 'pendiente').length;
    await hasta(() => prog() === pendTxt(N), 6000, 'la llegada sin la decisión');

    // 3. la escena y las validaciones del archivo
    await panelDe('archi');
    enPanel('Recuperar una copia').click();
    check(h1() === 'Pásame la copia y dejo la licitación como estaba.' && fondo() === P.integrante('archi').fondo && muelleBtn('archi').getAttribute('aria-current') === 'true'
      && doc().activeElement === E().querySelector('h1'), 'escena de Archi: recuperar una copia, su fondo, el muelle y el foco');
    check($('rpArchivo')?.accept === '.json' && !!E().querySelector('#rpForm .soltar label[for=rpArchivo]') && !!boton('Volver sin recuperar'), 'la zona de subir.js (.json) y «Volver sin recuperar»');
    t.sinNativos('escena de la copia');
    const e0 = posts();
    enviar();
    check(aviso('rp-archivo-aviso') === 'Elige el archivo de la copia.' && doc().activeElement === $('rpArchivo'), 'sin archivo: aviso y foco');
    await elegir(new File(['{}'], 'copia.xlsx'));
    check(/^No sé leer «copia\.xlsx»/.test(aviso('rp-archivo-aviso')), `formato: «${aviso('rp-archivo-aviso')}»`);
    await elegir(new File(['no es json'], 'roto.json'));
    check(aviso('rp-archivo-aviso') === 'No pude leer este archivo: no es una copia de NextBrick.', 'JSON roto: lo dice');
    await elegir(new File(['{"a":1}'], 'otro.json'));
    check(aviso('rp-archivo-aviso') === 'Este archivo no es una copia de NextBrick. Es el que se descarga con «Guardar una copia de esta licitación».', 'JSON ajeno: lo dice');
    check(!elegido() && posts() === e0, 'archivos que no son copias: se dicen sin enviar nada');

    // 4. la copia de otra licitación: lo advierte (y se deja como está)
    const otra = await apiDirecta('/licitaciones/alto-maule-electricas/respaldo');
    await elegir(json(otra, 'otra.json'));
    enviar();
    check(E().querySelector('.confirma p')?.textContent.startsWith(`Es la copia de «${otra.licitacion.nombre}», no de la que tienes abierta. Al terminar te llevo a ella.`)
      && doc().activeElement === boton('No, dejarla como está'), 'copia de otra licitación: lo advierte, foco en «No»');
    boton('No, dejarla como está').click();
    check(!E().querySelector('.confirma') && doc().activeElement === E().querySelector('#rpForm [type=submit]') && posts() === e0, '«No»: vuelve al primer paso, sin enviar');

    // 5. una copia de una creada que ya no está: ?reemplazar=1 (409 simulado: no se crea nada)
    const creadaFalsa = { ...copia, licitacion: { id: 'ya-no-esta', nombre: 'Obra borrada', demo: false, definicion: {} } };
    await elegir(json(creadaFalsa, 'creada.json'));
    enviar();
    check(E().querySelector('.confirma p')?.textContent.includes('«Obra borrada» ya no está: la vuelvo a crear como estaba'), 'creada que ya no está: la vuelve a crear');
    t.falla(POST, { status: 409, cuerpo: { detail: 'ya-no-esta es una demo en esta instancia: no se pisa' } });
    boton('Sí, recuperarla').click();
    await hasta(() => $('rp-envio-aviso'), 4000, '409');
    check(t.pedidosConQuery.at(-1) === 'POST /api/estudio/licitaciones/respaldo?reemplazar=1'
      && aviso('rp-envio-aviso') === 'ya-no-esta es una demo en esta instancia: no se pisa.', `creada: ?reemplazar=1 y el 409 en palabras («${aviso('rp-envio-aviso')}»)`);
    check(!!boton('Recuperar la copia') && doc().activeElement === E().querySelector('#rpForm [type=submit]'), 'tras el error: vuelve al primer paso, foco en Recuperar');

    // 6. una copia de esta demo marcada como creada y sin definición: 400 real, en palabras
    await elegir(json({ ...copia, licitacion: { ...copia.licitacion, demo: false } }, 'sin-definicion.json'));
    enviar();
    check(E().querySelector('.confirma p')?.textContent.startsWith(`Al recuperarla, «${copia.licitacion.nombre}» vuelve a como estaba`), 'copia de creada que existe: dice que vuelve atrás');
    boton('Sí, recuperarla').click();
    await hasta(() => $('rp-envio-aviso'), 10000, '400 real');
    const r400 = t.ultima(POST);
    check(r400?.status === 400 && aviso('rp-envio-aviso') === `${r400.cuerpo.detail}`.replace(/\.?$/, '.'), `400 real: «${aviso('rp-envio-aviso')}»`);

    // 7. la copia de esta demo: confirma, red caída, y luego de verdad
    await elegir(json(copia, 'copia.json'));
    check(!$('rp-envio-aviso') && elegido() === 'copia.json', 'elegir otra copia borra el aviso anterior');
    enviar();
    const pregunta = E().querySelector('.confirma p')?.textContent;
    check(pregunta === `Al recuperarla, «${copia.licitacion.nombre}» vuelve a como estaba ${Rsp.alGuardarla(copia.generado_en)}: lo que se hizo después en ella se pierde. ¿Sigo?`
      && /hoy a las \d\d:\d\d/.test(pregunta) && doc().activeElement === boton('No, dejarla como está'), `confirma: «${pregunta}»`);
    t.falla(POST, { red: true });
    boton('Sí, recuperarla').click();
    await hasta(() => $('rp-envio-aviso'), 4000, 'red');
    check(aviso('rp-envio-aviso') === 'No logro conectarme: revisa tu conexión a internet y vuelve a intentarlo.' && !!boton('Recuperar la copia'), 'sin red: lo dice y vuelve al primer paso');
    enviar();
    t.falla(POST, { demora: 300 });
    boton('Sí, recuperarla').click();
    check(h1() === `Estoy dejando «${copia.licitacion.nombre}» como estaba…` && E().querySelector('.dice').getAttribute('aria-busy') === 'true' && $('rep').disabled,
      'recuperando: Archi trabaja y nada se repite');
    await hasta(() => h1().startsWith('Listo:'), 15000, 'recuperada');
    const rr = t.ultima(POST);
    check(rr.status === 201 && t.pedidosConQuery.at(-1) === 'POST /api/estudio/licitaciones/respaldo?sobre_demo=1' && rr.cuerpo.id === LIC && rr.cuerpo.secciones.decisiones === 1,
      `la API la recuperó sobre la demo (${JSON.stringify(rr.cuerpo.secciones)})`);
    check(h1() === `Listo: «${copia.licitacion.nombre}» quedó como estaba ${Rsp.alGuardarla(copia.generado_en)}.` && /^Recuperé 1 decisión/.test(E().querySelector('.dice > p').textContent),
      `resultado: «${E().querySelector('.dice > p').textContent}»`);
    check(muelleBtn('archi').dataset.e === 'listo' && !$('rep').disabled, 'Archi queda lista y todo vuelve a estar disponible');
    check((await apiDirecta(`/licitaciones/${LIC}/hallazgos`)).find(h => h.id === h0.id).estado === 'confirmada', 'la decisión volvió');
    const nNav = t.navegaciones.length;
    boton('Ver cómo quedó →').click();
    const u = t.navegaciones.at(-1);
    check(t.navegaciones.length === nNav + 1 && new URL(u).searchParams.get('licitacion') === LIC, 'Ver cómo quedó: abre la licitación de cero');
    await t.abrirPagina(u);
    await hasta(() => prog() === pendTxt(N - 1), 15000, 'la licitación recuperada');
    check(true, `al abrirla, la decisión recuperada cuenta: «${prog()}»`);
  } finally {
    // la restauración sobre la demo se deshace al reiniciar; no tiene que quedar ninguna licitación creada
    await t.reiniciarBackend();
    const ls = await apiDirecta('/licitaciones');
    check(ls.every(l => l.demo !== false), `sin licitaciones creadas por la restauración (${ls.map(l => l.id).join(', ')})`);
    check((await apiDirecta(`/licitaciones/${LIC}/hallazgos`)).every(h => h.estado === 'pendiente'), 'reiniciar deshace lo recuperado');
  }
}
