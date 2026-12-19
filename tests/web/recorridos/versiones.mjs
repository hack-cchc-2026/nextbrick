/* Versiones de una cotización (versiones.js): Dell no ofrece «ver qué cambió» con una sola versión y pide las versiones de
   cada oferente una vez; subir la v2 de Instala Sur con Uni («Esta es la segunda versión…» y «Ver qué cambió»); qué
   cambió en palabras (Billi: bajan precios y cambia una cantidad), con un 500 y Reintentar; volver a la primera en dos
   pasos («No», un 500, «Sí»); en Dell «v1 de 2 · ver qué cambió» sin repintar y usar de nuevo la segunda («v2»);
   adjudicada en otra ventana mientras pregunta (409) y, adjudicada, se ve qué cambió sin ofrecer volver; si fallan las
   versiones, Dell sigue sin ofrecerlas. Reiniciar deja la cotización con una sola versión. Las frases puras del diff van
   en los dos modos; en modo ejemplo no hay versiones (no se ofrecen) y lo que escribe avisa que necesita la API.
   La v2 es datos/versiones-instala-sur-v2.xlsx: «ppto IS.xlsx» de estudio/demo/mirador-sanitarias con 2.3 en 2.450 ml y
   los precios de 2.5 (4.900), 2.11 (2.800) y 2.12 (330.000) más bajos, con sus totales. Hace una subida real. */
import fs from 'node:fs';

