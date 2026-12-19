/* El avance automático no se pierde y nada decorativo detiene la app. Con un doble del 3D (lib/avance-mono3d-falso.mjs:
   jsdom no tiene WebGL, así que el 3D real nunca está listo): con el 3D sano, nada avisa que falló; con el 3D lanzando en
   reaccionar, estado, mover, destruir y retrato, o al montar, la llegada, la decisión y el avance siguen y cada falla se
   avisa en consola. Contra la API, además: la corrida del agente que llega mientras se guarda la decisión o con el avance
   ya programado (y vuelve a pintar el hallazgo); novedades raras o que no responden (la llegada sigue y no las da por
   vistas); la salida de emergencia (salida.js) cuando la decisión no responde en 12 s («Volver a mirar», «Seguir →», la
   decisión que llega tarde no saca a la persona) o la llegada en 15 s; una respuesta rara al sumar una cotización. */
import fs from 'node:fs';
import * as modulo from 'node:module';

export default async function avance(t) {
  // el doble del 3D, antes de que app.js importe monos3d.js (cada recorrido corre en su propio proceso)
  const { load } = await import('../lib/avance-cargador-3d.mjs');
  if (modulo.registerHooks) modulo.registerHooks({ load });
  else modulo.register(new URL('../lib/avance-cargador-3d.mjs', import.meta.url));

  const { check, hasta, espera, $, E, h1, boton, muelleBtn, MOCK, LIC, BASE, apiDirecta, mockJson, pedidos } = t;
  // los avisos de la app (console.warn): lo que falla se avisa con contexto
  const avisos = [], cw = console.warn;
  console.warn = (...a) => { avisos.push(a.map(x => x?.stack || String(x)).join(' ')); cw(...a); };
  const avisado = (desde, re) => avisos.slice(desde).some(a => re.test(a));
  const sinManejar = [];
  const alRechazo = e => sinManejar.push(String(e?.stack || e));
  process.on('unhandledRejection', alRechazo);

  /* Puertas: retienen el próximo pedido de ese tipo hasta que la prueba lo suelta. respuesta: lo que se responde al soltar
     (si no, sigue al backend). */
  const RUTAS = {
    agente: new RegExp(`^GET /api/estudio/licitaciones/${LIC}/agente$`),
    decision: /^POST \/api\/estudio\/hallazgos\/[^/]+\/decision$|^POST \/api\/estudio\/licitaciones\/[^/]+\/hallazgos\/[^/]+\/decision$/,
    hallazgos: new RegExp(`^GET /api/estudio/licitaciones/${LIC}/hallazgos$`),
    novedades: new RegExp(`^GET /api/estudio/licitaciones/${LIC}/novedades$`),
  };
  const puertas = {};
  const puerta = (k, respuesta) => { let soltar; const abierta = new Promise(ok => { soltar = ok; }); puertas[k] = { abierta, respuesta }; return soltar; };
  t.regla(async (url, o, clave) => {
    const k = Object.keys(puertas).find(x => RUTAS[x].test(clave));
    if (!k) return;
    const p = puertas[k];
    delete puertas[k];
    await p.abierta;
    return p.respuesta ? t.responder(200, p.respuesta) : undefined;
  });

  // con el 3D sano desde la primera página
  globalThis.__mono3d = {};
  await t.arrancar(MOCK ? {} : { url: `${BASE}?licitacion=${LIC}` });
  const { F, A } = t;
  const H = structuredClone(t.esperado.hallazgos);
  const [h0, h1_, h2] = H.filter(h => h.estado === 'pendiente');
  const okDe = h => F.frasesDe(h, H).ok;
  const titular = h => F.frasesDe(h, H).titular;
  /* Espera la escena de h sin cortar la prueba: devuelve si llegó. */
  const llega = (h, ms, msg) => hasta(() => h1() === titular(h), ms, msg).then(() => true, () => false);
  const visto = () => t.almacen.getItem(`nextbrick.visto.${LIC}`);
  /* La demo de nuevo, en una página nueva. marca: la de la última visita (null: primera visita, sin novedades). */
  async function abrir({ marca = null } = {}) {
    if (MOCK) await A.reiniciar(LIC);   // el mock guarda las decisiones en memoria (api.js es el mismo en todas las páginas)
    else await apiDirecta(`/licitaciones/${LIC}/reiniciar`, 'POST');
    if (marca) t.almacen.setItem(`nextbrick.visto.${LIC}`, marca);
    else t.almacen.removeItem(`nextbrick.visto.${LIC}`);
    await espera(3000);   // los relojes de la página anterior (avance, salida) ya no corren: su $() mira el documento nuevo
    await t.abrirPagina(MOCK ? `${BASE}?mock=1` : `${BASE}?licitacion=${LIC}`);
  }

  // 0. El 3D sano: monta, cambia de estado y reacciona; nada avisa que falló.
  check(await llega(h0, 15000, '3D sano'), `3D sano: la llegada termina («${h1()}»)`);
  boton(okDe(h0)).click();
  await hasta(() => E().querySelector('.resp'), 3000, '3D sano: respuesta');
  check(await llega(h1_, 5000, '3D sano 2'), `3D sano: avanza solo al siguiente («${h1()}»)`);
  const l0 = globalThis.__mono3d.llamadas || {};
  check(l0.montar >= 1 && l0.estado >= 1 && l0.reaccionar >= 1 && l0.retrato >= 1, `3D sano: se usó el 3D (${JSON.stringify(l0)})`);
  check(!avisos.some(a => /falló; sigo sin eso/.test(a)), '3D sano: nada decorativo falló');

  if (!MOCK) {
    // 1. La corrida del agente llega mientras se guarda la decisión y vuelve a pintar el mismo hallazgo: el avance sigue.
    const corrida = mockJson('agente');
    let soltarAgente = puerta('agente', corrida);
    await abrir();
    check(await llega(h0, 15000, 'avance 1'), `avance 1: la llegada termina con la corrida del agente retenida («${h1()}»)`);
    const soltarDecision = puerta('decision');
    boton(okDe(h0)).click();
    await hasta(() => pedidos.at(-1)?.endsWith('/decision'), 2000, 'avance 1: decisión pedida');
    soltarAgente();
    const repinto = await hasta(() => boton(okDe(h0)) && !boton(okDe(h0)).disabled, 3000, 'repintado').then(() => true, () => false);
    check(repinto, 'avance 1: la corrida del agente vuelve a pintar el hallazgo mientras se guarda la decisión');
    soltarDecision();
    await hasta(() => E().querySelector('.resp'), 3000, 'avance 1: respuesta').catch(() => {});
    check(await llega(h1_, 5000, 'avance 1b'), `avance 1: tras ese repintado, avanza solo al siguiente («${h1()}»)`);

    // 2. La corrida llega con el avance ya programado (vuelve a pintar el hallazgo decidido): el avance sigue.
    soltarAgente = puerta('agente', corrida);
    await abrir();
    await llega(h0, 15000, 'avance 2');
    boton(okDe(h0)).click();
    await hasta(() => E().querySelector('.resp'), 3000, 'avance 2: respuesta');
    const r0 = E().querySelector('.resp');
    soltarAgente();
    const repinto2 = await hasta(() => E().querySelector('.resp') && E().querySelector('.resp') !== r0, 2000, 'repintado 2').then(() => true, () => false);
    check(repinto2, 'avance 2: la corrida vuelve a pintar el hallazgo ya decidido');
    check(await llega(h1_, 5000, 'avance 2b'), `avance 2: con el avance ya programado, el repintado no lo corta («${h1()}»)`);
  }

  // 3. El 3D lanza en todo lo que hace (salvo montar): la llegada, la decisión y el avance siguen, con aviso en consola.
  globalThis.__mono3d = { falla: { reaccionar: true, estado: true, mover: true, destruir: true, retrato: true } };
  let n0 = avisos.length;
  await abrir();
  check(await llega(h0, 15000, '3D roto'), `3D roto: la llegada termina («${h1()}»)`);
  check(!!muelleBtn('uni')?.querySelector('svg') && !muelleBtn('uni').querySelector('img'), '3D roto: el muelle usa el dibujo plano');
  boton(okDe(h0)).click();
  await hasta(() => E().querySelector('.resp'), 3000, '3D roto: respuesta').catch(() => {});
  check(!!E().querySelector('.resp'), '3D roto: la decisión se muestra');
  check(await llega(h1_, 5000, '3D roto 2'), `3D roto: avanza solo aunque la reacción del personaje lance («${h1()}»)`);
  const ll = globalThis.__mono3d.llamadas || {};
  check(ll.reaccionar >= 1 && ll.estado >= 1 && ll.retrato >= 1 && ll.mover >= 1 && ll.destruir >= 1, `3D roto: se ejercitaron las fallas (${JSON.stringify(ll)})`);
  check(avisado(n0, /La reacción del personaje 3D falló; sigo sin eso/) && avisado(n0, /El retrato 3D del muelle falló/)
    && avisado(n0, /Los personajes 3D falló/), '3D roto: cada falla se avisa en consola, con qué fue');
  // montar lanza: sin personajes 3D, todo igual
  globalThis.__mono3d = { falla: { montar: true } };
  await abrir();
  check(await llega(h0, 15000, '3D sin montar'), '3D sin montar: la llegada termina');
  boton(okDe(h0)).click();
  check(await llega(h1_, 6000, '3D sin montar 2'), '3D sin montar: avanza solo');
  check((globalThis.__mono3d.llamadas?.montar || 0) >= 1, '3D sin montar: se intentó montar');
  globalThis.__mono3d = null;

  if (MOCK) {
    // en modo ejemplo no hay API que se demore: la salida nunca aparece en el flujo normal
    await espera(500);
    check(!$('salidaq') && !avisos.some(a => /no continuó/.test(a)), 'modo ejemplo: la salida no aparece en el flujo normal');
    fin();
    return;
  }

  // 4. Novedades con datos raros o que no responden: la llegada sigue sin ellas y no las da por vistas.
  const VIEJO = '2020-01-01T00:00:00+00:00', NOV = new RegExp(`^GET /api/estudio/licitaciones/${LIC}/novedades$`);
  const escenaNovedades = () => E().textContent.includes('Desde tu última visita');
  for (const [nombre, cuerpo] of [['una nula', { novedades: [null, { tipo: 'adjudicacion' }], hasta: '2026-12-19T12:00:00+00:00', no_vistas: 2 }],
    ['un texto', { novedades: 'tres cosas', hasta: '2026-12-19T12:00:00+00:00', no_vistas: 3 }]]) {
    t.falla(NOV, { status: 200, cuerpo });
    n0 = avisos.length;
    await abrir({ marca: VIEJO });
    check(await llega(h0, 15000, `novedades con ${nombre}`), `novedades con ${nombre}: la llegada sigue al primer hallazgo («${h1()}»)`);
    check(!escenaNovedades() && visto() === VIEJO, `novedades con ${nombre}: no se cuentan ni se dan por vistas`);
    check(avisado(n0, /No pude contar las novedades/), `novedades con ${nombre}: se avisa en consola`);
  }
  const soltarNov = puerta('novedades');
  n0 = avisos.length;
  await abrir({ marca: VIEJO });
  const tn = Date.now();
  check(await llega(h0, 15000, 'novedades colgadas'), `novedades que no responden: la llegada sigue sin ellas («${h1()}», ${Date.now() - tn} ms)`);
  check(avisado(n0, /Las novedades no llegaron en 4 s/), 'novedades que no responden: se avisa en consola');
  soltarNov();

  // 5. La decisión no responde: a los 12 s aparece la salida al final de la escena. «Volver a mirar» y después llega.
  await abrir();
  await llega(h0, 15000, 'decisión colgada');
  let soltar = puerta('decision');
  n0 = avisos.length;
  boton(okDe(h0)).click();
  await espera(11000);
  check(!$('salidaq'), 'decisión colgada: antes del tope no aparece la salida');
  await hasta(() => $('salidaq'), 4000, 'salida de la decisión').catch(() => {});
  const rs = $('salidaq');
  check(!!rs && rs.textContent.includes('Todavía no logro guardar tu decisión.') && !!rs.querySelector('[role=status]'), `decisión colgada: lo dice en primera persona («${rs?.textContent.trim().split('\n')[0]}»)`);
  check(rs?.parentElement === E().querySelector('.dice') && E().querySelector('.dice').lastElementChild === rs, 'decisión colgada: la salida va al final de la escena');
  check(rs && [...rs.querySelectorAll('button')].map(b => b.textContent).join('|') === 'Volver a mirar|Seguir →' && [...rs.querySelectorAll('button')].every(b => b.type === 'button'), 'decisión colgada: «Volver a mirar» y «Seguir →»');
  const css = fs.readFileSync(t.WEB + 'css/app.css', 'utf8');
  check(!/\.salidaq[^{]*\{[^}]*position\s*:\s*(sticky|fixed)/.test(css), 'decisión colgada: la salida no es sticky');
  check(avisado(n0, /Guardar la decisión no continuó en 12 s/), 'decisión colgada: se avisa en consola');
  boton('Volver a mirar').click(); await espera(40);
  check(!$('salidaq') && !!boton(okDe(h0)) && !boton(okDe(h0)).disabled && h1() === titular(h0), '«Volver a mirar»: el hallazgo de nuevo, con sus botones');
  soltar();
  check(await llega(h1_, 6000, 'decisión que llegó tarde'), `decisión que llegó tarde: se muestra y avanza solo («${h1()}»)`);
  // «Seguir →»: al siguiente; cuando la decisión llega tarde, no lo devuelve
  soltar = puerta('decision');
  boton(okDe(h1_)).click();
  await hasta(() => $('salidaq'), 15000, 'salida 2').catch(() => {});
  check(!!$('salidaq'), 'decisión colgada 2: aparece la salida');
  boton('Seguir →')?.click();
  check(await llega(h2, 3000, 'seguir'), `«Seguir →»: pasa al siguiente («${h1()}»)`);
  soltar();
  await espera(2500);
  check(h1() === titular(h2), 'la decisión que llegó tarde no saca de la escena a la persona');
  check((await apiDirecta(`/licitaciones/${LIC}/hallazgos`)).find(h => h.id === h1_.id)?.estado === 'confirmada', 'la decisión que llegó tarde quedó guardada');

  // 6. La llegada no responde (los hallazgos): a los 15 s, «Volver a mirar» la parte de nuevo.
  const soltarH = puerta('hallazgos');
  n0 = avisos.length;
  await abrir();
  await espera(14000);
  check(!$('salidaq') && h1() !== titular(h0), 'llegada colgada: antes del tope sigue en la llegada');
  await hasta(() => $('salidaq'), 4000, 'salida de la llegada').catch(() => {});
  const rl = $('salidaq');
  check(!!rl && rl.parentElement === E().querySelector('.carga') && rl.textContent.includes('Esto está tardando más de lo normal.')
    && [...rl.querySelectorAll('button')].map(b => b.textContent).join('|') === 'Volver a mirar', `llegada colgada: «Volver a mirar» en la llegada («${rl?.textContent.trim().replace(/\s+/g, ' ')}»)`);
  check(avisado(n0, /La llegada no continuó en 15 s/), 'llegada colgada: se avisa en consola');
  boton('Volver a mirar')?.click();
  check(await llega(h0, 15000, 'volver a mirar la llegada'), `«Volver a mirar»: la llegada termina («${h1()}»)`);
  soltarH();
  await espera(600);
  check(h1() === titular(h0) && !$('salidaq'), 'la respuesta vieja de la llegada no cambia nada');

  // 7. Una respuesta rara al sumar una cotización: no queda leyendo para siempre (con la cabecera apagada).
  await abrir();
  await llega(h0, 15000, 'sumar raro');
  $('sumar').click();
  await hasta(() => $('sForm'), 2000, 'formulario de subida');
  t.escribir('sOferente', 'Oferente Raro');
  t.elegirArchivo('sArchivo', t.archivo('cotizacion-ejemplo.csv'));
  t.falla(new RegExp(`^POST /api/estudio/licitaciones/${LIC}/cotizaciones$`), { status: 200, cuerpo: { oferente: 'Oferente Raro', partidas_leidas: 3 } });   // sin hallazgos_nuevos
  n0 = avisos.length;
  E().querySelector('#sForm [type=submit]').click();
  check(await llega(h0, 15000, 'tras la respuesta rara'), `sumar con respuesta rara: vuelve a mirar la licitación («${h1()}»)`);
  check(!$('sumar').disabled && !$('rep').disabled && !$('muelle').querySelector('button:disabled'), 'sumar con respuesta rara: la cabecera y el muelle quedan activos');
  check(avisado(n0, /Sumé la cotización, pero no pude mostrar/), 'sumar con respuesta rara: se avisa en consola');

  check(avisos.filter(a => /no continuó/.test(a)).length === 3, `la salida apareció solo donde se forzó (${avisos.filter(a => /no continuó/.test(a)).length} de 3)`);
  await espera(3000);   // que los relojes de esta página no escriban sobre el reinicio final
  fin();

  function fin() {
    check(sinManejar.length === 0, `sin rechazos sin manejar (${sinManejar.length})`);
    sinManejar.slice(0, 3).forEach(e => console.log('   rechazo:', e.slice(0, 300)));
    process.off('unhandledRejection', alRechazo);
  }
}
