/* La cuadrilla en 3D: base compartida. Cada integrante es un personajito gordito, con cara y patitas,
   parado en el suelo. La FORMA de cada uno vive en su propio archivo, web/js/monos/<id>.js; aquí va
   todo lo común: renderer, materiales toon, cara (ojos, boca, parpadeo, mirada), patas, sombra,
   animaciones y la API.

   API (la usan inicio.js, armando.js y dev/mono.html)
     preparar({fresco})               → Promise<bool>: carga three, las 5 formas y crea el renderer.
                                        false = sin WebGL o sin three: todo sigue con los SVG.
                                        fresco: true agrega ?t=… a las formas para saltar la caché (dev).
     listo()                          → bool
     fallas()                         → {id: Error}: formas que no cargaron o no construyeron (esas usan SVG).
     montar(contenedor, id, {tamaño, trota, guia}) → {reaccionar('si'|'no'|'salta'), estado('espera'|'trabaja'|'listo'),
                                                entrar(), mover(el), destruir(), rumbo(-1|0|1), mirar(x, y)}
                                        o null si ese personaje no tiene 3D. Al montarse entra caminando.
                                        trota: false si nunca va a estar en 'trabaja' (encuadra más justo).
                                        guia: true para Armando (js/armando.js): encuadra con aire para el saltito
                                        ('salta') y para girarse hacia donde camina (rumbo).
                                        entrar(): repite la entrada caminando.
                                        rumbo(d): se gira hacia la derecha (1), la izquierda (-1) o al frente (0).
                                        mirar(x, y): mira ese punto de la pantalla (px) en vez del puntero; sin
                                        argumentos vuelve a seguir el puntero.
     retrato(id)                      → dataURL fijo de 96 px para los retratos chicos (46 px a doble resolución), sin sombra y
                                        ajustado al cuerpo, o null.

   Contrato de cada web/js/monos/<id>.js
     export function construir(ctx) → THREE.Group
       Frente hacia +z, arriba +y, unas 2 unidades de alto CON las patas. No hace falta centrarlo: aquí
       se centra, se encuadra (justo, sin cortarse en ninguna pose), se gira, se le pone sombra y se anima.
       Opcional: grupo.userData.sombra = {x, z}: multiplica la sombra, que sale del ancho de la base
       (el 8 % más bajo del personaje: con patas, los zapatos); por omisión {x: 1, z: 1}.
       Opcional: pieza.userData.encuadre = false: esa pieza (p. ej. un cordel) no cuenta para
       encuadrar el retrato chico; en vivo siempre cuenta.
     ctx = {
       THREE,                          módulo three r187 completo
       color, fondo,                   color del cuerpo y de fondo del integrante (de personajes.js)
       colores: {TINTA, BLANCO, PAPEL, LIMA},
       mat(color)                      MeshToonMaterial con el gradiente de 3 pasos (el look de todos)
       plano(color)                    MeshBasicMaterial, sin sombreado
       malla(geo, mat)                 new THREE.Mesh(geo, mat)
       oscuro(color, f)                mezcla el color con tinta, f de 0 a 1 → '#rrggbb'
       rectRedondo(w, h, r)            THREE.Shape: rectángulo centrado de cantos redondeados
       poligonoRedondo(pts, Tipo = THREE.Shape)  contorno cerrado desde puntos [x, y, radio]; cada esquina con
                                       radio > 0 se redondea. Tipo THREE.Path para usarlo como hueco.
       extruir(shape, prof, bisel, segs = 6)  ExtrudeGeometry centrada en z, grosor total prof
       doblar(geo, k)                  curva la geometría: z -= k·x² (corrige normales)
       cara(grupo, {x = 0, y, z, sep, r, bocaY, boca = .85·r, bocaZ = z, bocaColor = TINTA})
                                       agrega dos ojos (centros en x ± sep, y, z; radio r) y la boca;
                                       el parpadeo y la mirada al puntero los anima esta base.
       patas(grupo, {y, x = 0, z = 0, sep = .26, largo = .36, grosor = .085, pie = .26, color = TINTA})
                                       agrega dos patas tipo palito con zapato redondeado. Nacen bajo el
                                       cuerpo en (x ± sep, y, z) y bajan `largo` hasta la suela: el suelo
                                       queda en y − largo. grosor: diámetro del palo; pie: largo del zapato
                                       (ancho .72·pie, alto .42·pie, la punta asoma hacia +z).
                                       grupo: el que devuelve construir. El palo arranca un poco dentro del
                                       cuerpo (grosor·.6 sobre y) para que no se vea el corte.
                                       Esta base las saca del cuerpo y las anima aparte: los pies quedan
                                       quietos en el suelo y el palo se estira entre la cadera y el tobillo.
                                       Sin patas, el personaje se apoya en su punto más bajo y nada falla.
     }
     Todo lo que quede dentro del grupo se libera solo al desmontar (geometrías y materiales).

   Animación (la hace esta base; los archivos de cada integrante no animan nada)
     Nunca flota: los pies (o la base, si no tiene patas) siguen en el suelo; el cuerpo gira sobre las caderas.
     espera/listo: respira apenas (se comprime un poco) y cada tanto carga el peso en una pata
                   (se corre y se ladea hacia ella; la otra se alivia y levanta apenas el talón).
     trabaja:      trota en el lugar: las patas se alternan y el cuerpo sube y baja con cada paso.
     entrada:      llega caminando desde la izquierda, girado hacia donde camina, y se aparece en el primer paso.
     si / no:      asiente o niega con el cuerpo, con los pies quietos.
     salta:        (solo el guía) se agacha, da un saltito con los pies recogidos y cae amortiguando.
     Siempre:      parpadea y mira al puntero. Con prefers-reduced-motion: un cuadro estático, parado.

   Técnica: un solo WebGLRenderer fuera de pantalla. Cada personaje vivo tiene su propio <canvas> 2D;
   en cada cuadro se dibuja su escena en una esquina del renderer y se copia con drawImage.
   Un solo requestAnimationFrame para todos, en pausa con la pestaña oculta.

   three r187 vive en ../vendor/ (build de jsDelivr; en three.module.min.js se cambió el import de
   ./three.core.js a ./three.core.min.js). */

