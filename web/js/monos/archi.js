/* Archi en 3D. Este archivo es solo de Archi: medidas arriba, forma en construir(ctx).
   ctx trae three, el color y las piezas compartidas, patas incluidas (ver web/js/monos3d.js, «ctx»).
   Devuelve un THREE.Group con el frente hacia +z y arriba +y, de unas 2 unidades de alto con las patas;
   monos3d lo centra, lo encuadra, le pone sombra y lo anima (patas incluidas). */

/* Archi: un arqueólogo. Cuerpo de pera del color de Archi, salacot caqui con cinta y botón,
   pañuelo lima al cuello y una brocha de excavar en la mano. Es el que desentierra el historial. */
export const MEDIDAS = {
  cuerpo: { r: 0.6, alto: 1.2, pera: 0.08 },          // pera: cuánto más ancho abajo que arriba (0 = huevo)
  sombrero: {                                          // salacot: copa abombada y ala que cae
    y: 0.36, copa: 0.46, copaAlto: 0.36, ala: 0.7, caida: 0.07, grosor: 0.045,
    cinta: 0.075, boton: 0.05, atras: -0.1, ladeo: 0.07,
    color: '#D9C48A', cintaColor: '#8A5A2B'
  },
  panuelo: {                                           // pañuelo al cuello: aro, nudo y punta
    y: -0.3, grosor: 0.042, nudo: 0.065, punta: [0.34, 0.22], puntaGrosor: 0.035, color: null   // null = lima
  },
  brazo: { desde: [0.5, -0.12], hasta: [0.72, 0.02], r: 0.07, mano: 0.095, otro: [[-0.48, -0.14], [-0.62, -0.3]], otroZ: 0.12 },
  brocha: {
    giro: -0.5, mango: 0.36, r: 0.032, abajo: 0.12,  // abajo: cuánto mango asoma bajo la mano
    virola: 0.06, pelo: [0.1, 0.14, 0.16, 0.075],       // pelo: ancho arriba, ancho en la punta, alto, grosor
    mangoColor: '#8A5A2B', peloColor: null,  // null = papel
    tierra: 0.045, tierraColor: '#B89B5E'      // punta del pelo manchada de tierra: alto y color
  },
  cara: { y: 0.1, sep: 0.2, r: 0.15, bocaY: -0.09, boca: 0.1 },
  patas: { sep: 0.22, largo: 0.36 }
};

