/* Cady en 3D. Este archivo es solo de Cady: medidas arriba, forma en construir(ctx).
   ctx trae three, el color y las piezas compartidas, patas incluidas (ver web/js/monos3d.js, «ctx»).
   Devuelve un THREE.Group con el frente hacia +z y arriba +y, de unas 2 unidades de alto con las patas;
   monos3d lo centra, lo encuadra, le pone sombra y lo anima (patas incluidas). */

/* Cady: la que dibuja y verifica la vivienda en el lote. Una letra «A» de dibujo técnico, gorda y extruida,
   de cantos redondeados: punta achatada, ojo triangular arriba, travesaño alto donde va la cara y un arco
   entre las dos piernas de la letra, que se paran sobre las patitas. A su lado, flotando sobre la esquina,
   el cursor de CAD: una cruz fina con el cuadradito de selección al centro, relleno de lima. */
export const MEDIDAS = {
  letra: {
    alto: 1.45, base: 1.5, punta: 0.56, grosor: 0.44, bisel: 0.07,   // base y punta: ancho abajo y arriba
    pierna: 0.45,                                                      // ancho de cada pierna de la A en el suelo
    arco: { y: -0.37, ancho: 0.4 },                                    // hueco entre las piernas: alto de su techo y ancho arriba
    ojo: { abajo: 0.22, arriba: 0.6, ancho: 0.52 },                    // hueco triangular sobre el travesaño (y desde el centro)
    radio: { pie: 0.1, arco: 0.16, piso: 0.08, punta: 0.14, ojo: 0.1 }    // redondeo de cada esquina; las cóncavas (arco) y el ojo, más que el bisel
  },
  cursor: { x: 0.56, y: 0.56, z: 0.08, brazo: 0.29, trazo: 0.042, caja: 0.22, borde: 0.034 },
  // centro de la cruz (z: delante de la cara frontal); brazo: largo desde el centro; caja: lado del cuadradito
  cara: { y: -0.03, sep: 0.2, r: 0.15, bocaY: -0.22, boca: 0.1, bocaColor: '#FFFFFF' },
  patas: { largo: 0.32 }                                               // sep: sale de la letra (bajo cada pierna)
};

export function construir(ctx) {
  const { THREE, color } = ctx, { TINTA, LIMA } = ctx.colores;
  const M = MEDIDAS, L = M.letra, g = new THREE.Group();
  const yA = -L.alto / 2, yP = L.alto / 2, xA = L.base / 2, xP = L.punta / 2, zf = L.grosor / 2;
  const tinta = ctx.mat(TINTA);

  // Letra: contorno con el arco entre las piernas y el ojo triangular como hueco; todas las esquinas redondas.
  const R = L.radio, xArco = xA - L.pierna, Ar = L.arco;
  const letra = ctx.poligonoRedondo([
    [-xA, yA, R.pie], [-xArco, yA, R.piso], [-Ar.ancho / 2, Ar.y, R.arco],
    [Ar.ancho / 2, Ar.y, R.arco], [xArco, yA, R.piso], [xA, yA, R.pie],
    [xP, yP, R.punta], [-xP, yP, R.punta]
  ]);
  const O = L.ojo;
  letra.holes.push(ctx.poligonoRedondo([[-O.ancho / 2, O.abajo, R.ojo], [O.ancho / 2, O.abajo, R.ojo], [0, O.arriba, R.ojo]], THREE.Path));
  g.add(ctx.malla(ctx.extruir(letra, L.grosor, L.bisel, 3), ctx.mat(color)));

  // Cara en el travesaño.
  ctx.cara(g, { ...M.cara, z: zf });

  // Cursor de CAD: cruz fina (dos cápsulas que comparten geometría) y el cuadradito de selección, relleno de lima.
  const C = M.cursor, cursor = new THREE.Group();
  const barra = new THREE.CapsuleGeometry(C.trazo / 2, 2 * C.brazo - C.trazo, 4, 8);
  for (const giro of [0, Math.PI / 2]) {
    const b = ctx.malla(barra, tinta);
    b.rotation.z = giro; b.scale.z = 0.6;
    cursor.add(b);
  }
  const caja = ctx.rectRedondo(C.caja, C.caja, C.borde * 0.6);
  caja.holes.push(ctx.rectRedondo(C.caja - 2 * C.borde, C.caja - 2 * C.borde, C.borde * 0.2));
  cursor.add(ctx.malla(ctx.extruir(caja, C.trazo * 0.6, 0, 1), tinta));
  const relleno = ctx.malla(new THREE.PlaneGeometry(C.caja - C.borde, C.caja - C.borde), ctx.mat(LIMA));
  relleno.position.z = -C.trazo * 0.15;               // detrás de la cruz, dentro del marco
  cursor.add(relleno);
  cursor.position.set(C.x, C.y, zf + C.z);
  g.add(cursor);

  ctx.patas(g, { y: yA, sep: xA - L.pierna / 2, ...M.patas });
  return g;
}