import { CUADRILLA, GUIA, integrante } from './personajes.js';

const TINTA = '#101014', BLANCO = '#ffffff', PAPEL = '#F7F3E3', LIMA = '#C9F26B';

/* Puesta en escena */
const CAMARA = { fov: 26, aire: 0.03, aireRetrato: 0.02, elevacion: 0.14 };   // aire: fracción libre en el borde; elevacion: rad, mira un poco desde arriba
const GIRO_BASE = -0.38;                                     // rad: girado para que se note el volumen
const GRADIENTE = [70, 160, 255];                            // 3 pasos del sombreado toon (0–255)
const LUZ = { ambiente: 0.55 * Math.PI, directa: 0.62 * Math.PI, desde: [-2, 3, 4] };
const SOMBRA = { opacidad: 0.13, franja: 0.08, holgura: 1.15, minimo: 0.12 };   // franja: alto de la base que cuenta, como fracción del alto
const TIEMPOS = { entrada: 1.15, reaccion: 0.6, parpadeo: 0.14, salto: 0.62 };

/* Movimiento. Las fracciones «del largo» son del largo de la pata. */
const REPOSO = {
  respira: 1.7, aplasta: 0.014,      // rad/s y cuánto se comprime al respirar
  peso: [2.6, 5.2],                  // s entre cambios de peso (mín, máx)
  corre: 0.03, ladeo: 0.05,          // con el peso en una pata: cuánto se corre (unidades) y se ladea (rad)
  talon: 0.1                         // cuánto levanta la pata aliviada (fracción del largo)
};
const TROTE = {
  ritmo: 9,                          // rad/s del ciclo (dos pasos por ciclo)
  alza: 0.36,                        // alto del pie al levantarlo (fracción del largo)
  paso: 0.12,                        // cuánto va y viene el pie (fracción del largo); al caminar, el doble
  sube: 0.05,                        // cuánto sube el cuerpo con cada paso (unidades)
  aplasta: 0.035, ladeo: 0.05,       // se comprime al apoyar y se ladea hacia la pata apoyada
  suave: 6                           // 1/s: qué tan rápido entra y sale del trote
};
const ENTRADA = { desde: 0.6, giro: 0.6, ritmo: 11, aparece: 0.3, borde: 0.3 };
// desde: unidades a la izquierda; giro: rad hacia donde camina; aparece: fracción de la entrada en que ya se ve entero;
// borde: ancho (fracción del lienzo) del fundido del borde izquierdo mientras viene llegando, para que no se vea cortado
const REACCION = { si: 0.32, no: 0.42 };                     // rad: amplitud de asentir y negar
const SALTO = { alto: 0.2, agacha: 0.1, estira: 0.06, recoge: 0.22, desde: 0.2, hasta: 0.76 };
// alto: unidades; agacha/estira: cuánto se comprime y se estira; recoge: cuánto sube los pies (fracción del largo);
// desde/hasta: fracción del salto en que despega y aterriza (antes se agacha, después amortigua)
const RUMBO = { giro: 0.55, suave: 7 };                      // rad hacia donde camina el guía; 1/s

let THREE = null, renderer = null, gradiente = null, carga = null, quieto = false, raf = 0;
const vivos = new Set(), retratos = {}, FORMAS = {}, FALLAS = {};
const puntero = { x: 0, y: 0, hay: false };
const dpr = () => Math.min(window.devicePixelRatio || 1, 2);

/* ---------- materiales y piezas comunes ---------- */

const oscuro = (color, f) => '#' + new THREE.Color(color).lerp(new THREE.Color(TINTA), f).getHexString();

function contexto(c) {
  const ctx = {
    THREE, color: c.color, fondo: c.fondo, colores: { TINTA, BLANCO, PAPEL, LIMA },
    mat: color => new THREE.MeshToonMaterial({ color, gradientMap: gradiente }),
    plano: color => new THREE.MeshBasicMaterial({ color }),
    malla: (geo, mat) => new THREE.Mesh(geo, mat),
    oscuro, rectRedondo, poligonoRedondo, extruir, doblar,
    cara: (grupo, opciones) => cara(ctx, grupo, opciones),
    patas: (grupo, opciones) => patas(ctx, grupo, opciones)
  };
  return ctx;
}

/* Contorno cerrado desde puntos [x, y, radio]: cada esquina con radio > 0 se redondea con una curva.
   Tipo: THREE.Shape (contorno) o THREE.Path (hueco). */