export default async function versiones(t) {
  const { check, hasta, espera, $, E, h1, prog, boton, muelleBtn, fondo, antes, MOCK, BASE, LIC, apiDirecta, pedidos } = t;
  const IS_V2 = fs.readFileSync(new URL('../datos/versiones-instala-sur-v2.xlsx', import.meta.url));
  const OFERENTE_V2 = 'Instala Sur';   // de quién es la planilla
  t.esperables(/versiones\/diff\?de=1&a=2 respondió 500|versiones\/1\/vigente respondió 500|Hubo demasiados pedidos seguidos|Algo falló de este lado|El archivo pesa demasiado|No pude hacerlo|No encontré lo que buscaba/);
  await t.arrancar();
  const { F, P, A, esperado } = t;
  const HS = structuredClone(esperado.hallazgos);
  const titularDe = h => F.frasesDe(h, HS).titular;
  const ladoNom = () => E().querySelector('.lado .nom')?.textContent;
  const sinNativos = donde => t.sinNativos(donde, 'select, dialog, input[type=date], input[type=checkbox], input[type=radio]');
  const nGet = re => pedidos.filter(p => p.startsWith('GET ') && re.test(p)).length;
  const aDell = async () => { muelleBtn('dell').click(); await hasta(() => h1().startsWith('Con tu criterio') && $('rondaP'), 8000, 'Dell'); };
  const primeraVisita = url => { t.almacen.removeItem(`nextbrick.visto.${LIC}`); return t.abrirPagina(url); };

  frasesDiff(t);
  await t.llegar(HS);

  if (MOCK) {
    await aDell(); await espera(80);
    check(!E().querySelector('[data-accion=ver-version]'), 'modo ejemplo: Dell no ofrece «ver qué cambió»');
    check(await A.versiones(LIC, 'Redes') === null, 'modo ejemplo: versiones() da null');
    for (const [fn, msg] of [[() => A.diffVersiones(LIC, 'Redes', 1, 2), 'En modo ejemplo no hay versiones que comparar: para eso hace falta la versión conectada.'],
      [() => A.volverVersion(LIC, 'Redes', 1), 'En modo ejemplo no se puede volver a otra versión: para eso hace falta la versión conectada.']]) {
      let e1; try { await fn(); } catch (e) { e1 = e; }
      check(e1?.message === msg, `modo ejemplo: «${msg}»`);
    }
    check(!pedidos.some(p => /\/versiones/.test(p)), 'modo ejemplo: no pide nada de versiones');
    return;
  }

  const URL_LIC = `${BASE}?licitacion=${LIC}`;
  const rutaV = `/licitaciones/${LIC}/cotizaciones/${encodeURIComponent(OFERENTE_V2)}/versiones`;
  const rk = (await apiDirecta(`/licitaciones/${LIC}/ranking?preset=equilibrado`)).oferentes.sort((a, b) => a.posicion - b.posicion);
  const IS = rk.find(o => o.oferente === OFERENTE_V2);
  check(!!IS && (await apiDirecta(rutaV)).versiones.length === 1, `${OFERENTE_V2} parte con una sola versión`);

  // Dell: con una versión de cada uno no hay «ver qué cambió»; las versiones se piden una vez por oferente
  const nV0 = nGet(/\/versiones$/);
  await aDell();
  await hasta(() => nGet(/\/versiones$/) >= nV0 + rk.length, 5000, 'Dell: versiones');
  await espera(50);
  check(!E().querySelector('[data-accion=ver-version]'), 'Dell: con una sola versión de cada uno, no ofrece «ver qué cambió»');
  check(nGet(/\/versiones$/) === nV0 + rk.length, `Dell pide las versiones de cada oferente una vez (${rk.length})`);
  muelleBtn('uni').click(); await espera(30);
  const nV1 = nGet(/\/versiones$/);
  await aDell(); await espera(80);
  check(nGet(/\/versiones$/) === nV1, 'Dell de nuevo: las versiones quedan sabidas');

  // la v2 de Instala Sur con Uni
  $('sumar').click(); await hasta(() => $('sForm'), 2000, 'subir v2');
  t.escribir('sOferente', IS.oferente);
  t.elegirArchivo('sArchivo', new File([IS_V2], 'versiones-instala-sur-v2.xlsx', { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }));
  E().querySelector('#sForm [type=submit]').click();
  await hasta(() => E().querySelector('[data-accion=ver-version]'), 90000, 'resultado de la v2');
  const sub = t.ultima(/^POST \/api\/estudio\/licitaciones\/[^/]+\/cotizaciones$/).cuerpo;
  check(sub.version === 2 && sub.version_anterior === 1, `la API la tomó como v2 (${sub.version}, antes ${sub.version_anterior})`);
  const pV = [...E().querySelectorAll('.dice>p')].map(x => x.textContent);
  check(pV.includes(F.versionSubida(sub, IS.oferente_corto)) && F.versionSubida(sub, IS.oferente_corto) === 'Esta es la segunda versión de Instala Sur. Guardé la primera por si quieres volver a ella.',
    `subida: «${F.versionSubida(sub, IS.oferente_corto)}» (sin ronda abierta, no dice que cuenta para ella)`);
  check(!E().textContent.includes('la reemplacé'), 'subida: ya no dice que la reemplazó');
  const bVer = E().querySelector('[data-accion=ver-version]');
  check(bVer.textContent === 'Ver qué cambió' && bVer.dataset.de === '1' && bVer.dataset.a === '2' && antes(E().querySelector('.dice>p'), bVer), 'subida: ofrece «Ver qué cambió» (v1 → v2) junto a las acciones');

  // qué cambió: el diff de la API en palabras, con Billi
  const dAPI = await apiDirecta(`${rutaV}/diff?de=1&a=2`);
  t.falla(/^GET .*\/versiones\/diff$/, { status: 500, texto: '' });
  bVer.click();
  await hasta(() => h1() === 'No pude comparar las versiones.', 5000, 'diff 500');
  check(E().querySelector('.aviso').textContent === 'Algo falló de este lado y no alcancé a terminar. Vuelve a intentarlo en un momento.' && ladoNom() === 'Billi' && !!boton('Reintentar'), 'diff con error: lo dice y ofrece Reintentar');
  boton('Reintentar').click();
  const fd = F.diffTxt(dAPI, IS.oferente_corto);
  await hasta(() => h1() === fd.titular, 5000, 'diff');
  check(h1() === 'Instala Sur bajó su oferta en $2,7 millones.', `diff: «${h1()}»`);
  check(t.pedidosConQuery.filter(p => /^GET .*\/versiones\/diff/.test(p)).at(-1).endsWith('/versiones/diff?de=1&a=2'), 'diff: pide de=1&a=2');
  check(ladoNom() === 'Billi' && F.quienDiff(dAPI) === 'billi' && fondo() === P.integrante('billi').fondo, 'diff: lo cuenta Billi (cambian precios y cantidades)');
  check(E().querySelector('.dice>p').textContent === fd.detalle, `diff: «${fd.detalle}»`);
  const lis = [...E().querySelectorAll('.chq li')].filter(li => li.querySelector('b'));
  check(lis.length === dAPI.partidas.length && lis.map(li => li.querySelector('b').textContent).join('|') === fd.partidas.map(x => x.nombre).join('|'),
    `diff: las partidas que cambiaron, la de más plata primero (${lis.map(li => li.querySelector('b').textContent).join(', ')})`);
  check(lis[0].querySelector('p').textContent === fd.partidas[0].texto && /^Bajó el precio de \$5\.270 a \$4\.900 el metro: \$1,5 millones menos\.$/.test(fd.partidas[0].texto), `diff: «${lis[0].querySelector('p').textContent}»`);
  check(E().textContent.includes(fd.igual) && fd.igual === 'Lo que te había mostrado de Instala Sur sigue igual.', 'diff: lo que vieron los Brickies');
  check(t.w.document.activeElement === E().querySelector('h1') && t.scroll === 0, 'diff: arriba y con el foco en el titular');
  sinNativos('diff');

  // volver a la anterior: dos pasos; «No» deja todo igual; un 500 se puede reintentar
  const nVig = () => pedidos.filter(p => /^POST .*\/vigente$/.test(p)).length;
  check(boton('Volver a la versión anterior') && antes(boton('Seguir →'), boton('Volver a la versión anterior')), 'diff: «Seguir →» y «Volver a la versión anterior» al final');
  boton('Volver a la versión anterior').click();
  check(E().querySelector('.confirma p').textContent === F.volverPregunta('Instala Sur', 1, 2) && t.w.document.activeElement?.dataset.accion === 'volver-version-no', 'volver: pregunta antes, con el foco en «No»');
  check(!boton('Volver a la versión anterior'), 'volver: mientras pregunta, no está el botón');
  boton('No').click();
  check(!E().querySelector('.confirma') && t.w.document.activeElement?.dataset.accion === 'volver-version' && nVig() === 0, '«No»: no cambia nada y el foco vuelve al botón');
  boton('Volver a la versión anterior').click();
  t.falla(/^POST .*\/vigente$/, { status: 500, texto: '' });
  boton('Sí, vuelve a la primera').click();
  await hasta(() => E().querySelector('.confirma .aviso'), 3000, 'volver 500');
  check(E().querySelector('.confirma .aviso').textContent === 'No pude volver. Algo falló de este lado y no alcancé a terminar. Vuelve a intentarlo en un momento.' && t.w.document.activeElement?.dataset.accion === 'volver-version-si',
    'volver con error: lo dice y se puede reintentar');
  boton('Sí, vuelve a la primera').click();
  await hasta(() => h1() === 'Listo: Instala Sur vuelve a su primera versión.', 10000, 'volvió a la v1');
  const vs1 = await apiDirecta(rutaV);
  check(vs1.vigente === 1, 'la API dejó vigente la v1');
  check(E().querySelector('.dice>p').textContent === F.volverHecho('Instala Sur', 1, 2, vs1.versiones[0].neto_ofertado).detalle, `volver: «${E().querySelector('.dice>p').textContent}»`);
  const pendIS = (await apiDirecta(`/licitaciones/${LIC}/hallazgos`)).filter(h => h.estado === 'pendiente' && sub.hallazgos_nuevos.some(n => n.id === h.id));
  boton('Seguir →').click();
  await hasta(() => !h1().startsWith('Listo: Instala Sur'), 5000, 'Seguir tras volver');
  check(pendIS.length ? E().querySelector('#acciones') && E().querySelector('.cod').textContent.includes(IS.oferente) : h1().startsWith('Con tu criterio'),
    `Seguir →: a lo nuevo de la subida (o adonde estaba) («${h1().slice(0, 60)}»)`);

  // Dell: «v1 de 2 · ver qué cambió» sin repintar la escena; de ahí, usar de nuevo la segunda
  await aDell();
  const dice1 = E().querySelector('.dice');
  await hasta(() => E().querySelector('[data-accion=ver-version]'), 5000, 'v1 de 2 en Dell');
  const bv = E().querySelector('[data-accion=ver-version]');
  check(bv.textContent === 'v1 de 2 · ver qué cambió' && bv.dataset.oferente === IS.oferente && E().querySelectorAll('[data-accion=ver-version]').length === 1, `Dell: «${bv.textContent}» junto a ${IS.oferente}, solo él`);
  check(E().querySelector('.dice') === dice1 && bv.closest('.f')?.querySelector('.n')?.firstChild.textContent === IS.oferente, 'Dell: lo suma sin repintar la escena, en la fila del oferente');
  bv.click();
  await hasta(() => h1() === fd.titular, 5000, 'diff desde Dell');
  check(E().querySelector('.pesos')?.textContent === 'Hoy rige la primera versión.' && !!boton('Usar la segunda versión'), 'diff desde Dell: dice cuál rige y ofrece usar la segunda');
  boton('Usar la segunda versión').click();
  check(E().querySelector('.confirma p').textContent === F.volverPregunta('Instala Sur', 2, 1), 'usar la segunda: también en dos pasos');
  boton('Sí, vuelve a la segunda').click();
  await hasta(() => h1() === 'Listo: Instala Sur vuelve a su segunda versión.', 10000, 'de vuelta a la v2');
  check((await apiDirecta(rutaV)).vigente === 2, 'la API dejó vigente la v2');
  boton('Seguir →').click();
  await hasta(() => h1().startsWith('Con tu criterio') && E().querySelector('[data-accion=ver-version]'), 5000, 'Dell tras usar la segunda');
  check(E().querySelector('[data-accion=ver-version]').textContent === 'v2 · ver qué cambió', 'Dell: ahora «v2 · ver qué cambió»');

  // adjudicada, la vigente ya no cambia: la adjudican en otra ventana mientras pregunta (409) y, al volver a entrar, no se ofrece
  const primero = rk[0].oferente;
  E().querySelector('[data-accion=ver-version]').click();
  await hasta(() => h1() === fd.titular, 5000, 'diff antes de adjudicar');
  boton('Volver a la versión anterior').click();
  await apiDirecta(`/licitaciones/${LIC}/adjudicacion`, 'POST', { oferente: primero });
  boton('Sí, vuelve a la primera').click();
  await hasta(() => E().querySelector('#volverV .pesos'), 5000, 'volver: 409 por adjudicada');
  check($('volverV').querySelector('.pesos').textContent === 'La adjudicaron mientras tanto (quizás en otra ventana): la versión que rige ya no cambia.' && !E().querySelector('.confirma') && !E().querySelector('[data-accion=volver-version]'),
    '409 (adjudicada en otra ventana): lo dice y ya no ofrece volver');
  check(t.ultima(/^POST .*\/vigente$/)?.status === 409, 'la API respondió 409');
  check(t.w.document.activeElement?.dataset.accion === 'salir-version', '409: el foco en «Seguir →»');
  await hasta(() => prog() === `Adjudicada a ${primero}`, 3000, 'cabecera adjudicada');
  check((await apiDirecta(rutaV)).vigente === 2, 'la API no cambió la vigente');
  await primeraVisita(URL_LIC);
  await hasta(() => h1() && !$('muelle').querySelector('button:disabled'), 10000, 'adjudicada: carga');
  muelleBtn('dell').click();
  await hasta(() => E().querySelector('[data-accion=ver-version]'), 8000, 'adjudicada: v2 en Dell');
  E().querySelector('[data-accion=ver-version]').click();
  await hasta(() => h1() === fd.titular, 5000, 'diff adjudicada');
  check($('volverV').querySelector('.pesos')?.textContent === 'Ya está adjudicada: la versión que rige no cambia.' && !E().querySelector('[data-accion=volver-version]'), 'adjudicada: se ve qué cambió, sin ofrecer volver');
  boton('Seguir →').click();
  await hasta(() => h1().startsWith('Con tu criterio'), 5000, 'Seguir desde el diff adjudicado');

  // reiniciar deshace las versiones; y si las versiones fallan, Dell no las ofrece ni escribe errores
  await t.reiniciarBackend();
  const vsR = await apiDirecta(rutaV);
  check(vsR.versiones.length === 1 && vsR.vigente === 1, `reiniciar deja a ${OFERENTE_V2} con una sola versión`);
  await primeraVisita(URL_LIC);
  await t.llegar(HS);
  for (let i = 0; i < rk.length; i++) t.falla(/^GET .*\/versiones$/, { status: 500, texto: '' });
  const nErr = t.errores.length;
  await aDell(); await espera(150);
  check(!E().querySelector('[data-accion=ver-version]') && t.errores.length === nErr, 'si fallan las versiones, Dell sigue sin ofrecerlas y sin errores');
}

