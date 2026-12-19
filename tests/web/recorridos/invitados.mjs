/* A quién le pedí cotización y el plazo (Uni, invitados.js). La línea discreta en Dell y el panel «¿De dónde saca esto
   Uni?»; la escena según GET …/invitados (titular, plazo, una línea por invitado con sus acciones, «Volver →» al final);
   Recordarle (429, red y 409 simulados, el borrador real y Copiar); «Dijo que no va» (500 simulado y de verdad); invitar a
   otro (validaciones, 429, de verdad, repetido); quitar en dos pasos, también a uno que cotizó (queda «sin invitación»);
   cambiar la fecha (campo de texto validado, 422 simulado, PATCH real); cerrar la recepción (500 y de verdad), Dell lo
   dice, volver a abrirla; 409 al subir con la recepción cerrada en otra ventana; vencida; la lista que no llega y
   Reintentar; «Repetir la llegada» deja la demo como al principio. En modo ejemplo la lista y el plazo viven en memoria
   y el recordatorio avisa que necesita la API. */
import fs from 'node:fs';

export default async function invitados(t) {
  const { check, hasta, espera, $, E, h1, boton, muelleBtn, fondo, antes, MOCK, LIC, apiDirecta, pedidos } = t;
  t.esperables(MOCK ? /En modo ejemplo no se redactan recordatorios/
    : /invitados respondió (500|429)|recordatorio respondió 429|declino respondió 500|No logro conectarme|está cerrada: ya no recibe cotizaciones|No me gusta esa fecha|ya cotizó: no hace falta|PATCH \/api\/estudio\/licitaciones\/[^ ]+ respondió 500|Hubo demasiados pedidos seguidos|Algo falló de este lado|El archivo pesa demasiado|No pude hacerlo|No encontré lo que buscaba/);
  await t.arrancar();
  const { A, F, esperado } = t;
  const I = await t.modulo('invitados');
  const HS = structuredClone(esperado.hallazgos);
  const titularDe = h => F.frasesDe(h, HS).titular;
  await t.llegar(HS);

  // ---- ayudantes ----
  const invEsperado = () => MOCK ? A.invitados(LIC) : apiDirecta(`/licitaciones/${LIC}/invitados`);
  const lineas = () => [...E().querySelectorAll('.inv > li')];
  const lineaDe = nombre => lineas().find(li => li.querySelector('b')?.textContent === nombre);
  const botonEn = (el, txt) => [...(el?.querySelectorAll('button') || [])].find(b => b.textContent.trim() === txt);
  const hechoTxt = () => $('iHecho')?.textContent || '';
  const enviarI = form => E().querySelector(`#${form} [type=submit]`).click();
  const lineaDell = () => [...E().querySelectorAll('.dice > .fu')].find(d => d.querySelector('[data-accion=invitados]'));
  const enfocado = el => !!el && t.w.document.activeElement === el;
  const dosD = n => String(n).padStart(2, '0');
  const isoEn = dias => { const d = new Date(Date.now() + dias * 864e5); return `${d.getFullYear()}-${dosD(d.getMonth() + 1)}-${dosD(d.getDate())}`; };
  const campoFecha = iso => iso.slice(0, 10).split('-').reverse().join('-');
  const diaLargo = iso => { const [a, m, d] = iso.slice(0, 10).split('-').map(Number); return new Date(Date.UTC(a, m - 1, d, 12)).toLocaleDateString('es-CL', { day: 'numeric', month: 'long', timeZone: 'UTC' }); };
  const enDell = (msg = 'Dell') => hasta(() => h1().startsWith('Con tu criterio'), 5000, msg);
  const ultimoPatch = () => t.ultima(/^PATCH /)?.enviado ?? null;
  const ACCIONES = ['Recordarle', 'Dijo que no va', 'Quitar'];
  const MQV = 'Montajes Quebrada Verde';   // el invitado que falta en las dos demos de mock/invitados.json y de la API

  /* La escena según la API (o el mock): titular, plazo, una línea por invitado con su estado y sus acciones, y lo de siempre. */
  async function escenaInv(donde) {
    const r = await invEsperado();
    check(h1() === I.titular(r), `${donde}: titular «${h1()}» (esperado «${I.titular(r)}»)`);
    check(E().querySelector('.dice > p')?.textContent === I.plazoTxt(r), `${donde}: plazo «${E().querySelector('.dice > p')?.textContent}»`);
    check(E().querySelector('.cod')?.textContent === `A quién le pedí cotización · ${esperado.lic.nombre} · ${esperado.lic.obra}`, `${donde}: rótulo «${E().querySelector('.cod')?.textContent}»`);
    const ls = lineas();
    check(ls.length === r.invitados.length && r.invitados.every((i, k) => ls[k].querySelector('b').textContent === i.nombre), `${donde}: una línea por invitado (${ls.length} de ${r.invitados.length})`);
    const abierta = I.recibe(r);
    for (const i of r.invitados) {
      const li = lineaDe(i.nombre), b = [...li.querySelectorAll('button')].map(x => x.textContent.trim()).filter(x => ACCIONES.includes(x));
      const quiere = i.estado === 'invitado' ? [...(abierta ? ['Recordarle'] : []), 'Dijo que no va', 'Quitar'] : ['Quitar'];
      const p = li.querySelector('p').textContent;
      const dice = i.estado === 'invitado' ? p.startsWith('Todavía no cotiza.') : i.estado === 'cotizó' ? /^(Ya cotizó\.|Cotizó, como )/.test(p) : p.startsWith('Dijo que no va');
      check(li.querySelector('.confirma') || (b.join('|') === quiere.join('|') && dice), `${donde}: ${i.nombre} (${i.estado}): «${p}» con ${b.join(', ')}`);
    }
    check(!!E().querySelector('[data-accion=inv-invitar], #iInvForm') === abierta, `${donde}: «Invitar a otro» solo si recibe (${r.estado})`);
    const si = I.sinInvitacion(r.cotizaron_sin_invitacion);
    check(!si || [...E().querySelectorAll('.dice > p')].some(p => p.textContent === si), `${donde}: quién cotizó sin invitación («${si}»)`);
    const ult = E().querySelector('.dice').lastElementChild;
    check(ult.matches('.acc') && ult.textContent === 'Volver →', `${donde}: «Volver →» al final de la escena`);
    check(!t.w.document.querySelector('select, dialog, table, input[type=date], input:not([type=text]):not([type=file])'), `${donde}: sin <select>, <dialog>, tablas ni controles del navegador`);
    check(fondo() === '#FFE1D7' && muelleBtn('uni').getAttribute('aria-current') === 'true', `${donde}: escena de Uni`);
    return r;
  }

  const css = fs.readFileSync(t.WEB + 'css/app.css', 'utf8');
  check(!/\.inv[^{]*\{[^}]*sticky/.test(css) && !/#i[A-Z][^{]*\{[^}]*sticky/.test(css), 'invitados: nada pegado con sticky');

  if (MOCK) {
    // Modo ejemplo: la lista y el plazo viven en memoria; el recordatorio avisa que necesita la API.
    muelleBtn('dell').click();
    await enDell('Dell (ejemplo)');
    check(lineaDell()?.textContent === 'Falta una cotización y cierra en 7 días. Ver a quién le pedí', `ejemplo, Dell: «${lineaDell()?.textContent}»`);
    botonEn(lineaDell(), 'Ver a quién le pedí').click();
    await hasta(() => lineas().length, 4000, 'invitados (ejemplo)');
    let r = await escenaInv('ejemplo');
    check(h1() === `Invitaste a seis. Cinco ya cotizaron. Falta ${MQV}.` && r.dias_para_cierre === 7, `ejemplo: «${h1()}» (${E().querySelector('.dice > p').textContent})`);
    check(!pedidos.some(p => p.includes('/api/')), 'ejemplo: no llama a la API');
    botonEn(lineaDe(MQV), 'Recordarle').click();
    await hasta(() => lineaDe(MQV).querySelector('.consulta[role=alert]'), 3000, 'recordatorio (ejemplo)');
    check(lineaDe(MQV).querySelector('.consulta p').textContent === 'No pude redactar el recordatorio. En modo ejemplo no se redactan recordatorios: para eso hace falta la versión conectada.', 'ejemplo: el recordatorio avisa que necesita la API');
    botonEn(lineaDe(MQV), 'Dijo que no va').click();
    await hasta(() => hechoTxt() === `Anoté que ${MQV} no va.`, 3000, 'declino (ejemplo)');
    boton('＋ Invitar a otro').click();
    t.escribir('iNombre', 'Otra Constructora'); enviarI('iInvForm');
    await hasta(() => hechoTxt().startsWith('Anoté a Otra'), 3000, 'invitar (ejemplo)');
    r = await escenaInv('ejemplo, tras declinar e invitar');
    check(h1() === 'Invitaste a siete. Cinco ya cotizaron. Uno dijo que no va. Falta Otra Constructora.', `ejemplo: «${h1()}»`);
    botonEn(lineaDe('Otra Constructora'), 'Quitar').click(); botonEn(lineaDe('Otra Constructora'), 'Sí, quitarlo').click();
    await hasta(() => !lineaDe('Otra Constructora'), 3000, 'quitar (ejemplo)');
    boton('Cambiar la fecha').click();
    t.escribir('iFecha', campoFecha(isoEn(3))); enviarI('iPlazoForm');
    await hasta(() => hechoTxt().startsWith('Listo: la fecha'), 3000, 'fecha (ejemplo)');
    check(hechoTxt() === I.hecho.fecha({ fecha_cierre: `${isoEn(3)}T18:00:00-03:00`, estado: 'abierta' }) && hechoTxt().includes(String(Number(isoEn(3).slice(8, 10)))), `ejemplo, fecha: «${hechoTxt()}»`);
    boton('Cerrar la recepción').click();
    await hasta(() => hechoTxt() === I.hecho.cerrar(), 3000, 'cerrar (ejemplo)');
    check($('sumar').hidden && (await A.getLicitacion(LIC)).estado === 'cerrada', 'ejemplo: cerrada, sin «＋ Sumar»');
    boton('Volver a abrirla').click();
    await hasta(() => hechoTxt() === 'Volví a abrir la recepción.', 3000, 'reabrir (ejemplo)');
    check(!$('sumar').hidden, 'ejemplo: reabierta');
    $('rep').click();
    await hasta(() => h1() === titularDe(HS[0]), 10000, 'tras repetir (ejemplo)');
    const rf = await A.invitados(LIC);
    check(rf.resumen.total === 6 && rf.faltan.join() === MQV && rf.estado === 'abierta' && rf.dias_para_cierre === 7, 'ejemplo: Repetir la llegada deja la lista como al principio');
    return;
  }

  const lic0 = await apiDirecta(`/licitaciones/${LIC}`);
  check(lic0.estado === 'abierta' && lic0.dias_para_cierre === 7 && lic0.invitados_pendientes === 1, `la demo parte abierta, cierra en 7 días y falta uno (${lic0.estado}, ${lic0.dias_para_cierre}, ${lic0.invitados_pendientes})`);
  const am = await apiDirecta('/licitaciones/alto-maule-electricas/invitados');
  check(I.titular(am).endsWith('Falta Lumen Andes Eléctrica.') && am.dias_para_cierre === 7, `alto-maule: «${I.titular(am)}»`);
  const nInv = () => pedidos.filter(p => p === `GET /api/estudio/licitaciones/${LIC}/invitados`).length;

  // Dell: la línea discreta, bajo el resumen y antes del ranking
  muelleBtn('dell').click();
  await enDell();
  let ld = lineaDell();
  check(ld?.textContent === 'Falta una cotización y cierra en 7 días. Ver a quién le pedí', `Dell: «${ld?.textContent}»`);
  check(antes(E().querySelector('.dice h1'), ld) && antes(ld, E().querySelector('.rk')), 'Dell: la línea va bajo el resumen, antes del ranking');

  // el panel de Uni: cómo va y la entrada
  muelleBtn('uni').click(); await espera(30);
  const volverA = h1();
  E().querySelector('[data-accion=como]').click();
  const pan = $('invPanel');
  check(pan?.textContent === 'A quién le pediste cotizaciónFalta una cotización y cierra en 7 días. Ver a quién le pedí', `panel de Uni: «${pan?.textContent}»`);
  let n0 = nInv();
  botonEn(pan, 'Ver a quién le pedí').click();
  check(h1() === 'Déjame ver a quién le pediste cotización.' && muelleBtn('uni').getAttribute('aria-current') === 'true', `mientras carga: «${h1()}»`);
  await hasta(() => lineas().length, 4000, 'la lista de invitados');
  check(nInv() === n0 + 1, 'pide GET …/invitados una vez');
  check(enfocado($('iT')), 'el foco queda en el titular');
  let r = await escenaInv('al entrar');
  const r0 = r;
  check(h1() === `Invitaste a seis. Cinco ya cotizaron. Falta ${MQV}.`, `el resumen en palabras: «${h1()}»`);
  check(E().querySelector('.dice > p').textContent === `Cierra en 7 días (el ${diaLargo(r.fecha_cierre)}).`, `el plazo: «${E().querySelector('.dice > p').textContent}»`);
  check(!!$('invPanel') && !botonEn($('invPanel'), 'Ver a quién le pedí'), 'en la escena, el panel de Uni no se ofrece a sí mismo');
  check(!$('sumar').hidden, 'abierta: se puede sumar una cotización');

  // Recordarle: errores simulados y después el borrador real
  const mqv = r.invitados.find(i => i.estado === 'invitado');
  check(mqv?.nombre === MQV, `el que falta es ${MQV}`);
  check(lineaDe(mqv.nombre).querySelector('p').textContent === 'Todavía no cotiza.' && lineaDe(mqv.nombre).querySelector('small')?.textContent === mqv.contacto, `el que falta: «Todavía no cotiza.» y su contacto (${mqv.contacto})`);
  for (const [f, txt] of [[{ status: 429, texto: 'Too Many Requests' }, 'Hiciste demasiados cambios seguidos. Espera un minuto y vuelve a intentarlo.'],
    [{ red: true }, 'No logro conectarme: revisa tu conexión a internet y vuelve a intentarlo.'],
    [{ status: 409, cuerpo: { detail: `${mqv.nombre} ya cotizó: no hace falta recordarle.` } }, `${mqv.nombre} ya cotizó: no hace falta recordarle.`]]) {
    t.falla(/^POST .*\/recordatorio$/, f);
    n0 = nInv();
    botonEn(lineaDe(mqv.nombre), 'Recordarle').click();
    await hasta(() => lineaDe(mqv.nombre)?.querySelector('.consulta[role=alert]'), 3000, `recordatorio ${f.status || 'red'}`);
    const al = lineaDe(mqv.nombre).querySelector('.consulta[role=alert]');
    check(al.querySelector('p').textContent === `No pude redactar el recordatorio. ${txt}`, `recordatorio ${f.status || 'sin red'}: «${al.querySelector('p').textContent}»`);
    check(enfocado(botonEn(al, 'Cerrar')), `recordatorio ${f.status || 'sin red'}: el foco en «Cerrar»`);
    if (f.status === 409) check(nInv() === n0 + 1, '409: vuelve a mirar la lista');
    botonEn(al, 'Cerrar').click();
    check(!lineaDe(mqv.nombre).querySelector('.consulta') && enfocado(botonEn(lineaDe(mqv.nombre), 'Recordarle')), 'Cerrar quita el aviso y vuelve a «Recordarle»');
  }
  botonEn(lineaDe(mqv.nombre), 'Recordarle').click();
  check(lineaDe(mqv.nombre).textContent.includes('Redactando el recordatorio…') && botonEn(lineaDe(mqv.nombre), 'Recordarle').disabled, 'mientras redacta: lo dice y no se pide dos veces');
  await hasta(() => $('iBorrador'), 20000, 'el borrador del recordatorio');
  const rec = t.ultima(/\/recordatorio$/), d = rec?.cuerpo || {};
  check(rec?.status === 200 && d.enviado === false && d.oferente === mqv.nombre, `la API redactó el borrador sin enviarlo (${d.generado_por})`);
  const bor = $('iBorrador'), dds = bor.querySelectorAll('dd');
  check(dds[0].textContent === `${d.oferente} · ${d.para}` && dds[1].textContent === d.asunto && bor.querySelector('.consulta-c').textContent === d.cuerpo, 'el borrador: para, asunto y cuerpo, tal como los redactó la API');
  check(bor.querySelector('.consulta-t').textContent === 'Borrador del recordatorio. NextBrick no envía nada: lo revisas, lo copias y lo mandas tú.', 'el borrador dice que NextBrick no envía nada');
  check(lineaDe(mqv.nombre).contains(bor) && enfocado(bor), 'el borrador queda en la línea del invitado, con el foco');
  check(/^Todavía no cotiza\. Ya te redacté un recordatorio \(hoy, \d\d:\d\d\)\.$/.test(lineaDe(mqv.nombre).querySelector('p').textContent), `la línea anota el recordatorio: «${lineaDe(mqv.nombre).querySelector('p').textContent}»`);
  t.copiado = null;
  botonEn(bor, 'Copiar').click(); await espera(20);
  check(t.copiado === `Para: ${d.oferente} <${d.para}>\nAsunto: ${d.asunto}\n\n${d.cuerpo}` && $('iCopiado').textContent === 'Copiado.', 'Copiar: para, asunto y cuerpo al portapapeles');
  check((await invEsperado()).invitados.find(i => i.id === mqv.id).recordatorios === 1, 'la API anotó un recordatorio');
  botonEn(bor, 'Cerrar').click();
  check(!$('iBorrador') && enfocado(botonEn(lineaDe(mqv.nombre), 'Recordarle')), 'Cerrar el borrador vuelve a «Recordarle»');

  // Dijo que no va: un 500 simulado y después de verdad
  t.falla(/^POST .*\/declino$/, { status: 500, texto: 'Internal Server Error' });
  botonEn(lineaDe(mqv.nombre), 'Dijo que no va').click();
  check(E().querySelectorAll('.inv button:disabled').length === E().querySelectorAll('.inv button').length && $('iInvitar').disabled, 'mientras guarda, las acciones quedan quietas');
  await hasta(() => lineaDe(mqv.nombre).querySelector('.aviso'), 3000, 'declino 500');
  check(lineaDe(mqv.nombre).querySelector('.aviso').textContent === 'Algo falló de este lado y no alcancé a terminar. Vuelve a intentarlo en un momento.' && enfocado(botonEn(lineaDe(mqv.nombre), 'Dijo que no va')), 'declino 500: aviso en su línea, foco en el botón');
  botonEn(lineaDe(mqv.nombre), 'Dijo que no va').click();
  await hasta(() => hechoTxt() === `Anoté que ${mqv.nombre} no va.`, 4000, 'declino');
  r = await escenaInv('tras «Dijo que no va»');
  check(h1() === 'Invitaste a seis. Cinco ya cotizaron. Uno dijo que no va.' && enfocado($('iT')), `tras declinar: «${h1()}», foco en el titular`);
  check(r.invitados.find(i => i.id === mqv.id).estado === 'declinó', 'la API anotó que declinó');
  check($('invPanel')?.textContent === 'A quién le pediste cotizaciónNo falta nadie por cotizar y cierra en 7 días.', `el panel de Uni se pone al día: «${$('invPanel')?.textContent}»`);

  // Invitar a otro: validación, 429 simulado, de verdad y repetido
  const NUEVO = 'Constructora Prueba Web', CONTACTO = 'compras@prueba.example';
  boton('＋ Invitar a otro').click();
  check(!!$('iInvForm') && enfocado($('iNombre')), 'Invitar a otro abre el formulario, con el foco en el nombre');
  check(E().querySelector('label[for=iNombre]')?.textContent === 'Empresa que invitas' && E().querySelector('label[for=iContacto]')?.textContent === 'Cómo contactarla (opcional)' && $('iNombre').type === 'text', 'campos con etiqueta visible');
  enviarI('iInvForm');
  check($('i-nombre-aviso')?.textContent === 'Escribe el nombre de la empresa que invitas.' && $('iNombre').getAttribute('aria-invalid') === 'true' && enfocado($('iNombre')), 'vacío: aviso junto al nombre, foco ahí');
  t.escribir('iNombre', 'X');
  check(!$('i-nombre-aviso') && !$('iNombre').hasAttribute('aria-invalid'), 'escribir quita el aviso');
  enviarI('iInvForm');
  check($('i-nombre-aviso')?.textContent === 'El nombre tiene que tener al menos 2 letras.', 'una letra: aviso');
  t.escribir('iNombre', `  ${NUEVO}  `); t.escribir('iContacto', CONTACTO);
  t.falla(/^POST .*\/invitados$/, { status: 429, texto: 'Too Many Requests' });
  enviarI('iInvForm');
  await hasta(() => $('i-envio-aviso'), 3000, 'invitar 429');
  check($('i-envio-aviso').textContent === 'Hiciste demasiados cambios seguidos. Espera un minuto y vuelve a intentarlo.' && $('iNombre').value === `  ${NUEVO}  ` && $('iContacto').value === CONTACTO, 'invitar 429: aviso y lo escrito se conserva');
  check(enfocado(E().querySelector('#iInvForm [type=submit]')), 'invitar 429: foco en «Invitar»');
  enviarI('iInvForm');
  await hasta(() => hechoTxt().startsWith('Anoté a'), 4000, 'invitar');
  check(hechoTxt() === `Anoté a ${NUEVO}. Cuando llegue su cotización, lo marco solo.` && !$('iInvForm') && enfocado($('iInvitar')), `invitar: «${hechoTxt()}», el formulario se cierra`);
  r = await escenaInv('tras invitar');
  check(h1() === `Invitaste a siete. Cinco ya cotizaron. Uno dijo que no va. Falta ${NUEVO}.`, `tras invitar: «${h1()}»`);
  check(r.invitados.find(i => i.nombre === NUEVO)?.contacto === CONTACTO && lineaDe(NUEVO).querySelector('small')?.textContent === CONTACTO, 'la API guardó el nombre limpio y el contacto');
  boton('＋ Invitar a otro').click();
  t.escribir('iNombre', NUEVO.toUpperCase());
  enviarI('iInvForm');
  await hasta(() => $('i-nombre-aviso'), 4000, 'repetido');
  check($('i-nombre-aviso').textContent === `${NUEVO.toUpperCase()} ya estaba en la lista.` && (await invEsperado()).resumen.total === 7, 'repetido: lo dice y no se duplica');
  boton('Cancelar').click();
  check(!$('iInvForm') && enfocado($('iInvitar')), 'Cancelar cierra el formulario');

  // Quitar, en dos pasos; también a uno que cotizó: queda «sin invitación»
  botonEn(lineaDe(NUEVO), 'Quitar').click();
  check(lineaDe(NUEVO).querySelector('.confirma p')?.textContent === `¿Saco a ${NUEVO} de los invitados?` && enfocado(botonEn(lineaDe(NUEVO), 'No')), 'Quitar pregunta en su línea, con el foco en «No»');
  botonEn(lineaDe(NUEVO), 'No').click();
  check(!lineaDe(NUEVO).querySelector('.confirma') && enfocado(botonEn(lineaDe(NUEVO), 'Quitar')), '«No» lo deja');
  botonEn(lineaDe(NUEVO), 'Quitar').click();
  botonEn(lineaDe(NUEVO), 'Sí, quitarlo').click();
  await hasta(() => hechoTxt() === `Saqué a ${NUEVO} de los invitados.`, 4000, 'quitar');
  r = await escenaInv('tras quitar');
  check(!lineaDe(NUEVO) && !r.invitados.some(i => i.nombre === NUEVO), 'la API lo quitó');
  const cot = r.invitados.filter(i => i.estado === 'cotizó').at(-1);
  botonEn(lineaDe(cot.nombre), 'Quitar').click();
  check(lineaDe(cot.nombre).querySelector('.confirma p').textContent === `¿Saco a ${cot.nombre} de los invitados? Su cotización sigue en la licitación.`, 'a uno que cotizó: su cotización sigue');
  botonEn(lineaDe(cot.nombre), 'Sí, quitarlo').click();
  await hasta(() => hechoTxt() === `Saqué a ${cot.nombre} de los invitados.`, 4000, 'quitar a uno que cotizó');
  r = await escenaInv('cotizó sin invitación');
  check(r.cotizaron_sin_invitacion.includes(cot.oferente_cotizacion) && [...E().querySelectorAll('.dice > p')].some(p => p.textContent === `También cotizó ${cot.oferente_cotizacion}, sin que lo invitaras.`), `cotizó sin invitación: «También cotizó ${cot.oferente_cotizacion}, sin que lo invitaras.»`);

  // El plazo: cambiar la fecha (campo de texto validado)
  boton('Cambiar la fecha').click();
  check(enfocado($('iFecha')) && $('iFecha').value === campoFecha(r.fecha_cierre) && $('iFecha').type === 'text' && $('iFecha').getAttribute('inputmode') === 'numeric', `la fecha parte con la que tiene (${$('iFecha').value}), campo de texto numérico`);
  check($('iFechaTxt').textContent === I.fechaEnPalabras($('iFecha').value) && $('iFechaTxt').textContent.startsWith('Cierra el '), `bajo el campo, en palabras: «${$('iFechaTxt').textContent}»`);
  t.escribir('iFecha', '31-02-2026');
  check($('iFechaTxt').textContent === '', 'una fecha que no existe no se dice');
  enviarI('iPlazoForm');
  check($('i-fecha-aviso')?.textContent === 'Escribe la fecha como día-mes-año, por ejemplo 26-12-2026.' && enfocado($('iFecha')), 'fecha inválida: aviso y foco');
  t.escribir('iFecha', '01-01-2020'); enviarI('iPlazoForm');
  check($('i-fecha-aviso')?.textContent === 'Esa fecha ya pasó. Si ya no quieres recibir cotizaciones, cierra la recepción.', 'fecha pasada: aviso');
  const en2 = isoEn(2);
  t.escribir('iFecha', campoFecha(en2));
  t.falla(new RegExp(`^PATCH /api/estudio/licitaciones/${LIC}$`), { status: 422, cuerpo: { detail: 'No me gusta esa fecha' } });
  enviarI('iPlazoForm');
  await hasta(() => $('i-fecha-aviso'), 3000, 'PATCH 422');
  check($('i-fecha-aviso').textContent === 'No me gusta esa fecha.' && $('iFecha').value === campoFecha(en2), 'PATCH 422: el detail junto a la fecha');
  enviarI('iPlazoForm');
  await hasta(() => hechoTxt().startsWith('Listo: la fecha'), 4000, 'cambiar la fecha');
  let l = await apiDirecta(`/licitaciones/${LIC}`);
  check(JSON.stringify(ultimoPatch()) === JSON.stringify({ fecha_cierre: en2 }) && l.fecha_cierre.startsWith(`${en2}T18:00`) && l.dias_para_cierre === 2, `PATCH {fecha_cierre: '${en2}'}: la API cierra el ${l.fecha_cierre}`);
  check(hechoTxt() === I.hecho.fecha(l) && hechoTxt().includes(String(Number(en2.slice(8, 10)))) && !$('iPlazoForm') && enfocado($('iCambiar')), `nueva fecha: «${hechoTxt()}»`);
  await escenaInv('tras cambiar la fecha');

  // Cerrar la recepción (un 500 simulado y de verdad): sin «＋ Sumar», sin invitar; Dell lo dice
  t.falla(new RegExp(`^PATCH /api/estudio/licitaciones/${LIC}$`), { status: 500, texto: 'Internal Server Error' });
  boton('Cerrar la recepción').click();
  await hasta(() => E().querySelector('#iDice > .aviso'), 3000, 'cerrar 500');
  check(E().querySelector('#iDice > .aviso').textContent === 'Algo falló de este lado y no alcancé a terminar. Vuelve a intentarlo en un momento.' && enfocado(boton('Cerrar la recepción')), 'cerrar 500: aviso en el plazo');
  boton('Cerrar la recepción').click();
  await hasta(() => hechoTxt() === I.hecho.cerrar(), 4000, 'cerrar');
  l = await apiDirecta(`/licitaciones/${LIC}`);
  check(l.estado === 'cerrada' && JSON.stringify(ultimoPatch()) === JSON.stringify({ estado: 'cerrada' }), 'la API quedó cerrada');
  check($('sumar').hidden, 'cerrada: la cabecera ya no ofrece sumar una cotización');
  check(!$('iInvitar') && enfocado(boton('Volver a abrirla')), 'cerrada: no se invita a nadie más; foco en «Volver a abrirla»');
  await escenaInv('cerrada');
  boton('Volver →').click();
  check(h1() === volverA, '«Volver →» vuelve a donde estaba');
  muelleBtn('dell').click();
  await enDell('Dell, cerrada');
  ld = lineaDell();
  check(ld?.textContent === 'Cerraste la recepción: no recibo más cotizaciones. Ver a quién le pedí', `Dell, cerrada: «${ld?.textContent}»`);
  botonEn(ld, 'Ver a quién le pedí').click();
  await hasta(() => lineas().length, 4000, 'invitados desde Dell');
  boton('Volver a abrirla').click();
  await hasta(() => hechoTxt() === 'Volví a abrir la recepción.', 4000, 'reabrir');
  check(!$('sumar').hidden && (await apiDirecta(`/licitaciones/${LIC}`)).estado === 'abierta' && enfocado(boton('Cerrar la recepción')), 'reabierta: vuelve «＋ Sumar»');

  // Otra ventana cierra la recepción mientras se sube una: la API responde 409 y Uni lo explica
  $('sumar').click();
  t.escribir('sOferente', 'Oferente 409');
  t.elegirArchivo('sArchivo', t.archivo('cotizacion-ejemplo.csv'));
  await apiDirecta(`/licitaciones/${LIC}`, 'PATCH', { estado: 'cerrada' });
  E().querySelector('#sForm [type=submit]').click();
  await hasta(() => $('s-envio-aviso'), 15000, '409 al subir');
  const sub = t.ultima(/\/cotizaciones$/);
  check(sub?.status === 409, `la API rechazó la subida (${sub?.status})`);
  check($('s-envio-aviso').textContent === I.rechazoSubida({ estado: 'cerrada' }), `409: «${$('s-envio-aviso').textContent}»`);
  check($('sumar').hidden && (await apiDirecta(`/licitaciones/${LIC}`)).n_cotizaciones === lic0.n_cotizaciones, '409: la cabecera deja de ofrecer sumar y no se sumó nada');
  check(!E().querySelector('#sForm [type=submit]') && !boton('Volver sin subir') && enfocado(boton('Volver a donde estaba')), '409: no ofrece reintentar; solo «Volver a donde estaba», con el foco');
  boton('Volver a donde estaba').click();
  await hasta(() => lineas().length && hechoTxt() === '', 4000, 'invitados de nuevo');
  check(E().querySelector('.dice > p').textContent === I.plazoTxt({ estado: 'cerrada' }), 'al volver, la escena se lee de nuevo: cerrada');

  // Vencida: pasó la fecha y nadie la cerró (todavía recibe)
  await apiDirecta(`/licitaciones/${LIC}`, 'PATCH', { estado: 'abierta', fecha_cierre: isoEn(-1) });
  boton('Volver →').click();
  muelleBtn('dell').click();
  await enDell('Dell, vencida');
  botonEn(lineaDell(), 'Ver a quién le pedí').click();
  await hasta(() => lineas().length, 4000, 'invitados, vencida');
  r = await escenaInv('vencida');
  check(r.estado === 'vencida' && E().querySelector('.dice > p').textContent === `El plazo venció el ${diaLargo(isoEn(-1))}, pero la recepción sigue abierta: si llega otra cotización, la recibo igual.`, `vencida en palabras: «${E().querySelector('.dice > p').textContent}»`);
  check(!$('sumar').hidden && !!boton('Cerrar la recepción'), 'vencida: todavía se puede sumar y cerrar');
  boton('Volver →').click();
  await enDell('Dell tras vencida');
  check(lineaDell()?.textContent === 'El plazo ya venció. Ver a quién le pedí', `Dell, vencida: «${lineaDell()?.textContent}»`);

  // La lista no llega: la escena lo dice y Reintentar la pide de nuevo
  t.falla(/^GET .*\/invitados$/, { red: true });
  botonEn(lineaDell(), 'Ver a quién le pedí').click();
  await hasta(() => h1() === 'No pude revisar a quién invitaste.', 3000, 'error al cargar');
  check(E().querySelector('[role=alert]').textContent === 'No logro conectarme: revisa tu conexión a internet y vuelve a intentarlo.' && !!boton('Reintentar'), 'sin red: el error y «Reintentar»');
  boton('Reintentar').click();
  await hasta(() => lineas().length, 4000, 'tras Reintentar');
  boton('Volver →').click();
  await enDell('Dell tras Reintentar').catch(() => {});
  check(h1().startsWith('Con tu criterio'), `tras Reintentar, «Volver →» sigue llevando a Dell («${h1()}»)`);

  // Repetir la llegada deja la demo como al principio (POST …/reiniciar borra invitados, recordatorios, fecha y estado)
  $('rep').click();
  await hasta(() => h1() === titularDe(HS[0]), 10000, 'tras repetir');
  const rf = await apiDirecta(`/licitaciones/${LIC}/invitados`);
  check(rf.resumen.total === 6 && rf.faltan.join() === MQV && rf.estado === 'abierta' && rf.dias_para_cierre === 7 && !$('sumar').hidden, 'Repetir la llegada deja la demo como al principio');
  check(rf.invitados.every(i => !i.recordatorios && !i.declino) && JSON.stringify(rf.invitados.map(i => i.nombre)) === JSON.stringify(r0.invitados.map(i => i.nombre)) && rf.fecha_cierre === r0.fecha_cierre, 'tras repetir: los mismos invitados, sin recordatorios ni declinaciones, y la fecha de cierre de la demo');
  const am1 = await apiDirecta('/licitaciones/alto-maule-electricas/invitados');
  check(JSON.stringify(am1) === JSON.stringify(am), 'Eléctricas: sus invitados y su plazo no se tocaron');
}
