/* El presupuesto del estudio (Billi). Con el ficticio de la demo: el panel lo dice e invita a pasarlo, y ni el hallazgo de
   precio ni Dell comparan. «Pásame tu presupuesto»: validaciones, 422 real, red y 429 simulados, la carga real (la espera,
   la suma en palabras, filas no usadas, una barra por oferente, el registro), el hallazgo de precio y Dell que ahora
   comparan; reemplazarlo en dos pasos (con «No» al medio y datos de la API escapados); quitarlo en dos pasos, con una
   falla y reintento, y vuelve al ficticio. En modo ejemplo no se ofrece y la API del mock avisa.
   Al terminar no queda presupuesto cargado (reiniciar lo borra; se comprueba). */
export default async function presupuesto(t) {
  const { check, hasta, espera, $, E, h1, boton, muelleBtn, fondo, MOCK, BASE, LIC, apiDirecta, pedidos } = t;
  const PUT = new RegExp(`^PUT /api/estudio/licitaciones/${LIC}/presupuesto$`);
  t.esperables(/No se encontró un presupuesto|presupuesto respondió 429|Too Many Requests|No logro conectarme|falla simulada|Hubo demasiados pedidos seguidos|Algo falló de este lado|El archivo pesa demasiado|No pude hacerlo|No encontré lo que buscaba/);
  await t.arrancar({ url: `${BASE}?licitacion=${LIC}${MOCK ? '&mock=1' : ''}` });
  const { F, A, P, esperado } = t;
  const Pre = await t.modulo('presupuesto');
  const hs = structuredClone(esperado.hallazgos);
  const hp = hs.find(h => h.tipo === 'precio_fuera_de_rango');
  const doc = () => t.w.document;

  const panelDe = async id => {
    muelleBtn(id).click(); await espera(40);
    const b = E().querySelector('[data-accion=como]');
    if (b.getAttribute('aria-expanded') !== 'true') b.click();
    return $('como');
  };
  const enPanel = txt => [...($('como')?.querySelectorAll('button') || [])].find(b => b.textContent.trim() === txt);
  const enviar = () => E().querySelector('#pForm [type=submit]').click();
  const aviso = id => $(id)?.textContent;
  const puts = () => pedidos.filter(p => PUT.test(p)).length;
  const ultimo = () => t.ultima(PUT);
  const aDell = async () => { muelleBtn('dell').click(); await t.enDell(); await espera(60); };

  await t.llegar(hs);
  await hasta(() => !muelleBtn('billi').disabled, 15000, 'la llegada');

  // funciones puras
  check(Pre.millones(182_400_000) === '$182 millones' && Pre.millones(9_500_000) === '$9,5 millones' && Pre.millones(1_000_000) === '$1 millón',
    'millones a la chilena');
  check(Pre.frente(-4) === '4 % bajo tu presupuesto' && Pre.frente(1.5, false) === '1,5 % sobre' && Pre.frente(0.2) === 'justo en tu presupuesto',
    'frente: bajo, sobre y justo');
  check(!Pre.propio({ total: 1, origen: 'demo_ficticio' }) && Pre.propio({ total: 1, origen: 'mixto' }) && !Pre.propio({ total: 0, origen: 'cargado' }),
    'propio: el ficticio no cuenta, el mixto sí');
  check(Pre.panel(null, true) === '', 'sin presupuesto (null): el panel no lo nombra');

  if (MOCK) {
    // ---- modo ejemplo: no se ofrece y la API del mock avisa ----
    check(await A.presupuesto(LIC) === null, 'mock: presupuesto() da null');
    let e1, e2;
    try { await A.cargarPresupuesto(LIC, new File(['x'], 'p.csv')); } catch (e) { e1 = e; }
    try { await A.quitarPresupuesto(LIC); } catch (e) { e2 = e; }
    check(e1?.message === 'En modo ejemplo no se puede cargar el presupuesto: para eso hace falta la versión conectada.'
      && e2?.message === 'En modo ejemplo no se puede quitar el presupuesto: para eso hace falta la versión conectada.', 'mock: cargar y quitar avisan');
    await panelDe('billi');
    check(h1() === F.frasesDe(hp, hs).titular, 'Billi: su hallazgo de precio');
    check(!$('como').textContent.includes('Tu presupuesto') && !enPanel('Pásame tu presupuesto'), 'modo ejemplo: Billi no ofrece el presupuesto');
    check(!E().textContent.includes('Tu presupuesto para esta partida'), 'modo ejemplo: el hallazgo de precio no compara');
    await aDell();
    check(!E().textContent.includes('Frente a tu presupuesto'), 'modo ejemplo: Dell no compara contra un presupuesto');
    check(!pedidos.some(p => /presupuesto/.test(p)), 'modo ejemplo: no pide el presupuesto');
    return;
  }

  // ---- API real ----
  await hasta(() => pedidos.includes(`GET /api/estudio/licitaciones/${LIC}/presupuesto`), 5000, 'pide el presupuesto al llegar');
  await espera(150);
  /* Una respuesta real de PUT …/presupuesto retocada antes de llegar a la página (para ver que todo se escapa). */
  let trucar = null;
  t.regla(async (url, o, clave) => {
    if (!trucar || !PUT.test(clave)) return;
    const fn = trucar; trucar = null;
    await t.turno(clave);
    const r = await t.nativeFetch(url, o), cuerpo = await r.json();
    fn(cuerpo);
    t.respuestas.push({ clave, status: r.status, enviado: null, cuerpo });
    return t.responder(r.status, cuerpo);
  });
  /* La planilla de prueba: 13 partidas del itemizado a factor sobre el ficticio, una que no se reconoce y la 14.ª con precio 0. */
  const planilla = async (factor, nombre) => {
    const p = await apiDirecta(`/licitaciones/${LIC}/presupuesto`);
    const filas = ['Código;Descripción;Unidad;P.U. presupuesto',
      ...p.partidas.slice(0, 13).map(x => `${x.codigo};${x.partida};${x.unidad};${Math.round(x.pu_estimado_clp * factor)}`),
      ';Excavación con dron láser;m3;9000', `${p.partidas[13].codigo};Partida de prueba sin precio;${p.partidas[13].unidad};0`];
    return new File([filas.join('\n') + '\n'], nombre, { type: 'text/csv' });
  };

  try {
    // 1. con el presupuesto ficticio de la demo: Billi lo dice y nadie compara contra él
    const p0 = await apiDirecta(`/licitaciones/${LIC}/presupuesto`);
    check(p0.origen === 'demo_ficticio' && !Pre.propio(p0), 'la demo parte con el presupuesto ficticio (no es «tuyo»)');
    await panelDe('billi');
    await hasta(() => h1() === F.frasesDe(hp, hs).titular, 4000, 'el hallazgo de precio de Billi');
    check($('como').textContent.includes('Tu presupuestoTodavía no me pasas tu presupuesto. La demostración trae uno ficticio y no comparo las ofertas contra él.')
      && !!enPanel('Pásame tu presupuesto'), 'panel de Billi: sin presupuesto propio, invita a pasarlo');
    check(!E().textContent.includes('Tu presupuesto para esta partida'), 'hallazgo de precio: no compara contra el ficticio');
    await aDell();
    check(!E().textContent.includes('Frente a tu presupuesto'), 'Dell: no compara contra el ficticio');

    // 2. «Pásame tu presupuesto»: la escena y las validaciones
    await panelDe('billi');
    enPanel('Pásame tu presupuesto').click();
    check(h1() === 'Pásame tu presupuesto.' && fondo() === P.integrante('billi').fondo && muelleBtn('billi').getAttribute('aria-current') === 'true'
      && doc().activeElement === E().querySelector('h1'), 'escena de Billi: «Pásame tu presupuesto.», su fondo, el muelle y el foco en el título');
    check(!$('pQuitar').textContent && !!E().querySelector('#pForm .soltar label[for=pArchivo]') && $('pArchivo')?.accept === '.xlsx,.csv',
      'sin nada que quitar; la zona de subir.js (xlsx/csv)');
    t.sinNativos('escena del presupuesto');
    check(!!E().querySelector('#pForm > .acc:last-child') && !!boton('Volver sin cargar'), 'las acciones al final del formulario');
    enviar();
    check(aviso('p-archivo-aviso') === 'Elige la planilla de tu presupuesto.' && doc().activeElement === $('pArchivo') && puts() === 0, 'sin archivo: aviso y foco, sin enviar');
    t.elegirArchivo('pArchivo', new File(['x'], 'presupuesto.pdf'));
    check(aviso('p-archivo-aviso') === 'No sé leer «presupuesto.pdf». Sube tu presupuesto en Excel (.xlsx) o CSV.', `formato: «${aviso('p-archivo-aviso')}»`);
    check($('pArchivo').getAttribute('aria-invalid') === 'true', 'el archivo queda marcado inválido');

    // 3. errores: 422 real; red y 429 sin detalle, simulados
    t.elegirArchivo('pArchivo', new File(['hola;chao\n'], 'basura.csv', { type: 'text/csv' }));
    check(!$('p-archivo-aviso') && E().querySelector('.soltar.con b')?.textContent === 'basura.csv', 'elegido: se ve el nombre, sin aviso');
    enviar();
    await hasta(() => $('p-envio-aviso'), 10000, '422');
    check(ultimo()?.status === 422 && /^No se encontró un presupuesto en basura\.csv/.test(aviso('p-envio-aviso'))
      && doc().activeElement === E().querySelector('#pForm [type=submit]'), `422 real: «${aviso('p-envio-aviso')}», foco en Leer`);
    t.falla(PUT, { red: true }, { status: 429, texto: 'Too Many Requests' });
    enviar(); await hasta(() => aviso('p-envio-aviso')?.startsWith('No logro conectarme'), 4000, 'red');
    check(aviso('p-envio-aviso') === 'No logro conectarme: revisa tu conexión a internet y vuelve a intentarlo.', 'sin red: lo dice');
    enviar(); await hasta(() => /Espera un minuto/.test(aviso('p-envio-aviso') || ''), 4000, '429');
    check(aviso('p-envio-aviso') === 'Se cargaron demasiados presupuestos seguidos. Espera un minuto y vuelve a intentarlo.', '429 sin detalle: texto propio del presupuesto');

    // 4. la carga real
    t.elegirArchivo('pArchivo', await planilla(1.07, 'ppto.csv'));
    t.falla(PUT, { demora: 400 });
    enviar();
    check(h1() === 'Estoy leyendo tu presupuesto…' && E().querySelector('.dice').getAttribute('aria-busy') === 'true' && $('rep').disabled && muelleBtn('dell').disabled,
      'leyendo: Billi trabaja y nada se repite ni se navega');
    await hasta(() => h1().startsWith('Tu presupuesto suma'), 15000, 'resultado');
    const r1 = ultimo().cuerpo;
    check(ultimo().status === 200 && r1.partidas_cargadas === 13 && r1.ignoradas.length === 2 && r1.origen === 'mixto',
      `la API lo cargó: ${r1.partidas_cargadas} partidas, ${r1.ignoradas.length} ignoradas, ${r1.origen}`);
    check(h1() === Pre.sumaTxt(r1) && new RegExp(`^Tu presupuesto suma \\$[\\d,]+ millones en ${r1.partidas_con_presupuesto} partidas\\.$`).test(h1()), `en palabras: «${h1()}»`);
    const ps = [...E().querySelectorAll('.dice > p')].map(p => p.textContent);
    check(ps[0] === 'Leí «ppto.csv» y usé 13 partidas; 2 filas no las usé.', `qué leyó: «${ps[0]}»`);
    const nDemo = r1.partidas.filter(x => x.origen === 'demo_ficticio').length;
    check(nDemo === 2 && ps.includes('2 de esas partidas no venían en lo que me pasaste: para ellas uso el presupuesto de demostración, que es ficticio.'),
      'dice que 2 partidas siguen con la demo');
    const lis = [...E().querySelectorAll('.dice > .chq li')].map(l => l.textContent);
    check(lis.length === 2 && lis[0] === `Fila ${r1.ignoradas[0].fila}: «Excavación con dron láser». No reconocí la partida con seguridad.`
      && lis[1] === `Fila ${r1.ignoradas[1].fila}: «Partida de prueba sin precio». El precio no es mayor que cero.`, `filas no usadas una por una: «${lis.join(' | ')}»`);
    const os = r1.oferentes.filter(o => o.vs_presupuesto), barras = [...E().querySelectorAll('.ev-barras .ev-f')];
    check(os.length > 0 && barras.length === os.length && barras.every((b, i) => b.querySelector('.ev-n').textContent === os[i].oferente_corto
      && b.classList.contains('out') === os[i].vs_presupuesto.diferencia_pct > 0.5), `una barra por oferente (${barras.length}), marcadas las que se pasan`);
    check(!E().querySelector('table'), 'sin tablas');
    check(E().querySelector('.dice h2')?.textContent === 'Cómo queda cada oferta' && ps.some(x => /ofertas? quedan? (bajo|sobre) tu presupuesto|queda .*tu presupuesto/.test(x)),
      'cómo queda cada oferta, en una frase');
    check(muelleBtn('billi').dataset.e === 'listo' && !$('rep').disabled && !muelleBtn('dell').disabled, 'Billi queda lista y todo vuelve a estar disponible');
    check((await apiDirecta(`/licitaciones/${LIC}/auditoria`)).some(e => e.accion === 'cargar_presupuesto'), 'queda en el registro (cargar_presupuesto)');

    // 5. el hallazgo de precio y Dell ahora comparan
    boton('Seguir →').click();
    await hasta(() => h1() === F.frasesDe(hp, hs).titular, 4000, 'vuelve al hallazgo de Billi');
    const xp = r1.partidas.find(x => x.codigo === hp.codigo), dx = xp.oferentes.find(o => o.oferente === hp.oferente).desviacion_pct;
    const linea = [...E().querySelectorAll('.dice > .fu')].map(x => x.textContent).find(x => x.startsWith('Tu presupuesto para esta partida'));
    check(linea === `Tu presupuesto para esta partida es ${F.clp(xp.pu_estimado_clp)} ${F.porUnidad(xp.unidad)}: ${hp.oferente_corto} queda ${Pre.frente(dx, false)}.`,
      `hallazgo de precio: «${linea}»`);
    await panelDe('billi');
    check($('como').textContent.includes(Pre.sumaTxt(r1)) && !!enPanel('Ver tu presupuesto'), 'panel de Billi: «Tu presupuesto suma…» y «Ver tu presupuesto»');
    muelleBtn('dell').click();
    await hasta(() => E().textContent.includes('Frente a tu presupuesto'), 6000, 'Dell con presupuesto');
    const rk = await apiDirecta(`/licitaciones/${LIC}/ranking?preset=${esperado.lic.criterio_mandante || 'equilibrado'}`);
    const pd = [...E().querySelectorAll('.dice > p')].find(p => p.textContent.startsWith('Frente a tu presupuesto'));
    check(pd?.outerHTML === Pre.dell(rk, r1) && rk.oferentes.every(o => pd.textContent.includes(o.oferente_corto)), `Dell: «${pd?.textContent.slice(0, 120)}…»`);

    // 6. reemplazarlo: dos pasos (con un «No» al medio); con datos tramposos de la API, todo escapado
    await panelDe('billi');
    enPanel('Ver tu presupuesto').click();
    check(h1() === Pre.sumaTxt(r1) && E().textContent.includes('Si me pasas otro, reemplazo este.') && !!boton('Quitar mi presupuesto'),
      'ver tu presupuesto: en palabras, reemplazar o quitar');
    t.elegirArchivo('pArchivo', await planilla(0.95, 'ppto2.csv'));
    const n0 = puts();
    enviar();
    check(E().querySelector('#pForm .confirma p')?.textContent === 'Ya tengo el presupuesto que me pasaste (13 partidas). Si leo «ppto2.csv», lo reemplazo. ¿Sigo?'
      && doc().activeElement === boton('No, dejarlo como está') && puts() === n0, 'reemplazar: primero pregunta, sin enviar');
    boton('No, dejarlo como está').click();
    check(!E().querySelector('#pForm .confirma') && doc().activeElement === E().querySelector('#pForm [type=submit]') && puts() === n0, '«No»: vuelve, sin enviar');
    enviar();
    trucar = c => { c.ignoradas[0].texto = '<img src=x id="inyPpto" onerror="globalThis.PWN=7">'; c.oferentes[0].oferente_corto = '<b id="inyPpto2">x</b>'; };
    boton('Sí, reemplazarlo').click();
    await hasta(() => E().textContent.includes('Reemplacé el que me habías pasado.'), 15000, 'reemplazado');
    check(!$('inyPpto') && !$('inyPpto2') && !globalThis.PWN && E().textContent.includes('<b id="inyPpto2">x</b>'), 'datos de la API escapados');
    check(puts() === n0 + 1 && ultimo().cuerpo.partidas_cargadas === 13, 'el segundo paso lo reemplaza');
    const r2 = await apiDirecta(`/licitaciones/${LIC}/presupuesto`);
    check(r2.origen === 'mixto' && r2.total < r1.total, `la API tiene el nuevo (${Pre.millones(r2.total)} < ${Pre.millones(r1.total)})`);

    // 7. quitarlo: dos pasos, con una falla y reintento
    boton('Seguir →').click();
    await panelDe('billi');
    enPanel('Ver tu presupuesto').click();
    boton('Quitar mi presupuesto').click();
    check(E().querySelector('#pQuitar .confirma p')?.textContent.startsWith('Quito el presupuesto que me pasaste (13 partidas)') && doc().activeElement === boton('No, dejarlo'),
      'quitar: primero pregunta, foco en «No, dejarlo»');
    boton('No, dejarlo').click();
    check(doc().activeElement === boton('Quitar mi presupuesto') && puts() === n0 + 1, '«No, dejarlo»: vuelve, sin enviar');
    boton('Quitar mi presupuesto').click();
    t.falla(PUT, { status: 500, cuerpo: { detail: 'falla simulada' } });
    boton('Sí, quitarlo').click();
    await hasta(() => E().querySelector('#pQuitar .aviso'), 4000, 'falla al quitar');
    check(E().querySelector('#pQuitar .aviso').textContent === 'No pude quitarlo. falla simulada.' && doc().activeElement === boton('Sí, quitarlo'), 'quitar con falla: lo dice y deja reintentar');
    boton('Sí, quitarlo').click();
    await hasta(() => h1() === 'Quité tu presupuesto.', 8000, 'quitado');
    check(JSON.stringify(ultimo().enviado) === '[]' && E().querySelector('.dice > p').textContent === 'Vuelvo al presupuesto de demostración, que es ficticio: no comparo las ofertas contra él.',
      'quitado: manda [] y vuelve a la demo');
    check(!!boton('Pasarme otro'), 'quitado: ofrece pasar otro');
    check((await apiDirecta(`/licitaciones/${LIC}/presupuesto`)).origen === 'demo_ficticio', 'la API volvió al ficticio');
    boton('Seguir →').click();
    await aDell();
    check(!E().textContent.includes('Frente a tu presupuesto'), 'Dell: sin presupuesto propio, no compara');
  } finally {
    // lo cargado no sobrevive a reiniciar: se comprueba (y si sobreviviera, se quita)
    if (!t.MOCK) {
      await t.reiniciarBackend();
      const p = await apiDirecta(`/licitaciones/${LIC}/presupuesto`);
      if (!check(p.origen === 'demo_ficticio' && !p.partidas.some(x => x.origen === 'cargado'), 'reiniciar deja la demo sin presupuesto cargado'))
        await apiDirecta(`/licitaciones/${LIC}/presupuesto`, 'PUT', []);
      const creadas = (await apiDirecta('/licitaciones')).filter(l => l.demo === false);
      check(creadas.length === 0, `sin licitaciones creadas (${creadas.map(l => l.id).join(', ')})`);
    }
  }
}