function poligonoRedondo(pts, Tipo = THREE.Shape) {
  const s = new Tipo(), n = pts.length, V = (a, b) => new THREE.Vector2(a, b);
  const esq = pts.map(([px, py, r], i) => {
    const p = V(px, py), a = V(...pts[(i - 1 + n) % n]), b = V(...pts[(i + 1) % n]);
    if (!r) return { p };
    const da = a.clone().sub(p), db = b.clone().sub(p);
    const t = Math.min(r, da.length() / 2, db.length() / 2);
    return { p, ent: p.clone().add(da.setLength(t)), sal: p.clone().add(db.setLength(t)) };
  });
  esq.forEach((e, i) => {
    const ini = e.ent || e.p;
    i ? s.lineTo(ini.x, ini.y) : s.moveTo(ini.x, ini.y);
    if (e.ent) s.quadraticCurveTo(e.p.x, e.p.y, e.sal.x, e.sal.y);
  });
  s.closePath();
  return s;
}

/* Rectángulo de cantos redondeados como Shape (para extruir). */
function rectRedondo(w, h, r) {
  const s = new THREE.Shape(), x = -w / 2, y = -h / 2;
  s.moveTo(x + r, y); s.lineTo(x + w - r, y); s.quadraticCurveTo(x + w, y, x + w, y + r);
  s.lineTo(x + w, y + h - r); s.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  s.lineTo(x + r, y + h); s.quadraticCurveTo(x, y + h, x, y + h - r);
  s.lineTo(x, y + r); s.quadraticCurveTo(x, y, x + r, y);
  return s;
}

/* Extruye centrado en z; grosor total = prof. */
function extruir(shape, prof, bisel, segs = 6) {
  const geo = new THREE.ExtrudeGeometry(shape, {
    depth: Math.max(0.001, prof - 2 * bisel), bevelEnabled: bisel > 0,
    bevelThickness: bisel, bevelSize: bisel, bevelSegments: segs, curveSegments: 24
  });
  geo.translate(0, 0, -(prof - 2 * bisel) / 2);
  return geo;
}

/* Curva levemente una geometría alrededor del eje vertical: z -= k·x² (corrige las normales). */
function doblar(geo, k) {
  const p = geo.attributes.position, n = geo.attributes.normal;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), f = Math.atan(2 * k * x), c = Math.cos(f), s = Math.sin(f);
    p.setZ(i, p.getZ(i) - k * x * x);
    const nx = n.getX(i), nz = n.getZ(i);
    n.setXYZ(i, nx * c + nz * s, n.getY(i), -nx * s + nz * c);
  }
  p.needsUpdate = n.needsUpdate = true;
  return geo;
}

/* Cara: dos ojos (esfera blanca + pupila negra) y una boca curva. Mira hacia +z. */
function cara(k, g, { x = 0, y, z, sep, r, bocaY, boca = r * 0.85, bocaZ = z, bocaColor = TINTA }) {
  // k es el ctx del personaje
  const blanco = k.mat(BLANCO), negro = k.plano(TINTA);
  const ojos = [], pupilas = [];
  for (const lado of [-1, 1]) {
    const ojo = new THREE.Group();
    ojo.position.set(x + lado * sep, y, z);
    const b = k.malla(new THREE.SphereGeometry(r, 32, 20), blanco);
    b.scale.z = 0.6;
    const p = k.malla(new THREE.SphereGeometry(r * 0.5, 24, 16), negro);
    p.scale.z = 0.45; p.position.z = r * 0.5;
    ojo.add(b, p); g.add(ojo); ojos.push(ojo); pupilas.push(p);
  }
  const m = k.malla(new THREE.TorusGeometry(boca, boca * 0.19, 12, 32, Math.PI), k.plano(bocaColor));
  m.rotation.z = Math.PI; m.scale.z = 0.6; m.position.set(x, bocaY, bocaZ);
  g.add(m);
  g.userData.cara = { ojos, pupilas, alcance: r * 0.3 };
}

/* Patas: palo (cilindro de alto 1 que se estira cada cuadro) + zapato (domo con suela plana).
   Quedan en reposo dentro del grupo, para que cuenten al centrar y encuadrar; crear() las saca. */
function patas(k, g, { y, x = 0, z = 0, sep = 0.26, largo = 0.36, grosor = 0.085, pie = 0.26, color = TINTA } = {}) {
  if (typeof y !== 'number') throw new Error('ctx.patas: falta y, la altura donde nacen las patas');
  const mat = k.mat(color), alto = pie * 0.42, ancho = pie * 0.36, fondo = pie * 0.5;
  const piernas = [];
  for (const lado of [-1, 1]) {
    const palo = k.malla(new THREE.CylinderGeometry(grosor / 2, grosor / 2, 1, 16), mat);
    const zapato = new THREE.Group();
    const domo = k.malla(new THREE.SphereGeometry(1, 28, 12, 0, Math.PI * 2, 0, Math.PI / 2), mat);
    const suela = k.malla(new THREE.CircleGeometry(1, 28), mat);
    suela.rotation.x = Math.PI / 2;
    for (const m of [domo, suela]) { m.scale.set(ancho, m === domo ? alto : 1, fondo); m.position.z = pie * 0.14; }
    suela.scale.set(ancho, fondo, 1);
    zapato.add(domo, suela);
    palo.userData.pata = zapato.userData.pata = true;
    const p = {
      grupo: g, palo, zapato, lado, largo,
      cadera: new THREE.Vector3(x + lado * sep, y + grosor * 0.6, z),
      suelo: new THREE.Vector3(x + lado * sep, y - largo, z),
      tobillo: alto * 0.55
    };
    zapato.position.copy(p.suelo);
    estirar(palo, p.cadera, new THREE.Vector3(p.suelo.x, p.suelo.y + p.tobillo, p.suelo.z));
    g.add(palo, zapato);
    piernas.push(p);
  }
  g.userData.patas = { piernas };
}

