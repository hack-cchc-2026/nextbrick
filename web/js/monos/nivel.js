/* Nivel en 3D. Este archivo es solo de nivel: medidas arriba, forma en construir(ctx).
   ctx trae three, el color y las piezas compartidas (ver web/js/monos3d.js, «ctx»).
   Devuelve un THREE.Group con el frente hacia +z y arriba +y, de unas 2 unidades de alto;
   monos3d lo centra, lo encuadra, le pone sombra y lo anima. */

/* Nivel: barra gorda y corta de cantos redondeados, con tapas de goma en los extremos
   y la ampolla lima al centro (tubo con su burbuja y dos marcas). */
export const MEDIDAS = {
  largo: 2.1, alto: 0.92, grosor: 0.62, radio: 0.16, bisel: 0.14,
  aclarar: 0.07,                       // 0 = ctx.color tal cual; sube para que el toon muestre las caras
  topes: { ancho: 0.3, sobra: 0.07, radio: 0.07, bisel: 0.08, color: '#1B1B21' },
  ampolla: { ancho: 0.58, r: 0.14, y: 0.14, marco: 0.06, marcoColor: '#1B1B21', burbuja: 0.065, marcas: 0.12 },
  cara: { y: 0.1, sep: 0.56, r: 0.19, bocaY: -0.17, boca: 0.15, bocaColor: '#ffffff' }
};

export function construir(ctx) {
  const { THREE, color } = ctx, { TINTA, BLANCO, LIMA } = ctx.colores;
  const M = MEDIDAS, g = new THREE.Group();
  const cuerpoColor = '#' + new THREE.Color(color).lerp(new THREE.Color(BLANCO), M.aclarar).getHexString();

  // cuerpo
  g.add(ctx.malla(ctx.extruir(ctx.rectRedondo(M.largo - 2 * M.bisel, M.alto - 2 * M.bisel, M.radio), M.grosor, M.bisel), ctx.mat(cuerpoColor)));
  const z = M.grosor / 2;

  // tapas de goma: un poco más grandes que el cuerpo, abrazan los extremos
  const T = M.topes, tope = ctx.mat(T.color);
  for (const lado of [-1, 1]) {
    const w = T.ancho - 2 * T.bisel, h = M.alto + 2 * T.sobra - 2 * T.bisel;
    const t = ctx.malla(ctx.extruir(ctx.rectRedondo(w, h, Math.min(T.radio, w / 2 - 0.001)), M.grosor + 2 * T.sobra, T.bisel, 5), tope);
    t.position.x = lado * (M.largo / 2 - T.ancho / 2 + 0.02);
    g.add(t);
  }

  // ampolla: placa oscura y un tubo lima que sobresale, con burbuja y marcas
  const A = M.ampolla, largoTubo = A.ancho - 2 * A.r;
  const placa = ctx.malla(ctx.extruir(ctx.rectRedondo(A.ancho + 2 * A.marco, 2 * (A.r + A.marco), A.r + A.marco), 0.08, 0.02, 3), ctx.mat(A.marcoColor));
  placa.position.set(0, A.y, z + 0.01);
  const tubo = ctx.malla(new THREE.CapsuleGeometry(A.r, largoTubo, 8, 24), ctx.mat(LIMA));
  tubo.rotation.z = Math.PI / 2;
  const zTubo = z + 0.03;
  tubo.position.set(0, A.y, zTubo);
  const burbuja = ctx.malla(new THREE.SphereGeometry(A.burbuja, 24, 16), ctx.mat(BLANCO));
  const yb = A.r * 0.3;
  burbuja.scale.set(1.8, 0.95, 0.55);
  burbuja.position.set(0, A.y + yb, zTubo + Math.sqrt(A.r * A.r - yb * yb));
  g.add(placa, tubo, burbuja);
  for (const lado of [-1, 1]) {
    const anillo = ctx.malla(new THREE.TorusGeometry(A.r + 0.002, 0.014, 8, 32), ctx.plano(TINTA));
    anillo.rotation.y = Math.PI / 2;
    anillo.position.set(lado * A.marcas, A.y, zTubo);
    g.add(anillo);
  }

  ctx.cara(g, { ...M.cara, z });
  return g;
}
