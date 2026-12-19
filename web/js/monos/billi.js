/* Billi en 3D. Este archivo es solo de Billi: medidas arriba, forma en construir(ctx).
   ctx trae three, el color y las piezas compartidas, patas incluidas (ver web/js/monos3d.js, «ctx»).
   Devuelve un THREE.Group con el frente hacia +z y arriba +y, de unas 2 unidades de alto con las patas;
   monos3d lo centra, lo encuadra, le pone sombra y lo anima (patas incluidas). */

/* Billi: una boleta de papel. Tira que cuelga de su rollo, levemente curvada, con corte en zigzag de
   puntas redondeadas abajo. En modo 'papel' (el elegido): papel claro con canto verde, encabezado verde
   impreso donde va la cara y rollo con el reverso verde; impreso en verde: dos ítems con su precio,
   separador punteado y el total con un «$».
   Las patas salen de la 2.ª y 4.ª punta del zigzag, como si la boleta caminara sobre sus puntas. */
export const MEDIDAS = {
  cuerpo: 'papel',                         // 'verde': papel del color del personaje · 'papel': papel claro con tinta verde
  papel: { tinte: 0.03, canto: 0, dorso: 0.1 },   // modo 'papel': tinte = cuánto verde lleva el papel (0 = PAPEL);
                                           // canto y dorso: oscurecido del verde en el borde y la cara de atrás
  encabezado: { y: 0.6, alto: 0.64, margen: 0.07, r: 0.08, grosor: 0.012 },   // franja verde impresa bajo el rollo (y: su borde de arriba)
  ancho: 1.26, alto: 1.58, grosor: 0.12, bisel: 0.03, curva: 0.13,
  dientes: 5, diente: 0.15,                // corte de abajo: cantidad y alto de cada diente
  redondeo: { punta: 0.04, valle: 0.025 }, // radio de las puntas y los valles del zigzag (juguete: sin filos)
  rollo: { r: 0.23, sobra: 0.07, z: -0.03, nucleo: 0.34, vuelta: [0.58, 0.7] },   // sobra: asoma a cada lado; nucleo y vuelta: fracciones del radio
  impreso: { ancho: 0.74 },                // ancho de la columna impresa, centrada
  items: [                                 // ítems: y (desde el centro), largo del detalle (izq.) y del precio (der.)
    { y: -0.13, detalle: 0.36, precio: 0.17 },
    { y: -0.245, detalle: 0.26, precio: 0.17 }
  ],
  linea: 0.068,                            // grosor de una línea impresa normal
  puntos: { y: -0.35, n: 7 },              // separador punteado antes del total (a lo ancho del impreso)
  total: { y: -0.515, etiqueta: 0.2, monto: 0.27, grueso: 0.105, signo: 0.18, trazo: 0.044, aire: 0.035 },
  // etiqueta: «TOTAL» a la izq.; a la der. «$» + monto grueso; signo: alto del «$»; trazo: grosor de su línea; aire: entre «$» y monto
  cara: { y: 0.37, sep: 0.25, r: 0.165, bocaY: 0.13 },
  patas: { sep: 0.252, largo: 0.36, alto: 0.04 }   // sep: bajo la 2.ª y 4.ª punta (= ancho/5); alto: cuánto suben dentro del papel
};

