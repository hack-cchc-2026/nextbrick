/* Huincha en 3D. Este archivo es solo de huincha: medidas arriba, forma en construir(ctx).
   ctx trae three, el color y las piezas compartidas (ver web/js/monos3d.js, «ctx»).
   Devuelve un THREE.Group con el frente hacia +z y arriba +y, de unas 2 unidades de alto;
   monos3d lo centra, lo encuadra, le pone sombra y lo anima. */

/* Huincha: caja gruesa de cantos muy redondeados salvo la esquina de abajo a la derecha, por donde
   sale la cinta. Goma oscura alrededor del canto, tapa redonda al frente con la cara encima,
   botón de freno arriba. La cinta sale ancha y algo inclinada hacia la cámara
   para que se lean las marcas, y termina en un gancho en L. */
export const MEDIDAS = {
  ancho: 1.5, alto: 1.42, grosor: 0.8, radio: 0.5, radioSalida: 0.2, bisel: 0.14,
  goma: { sale: 0.045, grosor: 0.2, bisel: 0.06 },                 // franja oscura alrededor del canto
  tapa: { r: 0.56, alto: 0.05, x: -0.06, y: 0.06, anillo: 0.02 },  // tapa central redonda (con la cara)
  boca: { ancho: 0.14, alto: 0.12 },                                // ranura oscura por donde sale la cinta
  cinta: { largo: 0.78, ancho: 0.5, grosor: 0.04, y: -0.56, inclina: 0.5, copa: 0.35, paso: 0.075 },
  gancho: { alto: 0.16, sobre: 0.06, grosor: 0.06, remache: 0.11 },
  freno: { ancho: 0.4, alto: 0.11, fondo: 0.26, x: -0.12 },        // botón de freno arriba (lima)
  cara: { x: -0.06, y: 0.12, sep: 0.26, r: 0.17, bocaY: -0.17 }
};

/* Rectángulo centrado con radio propio en cada esquina: [abajo-izq, abajo-der, arriba-der, arriba-izq]. */
function rectEsquinas(THREE, w, h, [ai, ad, rd, ri]) {
  const s = new THREE.Shape(), x = -w / 2, y = -h / 2;
  s.moveTo(x + ai, y);
  s.lineTo(x + w - ad, y); if (ad > 0) s.absarc(x + w - ad, y + ad, ad, -Math.PI / 2, 0);
  s.lineTo(x + w, y + h - rd); if (rd > 0) s.absarc(x + w - rd, y + h - rd, rd, 0, Math.PI / 2);
  s.lineTo(x + ri, y + h); if (ri > 0) s.absarc(x + ri, y + h - ri, ri, Math.PI / 2, Math.PI);
  s.lineTo(x, y + ai); if (ai > 0) s.absarc(x + ai, y + ai, ai, Math.PI, Math.PI * 1.5);
  return s;
}

