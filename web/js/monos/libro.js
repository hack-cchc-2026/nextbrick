/* Libro en 3D. Este archivo es solo de libro: medidas arriba, forma en construir(ctx).
   ctx trae three, el color y las piezas compartidas (ver web/js/monos3d.js, «ctx»).
   Devuelve un THREE.Group con el frente hacia +z y arriba +y, de unas 2 unidades de alto;
   monos3d lo centra, lo encuadra, le pone sombra y lo anima. */

/* Libro: libro de obra (de actas) cerrado y de pie, gordo. Dos tapas que sobresalen del bloque de
   hojas; lomo redondeado más oscuro que envuelve el canto izquierdo y asoma como franja en las tapas;
   esquineros oscuros en las esquinas del lado de las hojas; hojas claras con rayas por el canto y
   arriba; cinta marcapáginas que sale de entre las hojas, pasa por encima de la tapa y cuelga al frente. */
export const MEDIDAS = {
  alto: 1.78, ancho: 1.36, grosor: 0.72,               // libro completo, con tapas y lomo
  tapa: { grosor: 0.085, radio: 0.12, bisel: 0.03 },   // radio: esquinas del lado de las hojas
  vuelo: 0.06,                                         // cuánto sobresalen las tapas de las hojas
  lomo: { hondo: 0.2, franja: 0.17, sobre: 0.018, bisel: 0.03, tono: 0.55 }, // hondo: curva en x; franja: cuánto envuelve la tapa
  nervios: { y: 0.62, alto: 0.07, sale: 0.016, tono: 0.7 },  // dos bandas sobre el lomo; y: fracción de alto/2
  esquinero: { lado: 0.27, sobre: 0.016 },
  hojas: { rayas: 3, raya: 0.012, tono: 0.16 },
  cinta: { x: 0.28, ancho: 0.17, grosor: 0.03, cuelga: 0.36, muesca: 0.07 },
  cara: { y: 0.1, sep: 0.27, r: 0.19, bocaY: -0.2, boca: 0.15 }
};

