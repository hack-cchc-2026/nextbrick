/* Compi en 3D. Este archivo es solo de Compi: medidas arriba, forma en construir(ctx).
   ctx trae three, el color y las piezas compartidas, patas incluidas (ver web/js/monos3d.js, «ctx»).
   Devuelve un THREE.Group con el frente hacia +z y arriba +y, de unas 2 unidades de alto con las patas;
   monos3d lo centra, lo encuadra, le pone sombra y lo anima (patas incluidas). */

/* Compi: una balanza de dos platillos. El cuerpo (con cara) es la cúpula de la base; de ella sube la
   columna con el brazo y una perilla arriba, y de cada punta cuelga un platillo de su hilo.
   PROVISORIO: forma simple para probar el contrato; se rehace aparte. */
export const MEDIDAS = {
  cupula: { r: 0.6, alto: 0.74 },                      // cuerpo: radio en la base y alto
  columna: { r: 0.065, alto: 0.6 },
  brazo: { largo: 1.66, r: 0.055 },
  perilla: 0.1,
  platillo: { r: 0.29, hondo: 0.1, cuelga: 0.42, hilo: 0.012 },   // cuelga: del brazo al borde del platillo
  cara: { y: 0.4, sep: 0.2, r: 0.15, bocaY: 0.19, boca: 0.11 },
  patas: { sep: 0.25, largo: 0.36 }
};

export function construir(ctx) {
  const { THREE, color } = ctx, { TINTA } = ctx.colores;
  const M = MEDIDAS, g = new THREE.Group(), cuerpo = ctx.mat(color), metal = ctx.mat(ctx.oscuro(color, 0.55));
  const C = M.cupula;

  const perfil = [new THREE.Vector2(0, 0)];
  for (let i = 0; i <= 24; i++) { const a = (i / 24) * Math.PI / 2; perfil.push(new THREE.Vector2(C.r * Math.cos(a), C.alto * Math.sin(a))); }
  g.add(ctx.malla(new THREE.LatheGeometry(perfil, 64), cuerpo));

  const K = M.columna, yTope = C.alto - 0.04 + K.alto;
  const col = ctx.malla(new THREE.CylinderGeometry(K.r, K.r, K.alto, 16), metal);
  col.position.y = C.alto - 0.04 + K.alto / 2;
  const B = M.brazo;
  const brazo = ctx.malla(new THREE.CapsuleGeometry(B.r, B.largo - 2 * B.r, 6, 16), metal);
  brazo.rotation.z = Math.PI / 2; brazo.position.y = yTope;
  const perilla = ctx.malla(new THREE.SphereGeometry(M.perilla, 20, 14), cuerpo);
  perilla.position.y = yTope + B.r + M.perilla * 0.6;
  g.add(col, brazo, perilla);

  const P = M.platillo, hilo = ctx.mat(TINTA);
  for (const lado of [-1, 1]) {
    const x = lado * (B.largo / 2 - B.r), yBorde = yTope - P.cuelga;
    const cuerda = ctx.malla(new THREE.CylinderGeometry(P.hilo, P.hilo, P.cuelga, 6), hilo);
    cuerda.position.set(x, yTope - P.cuelga / 2, 0);
    const plato = ctx.malla(new THREE.SphereGeometry(P.r, 32, 10, 0, Math.PI * 2, Math.PI / 2, Math.PI / 2), cuerpo);
    plato.scale.y = P.hondo / P.r; plato.position.set(x, yBorde, 0);
    const borde = ctx.malla(new THREE.TorusGeometry(P.r, 0.018, 8, 40), metal);
    borde.rotation.x = Math.PI / 2; borde.position.set(x, yBorde, 0);
    g.add(cuerda, plato, borde);
  }

  // Cara sobre la cúpula: z en la superficie a esa altura.
  const F = M.cara, radio = y => C.r * Math.sqrt(Math.max(0, 1 - (y / C.alto) ** 2));
  const sobre = (x, y) => Math.sqrt(Math.max(radio(y) ** 2 - x * x, 0));
  ctx.cara(g, { ...F, z: sobre(F.sep, F.y) - F.r * 0.2, bocaZ: sobre(0, F.bocaY - F.boca) + 0.01 });   // z del punto más bajo de la sonrisa: la cúpula se ensancha hacia abajo

  ctx.patas(g, { y: 0, ...M.patas });
  return g;
}
