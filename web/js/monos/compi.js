/* Compi en 3D. Este archivo es solo de Compi: medidas arriba, forma en construir(ctx).
   ctx trae three, el color y las piezas compartidas, patas incluidas (ver web/js/monos3d.js, «ctx»).
   Devuelve un THREE.Group con el frente hacia +z y arriba +y, de unas 2 unidades de alto con las patas;
   monos3d lo centra, lo encuadra, le pone sombra y lo anima (patas incluidas). */

/* Compi: una balanza de dos platillos. El cuerpo (con cara) es la campana de la base; de ella sube la
   columna con el brazo y una perilla arriba. El brazo está levemente inclinado:
   el platillo izquierdo carga dos bloques lima y baja, el derecho carga uno y sube. Cada platillo cuelga
   de tres varillas que se juntan en un gancho bajo la punta del brazo. */
export const MEDIDAS = {
  cuerpo: { r: 0.5, alto: 0.62, forma: 2.3, filete: 0.07 },   // campana: radio, alto, forma (2 = cúpula; más = más gorda), canto de abajo
  cuello: { r: 0.15, alto: 0.06 },                    // botón redondo donde la columna entra al cuerpo
  columna: { r: 0.1, alto: 0.34 },                     // desde la cima del cuerpo hasta el eje del brazo
  brazo: { largo: 1.82, r: 0.1, inclina: 0.08 } ,      // inclina: rad; positivo = baja el platillo izquierdo
  remate: 0.13,                                       // bolitas en las puntas del brazo
  perilla: 0.14,
  platillo: { r: 0.33, hondo: 0.14, grosor: 0.05, cuelga: 0.66, hilo: 0.024, gancho: 0.05 },   // cuelga: de la punta del brazo al borde
  carga: { lado: 0.18, alto: 0.22, bisel: 0.04, hueco: 0.16, izq: 2, der: 1 }, // bloques lima en cada platillo (1 o 2: caben bajo las varillas)
  cara: { y: 0.3, sep: 0.165, r: 0.14, bocaY: 0.15, boca: 0.095, asienta: 0.8 },   // asienta: 0 = ojos mirando al frente, 1 = según la superficie
  patas: { sep: 0.26, largo: 0.36 }
};