export function construir(ctx) {
  const { THREE, color } = ctx, { PAPEL, LIMA } = ctx.colores;
  const M = MEDIDAS, T = M.tapa, L = M.lomo, g = new THREE.Group();
  const H = M.alto, W = M.ancho, D = M.grosor;
  const cuerpo = ctx.mat(color), oscuro = ctx.mat(ctx.oscuro(color, L.tono));
  const xs = -W / 2 + L.hondo;                       // donde nace el lomo (y empiezan tapas y hojas)

  /* Tapas: rectángulo con esquinas redondas solo del lado de las hojas (+x). */
  const tapa = new THREE.Shape(), b = T.bisel, x1 = W / 2 - b, y1 = H / 2 - b, r = T.radio;
  tapa.moveTo(xs, -y1); tapa.lineTo(x1 - r, -y1); tapa.quadraticCurveTo(x1, -y1, x1, -y1 + r);
  tapa.lineTo(x1, y1 - r); tapa.quadraticCurveTo(x1, y1, x1 - r, y1); tapa.lineTo(xs, y1); tapa.lineTo(xs, -y1);
  for (const lado of [-1, 1]) {
    const t = ctx.malla(ctx.extruir(tapa, T.grosor, b, 4), cuerpo);
    t.position.z = lado * (D / 2 - T.grosor / 2);
    g.add(t);
  }

  /* Hojas: bloque claro entre las tapas, más chico que ellas por el vuelo. Rayas por el canto y arriba. */
  const hx0 = xs, hx1 = W / 2 - M.vuelo, hy = H / 2 - M.vuelo, hz = D / 2 - T.grosor + 0.006;
  const hojas = ctx.malla(ctx.extruir(ctx.rectRedondo(hx1 - hx0 - 0.04, 2 * hy - 0.04, 0.05), 2 * hz, 0.02, 3), ctx.mat(PAPEL));
  hojas.position.x = (hx0 + hx1) / 2;
  g.add(hojas);
  const raya = ctx.mat(ctx.oscuro(PAPEL, M.hojas.tono)), n = M.hojas.rayas, e = M.hojas.raya;
  for (let i = 1; i <= n; i++) {
    const z = -hz + (2 * hz * i) / (n + 1);
    const canto = ctx.malla(new THREE.BoxGeometry(e, 2 * hy - 0.12, e), raya);
    canto.position.set(hx1 + 0.002, 0, z);
    const arriba = ctx.malla(new THREE.BoxGeometry(hx1 - hx0 - 0.12, e, e), raya);
    arriba.position.set((hx0 + hx1) / 2 + 0.02, hy + 0.002, z);
    g.add(canto, arriba);
  }

  /* Lomo: sección en D (media elipse hacia -x más una franja que envuelve las tapas), extruida a lo alto. */
  const R = D / 2 + L.sobre - L.bisel, k = (L.hondo - L.bisel) / R, d = new THREE.Shape();
  d.moveTo(L.franja - L.bisel, -R);
  for (let i = 0; i <= 24; i++) { const a = -Math.PI / 2 - (Math.PI * i) / 24; d.lineTo(Math.cos(a) * R * k, Math.sin(a) * R); }
  d.lineTo(L.franja - L.bisel, R); d.lineTo(L.franja - L.bisel, -R);
  const lomoGeo = ctx.extruir(d, H + 2 * L.sobre * 0.5, L.bisel, 4);
  lomoGeo.rotateX(-Math.PI / 2);
  const lomo = ctx.malla(lomoGeo, oscuro);
  lomo.position.x = xs;
  g.add(lomo);
  const N = M.nervios, nGeo = ctx.extruir(d, N.alto, Math.min(L.bisel, N.alto / 3), 3);
  nGeo.rotateX(-Math.PI / 2);
  nGeo.scale((L.hondo + N.sale) / L.hondo, 1, (D / 2 + L.sobre + N.sale) / (D / 2 + L.sobre));
  for (const v of [-1, 1]) {
    const nervio = ctx.malla(nGeo, ctx.mat(ctx.oscuro(color, N.tono)));
    nervio.position.set(xs, v * N.y * H / 2, 0);
    g.add(nervio);
  }

  /* Esquineros: triángulos oscuros que abrazan las esquinas del lado de las hojas, en ambas tapas. */
  const E = M.esquinero, q = E.lado, s = E.sobre, ex = W / 2 - s, ey = H / 2 - s, er = T.radio;
  const esq = new THREE.Shape();
  esq.moveTo(ex - q, ey); esq.lineTo(ex - er, ey); esq.quadraticCurveTo(ex, ey, ex, ey - er); esq.lineTo(ex, ey - q); esq.lineTo(ex - q, ey);
  const esqGeo = ctx.extruir(esq, T.grosor + 2 * s - 0.01, s, 3);
  for (const lado of [-1, 1]) for (const v of [-1, 1]) {
    const m = ctx.malla(esqGeo, oscuro);
    m.scale.y = v;
    m.position.z = lado * (D / 2 - T.grosor / 2 + 0.005);
    g.add(m);
  }

  /* Cinta: sale de entre las hojas, pasa por encima de la tapa delantera y cuelga con muesca en V. */
  const C = M.cinta, ct = C.grosor, an = C.ancho / ct;
  const zFuera = D / 2 + ct / 2 + 0.004, zDentro = D / 2 - T.grosor - ct / 2 - 0.004;
  const ra = (zFuera - zDentro) / 2, zc = (zFuera + zDentro) / 2, yc = H / 2 + 0.005;
  const lima = ctx.mat(LIMA);
  const arco = new THREE.TorusGeometry(ra, ct / 2, 10, 24, Math.PI);
  arco.rotateY(Math.PI / 2); arco.scale(an, 1, 1);
  const curva = ctx.malla(arco, lima);
  curva.position.set(C.x, yc, zc);
  const sube = yc - (hy - 0.08), pata = new THREE.CylinderGeometry(ct / 2, ct / 2, sube, 16);
  pata.scale(an, 1, 1);
  const dentro = ctx.malla(pata, lima);
  dentro.position.set(C.x, yc - sube / 2, zDentro);
  const cb = ct * 0.3, cw = C.ancho / 2 - cb, cola = new THREE.Shape();
  cola.moveTo(-cw, 0); cola.lineTo(cw, 0); cola.lineTo(cw, -C.cuelga); cola.lineTo(0, -C.cuelga + C.muesca);
  cola.lineTo(-cw, -C.cuelga); cola.lineTo(-cw, 0);
  const fuera = ctx.malla(ctx.extruir(cola, ct, cb, 2), lima);
  fuera.position.set(C.x, yc, zFuera);
  g.add(curva, dentro, fuera);

  /* Cara: centrada en la parte azul de la tapa delantera (entre la franja del lomo y el canto). */
  ctx.cara(g, { ...M.cara, x: (xs + L.franja + W / 2) / 2, z: D / 2 });
  g.userData.sombra = { x: 0.42, z: 0.7 };
  return g;
}
