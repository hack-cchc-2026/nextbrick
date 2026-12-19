/* «Desde tu última visita»: la primera visita no cuenta nada y anota hasta dónde había; lo que hace «otro» directo a la
   API sí se cuenta al volver (una cosa: la cuenta Dell; dos de distintos integrantes: Uni), en una escena antes del primer
   hallazgo; se dan por vistas con «Seguir →» o saliendo por el muelle; lo que hace la persona en su visita no es novedad;
   si la API de novedades falla, la llegada sigue igual y la marca no se mueve. Cabecera: rótulos cortos, logo y dos
   filas bajo 1100 px. En modo ejemplo no hay novedades. */
import fs from 'node:fs';

export default async function novedades(t) {
  const { check, hasta, espera, $, E, h1, prog, boton, muelleBtn, fondo, MOCK, LIC, BASE, apiDirecta, pedidos } = t;
  const NOV = new RegExp(`^GET /api/estudio/licitaciones/${LIC}/novedades$`);
  const novPedidos = [];
  t.regla(url => { if (url.pathname.endsWith('/novedades')) novPedidos.push(url.search); });
  await t.arrancar();
  const { F, P, A, esperado } = t;
  const HS = structuredClone(esperado.hallazgos);
  const titularDe = h => F.frasesDe(h, HS).titular;
  const abrirPagina = url => t.abrirPagina(url);
  await t.llegar(HS);
  const NUNCA = '1970-01-01T00:00:00+00:00';
  const vistoDe = id => t.almacen.getItem(`nextbrick.visto.${id}`);
  const desdeDe = q => q === '' ? null : new URLSearchParams(q).get('desde');
  const URL_LIC = `${BASE}?licitacion=${LIC}`;
  const items = () => [...E().querySelectorAll('.dice .chq li')];
  const enEscena = () => E().textContent.includes('Desde tu última visita');
  const novedadesApi = desde => apiDirecta(`/licitaciones/${LIC}/novedades${desde ? `?desde=${encodeURIComponent(desde)}` : ''}`);
  /* La escena de novedades tal como la dio la API (r: GET …/novedades), contada por quien. */
  function escenaNovedades(r, quien, donde) {
    const c = P.integrante(quien), lis = items();
    check(h1() === F.novedadesTxt(r.novedades.length), `${donde}: «${h1()}»`);
    check(E().querySelector('.lado .nom')?.textContent === c.nombre && fondo() === c.fondo && muelleBtn(quien).getAttribute('aria-current') === 'true', `${donde}: la cuenta ${c.nombre}, con su color`);
    check(E().querySelector('.dice .cod').textContent === `${esperado.lic.nombre} · ${esperado.lic.obra}`, `${donde}: código con la licitación`);
    check(lis.length === r.novedades.length && r.novedades.every((n, i) => lis[i].querySelector('b').textContent === n.titulo
      && lis[i].querySelector('p')?.textContent === n.detalle && lis[i].querySelector('small').textContent === F.cuandoTxt(n.fecha)),
      `${donde}: una línea por novedad con su título y detalle tal cual, en orden (${r.novedades.map(n => n.tipo).join(', ')})`);
    const acc = E().querySelector('.dice > .acc');
    check(acc === E().querySelector('.dice').lastElementChild && acc.textContent === 'Seguir →', `${donde}: «Seguir →» al final de la escena`);
    check(!t.w.document.querySelector('select, dialog, table'), `${donde}: sin <select>, <dialog> ni tablas`);
  }

  // cabecera: rótulos cortos con el nombre completo para lectores, y el logo antes del nombre
  check($('rep').textContent === '↻ Repetir' && $('rep').getAttribute('aria-label') === 'Repetir la llegada', 'cabecera: «↻ Repetir» con aria-label «Repetir la llegada»');
  check(t.w.document.querySelector('.top .logo + b')?.textContent === 'Brickies by NextBrick' && t.w.document.querySelector('.top .logo + b .por')?.textContent === ' by NextBrick', 'cabecera: el logo va antes de «Brickies», con «by NextBrick» aparte');
  const css = fs.readFileSync(t.WEB + 'css/app.css', 'utf8');
  check(/@media \(max-width:1100px\)\{[^}]*\.top\{[^}]*flex-wrap:wrap/.test(css) && !/\.top[^{]*\{[^}]*sticky/.test(css), 'cabecera: dos filas bajo 1100 px, sin sticky');
  if (MOCK) {
    check(!pedidos.some(p => p.endsWith('/novedades')) && !enEscena() && vistoDe(LIC) === null, 'modo ejemplo: no pide novedades, no las cuenta ni anota visitas');
    check(await A.novedades(LIC) === null, 'mock: novedades() da null');
    return;
  }
    // primera visita: no cuenta nada y anota hasta dónde había
    await apiDirecta(`/licitaciones/${LIC}/reiniciar`, 'POST');
    t.almacen.removeItem(`nextbrick.visto.${LIC}`);
    let n0 = novPedidos.length;
    await abrirPagina(URL_LIC);
    await hasta(() => h1() === titularDe(HS[0]), 10000, 'primera visita: el primer hallazgo');
    const todo = await novedadesApi(null);
    check(novPedidos.length === n0 + 1 && desdeDe(novPedidos.at(-1)) === null, 'primera visita: pide las novedades sin «desde»');
    check(vistoDe(LIC) === (todo.hasta || NUNCA), `primera visita: anota hasta dónde había (${vistoDe(LIC)}; la API tenía ${todo.novedades.length})`);
    check(!enEscena(), 'primera visita: no cuenta nada');

    // otro adjudica (directo a la API): al volver, Dell lo cuenta antes del primer hallazgo
    const marca0 = vistoDe(LIC), [o1, o2] = esperado.lic.cotizaciones.map(c => c.oferente);
    await apiDirecta(`/licitaciones/${LIC}/adjudicacion`, 'POST', { oferente: o1 });
    const nv1 = await novedadesApi(marca0);
    check(nv1.novedades.length === 1 && nv1.novedades[0].tipo === 'adjudicacion', `la API trae la adjudicación de otro como novedad («${nv1.novedades[0]?.titulo}»)`);
    n0 = novPedidos.length;
    await abrirPagina(URL_LIC);
    await hasta(() => h1() === F.novedadesTxt(1), 10000, 'novedades: una');
    check(desdeDe(novPedidos[n0]) === marca0, 'pide las novedades desde la última visita');
    escenaNovedades(nv1, 'dell', 'una novedad');
    check(prog() === `Adjudicada a ${o1}`, `cabecera: «${prog()}»`);
    check(vistoDe(LIC) === marca0, 'mientras están a la vista, todavía no se dan por vistas');
    boton('Seguir →').click();
    await hasta(() => h1() === titularDe(HS[0]), 3000, 'Seguir: el primer hallazgo');
    check(t.w.document.activeElement === E().querySelector('h1'), '«Seguir →» lleva al primer hallazgo, con el foco en el titular');
    check(vistoDe(LIC) === nv1.hasta, `al seguir se dan por vistas (${vistoDe(LIC)})`);
    n0 = novPedidos.length;
    await abrirPagina(URL_LIC);
    await hasta(() => h1() === titularDe(HS[0]), 10000, 'al volver: el primer hallazgo');
    check(desdeDe(novPedidos[n0]) === nv1.hasta && !enEscena(), 'al volver a entrar ya no aparecen');

    // dos de distintos integrantes (una consulta enviada y otra adjudicación, por otro): las cuenta Uni
    const conConsulta = HS.filter(h => F.frasesDe(h, HS).consulta && P.integranteDe(h)?.id !== 'dell');
    const primeroDe = h => HS.find(x => P.integranteDe(x)?.id === P.integranteDe(h)?.id) === h;
    const hUi = conConsulta.find(primeroDe), hApi = conConsulta.find(h => h !== hUi);
    const borrador = await apiDirecta(`/licitaciones/${LIC}/hallazgos/${hApi.id}/consulta`, 'POST');
    await apiDirecta(`/licitaciones/${LIC}/hallazgos/${hApi.id}/consulta/enviada`, 'POST', { asunto: borrador.asunto, cuerpo: borrador.cuerpo });
    await apiDirecta(`/licitaciones/${LIC}/adjudicacion`, 'POST', { oferente: o2 });
    const nv2 = await novedadesApi(vistoDe(LIC));
    check(nv2.novedades.map(n => n.tipo).sort().join() === 'adjudicacion,consulta_enviada', `la API trae dos: ${nv2.novedades.map(n => n.tipo).join(', ')}`);
    await abrirPagina(URL_LIC);
    await hasta(() => h1() === F.novedadesTxt(2), 10000, 'novedades: dos');
    escenaNovedades(nv2, 'uni', 'dos novedades');
    muelleBtn('archi').click(); await espera(30);
    check(E().querySelector('.lado .nom')?.textContent === 'Archi' && vistoDe(LIC) === nv2.hasta, 'salir por el muelle también las da por vistas');

    // lo que hace la persona en esta visita no es novedad para ella
    const cid = P.integranteDe(hUi).id;
    muelleBtn(cid).click();
    await hasta(() => h1() === titularDe(hUi), 3000, 'el hallazgo a consultar');
    boton('Preguntarle al oferente').click();
    await hasta(() => boton('Ya la envié'), 8000, 'borrador');
    const m1 = vistoDe(LIC);
    boton('Ya la envié').click();
    await hasta(() => vistoDe(LIC) !== m1, 5000, 'la marca avanza tras la acción propia');
    const yo = await novedadesApi(m1);
    check(yo.novedades.length === 1 && yo.novedades[0].tipo === 'consulta_enviada' && vistoDe(LIC) === yo.hasta, 'tras «Ya la envié», la marca avanza hasta la consulta propia');
    await abrirPagina(URL_LIC);
    await hasta(() => h1() === titularDe(HS[0]), 10000, 'tras la acción propia: el primer hallazgo');
    check(!enEscena(), 'la consulta propia no se cuenta como novedad');

    // si la API de novedades falla, la llegada sigue igual y la marca no cambia
    const m2 = vistoDe(LIC);
    await apiDirecta(`/licitaciones/${LIC}/adjudicacion`, 'POST', { oferente: o1 });
    t.falla(NOV, { status: 500, cuerpo: { detail: 'falla simulada' } });
    await abrirPagina(URL_LIC);
    await hasta(() => h1() === titularDe(HS[0]), 10000, 'con la API de novedades caída: el primer hallazgo');
    check(!enEscena() && vistoDe(LIC) === m2, 'novedades caídas: no estorba la llegada ni mueve la marca');
    await abrirPagina(URL_LIC);
    await hasta(() => h1() === F.novedadesTxt(1), 10000, 'la que no se pudo contar se cuenta después');
    check(items()[0]?.querySelector('b').textContent === `Adjudicada a ${o1}`, 'la que no se pudo contar se cuenta en la visita siguiente');
    boton('Seguir →').click(); await espera(30);
}