/* Pone el palo (cilindro de alto 1 en y) entre a (arriba) y b (abajo). */
let ARRIBA = null, aux = null;
function estirar(palo, a, b) {
  ARRIBA ??= new THREE.Vector3(0, 1, 0); aux ??= new THREE.Vector3();
  const d = aux.subVectors(a, b), l = d.length() || 1e-4;
  palo.position.addVectors(a, b).multiplyScalar(0.5);
  palo.quaternion.setFromUnitVectors(ARRIBA, d.divideScalar(l));
  palo.scale.set(1, l, 1);
}

/* ---------- escena de un personaje ---------- */

const sube = (o, f) => { for (; o; o = o.parent) if (f(o)) return true; return false; };
const esPata = o => sube(o, x => x.userData?.pata);
const enRetrato = o => !sube(o, x => x.userData?.encuadre === false);

/* Puntos de muestra del modelo (en coordenadas de su padre), de las piezas que pasan el filtro. */
function muestras(modelo, filtro = () => true) {
  modelo.updateWorldMatrix(true, true);
  const out = [], v = new THREE.Vector3();
  const base = new THREE.Matrix4().copy(modelo.parent ? modelo.parent.matrixWorld : new THREE.Matrix4()).invert();
  modelo.traverse(o => {
    const p = o.isMesh && o.geometry?.attributes?.position;
    if (!p || !filtro(o)) return;
    const m = new THREE.Matrix4().multiplyMatrices(base, o.matrixWorld);
    const paso = Math.max(1, Math.floor(p.count / 160));
    for (let i = 0; i < p.count; i += paso) { v.fromBufferAttribute(p, i).applyMatrix4(m); out.push(v.x, v.y, v.z); }
  });
  return out;
}

/* Gira los puntos del cuerpo sobre la cadera (y = piv): primero ry, luego rx (como el Euler XYZ de three). */
function posarCuerpo(pts, piv, rx, ry) {
  const out = new Array(pts.length), cx = Math.cos(rx), sx = Math.sin(rx), cy = Math.cos(ry), sy = Math.sin(ry);
  for (let i = 0; i < pts.length; i += 3) {
    const x = pts[i], y = pts[i + 1] - piv, z = pts[i + 2];
    const x1 = x * cy + z * sy, z1 = -x * sy + z * cy;
    out[i] = x1; out[i + 1] = y * cx - z1 * sx + piv; out[i + 2] = y * sx + z1 * cx;
  }
  return out;
}

/* Lleva los puntos a ejes de cámara (x derecha, y arriba, z hacia la cámara) para cada pose {rx, ry}. */
function aCamara(pts, poses) {
  const ce = Math.cos(CAMARA.elevacion), se = Math.sin(CAMARA.elevacion);
  const out = new Float32Array(pts.length * poses.length); let k = 0;
  for (const { rx, ry } of poses) {
    const cx = Math.cos(rx), sx = Math.sin(rx), cy = Math.cos(ry), sy = Math.sin(ry);
    for (let i = 0; i < pts.length; i += 3) {
      const x = pts[i], y = pts[i + 1], z = pts[i + 2];
      const x1 = x * cy + z * sy, z1 = -x * sy + z * cy;          // giro y
      const y2 = y * cx - z1 * sx, z2 = y * sx + z1 * cx;         // giro x
      out[k++] = x1; out[k++] = y2 * ce - z2 * se; out[k++] = y2 * se + z2 * ce;   // cámara elevada
    }
  }
  return out;
}

/* Cámara más cercana que deja ver todos los puntos, con el cuerpo subiendo/bajando entre dy[0] y dy[1]. */
function ajustar(n, aspecto, dy, aire) {
  const tv = Math.tan(THREE.MathUtils.degToRad(CAMARA.fov) / 2) * (1 - aire), th = tv * aspecto;
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity, zMax = -Infinity;
  for (let i = 0; i < n.length; i += 3) {
    x0 = Math.min(x0, n[i]); x1 = Math.max(x1, n[i]);
    y0 = Math.min(y0, n[i + 1] + dy[0]); y1 = Math.max(y1, n[i + 1] + dy[1]);
    zMax = Math.max(zMax, n[i + 2]);
  }
  const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
  const cabe = d => {
    for (let i = 0; i < n.length; i += 3) {
      const lejos = d - n[i + 2];
      if (Math.abs(n[i] - cx) > th * lejos) return false;
      if (Math.max(Math.abs(n[i + 1] + dy[0] - cy), Math.abs(n[i + 1] + dy[1] - cy)) > tv * lejos) return false;
    }
    return true;
  };
  let lo = zMax + 0.01, hi = zMax + 60;
  for (let i = 0; i < 28; i++) { const m = (lo + hi) / 2; if (cabe(m)) hi = m; else lo = m; }
  return { d: hi, cx, cy };
}

/* Poses que puede tomar en vivo: giro de reposo y mirada (todo el personaje), asentir y negar (solo el cuerpo). */
const GIROS_VIVO = [-0.3, 0, 0.3].map(d => GIRO_BASE + d);
const POSES_CUERPO = [[0, 0], [-0.42, 0], [0.42, 0], [0, -REACCION.no], [0, REACCION.no]];   // [rx, ry] sobre la cadera

