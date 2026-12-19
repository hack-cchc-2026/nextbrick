/* Crear y copiar una licitación desde la web (Uni). Crear: la entrada «＋ Crear una licitación» en el selector de la
   cabecera (clic y teclado), los campos, validaciones sin pedir nada, errores (422 real del itemizado; red, 429 y 400
   simulados), la creación real con estudio/ejemplos/itemizado-ejemplo.csv, la llegada de la licitación vacía (Uni, Compi,
   Dell y Cady sin cotizaciones), borrar en dos pasos (arrepentirse), sumarle la cotización de ejemplo (una sola oferta),
   borrarla de verdad desde Dell (con un 500 simulado) y crear a media llegada. Copiar: desde la cabecera y desde crear,
   qué copia y qué no, cambiar de modo conservando lo escrito, errores (409, 429, 404, red), la copia real en otra región,
   su primera visita y borrarla. En modo ejemplo no se ofrece ni crear ni copiar, y la API del mock lo dice.
   Navegar (location.assign) se anota y el recorrido abre la URL como una página nueva. */
import fs from 'node:fs';

export default async function crear(t) {
  const { check, hasta, espera, $, E, h1, prog, boton, muelleBtn, fondo, pendTxt, MOCK, LIC, BASE, OFERENTE, apiDirecta, pedidos,
    aria, opcion, opcionesDe, valorDe, elegirClic, tecla, cadPedidos } = t;
  const CREA = /^POST \/api\/estudio\/licitaciones$/, BORRA = /^DELETE \/api\/estudio\/licitaciones\/[^/]+$/;
  const COPIA = new RegExp(`^POST /api/estudio/licitaciones/${LIC}/copiar$`), SUB = /^POST \/api\/estudio\/licitaciones\/[^/]+\/cotizaciones$/;
  t.esperables(/No se encontró un itemizado|No se pudo leer basura|licitaciones respondió (429|500)|La región debe ser|respondió 500|copiar respondió 429|Se alcanzó el tope|No existe la licitación|No logro conectarme|En modo ejemplo no se pueden|Hubo demasiados pedidos seguidos|Algo falló de este lado|El archivo pesa demasiado|No pude hacerlo|No encontré lo que buscaba/);
  await t.arrancar();
  const { F, P, A } = t;
  const Cre = await t.modulo('crear');
  let HS = structuredClone(t.esperado.hallazgos);
  const titularDe = h => F.frasesDe(h, HS).titular;
  const antesEn = t.antes;
  const abrirPagina = url => t.abrirPagina(url);
  await t.llegar(HS);
  // ---- crear una licitación desde la web (Uni) ----
  const CREAR = '+crear', COPIAR = '+copiar';
  const ITEMIZADO = t.ejemplo('itemizado-ejemplo.csv'), CSV = t.ejemplo('cotizacion-ejemplo.csv');
  const NOMBRE = 'Sanitarias Prueba Web', OBRA = 'Obra de prueba';
  const pedCrear = () => pedidos.filter(p => p === 'POST /api/estudio/licitaciones').length;
  const avisoC = c => $(`c-${c}-aviso`)?.textContent;
  const enviarC = () => E().querySelector('#cForm [type=submit]').click();
  const escribirC = (id, x) => t.escribir(id, x);
  const elegirC = f => t.elegirArchivo('cItemizado', f);
  const submitC = () => t.w.document.activeElement === E().querySelector('#cForm [type=submit]');
  const zonaC = () => E().querySelector('#cForm .soltar');
  const itemizado = (nombre = 'itemizado-ejemplo.csv') => new File([ITEMIZADO], nombre, { type: 'text/csv' });
  const TITULO_C = 'Pásame el itemizado y armo la licitación.';
  const PRIMERA = 'Aún no llega ninguna cotización. Súmame la primera.';

  async function flujoCrear() {
    // en una demo: Dell no ofrece borrar y «Repetir la llegada» está
    muelleBtn('dell').click();
    await hasta(() => h1().startsWith('Con tu criterio'), 5000, 'Dell de la demo');
    check(!E().querySelector('[data-accion=borrar]') && !$('borrarP'), 'demo: Dell no ofrece borrar la licitación');
    check(!$('rep').hidden, 'demo: «Repetir la llegada» a la vista');
    muelleBtn('uni').click(); await espera(30);
    const antes = h1();

    // entrada: la última opción del selector de la cabecera
    const ls0 = await apiDirecta('/licitaciones');
    check(ls0.every(l => l.demo === true), `el backend parte sin licitaciones creadas (${ls0.length} demo)`);
    aria('licSel', 'Licitación', [...ls0.map(l => l.id), COPIAR, CREAR], LIC, 'selector de licitación con «copiar» y «crear»');
    check(opcion('licSel', CREAR)?.textContent === '＋ Crear una licitación' && opcionesDe('licSel').at(-1) === opcion('licSel', CREAR), 'la última opción es «＋ Crear una licitación»');
    const nav0 = t.navegaciones.length;
    elegirClic('licSel', CREAR);
    await hasta(() => h1() === TITULO_C, 2000, 'escena de crear');
    check(t.navegaciones.length === nav0, 'elegir «crear» no navega');
    check(valorDe('licSel') === LIC && $('licSel').textContent === opcion('licSel', LIC).textContent, 'la cabecera vuelve a mostrar la licitación actual');
    check(E().querySelector('.lado .nom')?.textContent === 'Uni' && fondo() === P.integrante('uni').fondo, 'la recibe Uni, con su color');
    check(muelleBtn('uni').getAttribute('aria-current') === 'true', 'el muelle marca a Uni');
    check(t.w.document.activeElement === $('cNombre'), 'el foco parte en el nombre de la licitación');
    check(!t.w.document.querySelector('select, dialog'), 'sin <select> ni <dialog>');
    check(E().querySelector('.dice .cod')?.textContent === 'Crear una licitación', 'código «Crear una licitación»');
    const acc = E().querySelector('#cForm .acc');
    check(acc && acc === E().querySelector('#cForm').lastElementChild && !/sticky/.test(fs.readFileSync(t.WEB + 'css/app.css', 'utf8').replace(/\.lado\{[^}]*\}/, '')), 'las acciones van al final del formulario, sin sticky');
    escribirC('cNombre', 'Algo');
    boton('Volver sin crear').click(); await espera(30);
    check(h1() === antes && !$('cForm'), `Volver sin crear: de vuelta donde estaba («${h1()}»)`);
    check(pedCrear() === 0, 'salir no envía nada');
    // con el teclado: Fin y Enter
    $('licSel').focus(); tecla('licSel', 'End'); tecla('licSel', 'Enter');
    await hasta(() => h1() === TITULO_C, 2000, 'crear con el teclado');
    check($('cNombre').value === '' && !zonaC().classList.contains('con'), 'con el teclado también se abre, y el formulario parte limpio');

    // los campos
    check(E().querySelector('label[for=cNombre]')?.textContent === 'Nombre de la licitación' && $('cNombre').type === 'text' && $('cNombre').maxLength === 120, 'nombre: etiqueta visible, texto, máx. 120');
    check(E().querySelector('label[for=cObra]')?.textContent === 'Obra (opcional)' && $('cObra').maxLength === 120, 'obra: opcional, máx. 120');
    const regiones = ['', '15', '01', '02', '03', '04', '05', '13', '06', '07', '16', '08', '09', '14', '10', '11', '12'];
    aria('cRegion', 'Región de la obra', regiones, '', 'selector de región');
    check(!$('cRegion-e').classList.contains('oculta') && $('cRegion').textContent === 'Elige la región', 'región: etiqueta visible; parte sin región');
    check(opcion('cRegion', '13').textContent === 'Metropolitana de Santiago' && opcion('cRegion', '16').textContent === 'Ñuble', 'región: nombres con el código de la API');
    const fi = $('cItemizado');
    check(fi.type === 'file' && fi.accept === '.xlsx,.csv' && fi.tabIndex === 0 && !!E().querySelector('.soltar > label[for=cItemizado]'), 'itemizado: la zona propia de subir.js, xlsx o csv');
    const nombreZona = fi.getAttribute('aria-labelledby').split(' ').map(i => $(i)?.textContent).join(' ');
    check(nombreZona.startsWith('Itemizado del estudio Suelta aquí el archivo') && nombreZona.includes('Excel (.xlsx) o CSV, hasta 4 MB'), `itemizado: nombre accesible «${nombreZona}»`);

    // validaciones: no piden nada
    enviarC();
    check(avisoC('nombre') === 'Escribe el nombre de la licitación.' && $('cNombre').getAttribute('aria-invalid') === 'true'
      && $('cNombre').getAttribute('aria-describedby') === 'c-nombre-aviso' && t.w.document.activeElement === $('cNombre'), 'vacío: aviso junto al nombre, con el foco ahí');
    escribirC('cNombre', 'ab');
    check(!avisoC('nombre') && !$('cNombre').hasAttribute('aria-invalid'), 'escribir quita el aviso');
    enviarC();
    check(avisoC('nombre') === 'El nombre tiene que tener al menos 3 letras.', `nombre corto: «${avisoC('nombre')}»`);
    escribirC('cNombre', `  ${NOMBRE.replace(' ', '   ')} `);
    escribirC('cObra', OBRA);
    enviarC();
    check(avisoC('region') === 'Elige la región de la obra.' && t.w.document.activeElement === $('cRegion')
      && $('cRegion').getAttribute('aria-invalid') === 'true' && $('cRegion').getAttribute('aria-describedby') === 'c-region-aviso', 'sin región: aviso, foco y aria en el selector');
    elegirClic('cRegion', '05');
    check(!avisoC('region') && valorDe('cRegion') === '05' && !$('cRegion').hasAttribute('aria-invalid') && t.w.document.activeElement === $('cRegion'), 'elegir la región quita el aviso y deja el foco');
    check($('cNombre').value === `  ${NOMBRE.replace(' ', '   ')} ` && $('cObra').value === OBRA, 'lo escrito se conserva al repintar');
    enviarC();
    check(avisoC('itemizado') === 'Elige el archivo del itemizado.' && t.w.document.activeElement === $('cItemizado') && $('cItemizado').getAttribute('aria-invalid') === 'true', 'sin itemizado: aviso en la zona, foco en el input');
    elegirC(new File(['x'], 'cotizacion.pdf'));
    check(avisoC('itemizado') === 'No sé leer «cotizacion.pdf». Sube el itemizado en Excel (.xlsx) o CSV.', `PDF: «${avisoC('itemizado')}»`);
    elegirC(new File([new Uint8Array(4 * 1024 * 1024 + 1)], 'grande.xlsx'));
    check(avisoC('itemizado') === '«grande.xlsx» pesa 4,1 MB y lo máximo que puedo recibir son 4 MB. Prueba con una versión más liviana.', `más de 4 MB: «${avisoC('itemizado')}»`);
    elegirC(new File([], 'vacio.csv'));
    check(avisoC('itemizado') === '«vacio.csv» está vacío.' && !zonaC().classList.contains('con'), 'vacío: aviso y nada elegido');
    const drop = new t.w.Event('drop', { bubbles: true, cancelable: true });
    Object.defineProperty(drop, 'dataTransfer', { value: { files: [itemizado()] } });
    E().querySelector('h1').dispatchEvent(drop);
    check(drop.defaultPrevented && zonaC().classList.contains('con') && zonaC().textContent.includes('itemizado-ejemplo.csv') && !avisoC('itemizado'), 'soltar el itemizado en la escena lo elige');
    check(pedCrear() === 0, 'las validaciones no piden nada');

    // errores del backend: 422 de verdad, red y 429 simulados; se reintenta sin volver a elegir
    elegirC(new File(['hola;chao\n1;2\n'], 'basura.csv', { type: 'text/csv' }));
    enviarC();
    await hasta(() => avisoC('envio'), 10000, '422 del itemizado');
    check(t.ultima(CREA)?.status === 422 && avisoC('envio') === `${t.ultima(CREA).cuerpo.detail}.`.replace(/\.\.$/, '.'), `422: el detail tal cual («${avisoC('envio')}»)`);
    check($('c-envio-aviso').getAttribute('role') === 'alert' && submitC(), 'el error se anuncia y el foco queda en «Crear la licitación»');
    check(valorDe('cRegion') === '05' && $('cObra').value === OBRA && zonaC().textContent.includes('basura.csv'), 'tras el error, todo sigue elegido');
    elegirC(itemizado());
    check(!avisoC('envio'), 'elegir otro itemizado quita el error');
    t.falla(CREA, { red: true });
    enviarC();
    await hasta(() => avisoC('envio'), 3000, 'error de red');
    check(avisoC('envio') === 'No logro conectarme: revisa tu conexión a internet y vuelve a intentarlo.' && submitC(), `sin red: «${avisoC('envio')}»`);
    t.falla(CREA, { status: 429, texto: 'Too Many Requests' });
    enviarC();
    await hasta(() => avisoC('envio')?.startsWith('Se crearon'), 3000, '429 sin detail');
    check(avisoC('envio') === 'Se crearon demasiadas licitaciones seguidas. Espera un minuto y vuelve a intentarlo.', `429 sin detail: «${avisoC('envio')}»`);
    t.falla(CREA, { status: 400, cuerpo: { detail: 'La región debe ser un código entre 01 y 16 (campo «region»).' } });
    enviarC();
    await hasta(() => avisoC('envio')?.startsWith('La región'), 3000, '400');
    check(avisoC('envio') === 'La región debe ser un código entre 01 y 16 (campo «region»).', '400: el detail tal cual');

    // la creación de verdad
    t.falla(CREA, { demora: 600 });
    const nNav = t.navegaciones.length;
    enviarC();
    check(h1() === `Estoy ordenando el itemizado de ${NOMBRE}…` && E().querySelector('.dice').getAttribute('aria-busy') === 'true' && !$('cForm'), `esperando: «${h1()}»`);
    check(t.w.document.activeElement === E().querySelector('h1') && E().querySelector('.lado .mono')?.dataset.e === 'trabaja', 'esperando: foco en el titular, Uni trota');
    check($('sumar').disabled && $('rep').disabled && [...$('muelle').querySelectorAll('button')].every(b => b.disabled), 'esperando: nada se suma, repite ni salta');
    await hasta(() => t.navegaciones.length > nNav, 15000, 'navegar a la licitación nueva');
    const lic = t.ultima(CREA).cuerpo;
    check(t.ultima(CREA).status === 201 && lic.nombre === NOMBRE && lic.obra === OBRA && lic.region === '05' && lic.demo === false && lic.n_cotizaciones === 0,
      `la API creó «${lic.nombre}» (${lic.id}) con el nombre limpio, obra y región 05`);
    check(lic.partidas === 13 && lic.partidas_dudosas === 1 && lic.dudosas[0].texto === 'Tubería sanitaria tipo pesado', `la API ordenó el itemizado de ejemplo: ${lic.partidas} partidas, ${lic.partidas_dudosas} dudosa`);
    check(pedCrear() === 4 + 1, `cuatro intentos y la creación (${pedCrear()} POST)`);
    const u = new URL(t.navegaciones.at(-1));
    check(t.navegaciones.length === nNav + 1 && u.origin + u.pathname === BASE && u.searchParams.get('licitacion') === lic.id, `navega a ${u.search}`);

    // la licitación vacía
    await abrirPagina(u.href);
    const ID = lic.id;
    // desde #108, sin cotizaciones Uni muestra primero la línea dudosa del itemizado (un hallazgo pendiente); decidida, invita a sumar
    const hsI = await apiDirecta(`/licitaciones/${ID}/hallazgos`), dudosas = hsI.filter(h => h.estado === 'pendiente');
    check(dudosas.length === 1 && P.integranteDe(dudosas[0]).id === 'uni', `la API trae la línea dudosa como hallazgo de Uni (${dudosas.length})`);
    for (const h of dudosas) {
      await hasta(() => h1() === F.frasesDe(h, hsI).titular, 4000, `línea dudosa: «${F.frasesDe(h, hsI).titular}»`);
      check(!$('cargaT') && E().querySelector('.lado .nom')?.textContent === 'Uni' && prog() === pendTxt(dudosas.length), `la creada parte en la línea dudosa, con Uni («${h1()}», «${prog()}»)`);
      check(pedidos.includes(`GET /api/estudio/licitaciones/${ID}/hallazgos`), 'sin cotizaciones pide los hallazgos (las líneas dudosas del itemizado)');
      boton(F.frasesDe(h, hsI).ok).click();
      await hasta(() => E().querySelector('.resp'), 3000, 'decidir la línea dudosa');
    }
    await hasta(() => h1() === PRIMERA || boton('Seguir →'), 4000, 'tras la línea dudosa');
    if (h1() !== PRIMERA) boton('Seguir →').click();
    await hasta(() => h1() === PRIMERA, 4000, 'llegada vacía');
    const fila = (await apiDirecta('/licitaciones')).find(l => l.id === ID);
    check(fila?.demo === false && fila.partidas === 13 && fila.n_cotizaciones === 0, 'la lista trae la creada (demo: false)');
    await hasta(() => E().textContent.includes(F.itemizadoTxt(fila)), 3000, 'lo que hizo Uni con el itemizado');
    check(F.itemizadoTxt(fila) === 'Ya ordené el itemizado: 13 partidas con su código. Una línea no la reconocí y queda fuera de la comparación.', `Uni cuenta el itemizado: «${F.itemizadoTxt(fila)}»`);
    check(!$('cargaT') && E().querySelector('.lado .nom')?.textContent === 'Uni' && fondo() === P.integrante('uni').fondo, 'sin la entrada de los Brickies: la recibe Uni');
    check(E().querySelector('.dice .cod').textContent === `${NOMBRE} · ${OBRA}`, `código: «${E().querySelector('.dice .cod').textContent}»`);
    check(!!boton('＋ Sumar la primera cotización') && !!boton('Borrar esta licitación'), 'invita a sumar la primera y deja borrarla');
    check(antesEn(boton('＋ Sumar la primera cotización'), boton('Borrar esta licitación')), 'borrar va al final, después de sumar');
    check(prog() === 'Sin cotizaciones todavía' && $('rep').hidden && !$('sumar').hidden, `cabecera: «${prog()}», sin «Repetir la llegada», con «Sumar una cotización»`);
    check(valorDe('licSel') === ID && !!opcion('licSel', ID) && opcionesDe('licSel').at(-1).dataset.valor === CREAR, 'el selector de la cabecera la muestra elegida');
    check(P.CUADRILLA.every(c => muelleBtn(c.id).dataset.e === 'espera' && muelleBtn(c.id).querySelector('.gl').textContent === '0') && muelleBtn('uni').getAttribute('aria-current') === 'true', 'muelle: nadie trabajó, sin contadores, Uni actual');
    muelleBtn('compi').click(); await espera(30);
    check(h1() === 'Aún no llega ninguna cotización. Cuando llegue, la reviso.' && E().querySelector('.lado .nom').textContent === 'Compi', `Compi sin cotizaciones: «${h1()}»`);
    muelleBtn('dell').click();
    await hasta(() => h1() === 'Todavía no tengo a quién recomendar.', 3000, 'Dell vacío');
    check(!$('aQuien') && !E().querySelector('.rk') && !E().querySelector('.crit') && !!boton('＋ Sumar una cotización') && !!boton('Borrar esta licitación'), 'Dell sin oferentes: sin ranking ni adjudicar; sumar y borrar');
    const cad0 = cadPedidos().length;
    muelleBtn('cady').click(); await espera(30);
    check(h1() === 'Espero la adjudicación para revisar la vivienda del proyecto en su lote.' && cadPedidos().length === cad0, 'Cady espera la adjudicación sin pedir nada');
    muelleBtn('uni').click(); await espera(30);
    check(h1() === PRIMERA, 'Uni en el muelle vuelve a la invitación');

    // borrar: pedir y arrepentirse no borra nada
    boton('Borrar esta licitación').click();
    check(E().querySelector('.confirma p').textContent === `¿Borro «${NOMBRE}»? Se pierden su itemizado, las cotizaciones y tus decisiones. No se puede deshacer.`
      && t.w.document.activeElement === boton('No, dejarla') && !!boton('Sí, borrarla'), 'pide confirmación en la escena, con el foco en «No, dejarla»');
    check(!t.w.document.querySelector('dialog') && h1() === PRIMERA, 'sin modal: la escena sigue igual');
    boton('No, dejarla').click();
    check(!E().querySelector('.confirma') && t.w.document.activeElement === boton('Borrar esta licitación'), '«No, dejarla» vuelve al enlace, con el foco ahí');
    check(!pedidos.some(p => p.startsWith('DELETE')), 'arrepentirse no borra');

    // la primera cotización
    boton('＋ Sumar la primera cotización').click();
    await hasta(() => $('sForm'), 2000, 'formulario de subida');
    check(t.w.document.activeElement === $('sOferente'), 'abre «Sumar una cotización» con el foco en el oferente');
    { const i = $('sOferente'); i.value = OFERENTE; i.dispatchEvent(new t.w.Event('input', { bubbles: true })); }
    { const i = $('sArchivo'); Object.defineProperty(i, 'files', { configurable: true, value: [new File([CSV], 'cotizacion-ejemplo.csv', { type: 'text/csv' })] }); i.dispatchEvent(new t.w.Event('change', { bubbles: true })); }
    E().querySelector('#sForm [type=submit]').click();
    await hasta(() => /^Leí/.test(h1()), 60000, 'resultado de la primera cotización');
    const us = t.ultima(SUB), r = us.cuerpo, n = r.hallazgos_nuevos.length;
    check(us.status === 200 && r.oferente === OFERENTE && r.reemplazada === false, `la API la sumó (${r.partidas_leidas} partidas, ${n} hallazgos)`);
    check(h1() === F.subida(r, n).titular, `resultado: «${h1()}»`);
    const hs = await apiDirecta(`/licitaciones/${ID}/hallazgos`);
    // desde #80, la línea dudosa del itemizado también es un hallazgo pendiente (oferente «Itemizado del estudio»)
    const pendApi = hs.filter(h => h.estado === 'pendiente').length;
    check(prog() === pendTxt(pendApi) && pendApi >= n, `cabecera: «${prog()}» (${n} de la cotización, ${pendApi - n} del itemizado)`);
    if (n) {
      boton(n === 1 ? 'Verla →' : 'Ver la primera →').click();
      for (const h of hs.filter(x => x.estado === 'pendiente')) {
        await hasta(() => h1() === F.frasesDe(h, hs).titular, 4000, `hallazgo ${h.tipo}`);
        boton(F.frasesDe(h, hs).ok).click();
        await hasta(() => E().querySelector('.resp'), 3000, 'respuesta');
      }
    } else boton('Seguir →').click();
    await hasta(() => h1() === `Por ahora solo cotizó ${OFERENTE}.`, 6000, 'Dell con una sola oferta');
    const rk = await apiDirecta(`/licitaciones/${ID}/ranking?preset=equilibrado`);
    check(rk.oferentes.length === 1 && E().querySelectorAll('.rk .f').length === 1, 'Dell: una fila en el ranking');
    check(E().querySelector('.dice>p').textContent === F.resumen(rk, hs) && F.resumen(rk, hs).startsWith('Con una sola oferta no tengo con quién compararla'), `Dell: «${E().querySelector('.dice>p').textContent}»`);
    check(opcionesDe('aQuien').length === 1 && valorDe('aQuien') === OFERENTE && !!boton('Adjudicar'), 'se le puede adjudicar');
    check(antesEn(boton('Adjudicar'), boton('Borrar esta licitación')), 'borrar va al final de la escena de Dell');
    check(prog() === 'Todo revisado' && $('rep').hidden, `cabecera: «${prog()}», sin «Repetir la llegada»`);
    muelleBtn('compi').click(); await espera(30);
    check(h1() === 'Con una sola cotización no tengo con qué comparar las cantidades.', `Compi con una cotización: «${h1()}»`);
    muelleBtn('uni').click(); await espera(30);
    check(h1() !== PRIMERA, `con una cotización, Uni ya no invita a la primera («${h1()}»)`);

    // borrar de verdad, desde Dell: un 500 primero y se reintenta
    muelleBtn('dell').click();
    await hasta(() => boton('Borrar esta licitación'), 4000, 'Dell para borrar');
    boton('Borrar esta licitación').click();
    t.falla(BORRA, { status: 500, texto: 'Internal Server Error' });
    const nNav2 = t.navegaciones.length;
    boton('Sí, borrarla').click();
    await hasta(() => E().querySelector('.confirma .aviso'), 3000, 'error al borrar');
    check(E().querySelector('.confirma .aviso').textContent === 'No pude borrarla. Algo falló de este lado y no alcancé a terminar. Vuelve a intentarlo en un momento.' && t.w.document.activeElement === boton('Sí, borrarla'), `500: «${E().querySelector('.confirma .aviso').textContent}»`);
    check(t.navegaciones.length === nNav2, 'si falla, no navega');
    boton('Sí, borrarla').click();
    check(boton('Borrando…')?.disabled && boton('No, dejarla')?.disabled, 'mientras borra, los botones quedan deshabilitados');
    await hasta(() => t.navegaciones.length > nNav2, 5000, 'navegar a la demo');
    check(t.ultima(BORRA)?.status === 200 && t.ultima(BORRA).cuerpo.id === ID, 'la API la borró');
    const v = new URL(t.navegaciones.at(-1));
    check(v.searchParams.get('licitacion') === ls0[0].id, `vuelve a la primera demo (${v.search})`);
    check(!(await apiDirecta('/licitaciones')).some(l => l.id === ID), 'ya no está en la lista');
    await abrirPagina(v.href);
    await hasta(() => h1() === titularDe(HS[0]), 8000, 'la demo tras borrar');
    check(!$('rep').hidden && !opcion('licSel', ID), 'de vuelta en la demo: sin la borrada en la cabecera');

    // a media llegada: crear deja la llegada y «Volver sin crear» la parte de nuevo
    await abrirPagina(BASE);
    await hasta(() => opcion('licSel', CREAR), 3000, 'selector');
    check(!!$('cargaT'), 'todavía en la llegada');
    elegirClic('licSel', CREAR);
    await hasta(() => h1() === TITULO_C, 2000, 'crear a media llegada');
    await espera(2800);
    check(h1() === TITULO_C, 'la llegada abandonada no saca a la persona del formulario');
    boton('Volver sin crear').click();
    await hasta(() => $('cargaT'), 2000, 'la llegada de nuevo');
    await hasta(() => h1() === titularDe(HS[0]), 8000, 'primer hallazgo tras volver');
  }

  // Modo ejemplo: crear no se ofrece y la API del mock lo dice con claridad.
  async function crearEnMock() {
    await espera(100);
    check(!$('licSel') && !t.w.document.querySelector('.top .sel') && !t.w.document.body.textContent.includes('Crear una licitación'), 'modo ejemplo: no se ofrece crear una licitación');
    let e1, e2;
    try { await A.crearLicitacion({ nombre: 'x', region: '05' }, new File(['a'], 'a.csv')); } catch (e) { e1 = e; }
    try { await A.borrarLicitacion(LIC); } catch (e) { e2 = e; }
    check(e1?.message === 'En modo ejemplo no se pueden crear licitaciones: para eso hace falta la versión conectada.', `mock: crearLicitacion avisa («${e1?.message}»)`);
    check(e2?.status === 403 && e2.message === 'Esta es una licitación de ejemplo: no se puede borrar.', `mock: borrarLicitacion de la demo da 403 («${e2?.message}»)`);
    check((await A.licitaciones()).every(l => l.demo === true), 'mock: licitaciones() marca la suya como demo');
    check(!$('rep').hidden && !E().querySelector('[data-accion=borrar]'), 'mock: «Repetir la llegada» sigue y no hay borrar');
  }
  const NUNCA = '1970-01-01T00:00:00+00:00';
  const vistoDe = id => t.almacen.getItem(`nextbrick.visto.${id}`);
  const desdeDe = q => q === '' ? null : new URLSearchParams(q).get('desde');
  const URL_LIC = `${BASE}?licitacion=${LIC}`;
  const items = () => [...E().querySelectorAll('.dice .chq li')];
  const enEscena = () => E().textContent.includes('Desde tu última visita');
  const novedadesApi = desde => apiDirecta(`/licitaciones/${LIC}/novedades${desde ? `?desde=${encodeURIComponent(desde)}` : ''}`);
  const TITULO_COPIA = 'Dame el nombre y la copio.';
  const pedCopia = () => pedidos.filter(p => p === `POST /api/estudio/licitaciones/${LIC}/copiar`).length;

  if (MOCK) { await crearEnMock(); await novedadesEnMock(); return; }
  await flujoCrear();
  await flujoCopiar();

  async function flujoCopiar() {
    // copiar: desde la cabecera, parte de la licitación abierta
    await apiDirecta(`/licitaciones/${LIC}/reiniciar`, 'POST');
    await abrirPagina(URL_LIC);
    await hasta(() => h1() === titularDe(HS[0]) && opcion('licSel', COPIAR), 10000, 'la demo para copiar');
    const ls = await apiDirecta('/licitaciones'), fila = ls.find(l => l.id === LIC), nombreFila = `${fila.nombre} · ${fila.obra}`;
    aria('licSel', 'Licitación', [...ls.map(l => l.id), COPIAR, CREAR], LIC, 'selector con «copiar»');
    check(opcion('licSel', COPIAR).textContent === '＋ Copiar esta licitación' && opcionesDe('licSel').at(-2) === opcion('licSel', COPIAR), '«＋ Copiar esta licitación» junto a «＋ Crear una licitación»');
    const nav0 = t.navegaciones.length;
    elegirClic('licSel', COPIAR);
    await hasta(() => h1() === TITULO_COPIA, 2000, 'escena de copiar');
    check(t.navegaciones.length === nav0 && valorDe('licSel') === LIC, 'elegir «copiar» no navega y la cabecera sigue en la actual');
    check(E().querySelector('.lado .nom')?.textContent === 'Uni' && E().querySelector('.dice .cod').textContent === 'Copiar una licitación', 'la copia la hace Uni');
    check(t.w.document.activeElement === $('cNombre') && E().querySelector('label[for=cNombre]').textContent === 'Nombre de la copia', 'pide solo el nombre, con el foco ahí');
    check(!$('cObra') && !$('cItemizado') && valorDe('cRegion') === fila.region, `sin obra ni itemizado; la región parte con la de la original (${fila.region})`);
    const ps = [...E().querySelectorAll('.dice > p')].map(p => p.textContent).join(' ');
    check(ps.includes(`«${nombreFila}»`) && ps.includes(`${fila.partidas} partidas`) && ps.includes('No copio las cotizaciones, tus decisiones, la adjudicación ni las consultas'), `dice qué copia y qué no («${ps.slice(0, 90)}…»)`);
    const accC = E().querySelector('#cForm .acc');
    check(accC === $('cForm').lastElementChild && accC.textContent.includes('Copiar la licitación') && accC.textContent.includes('Volver sin copiar'), 'las acciones van al final del formulario');
    check(!t.w.document.querySelector('select, dialog'), 'copiar: sin <select> ni <dialog>');
    // cambiar de modo conserva lo escrito
    escribirC('cNombre', 'Copia web');
    boton('Prefiero subir otro itemizado').click();
    check(h1() === TITULO_C && $('cNombre').value === 'Copia web' && !!$('cItemizado') && !!boton('Cópiala'), '«Prefiero subir otro itemizado» vuelve a crear, con el nombre');
    boton('Cópiala').click();
    check(h1() === TITULO_COPIA && t.w.document.activeElement === $('cNombre') && valorDe('cRegion') === fila.region, '«Cópiala» vuelve a copiar, con la región de la original');
    boton('Volver sin copiar').click();
    check(h1() === titularDe(HS[0]) && pedCopia() === 0, '«Volver sin copiar» vuelve a donde estaba sin pedir nada');
    // desde crear y con el teclado
    $('licSel').focus(); tecla('licSel', 'End'); tecla('licSel', 'Enter');
    await hasta(() => h1() === TITULO_C, 2000, 'crear con el teclado');
    boton('Cópiala').click();
    check(h1() === TITULO_COPIA, 'desde crear, «Cópiala» abre la copia');
    // validación y errores en la misma escena
    escribirC('cNombre', 'ab'); enviarC();
    check(avisoC('nombre') === 'El nombre tiene que tener al menos 3 letras.' && t.w.document.activeElement === $('cNombre') && pedCopia() === 0, 'nombre corto: aviso y no pide nada');
    escribirC('cNombre', '  Sanitarias   copia web ');
    for (const [f, txt, tipo] of [
      [{ status: 409, cuerpo: { detail: 'Se alcanzó el tope de 20 licitaciones creadas' } }, 'Se alcanzó el tope de 20 licitaciones creadas.', '409'],
      [{ status: 429, texto: 'Too Many Requests' }, 'Se crearon demasiadas licitaciones seguidas. Espera un minuto y vuelve a intentarlo.', '429 sin detail'],
      [{ status: 404, cuerpo: { detail: `No existe la licitación ${LIC}` } }, `No existe la licitación ${LIC}.`, '404'],
      [{ red: true }, 'No logro conectarme: revisa tu conexión a internet y vuelve a intentarlo.', 'sin red']]) {
      t.falla(COPIA, f);
      enviarC();
      await hasta(() => avisoC('envio'), 3000, tipo);
      check(avisoC('envio') === txt && submitC() && h1() === TITULO_COPIA && $('cNombre').value === '  Sanitarias   copia web ', `${tipo}: «${avisoC('envio')}» en la misma escena, con lo escrito`);
    }
    // la copia de verdad, en otra región
    elegirClic('cRegion', '13');
    t.falla(COPIA, { demora: 500 });
    const nNav = t.navegaciones.length;
    enviarC();
    check(h1() === 'Estoy copiando el itemizado para Sanitarias copia web…' && E().querySelector('.dice').getAttribute('aria-busy') === 'true'
      && $('sumar').disabled && $('rep').disabled, `esperando: «${h1()}», nada se suma ni repite`);
    await hasta(() => t.navegaciones.length > nNav, 10000, 'navegar a la copia');
    const cp = t.ultima(COPIA).cuerpo;
    check(JSON.stringify(t.ultima(COPIA).enviado) === JSON.stringify({ nombre: 'Sanitarias copia web', region: '13' }), `manda solo el nombre limpio y la región cambiada (${JSON.stringify(t.ultima(COPIA).enviado)})`);
    check(t.ultima(COPIA).status === 201 && cp.copiada_de === LIC && cp.nombre === 'Sanitarias copia web' && cp.obra === fila.obra && cp.region === '13'
      && cp.partidas === fila.partidas && cp.n_cotizaciones === 0 && cp.demo === false, `la API la copió: ${cp.id}, ${cp.partidas} partidas heredadas, obra heredada, región 13`);
    const u = new URL(t.navegaciones.at(-1));
    check(u.searchParams.get('licitacion') === cp.id && pedCopia() === 4 + 1, `navega a la copia como crear (${u.search}), tras cuatro intentos`);
    check(JSON.stringify(Cre.cuerpoCopia({ nombre: ' a  b ', region: '05' }, { region: '05' })) === '{"nombre":"a b"}', 'sin cambiar la región, no la manda (se hereda)');
    // su primera visita: la copia existe como novedad, pero es propia y primera: no se cuenta
    await abrirPagina(u.href);
    await hasta(() => h1() === PRIMERA, 6000, 'la copia vacía');
    const nc = await apiDirecta(`/licitaciones/${cp.id}/novedades`);
    check(nc.novedades.some(n => n.tipo === 'licitacion_creada') && vistoDe(cp.id) === nc.hasta && !enEscena(), 'la copia: primera visita, sin contar su creación');
    check(E().textContent.includes(F.itemizadoTxt(cp)), 'la copia trae el itemizado ordenado');
    boton('Borrar esta licitación').click();
    const nNav2 = t.navegaciones.length;
    boton('Sí, borrarla').click();
    await hasta(() => t.navegaciones.length > nNav2, 5000, 'borrar la copia');
    check(!(await apiDirecta('/licitaciones')).some(l => l.id === cp.id), 'la copia se borró');
  // Modo ejemplo: no hay novedades que contar ni se copia; la API del mock lo dice con claridad.
  }

  async function novedadesEnMock() {
    check(!pedidos.some(p => p.endsWith('/novedades')) && !enEscena() && vistoDe(LIC) === null, 'modo ejemplo: no pide novedades, no las cuenta ni anota visitas');
    check(await A.novedades(LIC) === null, 'mock: novedades() da null');
    let e1;
    try { await A.copiarLicitacion(LIC, { nombre: 'Copia' }); } catch (e) { e1 = e; }
    check(e1?.message === 'En modo ejemplo no se pueden copiar licitaciones: para eso hace falta la versión conectada.', `mock: copiarLicitacion avisa («${e1?.message}»)`);
    check(!t.w.document.body.textContent.includes('Copiar esta licitación'), 'modo ejemplo: no se ofrece copiar');
    check($('rep').textContent === '↻ Repetir' && !!t.w.document.querySelector('.top .logo'), 'modo ejemplo: la misma cabecera');
  }
}
