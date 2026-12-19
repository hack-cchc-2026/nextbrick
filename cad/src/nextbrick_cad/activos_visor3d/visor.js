/* Visor 3D de NextBrick: el edificio levantado desde los planos, con su material por pieza.
   Lee el modelo y la comparación con el presupuesto del <script id="datos"> y usa three (cargado por la página).
   Sin dependencias fuera de three: la cámara (girar, acercar, desplazar) está escrita aquí. */

const D = JSON.parse(document.getElementById('datos').textContent);
const M = D.modelo, C = D.comparacion;
const $ = (s) => document.querySelector(s);
const nf = (v, d = 0) => Number(v).toLocaleString('es-CL', { minimumFractionDigits: d, maximumFractionDigits: d });
const UN = { m3: 'm³', m2: 'm²', m: 'm', un: 'un' };
const TIPO = { muro_perimetral: 'Muro perimetral', muro_interior: 'Muro interior', losa: 'Losa', tabique: 'Tabique',
  ventana: 'Ventana', puerta: 'Puerta', piso: 'Piso', baranda: 'Baranda', nucleo: 'Shaft o ascensor', peldano: 'Peldaño',
  tuberia: 'Tubería', vertical: 'Vertical del shaft', artefacto: 'Artefacto', luminaria: 'Centro de luz',
  enchufe: 'Enchufe', tablero: 'Tablero', estacionamiento: 'Estacionamiento o bodega' };

