/* Cady en 3D. Este archivo es solo de Cady: medidas arriba, forma en construir(ctx).
   ctx trae three, el color y las piezas compartidas, patas incluidas (ver web/js/monos3d.js, «ctx»).
   Devuelve un THREE.Group con el frente hacia +z y arriba +y, de unas 2 unidades de alto con las patas;
   monos3d lo centra, lo encuadra, le pone sombra y lo anima (patas incluidas). */

/* Cady: la de CAD. Una «A» de dibujo técnico gorda: prisma triangular de cantos redondeados, más alto
   que ancho, con su contraforma triangular calada arriba y blanca por dentro. Cara en la mitad de abajo.
   Arriba a la derecha flota un cursor de CAD genérico: cruz de dos barras finas con el cuadro de
   selección al centro (marco oscuro, blanco adentro). No es el logo de ninguna marca. */
export const MEDIDAS = {
  ancho: 1.42, alto: 1.6, grosor: 0.56, bisel: 0.065,
  radio: { punta: 0.13, base: 0.14 },                  // cantos del triángulo (vistos de frente)
  hueco: { arriba: 0.4, alto: 0.5, radio: 0.065, placa: 0.04 },   // contraforma: y de su punta y alto (lados paralelos
                                                       // a los de afuera); placa: grosor del fondo blanco
  cursor: { x: 0.66, y: 0.52, z: 0.11, brazo: 0.29, barra: 0.05, caja: 0.15, marco: 0.035, fondo: 0.07, color: '#1B1B21' },
  // Movimiento del cursor, solo si monos3d llama a userData.animar (ver abajo): en reposo sube y baja y se
  // ladea apenas; al trabajar recorre un rectángulo y lo va dibujando (vuelta: s por rectángulo).
  mece: { alto: 0.03, giro: 0.07, periodo: 3.2 },
  traza: { ancho: 0.32, alto: 0.24, vuelta: 2.4, linea: 0.028 },
  cara: { y: -0.32, sep: 0.2, r: 0.15, bocaY: -0.52, boca: 0.11, bocaColor: '#FFFFFF' },
  patas: { sep: 0.28, largo: 0.36 }
};

/* Polígono de esquinas redondeadas, v = [[x, y, radio], …]. Sirve para Shape y para Path (huecos). */
function redondo(trazo, v) {
  const n = v.length, P = i => v[(i + n) % n];
  const E = v.map((_, i) => {
    const [x, y, r] = P(i), [ax, ay] = P(i - 1), [bx, by] = P(i + 1);
    const la = Math.hypot(ax - x, ay - y), lb = Math.hypot(bx - x, by - y);
    const ua = [(ax - x) / la, (ay - y) / la], ub = [(bx - x) / lb, (by - y) / lb];
    const d = r / Math.tan(Math.acos(ua[0] * ub[0] + ua[1] * ub[1]) / 2);   // la curva arranca a d de la esquina
    return { x, y, a: [x + ua[0] * d, y + ua[1] * d], b: [x + ub[0] * d, y + ub[1] * d] };
  });
  trazo.moveTo(...E[0].b);
  for (let i = 1; i <= n; i++) { const e = E[i % n]; trazo.lineTo(...e.a); trazo.quadraticCurveTo(e.x, e.y, ...e.b); }
  return trazo;
}

/* Triángulo v = [[x, y, radio], …] corrido d hacia afuera (d < 0: hacia adentro): homotecia desde el
   incentro; los radios cambian en d. */
function correr(v, d) {
  const L = (i, j) => Math.hypot(v[i][0] - v[j][0], v[i][1] - v[j][1]);
  const a = L(1, 2), b = L(2, 0), c = L(0, 1), s = (a + b + c) / 2;
  const ix = (a * v[0][0] + b * v[1][0] + c * v[2][0]) / (2 * s), iy = (a * v[0][1] + b * v[1][1] + c * v[2][1]) / (2 * s);
  const rho = Math.sqrt((s - a) * (s - b) * (s - c) / s), k = (rho + d) / rho;
  return v.map(([x, y, r]) => [ix + (x - ix) * k, iy + (y - iy) * k, Math.max(r + d, 0.01)]);
}

const suave = f => f * f * (3 - 2 * f);