function crear(id, { trota = true, retrato = false, guia = false } = {}) {
  const c = integrante(id);
  const modelo = FORMAS[id].construir(contexto(c));
  if (!modelo?.isObject3D) throw new Error(`monos/${id}.js: construir(ctx) no devolvió un THREE.Group`);
  const caja = new THREE.Box3().setFromObject(modelo), centro = caja.getCenter(new THREE.Vector3());
  const tam = caja.getSize(new THREE.Vector3()), yMin = -tam.y / 2;
  modelo.position.sub(centro);
  const cuerpo = new THREE.Group(); cuerpo.add(modelo);
  const raiz = new THREE.Group(); raiz.add(cuerpo);

  /* Patas: de las coordenadas de su grupo a las del modelo ya centrado. */
  modelo.updateWorldMatrix(true, true);
  const inv = new THREE.Matrix4().copy(modelo.matrixWorld).invert(), piernas = [];
  modelo.traverse(o => {
    for (const p of o.userData.patas?.piernas || []) {
      const m = new THREE.Matrix4().multiplyMatrices(inv, p.grupo.matrixWorld);
      piernas.push({ ...p, cadera: p.cadera.clone().applyMatrix4(m), suelo: p.suelo.clone().applyMatrix4(m).add(modelo.position) });
    }
  });
  // El cuerpo gira y se comprime sobre las caderas (o sobre su base, si no tiene patas).
  const pivote = piernas.length ? Math.min(...piernas.map(p => p.cadera.y)) + modelo.position.y : yMin;
  cuerpo.position.y = pivote; modelo.position.y -= pivote;

  const ptsCuerpo = muestras(cuerpo, o => !esPata(o) && (!retrato || enRetrato(o)));
  const ptsPatas = muestras(cuerpo, esPata);
  const pts = ptsCuerpo.concat(ptsPatas);

  const escena = new THREE.Scene();
  escena.add(new THREE.AmbientLight(BLANCO, LUZ.ambiente));
  const sol = new THREE.DirectionalLight(BLANCO, LUZ.directa);
  sol.position.set(...LUZ.desde);
  escena.add(sol, raiz);

  /* Sombra de contacto: del ancho de la BASE (la franja de más abajo, ya girada), no del ancho máximo. */
  const franja = yMin + tam.y * SOMBRA.franja;
  const cg = Math.cos(GIRO_BASE), sg = Math.sin(GIRO_BASE);
  let bx0 = Infinity, bx1 = -Infinity, bz0 = Infinity, bz1 = -Infinity;
  for (let i = 0; i < pts.length; i += 3) {
    if (pts[i + 1] > franja) continue;
    const x = pts[i] * cg + pts[i + 2] * sg, z = -pts[i] * sg + pts[i + 2] * cg;
    bx0 = Math.min(bx0, x); bx1 = Math.max(bx1, x); bz0 = Math.min(bz0, z); bz1 = Math.max(bz1, z);
  }
  const fs = { x: 1, z: 1, ...modelo.userData.sombra };
  const sombra = new THREE.Mesh(new THREE.CircleGeometry(1, 48), new THREE.MeshBasicMaterial({ color: TINTA, transparent: true, opacity: SOMBRA.opacidad, depthWrite: false }));
  sombra.rotation.x = -Math.PI / 2;
  sombra.scale.set(Math.max((bx1 - bx0) / 2 * SOMBRA.holgura, SOMBRA.minimo) * fs.x, Math.max((bz1 - bz0) / 2 * SOMBRA.holgura, SOMBRA.minimo) * fs.z, 1);
  sombra.position.set((bx0 + bx1) / 2, yMin - 0.02, (bz0 + bz1) / 2);
  sombra.visible = !retrato;
  escena.add(sombra);

  /* Las patas salen del cuerpo y quedan colgando de la raíz: así los pies no se mueven con él. */
  for (const p of piernas) { raiz.attach(p.palo); raiz.attach(p.zapato); }

  /* Nube para encuadrar: en vivo, todas las poses y la sombra; en el retrato, solo el cuerpo quieto. */
  let nube;
  if (retrato) nube = aCamara(pts, [{ rx: 0, ry: GIRO_BASE }]);
  else {
    const anillo = [];
    for (let a = 0; a < Math.PI * 2; a += Math.PI / 8)
      anillo.push(sombra.position.x + Math.cos(a) * sombra.scale.x, sombra.position.y, sombra.position.z + Math.sin(a) * sombra.scale.y);
    const partes = [aCamara(anillo, [{ rx: 0, ry: 0 }])];
    const giros = guia ? [...GIROS_VIVO, GIRO_BASE - RUMBO.giro - 0.3, GIRO_BASE + RUMBO.giro + 0.3] : GIROS_VIVO;
    for (const [rx, ry] of POSES_CUERPO) partes.push(aCamara(posarCuerpo(ptsCuerpo, pivote, rx, ry).concat(ptsPatas), giros.map(g => ({ rx: 0, ry: g }))));
    nube = new Float32Array(partes.reduce((n, p) => n + p.length, 0));
    partes.reduce((k, p) => (nube.set(p, k), k + p.length), 0);
  }
  const dy = retrato ? [0, 0] : [0, Math.max(trota ? TROTE.sube : 0, guia ? SALTO.alto * (1 + SALTO.estira) : 0) + 0.01];

  const camara = new THREE.PerspectiveCamera(CAMARA.fov, 1, 0.1, 80);
  modelo.updateMatrix();
  return { id, escena, camara, raiz, cuerpo, modelo, sombra, nube, dy, aire: retrato ? CAMARA.aireRetrato : CAMARA.aire,
    piernas, pivote, pies: piernas.map(() => ({ alza: 0, avance: 0 })), mm: new THREE.Matrix4(),
    cad: new THREE.Vector3(), tob: new THREE.Vector3(),
    encuadres: new Map(), caraDe: modelo.userData.cara,
    sombraBase: sombra.scale.clone(), sombraX: sombra.position.x, fase: ((CUADRILLA.findIndex(x => x.id === id) + 8) % 8) * 1.37,
    rumbo: 0, rumboAct: 0, mira: null,
    est: 'espera', reac: null, borde: 0, mx: 0, my: 0, parpadeo: -1, proxParpadeo: 1.5 + Math.random() * 3,
    peso: 0, pesoMeta: 0, proxPeso: 1.5 + Math.random() * 2.5, trote: 0, tPrevio: null, alfa: 1,
    inicio: null, ancho: 0, alto: 0 };
}