export function iniciar(THREE) {
  const lienzo = $('#lienzo');
  const renderer = new THREE.WebGLRenderer({ canvas: lienzo, antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  const escena = new THREE.Scene();
  escena.background = new THREE.Color('#14171B');
  escena.add(new THREE.HemisphereLight('#FFFFFF', '#3A3F46', 1.15));
  const sol = new THREE.DirectionalLight('#FFF4E0', 1.5); sol.position.set(-40, 80, 60); escena.add(sol);
  const sol2 = new THREE.DirectionalLight('#C8D8FF', 0.5); sol2.position.set(60, 30, -40); escena.add(sol2);

  const caja = M.caja;
  const cx = (caja.x0 + caja.x1) / 2, cy = (caja.y0 + caja.y1) / 2;
  const ancho = caja.x1 - caja.x0, fondo = caja.y1 - caja.y0, alto = caja.z1 - caja.z0;
  const radio = Math.hypot(ancho, fondo, alto) / 2;
  // el modelo usa x, y en planta y z hacia arriba; three usa y hacia arriba
  const P = (x, y, z) => [x - cx, z, -(y - cy)];

  /* ---------- geometría ---------- */
  function prisma(pts, z0, z1, pos, idx) {
    const n = pts.length, base = pos.length / 3;
    const horario = pts.reduce((s, p, i) => s + p[0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * p[1], 0) < 0;
    const c = horario ? pts.slice().reverse() : pts;
    const tri = THREE.ShapeUtils.triangulateShape(c.map((p) => new THREE.Vector2(p[0], p[1])), []);
    for (const p of c) pos.push(...P(p[0], p[1], z1));
    for (const p of c) pos.push(...P(p[0], p[1], z0));
    for (const t of tri) { idx.push(base + t[0], base + t[1], base + t[2]); idx.push(base + n + t[0], base + n + t[2], base + n + t[1]); }
    for (let i = 0; i < n; i++) {
      const j = (i + 1) % n, b = pos.length / 3;
      pos.push(...P(c[i][0], c[i][1], z0), ...P(c[j][0], c[j][1], z0), ...P(c[j][0], c[j][1], z1), ...P(c[i][0], c[i][1], z1));
      idx.push(b, b + 1, b + 2, b, b + 2, b + 3);
    }
  }
  function circulo(x, y, r, lados = 10) {
    return Array.from({ length: lados }, (_, i) => [x + r * Math.cos(i / lados * 2 * Math.PI), y + r * Math.sin(i / lados * 2 * Math.PI)]);
  }
  function tubo(pts, d, pos, idx) {
    for (let i = 0; i + 1 < pts.length; i++) {
      const [a, b] = [pts[i], pts[i + 1]];
      const dx = b[0] - a[0], dy = b[1] - a[1], dz = b[2] - a[2];
      if (Math.abs(dz) > Math.hypot(dx, dy)) { prisma(circulo(a[0], a[1], d / 2, 8), Math.min(a[2], b[2]), Math.max(a[2], b[2]), pos, idx); continue; }
      const l = Math.hypot(dx, dy) || 1, nx = -dy / l * d / 2, ny = dx / l * d / 2;
      prisma([[a[0] + nx, a[1] + ny], [b[0] + nx, b[1] + ny], [b[0] - nx, b[1] - ny], [a[0] - nx, a[1] - ny]], a[2] - d / 2, a[2] + d / 2, pos, idx);
    }
  }
  function agregar(pz, pos, idx) {
    if (pz.forma === 'prisma') prisma(pz.puntos, pz.z0, pz.z1, pos, idx);
    else if (pz.forma === 'tubo') tubo(pz.puntos, pz.diametro, pos, idx);
    else prisma(circulo(pz.centro[0], pz.centro[1], pz.radio), pz.z0, pz.z1, pos, idx);
  }
  /* Una malla por material: todas sus piezas juntas, y de qué pieza es cada triángulo (para el rótulo al pasar el mouse). */
  function geometrias(piezas) {
    const porMat = new Map();
    for (const pz of piezas) {
      if (!porMat.has(pz.material)) porMat.set(pz.material, { pos: [], idx: [], rangos: [] });
      const g = porMat.get(pz.material);
      g.rangos.push([g.idx.length / 3, pz]);
      agregar(pz, g.pos, g.idx);
    }
    const res = new Map();
    for (const [mat, g] of porMat) {
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.Float32BufferAttribute(g.pos, 3));
      geo.setIndex(g.idx);
      const plana = geo.toNonIndexed(); plana.computeVertexNormals();
      plana.userData.rangos = g.rangos;
      res.set(mat, plana);
    }
    return res;
  }

  const MAT = new Map(M.materiales.map((m) => [m.id, m]));
  const materiales = new Map();
  for (const m of M.materiales) {
    const op = m.opacidad ?? 1;
    materiales.set(m.id, new THREE.MeshLambertMaterial({ color: m.color, transparent: op < 1, opacity: op, depthWrite: op >= 1,
      side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1 }));
  }
  const tinta = new THREE.LineBasicMaterial({ color: '#14171B', transparent: true, opacity: 0.55 });
  const CON_ARISTAS = new Set(['hormigon_muros', 'hormigon_losas', 'radier', 'tabique', 'vidrio', 'nucleo']);

  const mallas = [];       // todas, para el rayo del mouse
  const porMaterial = new Map();
  function colgar(grupo, geos, nivel) {
    for (const [mat, geo] of geos) {
      const malla = new THREE.Mesh(geo, materiales.get(mat));
      malla.userData = { material: mat, nivel };
      grupo.add(malla); mallas.push(malla);
      if (!porMaterial.has(mat)) porMaterial.set(mat, []);
      porMaterial.get(mat).push(malla);
      if (CON_ARISTAS.has(mat)) {
        const ar = new THREE.LineSegments(new THREE.EdgesGeometry(geo, 30), tinta);
        ar.userData.arista = true; malla.add(ar);
      }
    }
  }
  const geoPlanta = {};
  for (const [nombre, piezas] of Object.entries(M.plantas)) geoPlanta[nombre] = geometrias(piezas);
  const niveles = M.niveles.map((n, i) => {
    const g = new THREE.Group();
    const dentro = new THREE.Group();
    dentro.position.set(n.dx, 0, -n.dy);
    colgar(dentro, geoPlanta[n.planta], n);
    colgar(dentro, geometrias([n.losa]), n);
    g.add(dentro); escena.add(g);
    return { n, g, i };
  });
  const techo = new THREE.Group();
  colgar(techo, geometrias(M.sueltas), null); escena.add(techo);

  // terreno: una placa bajo el ±0,00 con una grilla, para que el edificio no flote
  const suelo = new THREE.Mesh(new THREE.PlaneGeometry(Math.max(radio * 5, M.entorno ? 600 : 0), Math.max(radio * 5, M.entorno ? 600 : 0)),
    new THREE.MeshBasicMaterial({ color: '#1B1F24', transparent: true, opacity: caja.z0 < 0 ? 0.55 : 1, side: THREE.DoubleSide, depthWrite: false }));
  suelo.rotation.x = -Math.PI / 2; suelo.position.y = -0.03; escena.add(suelo);
  const grilla = new THREE.GridHelper(Math.ceil(radio * 5 / 10) * 10, Math.ceil(radio * 5 / 10) * 2, '#3A4048', '#262B31');
  grilla.position.y = -0.02; escena.add(grilla);

  /* ---------- entorno: el terreno y, si está, el barrio de OpenStreetMap (no entra en el rayo del mouse) ---------- */
  const entorno = new THREE.Group(); escena.add(entorno);
  const E = M.entorno;
  if (E) {
    const plano = (color, op = 1) => new THREE.MeshLambertMaterial({ color, transparent: op < 1, opacity: op, side: THREE.DoubleSide });
    const malla = (lista, z0, z1, mat, aristas) => {
      const pos = [], idx = [];
      for (const pts of lista) if (pts.length >= 3) prisma(pts, z0, z1, pos, idx);
      if (!idx.length) return;
      let geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); geo.setIndex(idx);
      geo = geo.toNonIndexed(); geo.computeVertexNormals();
      const m = new THREE.Mesh(geo, mat); entorno.add(m);
      if (aristas) m.add(new THREE.LineSegments(new THREE.EdgesGeometry(geo, 30), new THREE.LineBasicMaterial({ color: '#0E1114', transparent: true, opacity: 0.5 })));
    };
    const franja = (pts, w) => {
      const res = [];
      for (let i = 0; i + 1 < pts.length; i++) {
        const [a, b] = [pts[i], pts[i + 1]], l = Math.hypot(b[0] - a[0], b[1] - a[1]);
        if (l < 0.05) continue;
        const nx = -(b[1] - a[1]) / l * w / 2, ny = (b[0] - a[0]) / l * w / 2, ex = (b[0] - a[0]) / l * w / 2, ey = (b[1] - a[1]) / l * w / 2;
        res.push([[a[0] - ex + nx, a[1] - ey + ny], [b[0] + ex + nx, b[1] + ey + ny], [b[0] + ex - nx, b[1] + ey - ny], [a[0] - ex - nx, a[1] - ey - ny]]);
      }
      return res;
    };
    // con subterráneo, el terreno es una lámina translúcida para verlo debajo
    malla([E.terreno.puntos], 0.0, 0.06, plano('#5E7B4E', caja.z0 < 0 ? 0.45 : 1), true);
    malla(E.verdes.map((v) => v.puntos), 0.0, 0.02, plano('#3F5A3C'));
    malla(E.agua.map((v) => v.puntos), 0.0, 0.03, plano('#2F5F85'));
    malla(E.calles.flatMap((c) => franja(c.puntos, c.ancho)), 0.0, 0.05, plano('#4B525C'));
    for (const e of E.edificios) malla([e.puntos], 0, e.alto, plano('#B9B4AA', 0.92), true);
    // nombres de calle: una etiqueta por nombre, en el tramo más largo
    const mejor = new Map();
    for (const c of E.calles) {
      if (!c.nombre) continue;
      for (let i = 0; i + 1 < c.puntos.length; i++) {
        const [a, b] = [c.puntos[i], c.puntos[i + 1]], l = Math.hypot(b[0] - a[0], b[1] - a[1]);
        if (!mejor.has(c.nombre) || mejor.get(c.nombre).l < l) mejor.set(c.nombre, { l, a, b });
      }
    }
    for (const [nombre, { a, b }] of mejor) {
      const lz = document.createElement('canvas'); lz.width = 512; lz.height = 64;
      const g = lz.getContext('2d'); g.font = '600 34px system-ui, sans-serif'; g.fillStyle = '#E8EAED'; g.textAlign = 'center'; g.textBaseline = 'middle';
      g.fillText(nombre, 256, 32, 500);
      const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(lz), depthTest: true, transparent: true }));
      sp.scale.set(26, 3.25, 1); sp.position.set(...P((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 1.5)); sp.renderOrder = 5; entorno.add(sp);
    }
    const hay = E.calles.length + E.edificios.length > 0;
    $('#notaEntorno').textContent = (hay ? `Entorno: ${E.licencia}. ` : '') + E.nota;
    $('#filaEntorno').style.display = '';
    $('#cEntorno').addEventListener('change', (e) => { entorno.visible = e.target.checked; });
  }

  /* ---------- cámara ---------- */
  const persp = new THREE.PerspectiveCamera(38, 1, 0.1, Math.max(radio * 40, 1500));
  const orto = new THREE.OrthographicCamera(-1, 1, 1, -1, -radio * 20, radio * 20);
  let camara = persp;
  const vista = { az: -0.62, el: 0.42, dist: radio * (window.innerWidth > 1100 ? 4.2 : 3.2), ox: 0, oy: alto / 2 + caja.z0, oz: 0, zoom2d: 1, px: 0, pz: 0 };
  let modo = '3d';
  function encuadrar() {
    const w = window.innerWidth, h = window.innerHeight;
    renderer.setSize(w, h, false);
    persp.aspect = w / h; persp.updateProjectionMatrix();
    const libre = Math.max(w - (w > 1100 ? 780 : w > 720 ? 370 : 0), 240);  // lo que dejan libre los paneles
    const mitad = Math.max(ancho * 0.54 * w / libre, fondo * 0.6 * (w / h), 8) / vista.zoom2d;
    orto.left = -mitad; orto.right = mitad; orto.top = mitad * h / w; orto.bottom = -mitad * h / w; orto.updateProjectionMatrix();
  }
  function colocar() {
    if (modo === '3d') {
      const ce = Math.cos(vista.el);
      persp.position.set(vista.ox + vista.dist * ce * Math.sin(vista.az), vista.oy + vista.dist * Math.sin(vista.el), vista.oz + vista.dist * ce * Math.cos(vista.az));
      persp.lookAt(vista.ox, vista.oy, vista.oz);
    } else {
      orto.position.set(vista.px, radio * 10, vista.pz); orto.up.set(0, 0, -1); orto.lookAt(vista.px, 0, vista.pz);
    }
    pedir();
  }
  let pendiente = false;
  function pedir() { if (!pendiente) { pendiente = true; requestAnimationFrame(() => { pendiente = false; renderer.render(escena, camara); }); } }

  let arrastre = null;
  lienzo.addEventListener('pointerdown', (e) => { arrastre = { x: e.clientX, y: e.clientY, mover: e.button !== 0 || e.shiftKey }; lienzo.setPointerCapture(e.pointerId); lienzo.classList.add('arrastra'); });
  lienzo.addEventListener('pointerup', () => { arrastre = null; lienzo.classList.remove('arrastra'); });
  lienzo.addEventListener('contextmenu', (e) => e.preventDefault());
  lienzo.addEventListener('pointermove', (e) => {
    if (!arrastre) { apuntar(e); return; }
    const dx = e.clientX - arrastre.x, dy = e.clientY - arrastre.y; arrastre.x = e.clientX; arrastre.y = e.clientY;
    if (modo === '2d') {
      const k = (orto.right - orto.left) / window.innerWidth; vista.px -= dx * k; vista.pz -= dy * k;
    } else if (arrastre.mover) {
      const k = vista.dist / window.innerHeight * 0.9;
      vista.ox -= (Math.cos(vista.az) * dx) * k; vista.oz += (Math.sin(vista.az) * dx) * k; vista.oy += dy * k;
    } else {
      vista.az -= dx * 0.006; vista.el = Math.max(-0.2, Math.min(1.5, vista.el + dy * 0.005));
    }
    $('#pista').style.display = 'none'; colocar();
  });
  lienzo.addEventListener('wheel', (e) => {
    e.preventDefault(); const f = Math.exp(e.deltaY * 0.0012);
    if (modo === '2d') { vista.zoom2d = Math.max(0.4, Math.min(12, vista.zoom2d / f)); encuadrar(); }
    else vista.dist = Math.max(radio * 0.25, Math.min(radio * 12, vista.dist * f));
    colocar();
  }, { passive: false });
  window.addEventListener('resize', () => { encuadrar(); colocar(); });

  /* ---------- rótulo al pasar el mouse ---------- */
  const rayo = new THREE.Raycaster(), raton = new THREE.Vector2();
  function apuntar(e) {
    raton.set(e.clientX / window.innerWidth * 2 - 1, -(e.clientY / window.innerHeight) * 2 + 1);
    rayo.setFromCamera(raton, camara);
    const toque = rayo.intersectObjects(mallas.filter((m) => m.visible && m.parent.parent?.visible !== false && visibleArriba(m)), false)[0];
    const pista = $('#pista');
    if (!toque) { pista.style.display = 'none'; return; }
    const rangos = toque.object.geometry.userData.rangos;
    let pz = rangos[0][1];
    for (const [desde, p] of rangos) { if (desde <= toque.faceIndex) pz = p; else break; }
    const m = MAT.get(pz.material), n = toque.object.userData.nivel;
    const cant = pz.esquematico ? 'dibujado, sin cubicar' : `${nf(pz.cant, pz.cant % 1 ? 2 : 0)} ${UN[m.unidad]}`;
    pista.innerHTML = `<b>${m.nombre}</b>${TIPO[pz.tipo] || pz.tipo}${pz.rotulo ? ' · ' + pz.rotulo : ''}${pz.espesor ? ' · e=' + nf(pz.espesor * 100) + ' cm' : ''}<br>${n ? n.nombre + ' · ' : ''}${cant}`;
    pista.style.display = 'block';
    pista.style.left = Math.min(e.clientX + 14, window.innerWidth - 300) + 'px'; pista.style.top = (e.clientY + 14) + 'px';
  }
  function visibleArriba(m) { let o = m; while (o) { if (!o.visible) return false; o = o.parent; } return true; }

  /* ---------- controles ---------- */
  let hasta = niveles.length, separar = 0, piso2d = Math.max(0, niveles.findIndex((x) => x.n.tipo === 'piso'));
  const apagados = new Set();
  function aplicar() {
    niveles.forEach(({ n, g, i }) => {
      g.visible = modo === '3d' ? i < hasta : i === piso2d;
      g.position.y = n.npt + (modo === '3d' ? i * separar : 0);
    });
    techo.visible = modo === '3d' && hasta === niveles.length;
    techo.position.y = modo === '3d' ? niveles.length * separar : 0;
    for (const [mat, ms] of porMaterial) for (const m of ms) m.visible = !apagados.has(mat);
    suelo.visible = modo === '3d'; grilla.visible = modo === '3d' && !(E && E.calles.length);
    const n = niveles[modo === '3d' ? hasta - 1 : piso2d].n;
    $('#oNivel').textContent = modo === '3d' ? (hasta === niveles.length ? 'todos' : 'hasta ' + n.id) : n.nombre;
    $('#eNivel').textContent = modo === '3d' ? 'Mostrar' : 'Planta de';
    $('#rNivel').value = modo === '3d' ? hasta : piso2d + 1;
    $('#filaSeparar').style.display = modo === '3d' ? '' : 'none';
    $('#ayuda').textContent = modo === '3d'
      ? 'Arrastre para girar · rueda para acercar · Mayús + arrastre para desplazar · pase el mouse sobre una pieza'
      : 'Vista en planta de un piso · arrastre para desplazar · rueda para acercar';
    pedir();
  }
  function cambiarModo(m) {
    modo = m; camara = m === '3d' ? persp : orto;
    document.querySelectorAll('[data-modo]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.modo === m)));
    aplicar(); colocar();
  }
  document.querySelectorAll('[data-modo]').forEach((b) => b.addEventListener('click', () => cambiarModo(b.dataset.modo)));
  $('#rNivel').max = niveles.length; $('#rNivel').value = niveles.length;
  $('#rNivel').addEventListener('input', (e) => { if (modo === '3d') hasta = +e.target.value; else piso2d = +e.target.value - 1; aplicar(); });
  $('#rSeparar').addEventListener('input', (e) => {
    separar = +e.target.value; $('#oSeparar').textContent = separar ? nf(separar, 1) + ' m' : 'no';
    const extra = separar * niveles.length;   // al separar los pisos el edificio crece: la cámara lo sigue
    vista.oy = (alto + extra) / 2 + caja.z0; vista.dist = Math.hypot(ancho, fondo, alto + extra) / 2 * (window.innerWidth > 1100 ? 4.2 : 3.2);
    aplicar(); colocar();
  });
  window.addEventListener('keydown', (e) => { if (e.key === '2') cambiarModo('2d'); if (e.key === '3') cambiarModo('3d'); });

  /* ---------- lista de materiales ---------- */
  const cant = new Map(C.materiales.map((f) => [f.material, f]));
  const grupos = [...new Set(M.materiales.map((m) => m.grupo))];
  const lista = $('#materiales');
  for (const gr of grupos) {
    const ids = M.materiales.filter((m) => m.grupo === gr).map((m) => m.id);
    const cab = document.createElement('div'); cab.className = 'grupo';
    cab.innerHTML = `<h2>${gr}</h2><a>solo esto</a>`;
    cab.querySelector('a').addEventListener('click', () => {
      const solo = M.materiales.every((m) => ids.includes(m.id) !== apagados.has(m.id));
      apagados.clear(); if (!solo) for (const m of M.materiales) if (!ids.includes(m.id)) apagados.add(m.id);
      lista.querySelectorAll('input').forEach((i) => { i.checked = !apagados.has(i.value); }); aplicar();
    });
    lista.append(cab);
    for (const id of ids) {
      const m = MAT.get(id), f = cant.get(id);
      const fila = document.createElement('label'); fila.className = 'mat';
      fila.innerHTML = `<input type="checkbox" value="${id}" checked><i style="background:${m.color}"></i><span>${m.nombre}</span><b>${f ? nf(f.cantidad, f.unidad === 'un' ? 0 : 1) + ' ' + f.unidad_txt : ''}</b>`;
      fila.querySelector('input').addEventListener('change', (e) => { if (e.target.checked) apagados.delete(id); else apagados.add(id); aplicar(); });
      lista.append(fila);
    }
  }

  encuadrar(); aplicar(); colocar();
  window.nbVisor = { modo: cambiarModo, escena, mallas };
}