/* Frases puras (sin red): el diff en palabras, quién lo cuenta, el tope de 6 partidas, montos y la versión al subir. */
function frasesDiff(t) {
  const { check, F } = t;
  const fila = (i, extra) => ({ codigo: `C${i}`, partida: `Partida ${i}`, unidad: 'm', cambio: 'modificada', cantidad_de: 10, cantidad_a: 10,
    pu_de: 1000, pu_a: 1000, total_de: 10000, total_a: 10000, diferencia_total_clp: 0, ...extra });
  const soloCant = { partidas: [fila(1, { cantidad_a: 12, total_a: 12000, diferencia_total_clp: 2000 }), fila(2, { cambio: 'agregada', cantidad_de: null, pu_de: null, total_de: null })] };
  const ambos = { partidas: [fila(1, { cantidad_a: 12 }), fila(2, { pu_a: 900 })] };
  check(F.quienDiff(soloCant) === 'compi' && F.quienDiff(ambos) === 'billi' && F.quienDiff({ partidas: [fila(1, { pu_a: 800 })] }) === 'billi' && F.quienDiff({ partidas: [] }) === 'billi',
    'quién cuenta el diff: Compi si solo cambian cantidades (o entran/salen partidas), Billi si cambia algún precio (y si cambian ambos)');
  const diez = Array.from({ length: 10 }, (_, i) => fila(i + 1, { pu_a: 1000 - (i + 1) * 10, total_a: 10000 - (i + 1) * 100, diferencia_total_clp: -(i + 1) * 100 }));
  const d = { de: { numero: 1 }, a: { numero: 3 }, total: { de: 1e8, a: 95800000, diferencia_clp: -4200000, diferencia_pct: -4.2 },
    resumen: { agregadas: 0, quitadas: 0, modificadas: 10, sin_cambio: 5 }, partidas: diez,
    hallazgos: { resueltos: [{ tipo: 'precio_fuera_de_rango', partida: 'Red seca acero 100 mm' }, { tipo: 'omision', partida: 'Retiro de escombros' }], aparecidos: [{ tipo: 'cantidad_baja', partida: 'Cañería PVC 110 mm' }], se_mantienen: 2 } };
  const x = F.diffTxt(d, 'Redes');
  check(x.titular === 'Redes bajó su oferta en $4,2 millones.', `diff: el total en palabras («${x.titular}»)`);
  check(x.detalle === 'Comparé la tercera versión con la primera, partida por partida: cambiaron diez de 15. Queda en $95.800.000, un 4,2 % menos.', `diff: cuántas cambiaron («${x.detalle}»)`);
  check(x.partidas.length === 6 && x.mas === 4 && x.partidas.map(p => p.nombre).join() === 'Partida 10,Partida 9,Partida 8,Partida 7,Partida 6,Partida 5', 'diff: máximo 6 partidas, las más grandes primero');
  check(F.masPartidas(x.mas) === 'Y cuatro partidas más, con cambios más chicos.' && F.masPartidas(1) === 'Y una partida más, con cambios más chicos.', `diff: «${F.masPartidas(x.mas)}»`);
  check(x.partidas[0].texto === 'Bajó el precio de $1.000 a $900 el metro: $1.000 menos.', `diff: un precio en palabras («${x.partidas[0].texto}»)`);
  check(x.resueltos.titulo === 'Se resolvieron dos cosas que te había mostrado:' && x.resueltos.lista[0] === 'Un precio fuera de lo que has pagado: red seca acero 100 mm.'
    && x.aparecidos.titulo === 'Apareció una cosa nueva:' && x.aparecidos.lista[0] === 'Menos cantidad que los demás: cañería PVC 110 mm.', 'diff: hallazgos resueltos y aparecidos en palabras');
  const c1 = F.diffTxt({ de: { numero: 1 }, a: { numero: 2 }, total: { diferencia_clp: 0 }, resumen: {}, partidas: soloCant.partidas, hallazgos: { resueltos: [], aparecidos: [], se_mantienen: 0 } }, 'Aqua');
  check(c1.titular === 'Aqua mandó otra versión con el mismo total.' && c1.igual === 'De Aqua no hay nada que revisar, ni antes ni ahora.', 'diff: mismo total y nada que revisar');
  check(c1.partidas.find(p => p.nombre === 'Partida 1').texto === 'Ahora cotiza 12 metros en vez de 10: $2.000 más.' && c1.partidas.find(p => p.nombre === 'Partida 2').texto === 'La agregó: 10 metros a $1.000 el metro, $10.000.',
    `diff: cantidad y partida agregada (${c1.partidas.map(p => p.texto).join(' / ')})`);
  check(F.millones(4200000) === '$4,2 millones' && F.millones(-1000000) === '$1 millón' && F.millones(742218) === '$742.218', 'montos: millones con una cifra decimal, bajo el millón exacto');
  check(F.versionSubida({ version: 3, version_anterior: 2, oferente: 'Redes del Pacífico' }, 'Redes') === 'Esta es la tercera versión de Redes. Guardé la segunda por si quieres volver a ella.' && F.versionSubida({ version: 1 }, 'Redes') === '',
    'subida: la versión en palabras (y nada en la primera)');
  check(F.subida({ oferente: 'X', partidas_leidas: 3, reemplazada: true, version: 2, hallazgos_nuevos: [] }, 0).detalle.indexOf('reemplacé') < 0, 'subida: con versiones ya no dice «la reemplacé»');
}