export function construir(ctx) {
  const { THREE, color } = ctx, { TINTA, PAPEL, LIMA } = ctx.colores;
  const M = MEDIDAS, g = new THREE.Group();
  const cuerpo = ctx.mat(color), oscuro = ctx.mat('#2A2A31'), tinta = ctx.mat(TINTA);
  const esquinas = d => [M.radio - d, M.radioSalida - d, M.radio - d, M.radio - d].map(r => Math.max(r, 0.005));

  // Caja y goma: misma silueta; la goma asoma un poco por el canto, al medio del grosor.
  const caja = ctx.malla(ctx.extruir(rectEsquinas(THREE, M.ancho - 2 * M.bisel, M.alto - 2 * M.bisel, esquinas(M.bisel)), M.grosor, M.bisel), cuerpo);
  const Gm = M.goma, dg = Gm.bisel - Gm.sale;
  const goma = ctx.malla(ctx.extruir(rectEsquinas(THREE, M.ancho - 2 * dg, M.alto - 2 * dg, esquinas(dg)), Gm.grosor, Gm.bisel, 4), oscuro);
  g.add(caja, goma);

  // Tapa central redonda al frente, con un anillo de tinta; la cara va encima.
  const P = M.tapa, frente = M.grosor / 2;
  const disco = new THREE.Shape(); disco.absarc(0, 0, P.r - P.alto, 0, Math.PI * 2);
  const tapa = ctx.malla(ctx.extruir(disco, P.alto * 2, P.alto, 4), cuerpo);
  tapa.position.set(P.x, P.y, frente);
  const anillo = ctx.malla(new THREE.TorusGeometry(P.r + P.anillo * 0.6, P.anillo, 10, 64), tinta);
  anillo.position.set(P.x, P.y, frente);
  anillo.scale.z = 0.5;
  g.add(tapa, anillo);

  // Ranura de salida en la esquina recta de abajo.
  const T = M.cinta, B = M.boca, xs = M.ancho / 2;
  const boca = ctx.malla(ctx.extruir(ctx.rectRedondo(B.ancho, B.alto, 0.04), T.ancho + 0.1, 0.03, 3), oscuro);
  boca.position.set(xs - B.ancho / 2 + 0.06, T.y, 0);
  g.add(boca);

  // Cinta: sale ancha, en copa (bordes levantados) e inclinada hacia la cámara.
  const cinta = new THREE.Group();
  cinta.position.set(xs + 0.05, T.y, 0);
  cinta.rotation.x = T.inclina;
  g.add(cinta);
  const curva = z => T.copa * z * z;
  const geo = new THREE.BoxGeometry(T.largo, T.grosor, T.ancho, 1, 1, 14);
  const p = geo.attributes.position;
  for (let i = 0; i < p.count; i++) p.setY(i, p.getY(i) + curva(p.getZ(i)));
  geo.translate(T.largo / 2, 0, 0); geo.computeVertexNormals();
  cinta.add(ctx.malla(geo, ctx.mat(PAPEL)));
  // Marcas: corta, corta, media, corta, corta, larga…; salen desde el borde de adelante.
  const n = Math.floor((T.largo - 0.08) / T.paso);
  for (let i = 1; i <= n; i++) {
    const largo = T.ancho * (i % 5 === 0 ? 0.62 : i % 5 === 3 ? 0.4 : 0.24), ancho = i % 5 === 0 ? 0.028 : 0.018;
    const z = T.ancho / 2 - largo / 2 - 0.02;
    const m = ctx.malla(new THREE.BoxGeometry(ancho, 0.012, largo), tinta);
    m.position.set(i * T.paso, T.grosor / 2 + curva(z) + 0.002, z);
    cinta.add(m);
  }

  // Gancho en L: placa que baja (y asoma un poco arriba) más el remache sobre la cinta.
  const Gc = M.gancho, xf = T.largo;
  const placa = ctx.malla(ctx.extruir(ctx.rectRedondo(Gc.grosor, Gc.alto + Gc.sobre, 0.025), T.ancho + 0.06, 0.02, 2), oscuro);
  placa.position.set(xf + Gc.grosor / 2, -(Gc.alto - Gc.sobre) / 2, 0);
  placa.rotation.x = -T.inclina;                                  // el gancho cae vertical aunque la cinta se incline
  const remache = ctx.malla(ctx.extruir(ctx.rectRedondo(Gc.remache, 0.03, 0.012), T.ancho * 0.8, 0.01, 2), oscuro);
  remache.position.set(xf - Gc.remache / 2, T.grosor / 2 + 0.012, 0);
  cinta.add(placa, remache);

  // Botón de freno arriba, adelante.
  const F = M.freno;
  const freno = ctx.malla(ctx.extruir(ctx.rectRedondo(F.ancho, F.alto * 2, F.alto * 0.9), F.fondo, 0.04, 3), ctx.mat(LIMA));
  freno.position.set(F.x, M.alto / 2 - 0.03, frente - F.fondo / 2 - 0.08);
  g.add(freno);

  ctx.cara(g, { ...M.cara, z: frente + P.alto * 2 - 0.01 });
  return g;
}
