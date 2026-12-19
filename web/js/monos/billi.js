/* Billi en 3D. Este archivo es solo de Billi: medidas arriba, forma en construir(ctx).
   ctx trae three, el color y las piezas compartidas, patas incluidas (ver web/js/monos3d.js, «ctx»).
   Devuelve un THREE.Group con el frente hacia +z y arriba +y, de unas 2 unidades de alto con las patas;
   monos3d lo centra, lo encuadra, le pone sombra y lo anima (patas incluidas). */

/* Billi: un comprobante de papel. Tira que cuelga de su rollo, levemente curvada, con corte en zigzag
   abajo, líneas impresas, separador punteado y línea de total; las patas salen de dos puntas del zigzag.
   PROVISORIO en las patas: el cuerpo es el de antes; se rehace aparte. */
export const MEDIDAS = {
  cuerpo: 'verde',                         // 'verde': papel del color del personaje · 'papel': papel claro con tinta verde
  ancho: 1.15, alto: 1.6, grosor: 0.12, bisel: 0.035, curva: 0.14,
  dientes: 5, diente: 0.17,                // corte de abajo: cantidad y alto de cada diente
  rollo: { r: 0.2, sobra: 0.06, z: -0.04, nucleo: 0.34, vuelta: [0.6, 0.7] },   // sobra: asoma a cada lado; nucleo y vuelta: fracciones del radio
  lineas: [                                // impresas: y (desde el centro), ancho, x, grueso
    { y: -0.16, ancho: 0.62 },
    { y: -0.3, ancho: 0.44, x: -0.09 }
  ],
  puntos: { y: -0.44, n: 7, ancho: 0.62 }, // separador punteado antes del total
  total: { y: -0.57, etiqueta: 0.2, monto: 0.3, grueso: 0.085 },
  linea: 0.06,                             // grosor de una línea impresa normal
  cara: { y: 0.3, sep: 0.24, r: 0.16, bocaY: 0.06 },
  patas: { sep: 0.23, largo: 0.36, alto: 0.03 }   // sep: bajo la 2.ª y 4.ª punta del zigzag; alto: cuánto suben dentro del papel
};

export function construir(ctx) {
  const { THREE, color } = ctx, { PAPEL } = ctx.colores;
  const M = MEDIDAS, g = new THREE.Group(), w = M.ancho, h = M.alto, k = M.curva;
  const verde = M.cuerpo === 'verde';
  const papel = ctx.mat(verde ? color : PAPEL);
  const tinta = ctx.mat(verde ? ctx.oscuro(color, 0.68) : color);
  const rolloMat = ctx.mat(verde ? ctx.oscuro(color, 0.12) : color);

  // Tira de papel: arriba recta (entra al rollo), abajo en zigzag.
  const s = new THREE.Shape(), x = -w / 2, y = -h / 2;
  s.moveTo(x, y + M.diente);
  for (let i = 0; i < M.dientes; i++) {
    s.lineTo(x + (i + 0.5) * w / M.dientes, y);
    s.lineTo(x + (i + 1) * w / M.dientes, y + M.diente);
  }
  s.lineTo(x + w, y + h); s.lineTo(x, y + h); s.lineTo(x, y + M.diente);
  const tira = ctx.extruir(s, M.grosor, M.bisel, 3);
  g.add(ctx.malla(ctx.doblar(subdividir(THREE, tira), k), papel));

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

  // Impreso: píldoras gordas apoyadas en la cara frontal (curvadas con el papel).
  const z0 = M.grosor / 2;
  const pildora = (largo, grueso, px, py) => {
    const geo = new THREE.CapsuleGeometry(grueso / 2, Math.max(0.001, largo - grueso), 6, 12, 10);
    geo.rotateZ(Math.PI / 2); geo.scale(1, 1, 0.45); geo.translate(px, py, z0);
    g.add(ctx.malla(ctx.doblar(geo, k), tinta));
  };
  for (const Ln of M.lineas) pildora(Ln.ancho, Ln.grueso ? M.total.grueso : M.linea, Ln.x || 0, Ln.y);
  const P = M.puntos, paso = P.ancho / (P.n - 1);
  for (let i = 0; i < P.n; i++) {
    const d = new THREE.SphereGeometry(M.linea * 0.55, 12, 8);
    d.scale(1, 1, 0.45); d.translate(-P.ancho / 2 + i * paso, P.y, z0);
    g.add(ctx.malla(ctx.doblar(d, k), tinta));
  }
  const T = M.total;
  pildora(T.etiqueta, M.linea, -P.ancho / 2 + T.etiqueta / 2, T.y);
  pildora(T.monto, T.grueso, P.ancho / 2 - T.monto / 2, T.y);

  ctx.cara(g, { ...M.cara, z: z0 });
  const { alto, ...patas } = M.patas;
  ctx.patas(g, { ...patas, y: -h / 2 + alto, z: -k * patas.sep ** 2 });
  return g;
}

/* La extrusión deja caras largas sin vértices intermedios y doblar() no puede curvarlas:
   se parten los triángulos largos en x hasta que ninguna arista horizontal pase de `max`. */
function subdividir(THREE, geo, max = 0.08) {
  geo = geo.index ? geo.toNonIndexed() : geo;
  const p = geo.attributes.position, n = geo.attributes.normal, uv = geo.attributes.uv;
  const P = [], N = [], U = [];
  const v = (a, i) => [a.getX(i), a.getY(i), a.getZ(i)];
  const mix = (A, B, t) => A.map((c, j) => c + (B[j] - c) * t);
  const tri = (a, b, c) => {
    const l = [[a, b], [b, c], [c, a]].map(([A, B]) => Math.hypot(A.p[0] - B.p[0], A.p[1] - B.p[1], A.p[2] - B.p[2]));
    const m = Math.max(...l), j = l.indexOf(m);
    if (m <= max) { for (const q of [a, b, c]) { P.push(...q.p); N.push(...q.n); U.push(...q.u); } return; }
    const [A, B, C] = j === 0 ? [a, b, c] : j === 1 ? [b, c, a] : [c, a, b];
    const M = { p: mix(A.p, B.p, 0.5), n: mix(A.n, B.n, 0.5), u: mix(A.u, B.u, 0.5) };
    tri(A, M, C); tri(M, B, C);
  };
  for (let i = 0; i < p.count; i += 3) {
    const q = [i, i + 1, i + 2].map(t => ({ p: v(p, t), n: v(n, t), u: uv ? [uv.getX(t), uv.getY(t)] : [0, 0] }));
    tri(...q);
  }
  const out = new THREE.BufferGeometry();
  out.setAttribute('position', new THREE.Float32BufferAttribute(P, 3));
  out.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3));
  out.setAttribute('uv', new THREE.Float32BufferAttribute(U, 2));
  geo.dispose();
  return out;
}