export function construir(ctx) {
  const { THREE, color } = ctx, { PAPEL } = ctx.colores;
  const M = MEDIDAS, g = new THREE.Group(), w = M.ancho, h = M.alto, k = M.curva;
  const verde = M.cuerpo === 'verde';
  const papel = ctx.mat(verde ? color : mezclar(PAPEL, color, M.papel.tinte));
  const tinta = ctx.mat(verde ? ctx.oscuro(color, 0.68) : color);
  const rolloMat = ctx.mat(verde ? ctx.oscuro(color, 0.12) : color);   // por fuera del rollo se ve el reverso
  const canto = verde ? papel : ctx.mat(ctx.oscuro(color, M.papel.canto));
  const dorso = verde ? papel : ctx.mat(ctx.oscuro(color, M.papel.dorso));

  // Tira de papel: arriba recta (entra al rollo), abajo en zigzag con puntas y valles redondeados.
  // Materiales: 0 frente, 1 canto (bisel incluido), 2 dorso.
  const x = -w / 2, y = -h / 2, D = M.diente, R0 = M.redondeo;
  const pts = [[x, y + h, 0], [x, y + D, R0.valle]];
  for (let i = 0; i < M.dientes; i++) {
    pts.push([x + (i + 0.5) * w / M.dientes, y, R0.punta]);
    pts.push([x + (i + 1) * w / M.dientes, y + D, R0.valle]);
  }
  pts.push([x + w, y + h, 0]);
  const tira = ctx.extruir(poligonoRedondo(THREE, pts), M.grosor, M.bisel, 3);
  g.add(ctx.malla(ctx.doblar(subdividir(THREE, tira), k), [papel, canto, dorso]));

  // Encabezado: franja verde impresa arriba del papel, bajo el rollo (solo en modo papel).
  const z0 = M.grosor / 2, E = M.encabezado;
  let zCara = z0;
  if (!verde) {
    const fr = ctx.extruir(ctx.rectRedondo(w - 2 * E.margen, E.alto, E.r), E.grosor, 0, 1);
    fr.translate(0, E.y - E.alto / 2, z0);
    g.add(ctx.malla(ctx.doblar(subdividir(THREE, fr, 0.05, false), k), tinta));
    zCara = z0 + E.grosor / 2;   // la cara va sobre la franja
  }

  // Rollo arriba: cilindro a lo ancho, tapas con la espiral sugerida (anillo + núcleo).
  const R = M.rollo.r, L = w + 2 * M.rollo.sobra;
  const cil = new THREE.CylinderGeometry(R, R, L, 40, 16, false);
  cil.rotateZ(Math.PI / 2); cil.translate(0, h / 2, M.rollo.z);
  const tapa = ctx.mat(ctx.oscuro(PAPEL, 0.06));   // canto del rollo: papel enrollado, claro
  g.add(ctx.malla(ctx.doblar(cil, k), [rolloMat, tapa, tapa]));
  for (const lado of [-1, 1]) {
    const nuc = new THREE.CircleGeometry(R * M.rollo.nucleo, 24);
    nuc.rotateY(lado * Math.PI / 2); nuc.translate(lado * (L / 2 + 0.002), h / 2, M.rollo.z);
    g.add(ctx.malla(ctx.doblar(nuc, k), ctx.plano(ctx.oscuro(color, 0.7))));
    const [a, b] = M.rollo.vuelta;   // una vuelta del papel marcada en el canto
    const ani = new THREE.RingGeometry(R * a, R * b, 32);
    ani.rotateY(lado * Math.PI / 2); ani.translate(lado * (L / 2 + 0.002), h / 2, M.rollo.z);
    g.add(ctx.malla(ctx.doblar(ani, k), ctx.plano(color)));
  }

  // Impreso: relieves gordos y aplastados apoyados en la cara frontal (curvados con el papel).
  const A = M.impreso.ancho, izq = -A / 2, der = A / 2;
  const relieve = geo => { geo.scale(1, 1, 0.45); geo.translate(0, 0, z0); g.add(ctx.malla(ctx.doblar(geo, k), tinta)); };
  const pildora = (largo, grueso, px, py) => {
    const geo = new THREE.CapsuleGeometry(grueso / 2, Math.max(0.001, largo - grueso), 6, 12, 10);
    geo.rotateZ(Math.PI / 2); geo.translate(px, py, 0); relieve(geo);
  };
  for (const it of M.items) {
    pildora(it.detalle, M.linea, izq + it.detalle / 2, it.y);
    pildora(it.precio, M.linea, der - it.precio / 2, it.y);
  }
  const P = M.puntos, paso = A / (P.n - 1);
  for (let i = 0; i < P.n; i++) {
    const d = new THREE.SphereGeometry(M.linea * 0.5, 12, 8);
    d.translate(izq + i * paso, P.y, 0); relieve(d);
  }
  const T = M.total;
  pildora(T.etiqueta, M.linea, izq + T.etiqueta / 2, T.y);
  pildora(T.monto, T.grueso, der - T.monto / 2, T.y);
  pesos(THREE, T.signo, T.trazo, der - T.monto - T.aire - T.signo * 0.2 - T.trazo / 2, T.y).forEach(relieve);

  ctx.cara(g, { ...M.cara, z: zCara });
  const { alto, ...patas } = M.patas;
  ctx.patas(g, { ...patas, y: -h / 2 + alto, z: -k * patas.sep ** 2 });
  return g;
}

/* Contorno cerrado desde puntos [x, y, radio]: cada esquina con radio > 0 se redondea con una curva. */
function poligonoRedondo(THREE, pts) {
  const s = new THREE.Shape(), n = pts.length, V = (a, b) => new THREE.Vector2(a, b);
  const esq = pts.map(([px, py, r], i) => {
    const p = V(px, py), a = V(...pts[(i - 1 + n) % n]), b = V(...pts[(i + 1) % n]);
    if (!r) return { p };
    const da = a.clone().sub(p), db = b.clone().sub(p);
    const t = Math.min(r, da.length() / 2, db.length() / 2);
    return { p, ent: p.clone().add(da.setLength(t)), sal: p.clone().add(db.setLength(t)) };
  });
  esq.forEach((e, i) => {
    const ini = e.ent || e.p;
    i ? s.lineTo(ini.x, ini.y) : s.moveTo(ini.x, ini.y);
    if (e.ent) s.quadraticCurveTo(e.p.x, e.p.y, e.sal.x, e.sal.y);
  });
  s.closePath();
  return s;
}