export function construir(ctx) {
  const { THREE, color } = ctx, { TINTA, LIMA, PAPEL } = ctx.colores;
  const M = MEDIDAS, C = M.cuerpo, g = new THREE.Group(), a = C.alto / 2;

  // Cuerpo: torno de una pera suave. φ = 0 arriba, π abajo.
  const punto = f => [C.r * Math.sin(f) * (1 - C.pera * Math.cos(f)), a * Math.cos(f)];
  const perfil = [];
  for (let i = 0; i <= 48; i++) { const [r, y] = punto(Math.PI * (1 - i / 48)); perfil.push(new THREE.Vector2(Math.max(r, 1e-4), y)); }
  g.add(ctx.malla(new THREE.LatheGeometry(perfil, 64), ctx.mat(color)));
  // Radio del cuerpo a la altura y, y punto de la superficie de frente.
  const radio = y => { let lo = 0, hi = Math.PI; for (let i = 0; i < 40; i++) { const m = (lo + hi) / 2; punto(m)[1] > y ? lo = m : hi = m; } return punto(lo)[0]; };
  const sobre = (x, y) => Math.sqrt(Math.max(0, radio(y) ** 2 - x * x));

  // Salacot: un solo torno (copa, ala con canto redondo y tapa interior), cinta y botón arriba.
  const S = M.sombrero, sombrero = new THREE.Group(), caqui = ctx.mat(S.color);
  const ps = [];
  for (let i = 0; i <= 20; i++) { const t = (i / 20) * Math.PI / 2; ps.push([S.copa * Math.sin(t), S.copaAlto * Math.cos(t)]); }
  for (let i = 1; i <= 12; i++) { const u = i / 12; ps.push([S.copa + (S.ala - S.copa) * u, -S.caida * u * u]); }
  const borde = [S.ala, -S.caida - S.grosor / 2];
  for (let i = 1; i < 8; i++) { const t = Math.PI / 2 - (i / 8) * Math.PI; ps.push([borde[0] + Math.cos(t) * S.grosor / 2, borde[1] + Math.sin(t) * S.grosor / 2]); }
  for (let i = 0; i <= 12; i++) { const u = 1 - i / 12; ps.push([S.copa * 0.94 + (S.ala - S.copa * 0.94) * u, -S.caida * u * u - S.grosor]); }
  ps.push([0, -S.grosor]);
  const copa = ctx.malla(new THREE.LatheGeometry(ps.reverse().map(([r, y]) => new THREE.Vector2(Math.max(r, 1e-4), y)), 72), caqui);
  const anchoCinta = y => S.copa * Math.sqrt(1 - (y / S.copaAlto) ** 2) + 0.008;
  const cinta = ctx.malla(new THREE.CylinderGeometry(anchoCinta(S.cinta), anchoCinta(0), S.cinta, 72), ctx.mat(S.cintaColor));
  cinta.position.y = S.cinta / 2 + 0.004;
  const boton = ctx.malla(new THREE.SphereGeometry(S.boton, 20, 12), caqui);
  boton.scale.y = 0.6; boton.position.y = S.copaAlto;
  sombrero.add(copa, cinta, boton);
  sombrero.position.y = S.y; sombrero.rotation.set(S.atras, 0, S.ladeo);
  g.add(sombrero);

  // Pañuelo: aro que abraza el cuerpo, nudo adelante y una punta que cae sobre la panza.
  const P = M.panuelo, lima = ctx.mat(P.color ?? LIMA), rP = radio(P.y);
  const aro = ctx.malla(new THREE.TorusGeometry(rP + P.grosor * 0.25, P.grosor, 14, 72), lima);
  aro.rotation.x = Math.PI / 2; aro.position.y = P.y; aro.scale.z = 0.8;
  const tri = new THREE.Shape(), [pw, ph] = P.punta;
  tri.moveTo(-pw / 2, 0); tri.lineTo(pw / 2, 0); tri.quadraticCurveTo(0.03, -ph * 0.8, 0, -ph);
  tri.quadraticCurveTo(-0.03, -ph * 0.8, -pw / 2, 0);
  const inclina = Math.atan2(radio(P.y) - radio(P.y - 0.02), 0.02);   // tangente al cuerpo bajo el aro
  const punta = ctx.malla(ctx.doblar(ctx.extruir(tri, P.puntaGrosor, 0.012, 3), 0.5 / rP), lima);
  punta.position.set(0, P.y, rP + P.puntaGrosor * 0.5);
  punta.rotation.x = inclina;
  const nudo = ctx.malla(new THREE.SphereGeometry(P.nudo, 20, 14), lima);
  nudo.scale.set(1.15, 0.8, 0.6); nudo.position.set(0, P.y, rP + P.grosor * 0.6);
  g.add(aro, punta, nudo);

  // Brazos quietos: uno sostiene la brocha en alto, el otro cuelga al costado.
  const B = M.brazo, piel = ctx.mat(color);
  const brazo = (d, h, z = 0.04) => {
    const v = new THREE.Vector3(h[0] - d[0], h[1] - d[1], 0), l = v.length();
    const m = ctx.malla(new THREE.CapsuleGeometry(B.r, l, 6, 16), piel);
    m.position.set((d[0] + h[0]) / 2, (d[1] + h[1]) / 2, z);
    m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), v.normalize());
    g.add(m);
  };
  brazo(B.desde, B.hasta);
  brazo(...B.otro, B.otroZ);
  const mano = ctx.malla(new THREE.SphereGeometry(B.mano, 20, 14), piel);
  mano.position.set(B.hasta[0], B.hasta[1], 0.04);
  g.add(mano);

  // Brocha: mango de madera, virola tinta y un pelo ancho que se abre en la punta.
  const R = M.brocha, brocha = new THREE.Group();
  const mango = ctx.malla(new THREE.CylinderGeometry(R.r, R.r * 1.15, R.mango, 16), ctx.mat(R.mangoColor));
  mango.position.y = R.mango / 2 - R.abajo;
  const virola = ctx.malla(new THREE.CylinderGeometry(R.r * 1.6, R.r * 1.5, R.virola, 20), ctx.mat(TINTA));
  virola.position.y = R.mango - R.abajo + R.virola / 2;
  const [w0, w1, hp, gp] = R.pelo, forma = new THREE.Shape();
  forma.moveTo(-w0 / 2, 0); forma.lineTo(w0 / 2, 0); forma.lineTo(w1 / 2, hp * 0.8);
  forma.quadraticCurveTo(w1 / 2, hp, w1 / 2 - 0.04, hp); forma.lineTo(-w1 / 2 + 0.04, hp);
  forma.quadraticCurveTo(-w1 / 2, hp, -w1 / 2, hp * 0.8); forma.lineTo(-w0 / 2, 0);
  const pelo = ctx.malla(ctx.extruir(forma, gp, 0.02, 3), ctx.mat(R.peloColor ?? PAPEL));
  pelo.position.y = R.mango - R.abajo + R.virola - 0.01;
  const tierra = new THREE.Shape(), yt = hp - R.tierra;
  tierra.moveTo(-w1 / 2 + 0.002, yt); tierra.lineTo(w1 / 2 - 0.002, yt); tierra.lineTo(w1 / 2, hp * 0.8);
  tierra.quadraticCurveTo(w1 / 2, hp, w1 / 2 - 0.04, hp); tierra.lineTo(-w1 / 2 + 0.04, hp);
  tierra.quadraticCurveTo(-w1 / 2, hp, -w1 / 2, hp * 0.8); tierra.lineTo(-w1 / 2 + 0.002, yt);
  const sucia = ctx.malla(ctx.extruir(tierra, gp + 0.006, 0.02, 3), ctx.mat(R.tierraColor));
  sucia.position.y = pelo.position.y + 0.004; sucia.scale.x = 1.05;   // un pelo más grande: sin z-fighting en el canto
  brocha.add(mango, virola, pelo, sucia);
  brocha.position.set(B.hasta[0], B.hasta[1], 0.04); brocha.rotation.z = R.giro;
  g.add(brocha);

  // Cara de frente, bajo el ala.
  const F = M.cara;
  ctx.cara(g, { ...F, z: sobre(F.sep, F.y) - F.r * 0.25, bocaZ: sobre(0, F.bocaY) - 0.004 });
  g.userData.cara.ojos.forEach((o, i) => { o.rotation.y = (i ? 1 : -1) * Math.asin(F.sep / radio(F.y)); });

  // Patas: nacen donde la panza toca el ancho de las caderas.
  const Pa = M.patas;
  let lo = Math.PI / 2, hi = Math.PI;
  for (let i = 0; i < 40; i++) { const m = (lo + hi) / 2; punto(m)[0] > Pa.sep ? lo = m : hi = m; }
  ctx.patas(g, { y: punto(lo)[1] + 0.03, ...Pa, color: TINTA });
  return g;
}
