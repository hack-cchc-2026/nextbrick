/* Plomada en 3D. Este archivo es solo de plomada: medidas arriba, forma en construir(ctx).
   ctx trae three, el color y las piezas compartidas (ver web/js/monos3d.js, «ctx»).
   Devuelve un THREE.Group con el frente hacia +z y arriba +y, de unas 2 unidades de alto;
   monos3d lo centra, lo encuadra, le pone sombra y lo anima. */

/* Plomada: plomo de albañil. Tambor cilíndrico de hombro recto, cono largo que baja a una punta
   de acero, casquillo estriado arriba y el cordel que sale hacia arriba. */
export const MEDIDAS = {
  // cuerpo (torneado): y de cada tramo y radio del tambor
  hombro: 0.72,        // y de la tapa plana de arriba
  cintura: 0.02,       // y donde el tambor pasa a cono
  punta: -1.0,         // y de la punta (incluye el puntero de acero)
  ancho: 0.6,          // radio del tambor
  canto: 0.15,         // radio del canto redondeado del hombro
  conoCurva: 1.55,     // 1 = cono recto; más = cono más panzón cerca de la cintura
  puntero: { alto: 0.17, ceja: 0.012 },   // punta de acero oscura; ceja: cuánto sobresale su borde
  casquillo: { r: 0.22, alto: 0.2, estrias: 3, hondo: 0.025 },
  cordel: { largo: 0.5, r: 0.03 },
  cara: { y: 0.38, sep: 0.195, r: 0.155, bocaY: 0.12, boca: 0.14 }
};

export function construir(ctx) {
  const { THREE, color } = ctx, { TINTA } = ctx.colores;
  const M = MEDIDAS, g = new THREE.Group();
  const acero = ctx.mat('#2E2E36');

  /* Radio del cuerpo en la altura y (sin el puntero). */
  const yPuntero = M.punta + M.puntero.alto;
  const radio = y => {
    if (y >= M.cintura) return M.ancho;
    const s = (y - M.punta) / (M.cintura - M.punta);           // 0 en la punta, 1 en la cintura
    return M.ancho * (1 - Math.pow(1 - s, M.conoCurva));
  };

  /* Perfil: desde el borde del puntero, sube por el cono, el tambor, el canto y la tapa plana. */
  const pts = [new THREE.Vector2(0, yPuntero), new THREE.Vector2(radio(yPuntero), yPuntero)];
  const N = 36;
  for (let i = 1; i <= N; i++) {
    const y = yPuntero + (i / N) * (M.cintura - yPuntero);
    pts.push(new THREE.Vector2(radio(y), y));
  }
  const yCanto = M.hombro - M.canto;
  for (let i = 1; i <= 6; i++) pts.push(new THREE.Vector2(M.ancho, M.cintura + (i / 6) * (yCanto - M.cintura)));
  for (let i = 1; i <= 10; i++) {
    const a = (i / 10) * (Math.PI / 2);
    pts.push(new THREE.Vector2(M.ancho - M.canto + Math.cos(a) * M.canto, yCanto + Math.sin(a) * M.canto));
  }
  pts.push(new THREE.Vector2(0, M.hombro));
  g.add(ctx.malla(new THREE.LatheGeometry(pts, 72), ctx.mat(color)));

  /* Puntero de acero: cono oscuro con su borde apenas más ancho que el cuerpo. */
  const P = M.puntero;
  const puntero = ctx.malla(new THREE.ConeGeometry(radio(yPuntero) + P.ceja, P.alto, 48), acero);
  puntero.rotation.x = Math.PI;
  puntero.position.y = M.punta + P.alto / 2;
  g.add(puntero);

  /* Casquillo estriado: torneado con surcos, y tapa abombada. */
  const C = M.casquillo, cp = [new THREE.Vector2(0, M.hombro - 0.02), new THREE.Vector2(C.r, M.hombro - 0.02)];
  const paso = C.alto / C.estrias;
  for (let k = 0; k < C.estrias; k++) {
    const y0 = M.hombro + k * paso;
    for (let i = 1; i <= 8; i++) {
      const t = i / 8;
      cp.push(new THREE.Vector2(C.r - C.hondo * Math.sin(t * Math.PI) ** 2, y0 + t * paso));
    }
  }
  const yTope = M.hombro + C.alto;
  for (let i = 1; i <= 8; i++) {
    const a = (i / 8) * (Math.PI / 2);
    cp.push(new THREE.Vector2(C.r * Math.cos(a), yTope + Math.sin(a) * C.r * 0.4));
  }
  g.add(ctx.malla(new THREE.LatheGeometry(cp, 48), acero));

  /* Cordel: sale por el centro del casquillo y se va hacia arriba. */
  const cordel = ctx.malla(new THREE.CylinderGeometry(M.cordel.r, M.cordel.r, M.cordel.largo, 12), ctx.mat(TINTA));
  cordel.position.y = yTope + C.r * 0.4 - 0.02 + M.cordel.largo / 2;
  g.add(cordel);

  /* Cara sobre el tambor: z en la superficie, ojos girados para apoyarse en la curva. */
  const F = M.cara, sobre = (x, y) => Math.sqrt(Math.max(radio(y) ** 2 - x * x, 0));
  const zOjo = sobre(F.sep, F.y) - F.r * 0.22;
  ctx.cara(g, { y: F.y, sep: F.sep, r: F.r, z: zOjo, bocaY: F.bocaY, boca: F.boca, bocaZ: sobre(0, F.bocaY) - 0.005 });
  const giro = Math.asin(F.sep / M.ancho);
  g.userData.cara.ojos.forEach((o, i) => { o.rotation.y = (i === 0 ? -1 : 1) * giro; });

  g.userData.sombra = { x: 0.36, z: 0.7 };
  return g;
}
