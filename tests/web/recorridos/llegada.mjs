/* La llegada y las decisiones: la API cae al cargar (red, luego 404, luego bien), la entrada de la cuadrilla, el primer
   hallazgo (Uni, con referencia pública y fuentes), el borrador de consulta al oferente, el muelle, decidir todos los
   hallazgos que trae la API (los 9 de la demo y los que sumó el motor después: condiciones comerciales, presupuesto…),
   Dell con sus criterios, el selector de oferente con teclado, adjudicar y «Repetir la llegada». */
export default async function llegada(t) {
  const { check, hasta, espera, $, E, h1, prog, boton, muelleBtn, fondo, pendTxt, bajar, antes, MOCK, LIC, apiDirecta, mockJson, pedidos } = t;
  // la caída se simula sobre la API; el modo ejemplo lee archivos y no tiene ese error
  if (!MOCK) t.falla(new RegExp(`^GET /api/estudio/licitaciones/${LIC}$`), { red: true }, { status: 404, cuerpo: { detail: `No existe la licitación ${LIC}` } });
  t.esperables(/No logro conectarme|No existe la licitación/);
  await t.arrancar();
  const { F, P, A, esperado } = t;
  let HS = structuredClone(esperado.hallazgos);
  const titularDe = h => F.frasesDe(h, HS).titular;
  check(A.MOCK === MOCK, `api.MOCK = ${A.MOCK} con ${MOCK ? '?mock=1' : 'URL sin mock'}`);

  // ---- la API no responde, después 404, después bien ----
  if (!MOCK) await caida();
  async function caida() {
  await hasta(() => E().querySelector('[role=alert]'), 6000, 'error de carga');
  check(h1() === 'No pude saber cómo van los Brickies.', `API caída: «${h1()}»`);
  check(E().querySelector('p').textContent.startsWith('No logro conectarme'), `mensaje de red: «${E().querySelector('p').textContent}»`);
  const ej = [...E().querySelectorAll('a')].find(a => a.textContent === 'Ver con datos de ejemplo');
  if (MOCK) check(!ej, 'en modo ejemplo no ofrece «Ver con datos de ejemplo»');
  else check(!!ej && new URL(ej.href).searchParams.get('mock') === '1', 'enlace «Ver con datos de ejemplo» recarga con ?mock=1');
  if (!MOCK) check(!pedidos.some(p => p.includes('/mock/')), 'no cae al mock en silencio');
  boton('Reintentar').click();
  await hasta(() => E().querySelector('[role=alert] p')?.textContent.startsWith('No existe'), 4000, 'error 404');
  check(E().querySelector('[role=alert] p').textContent === `No existe la licitación ${LIC}.`, '404 con mensaje legible');
  boton('Reintentar').click();
  }

  // ---- la entrada ----
  const tCarga0 = Date.now();
  const vistos = new Set(), haceTxt = new Set(), titCarga = new Set();
  check($('muelle').querySelectorAll('button:disabled').length === P.CUADRILLA.length, `muelle deshabilitado durante la carga (${P.CUADRILLA.length})`);
  check(prog() === 'Los Brickies están trabajando', `barra durante la carga: «${prog()}»`);
  check($('sumar').hidden, 'durante la carga no se ofrece sumar una cotización');
  await hasta(() => {
    $('muelle').querySelectorAll('button').forEach(b => vistos.add(b.dataset.id + ':' + b.dataset.e));
    const x = $('hace')?.textContent; if (x) haceTxt.add(x); const c = $('cargaT')?.textContent; if (c) titCarga.add(c);
    return h1() === titularDe(HS[0]);
  }, 8000, 'primer hallazgo');
  const tCarga = Date.now() - tCarga0;
  check(tCarga > 2000 && tCarga < 4000, `la entrada dura ~2,5 s (${tCarga} ms)`);
  check(titCarga.has(`Llegó la ${F.ordinal(esperado.lic.n_cotizaciones)} cotización. Los Brickies partieron solos.`), `título de carga: ${[...titCarga].join(' / ')}`);
  for (const id of ['uni', 'compi', 'billi', 'archi', 'dell'])
    check(vistos.has(id + ':trabaja') && vistos.has(id + ':listo'), `${id} pasa por trabaja y listo en el muelle`);
  check([...haceTxt].some(x => x.startsWith('Uni: ordenando')), `texto de carga: ${[...haceTxt].slice(0, 2).join(' / ')}`);
  if (MOCK) check(!pedidos.some(p => p.includes('/api/estudio')), 'con ?mock=1 no llama a la API del estudio');
  else check(!pedidos.some(p => p.includes('/mock/')), 'sin ?mock=1 no lee el mock');

  // ---- los hallazgos: los 9 de la demo primero; los que sumó el motor después van al final ----
  const N = HS.length;
  check(N >= 9, `la ${MOCK ? 'demo del mock' : 'API'} trae ${N} hallazgos (${[...new Set(HS.slice(9).map(h => h.tipo))].join(', ') || 'solo los 9 de la demo'})`);
  check(prog() === pendTxt(N), `barra: «${prog()}»`);
  check(fondo() === P.integrante('uni').fondo, 'fondo de Uni');
  for (const id of ['uni', 'compi', 'billi', 'archi']) {
    const n = HS.filter(h => P.integranteDe(h)?.id === id).length;
    check(muelleBtn(id).querySelector('.gl').textContent === String(n), `contador de ${id} = ${n}`);
  }

  // primer hallazgo: la dudosa de Uni, con referencia pública y fuentes
  const h0 = HS[0];
  check(h0.tipo === 'codigo_dudoso', 'el primero es la partida dudosa');
  const fu = E().querySelector('.fu').textContent;
  check(fu.startsWith(`De dónde lo saqué: ${h0.fuente.archivo}, hoja ${h0.fuente.hoja}, fila ${h0.fuente.fila}`), `origen de la línea: «${fu.slice(0, 90)}»`);
  check(h0.fuentes.every(f => fu.includes(f.texto)), 'las fuentes{texto} del hallazgo están en «De dónde lo saqué»');
  const rp = E().querySelector('.refpub');
  const resumenRp = `Referencia pública SERVIU: mediana ${F.num(h0.referencia_publica.mediana_uf, 4)} UF por ${h0.referencia_publica.unidad}`;
  check(!!rp && rp.querySelector('summary').textContent === resumenRp, `resumen de una línea: «${rp?.querySelector('summary').textContent}»`);
  check(!!rp && !rp.open, 'la referencia pública parte plegada');
  ordenEscena(h0, 1);
  check(rp && /vivienda social, sin gastos generales ni utilidades/.test(rp.textContent) && /no son precio de mercado/.test(rp.textContent), 'aclara vivienda social y que no es precio de mercado');
  check(rp && [h0.referencia_publica.mediana_uf, h0.referencia_publica.min_uf, h0.referencia_publica.max_uf].every(x => rp.textContent.includes(F.num(x, 4))), 'rango mín–mediana–máx en UF');
  check(rp && rp.textContent.includes(`${h0.referencia_publica.n} tablas`) && rp.textContent.includes(h0.referencia_publica.nota), 'muestra n y la nota');
  const links = rp ? [...rp.querySelectorAll('a')].map(a => a.href) : [];
  check(links.length === h0.referencia_publica.fuentes.length && h0.referencia_publica.fuentes.every(f => links.includes(f.url)), `enlaces a las fuentes SERVIU (${links.length})`);
  const bc = boton('¿De dónde saca esto Uni?');
  check($('como').hidden, '«cómo» parte oculto'); bc.click();
  check(!$('como').hidden && bc.getAttribute('aria-expanded') === 'true', '«¿De dónde saca esto Uni?» despliega');

  // consulta al oferente en el hallazgo de cantidad baja
  bajar(); boton('Verlo después →').click(); await espera(30);
  check(t.scroll === 0, 'Verlo después: la escena nueva parte arriba');
  const h1b = HS[1];
  check(h1() === titularDe(h1b), 'Verlo después pasa al siguiente');
  const preg = boton('Preguntarle al oferente');
  check(!!preg, 'acción «Preguntarle al oferente»');
  const esperadaC = MOCK ? mockJson('consultas')[h1b.id] : await apiDirecta(`/licitaciones/${LIC}/hallazgos/${encodeURIComponent(h1b.id)}/consulta`, 'POST');
  bajar(); preg.click();
  await hasta(() => E().querySelector('.consulta dd'), 4000, 'borrador de consulta');
  check(t.scroll === 400, 'abrir el borrador no mueve el scroll');
  const pc = E().querySelector('.consulta');
  check([...pc.querySelectorAll('dd')].map(d => d.textContent).join('|') === `${esperadaC.oferente}|${esperadaC.asunto}`, 'borrador: a quién va y asunto');
  check(pc.querySelector('.consulta-c').textContent === esperadaC.cuerpo, 'borrador: cuerpo de la API');
  check(/no le escribe a ningún oferente|Brickies no envía nada/.test(pc.textContent), 'deja claro que Brickies no envía nada');
  if (!MOCK) check(pedidos.includes(`POST /api/estudio/licitaciones/${LIC}/hallazgos/${encodeURIComponent(h1b.id)}/consulta`), 'llama a POST …/hallazgos/{id}/consulta');
  boton('Copiar').click(); await espera(30);
  check(t.copiado?.includes(esperadaC.asunto) && t.copiado.includes(esperadaC.cuerpo) && $('copiado').textContent === 'Copiado.', 'Copiar pone asunto y cuerpo en el portapapeles');
  check(prog() === pendTxt(N) && !E().querySelector('.resp'), 'pedir la consulta no cambia el estado');
  if (!MOCK) check((await apiDirecta(`/licitaciones/${LIC}/hallazgos`)).every(h => h.estado === 'pendiente'), 'la API sigue con todo pendiente tras la consulta');
  boton('Cerrar').click(); await espera(20);
  check(!E().querySelector('.consulta'), 'Cerrar quita el borrador');

  // el muelle
  const hArchi = HS.find(h => P.integranteDe(h)?.id === 'archi');
  bajar(); muelleBtn('archi').click(); await espera(30);
  check(t.scroll === 0, 'clic en el muelle: la escena nueva parte arriba');
  check(h1() === titularDe(hArchi), 'clic en Archi del muelle salta a su primera ficha');
  check(!boton('Preguntarle al oferente'), 'la ficha del proveedor no ofrece consulta');
  check(!$('sumar').hidden, 'tras la llegada se ofrece sumar una cotización');
  check(muelleBtn('archi').getAttribute('aria-current') === 'true', 'muelle marca a Archi como actual');
  check(t.cadPedidos().length === 0, 'cargar la app no pide nada a /api/cad');
  check(muelleBtn('cady').dataset.e === 'espera' && muelleBtn('cady').querySelector('.gl').textContent === '0', 'Cady espera en el muelle, sin contador');
  muelleBtn('cady').click(); await espera(30);
  check(h1() === 'Espero la adjudicación para revisar la vivienda del proyecto en su lote.', `Cady antes de adjudicar: «${h1()}»`);
  check(t.cadPedidos().length === 0 && !$('cLote'), 'Cady antes de adjudicar no llama a la API');
  muelleBtn('uni').click(); await espera(30);
  check(h1() === titularDe(h0), 'clic en Uni del muelle vuelve a su pendiente');

  // ---- decidir todos, en el orden en que llegan ----
  for (let i = 0; i < N; i++) {
    const h = HS[i];
    await hasta(() => h1() === titularDe(h), 6000, `hallazgo ${i + 1} (${h.tipo})`);
    const f = F.frasesDe(h, HS);
    const txt = h1() + ' ' + E().querySelector('.dice>p').textContent;
    if (h.tipo !== 'ficha_proveedor' && h.partida_nombre && i < 9) check(txt.toLowerCase().includes(h.partida_nombre.toLowerCase()), `hallazgo ${i + 1}: nombra la partida de la API («${h.partida_nombre}»)`);
    if (h.tipo !== 'codigo_dudoso' && i < 9 && !h1().startsWith('También')) check(h1().startsWith(h.oferente_corto), `hallazgo ${i + 1}: usa oferente_corto («${h.oferente_corto}»)`);
    if (h.diferencia_clp && h.tipo !== 'codigo_dudoso' && i < 9) check(txt.includes(F.clp(h.diferencia_clp)), `hallazgo ${i + 1}: diferencia_clp ${F.clp(h.diferencia_clp)}`);
    if (h.tipo === 'global_sin_desglose') check(txt.includes(F.clp(h.valor)), `hallazgo ${i + 1}: monto del global`);
    check(!!E().querySelector('.refpub') === !!h.referencia_publica, `hallazgo ${i + 1}: referencia pública ${h.referencia_publica ? 'presente' : 'ausente'}`);
    ordenEscena(h, i + 1);
    const conConsulta = !!f.consulta;
    check(!!boton('Preguntarle al oferente') === conConsulta, `hallazgo ${i + 1} (${h.tipo}): consulta ${conConsulta ? 'ofrecida' : 'no ofrecida'}`);
    const d = t.decisionDe(i);
    const b = boton(d === 'confirmar' ? f.ok : f.no);
    check(!!b, `hallazgo ${i + 1}: botón «${d === 'confirmar' ? f.ok : f.no}»`);
    bajar();
    const tDec = Date.now(); b.click();
    await hasta(() => E().querySelector('.resp'), 3000, 'respuesta');
    check(t.scroll === 400, `hallazgo ${i + 1}: mostrar la respuesta no mueve el scroll`);
    if (h.referencia_publica) check(antes($('acciones'), E().querySelector('.refpub')), `hallazgo ${i + 1}: ya decidido, la referencia sigue después de los botones`);
    h.estado = d === 'confirmar' ? 'confirmada' : 'descartada';
    if (h.tipo === 'codigo_dudoso' && i === 0) {
      const resp = E().querySelector('.resp').textContent;
      check(resp.startsWith('Aprendí esto'), `Uni: momento «aprendí esto» («${resp.slice(0, 60)}»)`);
      const ev = [...E().querySelectorAll('.ev-mapa')].at(-1)?.textContent || '';
      check(ev.includes(h.texto_original) && ev.includes(h.codigo) && E().textContent.includes(h.partida_nombre), 'muestra sinonimo_aprendido {texto, codigo, partida_nombre}');
      if (!MOCK) {
        const sa = (await apiDirecta(`/licitaciones/${LIC}/hallazgos`)).find(x => x.id === h.id).sinonimo_aprendido;
        check(sa?.texto === h.texto_original && sa.codigo === h.codigo, 'la API guardó el sinónimo');
      }
    } else {
      check(E().querySelector('.resp').textContent === (d === 'confirmar' ? f.rok : f.rno), `hallazgo ${i + 1}: respuesta del integrante`);
    }
    check(prog() === pendTxt(N - 1 - i), `barra tras decidir ${i + 1}: «${prog()}»`);
    if (i < N - 1) {
      await hasta(() => h1() === titularDe(HS[i + 1]), 4000, 'avance automático');
      check(t.scroll === 0, `hallazgo ${i + 2}: llega arriba tras el avance automático`);
      const dt = Date.now() - tDec, min = h.tipo === 'codigo_dudoso' ? 2500 : 1450;
      check(dt >= min && dt < min + 900, `hallazgo ${i + 1}: avanza solo (${dt} ms)`);
    }
  }
  if (!MOCK) {
    const api = await apiDirecta(`/licitaciones/${LIC}/hallazgos`);
    check(api.length === N && api.every((h, k) => h.estado === HS[k].estado), `las ${N} decisiones quedaron en la API`);
  }

  // ---- Dell ----
  await t.enDell();
  check(t.scroll === 0, 'la escena de Dell parte arriba');
  check(fondo() === P.integrante('dell').fondo, 'fondo de Dell');
  const filas = () => [...E().querySelectorAll('.rk .f')].map(f => [f.querySelector('.n').firstChild.textContent, +f.querySelector('.pt').textContent, f.querySelector('.n small').textContent, f.querySelector('.m').textContent]);
  const criterios = [...E().querySelectorAll('[data-p]')].map(b => b.dataset.p);
  check(criterios.length >= 3 && ['equilibrado', 'precio', 'cumplimiento'].every(p => criterios.includes(p)), `criterios de Dell: ${criterios.join(', ')}`);
  for (const preset of [...criterios, 'equilibrado']) {
    if (E().querySelector('[data-p][aria-pressed=true]')?.dataset.p !== preset) {
      E().querySelector(`[data-p=${preset}]`).click();
      await hasta(() => E().querySelector('[data-p][aria-pressed=true]')?.dataset.p === preset && filas().length, 4000, 'criterio ' + preset);
      await espera(50);
    }
    const r = await esperado.ranking(preset), os = [...r.oferentes].sort((a, b) => a.posicion - b.posicion), f = filas();
    check(JSON.stringify(f.map(x => [x[0], x[1]])) === JSON.stringify(os.map(o => [o.oferente, o.puntaje])), `criterio ${preset}: mismo orden y puntajes que la API`);
    check(h1() === `Con tu criterio, te recomendaría ${os[0].oferente}.`, `criterio ${preset}: recomendación («${h1()}»)`);
    check(f.every((x, k) => x[3] === (os[k].ajustado !== os[k].ofertado ? F.clp(os[k].ofertado) : '') + F.clp(os[k].ajustado)), `criterio ${preset}: montos ajustado/ofertado`);
    check(E().querySelector('.dice>p').textContent === F.resumen(r, HS), `criterio ${preset}: resumen`);
  }
  {
    const r = await esperado.ranking('equilibrado'), os = [...r.oferentes].sort((a, b) => a.posicion - b.posicion).map(o => o.oferente);
    const { aria, tecla, valorDe, expandido, activaDe, opcion, opcionesDe, elegirClic, elegirTeclado, cambiosDe } = t;
    aria('aQuien', 'Oferente a adjudicar', os, os[0], 'selector de oferente');
    check($('aQuien-e').classList.contains('oculta'), 'oferente: la etiqueta es solo para lectores de pantalla');
    check($('aQuien').closest('.acc') && $('aQuien').closest('.acc').lastElementChild === boton('Adjudicar'), 'oferente: el selector va en .acc antes de «Adjudicar»');
    const n0 = pedidos.length, cambios = cambiosDe('aQuien');
    $('aQuien').focus();
    tecla('aQuien', 'ArrowUp');
    check(expandido('aQuien') && activaDe('aQuien')?.dataset.valor === os[0], 'oferente: ↑ abre en la elegida');
    tecla('aQuien', 'ArrowDown'); tecla('aQuien', 'Escape');
    check(!expandido('aQuien') && valorDe('aQuien') === os[0] && cambios.v === 0, 'oferente: Escape no cambia el elegido');
    tecla('aQuien', 'a');
    check(expandido('aQuien') && activaDe('aQuien')?.dataset.valor === 'Aqua Montaje', `oferente: escribir «a» abre y salta a Aqua Montaje (${activaDe('aQuien')?.dataset.valor})`);
    const ev = tecla('aQuien', 'Enter');
    check(ev.defaultPrevented && !expandido('aQuien') && valorDe('aQuien') === 'Aqua Montaje' && $('aQuien').textContent === 'Aqua Montaje' && cambios.v === 1, 'oferente: Enter elige, cierra y emite un change');
    check(opcion('aQuien', 'Aqua Montaje').getAttribute('aria-selected') === 'true' && opcionesDe('aQuien').filter(o => o.getAttribute('aria-selected') === 'true').length === 1, 'oferente: aria-selected pasa a la elegida');
    check(pedidos.length === n0 && !E().querySelector('.resp'), 'oferente: elegir no adjudica ni pide nada');
    tecla('aQuien', 'End');
    check(expandido('aQuien') && activaDe('aQuien')?.dataset.valor === os.at(-1), 'oferente: Fin abre en la última');
    tecla('aQuien', 'Escape');
    elegirClic('aQuien', os.at(-1));
    check(valorDe('aQuien') === os.at(-1) && !expandido('aQuien') && cambios.v === 2, `oferente: clic en una opción la elige (${valorDe('aQuien')})`);
    elegirTeclado('aQuien', 'Aqua Montaje');
    check(valorDe('aQuien') === 'Aqua Montaje' && cambios.v === 3, 'oferente: de vuelta a Aqua Montaje con el teclado');
  }
  const yo = t.w.localStorage.getItem('nextbrick.autor'), invita = $('aNombre');
  check(yo ? !invita : !!invita?.querySelector('[data-accion=nombre]') && /no sé tu nombre/.test(invita.textContent) && antes(invita, boton('Adjudicar')),
    yo ? 'con nombre: no pide dejarlo' : `sin nombre: antes de adjudicar invita a dejarlo («${invita?.textContent.slice(0, 50)}…»)`);
  boton('Adjudicar').click();
  boton('Sí, adjudicar').click();   // adjudicar pide confirmación
  check($('aQuien')?.disabled, 'al adjudicar, el selector queda deshabilitado mientras responde');
  await hasta(() => E().querySelector('.resp'), 3000, 'adjudicación');
  check(E().querySelector('.resp').textContent.startsWith(yo ? `Adjudicado a Aqua Montaje, a nombre de ${yo}.` : 'Adjudicado a Aqua Montaje. '), 'adjudica al elegido (sin nombre, sin «a tu nombre»)');
  check(prog() === 'Adjudicada a Aqua Montaje', `barra tras adjudicar: «${prog()}»`);
  check(!$('aQuien'), 'ya no ofrece adjudicar');
  check($('sumar').hidden, 'adjudicada: ya no se ofrece sumar una cotización');
  check(!!boton('Ahora, ¿qué le pide el lote? →'), 'tras adjudicar, un paso claro hacia Cady');
  if (!MOCK) check((await apiDirecta(`/licitaciones/${LIC}`)).adjudicacion?.oferente === 'Aqua Montaje', 'la API registró la adjudicación');
  muelleBtn('compi').click(); await espera(30);
  check(!!boton('Seguir →') && !boton('Confirmar') && !boton('Preguntarle al oferente'), 'hallazgo ya decidido: respuesta y «Seguir →», sin ofrecer la consulta');

  // ---- repetir la llegada ----
  check($('rep').textContent === '↻ Repetir' && $('rep').getAttribute('aria-label') === 'Repetir la llegada', 'cabecera: «↻ Repetir» con aria-label «Repetir la llegada»');
  $('rep').click(); await espera(30);
  check(prog() === 'Los Brickies están trabajando' && !!$('cargaT'), 'Repetir la llegada vuelve a la carga');
  check(fondo() === '#F2F1EC', 'fondo neutro en la carga');
  HS = structuredClone(esperado.hallazgos);
  await t.llegar(HS);
  check(prog() === pendTxt(HS.length), `tras repetir, las ${HS.length} decisiones vuelven a estar pendientes`);
  check(!$('sumar').hidden && !$('sumar').disabled, 'tras repetir, se puede volver a sumar una cotización');
  const vRep = t.nVerificar();
  muelleBtn('cady').click(); await espera(30);
  check(h1() === 'Espero la adjudicación para revisar la vivienda del proyecto en su lote.' && t.nVerificar() === vRep, 'tras repetir, Cady vuelve a esperar la adjudicación');
  muelleBtn('uni').click(); await espera(30);
  if (!MOCK) {
    check(pedidos.includes(`POST /api/estudio/licitaciones/${LIC}/reiniciar`), 'Repetir llama a POST …/reiniciar');
    const [l, hs] = await Promise.all([apiDirecta(`/licitaciones/${LIC}`), apiDirecta(`/licitaciones/${LIC}/hallazgos`)]);
    check(l.adjudicacion === null && hs.every(h => h.estado === 'pendiente') && hs[0].sinonimo_aprendido === null, 'la API quedó reiniciada (sin decisiones, adjudicación ni sinónimo)');
  }
  // repetir a media carga no deja timers de la ronda anterior
  $('rep').click(); await espera(1200); $('rep').click();
  await t.llegar(HS);
  await espera(1700);
  check(h1() === titularDe(HS[0]), 'repetir a media carga no deja timers viejos que adelanten la escena');

  function ordenEscena(h, i) {
    const ev = [...E().querySelectorAll('.dice > .ev:not(.refpub)')].at(0), fu = E().querySelector('.fu'), acc = $('acciones'), rp = E().querySelector('.refpub');
    check((!ev || antes(ev, fu)) && antes(fu, acc), `hallazgo ${i}: evidencia → «De dónde lo saqué» → botones`);
    if (h.referencia_publica) {
      check(antes(acc, rp), `hallazgo ${i}: la referencia pública va después de los botones`);
      check(rp.tagName === 'DETAILS' && rp.open === (h.tipo === 'precio_fuera_de_rango'), `hallazgo ${i}: referencia ${h.tipo === 'precio_fuera_de_rango' ? 'abierta (Billi)' : 'plegada'}`);
    }
  }
}
