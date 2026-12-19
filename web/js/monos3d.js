/* La cuadrilla en 3D: base compartida. Cada integrante es su herramienta, gordita y con cara.
   La FORMA de cada uno vive en su propio archivo, web/js/monos/<id>.js; aquí va todo lo común:
   renderer, materiales toon, cara (ojos, boca, parpadeo, mirada), sombra, animaciones y la API.

   API (la usa app.js y dev/mono.html)
     preparar({fresco})               → Promise<bool>: carga three, las 5 formas y crea el renderer.
                                        false = sin WebGL o sin three: todo sigue con los SVG.
                                        fresco: true agrega ?t=… a las formas para saltar la caché (dev).
     listo()                          → bool
     fallas()                         → {id: Error}: formas que no cargaron o no construyeron (esas usan SVG).
     montar(contenedor, id, {tamaño, salta}) → {reaccionar('si'|'no'), estado('espera'|'trabaja'|'listo'), mover(el), destruir()}
                                        salta: false si nunca va a estar en 'trabaja' (encuadra más justo).
                                        o null si ese personaje no tiene 3D.
     retrato(id)                      → dataURL fijo de 96 px para el muelle (46 px a doble resolución), sin sombra y
                                        ajustado al cuerpo, o null.

   Contrato de cada web/js/monos/<id>.js
     export function construir(ctx) → THREE.Group
       Frente hacia +z, arriba +y, unas 2 unidades de alto. No hace falta centrarlo: aquí se centra,
       se encuadra (justo, sin cortarse en ninguna pose), se gira, se le pone sombra y se anima.
       Opcional: grupo.userData.sombra = {x, z}: multiplica la sombra, que sale del ancho de la base
       (el 8 % más bajo del personaje); por omisión {x: 1, z: 1}.
       Opcional: pieza.userData.encuadre = false: esa pieza (p. ej. un cordel) no cuenta para
       encuadrar el retrato del muelle; en vivo siempre cuenta.
     ctx = {
       THREE,                          módulo three r187 completo
       color, fondo,                   color del cuerpo y de fondo del integrante (de personajes.js)
       colores: {TINTA, BLANCO, PAPEL, LIMA},
       mat(color)                      MeshToonMaterial con el gradiente de 3 pasos (el look de todos)
       plano(color)                    MeshBasicMaterial, sin sombreado
       malla(geo, mat)                 new THREE.Mesh(geo, mat)
       oscuro(color, f)                mezcla el color con tinta, f de 0 a 1 → '#rrggbb'
       rectRedondo(w, h, r)            THREE.Shape: rectángulo centrado de cantos redondeados
       extruir(shape, prof, bisel, segs = 6)  ExtrudeGeometry centrada en z, grosor total prof
       doblar(geo, k)                  curva la geometría: z -= k·x² (corrige normales)
       cara(grupo, {x = 0, y, z, sep, r, bocaY, boca = .85·r, bocaZ = z, bocaColor = TINTA})
                                       agrega dos ojos (centros en x ± sep, y, z; radio r) y la boca;
                                       el parpadeo y la mirada al puntero los anima esta base.
     }
     Todo lo que quede dentro del grupo se libera solo al desmontar (geometrías y materiales).

   Técnica: un solo WebGLRenderer fuera de pantalla. Cada personaje vivo tiene su propio <canvas> 2D;
   en cada cuadro se dibuja su escena en una esquina del renderer y se copia con drawImage.
   Un solo requestAnimationFrame para todos, en pausa con la pestaña oculta.

   three r187 vive en ../vendor/ (build de jsDelivr; en three.module.min.js se cambió el import de
   ./three.core.js a ./three.core.min.js). */

import { CUADRILLA, integrante } from './personajes.js';

const TINTA = '#101014', BLANCO = '#ffffff', PAPEL = '#F7F3E3', LIMA = '#C9F26B';

/* Puesta en escena */
const CAMARA = { fov: 26, aire: 0.03, aireRetrato: 0.02, elevacion: 0.14 };   // aire: fracción libre en el borde; elevacion: rad, mira un poco desde arriba
const GIRO_BASE = -0.38;                                     // rad: girado para que se note el volumen
const GRADIENTE = [70, 160, 255];                            // 3 pasos del sombreado toon (0–255)
const LUZ = { ambiente: 0.55 * Math.PI, directa: 0.62 * Math.PI, desde: [-2, 3, 4] };
const SOMBRA = { opacidad: 0.13, franja: 0.08, holgura: 1.15, minimo: 0.12 };   // franja: alto de la base que cuenta, como fracción del alto
const TIEMPOS = { entrada: 0.4, reaccion: 0.6, parpadeo: 0.14 };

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
    oscuro, rectRedondo, extruir, doblar,
    cara: (grupo, opciones) => cara(ctx, grupo, opciones)
  };
  return ctx;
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

