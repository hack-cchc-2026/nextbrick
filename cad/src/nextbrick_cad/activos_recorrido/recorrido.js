/* Recorrido guiado «VIT en el lote». Sin dependencias ni red: todo lo que dibuja viene de #nb-recorrido-datos,
   que generó el motor (nextbrick_cad.recorrido). Siguiente: → espacio AvPág · Anterior: ← RePág · R: desde el inicio. */
(() => {
  'use strict';
  const D = JSON.parse(document.getElementById('nb-recorrido-datos').textContent);
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const REDUCIDO = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const T = REDUCIDO ? 0 : 1;
  const REGLAS = ['edificable', 'franja', 'antejardin'];
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const suave = t => t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
  const sale = t => 1 - Math.pow(1 - t, 3);

  /* números como en Chile: coma decimal, punto de miles, sin ceros sobrantes */
  function num(x, dec) {
    if (x == null || isNaN(x)) return 'sin dato';
    let s = Number(x).toFixed(dec);
    if (s.indexOf('.') >= 0) s = s.replace(/0+$/, '').replace(/\.$/, '');
    if (s === '-0') s = '0';
    const [e, d] = s.split('.');
    const ent = e.replace(/\B(?=(\d{3})+(?!\d))/g, '.');
    return d ? ent + ',' + d : ent;
  }

  /* ---------------------------------------------------------------- tiempos que se pueden adelantar */
  let pend = [];
  let cortando = false;
  function despues(ms, fn) {
    if (!T || cortando) { fn(); return; }
    const o = {fn};
    o.id = setTimeout(() => { pend = pend.filter(x => x !== o); fn(); }, ms * T);
    pend.push(o);
  }
  function tween(ms, paso, fin) {
    if (!T || cortando) { paso(1); if (fin) fin(); return; }
    const o = {fn: () => { paso(1); if (fin) fin(); }};
    const t0 = performance.now();
    const cuadro = now => {
      const t = Math.min(1, (now - t0) / (ms * T));
      paso(t);
      if (t < 1) o.raf = requestAnimationFrame(cuadro);
      else { pend = pend.filter(x => x !== o); if (fin) fin(); }
    };
    o.raf = requestAnimationFrame(cuadro);
    pend.push(o);
  }
  function cortar() {  // lo que estaba animándose salta a su estado final
    cortando = true;
    while (pend.length) {
      const p = pend; pend = [];
      p.forEach(o => { if (o.id) clearTimeout(o.id); if (o.raf) cancelAnimationFrame(o.raf); o.fn(); });
    }
    cortando = false;
  }

  function contar(el, retraso, animar) {
    const b = +el.dataset.b, dec = +el.dataset.dec || 0, pre = el.dataset.pre || '', suf = el.dataset.suf || '';
    const fin = pre + num(b, dec) + suf;
    el.textContent = fin;
    if (!T || !animar) return;
    el.style.display = 'inline-block';
    el.style.minWidth = el.getBoundingClientRect().width + 'px';
    el.textContent = pre + num(0, dec) + suf;
    despues(retraso, () => tween(950, t => { el.textContent = t >= 1 ? fin : pre + num(b * sale(t), dec) + suf; }));
  }

  /* interpolación de rutas SVG con la misma forma (mismas órdenes, misma cantidad de números) */
  const NUM = /-?\d+(?:\.\d+)?(?:e-?\d+)?/g;
  function morph(d0, d1) {
    if (!d0 || !d1) return null;
    const a = d0.match(NUM) || [], b = d1.match(NUM) || [];
    if (a.length !== b.length || d0.replace(NUM, '#') !== d1.replace(NUM, '#')) return null;
    const partes = d1.split(NUM);
    const A = a.map(Number), B = b.map(Number);
    return t => partes.reduce((s, p, i) => s + p + (i < A.length ? (A[i] + (B[i] - A[i]) * t).toFixed(2) : ''), '');
  }

  /* ---------------------------------------------------------------- pasos y fases */
  const beats = [];
  D.pasos.forEach((p, i) => p.fases.forEach((f, j) => beats.push({i, j})));
  let cur = -1;
  const escenario = $('#escenario');
  const panel = $('#panel');
  let vistaActual = null;

  function vista(clave, crear) {
    if (vistaActual && vistaActual.clave === clave) return {v: vistaActual, nueva: false};
    const el = document.createElement('div');
    el.className = 'vista entra';
    crear(el);
    escenario.appendChild(el);
    void el.offsetWidth;
    el.classList.remove('entra');
    const vieja = vistaActual;
    if (vieja) {
      vieja.el.classList.add('sale');
      setTimeout(() => vieja.el.remove(), T ? 520 : 0);
    }
    vistaActual = {clave, el};
    return {v: vistaActual, nueva: true};
  }

  /* ---------------------------------------------------------------- planta */
  function matriz(E, pos) {
    const r = pos.rot * Math.PI / 180, k = E.k, c = Math.cos(r), s = Math.sin(r);
    return [k * c, -k * s, -k * s, -k * c, E.ox + k * pos.x, E.oy - k * pos.y];
  }
  function aplicar(m, x, y) { return [m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]]; }

  function crearPlano(el, E, cierre) {
    const s = [];
    s.push('<svg class="nb-svg plano" viewBox="0 0 1000 700" preserveAspectRatio="xMidYMid meet" role="img" aria-label="Planta del lote">');
    s.push('<rect width="1000" height="700" fill="#FFFFFF"/>');
    s.push(E.base);
    const ct = E.calle_txt;
    let ang = ct[2]; if (ang > 90) ang -= 180; if (ang <= -90) ang += 180;
    s.push(`<text class="rot-calle" transform="translate(${ct[0]} ${ct[1]}) rotate(${ang})">${esc(ct[3])}</text>`);
    s.push(`<path class="lote-borde" pathLength="1" d="${E.borde}"/>`);
    s.push('<g class="lados">' + E.lados.map(l => `<text transform="translate(${l[0]} ${l[1]}) rotate(${l[2]})">${esc(l[3])}</text>`).join('') + '</g>');
    s.push('<g data-capa="reglas"></g><g class="fantasmas"></g><g data-capa="casa"><g class="casa-g"></g><g class="adosados"></g></g><g data-capa="fallas"></g>');
    s.push('<g data-capa="cotas"></g><g class="rotulos-reglas"></g><g class="rot-casa-g" data-capa-rot="casa"></g>');
    // norte (gira con la ubicación ilustrativa), escala, insignias
    s.push(`<g class="norte" transform="translate(950 64)"><g transform="rotate(${E.norte})"><path d="M0,-30 L10,8 L0,2 L-10,8 Z"/>` +
      `<text y="-36">N</text></g></g>`);
    const px = E.escala.px;
    s.push(`<g class="escala" transform="translate(28 672)"><line x1="0" y1="0" x2="${px}" y2="0"/><line x1="0" y1="-6" x2="0" y2="6"/>` +
      `<line x1="${px}" y1="-6" x2="${px}" y2="6"/><text x="0" y="-10">0</text><text x="${px}" y="-10" text-anchor="end">${E.escala.m} m</text></g>`);
    if (E.ilustrativa) {
      s.push('<g class="pastilla" transform="translate(16 16)"><rect width="316" height="30" rx="15"/>' +
        '<text x="158" y="20" text-anchor="middle">ubicación ilustrativa: lote ficticio</text></g>');
    }
    if (E.atribucion) s.push(`<text class="atrib" x="988" y="690">${esc(E.atribucion)}</text>`);
    if (cierre && D.dxf && D.dxf.capas && D.dxf.capas.length) {  // las capas que trae el DXF de verdad
      const capas = D.dxf.capas;
      s.push('<g class="capas-dxf" transform="translate(740 130)"><rect class="fondo" x="-14" y="-32" width="246" height="' + (capas.length * 30 + 46) + '" rx="8"/>' +
        '<text x="0" y="-8" style="font-size:13px;fill:#C4502F">CAPAS DEL DXF</text>' +
        capas.map((c, i) => `<g class="c" style="--i:${i}" transform="translate(0 ${18 + i * 30})"><rect width="16" height="16" y="-12" rx="3" fill="${esc(c.color)}" stroke="rgba(30,34,39,.35)"/>` +
          `<text x="26" y="1">${esc(c.nombre)}${c.apagada ? '<tspan style="font-weight:500;fill:#6B7079"> (apagada)</tspan>' : ''}</text></g>`).join('') + '</g>');
    }
    s.push('</svg>');
    el.innerHTML = s.join('');
    const svg = el.querySelector('svg');
    $$('.capa,.lote-borde,.lados,.rot-calle,[data-capa]:not([data-capa="reglas"]),.rot-casa-g', svg).forEach(n => n.classList.add('oculto'));
    return svg;
  }

  const GRUPOS = {
    ctx: '.capa-ctx', calle: '.capa-calle,.rot-calle', lote: '.capa-lote,.lote-borde,.lados',
    casa: '[data-capa="casa"],.rot-casa-g', cotas: '[data-capa="cotas"]', fallas: '[data-capa="fallas"]',
  };

  function pintarReglas(svg, S, vis, nuevas) {
    let h = '', hr = '';
    for (const k of REGLAS) {
      if (!vis.has(k) || !S[k]) continue;
      const nueva = nuevas.has(k);
      h += `<path class="regla-path r-${k}${nueva ? ' entra' : ''}" data-r="${k}" pathLength="1" d="${S[k]}"/>`;
      const ro = S.rotulos[k];
      if (!ro) continue;
      const lineas = String(S.textos[k]).split(' · ');
      const dy0 = -(lineas.length - 1) * 9;
      hr += `<text class="rot-regla rot-${k}${nueva ? '' : ' ya'}" data-r="${k}" transform="translate(${ro[0]} ${ro[1]}) rotate(${ro[2]})">` +
        lineas.map((l, i) => `<tspan x="0" dy="${i ? 18 : dy0}">${esc(l)}</tspan>`).join('') + '</text>';
    }
    svg.querySelector('[data-capa="reglas"]').innerHTML = h;
    svg.querySelector('.rotulos-reglas').innerHTML = hr;
  }

  function pintarCasa(svg, E, S, pos, entra) {
    const m = matriz(E, pos);
    const g = svg.querySelector('.casa-g');
    g.setAttribute('transform', `matrix(${m.map(v => v.toFixed(4)).join(' ')})`);
    g.innerHTML = `<path class="huella-casa" d="${S.huella}"/>` + S.ciegos.map(d => `<path class="ciego" d="${d}"/>`).join('');
    g.classList.toggle('con-falla', S.fallas.length > 0);
    svg.querySelector('.adosados').innerHTML = S.adosamientos.map(d => `<path class="adosado" d="${d}"/>`).join('');
    const [cx, cy] = aplicar(m, S.centro_local[0], S.centro_local[1]);
    svg.querySelector('.rot-casa-g').innerHTML = `<text class="rot-casa" x="${cx.toFixed(1)}" y="${(cy - 9).toFixed(1)}">vivienda</text>` +
      `<text class="rot-casa" x="${cx.toFixed(1)}" y="${(cy + 10).toFixed(1)}" style="font-size:13px;font-weight:600">${esc(S.huella_txt)}</text>`;
    if (entra && T) {
      const w = svg.querySelector('[data-capa="casa"]');
      w.classList.remove('casa-entra'); void w.getBoundingClientRect(); w.classList.add('casa-entra');
    }
  }
  function moverCasa(svg, E, S, pos) {
    const m = matriz(E, pos);
    svg.querySelector('.casa-g').setAttribute('transform', `matrix(${m.map(v => v.toFixed(4)).join(' ')})`);
    const [cx, cy] = aplicar(m, S.centro_local[0], S.centro_local[1]);
    const t = svg.querySelectorAll('.rot-casa');
    if (t[0]) { t[0].setAttribute('x', cx.toFixed(1)); t[0].setAttribute('y', (cy - 9).toFixed(1)); }
    if (t[1]) { t[1].setAttribute('x', cx.toFixed(1)); t[1].setAttribute('y', (cy + 10).toFixed(1)); }
  }

  function cotaSvg(c) {
    const [ax, ay] = c.a, [bx, by] = c.b;
    const L = Math.hypot(bx - ax, by - ay) || 1, ux = (bx - ax) / L, uy = (by - ay) / L;
    const px = -uy * 6, py = ux * 6;
    const ok = c.exigido != null ? c.valor >= c.exigido - 1e-6 : c.ok !== false;
    const txt = ok ? `${num(c.valor, 2)} m` : `${num(c.valor, 2)} m · se exigen ${num(c.exigido, 2)} m`;
    const mx = (ax + bx) / 2, my = (ay + by) / 2;
    const horiz = Math.abs(ux) > Math.abs(uy);
    // a los vecinos: el número por fuera del lote, junto al deslinde (a); hacia la calle o el fondo: al lado de la cota
    const tx = horiz ? ax - ux * 10 : mx + 10, ty = horiz ? ay + 1 : my;
    const anc = horiz ? (ux > 0 ? 'end' : 'start') : 'start';
    return `<g class="cota${ok ? '' : ' mal'}" data-lado="${c.lado}"><line x1="${ax.toFixed(1)}" y1="${ay.toFixed(1)}" x2="${bx.toFixed(1)}" y2="${by.toFixed(1)}"/>` +
      `<line class="tope" x1="${(ax - px).toFixed(1)}" y1="${(ay - py).toFixed(1)}" x2="${(ax + px).toFixed(1)}" y2="${(ay + py).toFixed(1)}"/>` +
      `<line class="tope" x1="${(bx - px).toFixed(1)}" y1="${(by - py).toFixed(1)}" x2="${(bx + px).toFixed(1)}" y2="${(by + py).toFixed(1)}"/>` +
      `<text x="${tx.toFixed(1)}" y="${ty.toFixed(1)}" style="text-anchor:${anc}">${esc(txt)}</text></g>`;
  }
  function pintarCotas(svg, cotas) {
    svg.querySelector('[data-capa="cotas"]').innerHTML = cotas.map(cotaSvg).join('');
  }
  function mezclarCotas(A, B, t) {
    return B.map(b => {
      const a = A.find(x => x.lado === b.lado);
      if (!a) return b;
      const l = (p, q) => p + (q - p) * t;
      return {...b, a: [l(a.a[0], b.a[0]), l(a.a[1], b.a[1])], b: [l(a.b[0], b.b[0]), l(a.b[1], b.b[1])], valor: l(a.valor, b.valor),
        exigido: t < .5 ? a.exigido : b.exigido};
    });
  }
  function pintarFallas(svg, S, entra) {
    const g = svg.querySelector('[data-capa="fallas"]');
    g.innerHTML = S.fallas.map(f => `<path class="falla" d="${f.d}"><title>${esc(f.titulo)}</title></path>`).join('') +
      S.dudas.map(f => `<path class="duda" d="${f.d}"/>`).join('');
    if (entra && T && g.children.length) {
      g.animate([{opacity: 0}, {opacity: 1}, {opacity: .55}, {opacity: 1}], {duration: 1100, easing: 'ease-out'});
    }
  }

  function pintarFantasmas(svg, lista, t0, animar) {
    const g = svg.querySelector('.fantasmas');
    g.innerHTML = (lista || []).map((s, k) => `<g class="fantasma${s.rango === 1 ? ' mejor' : ''}" data-k="${k}">` +
      `<path d="${s.d}"><title>${esc(s.descripcion)}</title></path><text x="${s.centro[0]}" y="${s.centro[1]}">${s.rango}</text></g>`).join('');
    const nodos = $$('.fantasma', g);
    const paso = 380;
    if (!animar || !T) { nodos.forEach(n => { n.style.opacity = n.classList.contains('mejor') ? '.9' : '.3'; }); return 0; }
    // del peor al mejor: el último en aparecer es donde termina la casa
    nodos.slice().reverse().forEach((n, i) => despues(t0 + i * paso, () => n.classList.add('ve')));
    const fin = t0 + nodos.length * paso + 450;
    despues(fin + 1300, () => nodos.forEach(n => { n.classList.remove('ve'); n.style.opacity = n.classList.contains('mejor') ? '0' : '.3'; }));
    return fin;
  }

  function aplicarCapas(svg, vis, prev, animar) {
    for (const [k, sel] of Object.entries(GRUPOS)) {
      const ver = vis.has(k), antes = prev.has(k);
      const nodos = $$(sel, svg);
      if (ver && !antes && animar && !['ctx', 'calle', 'lote'].includes(k)) continue;  // las anima fasePlano
      if (ver && !antes && animar) {
        const retraso = k === 'ctx' ? 0 : k === 'calle' ? 350 : 650;
        despues(retraso, () => {
          nodos.forEach(x => x.classList.remove('oculto'));
          if (k === 'lote') {
            const b = svg.querySelector('.lote-borde');
            b.classList.remove('dibujar'); void b.getBoundingClientRect(); b.classList.add('dibujar');
          }
        });
      } else {
        nodos.forEach(x => x.classList.toggle('oculto', !ver));
      }
    }
  }

  function fasePlano(f, animar, cierre) {
    const E = D.escenas[f.escena];
    const {v, nueva} = vista('plano:' + f.escena + (cierre ? ':cierre' : ''), el => crearPlano(el, E, cierre));
    const svg = v.el.querySelector('svg');
    const vis = new Set(f.capas);
    const prev = nueva ? new Set() : (v.vis || new Set());
    const desde = animar ? (f.desde || v.estado) : null;
    const S = E.estados[f.estado];
    const A = desde && desde !== f.estado ? E.estados[desde] : null;
    v.vis = vis; v.estado = f.estado;
    if (!animar) svg.classList.add('sin-trans');
    if (!f.fantasmas) svg.querySelector('.fantasmas').innerHTML = '';
    else if (!A) pintarFantasmas(svg, E.sugerencias, 0, false);
    aplicarCapas(svg, vis, prev, animar);
    const nuevas = new Set(REGLAS.filter(k => vis.has(k) && (!prev.has(k) || nueva) && animar));
    const mostrar = k => { if (vis.has(k)) $$(GRUPOS[k], svg).forEach(x => x.classList.remove('oculto')); };
    let fin = 0;
    if (!A) {
      pintarReglas(svg, S, vis, nuevas);
      const entraCasa = animar && vis.has('casa') && !prev.has('casa');
      pintarCasa(svg, E, S, S.pos, false);
      pintarCotas(svg, S.cotas);
      pintarFallas(svg, S, false);
      if (entraCasa) {
        const base = nueva ? 1000 : 0;
        despues(base, () => { pintarCasa(svg, E, S, S.pos, true); mostrar('casa'); });
        despues(base + 800, () => mostrar('cotas'));
        despues(base + 1100, () => { mostrar('fallas'); pintarFallas(svg, S, true); });
        fin = base + 1100;
      } else if (animar) {
        ['cotas', 'fallas'].forEach(k => { if (!prev.has(k)) despues(nueva ? 900 : 150, () => mostrar(k)); });
      }
    } else {
      // de A a S: la misma casa se mueve (o cambia la regla) y todo lo que depende de la posición la sigue
      let inicio = nueva ? 1500 : 250;
      if (f.fantasmas && E.sugerencias) inicio = Math.max(inicio, pintarFantasmas(svg, E.sugerencias, nueva ? 1300 : 300, true) + 150);
      pintarReglas(svg, A, vis, nuevas);
      pintarCasa(svg, E, A, A.pos, false);
      pintarCotas(svg, A.cotas);
      pintarFallas(svg, A, false);
      if (nueva) despues(900, () => { pintarCasa(svg, E, A, A.pos, true); ['casa', 'cotas', 'fallas'].forEach(mostrar); });
      else ['casa', 'cotas', 'fallas'].forEach(k => { if (!prev.has(k)) mostrar(k); });
      fin = inicio + 1150;
      despues(inicio, () => {
        svg.querySelector('[data-capa="fallas"]').innerHTML = '';
        // reglas: si tienen la misma forma se deforman, si no se cambian
        const cambios = [];
        for (const k of REGLAS) {
          const p = svg.querySelector(`.regla-path[data-r="${k}"]`);
          if (!p) continue;
          const fn = morph(A[k], S[k]);
          if (fn) cambios.push(t => p.setAttribute('d', fn(t)));
          else if (A[k] !== S[k]) p.animate([{opacity: 1}, {opacity: 0}], {duration: 350, fill: 'forwards'});
        }
        $$('.rot-regla', svg).forEach(x => x.animate([{opacity: 1}, {opacity: 0}], {duration: 250, fill: 'forwards'}));
        const p0 = A.pos, p1 = S.pos;
        tween(1150, t => {
          const e = suave(t);
          cambios.forEach(c => c(e));
          moverCasa(svg, E, S, {x: p0.x + (p1.x - p0.x) * e, y: p0.y + (p1.y - p0.y) * e, rot: p0.rot + (p1.rot - p0.rot) * e});
          pintarCotas(svg, mezclarCotas(A.cotas, S.cotas, e));
        }, () => {
          pintarReglas(svg, S, vis, new Set());
          pintarCasa(svg, E, S, S.pos, false);
          pintarCotas(svg, S.cotas);
          pintarFallas(svg, S, true);
        });
      });
    }
    if (!animar) { void svg.getBoundingClientRect(); requestAnimationFrame(() => svg.classList.remove('sin-trans')); }
    return fin;
  }

  /* ---------------------------------------------------------------- 3D */
  function faseIso(f, animar) {
    const {v, nueva} = vista('iso:' + f.iso, el => {
      el.appendChild(document.getElementById('iso-' + f.iso).content.cloneNode(true));
      const svg = el.querySelector('svg');
      svg.classList.add('iso');
      $$('.nb-iso-rasante,.nb-iso-envolvente', svg).forEach((g, i) => g.style.setProperty('--i', Math.min(i, 14)));
    });
    const svg = v.el.querySelector('svg');
    if (nueva) encuadrarIso(v.el, svg, D.isos_meta[f.iso] || {});
    const ya = !nueva && v.modo && v.modo !== f.modo;
    svg.classList.remove('m-rasante', 'm-casa', 'm-completo', 'ya', 'ras-ya');
    void svg.getBoundingClientRect();
    svg.classList.add('m-' + f.modo);
    if (ya) svg.classList.add('ras-ya');
    if (!animar) svg.classList.add('ya');
    v.modo = f.modo;
  }

  function encuadrarIso(el, svg, meta) {
    // el dibujo ocupa el escenario: el encabezado y la leyenda del SVG pasan a capas encima
    let caja = null;
    ['#iso-suelo', '#iso-escena', '#iso-marcas', '#iso-rotulos'].forEach(sel => {
      const g = svg.querySelector(sel);
      if (!g) return;
      const b = g.getBBox();
      if (!b.width) return;
      caja = caja ? {x0: Math.min(caja.x0, b.x), y0: Math.min(caja.y0, b.y), x1: Math.max(caja.x1, b.x + b.width), y1: Math.max(caja.y1, b.y + b.height)}
        : {x0: b.x, y0: b.y, x1: b.x + b.width, y1: b.y + b.height};
    });
    const ley = svg.querySelector('#iso-leyenda');
    if (ley) {
      const b = ley.getBBox();
      const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
      s.setAttribute('viewBox', `${b.x - 4} ${b.y - 4} ${b.width + 8} ${b.height + 8}`);
      s.setAttribute('class', 'iso-ley nb-svg');
      s.appendChild(ley.cloneNode(true));
      const estilo = svg.querySelector('style');
      if (estilo) s.insertBefore(estilo.cloneNode(true), s.firstChild);
      el.appendChild(s);
      ley.style.display = 'none';
    }
    if (caja) {
      const pad = 26, w = caja.x1 - caja.x0 + 2 * pad, h = caja.y1 - caja.y0 + 2 * pad;
      svg.setAttribute('viewBox', `${caja.x0 - pad} ${caja.y0 - pad} ${w} ${h}`);
      svg.setAttribute('preserveAspectRatio', 'xMidYMid meet');
      svg.classList.add('iso-zoom');
    }
    const enc = svg.querySelector('#iso-encabezado');
    if (enc) enc.style.display = 'none';
    if (meta.ilustrativa) el.insertAdjacentHTML('beforeend', '<span class="pastilla-html">ubicación ilustrativa: lote ficticio</span>');
    if (meta.atribucion) el.insertAdjacentHTML('beforeend', `<span class="atrib-html">Entorno: ${esc(meta.atribucion)} · solo referencia</span>`);
    el.insertAdjacentHTML('beforeend', '<span class="vista3d-html">Vista 3D</span>');
  }

  /* ---------------------------------------------------------------- otros escenarios */
  function faseHtml(clave, html, animar, despuesDe) {
    const {v, nueva} = vista(clave, el => { el.innerHTML = html; });
    if (nueva) {
      $$('.rev-svg', v.el).forEach((n, i) => n.style.setProperty('--i', i));
      $$('.cuenta', v.el).forEach(el => {
        const card = el.closest('[style*="--i"]');
        const i = card ? +getComputedStyle(card).getPropertyValue('--i') || 0 : 0;
        contar(el, 700 + i * 250, animar);
      });
      if (!animar) $$('*', v.el).forEach(n => { if (n.getAnimations) n.getAnimations().forEach(a => a.finish()); });
    }
    if (despuesDe) despuesDe(v.el, nueva);
    return v.el;
  }

  /* ---------------------------------------------------------------- panel, cabeza, pie */
  function pintarPanel(html, animar, retraso) {
    panel.classList.remove('on', 'ya');
    panel.innerHTML = html;
    panel.style.setProperty('--retraso', (retraso || 0) + 'ms');
    let i = 0;
    $$('.rev,.sello', panel).forEach(el => el.style.setProperty('--i', i++));
    void panel.offsetWidth;
    panel.classList.add(animar && T ? 'on' : 'ya');
    $$('.cuenta', panel).forEach(el => {
      const r = el.closest('.rev');
      const k = r ? +r.style.getPropertyValue('--i') : 0;
      contar(el, k * 90 + 300 + (retraso || 0), animar);
    });
  }

  function accionesCierre() {
    const caja = $('#acciones', panel);
    if (!caja) return;
    const h = [];
    if (D.dxf && D.dxf.b64) h.push(`<button type="button" class="accion primario" id="bajar-dxf">⤓ Descargar el DXF <small>${esc(D.dxf.nombre)}</small></button>`);
    if (D.match) h.push(`<a class="accion" href="${esc(D.match)}">⇄ Buscar lote para una casa <small>la casa en cada lote, con el puente de AutoCAD</small></a>`);
    h.push(`<a class="accion" href="${esc(D.galeria)}">▦ Abrir la galería <small>todas las VIT en todos los lotes</small></a>`);
    h.push('<button type="button" class="accion" id="otra-vez">↺ Ver el recorrido otra vez <small>(tecla R)</small></button>');
    caja.innerHTML = h.join('');
    const b = $('#bajar-dxf', panel);
    if (b) b.addEventListener('click', () => {
      const bin = atob(D.dxf.b64), u = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i);
      const a = document.createElement('a');
      a.href = URL.createObjectURL(new Blob([u], {type: 'application/dxf'}));
      a.download = D.dxf.nombre;
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 4000);
    });
    $('#otra-vez', panel).addEventListener('click', () => ir(0, true));
  }

  function chips(lista) {
    $('#chips').innerHTML = (lista || []).map(c => `<span class="chip ${esc(c.tipo)}"${c.titulo ? ` title="${esc(c.titulo)}"` : ''}>${esc(c.txt)}</span>`).join('');
  }

  function ir(n, animar) {
    n = Math.max(0, Math.min(beats.length - 1, n));
    cortar();
    const b = beats[n], p = D.pasos[b.i], f = p.fases[b.j];
    const cambioPaso = cur < 0 || beats[cur].i !== b.i;
    cur = n;
    try {
      if (cambioPaso) {
        $('#titulo').textContent = p.titulo;
        $('#subtitulo').textContent = p.subtitulo || '';
        $('#n-paso').textContent = b.i + 1;
        chips(p.chips);
        $$('.puntos button').forEach((x, i) => {
          x.classList.toggle('activo', i === b.i); x.classList.toggle('hecho', i < b.i);
          if (i === b.i) x.setAttribute('aria-current', 'step'); else x.removeAttribute('aria-current');
        });
      }
      $('#barra').style.width = ((n + 1) / beats.length * 100).toFixed(2) + '%';
      $('#anterior').disabled = n === 0;
      $('#siguiente').textContent = n === beats.length - 1 ? 'Desde el inicio ↺' : 'Siguiente →';
      const tipo = f.escenario || p.escenario;
      let retraso = 0;
      if (tipo === 'plano') {
        const fin = fasePlano(f, animar, false);
        if (animar && fin) retraso = Math.max(0, fin - 700);
      } else if (tipo === 'iso') faseIso(f, animar);
      else if (tipo === 'casa') faseHtml('casa', D.casa, animar);
      else if (tipo === 'complementos') faseHtml('comp', D.complementos, animar);
      else if (tipo === 'cartera') faseHtml('cartera', D.cartera, animar, el => {
        $('.cartera', el).classList.toggle('donde', !!f.donde);
        $('.cartera', el).classList.toggle('atenuar', !!f.atenuar);
      });
      else if (tipo === 'cierre') fasePlano({escena: 'eq', estado: 'auto', capas: ['ctx', 'calle', 'lote', 'antejardin', 'franja', 'casa', 'cotas']}, animar, true);
      pintarPanel(f.panel, animar, retraso);
      acActual = f.ac || null;
      $('#ac-msg').textContent = '';
      botonAc();
      if (tipo === 'cierre') accionesCierre();
      document.documentElement.dataset.paso = b.i + 1;
      document.documentElement.dataset.fase = b.j + 1;
      try {
        const u = new URL(location.href);
        u.searchParams.set('paso', b.i + 1);
        if (b.j) u.searchParams.set('fase', b.j + 1); else u.searchParams.delete('fase');
        history.replaceState(null, '', u);
      } catch (e) { /* file:// en algunos navegadores */ }
    } catch (e) {
      console.error('recorrido: no pude mostrar el paso', b.i + 1, e);
    }
  }
  const siguiente = () => ir(cur === beats.length - 1 ? 0 : cur + 1, true);
  const anterior = () => ir(cur - 1, false);
  const alPaso = i => ir(beats.findIndex(b => b.i === i), true);

  $('#siguiente').addEventListener('click', e => { siguiente(); e.currentTarget.blur(); });
  $('#anterior').addEventListener('click', e => { anterior(); e.currentTarget.blur(); });
  $$('.puntos button').forEach(x => x.addEventListener('click', () => { alPaso(+x.dataset.ir); x.blur(); }));
  document.addEventListener('keydown', e => {
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    const enBoton = e.target && e.target.closest && e.target.closest('button,a');
    if (enBoton && (e.key === 'Enter' || e.key === ' ')) return;
    if (['ArrowRight', ' ', 'PageDown', 'Enter'].includes(e.key)) { e.preventDefault(); siguiente(); }
    else if (['ArrowLeft', 'PageUp', 'Backspace'].includes(e.key)) { e.preventDefault(); anterior(); }
    else if (e.key === 'r' || e.key === 'R' || e.key === 'Home') { e.preventDefault(); ir(0, true); }
    else if (e.key === 'End') { e.preventDefault(); ir(beats.length - 1, true); }
  });

  /* ---------------------------------------------------------------- puente a AutoCAD (opcional)
     Contrato (lo sirve el puente local de cad/autocad; si no está, la página funciona igual y no muestra botones):
       GET  /autocad/estado          → {ok, puente, autocad_cargado, ultimo: {vit, lote, regimen, veredicto, veredicto_txt, hora}|null, modo,
                                        estado_autocad: cerrado|abierto_sin_nextbrick|cargado|escuchando, que_hacer, escuchando}
       POST /autocad/dibujar         {vit, lote, regimen} → {ok, pendiente_id, modo, instruccion}
       POST /autocad/abrir           igual, pero si AutoCAD no escucha lo abre con la lámina → {…, estado_autocad, accion}
       GET  /autocad/pendiente/{id}  → {estado: "pendiente"|"dibujado"|"error", paso, paso_txt, ...}
                                        (paso_txt: «Abriendo AutoCAD… → Cargando NextBrick… → Dibujando… → Ya está dibujado»)
     Todo pasa por Puente: si el contrato cambia, se ajusta solo aquí. ?puente=http://127.0.0.1:PUERTO cambia la dirección. */
  const Puente = (() => {
    let base = 'http://127.0.0.1:8765';
    try {
      const q = new URLSearchParams(location.search).get('puente');
      if (q && /^http:\/\/(127\.0\.0\.1|localhost)(:\d{2,5})?$/.test(q)) base = q;
    } catch (e) { /* sin parámetros */ }
    async function pedir(ruta, op) {
      const ctl = new AbortController();
      const t = setTimeout(() => ctl.abort(), 3000);
      try {
        const r = await fetch(base + ruta, Object.assign({cache: 'no-store', signal: ctl.signal}, op || {}));
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return await r.json();
      } finally { clearTimeout(t); }
    }
    return {
      base,
      estado: () => pedir('/autocad/estado'),
      dibujar: p => pedir('/autocad/dibujar', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(p)}),
      abrir: p => pedir('/autocad/abrir', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(p)}),
      pendiente: id => pedir('/autocad/pendiente/' + encodeURIComponent(id)),
      estadoDe: e => e && (e.estado || (e.dibujado ? 'dibujado' : (e.error ? 'error' : 'pendiente'))),
    };
  })();
  let puenteOn = false, puenteEscucha = false, acActual = null, relojPuente = null, esperaPuente = 0;
  function botonAc() { $('#ac-abrir').hidden = !(puenteOn && acActual); }
  async function revisarPuente() {
    let e = null;
    try { e = await Puente.estado(); } catch (err) { e = null; }
    puenteOn = !!(e && e.ok);
    puenteEscucha = !!(e && e.escuchando);
    document.body.classList.toggle('puente-on', puenteOn);
    const pill = $('#puente');
    pill.hidden = false;
    if (!puenteOn) {
      pill.className = 'puente apagado';
      pill.textContent = 'AutoCAD: puente apagado';
      pill.title = 'Opcional: con el puente local encendido aparece «Abrir en AutoCAD».';
    } else {
      const u = e.ultimo;
      pill.className = 'puente ' + (e.autocad_cargado ? 'listo' : 'espera');
      pill.textContent = (e.escuchando ? 'AutoCAD escucha' : e.autocad_cargado ? 'AutoCAD conectado' :
        e.estado_autocad === 'cerrado' ? 'Puente encendido · AutoCAD cerrado' : 'Puente encendido · cargue NextBrick en AutoCAD') +
        (u ? ` · último: ${u.lote || ''} · ${u.veredicto_txt || u.veredicto || ''}${u.hora ? ' · ' + u.hora : ''}` : '');
      pill.title = (e.que_hacer ? e.que_hacer + ' · ' : '') + 'Puente local ' + Puente.base + (e.modo ? ' · modo ' + e.modo : '');
    }
    botonAc();
    clearTimeout(relojPuente);
    // apagado: se vuelve a mirar cada vez más espaciado (el navegador anota cada intento fallido en la consola)
    esperaPuente = puenteOn ? 8000 : Math.min(esperaPuente ? esperaPuente * 2 : 30000, 120000);
    relojPuente = setTimeout(revisarPuente, esperaPuente);
  }
  async function abrirEnAutocad(p) {
    const caja = $('#ac-msg');
    const msg = t => { caja.textContent = t; };
    msg('Enviando a AutoCAD…');
    let r;
    // AutoCAD escuchando: el pedido de siempre; si no, «abrir» (abre AutoCAD con la lámina si hace falta)
    try { r = await (puenteEscucha ? Puente.dibujar(p) : Puente.abrir(p)); } catch (err) { msg('No se pudo hablar con el puente de AutoCAD.'); revisarPuente(); return; }
    if (!r || r.ok === false) { msg((r && (r.error || r.mensaje)) ? String(r.error || r.mensaje) : 'El puente no aceptó el pedido.'); return; }
    msg(r.instruccion || 'Pedido enviado a AutoCAD…');
    if (!r.pendiente_id) { revisarPuente(); return; }
    const t0 = Date.now();
    const vuelta = async () => {
      let e;
      try { e = await Puente.pendiente(r.pendiente_id); } catch (err) { msg('Se perdió el contacto con el puente.'); return; }
      const est = Puente.estadoDe(e);
      const vt = (e.resultado && e.resultado.veredicto_txt) || e.veredicto_txt;
      // dibujado, pero el puente todavía deja AutoCAD escuchando (modo un clic): un poco más
      if (est === 'dibujado' && e.paso !== 'escuchando') {
        msg((e.paso_txt && e.paso_txt !== 'Ya está dibujado' ? e.paso_txt : 'Dibujado en AutoCAD') + ' ✓' + (vt ? ' · ' + vt : ''));
        revisarPuente(); return;
      }
      if (est === 'error') { msg('AutoCAD respondió con un error' + ((e.error || e.mensaje) ? ': ' + (e.error || e.mensaje) : '.')); return; }
      if (e.paso_txt) msg(e.paso_txt);  // «Cargando NextBrick en AutoCAD…», o qué hacer a mano si un paso falló
      if (Date.now() - t0 > 180000) { msg(e.paso_txt || ('Sigue pendiente en AutoCAD' + (r.instruccion ? ': ' + r.instruccion : '.'))); return; }
      setTimeout(vuelta, 800);
    };
    setTimeout(vuelta, 600);
  }
  $('#ac-abrir').addEventListener('click', e => { if (acActual) abrirEnAutocad(acActual); e.currentTarget.blur(); });
  escenario.addEventListener('click', e => {
    const b = e.target.closest && e.target.closest('.ac-mini');
    if (!b) return;
    try { abrirEnAutocad(JSON.parse(b.dataset.ac)); } catch (err) { /* tarjeta sin datos */ }
    b.blur();
  });
  revisarPuente();

  window.nbRecorrido = {ir, total: beats.length, pasos: D.pasos.length, actual: () => cur, beats, puente: Puente};
  let inicio = 0;
  try {
    const q = new URLSearchParams(location.search);
    const p = parseInt(q.get('paso'), 10), fa = parseInt(q.get('fase') || '1', 10);
    if (p >= 1) {
      const k = beats.findIndex(b => b.i === p - 1 && b.j === Math.max(0, fa - 1));
      inicio = k >= 0 ? k : Math.max(0, beats.findIndex(b => b.i === p - 1));
    }
  } catch (e) { /* sin parámetros */ }
  ir(inicio, true);
})();
