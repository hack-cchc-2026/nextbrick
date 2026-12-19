/* Archi en 3D. Este archivo es solo de Archi: medidas arriba, forma en construir(ctx).
   ctx trae three, el color y las piezas compartidas, patas incluidas (ver web/js/monos3d.js, «ctx»).
   Devuelve un THREE.Group con el frente hacia +z y arriba +y, de unas 2 unidades de alto con las patas;
   monos3d lo centra, lo encuadra, le pone sombra y lo anima (patas incluidas). */

/* Archi: un arqueólogo. Cuerpo de huevo del color de Archi, sombrero de explorador caqui con cinta
   y una brocha de excavar en la mano derecha.
   PROVISORIO: forma simple para probar el contrato; se rehace aparte. */
export const MEDIDAS = {
  cuerpo: { r: 0.6, alto: 1.16 },                       // huevo: radio y alto
  sombrero: { y: 0.44, ala: 0.66, alaGrosor: 0.045, copa: 0.36, copaAlto: 0.32, cinta: 0.07, ladeo: 0.1,
    color: '#D9C48A', cintaColor: '#8A5A2B' },
  brocha: { x: 0.6, y: -0.12, z: 0.12, giro: -0.45, mango: 0.42, r: 0.035, pelo: [0.15, 0.13, 0.05],
    mangoColor: '#8A5A2B', peloColor: '#F7F3E3', mano: 0.09 },
  cara: { y: 0.06, sep: 0.21, r: 0.15, bocaY: -0.2, boca: 0.12 },
  patas: { sep: 0.22, largo: 0.36 }
};

export function construir(ctx) {
  const { THREE, color } = ctx, { TINTA } = ctx.colores;
  const M = MEDIDAS, C = M.cuerpo, g = new THREE.Group(), a = C.alto / 2;
  const cuerpo = ctx.malla(new THREE.SphereGeometry(C.r, 48, 32), ctx.mat(color));
  cuerpo.scale.y = a / C.r;
  g.add(cuerpo);

  // Sombrero: ala ancha, copa abombada y cinta; un poco ladeado.
  const S = M.sombrero, sombrero = new THREE.Group(), caqui = ctx.mat(S.color);
  const ala = ctx.malla(new THREE.CylinderGeometry(S.ala, S.ala, S.alaGrosor, 48), caqui);
  const copa = ctx.malla(new THREE.SphereGeometry(S.copa, 36, 14, 0, Math.PI * 2, 0, Math.PI / 2), caqui);
  copa.scale.y = S.copaAlto / S.copa;
  const cinta = ctx.malla(new THREE.CylinderGeometry(S.copa * 1.01, S.copa * 1.01, S.cinta, 36), ctx.mat(S.cintaColor));
  cinta.position.y = S.cinta / 2;
  sombrero.add(ala, copa, cinta);
  sombrero.position.y = S.y; sombrero.rotation.z = S.ladeo;
  g.add(sombrero);

  // Brocha en la mano: mango, virola y pelo claro; la mano es una bolita del color del cuerpo.
  const B = M.brocha, brocha = new THREE.Group();
  const mango = ctx.malla(new THREE.CylinderGeometry(B.r, B.r * 1.2, B.mango, 12), ctx.mat(B.mangoColor));
  mango.position.y = B.mango / 2;
  const virola = ctx.malla(new THREE.CylinderGeometry(B.r * 1.5, B.r * 1.5, 0.06, 12), ctx.mat('#9A9AA4'));
  virola.position.y = B.mango + 0.03;
  const pelo = ctx.malla(ctx.extruir(ctx.rectRedondo(B.pelo[0], B.pelo[1], 0.03), B.pelo[2], 0.015, 2), ctx.mat(B.peloColor));
  pelo.position.y = B.mango + 0.06 + B.pelo[1] / 2;
  brocha.add(mango, virola, pelo);
  brocha.position.set(B.x, B.y, B.z); brocha.rotation.z = B.giro;
  const mano = ctx.malla(new THREE.SphereGeometry(B.mano, 20, 14), ctx.mat(color));
  mano.position.set(B.x, B.y + 0.1, B.z);
  g.add(brocha, mano);

  // Cara sobre el huevo.
  const F = M.cara, sobre = (x, y) => C.r * Math.sqrt(Math.max(0, 1 - (y / a) ** 2 - (x / C.r) ** 2));
  ctx.cara(g, { ...F, z: sobre(F.sep, F.y) - F.r * 0.2, bocaZ: sobre(0, F.bocaY) - 0.005 });
  g.userData.cara.ojos.forEach((o, i) => { o.rotation.y = (i ? 1 : -1) * Math.asin(F.sep / C.r); });

  const P = M.patas, yPata = -a * Math.sqrt(1 - (P.sep / C.r) ** 2) + 0.03;
  ctx.patas(g, { y: yPata, ...P, color: TINTA });
  return g;
}