export function construir(ctx) {
  const { THREE, color } = ctx, { BLANCO } = ctx.colores;
  const M = MEDIDAS, g = new THREE.Group();
  const w = M.ancho, h = M.alto, D = M.grosor, b = M.bisel, frente = D / 2;

  /* Cuerpo: el triángulo se achica por el bisel (el bisel lo devuelve a su medida). La contraforma va
     calada y, por dentro, el bisel la angosta en b: una placa blanca un poco más grande que esa
     abertura la tapa justo detrás del bisel, con los cantos metidos en las paredes del hueco. */
  const R = M.radio, H = M.hueco, hw = H.alto * (w / 2) / h, yh = H.arriba - H.alto;
  const silueta = redondo(new THREE.Shape(), correr([[0, h / 2, R.punta], [-w / 2, -h / 2, R.base], [w / 2, -h / 2, R.base]], -b));
  const contra = [[0, H.arriba, H.radio], [-hw, yh, H.radio], [hw, yh, H.radio]];
  silueta.holes.push(redondo(new THREE.Path(), contra));
  g.add(ctx.malla(ctx.extruir(silueta, D, b), ctx.mat(color)));
  const placa = ctx.malla(ctx.extruir(redondo(new THREE.Shape(), correr(contra, -(b - 0.015))), H.placa, 0), ctx.mat(BLANCO));
  placa.position.z = frente - b - 0.01 - H.placa / 2;
  g.add(placa);

  ctx.cara(g, { ...M.cara, z: frente });

  /* Cursor: cruz de dos barras y el cuadro de selección al centro. Flota delante del frente. */
  const C = M.cursor, tinta = ctx.mat(C.color), base = new THREE.Vector3(C.x, C.y, frente + C.z);
  const cursor = new THREE.Group();
  cursor.position.copy(base);
  for (const giro of [0, Math.PI / 2]) {
    const barra = ctx.malla(new THREE.CapsuleGeometry(C.barra / 2, 2 * C.brazo - C.barra, 4, 12), tinta);
    barra.rotation.z = giro;
    cursor.add(barra);
  }
  const dentro = C.caja - 2 * C.marco, marco = ctx.rectRedondo(C.caja, C.caja, 0.022);
  marco.holes.push(ctx.rectRedondo(dentro, dentro, 0.01));
  cursor.add(ctx.malla(ctx.extruir(marco, C.fondo, 0), tinta),
    ctx.malla(ctx.extruir(ctx.rectRedondo(dentro + 0.004, dentro + 0.004, 0.01), C.fondo - 0.012, 0), ctx.mat(BLANCO)));
  g.add(cursor);

  /* Traza: los 4 lados del rectángulo que dibuja al trabajar; parten donde descansa el cursor y van
     hacia la izquierda y abajo. Nacen ocultos y de largo casi 0 (así no agrandan el encuadre). */
  const T = M.traza, traza = new THREE.Group();
  traza.position.z = base.z - C.fondo / 2 - T.linea;
  const esq = [[0, 0], [-T.ancho, 0], [-T.ancho, -T.alto], [0, -T.alto]].map(([x, y]) => new THREE.Vector2(base.x + x, base.y + y));
  const tramos = esq.map((p, i) => {
    const q = esq[(i + 1) % 4], dir = q.clone().sub(p).normalize();
    const geo = new THREE.BoxGeometry(1, T.linea, T.linea);
    geo.translate(0.5, 0, 0);
    const m = ctx.malla(geo, tinta);
    m.position.set(p.x - dir.x * T.linea / 2, p.y - dir.y * T.linea / 2, 0);
    m.rotation.z = Math.atan2(dir.y, dir.x);
    m.scale.x = T.linea;
    m.visible = false;
    traza.add(m);
    return { m, largo: p.distanceTo(q) };
  });
  traza.userData.encuadre = false;
  g.add(traza);

  /* Alcance: caja invisible con todo el recorrido del cursor, para que monos3d lo encuadre sin cortarlo
     si lo anima. No cuenta para el retrato del muelle, donde el cursor está quieto. */
  const holgura = 0.04, x0 = base.x - T.ancho - C.brazo - holgura, x1 = base.x + C.brazo + holgura;
  const y0 = base.y - T.alto - C.brazo - holgura, y1 = base.y + C.brazo + M.mece.alto + holgura;
  const cajaGeo = new THREE.BoxGeometry(x1 - x0, y1 - y0, C.fondo + 2 * holgura);
  cajaGeo.translate((x0 + x1) / 2, (y0 + y1) / 2, base.z);
  const alcance = ctx.malla(cajaGeo, ctx.plano(BLANCO));
  alcance.visible = false;
  alcance.userData.encuadre = false;
  g.add(alcance);

  ctx.patas(g, { y: -h / 2, ...M.patas });

  g.userData.animar = animarCursor(cursor, traza, tramos, esq, base);
  return g;
}

/* Pose del cursor en el instante t (s) según el estado ('espera' | 'trabaja' | 'listo'). Este archivo
   no anima nada: solo deja la función en userData.animar. Si monos3d la llama en cada cuadro
   (ver cady.LEEME.md), el cursor se mece y, al trabajar, dibuja; si no, queda quieto donde está. */
function animarCursor(cursor, traza, tramos, esq, base) {
  const A = MEDIDAS.mece, T = MEDIDAS.traza;
  let peso = 0, antes = null, estaba = false, desde = 0;   // peso: 0 en reposo → 1 trabajando, con transición

  return (t, estado) => {
    const trabaja = estado === 'trabaja';
    const dt = antes == null ? 0 : Math.min(0.1, Math.max(0, t - antes));
    antes = t;
    if (trabaja && !estaba) desde = t;
    estaba = trabaja;
    peso = Math.min(1, Math.max(0, peso + (trabaja ? dt : -dt) / 0.3));
    const ola = Math.sin((t * 2 * Math.PI) / A.periodo), ladeo = Math.sin((t * 2 * Math.PI) / (A.periodo * 1.37));

    // Trabajo: 4 tramos con pausa en cada esquina (como quien marca puntos) y un rato con el rectángulo completo.
    const ciclo = (((t - desde) / T.vuelta) % 1.25) * 4, i = Math.min(Math.floor(ciclo), 4), f = i < 4 ? suave(ciclo - i) : 0;
    const p = i < 4 ? esq[i].clone().lerp(esq[(i + 1) % 4], f) : esq[0];
    cursor.position.set(base.x + (p.x - base.x) * peso, base.y + A.alto * ola * (1 - peso) + (p.y - base.y) * peso, base.z);
    cursor.rotation.z = A.giro * ladeo * (1 - peso);
    tramos.forEach(({ m, largo }, j) => {
      const hecho = j < i ? 1 : j === i ? f : 0;
      m.visible = peso > 0.01 && hecho > 0;
      m.scale.set(largo * hecho + T.linea, peso, peso);
    });
  };
}
