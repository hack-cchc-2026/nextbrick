/* Uni en 3D. Este archivo es solo de Uni: medidas arriba, forma en construir(ctx).
   ctx trae three, el color y las piezas compartidas, patas incluidas (ver web/js/monos3d.js, «ctx»).
   Devuelve un THREE.Group con el frente hacia +z y arriba +y, de unas 2 unidades de alto con las patas;
   monos3d lo centra, lo encuadra, le pone sombra y lo anima (patas incluidas). */

/* Uni: un diccionario gordo, estudioso y ñoño, de pie. Tapas duras del color de Uni, lomo más oscuro a la
   izquierda con dos nervios lima, bloque de hojas claro asomando por el canto derecho con uñeros (las
   muescas del índice), «A–Z» en relieve arriba de la tapa, lentes redondos con patillas que dan la vuelta
   al canto, un lápiz atrapado tras la patilla derecha y una corbatita lima abajo. */
export const MEDIDAS = {
  alto: 1.44, ancho: 1.16, grosor: 0.8,                // diccionario completo: tapas, hojas y lomo
  tapa: { grosor: 0.09, bisel: 0.035, radio: 0.11 },
  vuelo: 0.045,                                        // cuánto sobresalen las tapas de las hojas
  lomo: { ancho: 0.2, tono: 0.28 },                    // franja oscura a la izquierda, de lado a lado
  nervios: { y: 0.5, alto: 0.05, sobra: 0.018 },       // bandas lima del lomo, a ± y del centro
  unieros: { n: 5, r: 0.055, z: 0.21, desde: 0.5, hasta: -0.5, tono: 0.3 },    // uñeros del canto; z: cuánto detrás de la tapa; tono: oscurece el color de Uni
  titulo: { y: 0.5, alto: 0.12, trazo: 0.026, sep: 0.05 },              // «A–Z» en relieve
  cara: { x: 0.07, y: 0.1, sep: 0.235, r: 0.15, bocaY: -0.19, boca: 0.11 },
  lentes: { r: 0.205, grueso: 0.03, puente: 0.03, patilla: 0.024, costado: 0.055, atras: -0.06 },  // costado: x fuera del canto; atras: z donde termina
  lapiz: { largo: 0.6, r: 0.038, punta: 0.12, y: 0.2, z: 0.0, giro: 0.55 },       // giro: rad, punta hacia adelante-abajo
  corbata: { y: -0.46, ala: 0.13, alto: 0.09, nudo: 0.048 },
  patas: { sep: 0.28, largo: 0.36 }
};