export function construir(ctx) {
  const { THREE, color } = ctx, { LIMA } = ctx.colores;
  const M = MEDIDAS, g = new THREE.Group();
  const cuerpo = ctx.mat(color), fierro = ctx.mat(ctx.oscuro(color, 0.78)), lima = ctx.mat(LIMA);
  const V = (x, y, z) => new THREE.Vector3(x, y, z);

  // Varilla (cilindro) entre dos puntos.
  const varilla = (a, b, r, mat) => {
    const d = b.clone().sub(a), m = ctx.malla(new THREE.CylinderGeometry(r, r, d.length(), 10), mat);
    m.position.copy(a).add(b).multiplyScalar(0.5);
    m.quaternion.setFromUnitVectors(V(0, 1, 0), d.normalize());
    return m;
  };

  /* Cuerpo: campana de perfil superelíptico (más gorda de hombros que una cúpula) y canto inferior redondeado. */
  const C = M.cuerpo, fil = C.filete;
  const radio = y => C.r * Math.pow(Math.max(0, 1 - Math.pow(Math.max(y, 0) / C.alto, C.forma)), 1 / C.forma);
  const perfil = [V(0, 0, 0), V(radio(fil) - fil, 0, 0)];
  for (let i = 1; i <= 8; i++) {                       // canto: cuarto de círculo de la base a la pared
    const a = (i / 8) * Math.PI / 2;
    perfil.push(V(radio(fil) - fil + fil * Math.sin(a), fil - fil * Math.cos(a), 0));
  }
  for (let i = 1; i <= 40; i++) { const y = fil + (C.alto - fil) * (1 - Math.cos((i / 40) * Math.PI / 2)) ** 0.9; perfil.push(V(radio(y), y, 0)); }
  perfil.push(V(0, C.alto, 0));
  g.add(ctx.malla(new THREE.LatheGeometry(perfil.map(p => new THREE.Vector2(p.x, p.y)), 72), cuerpo));

  /* Columna, cuello y eje. */
  const K = M.columna, yEje = C.alto + K.alto;
  const cuello = ctx.malla(new THREE.SphereGeometry(M.cuello.r, 28, 14), fierro);
  cuello.scale.y = M.cuello.alto / M.cuello.r; cuello.position.y = C.alto - 0.01;
  const col = ctx.malla(new THREE.CylinderGeometry(K.r, K.r, K.alto, 20), fierro);
  col.position.y = C.alto + K.alto / 2;
  g.add(cuello, col);

  /* Brazo inclinado, con remates, eje y perilla. */
  const B = M.brazo, brazo = new THREE.Group();
  brazo.position.y = yEje; brazo.rotation.z = B.inclina;
  const barra = ctx.malla(new THREE.CapsuleGeometry(B.r, B.largo, 8, 20), fierro);
  barra.rotation.z = Math.PI / 2;
  brazo.add(barra);
  for (const lado of [-1, 1]) {
    const bola = ctx.malla(new THREE.SphereGeometry(M.remate, 20, 14), fierro);
    bola.position.x = lado * B.largo / 2;
    brazo.add(bola);
  }
  g.add(brazo);
  const perilla = ctx.malla(new THREE.SphereGeometry(M.perilla, 24, 16), cuerpo);
  perilla.position.y = yEje + B.r + M.perilla * 0.55;
  g.add(perilla);

  /* Platillos: cuencos macizos (pared con grosor y labio redondo), colgados de tres varillas y un gancho. */
  const P = M.platillo, t = P.grosor, perfilPlato = [];
  for (let i = 0; i <= 16; i++) { const a = (i / 16) * Math.PI / 2; perfilPlato.push(new THREE.Vector2(P.r * Math.sin(a), P.hondo * (1 - Math.cos(a)))); }    // por fuera
  for (let i = 1; i < 10; i++) { const a = (i / 10) * Math.PI; perfilPlato.push(new THREE.Vector2(P.r - t / 2 + (t / 2) * Math.cos(a), P.hondo + (t / 2) * Math.sin(a))); }   // labio
  for (let i = 16; i >= 0; i--) { const a = (i / 16) * Math.PI / 2; perfilPlato.push(new THREE.Vector2((P.r - t) * Math.sin(a), t + (P.hondo - t) * (1 - Math.cos(a)))); }   // por dentro
  const geoPlato = new THREE.LatheGeometry(perfilPlato, 56);

  const Q = M.carga, bloque = ctx.extruir(ctx.rectRedondo(Q.lado, Q.lado, Q.bisel), Q.lado, Q.bisel * 0.5, 3);
  brazo.updateMatrix();
  for (const lado of [-1, 1]) {
    const punta = V(lado * B.largo / 2, 0, 0).applyMatrix4(brazo.matrix);   // punta del brazo en coordenadas del grupo
    const yGancho = punta.y - M.remate - P.gancho, yBorde = punta.y - P.cuelga;
    const gancho = ctx.malla(new THREE.TorusGeometry(P.gancho, P.hilo * 1.3, 8, 20), fierro);
    gancho.position.set(punta.x, punta.y - M.remate - P.gancho * 0.4, 0);
    const nudo = V(punta.x, yGancho - P.gancho * 0.4, 0);
    g.add(gancho);
    for (const ang of [Math.PI / 6, Math.PI * 5 / 6, -Math.PI / 2]) {           // dos al frente, una atrás
      const borde = V(punta.x + (P.r - t / 2) * Math.cos(ang), yBorde + P.hondo, (P.r - t / 2) * Math.sin(ang));
      g.add(varilla(nudo, borde, P.hilo, fierro));
    }
    const plato = ctx.malla(geoPlato, cuerpo);
    plato.position.set(punta.x, yBorde, 0);
    g.add(plato);

    // Bloques en el fondo, lado a lado; cada uno se apoya donde el cuenco lo toca por fuera.
    const fondo = x => t + (P.hondo - t) * (1 - Math.sqrt(Math.max(0, 1 - (x / (P.r - t)) ** 2)));
    const n = Math.min(lado < 0 ? Q.izq : Q.der, 2);
    for (let i = 0; i < n; i++) {
      const b = ctx.malla(bloque, lima), x = n === 1 ? 0 : (i - 0.5) * Q.lado * (1 + Q.hueco);
      b.scale.y = Q.alto / Q.lado;
      b.position.set(punta.x + x, yBorde + fondo(Math.abs(x) + Q.lado / 2) + Q.alto / 2, 0);
      b.rotation.y = n === 1 ? 0.2 : [0.08, -0.08][i];
      g.add(b);
    }
  }

  // Cara sobre la campana: z en la superficie a esa altura.
  const F = M.cara, sobre = (x, y) => Math.sqrt(Math.max(radio(y) ** 2 - x * x, 0));
  ctx.cara(g, { ...F, z: sobre(F.sep, F.y) - F.r * 0.2, bocaZ: sobre(0, F.bocaY - F.boca) + 0.01 });   // la sonrisa toca la superficie en su punto más bajo
  // Cada ojo se orienta según la superficie (la base solo le cambia scale.y al parpadear): así no se hunde por el lado de adentro.
  const pendiente = (radio(F.y + 0.01) - radio(F.y - 0.01)) / 0.02;
  g.userData.cara.ojos.forEach((ojo, i) => {
    ojo.rotation.set(Math.atan(pendiente) * F.asienta, (i ? 1 : -1) * Math.asin(F.sep / radio(F.y)) * F.asienta, 0, 'YXZ');
  });

  ctx.patas(g, { y: 0, ...M.patas });
  return g;
}
