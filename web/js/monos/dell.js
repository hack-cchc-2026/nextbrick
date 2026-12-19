/* Dell en 3D. Este archivo es solo de Dell: medidas arriba, forma en construir(ctx).
   ctx trae three, el color y las piezas compartidas, patas incluidas (ver web/js/monos3d.js, «ctx»).
   Devuelve un THREE.Group con el frente hacia +z y arriba +y, de unas 2 unidades de alto con las patas;
   monos3d lo centra, lo encuadra, le pone sombra y lo anima (patas incluidas). */

/* Dell (de «delegar»): un martillo de juez con peluca blanca de rulos.
   Se para como un mazo en T: arriba la cabeza, un barril acostado a lo ancho, apenas abombado y de cantos
   redondos, que lleva la cara al frente y dos anillos torneados cerca de cada punta; abajo, de frente, el mango
   de madera baja derecho desde la panza, se ensancha y termina en una perilla achatada de donde salen las patas.
   Peluca: rulos de adelante hacia atrás con la punta a la vista: una fila sobre el lomo (copete) y,
   en cada punta del barril, una cascada de tres que tapa la mitad de arriba de la punta. */
export const MEDIDAS = {
  cuerpo: { aclara: 0.02 },                               // cuánto se aclara ctx.color hacia blanco para que se lea el volumen
  cabeza: { largo: 1.24, r: 0.46, panza: 0.05, canto: 0.11 },   // panza: cuánto más angosto en las puntas (fracción de r); canto: radio del redondeo de la punta
  anillo: { desde: 0.13, sep: 0.075, grosor: 0.022, color: '#5A5A66' },   // desde: distancia del primer anillo a la punta; sep: entre los dos anillos
  mango: { largo: 0.5, r: 0.09, ensancha: 1.3, inclina: 0, collar: 0.13, pomo: { r: 0.18, ancho: 1.25, alto: 0.72 }, color: '#9A6232' },
  // mango hacia abajo desde el centro del barril: largo visible bajo el barril; r arriba, ensancha: cuánto más grueso abajo;
  // inclina: rad, gira todo el mazo (cabeza incluida) para que quede en diagonal; collar: anillo torneado bajo la cabeza;
  // pomo: la perilla de la punta, achatada (ancho en x, alto en y como fracción de r), de donde nacen las patas
  peluca: {
    color: '#FFFFFF',
    ranura: { r: 0.52, grosor: 0.1, color: '#D8D4C8' },   // el aro de la punta de cada rulo, en fracciones del radio del rulo
    copete: { rulos: 5, ancho: 0.5, r: 0.12, largo: 0.6, z: -0.05, hunde: 0.05, arco: 0.03, cabecea: -0.12 },
    // ancho: x del rulo de cada extremo; hunde: cuánto entra cada rulo en el barril; arco: cuánto más alto el del centro; cabecea: rad, baja la punta
    cascada: { rulos: 3, r: 0.115, largo: 0.5, acorta: 0.05, achica: 0.08, arriba: 0.72, paso: 0.2, afuera: 0.05, z: -0.03 }
    // a cada punta: arriba: y del primero (fracción de r); paso: bajada entre rulos; afuera: cuánto sobresale de la punta
  },
  cara: { y: 0.02, sep: 0.22, r: 0.165, bocaY: -0.2, boca: 0.12, bocaColor: '#FFFFFF' },
  patas: { sep: 0.15, largo: 0.3 }
};