/* ---------- escena de un personaje ---------- */

/* Puntos de muestra del modelo ya centrado (para encuadrar y para la sombra).
   cuerpo: true deja fuera lo marcado con userData.encuadre = false (p. ej. un cordel) — solo para el retrato. */
const excluido = o => { for (; o; o = o.parent) if (o.userData?.encuadre === false) return true; return false; };
function muestras(modelo, cuerpo) {
  modelo.updateWorldMatrix(true, true);
  const out = [], v = new THREE.Vector3();
  modelo.traverse(o => {
    const p = o.isMesh && o.geometry?.attributes?.position;
    if (!p || (cuerpo && excluido(o))) return;
    const paso = Math.max(1, Math.floor(p.count / 160));
    for (let i = 0; i < p.count; i += paso) { v.fromBufferAttribute(p, i).applyMatrix4(o.matrixWorld); out.push(v.x, v.y, v.z); }
  });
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

/* Cámara más cercana que deja ver todos los puntos, con el personaje subiendo/bajando entre dy[0] y dy[1]. */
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

/* Poses que puede tomar en vivo: giro de reposo, mirada al puntero, asentir, negar. */
const POSES_VIVO = [-0.55, -0.25, 0, 0.25, 0.55].flatMap(dy => [-0.35, 0, 0.35].map(rx => ({ rx, ry: GIRO_BASE + dy })));
const POSE_RETRATO = [{ rx: 0, ry: GIRO_BASE }];
const ALTURA = { flota: 0.05, salto: 0.24 };

function crear(id, { salta = true, retrato = false } = {}) {
  const c = integrante(id);
  const modelo = FORMAS[id].construir(contexto(c));
  if (!modelo?.isObject3D) throw new Error(`monos/${id}.js: construir(ctx) no devolvió un THREE.Group`);
  const caja = new THREE.Box3().setFromObject(modelo), centro = caja.getCenter(new THREE.Vector3());
  modelo.position.sub(centro);
  const cuerpo = new THREE.Group(); cuerpo.add(modelo);
  const raiz = new THREE.Group(); raiz.add(cuerpo);
  const tam = caja.getSize(new THREE.Vector3());
  const pts = muestras(modelo, false);

  const escena = new THREE.Scene();
  escena.add(new THREE.AmbientLight(BLANCO, LUZ.ambiente));
  const sol = new THREE.DirectionalLight(BLANCO, LUZ.directa);
  sol.position.set(...LUZ.desde);
  escena.add(sol, raiz);

  /* Sombra de contacto: del ancho de la BASE (la franja de más abajo, ya girada), no del ancho máximo. */
  const yMin = -tam.y / 2, franja = yMin + tam.y * SOMBRA.franja;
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
  sombra.position.set((bx0 + bx1) / 2, yMin - 0.04, (bz0 + bz1) / 2);
  sombra.visible = !retrato;
  escena.add(sombra);

  /* Nube para encuadrar: en vivo, todas las poses y la sombra; en el retrato, solo el cuerpo quieto. */
  let nube;
  if (retrato) nube = aCamara(muestras(modelo, true), POSE_RETRATO);
  else {
    const anillo = [];
    for (let a = 0; a < Math.PI * 2; a += Math.PI / 8)
      anillo.push(sombra.position.x + Math.cos(a) * sombra.scale.x, sombra.position.y, sombra.position.z + Math.sin(a) * sombra.scale.y);
    const cuerpoN = aCamara(pts, POSES_VIVO), sombraN = aCamara(anillo, [{ rx: 0, ry: 0 }]);
    nube = new Float32Array(cuerpoN.length + sombraN.length); nube.set(cuerpoN); nube.set(sombraN, cuerpoN.length);
  }
  const dy = retrato ? [0, 0] : [-ALTURA.flota, (salta ? ALTURA.salto : 0) + ALTURA.flota];

  const camara = new THREE.PerspectiveCamera(CAMARA.fov, 1, 0.1, 80);
  return { id, escena, camara, raiz, cuerpo, sombra, nube, dy, aire: retrato ? CAMARA.aireRetrato : CAMARA.aire,
    encuadres: new Map(), caraDe: modelo.userData.cara,
    sombraBase: sombra.scale.clone(), sombraX: sombra.position.x, fase: CUADRILLA.findIndex(x => x.id === id) * 1.37,
    est: 'espera', reac: null, mx: 0, my: 0, parpadeo: -1, proxParpadeo: 1.5 + Math.random() * 3,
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

function posar(v, t) {
  const { raiz, cuerpo, sombra, caraDe } = v;
  let x = 0, y = 0, ry = GIRO_BASE, rx = 0, sy = 1;
  if (!quieto && t != null) {
    if (puntero.hay && v.lienzo) {
      const r = v.lienzo.getBoundingClientRect();
      const mx = Math.max(-1, Math.min(1, (puntero.x - (r.left + r.width / 2)) / (innerWidth * 0.5)));
      const my = Math.max(-1, Math.min(1, (puntero.y - (r.top + r.height / 2)) / (innerHeight * 0.5)));
      v.mx += (mx - v.mx) * 0.12; v.my += (my - v.my) * 0.12;
    }
    ry += Math.sin(t * 0.7 + v.fase) * 0.07 + v.mx * 0.22;
    rx += v.my * 0.12;
    if (v.est === 'trabaja') {
      const s = Math.abs(Math.sin(t * 7 + v.fase));
      y = s * ALTURA.salto; sy = 1 + (s - 0.4) * 0.05;
    } else {
      y = Math.sin(t * 1.6 + v.fase) * ALTURA.flota;
    }
    if (v.inicio != null) {
      const e = (t - v.inicio) / TIEMPOS.entrada;
      if (e < 1) { const q = 1 - (1 - e) ** 3; x = -1.8 * (1 - q); ry -= (1 - q) * Math.PI * 1.5; }
      else v.inicio = null;
    }
    if (v.reac) {
      const p = (t - v.reac.t) / TIEMPOS.reaccion;
      if (p >= 1) v.reac = null;
      else if (v.reac.tipo === 'si') rx += Math.sin(p * Math.PI * 3) * 0.32 * (1 - p);
      else ry += Math.sin(p * Math.PI * 4) * 0.42 * (1 - p);
    }
    if (t > v.proxParpadeo) { v.parpadeo = t; v.proxParpadeo = t + 2.5 + Math.random() * 3.5; }
  }
  raiz.position.set(x, y, 0);
  raiz.rotation.set(rx, ry, 0);
  cuerpo.scale.set(1 / Math.sqrt(sy), sy, 1 / Math.sqrt(sy));
  const lejos = Math.max(0, y) * 1.6;
  sombra.scale.set(v.sombraBase.x * (1 - lejos * 0.4), v.sombraBase.y * (1 - lejos * 0.4), 1);
  sombra.material.opacity = SOMBRA.opacidad * (1 - lejos * 0.5);
  sombra.position.x = v.sombraX + x;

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
  destino.drawImage(renderer.domElement, 0, alto - h, w, h, 0, 0, w, h);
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
      await Promise.all(CUADRILLA.map(async c => {
        try {
          const m = await import(`./monos/${c.id}.js${q}`);
          if (typeof m.construir !== 'function') throw new Error(`monos/${c.id}.js no exporta construir(ctx)`);
          FORMAS[c.id] = m;
          retratos[c.id] = retratar(c.id, 96);   // 46 px en el muelle, a doble resolución   // de paso comprueba que construye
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

export function montar(contenedor, id, { tamaño, salta = true } = {}) {
  if (!renderer || !FORMAS[id]) return null;
  const v = crear(id, { salta });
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
    reaccionar(tipo) { if (!quieto) v.reac = { tipo, t: -1 }; },
    estado(e) {
      if (e === v.est) return;
      if (v.est === 'trabaja' && e === 'listo') v.reac = { tipo: 'si', t: -1 };
      v.est = e;
      if (quieto) dibujar(v);
    },
    mover(el) { el.replaceChildren(lienzo); medir(el); if (quieto) dibujar(v); },
    destruir() { obs?.disconnect(); vivos.delete(v); lienzo.remove(); liberar(v); }
  };
}
