/* Dell en 3D. Este archivo es solo de Dell: medidas arriba, forma en construir(ctx).
   ctx trae three, el color y las piezas compartidas, patas incluidas (ver web/js/monos3d.js, «ctx»).
   Devuelve un THREE.Group con el frente hacia +z y arriba +y, de unas 2 unidades de alto con las patas;
   monos3d lo centra, lo encuadra, le pone sombra y lo anima (patas incluidas). */

/* Dell (de «delegar»): un martillo de juez con peluca blanca. La cabeza del martillo, un barril
   acostado con aros en las puntas, es el cuerpo con cara; el mango de madera sale de arriba,
   inclinado, y encima va la peluca: una capa de rizos y dos cascadas de rizos a los lados.
   PROVISORIO: forma simple para probar el contrato; se rehace aparte. */
export const MEDIDAS = {
  cabeza: { largo: 1.3, r: 0.4 },                       // barril acostado a lo ancho
  aro: { ancho: 0.13, sobra: 0.04, color: '#3A3A44' },
  mango: { largo: 0.95, r: 0.065, atras: 0.35, lado: -0.3, color: '#8A5A2B', pomo: 0.1 },   // atras/lado: inclinación (rad)
  peluca: { rizo: 0.12, arriba: [5, 2], costado: 3, color: '#FFFFFF' },   // arriba: rizos [a lo ancho, a lo hondo]; costado: rizos que caen a cada lado
  cara: { y: -0.02, sep: 0.21, r: 0.15, bocaY: -0.21, boca: 0.12, bocaColor: '#FFFFFF' },
  patas: { sep: 0.26, largo: 0.36 }
};

export function construir(ctx) {
  const { THREE, color } = ctx;
  const M = MEDIDAS, K = M.cabeza, g = new THREE.Group();

  const barril = ctx.malla(new THREE.CylinderGeometry(K.r, K.r, K.largo - 0.04, 48), ctx.mat(color));
  barril.rotation.z = Math.PI / 2;
  g.add(barril);
  const A = M.aro, aro = ctx.mat(A.color);
  for (const lado of [-1, 1]) {
    const a = ctx.malla(new THREE.CylinderGeometry(K.r + A.sobra, K.r + A.sobra, A.ancho, 48), aro);
    a.rotation.z = Math.PI / 2; a.position.x = lado * (K.largo / 2 - A.ancho / 2);
    g.add(a);
  }

  // Mango: sale del centro de arriba, inclinado hacia atrás y hacia un lado, con pomo en la punta.
  const H = M.mango, mango = new THREE.Group(), madera = ctx.mat(H.color);
  const palo = ctx.malla(new THREE.CylinderGeometry(H.r, H.r * 1.15, H.largo, 16), madera);
  palo.position.y = H.largo / 2;
  const pomo = ctx.malla(new THREE.SphereGeometry(H.pomo, 18, 12), madera);
  pomo.position.y = H.largo;
  mango.add(palo, pomo);
  mango.position.y = K.r * 0.6; mango.rotation.set(-H.atras, 0, H.lado);
  g.add(mango);

  // Peluca: capa de rizos encima del barril y rizos que caen por fuera de cada aro.
  const P = M.peluca, blanca = ctx.mat(P.color), rizo = new THREE.SphereGeometry(P.rizo, 18, 12);
  const [nx, nz] = P.arriba;
  for (let i = 0; i < nx; i++) for (let j = 0; j < nz; j++) {
    const x = (i / (nx - 1) - 0.5) * (K.largo - 0.45), z = (j / Math.max(1, nz - 1) - 0.5) * K.r * 0.9;
    const r = ctx.malla(rizo, blanca);
    r.position.set(x, Math.sqrt(K.r ** 2 - z * z) + P.rizo * 0.35, z);
    g.add(r);
  }
  for (const lado of [-1, 1]) for (let i = 0; i < P.costado; i++) {
    const r = ctx.malla(rizo, blanca);
    r.position.set(lado * (K.largo / 2 + P.rizo * 0.55), K.r * 0.55 - i * P.rizo * 1.6, -K.r * 0.15);
    r.scale.setScalar(1.15);
    g.add(r);
  }

  // Cara sobre el barril: la superficie no cambia con x.
  const F = M.cara, sobre = y => Math.sqrt(Math.max(K.r ** 2 - y * y, 0));
  ctx.cara(g, { ...F, z: sobre(F.y) - F.r * 0.2, bocaZ: sobre(F.bocaY) - 0.005 });

  ctx.patas(g, { y: -K.r * 0.88, ...M.patas });
  return g;
}