export function construir(ctx) {
  const { THREE } = ctx;
  const M = MEDIDAS, K = M.cabeza, g = new THREE.Group();
  const color = '#' + new THREE.Color(ctx.color).lerp(new THREE.Color('#ffffff'), M.cuerpo.aclara).getHexString();
  const media = K.largo / 2;

  // Radio de la superficie del barril a la distancia x del centro (sin contar el redondeo de la punta).
  const radio = x => K.r * (1 - K.panza * (x / media) ** 2);

  // Barril: perfil torneado (eje y) con panza y punta redondeada; luego se acuesta a lo ancho.
  const perfil = [], c = K.canto, rc = radio(media - c);
  perfil.push(new THREE.Vector2(0, -media));
  for (let i = 0; i <= 8; i++) {                                   // canto de abajo: cuarto de círculo
    const a = (i / 8) * Math.PI / 2;
    perfil.push(new THREE.Vector2(rc - c + c * Math.sin(a), -media + c - c * Math.cos(a)));
  }
  for (let i = 1; i < 24; i++) {                                    // panza
    const y = -media + c + (i / 24) * (K.largo - 2 * c);
    perfil.push(new THREE.Vector2(radio(y), y));
  }
  for (let i = 0; i <= 8; i++) {                                   // canto de arriba
    const a = (i / 8) * Math.PI / 2;
    perfil.push(new THREE.Vector2(rc - c + c * Math.cos(a), media - c + c * Math.sin(a)));
  }
  perfil.push(new THREE.Vector2(0, media));
  const barril = ctx.malla(new THREE.LatheGeometry(perfil, 64), ctx.mat(color));
  barril.rotation.z = Math.PI / 2;
  g.add(barril);

  // Anillos torneados cerca de cada punta.
  const A = M.anillo, matAnillo = ctx.mat(A.color);
  for (const lado of [-1, 1]) for (const k of [0, 1]) {
    const x = media - A.desde - k * A.sep;
    const an = ctx.malla(new THREE.TorusGeometry(radio(x), A.grosor, 10, 64), matAnillo);
    an.rotation.y = Math.PI / 2; an.position.x = lado * x;
    g.add(an);
  }

  // Mango: baja derecho desde la panza del barril, de frente, y se ensancha hasta una perilla achatada.
  const H = M.mango, madera = ctx.mat(H.color);
  const palo = ctx.malla(new THREE.CylinderGeometry(H.r, H.r * H.ensancha, H.largo + K.r * 0.5, 24), madera);
  palo.position.y = -K.r - H.largo / 2 + K.r * 0.25;
  const collar = ctx.malla(new THREE.SphereGeometry(H.collar, 24, 16), madera);
  collar.scale.y = 0.5; collar.position.y = -radio(0) + 0.01;
  const pomo = ctx.malla(new THREE.SphereGeometry(H.pomo.r, 28, 18), madera);
  pomo.scale.set(H.pomo.ancho, H.pomo.alto, 1);
  const yPomo = -K.r - H.largo;
  pomo.position.y = yPomo;
  g.add(palo, collar, pomo);

  // Peluca: todos los rulos son rollos de adelante hacia atrás (eje z) con la punta plana al frente
  // y una ranura en espiral sugerida (un aro gris claro), para que se lean como rulos y no como bolitas.
  const P = M.peluca, blanca = ctx.mat(P.color), ranura = ctx.mat(P.ranura.color);
  const rulo = (largo, r) => {
    const f = r * 0.4, h = largo / 2, pts = [new THREE.Vector2(0, -h)];
    for (let i = 0; i <= 6; i++) { const a = (i / 6) * Math.PI / 2; pts.push(new THREE.Vector2(r - f + f * Math.sin(a), -h + f - f * Math.cos(a))); }
    for (let i = 0; i <= 6; i++) { const a = (i / 6) * Math.PI / 2; pts.push(new THREE.Vector2(r - f + f * Math.cos(a), h - f + f * Math.sin(a))); }
    pts.push(new THREE.Vector2(0, h));
    const geo = new THREE.LatheGeometry(pts, 32);
    geo.rotateX(Math.PI / 2);                                       // eje y → eje z, punta plana hacia +z
    const o = new THREE.Group(), cuerpo = ctx.malla(geo, blanca);
    const R = P.ranura, aro = ctx.malla(new THREE.TorusGeometry(r * R.r, r * R.grosor, 8, 32), ranura);
    aro.position.z = h; aro.scale.z = 0.6;
    o.add(cuerpo, aro);
    return o;
  };
  // Copete: una fila de rulos a lo ancho sobre el lomo, un poco más altos al centro.
  const C = P.copete;
  for (let i = 0; i < C.rulos; i++) {
    const t = i / (C.rulos - 1), x = (t - 0.5) * 2 * C.ancho;
    const ru = rulo(C.largo, C.r);
    ru.position.set(x, radio(x) + C.r - C.hunde + C.arco * (1 - (2 * t - 1) ** 2), C.z);
    ru.rotation.x = C.cabecea;
    g.add(ru);
  }
  // Cascadas: en cada punta del barril, rulos apilados hacia abajo que se achican.
  const S = P.cascada;
  for (const lado of [-1, 1]) for (let i = 0; i < S.rulos; i++) {
    const r = S.r * (1 - S.achica * i);
    const ru = rulo(S.largo - i * S.acorta, r);
    ru.position.set(lado * (media + S.afuera), S.arriba * K.r - i * S.paso, S.z);
    g.add(ru);
  }

  // Cara sobre el barril (la superficie apenas cambia con x: se usa el radio en x = sep).
  const F = M.cara, rs = radio(F.sep), sobre = y => Math.sqrt(Math.max(rs ** 2 - y * y, 0));
  ctx.cara(g, { ...F, z: sobre(F.y) - F.r * 0.22, bocaZ: Math.sqrt(Math.max(K.r ** 2 - F.bocaY ** 2, 0)) - 0.004 });

  ctx.patas(g, { y: yPomo - H.pomo.r * H.pomo.alto * 0.6, ...M.patas });
  return g;
}