function encuadrar(v, aspecto) {
  const clave = aspecto.toFixed(3);
  let e = v.encuadres.get(clave);
  if (!e) { e = ajustar(v.nube, aspecto, v.dy, v.aire); v.encuadres.set(clave, e); }
  const ce = Math.cos(CAMARA.elevacion), se = Math.sin(CAMARA.elevacion);
  // en ejes de cámara: derecha (1,0,0), arriba (0,ce,-se), hacia la cámara (0,se,ce)
  const ox = e.cx, oy = e.cy * ce, oz = -e.cy * se;
  v.camara.aspect = aspecto;
  v.camara.position.set(ox, oy + e.d * se, oz + e.d * ce);
  v.camara.lookAt(ox, oy, oz);
  v.camara.updateProjectionMatrix();
}

const suave = (a, b, x) => { const t = Math.max(0, Math.min(1, (x - a) / (b - a))); return t * t * (3 - 2 * t); };

function posar(v, t) {
  const { raiz, cuerpo, sombra, caraDe, pies } = v;
  let x = 0, y = 0, ry = GIRO_BASE, cx = 0, cy = 0, rx = 0, ryC = 0, rz = 0, sy = 1;
  v.alfa = 1; v.borde = 0;
  for (const p of pies) { p.alza = 0; p.avance = 0; }
  if (!quieto && t != null) {
    const dt = v.tPrevio == null ? 0 : Math.min(0.1, t - v.tPrevio);
    v.tPrevio = t;
    const p = v.mira || (puntero.hay ? puntero : null);
    if (p && v.lienzo) {
      const r = v.lienzo.getBoundingClientRect();
      const mx = Math.max(-1, Math.min(1, (p.x - (r.left + r.width / 2)) / (innerWidth * 0.5)));
      const my = Math.max(-1, Math.min(1, (p.y - (r.top + r.height / 2)) / (innerHeight * 0.5)));
      v.mx += (mx - v.mx) * 0.12; v.my += (my - v.my) * 0.12;
    }
    v.rumboAct += (v.rumbo * RUMBO.giro - v.rumboAct) * (1 - Math.exp(-dt * RUMBO.suave));
    ry += Math.sin(t * 0.7 + v.fase) * 0.07 + v.mx * 0.22 + v.rumboAct;
    rx += v.my * 0.12;

    /* Reposo: respira y cada tanto carga el peso en una pata. */
    if (t > v.proxPeso) {
      v.pesoMeta = v.pesoMeta ? (Math.random() < 0.6 ? 0 : -v.pesoMeta) : (Math.random() < 0.5 ? -1 : 1);
      v.proxPeso = t + REPOSO.peso[0] + Math.random() * (REPOSO.peso[1] - REPOSO.peso[0]);
    }
    v.peso += (v.pesoMeta - v.peso) * (1 - Math.exp(-dt * 3));

    /* Trote (trabaja) o caminata (entrada): m es cuánto marcha, de 0 a 1. */
    v.trote += ((v.est === 'trabaja' ? 1 : 0) - v.trote) * (1 - Math.exp(-dt * TROTE.suave));
    let m = v.trote, fm = t * TROTE.ritmo + v.fase, paso = TROTE.paso;
    if (v.inicio != null) {
      const e = (t - v.inicio) / TIEMPOS.entrada;
      if (e < 1) {
        x = -ENTRADA.desde * (1 - suave(0, 0.85, e));
        ry += ENTRADA.giro * (1 - suave(0.55, 1, e));
        v.alfa = suave(0, ENTRADA.aparece, e);
        v.borde = -x / ENTRADA.desde;
        m = Math.max(m, 1 - suave(0.7, 0.95, e));
        fm = (t - v.inicio) * ENTRADA.ritmo; paso = TROTE.paso * 2;
      } else v.inicio = null;
    }
    const r = 1 - m;
    sy = 1 - (0.5 + 0.5 * Math.sin(t * REPOSO.respira + v.fase)) * REPOSO.aplasta * r;
    cx = v.peso * REPOSO.corre * r; rz = -v.peso * REPOSO.ladeo * r;
    if (pies.length === 2) pies[v.peso > 0 ? 0 : 1].alza = Math.abs(v.peso) * REPOSO.talon * r;
    if (m > 0.001) {
      const s = Math.sin(fm);
      pies.forEach((p, i) => {
        p.alza += Math.max(0, i ? -s : s) * TROTE.alza * m;
        p.avance = Math.cos(fm + i * Math.PI) * paso * m;
      });
      cy = Math.abs(s) * TROTE.sube * m;
      sy *= 1 - (1 - Math.abs(s)) * TROTE.aplasta * m;
      rz += -s * TROTE.ladeo * m;                 // se ladea hacia la pata que queda apoyada
    }

    if (v.reac) {
      const p = (t - v.reac.t) / (v.reac.tipo === 'salta' ? TIEMPOS.salto : TIEMPOS.reaccion);
      if (p >= 1) v.reac = null;
      else if (v.reac.tipo === 'salta') {
        const S = SALTO, q = p;
        if (q < S.desde) sy *= 1 - Math.sin(Math.PI * q / S.desde) * S.agacha;                   // se agacha
        else if (q < S.hasta) {                                                                         // en el aire
          const u = (q - S.desde) / (S.hasta - S.desde), a = Math.sin(Math.PI * u);
          y = a * S.alto; sy *= 1 + a * S.estira;
          for (const pie of pies) pie.alza += a * S.recoge;
        } else sy *= 1 - Math.sin(Math.PI * (q - S.hasta) / (1 - S.hasta)) * S.agacha * 0.8;         // amortigua
      }
      else if (v.reac.tipo === 'si') rx += Math.sin(p * Math.PI * 3) * REACCION.si * (1 - p);
      else ryC += Math.sin(p * Math.PI * 4) * REACCION.no * (1 - p);
    }
    if (t > v.proxParpadeo) { v.parpadeo = t; v.proxParpadeo = t + 2.5 + Math.random() * 3.5; }
  }
  raiz.position.set(x, y, 0);
  raiz.rotation.set(0, ry, 0);
  cuerpo.position.set(cx, v.pivote + cy, 0);
  cuerpo.rotation.set(rx, ryC, rz);
  cuerpo.scale.set(1 / Math.sqrt(sy), sy, 1 / Math.sqrt(sy));
  // Sin patas, el trote lo despega del suelo: la sombra se achica. Con patas, los pies no se despegan.
  const lejos = (v.piernas.length ? 0 : cy * 1.6) + y * 2;
  sombra.scale.set(v.sombraBase.x * (1 - lejos * 0.4), v.sombraBase.y * (1 - lejos * 0.4), 1);
  sombra.material.opacity = SOMBRA.opacidad * (1 - lejos * 0.5);
  sombra.position.x = v.sombraX + x;

  /* Patas: cadera = donde quedó en el cuerpo; pie = en el suelo, levantado y adelantado según el paso. */
  if (v.piernas.length) {
    cuerpo.updateMatrix();
    v.mm.multiplyMatrices(cuerpo.matrix, v.modelo.matrix);
    v.piernas.forEach((p, i) => {
      const { alza, avance } = pies[i];
      p.zapato.position.set(p.suelo.x, p.suelo.y + alza * p.largo, p.suelo.z + avance * p.largo);
      p.zapato.rotation.x = -avance * 0.9 + alza * 0.5;   // punta arriba al adelantar, abajo al levantar
      v.cad.copy(p.cadera).applyMatrix4(v.mm);
      v.tob.copy(p.zapato.position); v.tob.y += p.tobillo;
      estirar(p.palo, v.cad, v.tob);
    });
  }

  if (caraDe) {
    const pb = t == null ? 1 : (t - v.parpadeo) / TIEMPOS.parpadeo;
    const cierre = pb >= 0 && pb < 1 ? 1 - Math.sin(pb * Math.PI) * 0.9 : 1;
    caraDe.ojos.forEach(o => { o.scale.y = cierre; });
    caraDe.pupilas.forEach(p => { p.position.x = v.mx * caraDe.alcance; p.position.y = -v.my * caraDe.alcance; });
  }
}

