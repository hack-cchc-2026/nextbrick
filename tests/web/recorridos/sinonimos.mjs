/* Enseñarle un sinónimo a Uni (catalogo.js): desde el panel de Uni, «Cuando un oferente escriba ___, es ___» con el
   selector propio de las partidas del catálogo; validación campo a campo, 422 del texto y red caída; lo que manda
   (texto limpio, código y X-Autor) y lo que la API aprendió; un texto que ya reconocía llevado a otra partida («Antes lo
   llevaba a…»); «Enseñarle otro», volver a donde estaba y «Lo que aprendí» con lo enseñado. En modo ejemplo no se
   ofrece. Los sinónimos que enseña se olvidan al final (try/finally): reiniciar las demos no los borra. */
const AUTOR = 'Prueba sinonimos web';   // ASCII: X-Autor va codificado si lleva tildes
const TEXTO = 'Tubo prueba web 110';

export default async function sinonimos(t) {
  const { check, hasta, $, E, h1, boton, muelleBtn, MOCK, apiDirecta, opcionesDe, opcion, valorDe, elegirClic, elegirTeclado, escribir } = t;
  /* POST /sinonimos: cuerpo y X-Autor (también los simulados) */
  const posts = [];
  t.regla((url, o) => {
    if (url.pathname === '/api/estudio/sinonimos' && o.method === 'POST')
      posts.push({ cuerpo: o.body ? JSON.parse(o.body) : null, autor: o.headers?.['X-Autor'] ?? null });
  });
  const POST = /^POST \/api\/estudio\/sinonimos$/;
  t.esperables(/El texto del sinónimo|No logro conectarme/);

  await t.arrancar({ autor: AUTOR });
  const { A } = t;
  const enviarForm = sel => E().querySelector(`${sel} [type=submit]`).click();
  const botonEn = (el, txt) => [...(el?.querySelectorAll('button') || [])].find(b => b.textContent.trim() === txt);
  const enfocado = () => t.w.document.activeElement;
  const vista0 = () => t.w.document.querySelector('#escena .dice .cod')?.textContent;
  const abrirPanelUni = async () => {
    muelleBtn('uni').click();
    await hasta(() => t.w.document.body.style.getPropertyValue('--c') && E().querySelector('[data-accion=como]'), 5000, 'escena de Uni');
    if ($('como').hidden) E().querySelector('[data-accion=como]').click();
    return $('como');
  };
  await hasta(() => muelleBtn('uni') && !muelleBtn('uni').disabled, 20000, 'la llegada');

  if (MOCK) {
    const panel = await abrirPanelUni();
    check(!botonEn(panel, 'Enseñarle uno') && !!panel.querySelector('#aprendi'), 'modo ejemplo: el panel de Uni no ofrece enseñar');
    let e1;
    try { await A.ensenarSinonimo('x', 'X'); } catch (e) { e1 = e; }
    check(e1?.message === 'En modo ejemplo no se le enseñan sinónimos a Uni: para eso hace falta la versión conectada.', `mock: ensenarSinonimo avisa («${e1?.message}»)`);
    check(!posts.length, 'mock: no manda nada');
    return;
  }

  const antes = await apiDirecta('/catalogo');
  const sinAntes = await apiDirecta('/sinonimos');
  const clave = s => `${s.texto_normalizado}→${s.codigo}`;
  try {
    await ensenar();
  } finally {
    for (const s of (await apiDirecta('/sinonimos')).aprendidos)
      if (!sinAntes.aprendidos.some(a => a.id === s.id)) await apiDirecta(`/sinonimos/${encodeURIComponent(s.id)}`, 'DELETE');
    const fin = await apiDirecta('/sinonimos');
    check(fin.aprendidos.length === sinAntes.aprendidos.length && !fin.aprendidos.some(s => s.autor === AUTOR)
      && JSON.stringify(fin.catalogo.map(clave).sort()) === JSON.stringify(sinAntes.catalogo.map(clave).sort()),
      'los sinónimos de la prueba se olvidaron: lo aprendido y el catálogo quedan como al empezar');
  }

  async function ensenar() {
    const desde = vista0();
    const panel = await abrirPanelUni();
    botonEn(panel, 'Enseñarle uno').click();
    await hasta(() => $('snForm'), 5000, 'formulario del sinónimo');
    check(h1() === 'Dime cómo lo escribe un oferente y a qué partida corresponde.' && enfocado() === $('snTexto'), `enseñar: «${h1()}», foco en el texto`);
    check(E().querySelector('label[for=snTexto]').textContent === 'Cuando un oferente escriba' && $('snPartida-e').textContent === 'es', 'enseñar: «Cuando un oferente escriba ___, es ___»');
    check(opcionesDe('snPartida').length === antes.total + 1 && antes.partidas.every(p => opcion('snPartida', p.codigo)), `selector propio con las ${antes.total} partidas`);
    t.sinNativos('enseñar');
    enviarForm('#snForm');
    check($('sn-texto-aviso')?.textContent === 'Escribe cómo lo escribe el oferente.' && enfocado() === $('snTexto'), 'sin texto: aviso y foco');
    escribir('snTexto', ` ${TEXTO} `);
    check(!$('sn-texto-aviso'), 'escribir quita el aviso');
    enviarForm('#snForm');
    check($('sn-partida-aviso')?.textContent === 'Elige a qué partida corresponde.' && enfocado() === $('snPartida'), 'sin partida: aviso y foco en el selector');
    const pvc = antes.partidas.find(p => p.codigo === 'NB-ALC-PVC-110') || antes.partidas[2];
    elegirTeclado('snPartida', pvc.codigo);
    check(!$('sn-partida-aviso') && valorDe('snPartida') === pvc.codigo, 'partida elegida con el teclado; se va el aviso');
    t.falla(POST, { status: 422, cuerpo: { detail: 'El texto del sinónimo no puede pasar de 200 caracteres.' } });
    enviarForm('#snForm');
    await hasta(() => $('sn-texto-aviso'), 3000, '422 del texto');
    check($('sn-texto-aviso').textContent === 'El texto del sinónimo no puede pasar de 200 caracteres.' && enfocado() === $('snTexto'), 'un 422 del texto va a su campo');
    t.falla(POST, { red: true });
    enviarForm('#snForm');
    await hasta(() => $('sn-envio-aviso'), 3000, 'sin red');
    check($('sn-envio-aviso').textContent === 'No logro conectarme: revisa tu conexión a internet y vuelve a intentarlo.' && enfocado() === E().querySelector('#snForm [type=submit]'), 'sin red: lo dice y el foco en el botón');
    enviarForm('#snForm');
    await hasta(() => h1().startsWith('Listo.'), 5000, 'enseñado');
    check(posts.length === 3 && JSON.stringify(posts.at(-1).cuerpo) === JSON.stringify({ texto: TEXTO, codigo: pvc.codigo }) && posts.at(-1).autor === AUTOR,
      `manda el texto limpio y el código, con X-Autor (${posts.length} envíos, el último real)`);
    const sin1 = await apiDirecta('/sinonimos');
    const ap = sin1.aprendidos.find(x => x.texto_original === TEXTO);
    check(ap?.codigo === pvc.codigo && ap.autor === AUTOR, 'la API lo aprendió');
    check(h1() === `Listo. Cuando un oferente escriba «${TEXTO}», lo leo como ${pvc.nombre.charAt(0).toLowerCase() + pvc.nombre.slice(1)}.` && enfocado() === E().querySelector('h1'), `«${h1()}»`);
    check(!E().textContent.includes('Antes lo llevaba'), 'texto nuevo: no dice «antes»');
    // uno que ya reconocía, llevado a otra partida
    boton('Enseñarle otro').click();
    check($('snTexto').value === '' && valorDe('snPartida') === '' && enfocado() === $('snTexto'), '«Enseñarle otro» parte en blanco');
    const conocido = sinAntes.catalogo.find(x => x.codigo !== pvc.codigo && antes.partidas.some(p => p.codigo === x.codigo));
    const previa = antes.partidas.find(p => p.codigo === conocido.codigo);
    escribir('snTexto', conocido.texto_normalizado);
    elegirClic('snPartida', pvc.codigo);
    enviarForm('#snForm');
    await hasta(() => h1().startsWith('Listo.') && E().textContent.includes('Antes lo llevaba'), 5000, 'reemplazado');
    check(E().textContent.includes(`Antes lo llevaba a «${previa.nombre}».`), `uno que ya conocía: dice a qué lo llevaba («${previa.nombre}»)`);
    boton('Volver a donde estaba').click();
    await hasta(() => vista0() === desde, 3000, 'volver del sinónimo');
    check(vista0() === desde, '«Volver a donde estaba» deja donde estaba');
    // «Lo que aprendí» se vuelve a pedir y lo trae
    await abrirPanelUni();
    await hasta(() => $('aprendi')?.textContent.includes(TEXTO), 5000, 'lo aprendido en el panel');
    check($('aprendi').textContent.includes(`«${TEXTO}» → ${pvc.codigo}`), 'el panel de Uni muestra lo enseñado');
  }
}