/* ---------- panel de la derecha: planos contra presupuesto (no necesita three) ---------- */
export function panel() {
  const p = M.proyecto, r = C.resumen;
  document.title = `${p.nombre} · 3D y materiales · Brickies by NextBrick`;
  $('#titulo').textContent = p.nombre;
  $('#subtitulo').textContent = `${p.comuna}, ${p.region} · ${p.tipologia}`;
  $('#frase').textContent = r.frase;
  const signo = (v) => (v > 0 ? '+' : v < 0 ? '−' : '') + nf(Math.abs(v), 1);
  $('#cifras').innerHTML = `
    <div class="cifra"><strong>${r.parametros_coinciden} de ${r.parametros_medidos}</strong><span>parámetros del presupuesto que el plano confirma</span></div>
    <div class="cifra"><strong class="${r.diferencia_costo_directo_uf < 0 ? 'neg' : 'pos'}">${signo(r.diferencia_costo_directo_uf)} UF</strong><span>costo directo, con las medidas del plano (${nf(Math.abs(r.diferencia_pct), 2)} %)</span></div>`;
  const U = { m3: 'm³', m2: 'm²', ml: 'm', m: 'm', un: '', kg: 'kg' };
  $('#parametros').innerHTML = '<tr><th>Parámetro</th><th>Presupuesto</th><th>Plano</th></tr>' + C.parametros
    .slice().sort((a, b) => (a.estado === 'coincide') - (b.estado === 'coincide'))
    .map((f) => `<tr class="${f.estado === 'difiere' ? 'dif' : f.estado === 'revisar' ? 'rev' : ''}" title="${f.como_se_midio}">
      <td><span class="punto ${f.estado}"></span>${f.descripcion.split('(')[0]}<small>${f.estado === 'coincide' ? '' : f.como_se_midio}</small></td>
      <td>${nf(f.presupuesto, f.presupuesto % 1 ? 2 : 0)} ${U[f.unidad] ?? ''}</td><td>${nf(f.plano, f.plano % 1 ? 2 : 0)} ${U[f.unidad] ?? ''}</td></tr>`).join('');
  $('#partidas').innerHTML = C.partidas.length ? '<tr><th>Partida</th><th>Presupuesto</th><th>Con el plano</th><th>UF</th></tr>' + C.partidas
    .map((f) => `<tr><td>${f.item} ${f.descripcion.split('(')[0]}<small class="mono">${f.criterio}</small></td>
      <td>${nf(f.cantidad_presupuesto, 1)} ${U[f.unidad] ?? f.unidad}</td><td>${nf(f.cantidad_plano, 1)}</td>
      <td class="${f.diferencia_uf < 0 ? 'neg' : 'pos'}">${signo(f.diferencia_uf)}</td></tr>`).join('') : '<tr><td>Ninguna partida cambia.</td></tr>';
  $('#supuestos').innerHTML = M.supuestos.map((s) => `<li><b>${s.que}:</b> ${s.valor}. ${s.por_que[0].toUpperCase()}${s.por_que.slice(1)}.</li>`).join('');
  $('#notaMat').textContent = C.nota_materiales;
}