export function construir(ctx) {
  const { THREE, color } = ctx, { TINTA, PAPEL, LIMA } = ctx.colores;
  const M = MEDIDAS, T = M.tapa, g = new THREE.Group();
  const H = M.alto, W = M.ancho, D = M.grosor, zf = D / 2;
  const tapas = ctx.mat(color), negro = ctx.mat(TINTA), lima = ctx.mat(LIMA), papel = ctx.mat(PAPEL);
  const caja = (w, h, d, r, bisel, mat) => ctx.malla(ctx.extruir(ctx.rectRedondo(w, h, r), d, bisel, 3), mat);

  // Tapas duras, adelante y atrás.
  for (const lado of [-1, 1]) {
    const t = caja(W, H, T.grosor, T.radio, T.bisel, tapas);
    t.position.z = lado * (D / 2 - T.grosor / 2);
    g.add(t);
  }

  // Bloque de hojas, metido `vuelo` respecto de las tapas.
  const L = M.lomo, xHojas0 = -W / 2 + L.ancho * 0.5, xHojas1 = W / 2 - M.vuelo;
  const hojas = caja(xHojas1 - xHojas0, H - 2 * M.vuelo, D - 2 * T.grosor + 0.02, 0.03, 0.012, papel);
  hojas.position.x = (xHojas0 + xHojas1) / 2;
  g.add(hojas);

  // Lomo: franja más oscura que envuelve el canto izquierdo, con dos nervios lima.
  const lomo = caja(L.ancho, H + 0.004, D + 0.012, L.ancho * 0.45, 0.04, ctx.mat(ctx.oscuro(color, L.tono)));
  lomo.position.x = -W / 2 + L.ancho / 2 - 0.006;
  g.add(lomo);
  const N = M.nervios;
  for (const s of [-1, 1]) {
    const n = caja(L.ancho + N.sobra, N.alto, D + 0.012 + 2 * N.sobra, N.alto / 2, 0.012, lima);
    n.position.set(lomo.position.x - N.sobra / 2, s * N.y, 0);
    g.add(n);
  }

  // Uñeros: medias lunas oscuras en el canto de las hojas, escalonadas, pegadas a la tapa de adelante.
  const U = M.unieros, matU = ctx.mat(ctx.oscuro(color, U.tono));
  for (let i = 0; i < U.n; i++) {
    const y = U.desde + (U.hasta - U.desde) * i / (U.n - 1);
    const u = ctx.malla(new THREE.SphereGeometry(U.r, 24, 16), matU);
    u.scale.x = 0.3;                                // pastilla aplastada contra el canto
    u.position.set(xHojas1 + 0.012, y, zf - T.grosor - U.z);   // 0.012: el bisel agranda las hojas   // 0.012: el bisel agranda las hojas
    g.add(u);
  }

  // «A–Z» en relieve, arriba de la tapa, con cápsulas de tinta.
  const Ti = M.titulo, cx = M.cara.x, zt = zf + Ti.trazo * 0.15;
  const trazo = (x1, y1, x2, y2) => {
    const dx = x2 - x1, dy = y2 - y1, l = Math.hypot(dx, dy);
    const c = ctx.malla(new THREE.CapsuleGeometry(Ti.trazo / 2, l, 6, 12), negro);
    c.scale.z = 0.6;
    c.position.set((x1 + x2) / 2, (y1 + y2) / 2, zt);
    c.rotation.z = Math.atan2(dy, dx) - Math.PI / 2;
    g.add(c);
  };
  const h2 = Ti.alto / 2, a = Ti.alto * 0.42, yT = Ti.y;
  const xA = cx - 1.55 * a - Ti.sep, xZ = cx + 1.55 * a + Ti.sep;          // centros de la A y la Z
  trazo(xA - a, yT - h2, xA, yT + h2); trazo(xA, yT + h2, xA + a, yT - h2);
  trazo(xA - a * 0.5, yT - h2 * 0.25, xA + a * 0.5, yT - h2 * 0.25);
  trazo(cx - a * 0.55, yT, cx + a * 0.55, yT);
  trazo(xZ - a, yT + h2, xZ + a, yT + h2); trazo(xZ + a, yT + h2, xZ - a, yT - h2); trazo(xZ - a, yT - h2, xZ + a, yT - h2);

  // Cara.
  const C = M.cara;
  ctx.cara(g, { ...C, z: zf });

  // Lentes: aros, puente y patillas que corren por la tapa y doblan el canto hacia atrás.
  const Le = M.lentes, zl = zf + C.r * 0.42;
  for (const lado of [-1, 1]) {
    const aro = ctx.malla(new THREE.TorusGeometry(Le.r, Le.grueso, 14, 48), negro);
    aro.position.set(cx + lado * C.sep, C.y, zl);
    g.add(aro);
    const x0 = cx + lado * (C.sep + Le.r), xb = lado * (W / 2 + 0.012), y = C.y + 0.02;
    const curva = new THREE.CatmullRomCurve3([
      new THREE.Vector3(x0, y, zl),
      new THREE.Vector3((x0 + xb) / 2, y, zf + Le.patilla * 1.1),
      new THREE.Vector3(xb - lado * 0.025, y, zf + Le.patilla * 0.6),
      new THREE.Vector3(xb + lado * Le.costado, y, zf - 0.08),
      new THREE.Vector3(xb + lado * Le.costado, y - 0.01, Le.atras)
    ], false, 'centripetal');
    g.add(ctx.malla(new THREE.TubeGeometry(curva, 40, Le.patilla / 2, 10), negro));
  }
  const puente = ctx.malla(new THREE.TorusGeometry(C.sep - Le.r + 0.01, Le.grueso * 0.8, 10, 24, Math.PI), negro);
  puente.position.set(cx, C.y + Le.puente, zl);
  g.add(puente);

  // Lápiz tras la «oreja»: tendido sobre el canto derecho, atrapado bajo la patilla.
  const P = M.lapiz, lapiz = new THREE.Group();
  const cuerpo = ctx.malla(new THREE.CylinderGeometry(P.r, P.r, P.largo - P.punta, 20), lima);
  const madera = ctx.malla(new THREE.CylinderGeometry(P.r * 0.3, P.r, P.punta * 0.75, 20), papel);
  madera.position.y = (P.largo - P.punta) / 2 + P.punta * 0.375;
  const mina = ctx.malla(new THREE.SphereGeometry(P.r * 0.32, 12, 8), negro);
  mina.position.y = (P.largo - P.punta) / 2 + P.punta * 0.8;
  const goma = ctx.malla(new THREE.CapsuleGeometry(P.r * 0.98, P.r * 0.6, 6, 20), ctx.mat(ctx.oscuro(color, 0.5)));
  goma.position.y = -(P.largo - P.punta) / 2 - P.r * 0.3;
  lapiz.add(cuerpo, madera, mina, goma);
  lapiz.rotation.x = Math.PI / 2 + P.giro;          // la punta (+y) mira hacia +z y un poco abajo
  lapiz.position.set(xHojas1 + 0.012 + P.r, P.y, P.z);   // apoyado en el canto de las hojas
  g.add(lapiz);

  // Corbatita lima: dos alas gorditas y un nudo.
  const Co = M.corbata;
  for (const lado of [-1, 1]) {
    const ala = ctx.malla(new THREE.SphereGeometry(1, 24, 16), lima);
    ala.scale.set(Co.ala * 0.62, Co.alto, Co.alto * 0.55);
    ala.position.set(cx + lado * Co.ala * 0.55, Co.y, zf + 0.01);
    ala.rotation.z = lado * 0.12;
    g.add(ala);
  }
  const nudo = ctx.malla(new THREE.SphereGeometry(Co.nudo, 20, 14), lima);
  nudo.scale.z = 0.8; nudo.position.set(cx, Co.y, zf + 0.03);
  g.add(nudo);

  ctx.patas(g, { y: -H / 2, z: 0, ...M.patas });
  return g;
}
