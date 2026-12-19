/* Lo que pide cada uno además del precio (Compi, condiciones.js). Lo puro, con casos que las demos no traen: sin
   cotizaciones, todos iguales y la validez «salvo», lo que falta dicho, la celda de un CSV o un PDF, validez con fecha, la
   cotización sin condiciones, reajuste en palabras, la nota de Dell y el HTML literal. La escena con los datos de la API
   (o mock/condiciones.json): nueve líneas cerradas en palabras, quién no lo dice y quién se sale con su cifra, lo de cada uno
   con su celda al abrirla y «Ver el hallazgo». Las tres entradas (panel de Compi, un hallazgo de condiciones, Dell) y
   «Volver →» a donde estaba; la nota de condiciones en cada fila de Dell; errores con Reintentar; «Repetir la llegada».
   En modo ejemplo, el mock que no se puede leer una vez; contra la API, la carga, el 500/404/red y el HTML de la API. */
export default async function condiciones(t) {
  const { check, hasta, espera, $, E, h1, prog, boton, muelleBtn, pendTxt, antes, fondo, MOCK, LIC, apiDirecta, mockJson, pedidos } = t;
  t.esperables(MOCK ? /No pude abrir los datos de ejemplo/
    : /Algo falló al leer las condiciones|No logro conectarme|No existe la licitación/);
  await t.arrancar();
  const { F, P, esperado } = t;
  const Cond = await t.modulo('condiciones');
  const CONDS = { plazo: 'plazo_dias', validez: 'validez', forma_pago: 'forma_pago', anticipo: 'anticipo_pct', retencion: 'retencion_pct',
    garantia: 'garantia_pct', reajuste: 'reajuste', iva: 'iva_incluido' };
  const NOMBRE_COND = { plazo: 'el plazo', validez: 'la validez', forma_pago: 'la forma de pago', anticipo: 'el anticipo', retencion: 'la retención',
    garantia: 'la boleta de garantía', reajuste: 'si reajusta', iva: 'si trae IVA' };
  const TITULO = 'Lo que pide cada uno además del precio.';
  const linea = k => E().querySelector(`details.cond[data-cond="${k}"]`);
  const resumenDe = k => linea(k)?.querySelector('summary span')?.textContent || '';
  const cortoDe = o => o.oferente_corto || o.oferente;
  const sinPunto = s => String(s).trim().replace(/[.:;,]+$/, '');
  const RE_COND = MOCK ? /^GET \/mock\/condiciones\.json$/ : /^GET \/api\/estudio\/licitaciones\/[^/]+\/condiciones$/;

  // ---- lo puro: los casos que las demos no traen ----
  {
    const dato = (valor, texto = `x ${valor}`) => ({ valor, texto, fuente: { archivo: 'a.xlsx', hoja: 'H', fila: 3 } });
    const of = (oferente, extra = {}) => ({ oferente, oferente_corto: oferente, leidas: true, plazo_dias: null, validez: null, forma_pago: null,
      anticipo_pct: null, retencion_pct: null, garantia_pct: null, reajuste: null, iva_incluido: null, exclusiones: [], exclusiones_texto: [], hallazgos: [], ...extra });
    const base = { licitacion: 'x', plazo_estudio_dias: null, adjudicacion_probable: null, umbrales: { validez_minima_dias: 15, anticipo_maximo_pct: 20 }, nota: '' };
    const pinta = (r, hs = []) => { const d = t.w.document.createElement('div'); d.innerHTML = Cond.escena(r, 'Obra', hs); return d; };
    const sum = (d, k) => d.querySelector(`details.cond[data-cond="${k}"] summary span`)?.textContent || '';
    const v = pinta({ ...base, oferentes: [] });
    check(!v.querySelector('details.cond') && /ninguna cotización/.test(v.textContent) && !!v.querySelector('[data-accion=cond-volver]'), 'puro: sin cotizaciones lo dice y no muestra líneas');
    const v30 = n => ({ dias: n, vence_el: null, texto: `Validez ${n} días`, fuente: { archivo: 'a.csv', fila: 9 } });
    const r1 = { ...base, oferentes: [of('Ohmnia', { validez: v30(30), garantia_pct: dato(5) }), of('Faradio', { validez: v30(30) }),
      of('Voltamar', { validez: v30(10), hallazgos: [{ id: 'vv', tipo: 'validez_corta' }] }), of('Ampere', { validez: v30(30), garantia_pct: dato(5) })] };
    const d1 = pinta(r1);
    check(sum(d1, 'validez').startsWith('Todos dan 30 días de validez, salvo Voltamar: 10.') && sum(d1, 'validez').includes('al menos 15 días'),
      `puro: «Todos dan 30 días de validez, salvo Voltamar: 10.» («${sum(d1, 'validez')}»)`);
    check(sum(d1, 'garantia') === 'Ohmnia y Ampere dan 5 % de boleta de garantía. Faradio y Voltamar no dicen la boleta de garantía.', `puro: lo que falta, dicho («${sum(d1, 'garantia')}»)`);
    check(sum(d1, 'plazo') === 'Nadie dice el plazo.' && sum(d1, 'exclusiones') === 'Nadie deja fuera partidas del itemizado.', `puro: nadie lo dice («${sum(d1, 'plazo')}»)`);
    const li = [...d1.querySelectorAll('details.cond[data-cond="validez"] li')];
    check(li.length === 4 && li[0].querySelector('small').textContent === 'a.csv, línea 9' && li[0].querySelector('p').textContent === '«Validez 30 días»', 'puro: la celda de un CSV es «línea»');
    check(!li[2].querySelector('[data-accion=cond-hallazgo]'), 'puro: sin el hallazgo en la licitación, no se ofrece ir a él');
    const d1b = pinta(r1, [{ id: 'vv', tipo: 'validez_corta', oferente: 'Voltamar' }]);
    check(d1b.querySelector('details.cond[data-cond="validez"] li:nth-child(3) [data-accion=cond-hallazgo]')?.dataset.id === 'vv', 'puro: con el hallazgo, «Ver el hallazgo» en su línea');
    const r2 = { ...base, oferentes: [of('Instala', { leidas: false }), of('Cordillera', { validez: { dias: null, vence_el: '2027-01-30', texto: 'Válida hasta el 30-01-2027', fuente: { archivo: 'c.pdf', hoja: 'página 2', fila: 4 } },
      anticipo_pct: dato(0) })] };
    const d2 = pinta(r2);
    check(/En la de Instala no encontré condiciones\./.test(d2.textContent) && d2.querySelectorAll('details.cond[data-cond="plazo"] li').length === 1, 'puro: la cotización sin condiciones se dice una vez y no cuenta en las líneas');
    check(sum(d2, 'validez') === 'Cordillera la da hasta el 30 de enero.' && sum(d2, 'anticipo') === 'Cordillera pide 0 % de anticipo.', `puro: validez con fecha («${sum(d2, 'validez')}»)`);
    check(d2.querySelector('details.cond[data-cond="validez"] small').textContent === 'c.pdf, página 2, línea 4', 'puro: la celda de un PDF, con su página');
    const r3 = { ...base, oferentes: [of('Aqua', { retencion_pct: dato(5) }), of('Ingeniería', { retencion_pct: dato(5) })] };
    check(sum(pinta(r3), 'retencion') === 'Todos retienen 5 %.' && Cond.panel(false).includes('Ver las condiciones de todos') && !Cond.panel(true).includes('<button'),
      'puro: todos iguales; el panel de Compi ofrece la escena (salvo estando en ella)');
    const r4 = { ...base, oferentes: [of('Aqua', { reajuste: dato('UF') }), of('Ingeniería', { reajuste: dato('ninguno') })] };
    check(sum(pinta(r4), 'reajuste') === 'Aqua reajusta según la UF; Ingeniería, precios fijos.', `puro: reajuste en palabras («${sum(pinta(r4), 'reajuste')}»)`);
    check(Cond.notaDell({ oferente: 'X', alertas_comerciales: [{ tipo: 'sobre_presupuesto' }, { tipo: 'baja_temeraria' }] }) === ''
      && Cond.notaDell({ oferente: 'X', alertas_comerciales: [{ tipo: 'anticipo_alto' }, { tipo: 'garantia_baja' }] }) === 'Condiciones: pide mucho anticipo y ofrece poca boleta de garantía.',
      'puro: la nota de Dell deja fuera el presupuesto y se arregla sin cifras');
    const r5 = { ...base, oferentes: [of('<b id="cinj">X</b>', { plazo_dias: dato(10, '<img src=x id="cimg" onerror="globalThis.PWN=9">'),
      exclusiones: [{ texto: '<i id="cexc">y</i>', codigos: [], pide_el_itemizado: [], interpretado_por: 'codigo', fuente: { archivo: '<b id="carch">a</b>', fila: 1 } }] })] };
    const d5 = pinta(r5);
    check(!d5.querySelector('#cinj, #cimg, #cexc, #carch, img') && !globalThis.PWN && d5.textContent.includes('<b id="cinj">X</b>') && d5.textContent.includes('<i id="cexc">y</i>'), 'puro: el HTML de la API se muestra literal');
  }

  // ---- la escena con los datos de la API (r) y los hallazgos (hs) ----
  const escena = (r, hs, donde) => {
    const os = r.oferentes.filter(o => o.leidas);
    check(h1() === TITULO && E().querySelector('.lado .nom').textContent === 'Compi' && fondo() === P.integrante('compi').fondo
      && muelleBtn('compi').getAttribute('aria-current') === 'true', `${donde}: la escena es de Compi, con su color`);
    check(E().querySelector('.dice .cod').textContent === `Condiciones comerciales · ${esperado.lic.nombre} · ${esperado.lic.obra}`, `${donde}: rotulada con la licitación`);
    const ls = [...E().querySelectorAll('details.cond')];
    check(ls.length === 9 && ls.every(l => !l.open && l.querySelector('summary span').textContent.length > 10), `${donde}: nueve líneas en palabras, cerradas (${ls.length})`);
    check(ls.every(l => !/undefined|null|NaN|\[object/.test(l.querySelector('summary').textContent)), `${donde}: ninguna línea con un dato roto`);
    check(!E().querySelector('select, dialog, table'), `${donde}: sin <select>, <dialog> ni tablas`);
    const acc = E().querySelector('.dice > .acc');
    check(acc === E().querySelector('.dice').lastElementChild && acc.textContent === 'Volver →', `${donde}: «Volver →» al final de la escena`);
    for (const [k, campo] of Object.entries(CONDS)) {
      const faltan = os.filter(o => o[campo] == null).map(cortoDe), tx = resumenDe(k);
      if (faltan.length) check(faltan.every(q => tx.includes(q)) && tx.includes(`no ${faltan.length === 1 ? 'dice' : 'dicen'} ${NOMBRE_COND[k]}`) || (faltan.length === os.length && tx.includes(`Nadie dice ${NOMBRE_COND[k]}`)),
        `${donde}: ${k}: dice quién no lo dice (${faltan.join(', ')}) («${tx}»)`);
    }
    const sale = (tipo, k, cifra) => os.filter(o => o.hallazgos.some(x => x.tipo === tipo)).forEach(o => {
      const tx = resumenDe(k), c = cifra(o);
      check(tx.includes(cortoDe(o)) && tx.includes(c), `${donde}: ${k}: ${cortoDe(o)} se sale, con su cifra ${c} («${tx}»)`);
    });
    sale('plazo_mayor', 'plazo', o => `${F.num(o.plazo_dias.valor)} días`);
    sale('validez_corta', 'validez', o => `${F.num(o.validez.dias)} días de validez`);
    sale('anticipo_alto', 'anticipo', o => `${F.num(o.anticipo_pct.valor)} % de anticipo`);
    sale('exclusion', 'exclusiones', o => hs.find(h => h.id === o.hallazgos.find(x => x.tipo === 'exclusion').id).partida_nombre.toLowerCase());
    if (r.plazo_estudio_dias != null) check(resumenDe('plazo').startsWith(`El estudio considera ${F.num(r.plazo_estudio_dias)} días.`), `${donde}: el plazo parte por el del estudio`);
    if (os.some(o => o.hallazgos.some(x => x.tipo === 'anticipo_alto'))) check(resumenDe('anticipo').endsWith(`Tu empresa acepta hasta ${F.num(r.umbrales.anticipo_maximo_pct)} %.`), `${donde}: el anticipo dice el máximo de la empresa`);
    for (const [k, campo] of Object.entries(CONDS)) {
      linea(k).open = true;
      const lis = [...linea(k).querySelectorAll('li')];
      check(lis.length === os.length && os.every((o, i) => {
        const d = o[campo], l = lis[i];
        if (l.querySelector('b').textContent !== cortoDe(o)) return false;
        if (!d) return l.querySelector('p').textContent === 'No lo dice en su cotización.';
        return l.querySelector('p').textContent === `«${sinPunto(d.texto)}»` && l.querySelector('small').textContent.startsWith(d.fuente.archivo)
          && (d.fuente.fila == null || l.querySelector('small').textContent.endsWith(` ${d.fuente.fila}`));
      }), `${donde}: ${k} abierta: lo que escribió cada uno y su celda`);
    }
    linea('exclusiones').open = true;
    const lx = [...linea('exclusiones').querySelectorAll('li')];
    check(os.every((o, i) => [...o.exclusiones, ...o.exclusiones_texto].every(e => lx[i].textContent.includes(sinPunto(e.texto)) && lx[i].textContent.includes(e.fuente.archivo))
      && (o.exclusiones.length + o.exclusiones_texto.length ? true : lx[i].textContent.includes('No deja nada fuera'))), `${donde}: lo que deja fuera cada uno, con su celda`);
    const conH = os.flatMap(o => o.hallazgos).filter(x => hs.some(h => h.id === x.id));
    check(E().querySelectorAll('[data-accion=cond-hallazgo]').length === conH.length && conH.every(x => E().querySelector(`[data-accion=cond-hallazgo][data-id="${x.id}"]`)),
      `${donde}: «Ver el hallazgo» en cada condición con hallazgo (${conH.length})`);
  };

  // ---- el flujo ----
  const r = MOCK ? mockJson('condiciones') : await apiDirecta(`/licitaciones/${LIC}/condiciones`);
  const hs = esperado.hallazgos;
  check(r.oferentes.length === esperado.lic.n_cotizaciones && r.oferentes.every(o => o.leidas), `${MOCK ? 'el mock' : 'la API'} trae las ${r.oferentes.length} ofertas con sus condiciones`);
  if (!MOCK) {
    const m = mockJson('condiciones');
    check(JSON.stringify(m.oferentes.map(o => [o.oferente, o.hallazgos])) === JSON.stringify(r.oferentes.map(o => [o.oferente, o.hallazgos])), 'mock/condiciones.json coincide con la API (oferentes y sus hallazgos)');
  }
  await t.llegar(hs);
  const n0 = pedidos.length;
  const pedidosCond = () => pedidos.slice(n0).filter(p => RE_COND.test(p));

  // 1. desde el panel de Compi (en modo ejemplo, la primera lectura del mock falla: después queda guardada)
  await t.ir('compi');
  boton('¿De dónde saca esto Compi?').click();
  const panel = $('como');
  check(!panel.hidden && panel.textContent.includes('Lo que pide cada uno') && !!panel.querySelector('[data-accion=condiciones]'), 'el panel de Compi ofrece verlas');
  const volverA = h1();
  if (MOCK) {
    t.falla(RE_COND, { status: 500, cuerpo: {} });
    panel.querySelector('[data-accion=condiciones]').click();
    await hasta(() => E().querySelector('.dice [role=alert]'), 5000, 'error del mock');
    check(E().querySelector('[role=alert]').textContent === 'No pude abrir los datos de ejemplo. Vuelve a intentarlo.' && !!boton('Reintentar'), `modo ejemplo: si no puede leer el mock, lo dice («${E().querySelector('[role=alert]').textContent}»)`);
    boton('Reintentar').click();
  } else {
    t.falla(RE_COND, { demora: 400 });
    panel.querySelector('[data-accion=condiciones]').click();
    await hasta(() => h1() === 'Déjame juntar lo que pide cada uno.', 2000, 'cargando condiciones');
    check(E().querySelector('.dice[aria-busy=true]') && E().querySelector('.lado .mono').dataset.e === 'trabaja' && E().querySelector('.lado .nom').textContent === 'Compi', 'mientras las junta, Compi trabaja');
  }
  await hasta(() => h1() === TITULO, 5000, 'escena de condiciones');
  check(t.w.document.activeElement === E().querySelector('h1'), 'el foco queda en el título');
  escena(r, hs, 'escena');
  check(pedidosCond().length === (MOCK ? 2 : 1) && !pedidos.slice(n0).some(p => p.includes(MOCK ? '/api/' : '/mock/')),
    `un solo pedido${MOCK ? ' que resulte' : ''}, ${MOCK ? 'al mock' : 'a la API'} (${pedidosCond().join(', ')})`);
  boton('¿De dónde saca esto Compi?').click();
  check(!$('como').querySelector('[data-accion=condiciones]') && $('como').textContent.includes('Lo que pide cada uno'), 'estando en la escena, el panel no ofrece ir a ella');
  t.bajar(); boton('Volver →').click(); await espera(40);
  check(h1() === volverA && t.scroll === 0, `«Volver →» vuelve a donde estaba, arriba («${h1()}» / antes «${volverA}», scroll ${t.scroll})`);

  // 2. desde un hallazgo de condiciones, ir y volver
  const hc = hs.filter(h => Cond.TIPOS.includes(h.tipo));
  check(hc.length > 0, `${hc.length} hallazgos de condiciones en la licitación`);
  const aLaVista = () => hs.find(h => F.frasesDe(h, hs).titular === h1());
  for (let k = 0; k < 30 && !Cond.TIPOS.includes(aLaVista()?.tipo); k++) { boton('Verlo después →').click(); await espera(30); }
  const h = aLaVista();
  check(Cond.TIPOS.includes(h?.tipo), `llego a un hallazgo de condiciones (${h?.tipo})`);
  const ent = E().querySelector('.dice > .fu [data-accion=condiciones]');
  check(ent?.textContent === 'Ver las condiciones de todos' && antes(E().querySelector('.dice > .fu'), ent) && antes(ent, $('acciones')), 'el hallazgo ofrece «Ver las condiciones de todos», entre su fuente y sus botones');
  check(hs.filter(x => !Cond.TIPOS.includes(x.tipo)).every(x => !Cond.desdeHallazgo(x)), 'los demás hallazgos no la ofrecen');
  ent.click();
  await hasta(() => h1() === TITULO, 5000, 'condiciones desde el hallazgo');
  const ir = E().querySelector(`[data-accion=cond-hallazgo][data-id="${h.id}"]`);
  check(!!ir && !!ir.closest('details.cond'), 'la línea de ese hallazgo lleva a él');
  boton('Volver →').click(); await espera(40);
  check(h1() === F.frasesDe(h, hs).titular, '«Volver →» vuelve al hallazgo');
  E().querySelector('.dice > .fu [data-accion=condiciones]').click();
  await hasta(() => h1() === TITULO, 5000, 'condiciones otra vez');
  const otro = hc.find(x => x.id !== h.id) || h;
  E().querySelector(`[data-accion=cond-hallazgo][data-id="${otro.id}"]`).click(); await espera(40);
  check(h1() === F.frasesDe(otro, hs).titular && t.w.document.activeElement === E().querySelector('h1'), `«Ver el hallazgo» lleva a él (${otro.tipo} de ${otro.oferente_corto})`);
  check(pedidosCond().length === (MOCK ? 2 : 3), `cada vez que se abre la escena la pide de nuevo${MOCK ? ' (el mock, no: ya la tiene)' : ''} (${pedidosCond().length})`);

  // 3. desde Dell: la entrada y la nota de cada fila
  await t.ir('dell');
  await t.enDell();
  const rk = await esperado.ranking('equilibrado'), os = [...rk.oferentes].sort((a, b) => a.posicion - b.posicion);
  const filas = [...E().querySelectorAll('.rk .f')];
  const COND_T = ['exclusion', 'validez_corta', 'anticipo_alto', 'plazo_mayor', 'retencion_baja', 'garantia_baja'];
  check(os.some(o => (o.alertas_comerciales || []).length), `el ranking ${MOCK ? 'del mock ' : ''}trae alertas_comerciales`);
  check(filas.length === os.length && os.every((o, i) => {
    const n = filas[i].querySelector('.cond-n'), tiene = (o.alertas_comerciales || []).some(a => COND_T.includes(a.tipo));
    return tiene ? n?.textContent === Cond.notaDell(o, hs) && n.textContent.startsWith('Condiciones: ') : !n;
  }), 'Dell dice las condiciones de cada fila que las trae, y nada en las demás');
  for (const o of os) for (const a of o.alertas_comerciales || []) {
    const n = filas[os.indexOf(o)].querySelector('.cond-n')?.textContent || '', hh = hs.find(x => x.tipo === a.tipo && x.oferente === o.oferente);
    if (a.tipo === 'anticipo_alto') check(n.includes(`${F.num(hh.valor)} % de anticipo`), `Dell, ${o.oferente}: «${n}»`);
    if (a.tipo === 'plazo_mayor') check(n.includes(`${F.num(hh.valor)} días de plazo`), `Dell, ${o.oferente}: «${n}»`);
    if (a.tipo === 'validez_corta') check(n.includes('vence antes de adjudicar') || n.includes(`${F.num(hh.valor)} días`), `Dell, ${o.oferente}: «${n}»`);
    if (a.tipo === 'exclusion') check(n.includes(`deja fuera ${hh.partida_nombre.toLowerCase()}`), `Dell, ${o.oferente}: «${n}»`);
    if (['sobre_presupuesto', 'baja_temeraria'].includes(a.tipo)) check(!n.includes(a.texto), `Dell no copia el texto del backend (${a.tipo})`);
  }
  check(filas.every(f => f.querySelector('.n small').textContent && f.querySelector('.n').firstChild.textContent), 'la nota va bajo el historial, sin tapar el nombre');
  const dEnt = boton('Ver lo que pide cada uno además del precio');
  check(!!dEnt && antes(E().querySelector('.rk'), dEnt) && antes(dEnt, $('aQuien')), 'Dell ofrece verlas junto al ranking, antes de adjudicar');
  dEnt.click();
  await hasta(() => h1() === TITULO, 5000, 'condiciones desde Dell');
  boton('Volver →').click();
  await t.enDell();
  check(!!$('aQuien'), '«Volver →» vuelve a Dell');

  if (!MOCK) {
    // 4. errores: el detail tal cual, la red y un 404, con Reintentar y Volver
    for (const [f, msg] of [[{ status: 500, cuerpo: { detail: 'Algo falló al leer las condiciones' } }, 'Algo falló al leer las condiciones.'],
      [{ red: true }, 'No logro conectarme: revisa tu conexión a internet y vuelve a intentarlo.'], [{ status: 404, cuerpo: { detail: `No existe la licitación ${LIC}` } }, `No existe la licitación ${LIC}.`]]) {
      t.falla(RE_COND, f);
      boton('Ver lo que pide cada uno además del precio').click();
      await hasta(() => E().querySelector('.dice [role=alert]'), 5000, 'error de condiciones');
      check(h1() === 'No pude juntar las condiciones de las ofertas.' && E().querySelector('[role=alert]').textContent === msg && !!boton('Reintentar') && !!boton('Volver'),
        `error legible («${E().querySelector('[role=alert]').textContent}»), con Reintentar y Volver`);
      if (f.red) { boton('Volver').click(); await t.enDell(); continue; }
      boton('Reintentar').click();
      await hasta(() => h1() === TITULO, 5000, 'reintentar');
      check(E().querySelectorAll('details.cond').length === 9, 'Reintentar las trae');
      boton('Volver →').click();
      await t.enDell();
    }
    // 5. HTML en la respuesta: literal (sin API, lo prueba lo puro)
    const sucia = structuredClone(r);
    sucia.oferentes[0].oferente_corto = '<b id="condinj">X</b>';
    sucia.oferentes[0].plazo_dias = { valor: 999, texto: '<img src=x id="condimg" onerror="globalThis.PWN=7">', fuente: { archivo: '<i id="condarch">a</i>', hoja: null, fila: 1 } };
    t.falla(RE_COND, { status: 200, cuerpo: sucia });
    boton('Ver lo que pide cada uno además del precio').click();
    await hasta(() => h1() === TITULO, 5000, 'condiciones con HTML');
    linea('plazo').open = true;
    check(!$('condinj') && !$('condimg') && !$('condarch') && !globalThis.PWN && linea('plazo').textContent.includes('<b id="condinj">X</b>') && linea('plazo').textContent.includes('<img src=x'),
      'nombres, textos y celdas con HTML se muestran literal');
  }

  // 6. «Repetir la llegada» desde la escena: todo parte de cero
  if (h1() !== TITULO) { boton('Ver lo que pide cada uno además del precio').click(); await hasta(() => h1() === TITULO, 5000, 'condiciones antes de repetir'); }
  $('rep').click();
  await hasta(() => h1() === F.frasesDe(hs[0], hs).titular, 20000, 'llegada tras repetir desde condiciones');
  check(prog() === pendTxt(hs.length), '«Repetir» desde la escena vuelve a la llegada');
}