let ancho = 0, alto = 0;
function dibujarEn(v, w, h, destino) {
  if (w > ancho || h > alto) { ancho = Math.max(ancho, w); alto = Math.max(alto, h); renderer.setSize(ancho, alto, false); }
  encuadrar(v, w / h);
  renderer.setViewport(0, 0, w, h);
  renderer.setScissor(0, 0, w, h);
  renderer.clear();
  renderer.render(v.escena, v.camara);
  destino.clearRect(0, 0, w, h);
  destino.globalAlpha = v.alfa;
  destino.drawImage(renderer.domElement, 0, alto - h, w, h, 0, 0, w, h);
  destino.globalAlpha = 1;
  if (v.borde > 0.001) {   // llegando: el borde izquierdo se funde, así no se ve un corte seco
    const f = destino.createLinearGradient(0, 0, w * ENTRADA.borde, 0);
    f.addColorStop(0, `rgba(0,0,0,${1 - v.borde})`); f.addColorStop(1, '#000');
    destino.globalCompositeOperation = 'destination-in';
    destino.fillStyle = f; destino.fillRect(0, 0, w, h);
    destino.globalCompositeOperation = 'source-over';
  }
}

function dibujar(v) {
  const w = Math.round(v.ancho * dpr()), h = Math.round(v.alto * dpr());
  if (!w || !h || !v.lienzo.isConnected) return;
  if (v.lienzo.width !== w) v.lienzo.width = w;
  if (v.lienzo.height !== h) v.lienzo.height = h;
  dibujarEn(v, w, h, v.ctx);
}

