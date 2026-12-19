/* Quién decidió qué: antes de decidir, «¿Quién decide?» lleva al registro de Archi (vacío desde el reinicio) y se
   escribe un nombre con tilde y eñe; las decisiones, la subida, la adjudicación y «Repetir la llegada» viajan con X-Autor
   y el registro las cuenta en palabras, con hora y quién. Uni muestra lo aprendido y lo olvida en dos pasos. */
import { YO, latin1, ayudantesRegistro } from '../lib/registro.mjs';

export default async function auditoria(t) {
  const { check, hasta, espera, $, E, h1, prog, boton, muelleBtn, fondo, MOCK, LIC, OFERENTE, apiDirecta, pedidos, autores } = t;
  t.esperables(/En modo ejemplo/);
  await t.arrancar();
  const { F, P, A } = t;
  const { R, regLineas, eventos: eventosEsperados, esperadoRegistro, enRegistro, sinTablas } = await ayudantesRegistro(t);
  let HS = structuredClone(t.esperado.hallazgos);
  const titularDe = h => F.frasesDe(h, HS).titular;
  await t.llegar(HS);

  await flujoQuien();
  await t.decidirTodos(HS);
  if (!MOCK) {
    const api = await apiDirecta(`/licitaciones/${LIC}/hallazgos`);
    check(api.every((h, k) => h.estado === HS[k].estado), `las ${HS.length} decisiones quedaron en la API`);
  }
  await flujoAprendido(HS[0]);
  await t.enDell();
  // la API anota cada evento con la hora al segundo: sin esta pausa, dos eventos del mismo segundo pueden quedar al revés
  await espera(1100);
  if (!MOCK) await subirUna();
  t.elegirClic('aQuien', 'Aqua Montaje');
  boton('Adjudicar').click();
  boton('Sí, adjudicar').click();   // adjudicar pide confirmación
  await hasta(() => E().querySelector('.resp'), 4000, 'adjudicación');
  check(E().querySelector('.resp').textContent.startsWith(`Adjudicado a Aqua Montaje, a nombre de ${t.w.localStorage.getItem('nextbrick.autor')}.`), 'adjudica a nombre de quien decide');
  await flujoRegistro();
  await espera(1100);
  $('rep').click();
  HS = structuredClone(t.esperado.hallazgos);
  await t.llegar(HS);
  await flujoRegistroReiniciado();

  /* La cotización de ejemplo, desde Dell, para que la subida quede en el registro a nombre de quien decide. */
  async function subirUna() {
    $('sumar').click();
    await hasta(() => $('sForm'), 2000, 'formulario de subida');
    t.escribir('sOferente', OFERENTE);
    t.elegirArchivo('sArchivo', t.archivo('cotizacion-ejemplo.csv'));
    E().querySelector('#sForm [type=submit]').click();
    await hasta(() => /^Leí/.test(h1()), 60000, 'resultado de la subida');
    check(autores.find(a => a[0].endsWith('/cotizaciones'))?.[1] === latin1(YO), 'la subida lleva X-Autor');
    muelleBtn('dell').click();
    await t.enDell();
  }


  /* Antes de decidir: el registro (vacío desde la llegada) y el nombre de quien decide. Vuelve a la escena donde estaba. */
  async function flujoQuien() {
    const q = $('quien'), donde = h1();
    check(!q.hidden && !q.disabled && q.textContent === '¿Quién decide?' && q.nextElementSibling === $('sumar'), 'cabecera: «¿Quién decide?» antes de sumar una cotización');
    q.click();
    await hasta(() => $('rQuien'), 2000, 'registro desde la cabecera');
    check(t.w.document.activeElement === $('rQuien'), 'desde «¿Quién decide?», el foco queda en el nombre');
    check(E().querySelector('.lado .nom')?.textContent === 'Archi' && fondo() === P.integrante('archi').fondo && muelleBtn('archi').getAttribute('aria-current') === 'true', 'el registro lo cuenta Archi, con su color y marcado en el muelle');
    await enRegistro();
    check(t.w.document.activeElement === $('rQuien'), 'la lista llega sin quitarle el foco al nombre');
    const { lineas, corte } = await esperadoRegistro();
    check(lineas.length === 0, `antes de decidir no hay nada nuevo (${lineas.length})`);
    const vacio = corte ? 'Todavía no hay nada registrado desde que se repitió la llegada.' : 'Todavía no hay nada registrado en esta licitación.';
    check(h1() === vacio, `registro vacío: «${h1()}»`);
    check(MOCK ? !corte : !!corte, `${MOCK ? 'mock: sin reinicio previo' : 'la API trae el reinicio del inicio de la prueba'}`);
    if (corte) {
      const fu = E().querySelector('#regLista .fu')?.textContent || '';
      check(fu.startsWith('Lo último: se repitió la llegada') && fu.includes('alguien que no dejó su nombre') && fu.includes('Lo de antes sigue guardado'), `corte del reinicio: «${fu.slice(0, 120)}»`);
      boton('verlo también').click();
      const todo = await esperadoRegistro(true);
      check(JSON.stringify(regLineas()) === JSON.stringify(todo.lineas), `«verlo también» muestra todo lo guardado (${todo.lineas.length} líneas)`);
      check(regLineas().at(0)?.[0].startsWith('Se repitió la llegada'), 'lo más reciente primero: el reinicio de la prueba');
    }
    sinTablas('registro vacío');
    const lbl = E().querySelector('label[for=rQuien]');
    check(lbl?.textContent === 'Decides como' && $('rQuien').type === 'text' && $('rQuien').maxLength === A.MAX_AUTOR && $('rQuien').closest('.campo'), 'nombre: «Decides como», campo propio, máx. 40');
    check($('rQuien').value === '' && !E().querySelector('.acc [data-accion=salir-registro]')?.closest('[style*=sticky]'), 'parte sin nombre');
    const volver = boton('Volver →');
    check(!!volver && E().querySelector('.dice').lastElementChild.contains(volver), '«Volver →» va al final del contenido');
    $('rQuien').value = `  ${YO}  `;
    E().querySelector('form.quien [type=submit]').click();
    check($('rQuienOk').textContent === `Listo. Lo que decidas queda a nombre de ${YO}.` && $('rQuien').value === YO, `guardar el nombre: «${$('rQuienOk').textContent}»`);
    check(q.textContent === `Decides como ${YO}` && t.almacen.getItem('nextbrick.autor') === YO && A.autor() === YO, 'la cabecera y localStorage quedan con el nombre');
    volver.click(); await espera(30);
    check(h1() === donde, `«Volver →» regresa a donde estaba («${h1().slice(0, 40)}»)`);
  }

  /* Uni, ya confirmada la partida dudosa: lo aprendido en su panel, y olvidarlo en dos pasos. Termina en Dell. */
  async function flujoAprendido(h0) {
    muelleBtn('uni').click(); await espera(30);
    check(h1() === titularDe(h0) && E().querySelector('.resp').textContent.startsWith('Aprendí esto'), 'Uni: la partida dudosa sigue diciendo «Aprendí esto»');
    const bc = boton('¿De dónde saca esto Uni?'); bc.click();
    await hasta(() => E().querySelector('.apr li'), 3000, 'lo aprendido en el panel de Uni');
    const sins = MOCK ? (await A.sinonimos()).aprendidos : (await apiDirecta('/sinonimos')).aprendidos;
    check(sins.length === 1, `hay un sinónimo aprendido (${sins.length})`);
    const li = E().querySelector('.apr li');
    check(li.querySelector('.apr-t').textContent === `«${h0.texto_original}» → ${h0.codigo}`, `muestra el texto del oferente y el código: «${li.querySelector('.apr-t').textContent}»`);
    check(li.querySelector('small').textContent === `${h0.partida_nombre} · tú, ${R.cuando(sins[0].creado_en)}`, `quién y cuándo: «${li.querySelector('small').textContent}»`);
    if (!MOCK) check(sins[0].autor === YO, `la API guardó el sinónimo a nombre de ${YO} («${sins[0].autor}»)`);
    const n0 = pedidos.length;
    boton('Olvidar').click();
    check(boton('Sí, olvídala') && boton('No') && t.w.document.activeElement === boton('Sí, olvídala') && pedidos.length === n0, 'Olvidar pregunta primero (sin confirm) y no pide nada');
    check(li.isConnected === false && E().querySelector('.apr-p').textContent.startsWith('¿La olvido?'), 'segundo paso: «¿La olvido?…»');
    boton('No').click();
    check(!boton('Sí, olvídala') && t.w.document.activeElement === boton('Olvidar') && pedidos.length === n0, '«No» vuelve atrás sin pedir nada');
    boton('Olvidar').click(); boton('Sí, olvídala').click();
    await hasta(() => !E().querySelector('.apr li') && E().querySelector('#aprendi small[role=status]'), 3000, 'olvidado');
    check(E().querySelector('#aprendi small').textContent === `Listo, olvidé «${h0.texto_original}». Si vuelve a aparecer, te pregunto de nuevo.`, 'Uni confirma que lo olvidó');
    check(!$('como').hidden && E().querySelector('.resp').textContent === F.frasesDe({ ...h0, sinonimo_aprendido: null }, HS).rok, 'la escena deja de decir «Aprendí esto» y el panel sigue abierto');
    if (!MOCK) {
      check(pedidos.includes(`DELETE /api/estudio/sinonimos/${sins[0].id}`), 'llama a DELETE /sinonimos/{id}');
      check((await apiDirecta('/sinonimos')).aprendidos.length === 0, 'la API ya no tiene sinónimos aprendidos');
      check((await apiDirecta(`/licitaciones/${LIC}/hallazgos`))[0].sinonimo_aprendido === null, 'el hallazgo queda confirmado, sin sinónimo');
      check(autores.find(a => a[0].startsWith('DELETE /api/estudio/sinonimos/'))?.[1] === latin1(YO), 'DELETE lleva X-Autor');
    }
    h0.sinonimo_aprendido = null;
    bc.click(); await espera(30);
    check(E().querySelector('#aprendi').textContent.includes('Todavía nada'), 'al volver a abrir el panel: «Todavía nada»');
    muelleBtn('dell').click();
  }

  /* Tras adjudicar: el registro desde Dell, en palabras, con hora y quién. */
  async function flujoRegistro() {
    const link = [...E().querySelectorAll('.fu button')].find(b => b.textContent === 'Ver quién decidió qué');
    check(!!link && !link.closest('.acc'), 'Dell: «Ver quién decidió qué» es un enlace discreto, fuera de las acciones');
    link.click();
    await enRegistro();
    const { lineas, corte } = await esperadoRegistro(), vistas = regLineas();
    check(h1() === 'Esto es lo que quedó registrado.', `registro: «${h1()}»`);
    check(JSON.stringify(vistas) === JSON.stringify(lineas), `las líneas son las de la API en palabras (${vistas.length} de ${lineas.length})`);
    if (JSON.stringify(vistas) !== JSON.stringify(lineas)) console.log(vistas.slice(0, 4), lineas.slice(0, 4));
    const txt = vistas.map(v => v[0]);
    check(txt[0] === 'Adjudicaste a Aqua Montaje.', `lo más reciente primero: «${txt[0]}»`);
    check(txt.includes(`Confirmaste que «${HS[0].texto_original}» es ${HS[0].partida_nombre.charAt(0).toLowerCase() + HS[0].partida_nombre.slice(1)}, y Uni lo aprendió.`), 'la partida dudosa: confirmada y aprendida, en una sola frase');
    check(txt.includes('Descartaste el aviso de que Redes cubicó menos en cañería PVC 110 mm alcantarillado.'), 'el descarte de la cantidad baja de Redes');
    check(txt.includes('Tomaste en cuenta el historial de Redes.') && txt.includes('Dejaste fuera el historial de Instala Sur.'), 'las fichas: «Tomaste en cuenta» / «Dejaste fuera»');
    if (!MOCK) check(txt.some(x => x.startsWith(`Sumaste la cotización de ${OFERENTE}: Uni leyó`)), 'la subida de la cotización');
    check(vistas.every(v => /^\d\d:\d\d · tú$/.test(v[1])), `cada línea con hora y «tú» (${vistas[0]?.[1]})`);
    check(!E().querySelector('#regLista h2'), 'todo es de hoy: sin agrupar por día');
    if (MOCK) check(!corte && !E().querySelector('#regLista .fu'), 'mock: sin reinicio anterior, sin corte');
    else check(!!corte && E().querySelector('#regLista .fu')?.textContent.startsWith('Antes de eso: '), 'al final, el corte del reinicio anterior');
    sinTablas('registro');
    if (!MOCK) {
      const ev = await eventosEsperados(), k = ev.findLastIndex(e => e.accion === 'reiniciar'), mios = ev.slice(k + 1);
      check(mios.length > 9 && mios.every(e => e.autor === YO), `la API anotó todo a nombre de ${YO} (${mios.length} eventos)`);
      const escrituras = autores.filter(a => !a[0].includes('/consulta'));
      check(escrituras.length > 0 && escrituras.every(a => a[1] === latin1(YO)), `todo POST/DELETE lleva X-Autor en UTF-8 (${escrituras.length})`);
    }
    boton('Volver →').click();
    await hasta(() => h1().startsWith('Con tu criterio'), 4000, 'de vuelta en Dell');
  }

  /* Tras «Repetir la llegada»: el registro queda vacío desde ahí, con el reinicio a tu nombre. */
  async function flujoRegistroReiniciado() {
    $('quien').click();
    await enRegistro();
    check(h1() === 'Todavía no hay nada registrado desde que se repitió la llegada.', `tras repetir la llegada: «${h1()}»`);
    const fu = E().querySelector('#regLista .fu')?.textContent || '';
    check(fu.startsWith('Lo último: repetiste la llegada y se borró todo: ') && fu.includes('la adjudicación a Aqua Montaje') && fu.includes('· tú)'), `el reinicio queda anotado: «${fu.slice(0, 140)}»`);
    check(regLineas().length === 0, `sin líneas desde el reinicio (${JSON.stringify(regLineas())})`);
    boton('Volver →').click(); await espera(30);
  }
}
