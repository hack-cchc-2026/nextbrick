/* Dell con el cuarto criterio, «Integral»: va en el mismo control que los otros tres, al final, y Equilibrado sigue por
   defecto; su ranking calza con la API; Dell dice en una frase qué pondera de más (condiciones y presupuesto), por qué
   el primero y por qué no la oferta más baja; con Precio vuelve a lo de siempre; el cuadro y el informe se descargan con
   el criterio a la vista; adjudicar manda el criterio y la API lo guarda; Cady parte con ese preset. En modo ejemplo,
   lo mismo con web/mock/ranking.json, sin cuadro y sin llamar a la API al adjudicar. */
export default async function integral(t) {
  const { check, hasta, $, E, h1, boton, muelleBtn, MOCK, LIC, apiDirecta, pedidos } = t;
  /* Cady: se anota la query de /api/cad/inicio y se deja pasar (lo demás de Cady lo recorre cady.mjs). */
  const inicios = [];
  t.regla(url => { if (url.pathname === '/api/cad/inicio') inicios.push(url.search); });
  await t.arrancar();
  const { F, esperado } = t;
  const HS = structuredClone(esperado.hallazgos);
  await t.llegar(HS);

  const filasDell = () => [...E().querySelectorAll('.rk .f')].map(f => [f.querySelector('.n').firstChild.textContent, +f.querySelector('.pt').textContent]);
  const parrafos = () => [...E().querySelectorAll('.dice>p')].map(p => p.textContent);
  const elegido = () => E().querySelector('.crit [aria-pressed=true]')?.dataset.p;
  const criterio = async p => {
    E().querySelector(`.crit [data-p=${p}]`).click();
    await hasta(() => elegido() === p && filasDell().length, 4000, `criterio ${p}`);
  };
  const adjudicaciones = () => t.respuestas.filter(r => r.clave === `POST /api/estudio/licitaciones/${LIC}/adjudicacion`);

  // Dell, con todo pendiente: el control de criterios
  muelleBtn('dell').click();
  await hasta(() => h1().startsWith('Con tu criterio') && $('aQuien'), 5000, 'Dell');
  const crit = [...E().querySelectorAll('.crit [data-accion=preset]')];
  check(crit.map(b => b.textContent).join('|') === 'Precio|Equilibrado|Cumplimiento|Integral' && crit.every(b => b.tagName === 'BUTTON' && b.hasAttribute('aria-pressed')),
    'cuatro criterios en el mismo control; Integral al final');
  check(elegido() === 'equilibrado', 'por defecto sigue Equilibrado');
  check(!parrafos().some(p => p.startsWith('Con el criterio integral')), 'con Equilibrado no habla de condiciones');
  t.sinNativos('Dell');

  // Integral: ranking, pesos y la explicación
  await criterio('integral');
  const rI = await esperado.ranking('integral'), osI = [...rI.oferentes].sort((a, b) => a.posicion - b.posicion);
  check(JSON.stringify(filasDell()) === JSON.stringify(osI.map(o => [o.oferente, o.puntaje])), 'Integral: mismo orden y puntajes que la API');
  check(h1() === `Con tu criterio, te recomendaría ${osI[0].oferente}.`, `Integral: recomienda a ${osI[0].oferente}`);
  check(E().querySelector('.pesos').textContent.includes(`condiciones ${F.num(rI.pesos.condiciones)} %`), `Integral: los pesos incluyen condiciones (${F.num(rI.pesos.condiciones)} %)`);
  const ps = parrafos();
  check(ps[0] === F.resumen(rI, HS), 'Integral: el resumen de siempre va primero');
  check(ps[1] === `Con el criterio integral miro además las condiciones de cada oferta (anticipo, plazo, validez, garantías y lo que excluye) y cuánto se aleja del presupuesto: eso pesa ${F.num(rI.pesos.condiciones)} % del puntaje.`,
    `Dell dice en una frase qué pondera de más («${ps[1]}»)`);
  const porque = ps[2] || '', vs = osI[0].vs_presupuesto.diferencia_ajustado_pct;
  check(porque.startsWith(`${osI[0].oferente_corto} no tiene reparos en sus condiciones y queda ${F.num(Math.abs(vs), 1)} % ${vs > 0 ? 'sobre' : 'bajo'} el presupuesto.`),
    `por qué el primero, con condiciones y presupuesto («${porque.slice(0, 90)}…»)`);
  const barata = osI.find(o => o.posicion_por_precio === 1), suyas = barata.alertas_comerciales.filter(a => a.puntos > 0);
  check(barata !== osI[0] && suyas.length && porque.includes(`${barata.oferente_corto}, la oferta más baja, pierde puntos por sus condiciones.`) && suyas.every(a => porque.includes(a.texto.split(/ \(|\d{2}-\d{2}-\d{4}/)[0])) && !/\d{2}-\d{2}-\d{4}/.test(porque),
    `y por qué no la oferta más baja, con las fechas como en el resto de la app: ${suyas.map(a => a.tipo).join(', ')}`);
  const cuadro = [...E().querySelectorAll('a')].find(a => a.textContent.startsWith('Descargar el cuadro'));
  if (MOCK) check(!cuadro, 'modo ejemplo: sin cuadro');
  else check(new URL(cuadro.href).searchParams.get('criterio') === 'integral' && cuadro.parentElement.textContent.includes('con el criterio integral'), 'el cuadro se descarga con el criterio Integral');

  // Precio: vuelve a lo de siempre; Integral otra vez
  await criterio('precio');
  check(!parrafos().some(p => p.startsWith('Con el criterio integral')) && parrafos().length <= 2, 'con Precio vuelve a lo de siempre');
  await criterio('integral');
  check(parrafos()[1]?.startsWith('Con el criterio integral'), 'Integral otra vez: vuelve la explicación');

  // adjudicar con Integral
  const nAdj = adjudicaciones().length, nPedAdj = pedidos.filter(p => p.endsWith('/adjudicacion')).length;
  boton('Adjudicar').click();
  boton('Sí, adjudicar').click();   // adjudicar pide confirmación
  await hasta(() => E().querySelector('.resp'), 4000, 'adjudicación con Integral');
  check(E().querySelector('.resp').textContent.startsWith(`Adjudicado a ${osI[0].oferente}`) && $('sumar').hidden, 'adjudica con Integral; ya no se ofrece sumar');
  if (MOCK) {
    check(pedidos.filter(p => p.endsWith('/adjudicacion')).length === nPedAdj, 'modo ejemplo: adjudicar no llama a la API');
    return;
  }
  const adj = adjudicaciones();
  check(adj.length === nAdj + 1 && adj.at(-1).status === 200 && adj.at(-1).enviado?.criterio === 'integral', `adjudica con el criterio a la vista (${JSON.stringify(adj.at(-1)?.enviado)})`);
  const ctx = await apiDirecta(`/licitaciones/${LIC}/contexto-cad?preset=integral`);
  check(ctx.adjudicacion?.criterio === 'integral', `la API guardó el criterio (${ctx.adjudicacion?.criterio})`);
  const inf = [...E().querySelectorAll('a')].find(a => a.textContent.startsWith('Descargar el informe'));
  check(inf && new URL(inf.href).searchParams.get('criterio') === 'integral', 'el informe se descarga con el criterio Integral');
  const nIni = inicios.length;
  boton('Ahora, ¿qué le pide el lote? →').click();
  await hasta(() => inicios.length > nIni, 3000, 'Cady pide /inicio');
  check(new URLSearchParams(inicios.at(-1)).get('preset') === 'integral', `Cady parte con el preset integral (${inicios.at(-1)})`);
  await hasta(() => E().querySelector('.plano'), 10000, 'Cady con el plano');
  check(true, 'Cady llega al plano');
}
