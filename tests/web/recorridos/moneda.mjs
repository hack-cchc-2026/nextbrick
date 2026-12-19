/* Corregir a mano la moneda o el IVA con que Uni leyó una cotización (hallazgo iva_o_moneda, versiones.js), sobre
   Eléctricas (alto-maule: Faradio con IVA incluido, Ampere en UF): la entrada «¿La leí mal?» junto a la evidencia y antes
   de las decisiones; el formulario con el selector propio (moneda e IVA, clic y teclado), sin cambios avisa, un 422, la
   corrección real (manda solo lo que cambió): el hallazgo de Faradio desaparece y queda «Seguir →»; el de Ampere sigue con
   la lectura nueva; Cancelar. Reiniciar deshace las correcciones. En modo ejemplo no hay hallazgos de moneda: las funciones
   puras (leida, validar, cuerpo) y que corregir avisa que necesita la API. */
import fs from 'node:fs';

export default async function moneda(t) {
  const { check, hasta, espera, $, E, h1, boton, muelleBtn, antes, MOCK, BASE, apiDirecta, pedidos } = t;
  const AM = 'alto-maule-electricas';
  t.esperables(/Indica `moneda` \(CLP o UF\) y\/o `iva`/);
  await t.arrancar(MOCK ? {} : { url: `${BASE}?licitacion=${AM}` });
  const { F, A } = t;
  const V = await t.modulo('versiones');

  // funciones puras: con qué se leyó, validar, el cuerpo (solo lo que cambió)
  check(JSON.stringify(V.leida({ moneda_iva: { moneda_original: 'UF', iva_original: 'neto' } }, { moneda_original: 'CLP', iva_original: 'incluido' })) === '{"moneda":"UF","iva":"neto"}'
    && JSON.stringify(V.leida({}, { moneda_original: 'CLP', iva_original: 'incluido' })) === '{"moneda":"CLP","iva":"incluido"}'
    && JSON.stringify(V.leida({}, null)) === '{"moneda":"CLP","iva":"desconocido"}', 'leida: del hallazgo, si no de la cotización, si no CLP y desconocido');
  check(V.validar({ moneda: 'CLP', iva: 'neto' }, { moneda: 'CLP', iva: 'neto' })?.texto === 'Es lo mismo con que la leí: cambia la moneda o el IVA.' && V.validar({ moneda: 'UF', iva: 'neto' }, { moneda: 'CLP', iva: 'neto' }) === null,
    'validar: igual a lo leído avisa; otro, no');
  check(JSON.stringify(V.cuerpo({ moneda: 'CLP', iva: 'neto' }, { moneda: 'CLP', iva: 'incluido' })) === '{"iva":"neto"}' && JSON.stringify(V.cuerpo({ moneda: 'UF', iva: 'exento' }, { moneda: 'CLP', iva: 'neto' })) === '{"moneda":"UF","iva":"exento"}',
    'cuerpo: solo lo que cambió');

  if (MOCK) {
    let e1; try { await A.corregirMoneda(t.LIC, 'Redes', { iva: 'neto' }); } catch (e) { e1 = e; }
    check(e1?.message === 'En modo ejemplo no se puede corregir la moneda ni el IVA: para eso hace falta la versión conectada.', `modo ejemplo: «${e1?.message}»`);
    check(!E().querySelector('#normP') && !pedidos.some(p => /\/normalizacion$/.test(p)), 'modo ejemplo: sin hallazgos de moneda, no se ofrece ni se pide nada');
    return;
  }

  const hsAM = await apiDirecta(`/licitaciones/${AM}/hallazgos`), licAM = await apiDirecta(`/licitaciones/${AM}`);
  const hF = hsAM.find(h => h.tipo === 'iva_o_moneda' && h.moneda_iva?.iva_original === 'incluido'), hA = hsAM.find(h => h.tipo === 'iva_o_moneda' && h.moneda_iva?.moneda_original === 'UF');
  if (!check(!!hF && !!hA, 'alto-maule trae los dos hallazgos iva_o_moneda (IVA incluido y UF)')) return;
  check(licAM.cotizaciones.every(c => !c.normalizacion_manual), 'parte sin correcciones a mano');
  check(!/\.norm[^{]*\{[^}]*sticky/.test(fs.readFileSync(t.WEB + 'css/app.css', 'utf8')), 'CSS: la moneda/IVA sin position:sticky');
  await hasta(() => h1() && E().querySelector('#acciones'), 10000, 'alto-maule');
  const NORM = /^POST .*\/normalizacion$/;
  const irAl = async h => {
    muelleBtn('uni').click(); await espera(30);
    for (let i = 0; i < 40 && !(E().querySelector('#normP') && E().querySelector('.cod').textContent.includes(h.oferente)); i++) { boton('Verlo después →').click(); await espera(15); }
    return !!E().querySelector('#normP') && E().querySelector('.cod').textContent.includes(h.oferente);
  };
  const fu = () => $('normP').textContent.replace(/\s+/g, ' ').trim();
  const enviar = () => E().querySelector('.norm [type=submit]').click();

  // Faradio (IVA incluido): neto; el hallazgo desaparece
  check(await irAl(hF), 'el hallazgo de Faradio tiene el lugar de la moneda/IVA');
  check(fu() === `La leí ${F.leidaTxt('CLP', 'incluido')}. ¿La leí mal? Está en otra moneda · El IVA es otro` && fu().startsWith('La leí en pesos y con el IVA incluido.'), `normalización: «${fu()}»`);
  check(antes(E().querySelector('.ev, .fu'), $('normP')) && antes($('normP'), $('acciones')), 'normalización: junto a la evidencia, antes de las decisiones');
  E().querySelector('[data-accion=norm][data-foco=nIva]').click();
  check(t.w.document.activeElement?.id === 'nIva' && t.valorDe('nMoneda') === 'CLP' && t.valorDe('nIva') === 'incluido', '«El IVA es otro»: abre con lo leído, el foco en el IVA');
  t.aria('nIva', 'IVA', F.IVAS.map(x => x[0]), 'incluido', 'normalización: IVA');
  t.aria('nMoneda', 'Moneda', F.MONEDAS.map(x => x[0]), 'CLP', 'normalización: moneda');
  t.sinNativos('normalización', 'select, dialog, input[type=date], input[type=checkbox], input[type=radio]');
  enviar(); await espera(20);
  check($('n-aviso')?.textContent === 'Es lo mismo con que la leí: cambia la moneda o el IVA.' && !pedidos.some(p => NORM.test(p)), 'sin cambios: avisa y no manda nada');
  t.elegirClic('nIva', 'neto');
  check(!$('n-aviso'), 'al elegir otro, se va el aviso');
  t.falla(NORM, { status: 422, cuerpo: { detail: 'Indica `moneda` (CLP o UF) y/o `iva`' } });
  enviar();
  await hasta(() => $('n-aviso'), 3000, 'norm 422');
  check($('n-aviso').textContent === 'Indica `moneda` (CLP o UF) y/o `iva`.' && t.valorDe('nIva') === 'neto' && t.w.document.activeElement === E().querySelector('.norm [type=submit]'), '422: el detail tal cual y lo elegido sigue');
  const netoAntes = licAM.cotizaciones.find(c => c.oferente === hF.oferente).neto_ofertado;
  enviar();
  await hasta(() => $('normOk'), 10000, 'Faradio corregida');
  const mandF = t.ultima(NORM);
  check(JSON.stringify(mandF.enviado) === '{"iva":"neto"}' && mandF.clave.endsWith(`/cotizaciones/${encodeURIComponent(hF.oferente)}/normalizacion`) && mandF.status === 200, `manda solo lo que cambió (${JSON.stringify(mandF.enviado)})`);
  const cotF = (await apiDirecta(`/licitaciones/${AM}`)).cotizaciones.find(c => c.oferente === hF.oferente);
  check(cotF.iva_original === 'neto' && cotF.normalizacion_manual === true, 'la API la corrigió (a mano)');
  const sigueF = (await apiDirecta(`/licitaciones/${AM}/hallazgos`)).some(h => h.id === hF.id);
  const cierreF = F.normalizadaCierre(hF.oferente_corto || hF.oferente, cotF, netoAntes);
  check($('normOk').textContent === cierreF.listo && t.w.document.activeElement === $('normOk'), `resultado: «${$('normOk').textContent}»`);
  check(sigueF === false && !$('acciones') && !!boton('Seguir →') && h1() === cierreF.titular && E().querySelector('.dice > p').textContent === cierreF.detalle, `el hallazgo desapareció: dice lo que quedó («${h1()}»), sin decisiones, con «Seguir →»`);
  check(muelleBtn('uni').getAttribute('aria-current') === 'true', 'el muelle sigue marcando a Uni');
  boton('Seguir →').click(); await espera(30);
  check(!E().querySelector('#normOk'), '«Seguir →» deja la escena');

  // Ampere (UF, sin IVA): Cancelar; después IVA incluido con el teclado; el hallazgo sigue (sigue en UF) con la lectura nueva
  check(await irAl(hA), 'el hallazgo de Ampere');
  check(fu().startsWith('La leí en UF y sin IVA.'), `Ampere: «${fu()}»`);
  E().querySelector('[data-accion=norm][data-foco=nMoneda]').click();
  check(t.w.document.activeElement?.id === 'nMoneda', '«Está en otra moneda»: el foco en la moneda');
  boton('Cancelar').click();
  check(!E().querySelector('.norm') && t.w.document.activeElement?.dataset.accion === 'norm', 'Cancelar: vuelve a la entrada, con el foco en ella');
  E().querySelector('[data-accion=norm][data-foco=nIva]').click();
  t.elegirTeclado('nIva', 'incluido');
  enviar();
  await hasta(() => $('normOk'), 10000, 'Ampere corregida');
  check(JSON.stringify(t.ultima(NORM).enviado) === '{"iva":"incluido"}', 'Ampere: manda solo el IVA');
  const cotA = (await apiDirecta(`/licitaciones/${AM}`)).cotizaciones.find(c => c.oferente === hA.oferente);
  check(cotA.iva_original === 'incluido' && cotA.moneda_original === 'UF' && cotA.normalizacion_manual === true, 'la API la dejó en UF con IVA incluido');
  check(!!$('acciones') && fu().includes(`La leí ${F.leidaTxt('UF', 'incluido')}.`) && $('normOk').textContent.startsWith('Listo: ahora la leo en UF y con el IVA incluido.'),
    `el hallazgo sigue, con la lectura nueva («${fu().slice(0, 90)}»)`);

  // reiniciar deshace las correcciones
  await t.reiniciarBackend();
  const licR = await apiDirecta(`/licitaciones/${AM}`);
  check(licR.cotizaciones.every(c => !c.normalizacion_manual) && licR.cotizaciones.find(c => c.oferente === hF.oferente).iva_original === 'incluido'
    && (await apiDirecta(`/licitaciones/${AM}/hallazgos`)).some(h => h.id === hF.id), 'reiniciar deshace las correcciones (vuelve el hallazgo de Faradio)');
}
