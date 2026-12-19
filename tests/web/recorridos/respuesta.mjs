/* La respuesta del oferente cierra la consulta, con la llegada recién hecha (todo pendiente). Ciclo: «Ya la envié» en una
   cantidad baja; se ve al volver y tras recargar (sale de GET …/consultas); «Llegó la respuesta» con validaciones y una
   cifra que no cierra el hallazgo (1.500), otra que sí (2.409) y «Seguir →»; en el precio: 409 al marcar una ya respondida,
   una respuesta que no lo cierra ($130.000) y otra que sí ($56.000) y mueve el ranking; 409 al responder una que la API
   ya no tiene enviada; «Repetir la llegada» deja todo como al inicio. En modo ejemplo «Ya la envié» queda en memoria y
   no se ofrece responder. Además, las funciones puras de respuesta.js (qué cifra pide cada tipo, cifras a la chilena). */
export default async function respuesta(t) {
  const { check, hasta, espera, $, E, h1, prog, boton, muelleBtn, pendTxt, antes, MOCK, LIC, apiDirecta, mockJson, pedidos } = t;
  t.esperables(/La consulta ya tiene respuesta del oferente|Primero marca la consulta como enviada/);
  const ciclo = () => t.respuestas.filter(r => /\/consulta\/(enviada|respuesta)$/.test(r.clave)).map(r => ({ ...r, ruta: r.clave.split(' ')[1] }));
  await t.arrancar();
  const { F, A, esperado } = t;
  const R = await t.modulo('respuesta');
  let HS = structuredClone(esperado.hallazgos);
  const N = HS.length, nCompi = HS.filter(h => t.P.integranteDe(h)?.id === 'compi').length;
  const titularDe = h => F.frasesDe(h, HS).titular;
  await t.llegar(HS);
  const setVal = (id, v) => t.escribir(id, v);
  const registrar = () => E().querySelector('#rForm [type=submit]').click();
  // «Repetir la llegada» deja todo como al inicio. En modo ejemplo: «Ya la envié» queda en memoria y no se ofrece responder.
  const hs0 = structuredClone(esperado.hallazgos);
  const hC = hs0.find(h => h.tipo === 'cantidad_baja' && h.codigo === 'NB-ALC-PVC-110');
  const hC2 = hs0.find(h => h.tipo === 'cantidad_baja' && h.id !== hC.id);
  const hP = hs0.find(h => h.tipo === 'precio_fuera_de_rango');
  const ruta = h => `/licitaciones/${LIC}/hallazgos/${encodeURIComponent(h.id)}/consulta`;
  const slot = () => $('consultaP');
  const estadoT = () => slot()?.querySelector('.consulta-t')?.textContent || '';
  const dice = () => $('rResultado')?.textContent || '';
  const releerHS = async () => { HS = await apiDirecta(`/licitaciones/${LIC}/hallazgos`); };
  const sinNativos = donde => check(!t.w.document.querySelector('select, dialog, input[type=number], input[type=checkbox], input[type=radio]'), `${donde}: sin controles nativos a la vista`);

  // funciones puras: qué cifra pide cada tipo, cómo se leen y qué se manda
  const porTipo = t => hs0.find(h => h.tipo === t);
  check(R.cifras(porTipo('cantidad_baja')).join() === 'cantidad' && R.cifras(porTipo('cantidad_alta')).join() === 'cantidad', 'cantidad baja/alta: piden la cantidad');
  check(R.cifras(hP).join() === 'precio', 'precio fuera de rango: pide el P.U.');
  check(R.cifras(porTipo('omision')).join() === 'cantidad,precio' && R.cifras(porTipo('global_sin_desglose')).join() === 'cantidad,precio', 'omisión y global: cantidad y P.U.');
  check(R.cifras(porTipo('codigo_dudoso')).length === 0, 'código dudoso: solo el texto');
  check(R.numero('2.409') === 2409 && R.numero('2.409,5') === 2409.5 && R.numero('$130.000') === 130000 && R.numero('') === null && Number.isNaN(R.numero('mil')), 'cifras a la chilena');
  check(R.validar({ texto: 'x', cantidad: '140', precio: '' }, porTipo('omision'))?.campo === 'precio', 'omisión con solo la cantidad: pide el precio');
  check(R.validar({ texto: 'x', cantidad: '', precio: '9.000' }, porTipo('global_sin_desglose'))?.campo === 'cantidad', 'global con solo el precio: pide la cantidad');
  check(JSON.stringify(R.cuerpo({ texto: ' Va. ', cantidad: '140', precio: '20.000' }, porTipo('omision'))) === JSON.stringify({ texto: 'Va.', cantidad_corregida: 140, precio_corregido: 20000, adjunta_partida: true }), 'omisión con las dos cifras: adjunta_partida');
  check(R.formulario({ estado: 'responde', texto: '', cantidad: '', precio: '' }, porTipo('global_sin_desglose')).includes('(opcional)'), 'global: el precio es opcional');

  // A. «Ya la envié»
  muelleBtn('compi').click(); await espera(30);
  check(h1() === titularDe(hC), 'Compi: la cantidad baja de PVC 110');
  boton('Preguntarle al oferente').click();
  await hasta(() => boton('Ya la envié'), 4000, 'borrador con «Ya la envié»');
  check(slot().textContent.includes('Los Brickies no le escriben a ningún oferente: la mandas tú desde tu correo'), 'el borrador dice que la manda la persona por su correo');
  const borrador = MOCK ? mockJson('consultas')[hC.id] : { asunto: slot().querySelectorAll('dd')[1].textContent, cuerpo: slot().querySelector('.consulta-c').textContent };
  const nApi = pedidos.filter(p => p.includes('/api/')).length;
  boton('Ya la envié').click();
  await hasta(() => estadoT() === 'Enviada, esperando respuesta', 4000, 'enviada');
  check(!boton('Preguntarle al oferente') && !slot().querySelector('.consulta-c'), 'enviada: el estado reemplaza al borrador y a «Preguntarle al oferente»');
  check(t.w.document.activeElement === slot().querySelector('.consulta'), 'enviada: el foco queda en el estado');
  check(slot().textContent.includes(`Le mandaste la consulta a ${hC.oferente_corto} el `), `enviada: «${slot().querySelector('p')?.textContent}»`);
  if (MOCK) {
    check(pedidos.filter(p => p.includes('/api/')).length === nApi, 'modo ejemplo: «Ya la envié» no llama a la API');
    check(!boton('Llegó la respuesta') && slot().textContent.includes('En modo ejemplo no puedo registrar la respuesta'), 'modo ejemplo: no se ofrece registrar la respuesta y lo dice');
    check(!!(await A.consultas(LIC)).find(k => k.hallazgo_id === hC.id && k.estado === 'enviada' && k.asunto === borrador.asunto), 'modo ejemplo: api.consultas la devuelve enviada');
    let err = null; try { await A.responderConsulta(LIC, hC.id, { texto: 'x' }); } catch (e) { err = e; }
    check(err?.message.startsWith('En modo ejemplo no se registran respuestas'), 'modo ejemplo: api.responderConsulta avisa con un error');
  } else {
    const env = ciclo().at(-1);
    check(env.ruta.endsWith(`${encodeURIComponent(hC.id)}/consulta/enviada`) && env.status === 200 && env.enviado.asunto === borrador.asunto && env.enviado.cuerpo === borrador.cuerpo, 'POST …/enviada con el asunto y el cuerpo del borrador');
    const k = (await apiDirecta(`/licitaciones/${LIC}/consultas`)).find(x => x.hallazgo_id === hC.id);
    check(k?.estado === 'enviada' && k.canal === 'manual', 'la API la tiene enviada, canal manual');
    check(!!boton('Llegó la respuesta'), 'enviada: «Llegó la respuesta»');
  }
  check(prog() === pendTxt(N) && !!boton(F.frasesDe(hC, HS).ok), 'marcarla enviada no decide nada');
  // B. al volver al hallazgo
  boton('Verlo después →').click(); await espera(30);
  muelleBtn('compi').click(); await espera(30);
  check(h1() === titularDe(hC) && estadoT() === 'Enviada, esperando respuesta', 'al volver, sigue «Enviada, esperando respuesta»');
  if (MOCK) {
    $('rep').click();
    await hasta(() => h1() === titularDe(HS[0]), 8000, 'primer hallazgo tras repetir');
    muelleBtn('compi').click(); await espera(30);
    check(estadoT() === '' && !!boton('Preguntarle al oferente'), 'modo ejemplo: Repetir la llegada olvida la enviada');
    sinNativos('modo ejemplo');
    return;
  }

  // C. recarga: el estado sale de GET …/consultas
  await t.abrirPagina();
  await hasta(() => h1() === titularDe(HS[0]), 8000, 'primer hallazgo tras recargar');
  check(pedidos.includes(`GET /api/estudio/licitaciones/${LIC}/consultas`), 'al cargar pide GET …/consultas');
  muelleBtn('compi').click(); await espera(30);
  check(h1() === titularDe(hC) && estadoT() === 'Enviada, esperando respuesta' && !boton('Preguntarle al oferente'), 'tras recargar, sigue enviada');

  // D. «Llegó la respuesta»: validaciones y una corrección que no lo cierra
  boton('Llegó la respuesta').click(); await espera(20);
  const pide = F.pideRespuesta(hC);
  check(!!$('rTexto') && !!$('rCantidad') && !$('rPrecio'), 'cantidad baja: texto y cantidad, sin precio');
  check(t.w.document.activeElement === $('rTexto'), 'el foco parte en lo que respondió');
  check(t.w.document.querySelector('label[for=rCantidad]').textContent === pide.cantidad && estadoT() === pide.titular, `formulario: «${pide.titular}» / «${pide.cantidad}»`);
  check($('rCantidad').type === 'text' && $('rCantidad').inputMode === 'decimal', 'la cifra es un campo de texto decimal');
  sinNativos('formulario');
  const nCiclo = ciclo().length;
  registrar(); await espera(20);
  check($('r-texto-aviso')?.textContent.length > 5 && $('rTexto').getAttribute('aria-invalid') === 'true' && t.w.document.activeElement === $('rTexto'), 'sin texto: aviso en el campo y foco');
  setVal('rTexto', 'Revisamos la cubicación: son 1.500 metros.');
  check(!$('r-texto-aviso') && !$('rTexto').hasAttribute('aria-invalid'), 'al escribir se quita el aviso');
  setVal('rCantidad', 'mil'); registrar(); await espera(20);
  check(!!$('r-cantidad-aviso') && t.w.document.activeElement === $('rCantidad') && ciclo().length === nCiclo, 'cifra que no es número: aviso y no se manda');
  setVal('rCantidad', '1.500'); registrar();
  check(E().querySelector('#rForm [type=submit]').disabled && $('rTexto').disabled, 'mientras registra, el formulario queda deshabilitado');
  await hasta(() => $('rResultado'), 8000, 'resultado 1.500');
  let x = ciclo().at(-1), r = x.cuerpo;
  check(JSON.stringify(x.enviado) === JSON.stringify({ texto: 'Revisamos la cubicación: son 1.500 metros.', criterio: 'equilibrado', cantidad_corregida: 1500 }), `POST …/respuesta con el criterio de Dell y cantidad_corregida (${JSON.stringify(x.enviado)})`);
  check(r.hallazgo_despues?.valor === 1500, 'con 1.500 el hallazgo sigue (API)');
  await releerHS();
  let fr = F.respuestaOferente(r, { ...hC, ...r.hallazgo_antes });
  check(dice() === fr.dice && dice().startsWith(`Con 1.500 metros, ${hC.oferente_corto} sigue midiendo menos`), `sigue: «${dice()}»`);
  check(h1() === titularDe(HS.find(h => h.id === hC.id)) && h1().includes('1.500'), `la escena se vuelve a pintar con la cifra nueva: «${h1()}»`);
  check(!fr.ranking || slot().textContent.includes(fr.ranking), `ranking: «${fr.ranking}»`);
  check(slot().textContent.includes(fr.cita), 'cita lo que respondió');
  check(t.w.document.activeElement === $('rResultado'), 'el foco queda en lo que cambió');
  check(prog() === pendTxt(N) && !!boton(F.frasesDe(hC, HS).ok) && $('muelle').querySelector('[data-id=compi] .gl').textContent === String(nCompi), 'sigue pendiente: decisión, barra y contador intactos');
  boton('Cerrar').click(); await espera(20);
  check(estadoT().startsWith('Respondida el ') && slot().textContent.includes('«Revisamos la cubicación: son 1.500 metros.»') && slot().textContent.includes('Corrigió la cantidad a 1.500 metros'), `respondida: «${slot().textContent.replace(/\s+/g, ' ').trim()}»`);

  // E. otra respuesta que lo cierra
  boton('Llegó otra respuesta').click(); await espera(20);
  setVal('rTexto', 'Corregimos: son 2.409 metros.'); setVal('rCantidad', '2.409'); registrar();
  await hasta(() => $('rResultado'), 8000, 'resultado 2.409');
  x = ciclo().at(-1); r = x.cuerpo;
  check(r.hallazgo_despues === null && !!r.nota, 'con 2.409 el hallazgo desaparece (API)');
  fr = F.respuestaOferente(r, { ...hC, ...r.hallazgo_antes });
  check(dice() === `Con 2.409 metros, ${hC.oferente_corto} ya no cubica menos. Este hallazgo se cierra.`, `se cierra: «${dice()}»`);
  check(!!fr.ranking && slot().textContent.includes(fr.ranking), `ranking: «${fr.ranking}»`);
  check(!E().querySelector('[data-accion=decidir]') && !$('acciones') && !boton('Preguntarle al oferente'), 'cerrado: sin botones de decisión');
  check(h1() === F.frasesDe({ ...hC, ...r.hallazgo_antes }, []).titular && h1().includes('1.500') && antes(E().querySelector('.fu'), boton('Seguir →')) && antes($('rResultado'), boton('Seguir →')), `cerrado: el hallazgo como estaba justo antes («${h1()}») y «Seguir →» al final`);
  check(!boton('Seguir →').closest('[style*=sticky]') && !E().querySelector('.acc[style]'), '«Seguir →» no va pegado');
  check(prog() === pendTxt(N - 1) && $('muelle').querySelector('[data-id=compi] .gl').textContent === String(nCompi - 1), `barra y contador de Compi bajan: «${prog()}»`);
  check(muelleBtn('compi').getAttribute('aria-current') === 'true', 'el muelle sigue marcando a Compi');
  check((await apiDirecta(`/licitaciones/${LIC}/consultas`)).find(k => k.hallazgo_id === hC.id)?.hallazgo_vigente === false, 'la API: hallazgo_vigente false');
  await releerHS();
  check(!HS.some(h => h.id === hC.id), 'la API ya no lo trae');
  boton('Seguir →').click(); await espera(30);
  check(h1() === titularDe(hC2), `«Seguir →» lleva al siguiente: «${h1()}»`);

  // G. precio: 409 al marcar enviada una que ya tiene respuesta, y dos respuestas
  muelleBtn('billi').click(); await espera(30);
  check(h1() === titularDe(hP), 'Billi: el precio fuera de rango');
  boton('Preguntarle al oferente').click();
  await hasta(() => boton('Ya la envié'), 4000, 'borrador del precio');
  await apiDirecta(`${ruta(hP)}/enviada`, 'POST');
  await apiDirecta(`${ruta(hP)}/respuesta`, 'POST', { texto: 'Confirmamos el precio unitario.' });
  boton('Ya la envié').click();
  await hasta(() => slot().querySelector('.aviso'), 4000, '409 al marcar enviada');
  check(ciclo().at(-1).status === 409 && slot().querySelector('.aviso').textContent === 'La consulta ya tiene respuesta del oferente: no se reenvía.', `409 con el detail, en la escena: «${slot().querySelector('.aviso').textContent}»`);
  check(h1() === titularDe(hP) && !!slot().querySelector('.consulta-c') && t.w.document.activeElement === boton('Ya la envié'), '409: sigue el borrador, en la misma escena');
  boton('Cerrar').click(); await espera(20);
  check(estadoT().startsWith('Respondida') && slot().textContent.includes('«Confirmamos el precio unitario.»') && !boton('Preguntarle al oferente'), 'al cerrar, se ve que ya estaba respondida');
  boton('Llegó otra respuesta').click(); await espera(20);
  check(!!$('rPrecio') && !$('rCantidad') && t.w.document.querySelector('label[for=rPrecio]').textContent === F.pideRespuesta(hP).precio, `precio: solo el P.U. («${F.pideRespuesta(hP).precio}»)`);
  setVal('rTexto', 'El P.U. correcto es $130.000.'); setVal('rPrecio', '$130.000'); registrar();
  await hasta(() => $('rResultado'), 8000, 'resultado $130.000');
  x = ciclo().at(-1); r = x.cuerpo;
  check(x.enviado.precio_corregido === 130000 && x.enviado.criterio === 'equilibrado' && !('cantidad_corregida' in x.enviado) && r.hallazgo_despues?.pu_ofertado === 130000, 'POST con precio_corregido 130000; sigue (API)');
  check(dice().startsWith('Sigue fuera de rango: con $130.000 el metro') && dice() === F.respuestaOferente(r, { ...hP, ...r.hallazgo_antes }).dice, `sigue fuera de rango: «${dice()}»`);
  check(E().querySelector('.dice>p').textContent.includes('$130.000'), 'la escena muestra el precio corregido');
  check([...E().querySelectorAll('.fu')].some(f => f.textContent.includes('respuesta del oferente')), '«De dónde lo saqué» cita la respuesta del oferente');
  boton('Cerrar').click(); await espera(20);
  boton('Llegó otra respuesta').click(); await espera(20);
  setVal('rTexto', 'Rectificamos: $56.000 el metro.'); setVal('rPrecio', '56.000'); registrar();
  await hasta(() => $('rResultado'), 8000, 'resultado $56.000');
  r = ciclo().at(-1).cuerpo; fr = F.respuestaOferente(r, { ...hP, ...r.hallazgo_antes });
  check(r.hallazgo_despues === null && dice() === `Con $56.000 el metro, ${hP.oferente_corto} ya no se sale de lo que has pagado. Este hallazgo se cierra.`, `precio se cierra: «${dice()}»`);
  const ra = r.ranking.antes.find(o => o.oferente === hP.oferente), rd = r.ranking.despues.find(o => o.oferente === hP.oferente);
  check(ra.posicion !== rd.posicion && fr.ranking.startsWith(`${hP.oferente_corto} pasa de ${ra.posicion}.º a ${rd.posicion}.º`) && slot().textContent.includes(fr.ranking), `el ranking se mueve: «${fr.ranking}»`);
  check(prog() === pendTxt(N - 2) && $('muelle').querySelector('[data-id=billi] .gl').textContent === '0', `barra y contador de Billi: «${prog()}»`);
  await releerHS();
  boton('Seguir →').click(); await espera(30);
  check(h1() === titularDe(HS.find(h => h.tipo === 'ficha_proveedor')), `después del precio sigue la ficha: «${h1()}»`);

  // F. 409 al responder una que la API ya no tiene enviada
  muelleBtn('compi').click(); await espera(30);
  check(h1() === titularDe(HS.find(h => h.id === hC2.id)), 'Compi ahora parte en la otra cantidad baja');
  boton('Preguntarle al oferente').click();
  await hasta(() => boton('Ya la envié'), 4000, 'borrador PPR');
  boton('Ya la envié').click();
  await hasta(() => estadoT() === 'Enviada, esperando respuesta', 4000, 'PPR enviada');
  await apiDirecta(`/licitaciones/${LIC}/reiniciar`, 'POST');
  boton('Llegó la respuesta').click(); await espera(20);
  setVal('rTexto', 'Confirmamos la cantidad.'); registrar();
  await hasta(() => $('r-envio-aviso'), 4000, '409 al responder');
  check(ciclo().at(-1).status === 409 && $('r-envio-aviso').textContent === 'Primero marca la consulta como enviada.', `409 con el detail: «${$('r-envio-aviso').textContent}»`);
  check(!!$('rForm') && $('rTexto').value === 'Confirmamos la cantidad.' && !E().querySelector('#rForm [type=submit]').disabled && t.w.document.activeElement === E().querySelector('#rForm [type=submit]'), '409: el formulario sigue con lo escrito');
  check(ciclo().length - nCiclo === 7, `POST del ciclo hechos por la app: ${ciclo().length - nCiclo} (+1 «Ya la envié» antes de recargar)`);

  // H. Repetir la llegada
  $('rep').click();
  HS = structuredClone(esperado.hallazgos);
  await t.llegar(HS);
  check(prog() === pendTxt(N), `tras repetir, ${N} pendientes`);
  muelleBtn('compi').click(); await espera(30);
  check(h1() === titularDe(hC) && estadoT() === '' && !!boton('Preguntarle al oferente'), 'tras repetir, la cantidad baja vuelve sin consulta');
  muelleBtn('billi').click(); await espera(30);
  check(h1() === titularDe(hP) && estadoT() === '' && E().querySelector('.dice>p').textContent.includes(F.clp(hP.pu_ofertado)), 'tras repetir, el precio vuelve al original');
  check((await apiDirecta(`/licitaciones/${LIC}/consultas`)).length === 0, 'la API quedó sin consultas');
}
