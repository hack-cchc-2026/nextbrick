/* La ronda de mejor oferta (rondas.js), con Dell antes de adjudicar: la invitación después del ranking y antes de
   Adjudicar; las rondas se vuelven a pedir al entrar a Dell, no al cambiar de criterio; el formulario propone a los tres
   primeros del criterio a la vista, se quitan con un toque (sin nadie avisa), la fecha límite con el selector propio (clic
   y teclado); errores (400 de fecha, 429, red); abrirla de verdad (lo que se manda), el borrador para copiar, la ronda
   abierta en Dell y «Ver la solicitud»; la v2 de Instala Sur cuenta para la ronda; cerrarla con un 500 y, mientras, otra
   ventana la cierra (409 real: se cuenta lo guardado); una ronda sin respuestas; si fallan las rondas, Dell no ofrece nada;
   adjudicada, tampoco. Reiniciar borra las rondas. Las frases puras van en los dos modos; en modo ejemplo no hay rondas
   y lo que escribe avisa que necesita la API. Hace una subida real (datos/versiones-instala-sur-v2.xlsx). */
import fs from 'node:fs';

export default async function ronda(t) {
  const { check, hasta, espera, $, E, h1, boton, muelleBtn, antes, MOCK, BASE, LIC, apiDirecta, pedidos } = t;
  const IS_V2 = fs.readFileSync(new URL('../datos/versiones-instala-sur-v2.xlsx', import.meta.url));
  const OFERENTE_V2 = 'Instala Sur';   // de quién es la planilla
  t.esperables(/La fecha límite \d{4}-\d\d-\d\d ya pasó|\/rondas respondió 429|No logro conectarme|\/rondas\/\d+\/cerrar respondió 500|Hubo demasiados pedidos seguidos|Algo falló de este lado|El archivo pesa demasiado|No pude hacerlo|No encontré lo que buscaba/);
  await t.arrancar();
  const { F, A, esperado } = t;
  const R = await t.modulo('rondas');
  const HS = structuredClone(esperado.hallazgos);
  const hoyIso = () => R.iso(new Date());
  const rondaP = () => $('rondaP')?.textContent.replace(/\s+/g, ' ').trim() || '';
  const ladoNom = () => E().querySelector('.lado .nom')?.textContent;
  const nRondas = metodo => pedidos.filter(p => p.startsWith(metodo + ' ') && /\/rondas$/.test(p)).length;
  const aDell = async (conRonda = true) => { muelleBtn('dell').click(); await hasta(() => h1().startsWith('Con tu criterio') && (!conRonda || $('rondaP')), 8000, 'Dell'); };
  const primeraVisita = url => { t.almacen.removeItem(`nextbrick.visto.${LIC}`); return t.abrirPagina(url); };

  frasesRonda(t, R);
  await t.llegar(HS);

  if (MOCK) {
    await aDell(false); await espera(80);
    check(rondaP() === '' && !boton('Pedirles una mejor oferta'), 'modo ejemplo: Dell no ofrece ronda');
    check(await A.rondas(LIC) === null, 'modo ejemplo: rondas() da null');
    for (const [fn, msg] of [[() => A.abrirRonda(LIC, { fecha_limite: '2026-12-22' }), 'En modo ejemplo no se pueden abrir rondas de mejor oferta: para eso hace falta la versión conectada.'],
      [() => A.cerrarRonda(LIC, 1), 'En modo ejemplo no se pueden cerrar rondas de mejor oferta: para eso hace falta la versión conectada.']]) {
      let e1; try { await fn(); } catch (e) { e1 = e; }
      check(e1?.message === msg, `modo ejemplo: «${msg}»`);
    }
    check(!pedidos.some(p => /\/rondas/.test(p)), 'modo ejemplo: no pide nada de rondas');
    return;
  }

  const URL_LIC = `${BASE}?licitacion=${LIC}`;
  const lic0 = await apiDirecta(`/licitaciones/${LIC}`);
  const nom = Object.fromEntries(lic0.cotizaciones.map(c => [c.oferente, c.oferente_corto || c.oferente]));
  const ranking = async p => (await apiDirecta(`/licitaciones/${LIC}/ranking?preset=${p}`)).oferentes.sort((a, b) => a.posicion - b.posicion);
  const rk = await ranking('equilibrado'), top = rk.slice(0, 3);
  check((await apiDirecta(`/licitaciones/${LIC}/rondas`)).length === 0, 'la demo parte sin rondas');

  // Dell: la invitación, al final antes de Adjudicar; las rondas se piden al entrar, no al cambiar de criterio
  await aDell();
  await hasta(() => rondaP(), 5000, 'Dell: rondas');
  check(rondaP() === `${F.rondaInvitacion(3)} Pedirles una mejor oferta`, `Dell: invita a la ronda («${rondaP()}»)`);
  check(antes($('rondaP'), $('aQuien')) && antes(E().querySelector('.rk'), $('rondaP')), 'Dell: la ronda va después del ranking y antes de Adjudicar');
  check(!/\.ronda[^{]*\{[^}]*sticky/.test(fs.readFileSync(t.WEB + 'css/app.css', 'utf8')), 'CSS: la ronda sin position:sticky');
  muelleBtn('uni').click(); await espera(30);
  const nR1 = nRondas('GET');
  await aDell(); await espera(80);
  check(nRondas('GET') === nR1 + 1, 'Dell de nuevo: las rondas se vuelven a pedir');
  E().querySelector('[data-accion=preset][data-p=precio]').click();
  await hasta(() => E().querySelector('[data-accion=preset][data-p=precio]')?.getAttribute('aria-pressed') === 'true' && $('rondaP'), 5000, 'Dell con precio');
  check(nRondas('GET') === nR1 + 1 && rondaP().startsWith(F.rondaInvitacion(3)), 'cambiar de criterio no vuelve a pedir las rondas y la invitación sigue');
  const rkP = await ranking('precio');

  // el formulario: propone el top 3 del criterio a la vista (precio)
  boton('Pedirles una mejor oferta').click();
  await hasta(() => $('mForm'), 3000, 'formulario de la ronda');
  check(h1() === 'Les pido una mejor oferta a los que van adelante.' && ladoNom() === 'Dell' && t.w.document.activeElement === E().querySelector('h1'), 'ronda: la pide Dell, con el foco en el titular');
  check(E().querySelector('.dice>p').textContent.includes('Con el criterio precio'), 'ronda: dice con qué criterio eligió a los primeros');
  const qs = () => [...E().querySelectorAll('[data-accion=ronda-quien]')];
  check(qs().map(b => b.textContent).join('|') === rkP.slice(0, 3).map(o => `${o.posicion}.º ${o.oferente_corto}`).join('|') && qs().every(b => b.getAttribute('aria-pressed') === 'true'),
    `ronda: propone a los 3 primeros con precio (${qs().map(b => b.textContent).join(', ')})`);
  t.aria('mFecha', 'Hasta cuándo tienen plazo', R.fechas().map(f => f.valor), R.fechaPropuesta(), 'ronda: fecha límite');
  t.sinNativos('ronda', 'select, dialog, input[type=date], input[type=checkbox], input[type=radio]');
  boton('Volver sin pedir').click();
  await hasta(() => h1().startsWith('Con tu criterio') && rondaP(), 5000, 'Volver sin pedir');
  check(nRondas('POST') === 0, 'Volver sin pedir: no abre nada');
  E().querySelector('[data-accion=preset][data-p=equilibrado]').click();
  await hasta(() => E().querySelector('[data-accion=preset][data-p=equilibrado]')?.getAttribute('aria-pressed') === 'true' && $('rondaP'), 5000, 'Dell equilibrado');
  boton('Pedirles una mejor oferta').click();
  await hasta(() => $('mForm'), 3000, 'formulario de la ronda (equilibrado)');
  check(qs().map(b => b.textContent).join('|') === top.map(o => `${o.posicion}.º ${o.oferente_corto}`).join('|'), 'ronda: con equilibrado, los 3 primeros de equilibrado');

  // quitar a todos: no se puede enviar; se invita al primero y a Instala Sur (el que manda la v2)
  for (let i = 0; i < 3; i++) $(`mQ${i}`).click();   // cada toque repinta el formulario
  check(qs().every(b => b.getAttribute('aria-pressed') === 'false'), 'ronda: tocar quita (aria-pressed false)');
  check(t.w.document.activeElement?.id === 'mQ2', 'ronda: el foco queda en el que se tocó');
  E().querySelector('#mForm [type=submit]').click(); await espera(20);
  check($('m-quienes-aviso')?.textContent === 'Elige al menos a uno: si no, no hay a quién pedirle.' && t.w.document.activeElement?.id === 'mQ0' && nRondas('POST') === 0, 'ronda: sin invitados avisa y no manda nada');
  const iIS = top.findIndex(o => o.oferente === OFERENTE_V2);
  if (!check(iIS >= 0, `${OFERENTE_V2} está entre los tres primeros con equilibrado`)) throw new Error(`${OFERENTE_V2} no está entre los primeros`);
  const elegidos = [...new Set([0, iIS])].sort();
  if (elegidos.length === 1) elegidos.push(1);
  elegidos.forEach(i => $(`mQ${i}`).click());
  const invitados = elegidos.map(i => top[i].oferente);
  check(!$('m-quienes-aviso'), 'ronda: al volver a elegir se va el aviso');
  const pressed = [0, 1, 2].map(i => String(elegidos.includes(i))).join();

  // la fecha: otra con el selector, y la propuesta de nuevo con el teclado
  const fechasR = R.fechas();
  t.elegirClic('mFecha', fechasR[6].valor);
  check(t.valorDe('mFecha') === fechasR[6].valor, 'ronda: la fecha se elige con el selector propio');
  t.elegirTeclado('mFecha', R.fechaPropuesta());
  check(t.valorDe('mFecha') === R.fechaPropuesta(), 'ronda: y con el teclado');

  // errores: 400 de fecha (al campo), 429 sin detail, red
  const ABRIR = /^POST \/api\/estudio\/licitaciones\/[^/]+\/rondas$/;
  t.falla(ABRIR, { status: 400, cuerpo: { detail: `La fecha límite ${hoyIso()} ya pasó.` } });
  E().querySelector('#mForm [type=submit]').click();
  await hasta(() => $('m-fecha-aviso'), 3000, 'ronda 400');
  check($('m-fecha-aviso').textContent === `La fecha límite ${hoyIso()} ya pasó.` && t.w.document.activeElement?.id === 'mFecha', '400 de fecha: el aviso bajo la fecha y el foco en ella');
  check(qs().map(b => b.getAttribute('aria-pressed')).join() === pressed && t.valorDe('mFecha') === R.fechaPropuesta(), 'tras el error, lo elegido sigue');
  t.falla(ABRIR, { status: 429, texto: '' });
  E().querySelector('#mForm [type=submit]').click();
  await hasta(() => $('m-envio-aviso'), 3000, 'ronda 429');
  check($('m-envio-aviso').textContent === 'Se abrieron demasiadas rondas seguidas. Espera un minuto y vuelve a intentarlo.' && t.w.document.activeElement === E().querySelector('#mForm [type=submit]'), '429: aviso para personas, foco en el botón');
  t.falla(ABRIR, { red: true });
  E().querySelector('#mForm [type=submit]').click();
  await hasta(() => $('m-envio-aviso')?.textContent.startsWith('No logro conectarme'), 3000, 'ronda sin red');
  check(true, 'sin red: lo dice');

  // de verdad: lo que se manda, el borrador y la ronda abierta en Dell
  E().querySelector('#mForm [type=submit]').click();
  await hasta(() => h1().startsWith('Listo. La ronda queda abierta'), 15000, 'ronda abierta');
  const mandado = t.ultima(ABRIR).enviado;
  check(JSON.stringify(mandado) === JSON.stringify({ fecha_limite: R.fechaPropuesta(), oferentes: invitados, preset: 'equilibrado' }), `ronda: manda la fecha, los invitados y el criterio (${JSON.stringify(mandado)})`);
  const r1 = (await apiDirecta(`/licitaciones/${LIC}/rondas`)).find(x => x.estado === 'abierta');
  check(r1 && JSON.stringify(r1.oferentes) === JSON.stringify(invitados) && r1.fecha_limite === R.fechaPropuesta(), 'la API la abrió con ellos');
  check(h1() === `Listo. La ronda queda abierta hasta el ${F.diaMes(r1.fecha_limite)}.`, `ronda abierta: «${h1()}»`);
  const dd = [...E().querySelectorAll('.consulta dd')].map(x => x.textContent);
  check(dd[0] === invitados.map(o => nom[o]).join(', ') && dd[1] === r1.solicitud.asunto && E().querySelector('.consulta-c').textContent === r1.solicitud.cuerpo, 'ronda: el borrador con para, asunto y cuerpo de la API');
  check(antes(E().querySelector('.consulta'), boton('Volver a la recomendación →')), 'ronda: «Volver» al final, después del borrador');
  t.copiado = null;
  boton('Copiar').click(); await espera(20);
  check(t.copiado === `Para: ${invitados.join(', ')}\nAsunto: ${r1.solicitud.asunto}\n\n${r1.solicitud.cuerpo}` && $('mCopiado').textContent === 'Copiado.', 'Copiar: el borrador al portapapeles');
  boton('Volver a la recomendación →').click();
  await hasta(() => h1().startsWith('Con tu criterio') && rondaP().startsWith('Hay una'), 5000, 'Dell con la ronda abierta');
  check($('rondaP').querySelector('p').textContent === F.rondaAbierta(r1, nom, hoyIso()) && [...$('rondaP').querySelectorAll('button')].map(b => b.textContent).join('|') === 'Cerrar la ronda|Ver la solicitud',
    `Dell: la ronda abierta («${rondaP()}»)`);
  check(rondaP().startsWith(`Hay una ronda abierta hasta el ${F.diaMes(r1.fecha_limite)}: esperando a dos.`), 'Dell: «esperando a dos»');
  boton('Ver la solicitud').click();
  await hasta(() => h1() === `La ronda está abierta hasta el ${F.diaMes(r1.fecha_limite)}.`, 3000, 'ver la solicitud');
  check(E().querySelector('.consulta-c').textContent === r1.solicitud.cuerpo, 'Ver la solicitud: el mismo borrador');
  boton('Volver a la recomendación →').click();
  await hasta(() => rondaP().startsWith('Hay una'), 5000, 'Dell otra vez');

  // la v2 de Instala Sur, invitada: Uni dice que cuenta para la ronda y Dell, quién respondió
  const IS = top[iIS];
  $('sumar').click(); await hasta(() => $('sForm'), 2000, 'subir v2');
  t.escribir('sOferente', IS.oferente);
  t.elegirArchivo('sArchivo', new File([IS_V2], 'versiones-instala-sur-v2.xlsx', { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }));
  E().querySelector('#sForm [type=submit]').click();
  await hasta(() => E().querySelector('[data-accion=ver-version]'), 90000, 'resultado de la v2');
  const sub = t.ultima(/^POST \/api\/estudio\/licitaciones\/[^/]+\/cotizaciones$/).cuerpo;
  const pV = [...E().querySelectorAll('.dice>p')].map(x => x.textContent);
  check(pV.includes(F.versionSubida(sub, IS.oferente_corto, true)) && F.versionSubida(sub, IS.oferente_corto, true).endsWith('Cuenta para la ronda de mejor oferta.'),
    `subida: «${F.versionSubida(sub, IS.oferente_corto, true)}»`);
  await aDell();
  await hasta(() => rondaP().startsWith('Hay una'), 5000, 'Dell con la respuesta');
  const faltan = invitados.filter(o => o !== IS.oferente).map(o => nom[o]);
  check(rondaP().startsWith(`Hay una ronda abierta hasta el ${F.diaMes(r1.fecha_limite)}: respondió ${nom[IS.oferente]}; falta ${faltan.join(' y ')}.`), `Dell: quién respondió («${rondaP()}»)`);

  // cerrar la ronda: un 500, después otra ventana la cierra (409 real) y se cuenta lo guardado
  const CERRAR = /^POST .*\/rondas\/\d+\/cerrar$/;
  t.falla(CERRAR, { status: 500, texto: '' });
  boton('Cerrar la ronda').click();
  await hasta(() => h1() === 'No pude cerrar la ronda.', 5000, 'cerrar 500');
  check(ladoNom() === 'Dell' && !!boton('Reintentar'), 'cerrar con error: Dell lo dice y ofrece Reintentar');
  const cerradaOtra = await apiDirecta(`/licitaciones/${LIC}/rondas/${r1.numero}/cerrar`, 'POST');
  boton('Reintentar').click();
  const fc = F.rondaCerrada(cerradaOtra.resultado, nom);
  await hasta(() => h1() === fc.titular, 5000, 'ronda cerrada (409: lo guardado)');
  check(t.ultima(CERRAR)?.status === 409, `la API respondió 409 (otra ventana la cerró): «${h1()}»`);
  check(pedidos.filter(p => CERRAR.test(p)).length === 2 && E().querySelector('.dice>p').textContent === fc.detalle, `ronda cerrada: «${fc.detalle}»`);
  const filas = [...E().querySelectorAll('.chq li')];
  check(filas.length === invitados.length && filas.map(li => li.querySelector('p').textContent).join('|') === fc.filas.map(x => x.texto).join('|')
    && filas.map(li => li.querySelector('b').textContent).join('|') === invitados.map(o => nom[o]).join('|'), `ronda cerrada: cada invitado (${fc.filas.map(x => x.texto).join(' / ')})`);
  boton('Volver a la recomendación →').click();
  await hasta(() => h1().startsWith('Con tu criterio') && rondaP().startsWith(F.rondaInvitacion(3)), 5000, 'Dell tras cerrar');
  check(true, 'Dell tras cerrar: vuelve a ofrecer una ronda');

  // una ronda sin respuestas: se abre directo y se cierra desde Dell
  await apiDirecta(`/licitaciones/${LIC}/rondas`, 'POST', { fecha_limite: R.fechaPropuesta() });
  muelleBtn('uni').click(); await espera(30);
  await aDell(); await hasta(() => rondaP().startsWith('Hay una'), 5000, 'ronda 2 abierta');
  check(rondaP().includes('esperando a tres'), `Dell: «${rondaP()}»`);
  boton('Cerrar la ronda').click();
  await hasta(() => h1().startsWith('Nadie mandó'), 5000, 'ronda 2 cerrada');
  const res2 = t.ultima(CERRAR).cuerpo.resultado;
  check(h1() === F.rondaCerrada(res2, nom).titular && h1() === `Nadie mandó una oferta nueva. ${nom[res2.lider_antes]} sigue primero.`, `ronda sin respuestas: «${h1()}»`);
  boton('Volver a la recomendación →').click();
  await hasta(() => h1().startsWith('Con tu criterio'), 5000, 'Dell');

  // si fallan las rondas, Dell no ofrece nada y no escribe errores
  t.falla(/^GET .*\/rondas$/, { status: 500, texto: '' });
  const nErr = t.errores.length;
  muelleBtn('uni').click(); await espera(30);
  await aDell(); await espera(150);
  check(rondaP() === '' && !boton('Pedirles una mejor oferta') && t.errores.length === nErr, 'si fallan las rondas, Dell no las ofrece y sin errores');

  // adjudicada: Dell no ofrece ronda
  await apiDirecta(`/licitaciones/${LIC}/adjudicacion`, 'POST', { oferente: rk[0].oferente });
  await primeraVisita(URL_LIC);
  await hasta(() => h1() && !$('muelle').querySelector('button:disabled'), 10000, 'adjudicada: carga');
  await aDell(false); await espera(150);
  check(!$('rondaP')?.textContent.trim() && !boton('Pedirles una mejor oferta'), 'adjudicada: Dell no ofrece ronda');

  // reiniciar borra las rondas (y la v2)
  await t.reiniciarBackend();
  const vs = await apiDirecta(`/licitaciones/${LIC}/cotizaciones/${encodeURIComponent(OFERENTE_V2)}/versiones`);
  check((await apiDirecta(`/licitaciones/${LIC}/rondas`)).length === 0 && vs.versiones.length === 1, 'reiniciar deja la demo sin rondas y con una sola versión de cada uno');
}

/* Frases puras (sin red): la ronda cerrada y abierta en palabras, y las fechas que se pueden elegir. */
function frasesRonda(t, R) {
  const { check, F } = t;
  const res = { oferentes: [{ oferente: 'Sanitaria Cordillera', respondio: true, posicion_antes: 1, posicion_despues: 1, version_despues: 2, ahorro_clp: 4200000 },
    { oferente: 'Aqua Montaje', respondio: false, posicion_antes: 2, posicion_despues: 3, ahorro_clp: 0 }, { oferente: 'Instala Sur', respondio: true, posicion_antes: 3, posicion_despues: 2, version_despues: 3, ahorro_clp: 0 }],
    ahorro_total_clp: 4200000, ahorro_mejor_oferta_clp: 4200000, mejor_oferta_antes_clp: 172815290, mejor_oferta_despues_clp: 168615290, lider_antes: 'Sanitaria Cordillera', lider_despues: 'Sanitaria Cordillera', respondieron: 2, invitados: 3 };
  const nom = { 'Sanitaria Cordillera': 'Cordillera', 'Aqua Montaje': 'Aqua', 'Instala Sur': 'Instala Sur' };
  const rc = F.rondaCerrada(res, nom);
  check(rc.titular === 'La ronda bajó el total en $4,2 millones. Cordillera sigue primero.', `ronda cerrada: «${rc.titular}»`);
  check(rc.detalle === 'Respondieron dos de tres. La oferta más baja pasó de $172.815.290 a $168.615.290.' && rc.filas[1].texto === 'No mandó una oferta nueva. Pasó del 2.º al 3.º lugar.'
    && rc.filas[2].texto === 'Mandó su tercera versión y dejó el mismo total. Pasó del 3.º al 2.º lugar.', `ronda cerrada: cada uno (${rc.filas.map(x => x.texto).join(' / ')})`);
  check(F.rondaCerrada({ ...res, lider_despues: 'Instala Sur', respondieron: 0, ahorro_total_clp: 0 }, nom).titular === 'Nadie mandó una oferta nueva. Ahora va primero Instala Sur; antes iba Cordillera.', 'ronda cerrada: nadie respondió y cambió el primero');
  const ab = { oferentes: ['Sanitaria Cordillera', 'Aqua Montaje', 'Instala Sur'], fecha_limite: '2026-12-22', respuestas: [] };
  check(F.rondaAbierta(ab, nom, '2026-12-19') === 'Hay una ronda abierta hasta el 22 de diciembre: esperando a tres.', `ronda abierta: «${F.rondaAbierta(ab, nom, '2026-12-19')}»`);
  check(F.rondaAbierta({ ...ab, respuestas: [{ oferente: 'Instala Sur' }] }, nom, '2026-12-23') === 'La ronda venció el 22 de diciembre: respondió Instala Sur; faltan Cordillera y Aqua.', 'ronda abierta: quién respondió y la fecha vencida');
  const fs3 = R.fechas(new Date(2026, 11, 19));
  check(fs3.length === 21 && fs3[0].valor === '2026-12-20' && fs3[0].texto === 'Domingo 20 de diciembre' && R.fechaPropuesta(new Date(2026, 11, 19)) === '2026-12-22', `fecha límite: desde mañana, propone en tres días (${fs3[0].texto})`);
}
