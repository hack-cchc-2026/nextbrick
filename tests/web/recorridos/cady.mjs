/* Cady desde lo adjudicado (pasos 07–10): tras adjudicar en Dell, Cady parte de GET /api/cad/inicio (VIT, lotes y lote
   inicial de la licitación) y manda licitacion y preset en /verificar, /svg y /dxf; la frase de adjudicación, la de
   relación, lotes.mensaje y aviso_region a la vista. Con /inicio caído, lo fijo (Reintentar vuelve a preguntar). El
   informe de cada lote (lo que no cumple primero, normas que cumplen plegadas, comparación entre regímenes, complementos
   y su costo, DXF), el selector de lote con teclado y clic, régimen y vista 3D sin otro /verificar, respuestas viejas
   descartadas, errores 404/422/500 legibles, salir mientras calcula, y cambiar de criterio en Dell. Contra la API,
   además: Eléctricas (sin lotes en la Región del Maule) y una licitación creada desde la web, cada una en una página nueva. */
import { ayudantesCady, LOTE0, primeraOracion, sinRutas, textoLote } from '../lib/cady.mjs';

export default async function cady(t) {
  const { check, hasta, espera, $, E, h1, boton, muelleBtn, fondo, MOCK, LIC, VIT, BASE, apiDirecta, pedidos, errores, nativeFetch,
    opcionesDe, opcion, valorDe, expandido, activaDe, tecla, elegirClic, elegirTeclado, cambiosDe, aria, antes, nVerificar, cadPedidos, bajar } = t;
  if (!(await t.nativeFetch('http://127.0.0.1:8765/autocad/estado').then(() => false, () => true)))
    throw new Error('Hay algo escuchando en 127.0.0.1:8765 (¿el puente de AutoCAD?): apágalo antes de correr este recorrido.');
  const K = ayudantesCady(t);
  const { cadDirecta, inicioDirecto, lotesDe, historiaDe, nInicio, ultimoCuerpo, img, imgUrl, noCumple, cumple, abierta, regimenAct, cambiarLote, aCady } = K;
  const cadLotes = t.cadLotes;
  t.esperables(/El módulo cad todavía no está disponible|No existe el lote|Régimen desconocido|Datos con forma inesperada|En modo ejemplo solo está El Quisco/);
  await t.arrancar();
  const { F, C, P } = t;
  const VIT0 = await K.vitDe(VIT);   // el titular nombra la vivienda
  await t.llegar(t.esperado.hallazgos);
  await K.adjudicar('Aqua Montaje');
  await flujoCady();
  if (!MOCK) await otrasLicitaciones();

  /* Cady con el resultado r del lote k.lote. k: {lote, regimen, vista, ini (la respuesta de /inicio, o null: lo fijo),
     sin (true: /inicio no respondió), lic (la licitación; por omisión LIC)}. */
  async function informeCady(r, k, etiqueta) {
    const g = r[k.regimen];
    await hasta(() => h1() === C.titular(g, VIT0) && regimenAct() === k.regimen && valorDe('cLote') === k.lote && abierta() === k.vista, 6000, `Cady ${etiqueta}`);
    const u = imgUrl(), lic = k.lic || LIC;
    const conLic = q => k.sin ? !q.has('licitacion') && !q.has('preset') : q.get('licitacion') === lic && q.get('preset') === K.presetAct;
    if (MOCK) check(u.pathname === `/mock/cad/${k.vista}-${k.regimen}.svg`, `${etiqueta}: plano del mock (${u.pathname})`);
    else check(u.pathname === '/api/cad/svg' && u.searchParams.get('vit') === VIT && u.searchParams.get('lote') === k.lote
      && u.searchParams.get('regimen') === k.regimen && u.searchParams.get('vista') === k.vista && conLic(u.searchParams), `${etiqueta}: plano por /api/cad/svg (${u.search})`);
    check(img().getAttribute('loading') === 'lazy' && img().getAttribute('decoding') === 'async', `${etiqueta}: <img> lazy y async`);
    check([...E().querySelectorAll('svg')].every(s => s.closest('.mono')), `${etiqueta}: no se inyecta SVG del motor`);
    const items = [...E().querySelectorAll('.dice > .chq li')];
    // la región aprobada, con su nombre (valor_texto), y ningún código de región a la vista
    const cob = [...(g.chequeos || [])].find(c => c.id === 'cobertura_regional' && c.valor_texto);
    if (cob) check([...E().querySelectorAll('.dice .chq li')].some(li => li.textContent.includes(`Lote: ${cob.valor_texto}`)), `${etiqueta}: región aprobada con su nombre («${cob.valor_texto}»)`);
    check(!/región \d\d/i.test(E().textContent), `${etiqueta}: ningún «región 05» a la vista`);
    const nc = noCumple(g);
    check(items.length >= nc.length && nc.every((c, i) => items[i].textContent.includes(c.frase)), `${etiqueta}: primero los ${nc.length} que no cumplen, con su frase`);
    check(nc.every((c, i) => items[i].querySelector('.est')?.textContent.length > 2), `${etiqueta}: estado con palabra`);
    const det = E().querySelector('details.refpub');
    const nok = cumple(g).length;
    check(!!det && !det.open && det.querySelector('summary').textContent === (nok === 1 ? '1 norma cumple' : `${nok} normas cumplen`), `${etiqueta}: «${det?.querySelector('summary').textContent}» plegado`);
    const difieren = r.veredictos.general !== r.veredictos.art_6_2_9;
    check(E().textContent.includes(r.comparacion) === difieren, `${etiqueta}: comparación ${difieren ? 'presente' : 'ausente'}`);
    check(E().querySelector('.fu')?.textContent.includes(g.origen_lote.etiqueta), `${etiqueta}: origen del lote «${g.origen_lote.etiqueta}»`);
    const dxf = [...E().querySelectorAll('a')].find(a => a.textContent === 'Descargar DXF');
    if (MOCK) check(!dxf, `${etiqueta}: sin DXF en modo ejemplo`);
    else check(dxf && new URL(dxf.href).pathname === '/api/cad/dxf' && new URL(dxf.href).searchParams.get('regimen') === k.regimen
      && new URL(dxf.href).searchParams.get('lote') === k.lote && conLic(new URL(dxf.href).searchParams), `${etiqueta}: enlace Descargar DXF (${dxf && new URL(dxf.href).search})`);
    check([...E().querySelectorAll('.dice a')].every(a => /^https?:/.test(a.href)), `${etiqueta}: enlaces solo http(s)`);
    check(!E().querySelector('[data-accion=decidir]') && !E().querySelector('[data-d]'), `${etiqueta}: Cady no pide decisiones`);
    const fichas = g.fichas || [];
    const lis = [...E().querySelectorAll('.dice > .chq')].at(-1);
    if (fichas.length) {
      check(lis.querySelectorAll('li').length === fichas.length && fichas.every(f => lis.textContent.includes(f.titulo)), `${etiqueta}: ${fichas.length} complementos`);
      check(!g.precios_ficticios || [...lis.querySelectorAll('.uf')].every(x => x.textContent.includes(g.etiqueta_precios)), `${etiqueta}: cada costo con «${g.etiqueta_precios}»`);
      check(E().textContent.includes(`Total: ${F.num(g.costo_complementos_uf, 2)} UF`), `${etiqueta}: total en UF`);
    } else check(E().textContent.includes('El lote no le pide complementos'), `${etiqueta}: sin complementos`);
    // lo de /inicio: contexto bajo el título, lo que dice de los lotes y si el lote es de otra región
    const dice = E().querySelector('.dice'), h = dice.querySelector('h1');
    const ctx = [...dice.children].find(x => x.classList.contains('pesos') && antes(h, x) && antes(x, dice.querySelector('.crit')));
    const sinNota = !E().textContent.includes('No pude leer la licitación');
    if (k.ini) {
      // las frase_corta de /inicio (si la relación no trae la suya, su primera oración); la frase entera va en el panel
      const esperado = [k.ini.licitacion.adjudicacion_frase, k.ini.relacion.frase_corta ?? primeraOracion(k.ini.relacion.frase),
        k.ini.proyecto_tipo?.frase_corta, ...(k.ini.avisos || [])].filter(Boolean).join(' ');
      check(ctx?.textContent === esperado && sinNota, `${etiqueta}: bajo el título, adjudicación, relación y vivienda («${ctx?.textContent.slice(0, 90)}…»)`);
      const m = k.ini.lotes, mm = [...dice.querySelectorAll('.crit ~ p')].find(x => x.textContent === sinRutas(m.mensaje));
      check(!!mm && mm.classList.contains(m.hay_en_region ? 'pesos' : 'aviso') && !mm.textContent.includes('/comparar') && antes(dice.querySelector('.crit'), mm),
        `${etiqueta}: lotes.mensaje bajo el selector, como ${m.hay_en_region ? 'nota' : 'aviso'} y sin rutas de la API («${mm?.textContent.slice(0, 70)}…»)`);
      // cómo ordena los lotes: pesos.frase, solo si parte del criterio no se mide en un lote (el «integral»)
      const pf = k.ini.pesos?.no_aplican?.length ? k.ini.pesos.frase : null, pv = [...dice.querySelectorAll('.crit ~ p')].some(x => x.textContent === k.ini.pesos?.frase);
      check(pf ? pv : !pv, `${etiqueta}: pesos.frase ${pf ? 'a la vista' : 'ausente (todo el criterio se mide en el lote)'}`);
      // aviso_region, salvo que la región no tenga lotes: eso ya lo dice lotes.mensaje (un solo aviso, no dos casi iguales)
      const av = r.licitacion?.aviso_region, vav = av && m.hay_en_region !== false;
      check(vav ? [...dice.querySelectorAll('.pesos')].some(x => x.textContent === av) : !E().textContent.includes('El lote está en la ') && !(av && E().textContent.includes(av)),
        `${etiqueta}: aviso_region ${vav ? 'a la vista' : av ? 'callado (ya lo dice el aviso de que no hay lotes en la región)' : 'ausente (el lote es de la región)'}`);
      check(r.licitacion?.id === lic && r.licitacion?.preset === K.presetAct, `${etiqueta}: el resultado es de ${lic} con ${K.presetAct}`);
    } else if (k.sin) {
      check(ctx?.textContent.startsWith('No pude leer la licitación') && !dice.querySelector('.aviso'), `${etiqueta}: dice que no pudo leer la licitación (lo fijo)`);
    } else check(!ctx && sinNota && !dice.querySelector('.aviso'), `${etiqueta}: sin contexto de licitación (modo ejemplo)`);
    if (k.lotes) {
      check(JSON.stringify(opcionesDe('cLote').map(o => o.dataset.valor)) === JSON.stringify(k.lotes.map(l => l.id)), `${etiqueta}: el selector trae los ${k.lotes.length} lotes en su orden`);
      check(opcionesDe('cLote').every((o, i) => o.textContent === textoLote(k.lotes[i])), `${etiqueta}: opciones con el nombre del lote${k.lotes.some(l => l.fuera_de_region) ? ' y «otra región»' : ''}`);
    }
  }
  async function flujoCady() {
    check(!!boton('Ahora, ¿qué le pide el lote? →'), 'tras adjudicar, un paso claro hacia Cady');
    let v0, i0;
    if (!MOCK) {
      // /inicio caído (503 dos veces) y /vit 503: error legible; Reintentar vuelve a preguntar por /inicio y cae a lo fijo
      const iC0 = nInicio(), c0 = K.cadCuerpos.length;
      K.cadFalla['/api/cad/inicio'] = [{ status: 503, cuerpo: { estado: 'pendiente', modulo: 'cad' } }, { status: 503, cuerpo: { estado: 'pendiente', modulo: 'cad' } }];
      K.cadFalla['/api/cad/vit'] = [{ status: 503, cuerpo: { estado: 'pendiente', modulo: 'cad' } }];
      const eAntes = errores.length;
      boton('Ahora, ¿qué le pide el lote? →').click();
      await hasta(() => E().querySelector('[role=alert]'), 4000, 'cad pendiente');
      check(h1() === 'Cady no pudo traer los lotes.' && E().querySelector('[role=alert] p').textContent === 'El módulo cad todavía no está disponible en la API.', `cad no disponible: «${E().querySelector('[role=alert] p').textContent}»`);
      check(nInicio() - iC0 === 1, 'al abrir Cady se pide /inicio');
      boton('Reintentar').click();
      const todos = await cadLotes();
      const kf = { lote: LOTE0, regimen: 'general', vista: 'planta', ini: null, sin: true, lotes: todos.map(l => ({ ...l, fuera_de_region: undefined })) };
      await informeCady(await cadDirecta(LOTE0, { sin: true }), kf, '/inicio caído: lo fijo');
      check(nInicio() - iC0 === 2, `Reintentar vuelve a preguntar por /inicio (${nInicio() - iC0})`);
      check(K.cadCuerpos.length - c0 === 1 && !('licitacion' in ultimoCuerpo()) && !('preset' in ultimoCuerpo()) && ultimoCuerpo().vit === VIT, `/inicio caído: /verificar como antes, sin licitación (${JSON.stringify(ultimoCuerpo())})`);
      check(errores.length - eAntes === 1, `/inicio caído: un solo error en consola, el de /vit (${errores.length - eAntes})`);
      E().querySelector('.lado [data-accion=como]').click();
      check(!$('como').textContent.includes('De esta licitación'), '/inicio caído: el panel no habla de la licitación');
      // al volver a entrar, /inicio responde
      v0 = nVerificar(); i0 = nInicio();
      await aCady();
    } else { v0 = nVerificar(); i0 = nInicio(); boton('Ahora, ¿qué le pide el lote? →').click(); }
    const ini = MOCK ? null : await inicioDirecto();
    const lotes = MOCK ? await cadLotes() : await lotesDe(ini);
    const L0 = MOCK ? LOTE0 : ini.lotes.lote_inicial;
    const k = { lote: L0, regimen: 'general', vista: 'planta', ini, lotes };
    const r0 = await cadDirecta(L0);
    await informeCady(r0, k, `Cady, ${L0}, norma general`);
    check(fondo() === P.integrante('cady').fondo, 'fondo de Cady');
    check(muelleBtn('cady').getAttribute('aria-current') === 'true' && muelleBtn('cady').dataset.e === 'listo', 'muelle marca a Cady, lista');
    if (MOCK) {
      check(nVerificar() - v0 === 1, `abrir Cady: 1 /verificar (${nVerificar() - v0})`);
      check(pedidos.filter(p => /\/(api|mock)\/cad\/lotes/.test(p)).length === 1, 'lotes se piden una vez');
      check(!pedidos.some(p => p.includes('/inicio')), 'modo ejemplo: no pide /inicio');
    } else {
      check(nVerificar() - v0 === 1 && nInicio() - i0 === 1, `al volver a entrar: 1 /inicio y 1 /verificar (${nInicio() - i0}, ${nVerificar() - v0})`);
      i0 = nInicio();
      check(K.cadUrls.at(-1).searchParams.get('licitacion') === LIC && K.cadUrls.at(-1).searchParams.get('preset') === K.presetAct, `/inicio con licitación y criterio (${K.cadUrls.at(-1).search})`);
      const b = ultimoCuerpo();
      check(b.vit === ini.proyecto_tipo.vit.id && b.lote === ini.lotes.lote_inicial && b.licitacion === LIC && b.preset === K.presetAct && b.regimen === 'ambos',
        `/verificar con la VIT y el lote inicial de /inicio, la licitación y el criterio (${JSON.stringify(b)})`);
      check(E().querySelector('.cod').textContent.includes(`VIT ${ini.proyecto_tipo.vit.nombre} (${ini.proyecto_tipo.vit.fabricante})`), 'la VIT de /inicio en la cabecera');
      check(ini.licitacion.adjudicada && ini.licitacion.adjudicacion_frase === 'Adjudicada a Aqua Montaje.', `/inicio ve la adjudicación: «${ini.licitacion.adjudicacion_frase}»`);
      check(lotes.length < (await cadLotes()).length && lotes.every(l => !l.fuera_de_region), `Sanitarias: solo los ${lotes.length} lotes de su región`);
    }
    {
      // la historia en una línea, sin repetir el veredicto: si parte con «… cabe …», la oración siguiente
      const hist = await historiaDe(L0), p1 = primeraOracion(hist), una = E().querySelector('.pesos.una')?.textContent;
      const esperada = /\bcabe\b/i.test(p1) ? primeraOracion(hist.slice(p1.length).trim()) || p1 : p1;
      check(una === esperada && (!/\bcabe\b/i.test(p1) || !una.includes(p1)), `historia del lote en una línea, sin el veredicto («${una?.slice(0, 60)}»)`);
    }
    aria('cLote', 'Lote', lotes.map(l => l.id), L0, 'selector de lote');
    check($('cLote-e')?.textContent === 'Lote' && !$('cLote-e').classList.contains('oculta'), 'la etiqueta «Lote» se ve');
    {
      // teclado sin elegir: abrir, mover, Escape; nada pide /verificar
      const vT = nVerificar(), b = $('cLote'), cambios = cambiosDe('cLote');
      b.focus();
      let ev = tecla('cLote', 'ArrowDown');
      check(expandido('cLote') && !$('cLote-l').hidden && ev.defaultPrevented, 'lote: ↓ abre la lista');
      check(activaDe('cLote')?.dataset.valor === L0 && activaDe('cLote').hasAttribute('data-activa'), 'lote: al abrir, la activa es la elegida');
      tecla('cLote', 'ArrowDown');
      check(activaDe('cLote') === opcionesDe('cLote')[1] && opcionesDe('cLote').filter(o => o.hasAttribute('data-activa')).length === 1, 'lote: ↓ mueve a la siguiente (una sola marcada)');
      tecla('cLote', 'End');
      check(activaDe('cLote') === opcionesDe('cLote').at(-1), 'lote: Fin va a la última');
      tecla('cLote', 'ArrowDown');
      check(activaDe('cLote') === opcionesDe('cLote').at(-1), 'lote: ↓ en la última no da la vuelta');
      tecla('cLote', 'Home');
      check(activaDe('cLote') === opcionesDe('cLote')[0], 'lote: Inicio va a la primera');
      tecla('cLote', 'ArrowUp');
      check(activaDe('cLote') === opcionesDe('cLote')[0], 'lote: ↑ en la primera se queda');
      if (lotes.some(l => l.id === 'puerto-varas-01')) {   // con todos los lotes (modo ejemplo): escribir salta
        tecla('cLote', 'p');
        check(activaDe('cLote')?.dataset.valor === 'puerto-varas-01', `lote: «p» salta a Puerto Varas (${activaDe('cLote')?.dataset.valor})`);
        tecla('cLote', 'p');
        check(activaDe('cLote')?.dataset.valor === 'puerto-varas-02', `lote: otra «p» pasa a la siguiente que empieza así (${activaDe('cLote')?.dataset.valor})`);
        tecla('cLote', 'q');
        check(activaDe('cLote')?.dataset.valor === 'puerto-varas-02', 'lote: «ppq» seguidas no calza con nada y no se mueve');
        await espera(750);
        tecla('cLote', 'l'); tecla('cLote', 'a');
        check(activaDe('cLote')?.dataset.valor === 'lo-barnechea-02', `lote: «la» seguidas salta a La Dehesa (${activaDe('cLote')?.dataset.valor})`);
      } else {   // los de El Quisco: «e» recorre los que empiezan así
        const sigE = opcionesDe('cLote').slice(1).find(o => /^e/i.test(o.textContent));   // con los de Quilpué entre medio
        tecla('cLote', 'e');
        check(activaDe('cLote') === sigE, `lote: «e» pasa al siguiente que empieza así (${activaDe('cLote')?.dataset.valor})`);
      }
      opcionesDe('cLote')[3].dispatchEvent(new t.w.MouseEvent('mouseover', { bubbles: true }));
      check(activaDe('cLote') === opcionesDe('cLote')[3] && opcionesDe('cLote').filter(o => o.hasAttribute('data-activa')).length === 1, 'lote: el puntero marca la opción bajo él');
      const md = new t.w.MouseEvent('mousedown', { bubbles: true, cancelable: true });
      opcionesDe('cLote')[3].dispatchEvent(md);
      check(md.defaultPrevented, 'lote: mousedown en la lista no le quita el foco al botón');
      ev = tecla('cLote', 'Escape');
      check(!expandido('cLote') && $('cLote-l').hidden && !b.hasAttribute('aria-activedescendant') && !E().querySelector('[data-activa]'), 'lote: Escape cierra');
      check(t.w.document.activeElement === b && valorDe('cLote') === L0, 'lote: Escape deja el foco en el botón y el valor igual');
      tecla('cLote', 'Enter');
      check(expandido('cLote'), 'lote: Enter abre');
      tecla('cLote', 'Enter');
      check(!expandido('cLote') && valorDe('cLote') === L0 && cambios.v === 0, 'lote: Enter sobre la misma opción cierra sin cambiar');
      tecla('cLote', ' ');
      check(expandido('cLote'), 'lote: Espacio abre');
      ev = tecla('cLote', 'Tab');
      check(!expandido('cLote') && !ev.defaultPrevented && valorDe('cLote') === L0, 'lote: Tab cierra sin elegir y deja pasar el foco');
      b.click();
      check(expandido('cLote'), 'lote: clic abre');
      b.click();
      check(!expandido('cLote'), 'lote: otro clic cierra');
      b.click();
      $('muelle').dispatchEvent(new t.w.MouseEvent('pointerdown', { bubbles: true }));
      check(!expandido('cLote'), 'lote: clic fuera cierra');
      b.click();
      E().dispatchEvent(new t.w.Event('scroll'));
      check(expandido('cLote'), 'lote: el scroll de la escena ya no cierra la lista'); tecla('cLote', 'Escape');
      check(nVerificar() === vT && cambios.v === 0, `lote: abrir, mover y cerrar no pide /verificar (${nVerificar() - vT})`);
    }
    E().querySelector('.lado [data-accion=como]').click();
    check(!$('como').hidden && boton('¿De dónde saca esto Cady?'), '«¿De dónde saca esto Cady?»');
    if (ini) check($('como').textContent.includes(`De esta licitación${ini.relacion.frase}`), 'el panel trae la relación con la licitación, entera');
    else check(!$('como').textContent.includes('De esta licitación'), 'modo ejemplo: el panel no habla de la licitación');
    // régimen: no repite el pedido
    bajar();
    E().querySelector('[data-r=art_6_2_9]').click();
    k.regimen = 'art_6_2_9';
    await informeCady(r0, k, `Cady, ${L0}, art. 6.2.9`);
    check(t.scroll === 400, 'cambiar de régimen no mueve el scroll');
    check(nVerificar() - v0 === 1 && nInicio() - i0 === 0, `cambiar de régimen: sin otro /verificar ni /inicio (${nVerificar() - v0}, ${nInicio() - i0})`);
    // vista 3D: solo cambia la imagen
    E().querySelector('[data-v=isometrica]').click(); k.vista = 'isometrica';
    await informeCady(r0, k, 'Cady, vista 3D');
    check(nVerificar() - v0 === 1, 'abrir la vista 3D: sin otro /verificar');
    E().querySelector('[data-v=planta]').click(); k.vista = 'planta';
    await hasta(() => abierta() === 'planta', 2000, 'planta');
    if (MOCK) {
      cambiarLote('el-quisco-02');
      await hasta(() => E().querySelector('[role=alert]'), 3000, 'otro lote en mock');
      check(/^En modo ejemplo solo está El Quisco/.test(E().querySelector('[role=alert] p').textContent), `mock, otro lote: «${E().querySelector('[role=alert] p').textContent}»`);
      check(!!$('cLote') && !!boton('Reintentar'), 'el error deja elegir otro lote o reintentar');
      check(valorDe('cLote') === 'el-quisco-02' && t.w.document.activeElement?.id === 'cLote', 'tras el error, el selector muestra el lote pedido y conserva el foco');
      cambiarLote(L0);
      await informeCady(r0, k, 'mock, de vuelta a el-quisco-01');
      check(nVerificar() - v0 === 1, 'volver al lote del mock: sin otro pedido');
    } else {
      const otros = lotes.map(l => l.id).filter(x => x !== L0);
      // cambiar de lote con el teclado: un /verificar, con la licitación; volver: ninguno
      const L1 = otros.at(-1), r1 = await cadDirecta(L1);
      elegirTeclado('cLote', L1); k.lote = L1;
      await hasta(() => E().querySelector('[aria-busy=true]'), 2000, 'cargando el lote');
      check(valorDe('cLote') === L1 && t.w.document.activeElement?.id === 'cLote', 'mientras calcula, el selector ya muestra el lote nuevo y tiene el foco');
      check(muelleBtn('cady').dataset.e === 'trabaja', 'mientras calcula, Cady trabaja en el muelle');
      await informeCady(r1, k, `Cady, ${L1}`);
      check(nVerificar() - v0 === 2 && ultimoCuerpo().lote === L1 && ultimoCuerpo().licitacion === LIC && ultimoCuerpo().preset === K.presetAct, `cambiar de lote: 1 /verificar más, con la licitación (${nVerificar() - v0})`);
      check(t.w.document.activeElement?.id === 'cLote', 'el foco queda en el selector de lote');
      cambiarLote(L0); k.lote = L0;
      await informeCady(r0, k, `Cady, de vuelta a ${L0}`);
      check(nVerificar() - v0 === 2, 'volver a un lote ya visto (con clic): sin otro /verificar');
      check(t.w.document.activeElement?.id === 'cLote', 'tras elegir con clic, el foco vuelve al selector de lote');
      aria('cLote', 'Lote', lotes.map(l => l.id), L0, 'selector de lote tras re-render');
      // Espacio también elige: el siguiente de la lista, un /verificar
      $('cLote').focus(); tecla('cLote', 'ArrowDown'); tecla('cLote', 'ArrowDown'); tecla('cLote', ' ');
      const L2 = lotes[lotes.findIndex(l => l.id === L0) + 1].id; k.lote = L2;
      await informeCady(await cadDirecta(L2), k, `Cady, ${L2} (Espacio)`);
      check(nVerificar() - v0 === 3, `elegir con Espacio: 1 /verificar más (${nVerificar() - v0})`);
      cambiarLote(L0); k.lote = L0;
      await informeCady(r0, k, `Cady, de vuelta a ${L0} otra vez`);
      // respuesta vieja: cambiar de lote mientras llega la anterior
      const lenta = otros.find(x => x !== L1 && x !== L2);
      K.cadDemora[`verificar|${lenta}`] = 500;
      cambiarLote(lenta); await espera(30); cambiarLote(L1); k.lote = L1;
      await informeCady(r1, k, 'Cady, cambio rápido de lote');
      await espera(650);
      check(h1() === C.titular(r1[k.regimen], VIT0) && valorDe('cLote') === L1, `la respuesta vieja (${lenta}) se descarta`);
      check(nInicio() - i0 === 0, `cambiar de lote no vuelve a pedir /inicio (${nInicio() - i0})`);

      // ---- cambio de criterio en Dell y vuelta a Cady: otro /inicio, y /verificar, /svg y /dxf con el criterio nuevo ----
      muelleBtn('dell').click();
      await hasta(() => h1().startsWith('Con tu criterio') && E().querySelector('[data-p=precio]'), 4000, 'Dell');
      E().querySelector('[data-p=precio]').click();
      await hasta(() => E().querySelector('[data-p][aria-pressed=true]')?.dataset.p === 'precio', 3000, 'criterio precio');
      K.presetAct = 'precio';
      const iP = nInicio(), vP = nVerificar();
      const iniP = await inicioDirecto();
      k.ini = iniP; k.lotes = await lotesDe(iniP);
      if (!k.lotes.some(l => l.id === k.lote)) k.lote = iniP.lotes.lote_inicial;
      muelleBtn('cady').click();
      await informeCady(await cadDirecta(k.lote), k, 'Cady con el criterio precio');
      check(nInicio() - iP === 1 && K.cadUrls.at(-1).searchParams.get('preset') === 'precio', `otro criterio: un /inicio más, con preset=precio (${nInicio() - iP})`);
      check(nVerificar() - vP === 1 && ultimoCuerpo().preset === 'precio' && ultimoCuerpo().lote === k.lote, `otro criterio: el lote a la vista se vuelve a pedir con preset=precio (${JSON.stringify(ultimoCuerpo())})`);
      check(valorDe('cLote') === L1, 'otro criterio: el lote elegido se queda (sigue entre los candidatos)');
      // errores del /verificar: 404, 422, 500 legibles; Reintentar vuelve a pedir
      const LE = k.lotes.map(l => l.id).find(x => x !== k.lote), LA = k.lote, rA = await cadDirecta(LA);
      for (const [status, detalle] of [[404, "No existe el lote 'x'"], [422, 'Régimen desconocido «x»'], [500, 'Datos con forma inesperada: x']]) {
        K.cadFalla[`verificar|${LE}`] = [{ status, cuerpo: { detail: detalle } }];
        cambiarLote(LE);
        await hasta(() => E().querySelector('[role=alert]'), 3000, `error ${status}`);
        check(h1() === `No pude revisar ${C.laVivienda(VIT0)} en este lote.` && E().querySelector('[role=alert] p').textContent === `${detalle}.`, `error ${status}: «${E().querySelector('[role=alert] p').textContent}»`);
        if (status < 500) { cambiarLote(LA); await hasta(() => h1() === C.titular(rA[k.regimen], VIT0), 3000, 'vuelve'); }
      }
      const antesR = nVerificar(), antesI = nInicio();
      boton('Reintentar').click(); k.lote = LE;
      await informeCady(await cadDirecta(LE), k, 'Cady, tras Reintentar');
      check(nVerificar() - antesR === 1 && nInicio() === antesI, 'Reintentar vuelve a pedir el /verificar que falló (y no /inicio, que respondió)');
      // salir de Cady mientras calcula: el muelle no queda con Cady trabajando; al volver, no repite el pedido
      const LS = k.lotes.map(l => l.id).find(x => x !== LA && x !== LE);
      K.cadDemora[`verificar|${LS}`] = 300;
      cambiarLote(LS); k.lote = LS;
      await espera(30); muelleBtn('dell').click();
      await hasta(() => h1().startsWith('Con tu criterio'), 3000, 'Dell');
      await espera(450);
      check(muelleBtn('cady').dataset.e === 'listo' && h1().startsWith('Con tu criterio'), `salir mientras calcula: Cady queda «${muelleBtn('cady').dataset.e}» y la escena sigue en Dell`);
      const antesV = nVerificar();
      muelleBtn('cady').click();
      await informeCady(await cadDirecta(LS), k, 'Cady, al volver');
      check(nVerificar() === antesV && nInicio() === antesI, 'al volver con el mismo criterio, ni /inicio ni el lote ya calculado se piden de nuevo');
      // de vuelta al criterio equilibrado para lo que sigue
      muelleBtn('dell').click();
      await hasta(() => h1().startsWith('Con tu criterio') && E().querySelector('[data-p=equilibrado]'), 4000, 'Dell');
      E().querySelector('[data-p=equilibrado]').click();
      await hasta(() => E().querySelector('[data-p][aria-pressed=true]')?.dataset.p === 'equilibrado', 3000, 'criterio equilibrado');
      K.presetAct = 'equilibrado'; k.ini = ini; k.lotes = lotes;
      muelleBtn('cady').click();
      await informeCady(await cadDirecta(LS), k, 'Cady, de vuelta al criterio equilibrado');
    }
    if (MOCK) check(!$('cVit'), 'modo ejemplo: una sola vivienda, sin selector de vivienda');
    else {
      // otra vivienda (el edificio de 5 pisos): otro /inicio con vit, sus lotes con su semáforo, el mejor lote y el titular la nombra
      const V5 = 'baumax-edificio-5p', v5 = await K.vitDe(V5), i5 = nInicio();
      check(opcionesDe('cVit').some(o => o.dataset.valor === V5), 'el selector de vivienda trae el edificio de 5 pisos');
      const ini5 = await (await nativeFetch(`${BASE}api/cad/inicio?licitacion=${LIC}&preset=${K.presetAct}&vit=${V5}`)).json();
      // si el lote a la vista le sirve al edificio, se queda; si no, va al mejor para él (el lote inicial de /inicio)
      const sirve = ['verde', 'amarillo'].includes(ini5.lotes.candidatos.find(c => c.lote === valorDe('cLote'))?.semaforo);
      const L5 = sirve ? valorDe('cLote') : ini5.lotes.lote_inicial, lotes5 = await lotesDe(ini5), reg = regimenAct();
      const r5 = await (await nativeFetch(`${BASE}api/cad/verificar`, { method: 'POST', headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ vit: V5, lote: L5, regimen: 'ambos', svg: false, isometrico: false, licitacion: LIC, preset: K.presetAct }) })).json();
      elegirClic('cVit', V5);
      await hasta(() => valorDe('cVit') === V5 && valorDe('cLote') === L5 && h1() === C.titular(r5[reg], v5), 8000, 'Cady con el edificio de 5 pisos');
      check(nInicio() - i5 === 1 && K.cadUrls.at(-1).searchParams.get('vit') === V5, `otra vivienda: un /inicio más, con vit (${K.cadUrls.at(-1).search})`);
      check(ultimoCuerpo().vit === V5 && ultimoCuerpo().lote === L5 && imgUrl().searchParams.get('vit') === V5, `otra vivienda: /verificar y el plano con ella, en ${L5}`);
      check(opcionesDe('cLote').every((o, i) => o.textContent === textoLote(lotes5[i])), 'otra vivienda: los lotes en su orden y con su semáforo');
      check(E().querySelector('.cod').textContent.includes(v5.nombre), 'otra vivienda: la cabecera la nombra');
    }
    check(!cadPedidos().some(p => p.includes('/svg') || p.includes('/dxf')), 'el JS no pide /svg ni /dxf (los pide el navegador por <img> y el enlace)');
  }


  async function otrasLicitaciones() {
    // Eléctricas, adjudicada: la región 07 no tiene lotes; Cady lo dice y deja probar con los de otras regiones, marcados
    const LE = 'alto-maule-electricas';
    K.presetAct = 'equilibrado';
    await apiDirecta(`/licitaciones/${LE}/reiniciar`, 'POST');
    const adjE = (await apiDirecta(`/licitaciones/${LE}`)).cotizaciones[0].oferente;
    await apiDirecta(`/licitaciones/${LE}/adjudicacion`, 'POST', { oferente: adjE });
    const eE = errores.length;
    await t.abrirPagina(`${BASE}?licitacion=${LE}`);
    await hasta(() => muelleBtn('cady') && !muelleBtn('cady').disabled, 10000, 'Eléctricas cargada');
    const iniE = await inicioDirecto(LE), lotesE = await lotesDe(iniE);
    check(iniE.lotes.hay_en_region === false && iniE.lotes.mensaje.startsWith('No hay lotes cargados para la Región del Maule'), `Eléctricas: /inicio dice «${iniE.lotes.mensaje.slice(0, 60)}…»`);
    check(lotesE.length > 0 && lotesE.every(l => l.fuera_de_region), `Eléctricas: ${lotesE.length} lotes, todos de otra región`);
    const kE = { lote: iniE.lotes.lote_inicial, regimen: 'general', vista: 'planta', ini: iniE, lotes: lotesE, lic: LE };
    muelleBtn('cady').click();
    const rE = await cadDirecta(kE.lote, { lic: LE });
    await informeCady(rE, kE, 'Eléctricas');
    check(rE.licitacion.lote_fuera_de_region === true && !!rE.licitacion.aviso_region, 'Eléctricas: el resultado trae aviso_region');
    check(E().querySelector('.dice .aviso')?.textContent === iniE.lotes.mensaje, 'Eléctricas: la escena dice con claridad que no hay lotes en su región (aviso)');
    check(E().querySelector('.dice > .pesos')?.textContent.startsWith(`Adjudicada a ${adjE}.`), `Eléctricas: bajo el título, «Adjudicada a ${adjE}.»`);
    check(ultimoCuerpo().licitacion === LE && ultimoCuerpo().preset === K.presetAct && ultimoCuerpo().lote === kE.lote, `Eléctricas: /verificar con su licitación (${JSON.stringify(ultimoCuerpo())})`);
    check(K.cadUrls.at(-1).searchParams.get('licitacion') === LE, 'Eléctricas: /inicio con su licitación');
    kE.lote = lotesE.find(l => l.id !== kE.lote && l.region_nombre !== lotesE[0].region_nombre)?.id || lotesE[1].id;
    cambiarLote(kE.lote);
    await informeCady(await cadDirecta(kE.lote, { lic: LE }), kE, `Eléctricas, ${kE.lote}`);
    check(errores.length === eE, `Eléctricas: sin errores en consola (${errores.length - eE})`);
    await apiDirecta(`/licitaciones/${LE}/reiniciar`, 'POST');

    // una licitación creada desde la web: /inicio responde; sin adjudicar, Cady espera y no pide nada
    const fd = new FormData();
    fd.append('nombre', 'Cady desde la web (prueba)'); fd.append('region', '07');
    fd.append('itemizado', new Blob([t.ejemplo('itemizado-ejemplo.csv')], { type: 'text/csv' }), 'itemizado.csv');
    await t.turno('POST /api/estudio/licitaciones');
    const cr = await nativeFetch(`${BASE}api/estudio/licitaciones`, { method: 'POST', body: fd });
    const nueva = await cr.json();
    check(cr.status === 201 && nueva.id, `creada: POST /licitaciones → ${cr.status} ${nueva.id || nueva.detail}`);
    if (nueva.id) {
      try {
        const iniC = await inicioDirecto(nueva.id);
        check(iniC.licitacion.adjudicacion_frase === 'Todavía sin adjudicar.' && iniC.lotes.candidatos.length > 0 && iniC.proyecto_tipo.vit.id === VIT,
          `creada: /inicio responde (${iniC.licitacion.adjudicacion_frase} ${iniC.lotes.candidatos.length} lotes, lote inicial ${iniC.lotes.lote_inicial})`);
        const eC = errores.length;
        await t.abrirPagina(`${BASE}?licitacion=${encodeURIComponent(nueva.id)}`);
        // sin cotizaciones parte en la línea dudosa del itemizado (si hay) o en «Súmame la primera»
        const hsC = await apiDirecta(`/licitaciones/${nueva.id}/hallazgos`), pC = hsC.find(h => h.estado === 'pendiente');
        await hasta(() => pC ? h1() === F.frasesDe(pC, hsC).titular : h1().startsWith('Aún no llega ninguna cotización'), 10000, 'creada cargada');
        const iC = nInicio(), vC = nVerificar();
        muelleBtn('cady').click(); await espera(300);
        check(h1() === 'Espero la adjudicación para revisar la vivienda del proyecto en su lote.' && nInicio() === iC && nVerificar() === vC,
          `creada sin adjudicar: Cady espera la adjudicación sin pedir /inicio ni /verificar («${h1()}»)`);
        check(errores.length === eC, `creada: sin errores en consola (${errores.length - eC})`);
      } finally {
        await nativeFetch(`${BASE}api/estudio/licitaciones/${nueva.id}`, { method: 'DELETE' });
      }
    }
  }
}
