/* Uni en 3D. Este archivo es solo de Uni: medidas arriba, forma en construir(ctx).
   ctx trae three, el color y las piezas compartidas, patas incluidas (ver web/js/monos3d.js, «ctx»).
   Devuelve un THREE.Group con el frente hacia +z y arriba +y, de unas 2 unidades de alto con las patas;
   monos3d lo centra, lo encuadra, le pone sombra y lo anima (patas incluidas). */

/* Uni: un diccionario gordo, estudioso y ñoño, de pie y con lentes redondos. Tapas del color de Uni,
   lomo más oscuro a la izquierda, bloque de hojas claro asomando a la derecha y una etiqueta al frente.
   PROVISORIO: forma simple para probar el contrato; se rehace aparte. */
export const MEDIDAS = {
  alto: 1.42, ancho: 1.2, grosor: 0.66,                // diccionario completo: tapas, hojas y lomo
  tapa: { grosor: 0.085, bisel: 0.03, radio: 0.1 },
  vuelo: 0.05,                                         // cuánto sobresalen las tapas de las hojas
  lomo: { ancho: 0.2, tono: 0.4 },                     // franja oscura a la izquierda, de lado a lado
  etiqueta: { y: -0.42, ancho: 0.5, alto: 0.13 },
  cara: { y: 0.2, sep: 0.24, r: 0.15, bocaY: -0.13, boca: 0.12 },
  lentes: { r: 0.21, grueso: 0.03, puente: 0.035, patilla: 0.16 },   // patilla: largo hacia atrás
  patas: { sep: 0.27, largo: 0.36 }
};

export function construir(ctx) {
  const { THREE, color } = ctx, { TINTA, PAPEL, BLANCO } = ctx.colores;
  const M = MEDIDAS, T = M.tapa, g = new THREE.Group();
  const H = M.alto, W = M.ancho, D = M.grosor, zf = D / 2;
  const tapas = ctx.mat(color), negro = ctx.mat(TINTA);

  for (const lado of [-1, 1]) {
    const t = ctx.malla(ctx.extruir(ctx.rectRedondo(W, H, T.radio), T.grosor, T.bisel, 4), tapas);
    t.position.z = lado * (D / 2 - T.grosor / 2);
    g.add(t);
  }
  const L = M.lomo, ancho = W - L.ancho / 2 - M.vuelo;
  const hojas = ctx.malla(ctx.extruir(ctx.rectRedondo(ancho, H - 2 * M.vuelo, 0.03), D - 2 * T.grosor + 0.01, 0.01, 2), ctx.mat(PAPEL));
  hojas.position.x = -W / 2 + L.ancho / 2 + ancho / 2;
  const lomo = ctx.malla(ctx.extruir(ctx.rectRedondo(L.ancho, H + 0.01, L.ancho * 0.45), D + 0.02, 0.03, 4), ctx.mat(ctx.oscuro(color, L.tono)));
  lomo.position.x = -W / 2 + L.ancho / 2 - 0.01;
  g.add(hojas, lomo);

  const E = M.etiqueta;
  const etiqueta = ctx.malla(ctx.extruir(ctx.rectRedondo(E.ancho, E.alto, E.alto / 2), 0.03, 0.01, 2), ctx.mat(BLANCO));
  etiqueta.position.set(0.05, E.y, zf + 0.005);
  g.add(etiqueta);

  ctx.cara(g, { ...M.cara, z: zf });

  // Lentes: dos aros alrededor de los ojos, puente y patillas que se van hacia la tapa.
  const C = M.cara, Le = M.lentes, zl = zf + C.r * 0.45;
  for (const lado of [-1, 1]) {
    const aro = ctx.malla(new THREE.TorusGeometry(Le.r, Le.grueso, 10, 40), negro);
    aro.position.set(lado * C.sep, C.y, zl);
    const pat = ctx.malla(new THREE.CylinderGeometry(Le.grueso * 0.8, Le.grueso * 0.8, Le.patilla, 8), negro);
    pat.rotation.x = Math.PI / 2;
    pat.position.set(lado * (C.sep + Le.r), C.y + 0.02, zl - Le.patilla / 2);
    g.add(aro, pat);
  }
  const puente = ctx.malla(new THREE.CylinderGeometry(Le.grueso * 0.8, Le.grueso * 0.8, 2 * (C.sep - Le.r) + 0.02, 8), negro);
  puente.rotation.z = Math.PI / 2; puente.position.set(0, C.y + Le.puente, zl);
  g.add(puente);

  ctx.patas(g, { y: -H / 2, z: 0, ...M.patas });
  return g;
}