function liberar(v) {
  v.escena.traverse(o => {
    o.geometry?.dispose();
    [].concat(o.material || []).forEach(m => m.dispose());   // el gradiente compartido no se toca
  });
  v.escena.clear();
}

/* ---------- bucle ---------- */

function cuadro(ms) {
  raf = 0;
  if (document.hidden || !vivos.size) return;
  const t = ms / 1000;
  for (const v of vivos) {
    if (v.inicio === -1) v.inicio = t;
    if (v.reac && v.reac.t === -1) v.reac.t = t;
    posar(v, t);
    dibujar(v);
  }
  raf = requestAnimationFrame(cuadro);
}
function arrancar() {
  if (!raf && !quieto && !document.hidden && vivos.size) raf = requestAnimationFrame(cuadro);
}

/* ---------- API ---------- */

export const listo = () => !!renderer;

export const fallas = () => ({ ...FALLAS });

export function preparar({ fresco = false } = {}) {
  return carga ??= (async () => {
    try {
      if (typeof window === 'undefined' || !window.WebGLRenderingContext) return false;
      const prueba = document.createElement('canvas');
      const gl = prueba.getContext('webgl2') || prueba.getContext('webgl');
      if (!gl) return false;
      gl.getExtension('WEBGL_lose_context')?.loseContext();
      THREE = await import('../vendor/three.module.min.js');
      renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, powerPreference: 'low-power' });
      renderer.setPixelRatio(1);
      renderer.setClearColor(0x000000, 0);
      renderer.setScissorTest(true);
      const datos = new Uint8Array(GRADIENTE);
      gradiente = new THREE.DataTexture(datos, datos.length, 1, THREE.RedFormat);
      gradiente.minFilter = gradiente.magFilter = THREE.NearestFilter;
      gradiente.needsUpdate = true;

      quieto = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;
      addEventListener('pointermove', e => { puntero.x = e.clientX; puntero.y = e.clientY; puntero.hay = true; }, { passive: true });
      document.addEventListener('visibilitychange', () => {
        if (document.hidden) { cancelAnimationFrame(raf); raf = 0; } else arrancar();
      });
      renderer.domElement.addEventListener('webglcontextlost', e => e.preventDefault());
      const q = fresco ? `?t=${Date.now()}` : '';
      await Promise.all([...CUADRILLA, GUIA].map(async c => {
        try {
          const m = await import(`./monos/${c.id}.js${q}`);
          if (typeof m.construir !== 'function') throw new Error(`monos/${c.id}.js no exporta construir(ctx)`);
          FORMAS[c.id] = m;
          retratos[c.id] = retratar(c.id, 96);   // 46 px a doble resolución; de paso comprueba que construye
        } catch (e) {
          delete FORMAS[c.id]; FALLAS[c.id] = e;
          console.warn(`${c.nombre} sigue en plano: su forma 3D falló.`, e);
        }
      }));
      return true;
    } catch (e) {
      console.warn('Sin personajes 3D, sigo con los dibujos planos.', e);
      renderer?.dispose(); renderer = null;
      return false;
    }
  })();
}

function retratar(id, px) {
  const v = crear(id, { retrato: true });
  posar(v, null);
  const lienzo = document.createElement('canvas');
  lienzo.width = lienzo.height = px;
  dibujarEn(v, px, px, lienzo.getContext('2d'));
  liberar(v);
  return lienzo.toDataURL('image/png');
}

export const retrato = id => retratos[id] || null;

export function montar(contenedor, id, { tamaño, trota = true, guia = false } = {}) {
  if (!renderer || !FORMAS[id]) return null;
  const v = crear(id, { trota, guia });
  const lienzo = document.createElement('canvas');
  lienzo.className = 'mono3d';
  lienzo.setAttribute('aria-hidden', 'true');
  v.lienzo = lienzo; v.ctx = lienzo.getContext('2d');
  v.inicio = quieto ? null : -1;
  let obs = null;
  const medir = el => {
    obs?.disconnect();
    if (tamaño) { v.ancho = v.alto = tamaño; return; }
    const r = el.getBoundingClientRect(); v.ancho = r.width; v.alto = r.height;
    obs = new ResizeObserver(([e]) => {
      v.ancho = e.contentRect.width; v.alto = e.contentRect.height;
      if (quieto) dibujar(v);
    });
    obs.observe(el);
  };
  contenedor.replaceChildren(lienzo);
  medir(contenedor);
  vivos.add(v);
  posar(v, null);
  if (quieto) dibujar(v); else arrancar();

  return {
    reaccionar(tipo) { if (!quieto) { v.reac = { tipo, t: -1 }; arrancar(); } },
    rumbo(d) { v.rumbo = Math.sign(d || 0); },
    mirar(x, y) { v.mira = typeof x === 'number' ? { x, y } : null; if (quieto) dibujar(v); },
    estado(e) {
      if (e === v.est) return;
      if (v.est === 'trabaja' && e === 'listo') v.reac = { tipo: 'si', t: -1 };
      v.est = e;
      if (quieto) dibujar(v);
    },
    entrar() { if (!quieto) { v.inicio = -1; arrancar(); } },
    mover(el) { el.replaceChildren(lienzo); medir(el); if (quieto) dibujar(v); },
    destruir() { obs?.disconnect(); vivos.delete(v); lienzo.remove(); liberar(v); }
  };
}
