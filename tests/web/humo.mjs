/* Prueba de humo del front, en modo ejemplo: Tus obras → la ficha → un pendiente → decidir → corregir la moneda o el
   IVA → la recomendación. Lo esperado sale de web/mock/*.json, no de textos fijos (salvo frases propias del front).
   El mock no trae hallazgos de moneda: se suma uno (iva_o_moneda) a la respuesta de hallazgos. */
export default async function humo(t) {
  const { check, hasta, $, $$, texto } = t;
  const lic = t.mockJson('licitacion'), hs = t.mockJson('hallazgos'), ranking = t.mockJson('ranking');
  const ID = lic.id, cot = lic.cotizaciones[0];
  const HM = { ...hs[0], id: `${ID}-iva_o_moneda-prueba`, paso: '02', tipo: 'iva_o_moneda', codigo: null, partida_nombre: null,
    oferente: cot.oferente, oferente_corto: cot.oferente_corto, valor: 1190000, referencia: 1000000, unidad: 'CLP', delta_pct: null,
    motivo: 'normalizada', diferencia_clp: 190000, texto_original: null, estado: 'pendiente',
    moneda_iva: { moneda_original: 'CLP', iva_original: 'incluido', factor_aplicado: 1 / 1.19, uf_usada: null } };
  t.regla(url => url.pathname === '/mock/hallazgos.json' ? [...hs, HM] : undefined);
  t.esperables(/En modo ejemplo no se puede corregir/);

  // Tus obras
  await t.abrir();
  await hasta(() => $(`#inicio a[href*="obra=${ID}"]`), 8000, 'Tus obras');
  check(texto('#inicio').includes(lic.obra || lic.nombre), `Tus obras: está «${lic.obra || lic.nombre}»`);
  check(!!$('#inicio a.in-correos[href*="correos=1"]'), 'Tus obras: la entrada a los correos');
  // «Limpiar demo» solo si la API tiene /demo/reiniciar: el modo ejemplo no lo tiene, así que el enlace queda oculto
  check(!!$('#inicio .in-limpiar') && $('#inicio .in-limpiar').hidden, 'Tus obras: «Limpiar demo» oculto en el modo ejemplo');
  check(!$('#entrada, .en-login'), 'Tus obras: sin login, se entra directo');
  check(texto('#inSesion').includes('Demo'), 'Tus obras: la sesión de demo queda a nombre de «Demo»');
  check(!$('#escena, #muelle, #obra, #prog') && !$$('a[href*="licitacion="]').length, 'Tus obras: nada de la vista antigua');
  t.sinNativos('Tus obras');

  // la ficha: un apartado por integrante con pendientes y el enlace a revisar
  await t.abrir(`&obra=${ID}`);
  const revisar = await hasta(() => $(`#inicio a[href*="obra=${ID}"][href*="&p="]`), 8000, 'la ficha');
  check(texto('#inicio h1') === (lic.obra || lic.nombre), `ficha: el título es la obra (${texto('#inicio h1')})`);
  check(!!$(`#inicio a[href*="etapa=recomendacion"]`), 'ficha: el proceso lleva a la recomendación');
  t.sinNativos('ficha');

  // un pendiente: decidir
  const p0 = new URL(revisar.href).searchParams.get('p');
  await t.abrir(`&obra=${ID}&p=${encodeURIComponent(p0)}`);
  const si = await hasta(() => $('#inicio .rv-acc [data-d=confirmar]'), 8000, 'el pendiente');
  check(!!$('#inicio .rv-acc [data-d=descartar]'), 'pendiente: confirmar y descartar');
  si.click();
  await hasta(() => texto('#inicio .fm-resp'), 4000, 'la respuesta a la decisión');
  const api = await t.modulo('api');
  const h0 = (await api.getHallazgos(ID)).find(h => h.id === p0);
  check(h0?.estado === 'confirmada', `pendiente: quedó confirmado (${h0?.estado})`);
  t.sinNativos('pendiente');

  // moneda/IVA: el formulario con el selector propio; sin cambios avisa; en modo ejemplo la API no está
  await t.abrir(`&obra=${ID}&p=${encodeURIComponent(HM.id)}`);
  const abrir = await hasta(() => $('#inicio [data-mn=abrir]'), 8000, 'el pendiente de moneda');
  check(texto('#rvNorm').startsWith('La leí'), `moneda: «${texto('#rvNorm').slice(0, 60)}»`);
  abrir.click();
  await hasta(() => $('#mnForm'), 2000, 'el formulario de moneda');
  check(['mnMoneda', 'mnIva'].every(id => $('#' + id)?.getAttribute('role') === 'combobox'), 'moneda: moneda e IVA con el selector propio');
  check($('#inicio .rv-acc')?.hidden === true, 'moneda: con el formulario abierto no se ofrece decidir');
  t.sinNativos('moneda');
  $('#mnForm [type=submit]').click();
  await hasta(() => $('#mnAviso'), 2000, 'el aviso sin cambios');
  check(texto('#mnAviso') === 'Es lo mismo con que la leí: cambia la moneda o el IVA.', `moneda sin cambios: «${texto('#mnAviso')}»`);
  t.elegir('mnIva', 'neto');
  check(!$('#mnAviso') && $('#mnIva').dataset.valor === 'neto', 'moneda: al elegir otro IVA se va el aviso');
  $('#mnForm [type=submit]').click();
  await hasta(() => /modo ejemplo/.test(texto('#mnAviso')), 4000, 'el aviso del modo ejemplo');
  check(!t.pedidos.some(p => /normalizacion$/.test(p)), 'moneda: en modo ejemplo no se pide nada a la API');
  $('#mnForm [data-mn=no]').click();
  check(!$('#mnForm') && $('#inicio .rv-acc')?.hidden === false, 'moneda: Cancelar cierra el formulario y vuelven las decisiones');

  // la recomendación
  await t.abrir(`&obra=${ID}&etapa=recomendacion`);
  await hasta(() => $$('#inicio .rc-rk li').length, 8000, 'la recomendación');
  const n = ranking.equilibrado.oferentes.length;
  check($$('#inicio .rc-rk li').length === n, `recomendación: ${n} ofertas en el ranking`);
  check($('#rcQuien')?.getAttribute('role') === 'combobox', 'recomendación: a quién adjudicar, con el selector propio');
  t.sinNativos('recomendación');

  // El tutorial: ?guia=1 arma el recorrido en que cada Brickie se presenta (web/js/guia/<id>.js): parte directo en Uni
  // (sin saludo, «Tus obras» ni ficha), cada uno con su voz y un globo, y cierra Armando; el plan queda guardado
  const antes = t.pedidos.length;
  await t.abrir('&guia=1');
  await t.modulo('armando');
  const leeR = () => JSON.parse(t.w.sessionStorage.getItem('nb.armando.recorrido.v3') || 'null');
  const r = await hasta(() => leeR()?.plan?.length && leeR(), 8000, 'el plan de Armando');
  const voces = [...new Set(r.plan.map(e => e.voz))].join(), N = r.plan.length;
  check(voces === 'uni,compi,billi,archi,dell,cady,armando' && r.plan.slice(0, -1).every(e => e.voz === e.b && e.id === 'voz'), `tutorial: cada Brickie se presenta en orden y cierra Armando (${voces})`);
  check(N === 7 && r.plan.slice(0, -1).every(e => !e.k), `tutorial: un globo por Brickie más el cierre (${N} pasos)`);
  check(r.i === 0 && r.plan[0].voz === 'uni' && !r.plan.some(e => ['hola', 'obra', 'linea', 'equipo'].includes(e.id)), 'tutorial: parte directo en Uni, sin la ficha');
  check(new URL(r.plan.find(e => e.voz === 'cady').url, 'http://x').searchParams.get('etapa') === 'lote' && r.plan.at(-1).voz === 'armando', 'tutorial: Cady en su etapa y Armando al final');
  await t.abrir(new URL(r.plan[0].url, 'http://x').search.replace(/^\?mock=1/, ''));
  await import(new URL('../../web/js/armando.js?otra=1', import.meta.url).href);
  await hasta(() => texto('#armando .arm-n') === `1 de ${N}` && texto('#armQ') === 'Uni' && /^Hola, soy Uni\b/.test(texto('#armX')), 10000, 'el globo de Uni');
  check(texto('#armQ') === 'Uni' && /^Hola, soy Uni\b/.test(texto('#armX')) && texto('#armT').length > 3, `tutorial: Uni se presenta con su voz en el texto del globo («${texto('#armQ')}: ${texto('#armT')} ${texto('#armX').slice(0, 40)}…»)`);
  check($('#armando')?.dataset.voz === 'uni' && /Ordena/.test(texto('#armando .arm-rol')), 'tutorial: la cabecera del globo lleva el oficio de quien habla');
  check(!/undefined|null|NaN|\[object/.test(texto('#armando .arm-globo')), 'Armando: el globo no muestra undefined, null ni NaN');
  check(!/cuadrilla/i.test(texto('#armando .arm-globo')), 'Armando: el globo no dice «cuadrilla»');
  check(!!$('#armando .arm-tapa'), 'Armando: lo oscuro es una tapa aparte (el sector iluminado deja pasar los clics)');
  const tecla = k => t.w.document.dispatchEvent(new t.w.KeyboardEvent('keydown', { key: k, bubbles: true, cancelable: true }));
  globalThis.PopStateEvent = t.w.PopStateEvent; globalThis.dispatchEvent = e => t.w.dispatchEvent(e);   // entre pendientes no recarga
  await new Promise(r => setTimeout(r, 500));
  tecla('ArrowRight');
  await hasta(() => leeR()?.i === 1, 6000, 'con → pasa al paso siguiente');
  const j = r.plan.findIndex(e => e.voz === 'compi');
  for (let k = 1; k < j; k++) { await new Promise(r => setTimeout(r, 900)); tecla('ArrowRight'); await hasta(() => leeR()?.i === k + 1, 6000, 'con → sigue'); }
  await hasta(() => texto('#armando .arm-n') === `${j + 1} de ${N}` && texto('#armQ') === 'Compi', 10000, 'el globo de Compi');
  check(/^Hola, soy Compi\b/.test(texto('#armX')) && $('#armando')?.dataset.voz === 'compi', 'tutorial: la flecha lleva de Uni a Compi, que se presenta con su voz');
  check(!t.pedidos.slice(antes).some(p => /^(POST|PUT|PATCH|DELETE)/.test(p)), 'Armando: no escribe nada en la API');
}
