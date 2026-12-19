/* Las partidas que conoce Uni (catalogo.js) y el enlace de Cady a la página de cruce. Desde el panel de Uni: el catálogo
   con GET /catalogo caído y Reintentar, agrupado por familia, una fila en palabras por partida, la búsqueda propia (sin
   tildes, por nombre o código); agregar (validación campo a campo, 429, red, 422 de unidad, un solo envío), corregir la
   agregada (sin cambios, 409 por unidad en uso) y una base (solo el nombre), quitar en dos pasos (409 por uso) y Volver.
   Cady tras adjudicar: «Te abro la página donde los cruzo todos» con lote, régimen, licitación y preset, y que responde.
   En modo ejemplo no se ofrece nada de esto. Las partidas y nombres que cambia se dejan como estaban (try/finally). */
import fs from 'node:fs';
import { ayudantesCady } from '../lib/cady.mjs';

const AUTOR = 'Prueba catalogo web';   // ASCII: X-Autor va codificado si lleva tildes
const NOMBRE_P = 'Cerámica de piso prueba web 30x30', NOMBRE_P2 = 'Cerámica de muro prueba web';

export default async function catalogo(t) {
  const { check, hasta, $, E, h1, boton, muelleBtn, fondo, MOCK, BASE, LIC, WEB, apiDirecta, nativeFetch,
    opcion, valorDe, elegirClic, elegirTeclado, aria, escribir } = t;
  const KC = ayudantesCady(t);
  /* pedidos al catálogo: método, ruta, cuerpo y X-Autor (también los simulados) */
  const catPedidos = [];
  t.regla((url, o) => {
    if (!url.pathname.startsWith('/api/estudio/catalogo')) return;
    catPedidos.push({ metodo: (o.method || 'GET').toUpperCase(), ruta: url.pathname, cuerpo: o.body ? JSON.parse(o.body) : null, autor: o.headers?.['X-Autor'] ?? null });
  });
  const catDe = (metodo, re) => catPedidos.filter(p => p.metodo === metodo && re.test(p.ruta));
  const RUTA = { get: /^GET \/api\/estudio\/catalogo$/, post: /^POST \/api\/estudio\/catalogo$/,
    patch: /^PATCH \/api\/estudio\/catalogo\//, del: /^DELETE \/api\/estudio\/catalogo\// };
  t.esperables(/Demasiados cambios al catálogo|falla simulada del catálogo|ya se usa: no se puede|se usa en el estudio|Unidad no válida|No logro conectarme|En modo ejemplo solo está El Quisco/);

  await t.arrancar({ autor: AUTOR });
  const { F, A, C, P } = t;
  const K = await t.modulo('catalogo');
  const enviarForm = sel => E().querySelector(`${sel} [type=submit]`).click();
  const filaDe = codigo => [...E().querySelectorAll('#ptLista li')].find(li => li.dataset.codigo === codigo);
  const botonEn = (el, txt) => [...(el?.querySelectorAll('button') || [])].find(b => b.textContent.trim() === txt);
  const enfocado = () => t.w.document.activeElement;
  const vista0 = () => t.w.document.querySelector('#escena .dice .cod')?.textContent;
  const abrirPanelUni = async () => {
    muelleBtn('uni').click();
    await hasta(() => t.w.document.body.style.getPropertyValue('--c') && E().querySelector('[data-accion=como]'), 5000, 'escena de Uni');
    if ($('como').hidden) E().querySelector('[data-accion=como]').click();
    return $('como');
  };
  await hasta(() => muelleBtn('uni') && !muelleBtn('uni').disabled, 20000, 'la llegada');

  if (MOCK) return enMock();

  const antes = await apiDirecta('/catalogo');
  const exc = antes.partidas.find(p => p.origen === 'base' && p.n_sinonimos > 1);
  try {
    await flujoCatalogo();
    await cadyCruce();
  } finally {
    // lo que cambió en el catálogo vuelve a como estaba: las agregadas por la prueba se quitan, la base recupera su nombre
    const ahora = await apiDirecta('/catalogo');
    for (const p of ahora.partidas.filter(p => p.origen === 'agregada' && !antes.partidas.some(a => a.codigo === p.codigo)))
      await apiDirecta(`/catalogo/${encodeURIComponent(p.codigo)}`, 'DELETE').catch(e => console.log('  (no pude quitar', p.codigo, e.message + ')'));
    for (const a of antes.partidas) {
      const p = ahora.partidas.find(x => x.codigo === a.codigo);
      if (p && p.nombre !== a.nombre) await apiDirecta(`/catalogo/${encodeURIComponent(a.codigo)}`, 'PATCH', { nombre: a.nombre }).catch(e => console.log('  (no pude renombrar', a.codigo, e.message + ')'));
    }
    const fin = await apiDirecta('/catalogo');
    check(fin.total === antes.total && antes.partidas.every(a => fin.partidas.find(p => p.codigo === a.codigo)?.nombre === a.nombre),
      'el catálogo queda como al empezar');
  }

  async function flujoCatalogo() {
    // el panel de Uni: las dos entradas
    const panel = await abrirPanelUni();
    const desde = vista0();
    check(panel.textContent.includes('Las partidas que conozco') && !!botonEn(panel, 'Ver las partidas que conozco') && !!botonEn(panel, 'Enseñarle uno'),
      'panel de Uni: «Ver las partidas que conozco» y «Enseñarle uno»');
    check(!!panel.querySelector('#aprendi'), 'panel de Uni: «Lo que aprendí» sigue en su lugar');

    // el catálogo: carga (con un 500 simulado y Reintentar)
    t.falla(RUTA.get, { status: 500, cuerpo: { detail: 'falla simulada del catálogo' } });
    botonEn(panel, 'Ver las partidas que conozco').click();
    await hasta(() => h1() === 'No pude abrir mi catálogo.', 5000, 'catálogo caído');
    check(E().textContent.includes('falla simulada del catálogo') && !!boton('Reintentar'), 'catálogo caído: el error de la API y Reintentar');
    check(muelleBtn('uni').getAttribute('aria-current') === 'true' && fondo() === P.integrante('uni').fondo, 'catálogo: es una escena de Uni (fondo y muelle)');
    boton('Reintentar').click();
    const T0 = K.titulo({ estado: 'listo', partidas: antes.partidas });
    await hasta(() => h1() === T0, 5000, 'catálogo');
    check(T0 === `Conozco ${F.num(antes.total)} partidas de ${F.num(antes.especialidades.length)} familias.`, `catálogo: «${h1()}»`);
    check(enfocado() === E().querySelector('h1'), 'catálogo: el foco en el título al llegar');
    const familias = [...E().querySelectorAll('#ptLista h2')].map(x => x.textContent);
    const esperadas = [...new Set(antes.partidas.map(p => p.especialidad))].map(K.familia).sort((a, b) => a.localeCompare(b, 'es'));
    check(JSON.stringify(familias) === JSON.stringify(esperadas), `agrupado por familia: ${familias.join(', ')}`);
    check(familias.includes('Eléctricas'), 'las familias con su tilde («Eléctricas»)');
    const lis = [...E().querySelectorAll('#ptLista li')];
    check(lis.length === antes.total && antes.partidas.every(p => filaDe(p.codigo)?.querySelector('b').textContent === p.nombre), `una fila legible por partida (${lis.length}), con su nombre`);
    check(filaDe(exc.codigo).querySelector('small').textContent.includes(`se mide en ${exc.unidad === 'm3' ? 'm³' : exc.unidad}`)
      && filaDe(exc.codigo).textContent.includes(`la reconozco escrita de ${exc.n_sinonimos} formas`), `fila en palabras: «${filaDe(exc.codigo).querySelector('small').textContent}»`);
    check(!E().querySelector('table') && !E().querySelector('select') && !E().querySelector('dialog') && !E().querySelector('input[type=search]'), 'sin tablas, <select>, <dialog> ni buscador nativo');
    check(antes.partidas.filter(p => p.origen === 'base').every(p => !botonEn(filaDe(p.codigo), 'Quitar') && !!botonEn(filaDe(p.codigo), 'Corregir')),
      'las base se corrigen pero no se quitan');
    check(E().textContent.includes('Las licitaciones de demostración se leen con mi catálogo base'), 'avisa que las demo no cambian');
    check(antes.persistencia !== 'memoria' || E().textContent.includes('si me apagan, vuelvo a mi catálogo base'), 'avisa que los cambios duran lo que la API (persistencia memoria)');
    const acc = [...E().querySelectorAll('.dice > .acc')].at(-1);
    check(!!botonEn(acc, 'Volver →') && acc === E().querySelector('.dice').lastElementChild, 'las acciones al final de la escena');
    const css = fs.readFileSync(WEB + 'css/app.css', 'utf8');
    check(css.includes('/* las partidas que conoce Uni') && !/sticky/.test(css.split('/* las partidas que conoce Uni')[1].split('/* Dell')[0]), 'el CSS del catálogo no usa sticky');

    // búsqueda propia: filtra al escribir, sin tildes, por nombre o código; la búsqueda no se repinta
    const buscar = $('ptBuscar');
    check(buscar?.type === 'text' && E().querySelector('label[for=ptBuscar]')?.textContent === 'Buscar una partida', 'búsqueda con campo propio y etiqueta');
    buscar.focus(); escribir('ptBuscar', 'caneria');
    const conCan = antes.partidas.filter(p => /cañer|caner/i.test(p.nombre));
    check(conCan.length > 0 && E().querySelectorAll('#ptLista li').length === conCan.length && enfocado() === $('ptBuscar'),
      `«caneria» encuentra las ${conCan.length} cañerías (sin tildes) y el foco sigue en la búsqueda`);
    escribir('ptBuscar', exc.codigo.toLowerCase());
    check(E().querySelectorAll('#ptLista li').length === 1 && !!filaDe(exc.codigo), 'busca también por código');
    escribir('ptBuscar', 'zzz nada');
    check(E().querySelector('#ptLista').textContent.includes('No conozco ninguna partida que diga «zzz nada»'), 'sin resultados: lo dice y sugiere agregarla');
    check(h1() === T0, 'buscar no cambia el título');

    // agregar: parte con lo buscado; validación campo a campo
    boton('＋ Agregar una partida').click();
    check($('ptNvNombre')?.value === 'zzz nada' && enfocado() === $('ptNvNombre'), 'agregar: el nombre parte con lo que no encontró, enfocado');
    escribir('ptNvNombre', '   ');
    enviarForm('#ptNueva');
    check($('pt-nv-nombre-aviso')?.textContent === 'Escribe cómo se llama la partida.' && enfocado() === $('ptNvNombre') && $('ptNvNombre').getAttribute('aria-invalid') === 'true', 'agregar sin nombre: aviso y foco');
    escribir('ptNvNombre', `  ${NOMBRE_P}  `);
    check(!$('pt-nv-nombre-aviso') && !$('ptNvNombre').hasAttribute('aria-invalid'), 'escribir quita el aviso del nombre');
    enviarForm('#ptNueva');
    check($('pt-nv-unidad-aviso')?.textContent === 'Elige en qué se mide.' && enfocado() === $('ptNvUnidad'), 'agregar sin unidad: aviso y foco en el selector');
    aria('ptNvUnidad', 'Se mide en', ['', ...antes.unidades_validas.filter(u => u !== 'ml')], '', 'unidad');
    check(opcion('ptNvUnidad', 'm2').textContent === 'm² (metro cuadrado)', 'unidades en palabras («m² (metro cuadrado)»)');
    elegirTeclado('ptNvUnidad', 'm2');
    check(valorDe('ptNvUnidad') === 'm2' && !$('pt-nv-unidad-aviso'), 'unidad elegida con el teclado; se va el aviso');
    enviarForm('#ptNueva');
    check($('pt-nv-familia-aviso')?.textContent === 'Elige la familia de la partida.' && enfocado() === $('ptNvFamilia'), 'agregar sin familia: aviso y foco');
    elegirClic('ptNvFamilia', '+otra');
    check(!!$('ptNvOtra') && enfocado() === $('ptNvFamilia'), '«Otra familia…» abre su campo');
    enviarForm('#ptNueva');
    check($('pt-nv-otra-aviso')?.textContent === 'Escribe el nombre de la familia.' && enfocado() === $('ptNvOtra'), 'otra familia vacía: aviso y foco');
    elegirClic('ptNvFamilia', 'sanitarias');
    check(!$('ptNvOtra') && $('ptNvNombre').value === `  ${NOMBRE_P}  ` && valorDe('ptNvUnidad') === 'm2', 'volver a una familia cierra el campo y conserva lo escrito');
    // errores de la API: 429 con su detail, la red caída y un 422 de unidad
    const n0 = catDe('POST', /\/catalogo$/).length;
    t.falla(RUTA.post, { status: 429, cuerpo: { detail: 'Demasiados cambios al catálogo desde tu conexión (máximo 10 por minuto). Espera un minuto.' } });
    enviarForm('#ptNueva');
    await hasta(() => $('pt-nv-envio-aviso'), 3000, 'aviso 429');
    check($('pt-nv-envio-aviso').textContent.startsWith('Demasiados cambios al catálogo') && enfocado() === E().querySelector('#ptNueva [type=submit]'), 'agregar con 429: el detail de la API y el foco en el botón');
    t.falla(RUTA.post, { red: true });
    enviarForm('#ptNueva');
    await hasta(() => $('pt-nv-envio-aviso')?.textContent.includes('No logro conectarme'), 3000, 'aviso red');
    check($('pt-nv-envio-aviso').textContent === 'No logro conectarme: revisa tu conexión a internet y vuelve a intentarlo.', 'agregar sin red: lo dice');
    t.falla(RUTA.post, { status: 422, cuerpo: { detail: 'Unidad no válida: x. Usa una de m, m2.' } });
    enviarForm('#ptNueva');
    await hasta(() => $('pt-nv-unidad-aviso'), 3000, 'aviso 422 unidad');
    check($('pt-nv-unidad-aviso').textContent === 'Unidad no válida: x. Usa una de m, m2.' && enfocado() === $('ptNvUnidad'), 'un 422 de unidad va al campo unidad');
    // la de verdad (con demora, para ver que no se envía dos veces)
    t.falla(RUTA.post, { demora: 300 });
    enviarForm('#ptNueva');
    check(E().querySelector('#ptNueva [type=submit]').disabled && E().querySelector('#ptNueva [type=submit]').textContent === 'Agregando…', 'mientras agrega: «Agregando…», desactivado');
    E().querySelector('#ptNueva').dispatchEvent(new t.w.Event('submit', { bubbles: true, cancelable: true }));
    await hasta(() => !$('ptNueva') && E().querySelector('.pt-dijo'), 5000, 'agregada');
    const posts = catDe('POST', /\/catalogo$/);
    check(posts.length - n0 === 4, `un solo envío real tras tres fallas (${posts.length - n0})`);
    check(JSON.stringify(posts.at(-1).cuerpo) === JSON.stringify({ nombre: NOMBRE_P, unidad: 'm2', especialidad: 'sanitarias' }) && posts.at(-1).autor === AUTOR,
      `manda nombre limpio, unidad y familia, con X-Autor (${JSON.stringify(posts.at(-1).cuerpo)})`);
    const tras = await apiDirecta('/catalogo');
    const nueva = tras.partidas.find(p => p.nombre === NOMBRE_P);
    check(nueva?.origen === 'agregada' && nueva.unidad === 'm2' && nueva.especialidad === 'sanitarias' && nueva.autor === AUTOR, `la API la agregó: ${nueva?.codigo}`);
    if (!nueva) throw new Error('la API no tiene la partida agregada');
    check(E().querySelector('.pt-dijo').textContent === K.agregadaTxt(nueva) && enfocado() === E().querySelector('.pt-dijo') && filaDe(nueva.codigo).closest('ul').previousElementSibling.textContent === 'Sanitarias',
      `queda en Sanitarias diciendo «${E().querySelector('.pt-dijo').textContent}», con el foco`);
    check($('ptBuscar').value === '' && h1() === K.titulo({ estado: 'listo', partidas: tras.partidas }), `la búsqueda se limpia y el título cuenta una más («${h1()}»)`);
    check(filaDe(nueva.codigo).textContent.includes('la agregó tú') && !!botonEn(filaDe(nueva.codigo), 'Quitar'), 'la agregada dice quién (tú) y se puede quitar');

    // corregir la agregada: validación, cancelar, sin cambios, 409 por unidad en uso (simulado) y de verdad
    botonEn(filaDe(nueva.codigo), 'Corregir').click();
    check($('ptEdNombre')?.value === NOMBRE_P && valorDe('ptEdUnidad') === 'm2' && enfocado() === $('ptEdNombre'), 'corregir: nombre y unidad actuales, foco en el nombre');
    check(E().querySelectorAll('#ptLista [data-accion=pt-corregir]:not(:disabled)').length === 0 && boton('＋ Agregar una partida').disabled, 'mientras corrige, lo demás espera');
    escribir('ptEdNombre', '');
    enviarForm('.pt-form');
    check($('pt-ed-nombre-aviso')?.textContent === 'Escribe cómo la nombro.' && enfocado() === $('ptEdNombre'), 'corregir sin nombre: aviso y foco');
    botonEn(filaDe(nueva.codigo), 'Cancelar').click();
    check(!E().querySelector('.pt-form') && enfocado() === botonEn(filaDe(nueva.codigo), 'Corregir'), 'cancelar: vuelve el foco a «Corregir»');
    const nPatch = catDe('PATCH', /\/catalogo\//).length;
    botonEn(filaDe(nueva.codigo), 'Corregir').click();
    enviarForm('.pt-form');
    check(catDe('PATCH', /\/catalogo\//).length === nPatch && !E().querySelector('.pt-form'), 'sin cambios: no pide nada y cierra');
    botonEn(filaDe(nueva.codigo), 'Corregir').click();
    escribir('ptEdNombre', NOMBRE_P2);
    elegirClic('ptEdUnidad', 'm');
    t.falla(RUTA.patch, { status: 409, cuerpo: { detail: { mensaje: `${nueva.codigo} ya se usa: no se puede cambiar su unidad.`,
      usos: { lineas: [{ licitacion_id: 'x', lineas: 2 }], itemizados: ['y'], historico: 0 } } } });
    enviarForm('.pt-form');
    await hasta(() => $('pt-ed-unidad-aviso'), 3000, 'aviso 409');
    check($('pt-ed-unidad-aviso').textContent === `${nueva.codigo} ya se usa: no se puede cambiar su unidad. La uso en 2 líneas de cotizaciones y 1 itemizado.` && enfocado() === $('ptEdUnidad'),
      `409 por unidad: «${$('pt-ed-unidad-aviso').textContent}»`);
    enviarForm('.pt-form');
    await hasta(() => !E().querySelector('.pt-form') && E().querySelector('.pt-dijo'), 5000, 'corregida');
    check(JSON.stringify(catDe('PATCH', /\/catalogo\//).at(-1).cuerpo) === JSON.stringify({ nombre: NOMBRE_P2, unidad: 'm' }), 'manda solo lo que cambió');
    const corr = await apiDirecta(`/catalogo/${nueva.codigo}`);
    check(corr.nombre === NOMBRE_P2 && corr.unidad === 'm', 'la API la corrigió');
    check(E().querySelector('.pt-dijo').textContent === `Listo, ahora la llamo «${NOMBRE_P2}» y la mido en m.` && filaDe(nueva.codigo).querySelector('b').textContent === NOMBRE_P2,
      `«${E().querySelector('.pt-dijo').textContent}»`);

    // corregir una base: solo el nombre (y se deja como estaba)
    botonEn(filaDe(exc.codigo), 'Corregir').click();
    check(!$('ptEdUnidad') && filaDe(exc.codigo).textContent.includes('Es de mi catálogo base: puedo cambiar cómo la nombro, no su código ni su unidad'), 'base: sin selector de unidad, lo explica');
    escribir('ptEdNombre', `${exc.nombre} (prueba)`);
    enviarForm('.pt-form');
    await hasta(() => E().querySelector('.pt-dijo')?.textContent.includes('(prueba)'), 5000, 'base renombrada');
    check(JSON.stringify(catDe('PATCH', /\/catalogo\//).at(-1).cuerpo) === JSON.stringify({ nombre: `${exc.nombre} (prueba)` }) && filaDe(exc.codigo).textContent.includes('nombre corregido por tú'),
      'base: manda solo el nombre y dice quién lo corrigió');
    botonEn(filaDe(exc.codigo), 'Corregir').click();
    escribir('ptEdNombre', exc.nombre);
    enviarForm('.pt-form');
    await hasta(() => filaDe(exc.codigo).querySelector('b').textContent === exc.nombre && !E().querySelector('.pt-form'), 5000, 'base como estaba');
    check((await apiDirecta(`/catalogo/${exc.codigo}`)).nombre === exc.nombre, 'base: vuelve a su nombre');

    // quitar la agregada: dos pasos, «No», 409 por uso (simulado) y de verdad
    botonEn(filaDe(nueva.codigo), 'Quitar').click();
    check(filaDe(nueva.codigo).querySelector('.confirma')?.textContent.includes(`¿La quito? Dejo de llevar líneas a «${NOMBRE_P2}».`) && enfocado() === botonEn(filaDe(nueva.codigo), 'No, dejarla'),
      'quitar pregunta en la misma fila, con el foco en «No»');
    botonEn(filaDe(nueva.codigo), 'No, dejarla').click();
    check(!E().querySelector('.confirma') && enfocado() === botonEn(filaDe(nueva.codigo), 'Quitar'), '«No» deja todo como estaba');
    botonEn(filaDe(nueva.codigo), 'Quitar').click();
    t.falla(RUTA.del, { status: 409, cuerpo: { detail: { mensaje: `${nueva.codigo} se usa en el estudio: no se puede borrar.`,
      usos: { lineas: [], itemizados: [], historico: 3 } } } });
    botonEn(filaDe(nueva.codigo), 'Sí, quitarla').click();
    await hasta(() => filaDe(nueva.codigo)?.querySelector('.confirma .aviso'), 3000, 'aviso 409 quitar');
    check(filaDe(nueva.codigo).querySelector('.confirma .aviso').textContent === `No pude quitarla. ${nueva.codigo} se usa en el estudio: no se puede borrar. La uso en 3 precios del histórico.`,
      `409 al quitar: «${filaDe(nueva.codigo).querySelector('.confirma .aviso').textContent}»`);
    botonEn(filaDe(nueva.codigo), 'Sí, quitarla').click();
    await hasta(() => filaDe(nueva.codigo)?.classList.contains('pt-ida'), 5000, 'quitada');
    check(filaDe(nueva.codigo).textContent === `Quité «${NOMBRE_P2}». Ya no llevo líneas a ella.` && enfocado() === filaDe(nueva.codigo).querySelector('[role=status]'), 'la fila dice que se quitó, con el foco');
    check(!(await apiDirecta('/catalogo')).partidas.some(p => p.codigo === nueva.codigo) && h1() === T0, `la API la quitó y el título vuelve a «${T0}»`);
    boton('Volver →').click();
    await hasta(() => vista0() === desde, 3000, 'volver del catálogo');
    check(vista0() === desde, 'Volver → deja donde estaba');
  }

  /* Cady tras adjudicar: el enlace a la página donde cruza todas las viviendas y predios (GET /api/cad/match). */
  async function cadyCruce() {
    await apiDirecta(`/licitaciones/${LIC}/adjudicacion`, 'POST', { oferente: t.esperado.lic.cotizaciones[0].oferente });
    await t.abrirPagina();
    await hasta(() => muelleBtn('cady') && !muelleBtn('cady').disabled, 20000, 'la llegada tras adjudicar');
    muelleBtn('cady').click();
    const enlace = () => [...E().querySelectorAll('a')].find(a => a.textContent === 'Te abro la página donde los cruzo todos');
    await hasta(() => enlace(), 20000, 'Cady con el enlace');
    const u1 = new URL(enlace().href);
    check(enlace().target === '_blank' && enlace().rel === 'noopener', 'el enlace abre otra pestaña (noopener)');
    check(u1.pathname === '/api/cad/match' && u1.searchParams.get('lote') === valorDe('cLote') && u1.searchParams.get('regimen') === KC.regimenAct()
      && u1.searchParams.get('licitacion') === LIC && u1.searchParams.get('preset') === 'equilibrado' && !!u1.searchParams.get('vit'),
      `con lo que está a la vista (${u1.search})`);
    check(enlace().closest('.fu').textContent.startsWith('¿Quieres probar otra vivienda u otro predio?'), 'dicho en la voz de Cady');
    E().querySelector('[data-accion=regimen][data-r=art_6_2_9]').click();
    await hasta(() => new URL(enlace()?.href || 'http://x/').searchParams.get('regimen') === 'art_6_2_9', 5000, 'otro régimen');
    check(true, 'cambiar de régimen cambia el enlace');
    const pm = await nativeFetch(new URL(enlace().getAttribute('href'), BASE));
    check(pm.ok && (pm.headers.get('content-type') || '').includes('text/html'), `la página de cruce responde (${pm.status})`);
  }

  /* Modo ejemplo: el catálogo y la página de cruce no se ofrecen; si se piden, el mock lo dice con claridad. */
  async function enMock() {
    const panel = await abrirPanelUni();
    check(!panel.textContent.includes('Las partidas que conozco') && !botonEn(panel, 'Ver las partidas que conozco') && !!panel.querySelector('#aprendi'),
      'modo ejemplo: el panel de Uni no ofrece el catálogo');
    for (const [f, args, msj] of [['catalogo', [], 'En modo ejemplo no está el catálogo de partidas: para eso hace falta la versión conectada.'],
      ['agregarPartida', [{}], 'En modo ejemplo no se agregan partidas: para eso hace falta la versión conectada.'],
      ['corregirPartida', ['X', {}], 'En modo ejemplo no se corrigen partidas: para eso hace falta la versión conectada.'],
      ['quitarPartida', ['X'], 'En modo ejemplo no se quitan partidas: para eso hace falta la versión conectada.']]) {
      let e1;
      try { await A[f](...args); } catch (e) { e1 = e; }
      check(e1?.message === msj, `mock: ${f} avisa («${e1?.message}»)`);
    }
    check(A.cadMatch('v', 'l', 'general') === null && K.panel('x', true) === '' && C.probarOtra(null) === '', 'mock: sin página de cruce (cadMatch null)');
    check(!catPedidos.length, 'mock: no pide el catálogo');
    // Cady en modo ejemplo, tras adjudicar: sin el enlace a la página de cruce
    await KC.adjudicar(t.esperado.lic.cotizaciones[0].oferente);
    muelleBtn('cady').click();
    await hasta(() => E().querySelector('.plano img'), 8000, 'Cady en modo ejemplo');
    check(!E().textContent.includes('página donde los cruzo') && ![...E().querySelectorAll('a')].some(a => /\/match/.test(a.href)), 'modo ejemplo: Cady no ofrece la página de cruce');
  }
}