/* Signo «$» de alto `alto` centrado en (cx, cy), en el plano z = 0: una S de tubo con puntas redondas
   y una barra vertical que la cruza. Devuelve geometrías sueltas (sin material). */
function pesos(THREE, alto, trazo, cx, cy) {
  const rx = alto * 0.2, ry = alto * 0.25 - trazo * 0.25, P = [];
  const arco = (oy, a0, a1) => {
    for (let i = 0; i <= 16; i++) {
      const t = a0 + (a1 - a0) * i / 16;
      P.push(new THREE.Vector3(cx + rx * Math.cos(t), cy + oy + ry * Math.sin(t), 0));
    }
  };
  const g = Math.PI / 180;
  arco(ry, 25 * g, 270 * g);        // panza de arriba: de la punta derecha, por la izquierda, al centro
  P.pop();
  arco(-ry, 90 * g, -155 * g);      // panza de abajo: del centro, por la derecha, a la punta izquierda
  const geos = [new THREE.TubeGeometry(new THREE.CatmullRomCurve3(P), 64, trazo / 2, 10, false)];
  for (const q of [P[0], P[P.length - 1]]) {
    const b = new THREE.SphereGeometry(trazo / 2, 12, 8); b.translate(q.x, q.y, 0); geos.push(b);
  }
  const barra = new THREE.CapsuleGeometry(trazo * 0.42, alto * 1.05, 6, 10, 4);
  barra.translate(cx, cy, 0); geos.push(barra);
  return geos;
}

/* Mezcla lineal de dos colores '#rrggbb' (f = 0 → a, f = 1 → b). */
function mezclar(a, b, f) {
  const c = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
  const A = c(a), B = c(b);
  return '#' + A.map((v, i) => Math.round(v + (B[i] - v) * f).toString(16).padStart(2, '0')).join('');
}

/* La extrusión deja caras largas sin vértices intermedios y doblar() no puede curvarlas:
   se parten los triángulos largos en x hasta que ninguna arista horizontal pase de `max`.
   Con grupos = true conserva los materiales de la extrusión y separa las tapas:
   0 = tapa del frente (+z), 1 = canto y bisel, 2 = tapa de atrás. */
function subdividir(THREE, geo, max = 0.08, grupos = true) {
  geo = geo.index ? geo.toNonIndexed() : geo;   // toNonIndexed conserva los grupos
  const gs = grupos ? geo.groups : [];
  const p = geo.attributes.position, n = geo.attributes.normal, uv = geo.attributes.uv;
  const cubos = [[], [], []].map(() => ({ P: [], N: [], U: [] }));
  let C = cubos[0];
  const v = (a, i) => [a.getX(i), a.getY(i), a.getZ(i)];
  const mix = (A, B, t) => A.map((c, j) => c + (B[j] - c) * t);
  const tri = (a, b, c) => {
    const l = [[a, b], [b, c], [c, a]].map(([A, B]) => Math.hypot(A.p[0] - B.p[0], A.p[1] - B.p[1], A.p[2] - B.p[2]));
    const m = Math.max(...l), j = l.indexOf(m);
    if (m <= max) { for (const q of [a, b, c]) { C.P.push(...q.p); C.N.push(...q.n); C.U.push(...q.u); } return; }
    const [A, B, D] = j === 0 ? [a, b, c] : j === 1 ? [b, c, a] : [c, a, b];
    const M = { p: mix(A.p, B.p, 0.5), n: mix(A.n, B.n, 0.5), u: mix(A.u, B.u, 0.5) };
    tri(A, M, D); tri(M, B, D);
  };
  for (let i = 0; i < p.count; i += 3) {
    const q = [i, i + 1, i + 2].map(t => ({ p: v(p, t), n: v(n, t), u: uv ? [uv.getX(t), uv.getY(t)] : [0, 0] }));
    let m = 0;
    if (gs.length) {
      const gr = gs.find(G => i >= G.start && i < G.start + G.count);
      m = gr ? gr.materialIndex : 0;
      if (m === 0 && q[0].n[2] + q[1].n[2] + q[2].n[2] < 0) m = 2;
    }
    C = cubos[m];
    tri(...q);
  }
  const out = new THREE.BufferGeometry();
  let ini = 0;
  cubos.forEach((c, m) => {
    const cnt = c.P.length / 3;
    if (cnt && gs.length) out.addGroup(ini, cnt, m);
    ini += cnt;
  });
  const P = cubos.flatMap(c => c.P), N = cubos.flatMap(c => c.N), U = cubos.flatMap(c => c.U);
  out.setAttribute('position', new THREE.Float32BufferAttribute(P, 3));
  out.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3));
  out.setAttribute('uv', new THREE.Float32BufferAttribute(U, 2));
  geo.dispose();
  return out;
}
