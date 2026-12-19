/* Armando en 3D. Este archivo es solo de Armando: medidas arriba, forma en construir(ctx).
   ctx trae three, el color y las piezas compartidas, patas incluidas (ver web/js/monos3d.js, «ctx»).
   Devuelve un THREE.Group con el frente hacia +z y arriba +y; monos3d lo centra, lo encuadra, le pone sombra
   y lo anima (patas incluidas).

   Armando no es de la cuadrilla: es el guía (js/armando.js). Un ladrillo de obra gordito, con las juntas de
   mortero marcadas en el frente, casco amarillo con su nervio al medio y, al costado, su huincha de medir
   colgando de un palito, con la cinta asomada. */
export const MEDIDAS = {
  ladrillo: { ancho: 1.36, alto: 0.84, prof: 0.66, radio: 0.16, bisel: 0.07 },
  junta: { y: -0.2, x: 0.36, grosor: 0.035, color: '#EBC2AE' },   // y: junta horizontal; x: juntas verticales de la hilada de abajo (±)
  casco: {
    color: '#F2C230', r: 0.43, achata: 0.84, ala: 0.58, alaAlto: 0.055, visera: 0.1,   // visera: cuánto sale el ala hacia adelante
    nervio: 0.05, ladeo: 0.07                                                       // nervio: grosor del lomo del casco; ladeo: rad
  },
  huincha: { x: 0.98, y: -0.04, z: 0.1, lado: 0.22, fondo: 0.13, brazo: 0.07, cinta: 0.2 },   // caja de la huincha y su cinta
  cara: { y: 0.1, sep: 0.21, r: 0.135, bocaY: -0.07, boca: 0.09, bocaColor: '#FFFFFF' },
  patas: { sep: 0.3, largo: 0.34 }
};

export function construir(ctx) {
  const { THREE, color } = ctx, { TINTA } = ctx.colores;
  const M = MEDIDAS, L = M.ladrillo, g = new THREE.Group();
  const yC = L.alto / 2, zf = L.prof / 2;            // centro del ladrillo (el suelo de las patas queda bajo y = 0)

  // El ladrillo, de cantos redondeados.
  const cuerpo = ctx.malla(ctx.extruir(ctx.rectRedondo(L.ancho, L.alto, L.radio), L.prof, L.bisel, 4), ctx.mat(color));
  cuerpo.position.y = yC;
  g.add(cuerpo);

  // Juntas de mortero en el frente: la cara queda en el ladrillo de arriba; abajo, una hilada de tres ladrillos chicos.
  const J = M.junta, mortero = ctx.mat(J.color), plano = zf + 0.004;
  const junta = (w, h, x, y) => {
    const m = ctx.malla(new THREE.BoxGeometry(w, h, 0.012), mortero);
    m.position.set(x, yC + y, plano);
    g.add(m);
  };
  const anchoUtil = L.ancho - 2 * L.radio * 0.6;
  junta(anchoUtil, J.grosor, 0, J.y);
  const abajo = L.alto / 2 - L.bisel * 0.5 + J.y;
  for (const lado of [-1, 1]) junta(J.grosor, abajo, lado * J.x, J.y - abajo / 2);

  // Casco: domo achatado, ala con visera y un nervio que lo recorre de adelante hacia atrás.
  const C = M.casco, amarillo = ctx.mat(C.color), casco = new THREE.Group();
  const domo = ctx.malla(new THREE.SphereGeometry(C.r, 40, 20, 0, Math.PI * 2, 0, Math.PI / 2), amarillo);
  domo.scale.set(1.18, C.achata, 1);
  domo.position.y = C.alaAlto / 2;
  const ala = ctx.malla(new THREE.CylinderGeometry(C.ala, C.ala, C.alaAlto, 48), amarillo);
  ala.scale.z = 0.82;
  ala.position.z = C.visera / 2;
  const nervio = ctx.malla(new THREE.TorusGeometry(C.r * C.achata * 0.98, C.nervio, 10, 32, Math.PI), amarillo);
  nervio.rotation.y = Math.PI / 2;
  nervio.scale.set(1, 1, 1 / C.achata);           // sigue el perfil achatado del domo
  nervio.position.y = C.alaAlto / 2;
  casco.add(domo, ala, nervio);
  casco.position.set(0, L.alto + L.bisel + C.alaAlto / 2 - 0.015, 0.02);   // el bisel sobresale del rectángulo
  casco.rotation.z = C.ladeo;
  g.add(casco);

  // Huincha: palito desde el costado, la caja amarilla con su botón y la cinta asomada con el gancho.
  const H = M.huincha, tinta = ctx.mat(TINTA);
  const borde = L.ancho / 2 + L.bisel, brazo = ctx.malla(new THREE.CapsuleGeometry(0.035, H.x - borde - H.lado * 0.2, 4, 10), tinta);
  brazo.rotation.z = Math.PI / 2;
  brazo.position.set((borde + H.x - H.lado / 2) / 2, yC + H.y, H.z * 0.6);
  g.add(brazo);
  const caja = ctx.malla(ctx.extruir(ctx.rectRedondo(H.lado, H.lado, H.lado * 0.28), H.fondo, 0.03, 3), amarillo);
  caja.position.set(H.x, yC + H.y, H.z);
  const boton = ctx.malla(new THREE.CylinderGeometry(H.lado * 0.22, H.lado * 0.22, 0.03, 24), tinta);
  boton.rotation.x = Math.PI / 2;
  boton.position.set(H.x, yC + H.y, H.z + H.fondo / 2 + 0.01);
  const cinta = ctx.malla(new THREE.BoxGeometry(0.075, H.cinta, 0.012), ctx.mat('#E8D9A8'));
  cinta.position.set(H.x + H.lado * 0.32, yC + H.y - H.lado / 2 - H.cinta / 2 + 0.02, H.z);
  const gancho = ctx.malla(new THREE.BoxGeometry(0.09, 0.03, 0.05), tinta);
  gancho.position.set(cinta.position.x, cinta.position.y - H.cinta / 2, H.z + 0.015);
  g.add(caja, boton, cinta, gancho);

  ctx.cara(g, { ...M.cara, y: yC + M.cara.y, bocaY: yC + M.cara.bocaY, z: zf });
  ctx.patas(g, { y: 0, ...M.patas });
  return g;
}
