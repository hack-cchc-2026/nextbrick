// Buscador de preguntas (ignora tildes y mayúsculas), «abrir todas», índice activo e impresión con todo abierto.
(() => {
  const normalizar = (s) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const entrada = document.getElementById('q');
  const conteo = document.getElementById('conteo');
  const sin = document.getElementById('sin');
  const boton = document.getElementById('abrir');
  const grupos = [...document.querySelectorAll('#faq .grupo')];
  const items = grupos.flatMap((g) => [...g.querySelectorAll('details')].map((d) => ({
    d, g, texto: normalizar(`${g.querySelector('h3').textContent} ${d.textContent}`), abiertoAntes: false,
  })));

  const filtrar = () => {
    const terminos = normalizar(entrada.value.trim()).split(/\s+/).filter(Boolean);
    let visibles = 0;
    items.forEach((it) => {
      const coincide = terminos.every((t) => it.texto.includes(t));
      it.d.hidden = !coincide;
      if (coincide) visibles += 1;
      if (terminos.length) it.d.open = coincide;
    });
    grupos.forEach((g) => { g.hidden = ![...g.querySelectorAll('details')].some((d) => !d.hidden); });
    sin.hidden = visibles > 0;
    conteo.textContent = terminos.length ? `${visibles} de ${items.length}` : `${items.length} preguntas`;
  };

  entrada.addEventListener('input', filtrar);
  entrada.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') { entrada.value = ''; items.forEach((it) => { it.d.open = false; }); filtrar(); }
  });
  boton.addEventListener('click', () => {
    const abrir = items.some((it) => !it.d.hidden && !it.d.open);
    items.forEach((it) => { if (!it.d.hidden) it.d.open = abrir; });
    boton.textContent = abrir ? 'Cerrar todas' : 'Abrir todas';
  });
  // «/» enfoca el buscador desde cualquier parte.
  document.addEventListener('keydown', (e) => {
    if (e.key === '/' && document.activeElement !== entrada) { e.preventDefault(); entrada.focus(); }
  });

  window.addEventListener('beforeprint', () => {
    items.forEach((it) => { it.abiertoAntes = it.d.open; it.d.open = true; });
  });
  window.addEventListener('afterprint', () => {
    items.forEach((it) => { it.d.open = it.abiertoAntes; });
  });

  // Índice: marca la sección visible.
  const enlaces = [...document.querySelectorAll('.indice a')];
  const porId = new Map(enlaces.map((a) => [a.getAttribute('href').slice(1), a]));
  if ('IntersectionObserver' in window) {
    const obs = new IntersectionObserver((entradas) => {
      entradas.filter((x) => x.isIntersecting).forEach((x) => {
        enlaces.forEach((a) => a.removeAttribute('aria-current'));
        const a = porId.get(x.target.id);
        if (a) a.setAttribute('aria-current', 'true');
      });
    }, { rootMargin: '0px 0px -70% 0px' });
    document.querySelectorAll('main section, .grupo').forEach((s) => obs.observe(s));
  }

  filtrar();
})();
