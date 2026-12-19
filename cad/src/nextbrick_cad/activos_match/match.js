/* Match casa ↔ lote. Lee los datos embebidos (#nb-match-datos); con la API (modo «api») mueve la casa y vuelve a
   verificar con el motor; habla con el puente local de AutoCAD si está encendido. Sin dependencias. */
(() => {
  'use strict';
  const D = JSON.parse(document.getElementById('nb-match-datos').textContent);
  const $ = (s, r = document) => r.querySelector(s);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const num = (x, d = 1) => x == null || x === '' || isNaN(x) ? 'sin dato'
    : Number(x).toLocaleString('es-CL', {minimumFractionDigits: 0, maximumFractionDigits: d});
  const norm = s => String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const VIVO = D.modo === 'api';
  const API = D.base_api || '';
  const Q = new URLSearchParams(location.search);
  const LIC = Q.get('licitacion') || null, PRESET = Q.get('preset') || null;
  const REG = ['general', 'art_6_2_9'], REG_TXT = {general: 'Norma general', art_6_2_9: 'Art. 6.2.9'};
  const CLAVE = {general: 'g', art_6_2_9: 'a'};
  const EST_ORDEN = {no_cumple: 0, requiere_complemento: 1, sin_dato: 2, por_confirmar: 3, cumple: 4};

  // ------------------------------------------------------------------ estado
  const S = {
    vit: D.vits[Q.get('vit')] ? Q.get('vit') : D.destacada,
    lote: D.lotes[Q.get('lote')] ? Q.get('lote') : null,
    reg: REG.includes(Q.get('regimen')) ? Q.get('regimen') : 'general',
    res: null,      // {g, a, c} normalizado
    pos: null,      // posición manual {x, y, rotacion_grados}, o null = la que elige el motor
    vista: 'planta', zoom: null, paso: 1, ocupado: false, desdeApi: false,
  };
  // ?demo=1: solo los cruces con todos sus datos (D.demo, el mismo criterio de GET /vista-demo). {vit: Set(lotes)} o null = todo.
  let DEMO = null;
  const enDemo = (vit, lote) => !DEMO || !!(DEMO[vit] && DEMO[vit].has(lote));

  // ------------------------------------------------------------------ resultados: embebidos y de la API
  function fuente(i) { return i == null ? null : D.F[i]; }
  function texto(i) { return i == null ? null : D.T[i]; }
  function chq(c) {
    return {id: c[0], grupo: c[1], titulo: c[2], frase: c[3], estado: c[4], valor: c[5], limite: c[6], unidad: c[7],
            fuente: fuente(c[8]), falla: c[9]};
  }
  function expandir(r) {
    return {
      v: r.v, t: r.t, ch: r.ch.map(chq), cd: r.cd.map(chq), na: r.na.map(x => ({titulo: x[0], motivo: texto(x[1])})),
      ob: r.ob.map(texto), nr: r.nr.map(texto), e: r.e,
      fi: r.fi.map(f => ({id: f.id, t: f.t, m: f.m.map(texto), a: f.a.map(a => ({t: a[0], uf: a[1], verde: a[2], falta: a[3]})), min: f.min})),
      cu: r.cu, pf: r.pf, ep: r.ep, fp: r.fp,
    };
  }
  function embebido(vit, lote) {
    const r = D.res[vit + '|' + lote];
    return r ? {g: expandir(r.g), a: expandir(r.a), c: r.c} : null;
  }
  function desdeApi1(r) {
    const e = r.emplazamiento || {};
    const ch = c => ({id: c.id, grupo: c.grupo === 'aprobacion_vit' ? 1 : 0, titulo: c.titulo, frase: c.frase, estado: c.estado,
                      valor: c.valor, limite: c.limite, unidad: c.unidad, fuente: c.fuente, falla: c.geometria_falla});
    return {
      v: r.veredicto, t: r.titular, ch: (r.chequeos || []).map(ch), cd: (r.condiciones_regimen || []).map(ch),
      na: (r.no_aplican || []).map(x => ({titulo: x.titulo, motivo: x.motivo})), ob: r.observaciones || [],
      nr: r.no_revisado || [],
      e: {o: e.origen, r: e.rotacion_grados, h: e.huella, ae: e.area_edificable, rt: e.retiros_m, m: e.modo, fu: e.fuera_del_lote_m2},
      fi: (r.fichas || []).map(f => ({id: f.id, t: f.titulo, m: f.motivo || [], min: f.costo_minimo_uf,
        a: (f.alternativas || []).map(a => ({t: a.titulo, uf: a.costo_uf, verde: a.mas_verde, falta: a.aplica === 'falta_dato'}))})),
      cu: r.costo_complementos_uf, pf: r.precios_ficticios, ep: r.etiqueta_precios, fp: (r.fuente_precios || {}).origen,
      lic: r.licitacion || null,
    };
  }
  function desdeApi(r) { return {g: desdeApi1(r.general), a: desdeApi1(r.art_6_2_9), c: r.comparacion}; }

  async function api(ruta, cuerpo) {
    const op = cuerpo ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(cuerpo)} : {};
    const r = await fetch(API + ruta, Object.assign({cache: 'no-store'}, op));
    let j = null;
    try { j = await r.json(); } catch (e) { j = null; }
    if (!r.ok) throw new Error((j && (j.detail || j.error)) ? String(j.detail || j.error) : 'HTTP ' + r.status);
    return j;
  }
  const conLic = o => Object.assign(o, LIC ? {licitacion: LIC} : {}, LIC && PRESET ? {preset: PRESET} : {});

  // ------------------------------------------------------------------ geometría: marco del frente
  function marco(L) {
    const p = L.poligono, n = p.length, a = p[L.frente % n], b = p[(L.frente + 1) % n];
    const dx = b[0] - a[0], dy = b[1] - a[1], l = Math.hypot(dx, dy) || 1;
    const u = [dx / l, dy / l], nn = [-u[1], u[0]];
    return {
      a, u, n: nn,
      f: q => [(q[0] - a[0]) * u[0] + (q[1] - a[1]) * u[1], (q[0] - a[0]) * nn[0] + (q[1] - a[1]) * nn[1]],
      dir: {derecha: u, izquierda: [-u[0], -u[1]], fondo: nn, calle: [-nn[0], -nn[1]]},
    };
  }
  const rad = g => g * Math.PI / 180;
  function rot(p, g) { const c = Math.cos(rad(g)), s = Math.sin(rad(g)); return [p[0] * c - p[1] * s, p[0] * s + p[1] * c]; }
  function huellaLocal(e) {  // la huella en el marco de la VIT: R(-θ)(h - o)
    if (!e || !e.h || !e.o) return null;
    return e.h.map(q => rot([q[0] - e.o[0], q[1] - e.o[1]], -(e.r || 0)));
  }
  function huellaMundo(loc, o, r) { return loc.map(q => { const w = rot(q, r); return [w[0] + o[0], w[1] + o[1]]; }); }
  function centroide(pts) {
    let x = 0, y = 0;
    pts.forEach(p => { x += p[0]; y += p[1]; });
    return [x / pts.length, y / pts.length];
  }
  function anillos(g) {  // GeoJSON → lista de anillos (polígonos) o de líneas
    if (!g) return [];
    if (g.type === 'Polygon') return g.coordinates;
    if (g.type === 'MultiPolygon') return g.coordinates.flat();
    if (g.type === 'LineString') return [g.coordinates];
    if (g.type === 'MultiLineString') return g.coordinates;
    if (g.type === 'GeometryCollection') return (g.geometries || []).flatMap(anillos);
    return [];
  }
  function poligonos(g) {
    if (!g) return [];
    if (g.type === 'Polygon') return [g.coordinates];
    if (g.type === 'MultiPolygon') return g.coordinates;
    if (g.type === 'GeometryCollection') return (g.geometries || []).flatMap(poligonos);
    return [];
  }

  // ------------------------------------------------------------------ textos
  const SEM = v => D.semaforo[v] || 'gris';
  const VTXT = v => D.veredicto_txt[v] || v;
  function badge(L) {
    const o = L.origen || {};
    const cls = o.tipo === 'real_minvu' ? 'b-minvu' : o.tipo === 'ficticio' ? 'b-ficticio' : 'b-osm';
    const txt = o.tipo === 'real_minvu' ? 'proyecto Minvu (geoide)' : o.tipo === 'ficticio' ? 'lote ficticio' : 'sitio mapeado en OSM';
    return `<span class="badge ${cls}" title="${esc(o.fuente || L.nota || '')}">${esc(txt)}</span>`;
  }
  // El título grande baja de tamaño hasta caber en una línea (pedido de Gaba).
  function ajustarTitulo() {
    const h = $('#t-pag'); if (!h) return;
    h.style.fontSize = ''; h.style.whiteSpace = 'nowrap';
    let t = parseFloat(getComputedStyle(h).fontSize);
    while (h.scrollWidth > h.clientWidth + 1 && t > 18) { t -= 1; h.style.fontSize = t + 'px'; }
    if (h.scrollWidth > h.clientWidth + 1) h.style.whiteSpace = '';  // si ni así cabe, que corte
  }
  addEventListener('resize', () => ajustarTitulo());
  function sinComuna(L) { const n = nombreCorto(L), p = L.comuna + ' · '; return n.startsWith(p) ? n.slice(p.length) : n; }
  function nombreCorto(L) { return String(L.nombre || L.id).replace(/ \(proyecto Minvu\)$/, ''); }
  function valorTxt(x, u) {
    if (x == null) return 'sin dato';
    if (typeof x === 'string') return x;
    const unidad = u === 'm2' ? ' m²' : u === 'm' ? ' m' : u === 'hab/ha' ? ' hab/ha' : u === 'coeficiente' ? '' : u ? ' ' + u : '';
    return num(x, u === 'coeficiente' ? 3 : 2) + unidad;
  }

  // ------------------------------------------------------------------ la casa (columna izquierda)
  function miniHuella(v) {
    const h = v.huella || [];
    if (!h.length) return '';
    const xs = h.map(p => p[0]), ys = h.map(p => p[1]);
    const w = Math.max(...xs) - Math.min(...xs), hh = Math.max(...ys) - Math.min(...ys), m = Math.max(w, hh) || 1;
    const pts = h.map(p => `${((p[0] - Math.min(...xs)) / m * 26 + 3).toFixed(1)},${(29 - (p[1] - Math.min(...ys)) / m * 26).toFixed(1)}`).join(' ');
    return `<svg class="mini-h" viewBox="0 0 32 32" aria-hidden="true"><polygon points="${pts}" fill="#FFFFFF" stroke="#101014" stroke-width="1.4"/></svg>`;
  }
  function pintarVits() {
    $('#vit-lista').innerHTML = D.orden_vits.filter(id => !DEMO || DEMO[id]).map(id => {
      const v = D.vits[id];
      return `<button type="button" class="vit-btn" role="radio" aria-checked="${id === S.vit}" data-vit="${esc(id)}">${miniHuella(v)}` +
        `<span><b>${esc(v.nombre)}</b>` +
        `<small>${esc(v.fabricante || '')} · ${esc(v.pisos || '?')} piso${v.pisos === 1 ? '' : 's'} · ${esc(v.unidades || '?')} viv.</small></span></button>`;
    }).join('');
    const v = D.vits[S.vit], a = v.aprobacion || {}, f = (v.fuentes || [])[0];
    const xs = (v.huella || []).map(p => p[0]), ys = (v.huella || []).map(p => p[1]);
    const dims = xs.length ? `${num(Math.max(...xs) - Math.min(...xs), 2)} × ${num(Math.max(...ys) - Math.min(...ys), 2)} m` : 'sin dato';
    $('#vit-ficha').innerHTML =
      `<h3>${esc(v.nombre)}</h3><p class="fab">${esc(v.fabricante || '')}${v.ficticio ? ' · <span class="badge b-ficticio">VIT ficticia</span>' : ' · vivienda tipo aprobada por el Minvu'}</p>` +
      `<div class="cifras"><div class="cifra"><b>${esc(v.pisos || '?')}</b><span>pisos</span></div>` +
      `<div class="cifra"><b>${v.altura ? num(v.altura, 2) + ' m' : 'sin dato'}</b><span>altura total${v.altura ? '' : ' (no publicada)'}</span></div>` +
      `<div class="cifra"><b>${esc(v.unidades || '?')}</b><span>viviendas</span></div>` +
      `<div class="cifra"><b>${v.sup ? num(v.sup, 1) + ' m²' : 'sin dato'}</b><span>superficie edificada</span></div></div>` +
      `<dl><dt>Huella</dt><dd>${esc(dims)}</dd>` +
      (v.sistema ? `<dt>Sistema</dt><dd>${esc(v.sistema)}</dd>` : '') +
      (v.programa ? `<dt>Programa</dt><dd>${esc(v.programa)}</dd>` : '') +
      `<dt>Aprobada para</dt><dd>zonas térmicas ${esc((a.zonas_termicas || []).join(', ') || 'sin dato')}; zona sísmica ${esc(a.zona_sismica || 'sin dato')}; suelo ${esc(a.suelo || 'sin dato')}; hasta ${esc(a.pisos_max || '?')} pisos</dd>` +
      (v.codigo ? `<dt>Código</dt><dd>${esc(v.codigo)}</dd>` : '') + `</dl>` +
      (f ? `<p class="fuente-vit">Fuente: ${f.url ? `<a href="${esc(f.url)}" target="_blank" rel="noopener">${esc(f.texto)}</a>` : esc(f.texto)}</p>` : '');
  }

  // ------------------------------------------------------------------ los lotes (columna del medio)
  // Selector de comuna propio (nada con aspecto del navegador): un botón que abre una lista role=listbox. Teclado:
  // ↓/↑/Enter/Espacio abren; en la lista ↑/↓/Inicio/Fin mueven, una letra salta, Enter/Espacio eligen, Esc/Tab cierran.
  const Sel = (() => {
    const btn = $('#f-comuna'), lista = $('#f-comuna-lista');
    let ops = [], valor = '', activa = 0;
    const id = i => 'f-comuna-op-' + i;
    function pintar() {
      lista.innerHTML = ops.map(([v, t], i) => `<li role="option" id="${id(i)}" data-valor="${esc(v)}" aria-selected="${v === valor}"${i === activa ? ' class="activa"' : ''}>${esc(t)}</li>`).join('');
      lista.setAttribute('aria-activedescendant', id(activa));
      const el = document.getElementById(id(activa));
      if (el && !lista.hidden) el.scrollIntoView({block: 'nearest'});
    }
    function abrir() {
      activa = Math.max(0, ops.findIndex(o => o[0] === valor));
      lista.hidden = false; btn.setAttribute('aria-expanded', 'true');
      pintar(); lista.focus();
    }
    function cerrar(foco) {
      if (lista.hidden) return;
      lista.hidden = true; btn.setAttribute('aria-expanded', 'false');
      if (foco) btn.focus();
    }
    function elegir(i) {
      const o = ops[i];
      if (!o) return;
      valor = o[0];
      btn.dataset.valor = valor;
      btn.querySelector('span').textContent = o[1];
      btn.setAttribute('aria-label', 'Comuna: ' + (valor || 'todas las comunas'));
      cerrar(true);
      pintarLotes();
    }
    btn.addEventListener('click', () => (lista.hidden ? abrir() : cerrar(true)));
    btn.addEventListener('keydown', ev => {
      if (['ArrowDown', 'ArrowUp'].includes(ev.key)) { ev.preventDefault(); abrir(); }
    });
    lista.addEventListener('keydown', ev => {
      const n = ops.length;
      if (ev.key === 'ArrowDown') activa = Math.min(n - 1, activa + 1);
      else if (ev.key === 'ArrowUp') activa = Math.max(0, activa - 1);
      else if (ev.key === 'Home') activa = 0;
      else if (ev.key === 'End') activa = n - 1;
      else if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); elegir(activa); return; }
      else if (ev.key === 'Escape') { ev.preventDefault(); cerrar(true); return; }
      else if (ev.key === 'Tab') { cerrar(false); return; }
      else if (ev.key.length === 1 && /\S/.test(ev.key)) {
        const k = norm(ev.key), j = ops.findIndex((o, i) => i > activa && norm(o[1]).startsWith(k));
        const i0 = j >= 0 ? j : ops.findIndex(o => norm(o[1]).startsWith(k));
        if (i0 >= 0) activa = i0;
      } else return;
      ev.preventDefault();
      pintar();
    });
    lista.addEventListener('click', ev => {
      const li = ev.target.closest('[role=option]');
      if (li) elegir(ops.findIndex(o => o[0] === li.dataset.valor));
    });
    lista.addEventListener('mousemove', ev => {
      const li = ev.target.closest('[role=option]');
      const i = li ? ops.findIndex(o => o[0] === li.dataset.valor) : -1;
      if (i >= 0 && i !== activa) { activa = i; pintar(); }
    });
    document.addEventListener('pointerdown', ev => { if (!ev.target.closest('#sel-comuna')) cerrar(false); });
    return {opciones(o) { ops = o; pintar(); }, valor: () => valor};
  })();
  function pintarFiltros() {
    const comunas = [...new Set(D.orden_lotes.map(id => D.lotes[id].comuna).filter(Boolean))].sort();
    Sel.opciones([['', 'Todas las comunas'], ...comunas.map(c => [c, c])]);
  }
  function pintarLotes() {
    const q = norm(($('#buscar') || {}).value || ''), com = Sel.valor(), reales = ($('#f-reales') || {getAttribute: () => null}).getAttribute('aria-pressed') === 'true';
    const grupos = {real_minvu: 'Polígonos de proyectos Minvu (geoide) · sitios de conjuntos', real_osm: 'Sitios mapeados en OpenStreetMap', real: 'Lotes reales', ficticio: 'Lotes ficticios (casos de enseñanza)'};
    let ultimo = null, ultimaCom = null, n = 0;
    const h = [];
    for (const id of D.orden_lotes) {
      const L = D.lotes[id], t = (L.origen || {}).tipo || 'ficticio';
      if (!enDemo(S.vit, id)) continue;
      if (reales && L.ficticio) continue;
      if (com && L.comuna !== com) continue;
      if (q && !norm([L.nombre, L.comuna, L.zona, id].join(' ')).includes(q)) continue;
      if (t !== ultimo) { h.push(`<li class="grupo-t">${esc(grupos[t] || t)}</li>`); ultimo = t; ultimaCom = null; }
      // La comuna va como título y cada lote sin repetirla (pedido de Gaba).
      if (L.comuna !== ultimaCom) { h.push(`<li class="comuna-t">${esc(L.comuna)}</li>`); ultimaCom = L.comuna; }
      const r = D.res[S.vit + '|' + id];
      const luces = (DEMO ? ['general'] : REG).map(reg => {
        const v = r && r[CLAVE[reg]] ? r[CLAVE[reg]].v : null;
        return `<span class="lz" title="${esc(REG_TXT[reg] + ': ' + (v ? VTXT(v) : 'sin resultado'))}"><span class="luz s-${SEM(v)}"></span>${reg === 'general' ? 'Gen' : '6.2.9'}</span>`;
      }).join('');
      h.push(`<li><button type="button" class="lote-btn" data-lote="${esc(id)}" aria-current="${id === S.lote}">` +
        `<span class="nom" title="${esc(L.nombre)}">${esc(sinComuna(L))}</span><span class="luces">${luces}</span>` +
        // Solo el nombre: tipo, comuna, zona y superficie salen arriba al elegirlo (pedido de Gaba).
        `</button></li>`);
      n++;
    }
    $('#lotes').innerHTML = h.join('') || '<li class="vacio">Ningún lote con ese filtro.</li>';
    $('#n-lotes').textContent = `(${n} de ${D.orden_lotes.length}${DEMO ? ' · solo con todos sus datos' : ''})`;
  }

  // ------------------------------------------------------------------ planta (SVG propio, para animar la casa)
  let anim = null, casaActual = null;  // {o, r} dibujados
  function ventana(L, M, e) {
    const pf = L.poligono.map(M.f);
    const xs = pf.map(p => p[0]), ys = pf.map(p => p[1]);
    let x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
    const grande = Math.max(x1 - x0, y1 - y0) > 95;
    const zoom = S.zoom || (grande ? 'casa' : 'sitio');
    if (zoom === 'casa' && e && e.h) {
      const hf = e.h.map(M.f), c = centroide(hf);
      // Ventana según el tamaño de la casa (antes fija en 64 m, que en lotes chicos alejaba en vez de acercar).
      const hx = hf.map(q => q[0]), hy = hf.map(q => q[1]);
      const lado = Math.max(Math.max(...hx) - Math.min(...hx), Math.max(...hy) - Math.min(...hy));
      const rx = Math.min(32, Math.max(10, lado * 1.6)), ry = rx * 22 / 32;
      x0 = c[0] - rx; x1 = c[0] + rx; y0 = c[1] - ry; y1 = c[1] + ry;
    } else {
      y0 = Math.min(y0, 0) - Math.max(L.ancho_calle || 8, 8);
    }
    const m = 4;
    x0 -= m; x1 += m; y0 -= m; y1 += m;
    // proporción del lienzo (≈ 1,7 : 1)
    const ar = 1.7, w = x1 - x0, h = y1 - y0;
    if (w / h < ar) { const d = (h * ar - w) / 2; x0 -= d; x1 += d; } else { const d = (w / ar - h) / 2; y0 -= d; y1 += d; }
    return {x0, x1, y0, y1, zoom, grande};
  }
  function pts(arr, M) { return arr.map(p => { const q = M.f(p); return `${q[0].toFixed(2)},${(-q[1]).toFixed(2)}`; }).join(' '); }
  function planta(L, N, vit) {
    const M = marco(L), e = N.e, W = ventana(L, M, e);
    const vb = `${W.x0.toFixed(2)} ${(-W.y1).toFixed(2)} ${(W.x1 - W.x0).toFixed(2)} ${(W.y1 - W.y0).toFixed(2)}`;
    const k = (W.x1 - W.x0) / 520;  // metros por píxel aproximado (para textos)
    const ctx = L.contexto;
    const h = [`<svg viewBox="${vb}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Planta: la casa en el lote, con la calle abajo">`];
    if (ctx) {
      ctx.verde.forEach(a => poligonos(a.g).forEach(pp => h.push(`<polygon class="p-verde" points="${pts(pp[0], M)}"/>`)));
      ctx.agua.forEach(a => poligonos(a.g).forEach(pp => h.push(`<polygon class="p-agua" points="${pts(pp[0], M)}"/>`)));
      ctx.calles.forEach(c => anillos(c.g).forEach(l => h.push(`<polyline class="p-calle" stroke-width="${c.a}" points="${pts(l, M)}"/>`)));
      ctx.edificios.forEach(b => poligonos(b.g).forEach(pp => h.push(`<polygon class="p-edif" vector-effect="non-scaling-stroke" points="${pts(pp[0], M)}"/>`)));
      ctx.calles.forEach(c => {
        if (!c.n) return;
        const l = anillos(c.g)[0];
        if (!l || l.length < 2) return;
        const mid = M.f(l[Math.floor(l.length / 2)]);
        if (mid[0] < W.x0 || mid[0] > W.x1 || mid[1] < W.y0 || mid[1] > W.y1) return;
        h.push(`<text class="p-calle-t" x="${mid[0].toFixed(1)}" y="${(-mid[1]).toFixed(1)}" font-size="${(10 * k).toFixed(2)}" text-anchor="middle">${esc(c.n)}</text>`);
      });
    }
    h.push(`<polygon class="p-lote" vector-effect="non-scaling-stroke" stroke-width="1.6" points="${pts(L.poligono, M)}"/>`);
    const n = L.poligono.length, f0 = L.poligono[L.frente % n], f1 = L.poligono[(L.frente + 1) % n];
    h.push(`<polyline class="p-frente" vector-effect="non-scaling-stroke" stroke-width="4" points="${pts([f0, f1], M)}"/>`);
    poligonos(e.ae).forEach(pp => h.push(`<polygon class="p-ae" vector-effect="non-scaling-stroke" points="${pts(pp[0], M)}"/>`));
    h.push(`<polygon id="casa" class="p-casa s-${SEM(N.v)}" vector-effect="non-scaling-stroke" points=""><title>${esc(vit.nombre)}</title></polygon>`);
    // lo que falla va encima de la casa (si no, una casa roja tapa su propia falla)
    const lista = (S.reg === 'general' ? N.ch : N.ch.concat(N.cd));
    lista.filter(c => c.estado === 'no_cumple' && c.falla).forEach(c => {
      poligonos(c.falla).forEach(pp => h.push(`<polygon class="p-falla" vector-effect="non-scaling-stroke" points="${pts(pp[0], M)}"><title>${esc(c.titulo)}</title></polygon>`));
      if (c.falla.type && c.falla.type.includes('Line')) anillos(c.falla).forEach(l => h.push(`<polyline class="p-falla" vector-effect="non-scaling-stroke" stroke-width="3" fill="none" points="${pts(l, M)}"/>`));
    });
    // calle, norte y escala
    const fm = M.f([(f0[0] + f1[0]) / 2, (f0[1] + f1[1]) / 2]);
    h.push(`<text class="p-txt" x="${fm[0].toFixed(1)}" y="${(-fm[1] + 14 * k + Math.min(L.ancho_calle || 6, 10) / 2).toFixed(1)}" font-size="${(11 * k).toFixed(2)}" text-anchor="middle">calle${L.ancho_calle ? ' · ' + num(L.ancho_calle, 1) + ' m' : ' · ancho sin dato'}</text>`);
    const no = [M.u[1], M.n[1]], nx = W.x1 - 26 * k, ny = -W.y1 + 30 * k;
    h.push(`<g transform="translate(${nx.toFixed(2)},${ny.toFixed(2)}) rotate(${(-Math.atan2(no[1], no[0]) * 180 / Math.PI + 90).toFixed(1)})">` +
      `<polygon class="p-norte" points="0,${(-12 * k).toFixed(2)} ${(5 * k).toFixed(2)},${(6 * k).toFixed(2)} 0,${(2 * k).toFixed(2)} ${(-5 * k).toFixed(2)},${(6 * k).toFixed(2)}"/></g>` +
      `<text class="p-txt" x="${nx.toFixed(2)}" y="${(ny + 20 * k).toFixed(2)}" font-size="${(10 * k).toFixed(2)}" text-anchor="middle">N</text>`);
    const esc10 = 10, bx = W.x0 + 12 * k, by = -W.y0 - 12 * k;
    h.push(`<line x1="${bx.toFixed(2)}" y1="${by.toFixed(2)}" x2="${(bx + esc10).toFixed(2)}" y2="${by.toFixed(2)}" stroke="#101014" stroke-width="${(2 * k).toFixed(2)}"/>` +
      `<text class="p-txt" x="${(bx + esc10 / 2).toFixed(2)}" y="${(by - 5 * k).toFixed(2)}" font-size="${(10 * k).toFixed(2)}" text-anchor="middle">10 m</text>`);
    h.push('</svg>');
    return {svg: h.join(''), M, W};
  }
  function dibujarCasa(M, loc, o, r) {
    const el = document.getElementById('casa');
    if (!el || !loc) return;
    el.setAttribute('points', pts(huellaMundo(loc, o, r), M));
  }
  function animarCasa(M, loc, desde, hasta) {
    cancelAnimationFrame(anim);
    const reducir = matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (!desde || reducir) { dibujarCasa(M, loc, hasta.o, hasta.r); casaActual = hasta; return; }
    let dr = ((hasta.r - desde.r) % 360 + 540) % 360 - 180;
    const t0 = performance.now(), T = 380;
    const paso = t => {
      const k = Math.min(1, (t - t0) / T), s = 1 - Math.pow(1 - k, 3);
      const o = [desde.o[0] + (hasta.o[0] - desde.o[0]) * s, desde.o[1] + (hasta.o[1] - desde.o[1]) * s];
      dibujarCasa(M, loc, o, desde.r + dr * s);
      if (k < 1) anim = requestAnimationFrame(paso); else casaActual = hasta;
    };
    anim = requestAnimationFrame(paso);
  }

  // ------------------------------------------------------------------ vista 3D (oblicua desde la calle)
  function vista3d(L, N, vit) {
    const M = marco(L), e = N.e;
    const alto = vit.altura || (vit.pisos || 1) * (vit.altura_piso || 2.6);
    const P = (s, t, z) => [s + 0.42 * t, -(0.5 * t + z)];
    const hf = (e.h || []).map(M.f), c = hf.length ? centroide(hf) : [0, 0];
    const lejos = 42;
    const cerca = q => Math.abs(q[0] - c[0]) < lejos && q[1] - c[1] < lejos && q[1] - c[1] > -lejos * 0.6;
    const caras = [];  // {d, svg}
    function prisma(base, z, cls, extra) {
      const n = base.length;
      for (let i = 0; i < n; i++) {
        const a = base[i], b = base[(i + 1) % n];
        const quad = [P(a[0], a[1], 0), P(b[0], b[1], 0), P(b[0], b[1], z), P(a[0], a[1], z)];
        caras.push({d: (a[1] + b[1]) / 2 - 0.3 * (a[0] + b[0]) / 2, svg: `<polygon class="${cls} lado-3d" points="${quad.map(p => p.map(v => v.toFixed(2)).join(',')).join(' ')}"${extra || ''}/>`});
      }
      const techo = base.map(p => P(p[0], p[1], z));
      const dt = Math.min(...base.map(p => p[1])) - 0.3 * centroide(base)[0] - 0.01;
      caras.push({d: dt, svg: `<polygon class="${cls} techo-3d" points="${techo.map(p => p.map(v => v.toFixed(2)).join(',')).join(' ')}"${extra || ''}/>`});
    }
    const suelo = [];
    const lf = L.poligono.map(M.f);
    suelo.push(`<polygon fill="#FFFFFF" stroke="#101014" stroke-width="1.2" vector-effect="non-scaling-stroke" points="${lf.map(p => P(p[0], p[1], 0).map(v => v.toFixed(2)).join(',')).join(' ')}"/>`);
    const ctx = L.contexto;
    if (ctx) {
      ctx.calles.forEach(cl => anillos(cl.g).forEach(l => {
        const q = l.map(M.f);
        if (!q.some(cerca)) return;
        suelo.unshift(`<polyline fill="none" stroke="#E6E6E1" stroke-linecap="round" stroke-width="${cl.a}" points="${q.map(p => P(p[0], p[1], 0).map(v => v.toFixed(2)).join(',')).join(' ')}"/>`);
      }));
      ctx.edificios.forEach(b => poligonos(b.g).forEach(pp => {
        const q = pp[0].slice(0, -1).map(M.f);
        if (q.length < 3 || !q.some(cerca)) return;
        prisma(q, b.h || 3, 'v3d', ' fill="#E4E4DF" stroke="#BDBDB6" stroke-width="0.6" vector-effect="non-scaling-stroke"');
      }));
    }
    poligonos(e.ae).forEach(pp => suelo.push(`<polygon fill="rgba(30,142,90,.08)" stroke="#1E8E5A" stroke-dasharray="4 3" vector-effect="non-scaling-stroke" points="${pp[0].map(M.f).map(p => P(p[0], p[1], 0).map(v => v.toFixed(2)).join(',')).join(' ')}"/>`));
    if (hf.length) prisma(hf, alto, 'c3d s-' + SEM(N.v), ' stroke="#101014" stroke-width="1" vector-effect="non-scaling-stroke" style="fill:var(--luz)"');
    caras.sort((x, y) => y.d - x.d);
    // ventana: la casa y su entorno cercano
    const marcoPts = [P(c[0] - 30, c[1] - 14, 0), P(c[0] + 30, c[1] - 14, 0), P(c[0] - 30, c[1] + 30, 0), P(c[0] + 30, c[1] + 30, alto + 6)];
    const xs = marcoPts.map(p => p[0]), ys = marcoPts.map(p => p[1]);
    let x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys) - alto, y1 = Math.max(...ys);
    const ar = 1.7, w = x1 - x0, h = y1 - y0;
    if (w / h < ar) { const d = (h * ar - w) / 2; x0 -= d; x1 += d; } else { const d = (w / ar - h) / 2; y0 -= d; y1 += d; }
    return `<svg viewBox="${x0.toFixed(1)} ${y0.toFixed(1)} ${(x1 - x0).toFixed(1)} ${(y1 - y0).toFixed(1)}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Vista 3D esquemática desde la calle">` +
      `<style>.c3d.lado-3d{fill-opacity:.78}.c3d.techo-3d{fill-opacity:.95}.v3d.techo-3d{fill:#EFEFEB}</style>` +
      suelo.join('') + caras.map(x => x.svg).join('') + '</svg>';
  }

  // ------------------------------------------------------------------ detalle (columna derecha)
  function lineaChequeo(c) {
    const f = c.fuente;
    const fte = f ? (f.url ? `<a class="fte" href="${esc(f.url)}" target="_blank" rel="noopener" title="${esc(f.texto)}">fuente</a>` : `<span class="fte" title="${esc(f.texto)}">fuente</span>`) : '';
    const cifra = (c.valor != null || c.limite != null) && typeof c.valor !== 'boolean'
      ? `<span class="num">${esc(valorTxt(c.valor, c.unidad))}${c.limite != null ? ' · límite ' + esc(valorTxt(c.limite, c.unidad))
        : typeof c.valor === 'number' && ['sin_dato', 'por_confirmar'].includes(c.estado) ? ' · límite sin dato' : ''}</span>` : '';
    return `<li><details><summary><span class="est ${esc(c.estado)}">${esc(D.estado_txt[c.estado] || c.estado)}</span>` +
      `<b>${esc(c.titulo)}</b>${cifra}${fte}</summary><p>${esc(c.frase)}${f ? `<br><small class="suave">${esc(f.texto)}</small>` : ''}</p></details></li>`;
  }
  function seccionChequeos(N) {
    const lista = (S.reg === 'general' ? N.ch : N.ch.concat(N.cd)).slice().sort((a, b) => (EST_ORDEN[a.estado] ?? 9) - (EST_ORDEN[b.estado] ?? 9));
    const malos = lista.filter(c => c.estado !== 'cumple'), buenos = lista.filter(c => c.estado === 'cumple');
    return `<div class="seccion"><h3>${malos.length ? 'Lo que falla o falta confirmar' : 'Nada falla'} · ${REG_TXT[S.reg]}</h3>` +
      (malos.length ? `<ul class="lineas">${malos.map(lineaChequeo).join('')}</ul>` : '') +
      (buenos.length ? `<details class="cumplen"><summary>${buenos.length} chequeo${buenos.length === 1 ? '' : 's'} cumple${buenos.length === 1 ? '' : 'n'}</summary><ul class="lineas">${buenos.map(lineaChequeo).join('')}</ul></details>` : '') +
      (S.reg === 'art_6_2_9' && N.na.length ? `<details class="cumplen"><summary>${N.na.length} normas del plan que el art. 6.2.9 deja fuera</summary><ul class="obs">${N.na.map(x => `<li><b>${esc(x.titulo)}</b>: ${esc(x.motivo)}</li>`).join('')}</ul></details>` : '') +
      '</div>';
  }
  function seccionComplementos(N) {
    if (!N.fi.length) return `<div class="seccion"><h3>Complementos</h3><p class="suave" style="font-size:.74rem">Este lote no le pide complementos a la casa.</p></div>`;
    const precios = N.pf ? `<span class="ficticio">${esc(N.ep || 'precios de ejemplo (ficticios)')}</span>: sirven para ver cómo se arma el costo, no para cotizar.`
      : N.pf === false ? `${esc(N.ep || 'precios reales')}${N.fp ? ' (' + esc(N.fp) + ')' : ''}.` : 'sin precios cargados: los costos salen «sin precio».';
    return `<div class="seccion"><h3>Complementos que pide el lote${N.cu != null ? ` · desde ${num(N.cu, 1)} UF en total` : ''}</h3>` +
      `<p class="precios">Precios: ${precios}${N.lic ? ' Licitación: ' + esc(N.lic.nombre || N.lic.id || '') : ''}</p><div class="fichas">` +
      N.fi.map(f => `<div class="ficha"><h4>${esc(f.t)}</h4><p class="suave">${esc((f.m || []).join(' '))}</p><ul>` +
        f.a.map(a => `<li>${esc(a.t)}${a.verde ? ' <em>(más verde)</em>' : ''}${a.falta ? ' <em>(falta dato)</em>' : ''}: <span class="uf">${a.uf != null ? num(a.uf, 1) + ' UF' : 'sin precio'}</span></li>`).join('') +
        `</ul>${f.min != null ? `<p class="uf">desde ${num(f.min, 1)} UF</p>` : ''}</div>`).join('') + '</div></div>';
  }
  function seccionResto(N, L) {
    const nr = (N.nr || []).filter(Boolean);
    const obs = (N.ob || []).filter(Boolean);
    return (nr.length ? `<div class="seccion"><h3>Lo que el motor no revisa (queda para el proyecto y la DOM)</h3><div class="chips">${nr.map(x => `<span class="chip" title="${esc(x.texto)}">${esc(x.corto)}</span>`).join('')}</div></div>` : '') +
      (obs.length ? `<details class="seccion cumplen"><summary>Observaciones del motor (${obs.length})</summary><ul class="obs">${obs.map(o => `<li>${esc(o)}</li>`).join('')}</ul></details>` : '') +
      (L.observaciones && L.observaciones.length ? `<details class="seccion cumplen"><summary>Sobre este sitio (cómo se cargó y validó)</summary><ul class="obs">${L.observaciones.map(o => `<li>${esc(o)}</li>`).join('')}</ul></details>` : '');
  }
  function notaSitio(L, N) {
    const out = []; let tit = '';
    if (N && N.t) out.push(`<b>${esc(REG_TXT[S.reg])}</b>: ${esc(N.t)}`);
    if (L.conjunto) {
      const c = L.caso || {};
      const res = c.tipo ? {construido_y_recepcionado: 'construido y recepcionado', recepcionado: 'recepcionado', terminado: 'terminado', en_ejecucion: 'en ejecución'}[c.tipo] || c.tipo : '';
      const anios = [c.anio_permiso_edificacion ? 'permiso ' + c.anio_permiso_edificacion : '', c.anio_recepcion_final ? 'recepción ' + c.anio_recepcion_final : ''].filter(Boolean).join(', ');
      tit = 'Sitio de un conjunto completo, no un lote individual';
      out.push(`El motor prueba una sola casa en todo el sitio. ` +
        `Lo que pasó de verdad: ${esc(c.n_viviendas || '?')} viviendas, ${esc(res)}${anios ? ' (' + esc(anios) + ')' : ''}` +
        (c.fuente && c.fuente.url ? ` · <a href="${esc(c.fuente.url)}" target="_blank" rel="noopener">fuente Minvu</a>` : '') + '.');
      const zs = (L.zonas_que_toca || []);
      if (zs.length > 1 || (zs[0] && zs[0].pct < 99)) out.push(`El sitio toca ${zs.map(z => esc(z.zona) + ' ' + num(z.pct, 1) + ' %').join(', ')}: el motor aplica ${esc(L.zona)} a todo el sitio; si mueve la casa, cuide que quede en ${esc(L.zona)}.`);
    } else if (L.ficticio) {
      tit = 'Lote ficticio';
      out.push(`Caso de enseñanza: ${esc(L.nota || '')}`);
    }
    // Colapsable a pedido de Gaba: el título a la vista, el detalle al abrir.
    if (!tit) tit = `Por qué: ${REG_TXT[S.reg]}`;
    return out.length ? `<details class="nota-sitio"${S.notaAbierta ? ' open' : ''}><summary><b>${esc(tit)}</b></summary><p>${out.join('<br>')}</p></details>` : '';
  }
  function posicionEnPalabras(L, e) {
    // movida a mano: distancia a la línea de la calle (el frente), al deslinde de la izquierda y giro respecto del frente
    if (!e || !e.h) return 'posición manual';
    const M = marco(L), hf = e.h.map(M.f), lf = L.poligono.map(M.f);
    const calle = Math.min(...hf.map(p => p[1])), izq = Math.min(...hf.map(p => p[0])) - Math.min(...lf.map(p => p[0]));
    const giroFrente = ((((e.r || 0) - Math.atan2(M.u[1], M.u[0]) * 180 / Math.PI) % 360) + 540) % 360 - 180;
    return `movida a mano: ${calle >= 0 ? `a ${num(calle, 1)} m de la línea de la calle` : `se sale ${num(-calle, 1)} m hacia la calle`}, ` +
      `${izq >= 0 ? `${num(izq, 1)} m del borde izquierdo del lote` : `se sale ${num(-izq, 1)} m por la izquierda`}` +
      (Math.abs(giroFrente) > 0.05 ? `, girada ${num(giroFrente, 0)}° respecto de la calle` : '');
  }
  function pintarDetalle() {
    const L = D.lotes[S.lote], vit = D.vits[S.vit];
    if (!L || !S.res) { $('#det').innerHTML = '<p class="vacio">Elige un lote.</p>'; return; }
    const N = S.res[CLAVE[S.reg]];
    const ver = (DEMO ? ['general'] : REG).map(reg => {
      const r = S.res[CLAVE[reg]];
      // Solo la norma y el veredicto: el porqué va en el colapsable de abajo, según la tarjeta elegida (pedido de Gaba).
      return `<button type="button" class="ver s-${SEM(r.v)}" data-reg="${reg}" aria-pressed="${reg === S.reg}"><span class="reg">${REG_TXT[reg]}</span>` +
        `<span class="vtxt">${esc(VTXT(r.v))}</span></button>`;
    }).join('');
    const ancho = L.ancho_calle ? `calle de ${num(L.ancho_calle, 1)} m${L.origen.tipo === 'real_minvu' ? ' (estimado)' : ''}` : 'ancho de calle sin dato';
    const movido = S.pos ? posicionEnPalabras(L, N.e) : 'la casa está donde la ubica el motor';
    // El nombre del lote va en el título grande de la página (pedido de Gaba); aquí queda solo para lectores de pantalla.
    $('#t-pag').textContent = nombreCorto(L);
    ajustarTitulo();
    // Y bajo el título, los datos del lote en vez de la bajada (pedido de Gaba).
    $('#bajada').textContent = `${L.comuna} · zona ${L.zona} · ${num(L.area, 1)} m² · ${ancho}`;
    $('#cab-marcas').innerHTML = `${badge(L)}${L.conjunto ? '<span class="badge b-conjunto">sitio de un conjunto</span>' : ''}` +
      `${L.suelo_ficticio || L.sanitario_ficticio ? '<span class="badge b-ficticio">suelo y agua de ejemplo</span>' : ''}` +
      `${L.origen.url ? `<a class="badge" href="${esc(L.origen.url)}" target="_blank" rel="noopener">fuente del lote</a>` : ''}`;
    $('#det').innerHTML =
      `<header class="det-cab"><h2 id="t-det" class="solo-lector">${esc(nombreCorto(L))}</h2>` +
      `</header>` +
      `<div class="zona-grande"><div class="vistas"><div class="vistas-barra">` +
      `</div>` +
      // Planta / 3D como switch sobre el mapa (pedido de Gaba).
      `<div class="lienzo-w"><div class="lienzo" id="lienzo"></div><div class="seg-vista" role="group" aria-label="Vista">` +
      `<button type="button" class="tab" data-vista="planta" aria-pressed="${S.vista === 'planta'}">Planta</button>` +
      `<button type="button" class="tab" data-vista="3d" aria-pressed="${S.vista === '3d'}">3D</button></div>` +
      // Acercar / alejar como botones de mapa (pedido de Gaba).
      `<div class="zoom-mapa" role="group" aria-label="Zoom"${S.vista === '3d' ? ' hidden' : ''}>` +
      // + = la obra completa; − = la pieza destacada, la casa (pedido de Gaba).
      `<button type="button" id="zoom-in" title="Ver la obra completa" aria-label="Ver la obra completa">+</button>` +
      `<button type="button" id="zoom-out" title="Ver la pieza destacada" aria-label="Ver la pieza destacada">−</button></div></div>` +
      `<p class="pie-vista">${S.vista === 'planta' ? 'Calle abajo, fondo arriba. Verde punteado: donde se puede construir; rojo: lo que falla.' : 'Vista 3D esquemática desde la calle; vecinos en gris (altura de OSM o 1 piso supuesto).'}` +
      `${L.contexto ? ' Entorno © colaboradores de OpenStreetMap (ODbL)' + (L.contexto.ilustrativa ? ' · ubicación ilustrativa: lote ficticio' : '') + '.' : ' Sin entorno de OSM.'}${vit.altura ? '' : ' Altura de la casa no publicada: se dibuja con pisos × 2,6 m.'}</p>` +
      // El plano arriba y, debajo, el switch de normas con su porqué (pedido de Gaba).
      `<div class="veredictos">${ver}</div>` +
      notaSitio(L, N) + `</div>` +
      `<div class="lado"><div class="caja" id="caja-mover"><h3>Mover la casa</h3>` +
      `<div class="flechas"><button type="button" class="f-fondo" data-dir="fondo" title="Hacia el fondo" aria-label="Hacia el fondo">▲</button>` +
      `<button type="button" class="f-izq" data-dir="izquierda" title="A la izquierda" aria-label="A la izquierda">◀</button>` +
      `<button type="button" class="f-centro" id="auto" title="Volver a donde la ubica el motor">motor</button>` +
      `<button type="button" class="f-der" data-dir="derecha" title="A la derecha" aria-label="A la derecha">▶</button>` +
      `<button type="button" class="f-calle" data-dir="calle" title="Hacia la calle" aria-label="Hacia la calle">▼</button></div>` +
      `<div class="mover-fila"><span id="t-paso">paso</span><span class="grupo" id="paso" role="radiogroup" aria-labelledby="t-paso">${[0.5, 1, 2, 5].map(p => `<button type="button" role="radio" data-paso="${p}" aria-checked="${p === S.paso}" tabindex="${p === S.paso ? 0 : -1}">${num(p, 1)} m</button>`).join('')}</span></div><div class="mover-fila">` +
      `<button type="button" data-giro="15" title="Girar 15° (antihorario)">⟲ 15°</button><button type="button" data-giro="-15" title="Girar 15° (horario)">⟳ 15°</button></div>` +
      `<div class="mover-fila"><button type="button" id="mejor">★ mejor posición</button></div>` +
      `<p class="estado-mov" id="estado-mov">${esc(movido)}</p>` +
      (VIVO ? '' : `<p class="nota-offline">Sin conexión: se ve la casa donde la ubica el motor. Para moverla, abra esta página desde la API (<code>/api/cad/match</code>).</p>`) +
      `<p class="ac-mueve" id="ac-mueve" hidden>También se mueve en AutoCAD.</p></div>` +
      `<div class="caja" id="caja-ac"><h3>AutoCAD</h3>` +
      `<div class="ac-botones"><button type="button" class="boton" id="ac-abrir" disabled>Abrir en AutoCAD</button><a class="boton sec" id="dxf" href="#" download>Descargar DXF</a></div>` +
      `<div class="ac-enlace gris" id="ac-enlace"><input id="ac-url" readonly aria-label="Enlace para abrir en AutoCAD"><button type="button" id="ac-copiar">Copiar enlace</button></div>` +
      `<p class="ac-msg" id="ac-msg"></p><p class="ac-ultimo" id="ac-ultimo" hidden></p></div></div></div>` +
      seccionChequeos(N) + seccionComplementos(N) + seccionResto(N, L);
    pintarVista(true);
    controlesMover();
    actualizarAc();
    actualizarDxf();
  }
  let dibujoActual = null;
  function pintarVista(primera) {
    const L = D.lotes[S.lote], vit = D.vits[S.vit], N = S.res[CLAVE[S.reg]];
    const caja = $('#lienzo');
    if (!caja) return;
    if (S.vista === '3d') {
      caja.innerHTML = vista3d(L, N, vit);
      dibujoActual = null;
    } else {
      const p = planta(L, N, vit);
      caja.innerHTML = p.svg;
      dibujoActual = p;
      const loc = huellaLocal(N.e);
      const hasta = {o: N.e.o, r: N.e.r || 0};
      animarCasa(p.M, loc, primera ? casaPrevia : null, hasta);
      $('#zoom-in').disabled = p.W.zoom !== 'casa';
      $('#zoom-out').disabled = p.W.zoom === 'casa';
    }
  }
  let casaPrevia = null;  // la casa antes de un movimiento (para animar)

  // ------------------------------------------------------------------ mover (con la API)
  function controlesMover() {
    const puede = VIVO && !S.ocupado;
    document.querySelectorAll('#caja-mover button:not([data-paso])').forEach(b => { b.disabled = !puede; });
    if (VIVO && !S.pos) $('#auto').disabled = true;
  }
  function posActual() {
    const e = S.res[CLAVE[S.reg]].e;
    return {x: e.o[0], y: e.o[1], rotacion_grados: e.r || 0};
  }
  async function verificarEn(pos, aviso) {
    S.ocupado = true; controlesMover();
    document.body.classList.add('cargando');
    const msg = $('#estado-mov');
    msg.textContent = aviso || 'El motor está revisando…';
    try {
      const cuerpo = conLic({vit: S.vit, lote: S.lote, regimen: 'ambos', svg: false});
      if (pos) cuerpo.emplazamiento = pos;
      const r = await api('/verificar', cuerpo);
      const e0 = S.res[CLAVE[S.reg]].e;
      casaPrevia = {o: e0.o, r: e0.r || 0};
      S.res = desdeApi(r);
      S.pos = pos;
      S.desdeApi = true;
    } catch (err) {
      msg.textContent = 'No se pudo verificar: ' + err.message;
      S.ocupado = false; controlesMover(); document.body.classList.remove('cargando');
      return false;
    }
    S.ocupado = false;
    document.body.classList.remove('cargando');
    pintarDetalle();
    casaPrevia = null;
    pintarUrl();
    return true;
  }
  async function mover(dir) {
    const L = D.lotes[S.lote], M = marco(L), d = M.dir[dir], p = posActual();
    const pos = {x: p.x + d[0] * S.paso, y: p.y + d[1] * S.paso, rotacion_grados: p.rotacion_grados};
    const ok = await verificarEn(pos, `Moviendo ${num(S.paso, 1)} m ${{derecha: 'a la derecha', izquierda: 'a la izquierda', fondo: 'hacia el fondo', calle: 'hacia la calle'}[dir]}…`);
    if (ok) acMover({direccion: dir, metros: S.paso});
  }
  async function girar(g) {
    const e = S.res[CLAVE[S.reg]].e;
    if (!e.h) return;
    const c = centroide(e.h), o = e.o, v = rot([o[0] - c[0], o[1] - c[1]], g);
    await verificarEn({x: c[0] + v[0], y: c[1] + v[1], rotacion_grados: ((e.r || 0) + g + 360) % 360}, `Girando ${num(Math.abs(g), 0)}°…`);
  }
  async function mejor() {
    const msg = $('#estado-mov');
    S.ocupado = true; controlesMover();
    msg.textContent = 'Buscando la mejor posición…';
    let r;
    try { r = await api('/emplazar/sugerir', conLic({vit: S.vit, lote: S.lote, regimen: S.reg, n: 1})); } catch (err) {
      msg.textContent = 'No se pudo buscar: ' + err.message; S.ocupado = false; controlesMover(); return;
    }
    S.ocupado = false;
    const s = (r.sugerencias || [])[0];
    if (!s) { msg.textContent = 'El motor no encontró una posición donde la casa quepa en este lote.'; controlesMover(); return; }
    const ok = await verificarEn(s.emplazamiento, 'Llevando la casa a la mejor posición…');
    if (ok) acMover({mejor: true});
  }
  async function volverAuto() {
    if (LIC && VIVO) { await verificarEn(null, 'Volviendo a la posición del motor…'); S.pos = null; pintarDetalle(); return; }
    const e0 = S.res[CLAVE[S.reg]].e;
    casaPrevia = {o: e0.o, r: e0.r || 0};
    S.res = embebido(S.vit, S.lote); S.pos = null; S.desdeApi = false;
    pintarDetalle(); casaPrevia = null; pintarUrl();
  }

  // ------------------------------------------------------------------ DXF
  function actualizarDxf() {
    const a = $('#dxf');
    if (!a) return;
    const reg = S.reg;
    if (VIVO) {
      const q = new URLSearchParams({vit: S.vit, lote: S.lote, regimen: reg});
      if (S.pos) { q.set('x', S.pos.x); q.set('y', S.pos.y); q.set('rotacion_grados', S.pos.rotacion_grados); }
      if (LIC) { q.set('licitacion', LIC); if (PRESET) q.set('preset', PRESET); }
      a.href = `${API}/dxf?${q}`;
      a.title = 'DXF en capas de esta casa en este lote' + (S.pos ? ' (en la posición movida)' : '');
    } else {
      a.href = `dxf/${S.vit}__${S.lote}__${reg}.dxf`;
      a.title = 'DXF de la casa donde la ubica el motor (archivo junto a esta página; lo escribe «nextbrick-cad match»)';
    }
  }

  // ------------------------------------------------------------------ puente de AutoCAD
  const Puente = (() => {
    let base = D.puente || 'http://127.0.0.1:8765';
    const q = Q.get('puente');
    if (q && /^http:\/\/(127\.0\.0\.1|localhost)(:\d{2,5})?$/.test(q)) base = q;
    async function pedir(ruta, op, crudo, ms) {
      const ctl = new AbortController();
      const t = setTimeout(() => ctl.abort(), ms || 3000);
      try {
        const r = await fetch(base + ruta, Object.assign({cache: 'no-store', signal: ctl.signal}, op || {}));
        if (crudo) return r;
        let j = null;
        try { j = await r.json(); } catch (e) { j = null; }
        if (!r.ok) { const er = new Error((j && j.error) || 'HTTP ' + r.status); er.status = r.status; throw er; }
        return j;
      } finally { clearTimeout(t); }
    }
    const post = (ruta, cuerpo) => pedir(ruta, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(cuerpo)});
    return {
      base,
      estado: ms => pedir('/autocad/estado', null, false, ms),
      reiniciar: () => post('/autocad/reiniciar', {}),
      dibujar: p => post('/autocad/dibujar', p),
      abrir: p => post('/autocad/abrir', p),   // el «un clic» de la app: el puente carga NextBrick, dibuja y suelta
      mover: p => post('/autocad/mover', p),
      pendiente: id => pedir('/autocad/pendiente/' + encodeURIComponent(id)),
      sondaAbrir: () => pedir('/autocad/abrir', null, true),  // sin parámetros: no pide nada, solo dice si existe
      abrirUrl: p => {
        const u = new URLSearchParams({vit: p.vit, lote: p.lote, regimen: p.regimen});
        // posicion=x,y,giro con punto decimal (así la lee el puente)
        if (p.posicion) u.set('posicion', [p.posicion.x, p.posicion.y, p.posicion.rotacion_grados].map(v => String(Math.round(v * 1000) / 1000)).join(','));
        if (LIC) { u.set('licitacion', LIC); if (PRESET) u.set('preset', PRESET); }
        if (/^https?:$/.test(location.protocol)) u.set('volver', location.href);
        return base + '/autocad/abrir?' + u;
      },
    };
  })();
  const AC = {on: false, cargado: false, escuchando: false, ultimo: null, abrir: null, moverOk: null, reloj: null, espera: 0, ocupado: false};
  function pedidoAc() {
    const p = {vit: S.vit, lote: S.lote, regimen: S.reg};
    if (S.pos) p.posicion = S.pos;
    return p;
  }
  function mismoPar(u) { return !!(u && u.vit === S.vit && u.lote === S.lote); }
  // Desde una página publicada (https), el navegador pregunta antes de dejarla hablar con este computador («acceso a
  // la red local») y deja el pedido esperando la respuesta. Por eso, si va a preguntar, la página no busca el puente
  // sola (a quien no tiene AutoCAD le saldría un aviso que no viene al caso): la píldora ofrece conectar, y al hacer
  // clic se espera lo que la persona tarde en responder.
  const REMOTA = !/^(127\.0\.0\.1|localhost|\[::1\])$/.test(location.hostname) && location.protocol === 'https:';
  async function permisoRedLocal() {
    if (!REMOTA || !navigator.permissions || !navigator.permissions.query) return null;
    for (const name of ['loopback-network', 'local-network-access', 'local-network']) {
      try { return (await navigator.permissions.query({name})).state; } catch (e) { /* nombre que este navegador no conoce */ }
    }
    return null;
  }
  function pildoraConectar(texto, titulo, clase) {
    const pl = $('#puente');
    pl.className = 'puente ' + (clase || 'conectar');
    pl.textContent = texto; pl.title = titulo;
    pl.setAttribute('role', 'button'); pl.tabIndex = 0;
  }
  async function revisarPuente(pedido) {
    let e = null;
    const permiso = AC.hablo ? null : await permisoRedLocal();
    const pregunta = permiso === 'prompt' || permiso === 'denied';
    clearTimeout(AC.reloj);
    if (pregunta && !pedido) {
      pildoraConectar('Conectar con AutoCAD', 'Si tienes AutoCAD en este computador, haz clic: tu navegador te va a preguntar si esta página puede conectarse con él.');
      return;
    }
    if (pregunta) pildoraConectar('Acepta el aviso de tu navegador…', 'Tu navegador pregunta si esta página puede conectarse con este computador. Dile que sí.', 'espera');
    try { e = await Puente.estado(pregunta ? 90000 : 3000); } catch (err) { e = null; }
    if (e && e.ok) AC.hablo = true;
    if (pregunta && !e) {
      const ahora = await permisoRedLocal();
      pildoraConectar(ahora === 'denied' ? 'AutoCAD: conexión bloqueada' : 'AutoCAD: no se conectó · reintentar',
        ahora === 'denied' ? 'Tu navegador tiene bloqueada la conexión con este computador. Candado de la barra de direcciones → permite el acceso a las apps de este dispositivo → recarga.'
          : ahora === 'granted' ? 'No se encontró el puente local (' + Puente.base + '). Enciéndelo y haz clic para reintentar.' : 'No se alcanzó a conectar. Haz clic y acepta el aviso de tu navegador.');
      return;
    }
    $('#puente').removeAttribute('role'); $('#puente').removeAttribute('tabindex');
    const antes = AC.on;
    AC.on = !!(e && e.ok);
    AC.cargado = !!(e && e.autocad_cargado);
    AC.escuchando = !!(e && e.escuchando);
    AC.ultimo = e ? e.ultimo : null;
    // si el puente dice lo que sabe hacer, se usa; si no, «abrir» se averigua al primer clic (sin ruido al cargar)
    const cap = e && Array.isArray(e.capacidades) ? e.capacidades : null;
    if (cap) { AC.abrir = cap.includes('abrir'); AC.moverOk = cap.includes('mover') ? (AC.moverOk === false ? false : true) : false; }
    if (!AC.on) { AC.abrir = null; AC.moverOk = null; }
    const pill = $('#puente');
    if (!AC.on) {
      pill.className = 'puente apagado';
      pill.textContent = 'AutoCAD: puente apagado';
      pill.title = 'Opcional: con el puente local encendido (' + Puente.base + ') se puede abrir cada caso en AutoCAD.';
    } else {
      const u = AC.ultimo;
      pill.className = 'puente ' + (AC.cargado ? 'listo' : 'espera');
      pill.textContent = (AC.cargado ? (AC.escuchando ? 'AutoCAD conectado · escuchando' : 'AutoCAD conectado') : 'Puente encendido · AutoCAD sin NextBrick') +
        (u ? ` · ${D.lotes[u.lote] ? nombreCorto(D.lotes[u.lote]) : (u.lote_nombre || u.lote || '')}` : '');
      pill.title = 'Puente local ' + Puente.base + (e.modo ? ' · modo ' + e.modo : '');
    }
    actualizarAc();
    clearTimeout(AC.reloj);
    AC.espera = AC.on ? 4000 : Math.min(AC.espera && !antes ? AC.espera * 2 : 15000, 120000);
    AC.reloj = setTimeout(() => revisarPuente(), AC.espera);
  }
  function actualizarAc() {
    const b = $('#ac-abrir');
    if (!b) return;
    const url = Puente.abrirUrl(pedidoAc());
    const enl = $('#ac-enlace'), inp = $('#ac-url');
    inp.value = url;
    enl.classList.toggle('gris', !AC.on || AC.abrir === false);
    enl.title = !AC.on ? 'puente apagado' : AC.abrir === false ? 'este puente no tiene /autocad/abrir: use el botón' : 'Abre AutoCAD (si está cerrado) con esta casa en este lote';
    b.disabled = !AC.on || AC.ocupado;
    b.title = !AC.on ? 'puente apagado: encienda el puente de AutoCAD para usar este botón'
      : (AC.cargado && AC.escuchando) || AC.abrir === false ? 'Dibuja esta casa en este lote en el AutoCAD abierto' : 'Abre AutoCAD con la lámina de este caso';
    const ul = $('#ac-ultimo');
    const u = AC.ultimo;
    if (AC.on && u) {
      ul.hidden = false;
      ul.innerHTML = `AutoCAD muestra ahora: <b>${esc((D.vits[u.vit] || {}).nombre || u.vit_nombre || u.vit)}</b> en <b>${esc(D.lotes[u.lote] ? nombreCorto(D.lotes[u.lote]) : (u.lote_nombre || u.lote))}</b>` +
        `${u.regimen ? ' · ' + esc(REG_TXT[u.regimen] || u.regimen) : ''}${u.veredicto_txt || u.veredicto ? ' · ' + esc(u.veredicto_txt || VTXT(u.veredicto)) : ''}${u.hora ? ' · ' + esc(u.hora) : ''} ` +
        (mismoPar(u) && u.regimen === S.reg ? '<span class="suave">(es este caso)</span>' : `<button type="button" class="boton sec" id="ac-traer">Traer lo que está en AutoCAD</button>`);
    } else { ul.hidden = true; ul.innerHTML = ''; }
    const mv = $('#ac-mueve');
    if (mv) mv.hidden = !(AC.on && mismoPar(u) && AC.moverOk !== false);
  }
  async function abrirEnAutocad() {
    if (!AC.on) return;
    const p = pedidoAc();
    if (!(AC.cargado && AC.escuchando) && AC.abrir === null) {
      // ¿el puente tiene /autocad/abrir? Sin parámetros no pide nada: 404 = puente antiguo → se usa el POST
      try { const r = await Puente.sondaAbrir(); AC.abrir = r.status !== 404; } catch (err) { AC.abrir = false; }
    }
    if (!(AC.cargado && AC.escuchando) && AC.abrir) {
      // AutoCAD cerrado o sin NBESCUCHA: el enlace del puente lo abre (o deja el pedido en cola) y vuelve aquí
      // Igual que Cady en la app: se le pide al puente (POST /autocad/abrir) y aquí se cuentan sus pasos. Antes se abría
      // el enlace en otra pestaña, y el navegador la bloqueaba por venir después de una espera.
      await dibujarPost(p, Puente.abrir);
      return;
    }
    await dibujarPost(p);
  }
  async function dibujarPost(p, pedir = Puente.dibujar) {
    const msg = t => { $('#ac-msg').textContent = t; };
    AC.ocupado = true; actualizarAc();
    msg('Enviando a AutoCAD…');
    let r;
    try { r = await pedir(p); } catch (err) { msg('No se pudo hablar con el puente: ' + err.message); AC.ocupado = false; revisarPuente(); return; }
    msg(r.instruccion || 'Pedido enviado a AutoCAD…');
    if (!r.pendiente_id) { AC.ocupado = false; actualizarAc(); return; }
    const t0 = Date.now();
    const vuelta = async () => {
      let e = null;
      try { e = await Puente.pendiente(r.pendiente_id); } catch (err) { e = null; }
      if (e && e.estado === 'dibujado') { msg('Listo: AutoCAD lo dibujó.' + (e.resultado && e.resultado.veredicto_txt ? ' ' + e.resultado.veredicto_txt + '.' : '')); AC.ocupado = false; revisarPuente(); return; }
      if (e && e.paso === 'error') { msg('AutoCAD no pudo: ' + (e.paso_txt || 'error')); AC.ocupado = false; actualizarAc(); return; }
      if (e && e.paso_txt && e.estado !== 'dibujado') msg(e.paso_txt);
      if (e && e.estado === 'error') { msg('AutoCAD no pudo dibujarlo: ' + (e.error || 'error')); AC.ocupado = false; actualizarAc(); return; }
      if (Date.now() - t0 > 60000) { msg((r.instruccion || '') + ' (sigue pendiente).'); AC.ocupado = false; actualizarAc(); return; }
      setTimeout(vuelta, 800);
    };
    setTimeout(vuelta, 800);
  }
  async function acMover(cuerpo) {
    // si AutoCAD muestra la misma casa en el mismo lote, la mueve también allá (si el puente sabe hacerlo)
    if (!AC.on || AC.moverOk === false || !mismoPar(AC.ultimo)) return;
    try {
      const r = await Puente.mover(cuerpo);
      AC.moverOk = true;
      $('#ac-msg').textContent = r && r.instruccion ? 'AutoCAD: ' + r.instruccion : 'También se movió en AutoCAD.';
    } catch (err) {
      if (err.status === 404) AC.moverOk = false;  // puente sin /autocad/mover: se esconde sin ruido
      else $('#ac-msg').textContent = 'AutoCAD no recibió el movimiento: ' + err.message;
    }
    actualizarAc();
  }
  async function traerDeAutocad() {
    const u = AC.ultimo;
    if (!u || !D.vits[u.vit] || !D.lotes[u.lote]) return;
    S.vit = u.vit; S.reg = REG.includes(u.regimen) ? u.regimen : 'general';
    pintarVits();
    await elegirLote(u.lote);
    if (u.posicion && VIVO) await verificarEn(u.posicion, 'Trayendo la posición de AutoCAD…');
  }
  async function copiar() {
    const inp = $('#ac-url');
    try { await navigator.clipboard.writeText(inp.value); }
    catch (e) { inp.select(); try { document.execCommand('copy'); } catch (e2) { /* sin portapapeles */ } }
    $('#ac-msg').textContent = 'Enlace copiado.';
  }

  // ------------------------------------------------------------------ licitación (pasa a la API)
  async function pintarLicitacion() {
    const el = $('#licitacion');
    if (!LIC) return;
    el.hidden = false;
    if (!VIVO) { el.textContent = `Licitación ${LIC}: sus precios y su región se ven al abrir esta página desde la API.`; return; }
    el.textContent = `Licitación ${LIC}: cargando…`;
    try {
      const q = new URLSearchParams({licitacion: LIC, vit: S.vit});
      if (PRESET) q.set('preset', PRESET);
      const r = await api('/inicio?' + q);
      const li = r.licitacion || {};
      el.innerHTML = `<b>Licitación</b> ${esc(li.nombre || LIC)}${li.obra ? ' · ' + esc(li.obra) : ''}${li.region_nombre ? ' · región ' + esc(li.region_nombre) : ''}${li.comuna ? ' · ' + esc(li.comuna) : ''}` +
        `${li.preset ? ' · pesos «' + esc(li.preset) + '»' : ''}${r.lotes && r.lotes.mensaje ? ' — ' + esc(r.lotes.mensaje) : ''}`;
      el.title = el.textContent;
    } catch (err) { el.textContent = `Licitación ${LIC}: no se pudo leer (${err.message}).`; }
  }

  // ------------------------------------------------------------------ URL y selección
  function pintarUrl() {
    try {
      const u = new URL(location.href);
      u.searchParams.set('vit', S.vit);
      if (S.lote) u.searchParams.set('lote', S.lote);
      u.searchParams.set('regimen', S.reg);
      history.replaceState(null, '', u);
    } catch (e) { /* file:// en algunos navegadores */ }
  }
  async function elegirLote(id) {
    S.lote = id; S.pos = null; S.zoom = null; casaPrevia = null;
    S.res = embebido(S.vit, id);
    pintarLotes();
    pintarDetalle();
    pintarUrl();
    if (LIC && VIVO) await verificarEn(null, 'Con los precios de la licitación…');
  }
  function elegirVit(id) {
    S.vit = id;
    if (S.lote && !enDemo(id, S.lote)) S.lote = D.orden_lotes.find(l => enDemo(id, l)) || S.lote;
    pintarVits();
    pintarLotes();
    if (S.lote) elegirLote(S.lote); else pintarUrl();
    actualizarAc();
  }

  // ------------------------------------------------------------------ eventos
  document.addEventListener('toggle', ev => { if (ev.target.classList && ev.target.classList.contains('nota-sitio')) S.notaAbierta = ev.target.open; }, true);
  document.addEventListener('click', ev => {
    const t = ev.target.closest('button, a');
    if (!t) return;
    if (t.dataset.vit) elegirVit(t.dataset.vit);
    else if (t.dataset.lote) { elegirLote(t.dataset.lote); if (matchMedia('(max-width: 899px)').matches) $('#det').scrollIntoView({block: 'start'}); }
    else if (t.dataset.reg) { S.reg = t.dataset.reg; pintarDetalle(); pintarUrl(); }
    else if (t.dataset.vista) { S.vista = t.dataset.vista; pintarDetalle(); }
    else if (t.id === 'zoom-in' || t.id === 'zoom-out') {
      S.zoom = t.id === 'zoom-in' ? 'sitio' : 'casa'; pintarVista(false);
    }
    else if (t.dataset.paso) elegirPaso(Number(t.dataset.paso), false);
    else if (t.id === 'f-reales') { t.setAttribute('aria-pressed', String(t.getAttribute('aria-pressed') !== 'true')); pintarLotes(); }
    else if (t.dataset.dir) mover(t.dataset.dir);
    else if (t.dataset.giro) girar(Number(t.dataset.giro));
    else if (t.id === 'mejor') mejor();
    else if (t.id === 'auto') volverAuto();
    else if (t.id === 'ac-abrir') abrirEnAutocad();
    else if (t.id === 'ac-copiar') copiar();
    else if (t.id === 'ac-traer') traerDeAutocad();
  });
  // «Reiniciar demo»: cuando quedaron pedidos cruzados (dos pestañas, dos personas, un clic de más). El puente descarta
  // lo que esperaba, suelta AutoCAD y olvida lo último; la página vuelve a abrirse limpia (conserva ?demo=1 y la
  // licitación). Sin puente, o con uno anterior que no lo sabe hacer, igual se limpia la página.
  async function reiniciarDemo() {
    const b = $('#reiniciar');
    b.disabled = true; b.textContent = 'Reiniciando…';
    clearTimeout(AC.reloj);
    if (AC.on) { try { await Puente.reiniciar(); } catch (e) { /* puente anterior o apagado: se limpia la página */ } }
    const u = new URL(location.href), q = new URLSearchParams();
    for (const k of ['demo', 'reales', 'licitacion', 'preset', 'puente', 'volver']) if (u.searchParams.get(k)) q.set(k, u.searchParams.get(k));
    location.assign(u.pathname + (String(q) ? '?' + q : ''));
  }
  $('#reiniciar').addEventListener('click', reiniciarDemo);
  const pedirPuente = () => { if ($('#puente').getAttribute('role') === 'button') revisarPuente(true); };
  $('#puente').addEventListener('click', pedirPuente);
  $('#puente').addEventListener('keydown', ev => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); pedirPuente(); } });
  function elegirPaso(p, foco) {
    S.paso = p;
    document.querySelectorAll('#paso [data-paso]').forEach(b => {
      const si = Number(b.dataset.paso) === p;
      b.setAttribute('aria-checked', String(si)); b.tabIndex = si ? 0 : -1;
      if (si && foco) b.focus();
    });
  }
  document.addEventListener('keydown', ev => {
    const b = ev.target.closest && ev.target.closest('#paso [data-paso]');
    if (!b || !['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', 'Home', 'End'].includes(ev.key)) return;
    ev.preventDefault();
    const ps = [...document.querySelectorAll('#paso [data-paso]')].map(x => Number(x.dataset.paso)), i = ps.indexOf(S.paso);
    const j = ev.key === 'Home' ? 0 : ev.key === 'End' ? ps.length - 1 : ['ArrowLeft', 'ArrowUp'].includes(ev.key) ? Math.max(0, i - 1) : Math.min(ps.length - 1, i + 1);
    elegirPaso(ps[j], true);
  });
  if ($('#buscar')) $('#buscar').addEventListener('input', pintarLotes);
  $('#a-galeria').href = D.galeria;
  $('#a-recorrido').href = D.recorrido;
  {
    // ?volver= solo si es una ruta de este mismo sitio («/…», nunca «//otro» ni «/\otro»); si no, «Tus obras»
    const v = Q.get('volver'), local = !!v && /^\/(?![\/\\])/.test(v) && !/[\u0000-\u001f]/.test(v);
    const a = $('#a-volver');
    a.href = local ? v : '/';
    a.textContent = local ? '← Volver' : '← Tus obras';
    a.hidden = !VIVO;
    $('#a-marca').href = VIVO ? '/' : D.galeria;
  }

  // ------------------------------------------------------------------ inicio
  // ?demo=1 (y &reales=1): los cruces con todos sus datos vienen en la página (D.demo), sin esperar a la API
  if (Q.get('demo') === '1' && D.demo) {
    const m = {};
    for (const [v, ls] of Object.entries(D.demo)) {
      const q = ls.filter(l => D.lotes[l] && !(Q.get('reales') === '1' && D.lotes[l].ficticio));
      if (D.vits[v] && q.length) m[v] = new Set(q);
    }
    if (Object.keys(m).length) {
      DEMO = m;
      if (!DEMO[S.vit]) S.vit = D.orden_vits.find(id => DEMO[id]);
      if (S.lote && !enDemo(S.vit, S.lote)) S.lote = null;
      S.reg = 'general';
    }
  }
  {

    pintarVits();
    pintarFiltros();
    const primero = S.lote || D.orden_lotes.find(id => {
      const r = D.res[S.vit + '|' + id];
      return enDemo(S.vit, id) && r && D.lotes[id].origen.tipo === 'real_minvu' && ['cabe', 'cabe_con_complementos'].includes(r.g.v);
    }) || D.orden_lotes.find(id => enDemo(S.vit, id)) || D.orden_lotes[0];
    elegirLote(primero);
  }
  pintarLicitacion();
  revisarPuente();
  window.NBMatch = {estado: () => ({vit: S.vit, lote: S.lote, regimen: S.reg, pos: S.pos, veredictos: S.res && {general: S.res.g.v, art_6_2_9: S.res.a.v}, puente: {on: AC.on, abrir: AC.abrir, mover: AC.moverOk}}), Puente};
})();
