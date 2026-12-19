/* Jorge en 3D para la presentación: un jefe de proyectos toon en su escritorio, con su propia escena three.js.
   Lo llama el módulo de index.html una vez montados los Brickies:  iniciar({ monos, H })
     monos: el módulo web/js/monos3d.js (para montar a Armando con su forma 3D);
     H:     {id: manija} de los Brickies ya montados en las .bkm (estado, rumbo, mirar, reaccionar).

   La historia sigue al guion de la presentación (la lámina activa es la .lam con clase «on»):
     1–4  Jorge solo, agobiado: encorvado, cejas y bigote caídos, pilas de papeles, nubecita con lluvia;
          teclea lento, se rasca la cabeza y suspira.
     5    Armando llega caminando hasta el escritorio y Jorge se gira a mirarlo.
     6    Armando da un saltito para llamarlos y se va a la derecha del escritorio; los seis Brickies llegan
          caminando en fila desde fuera del cuadro por la izquierda (los mueve este módulo, no la transición
          CSS de las .bk) y al volver de lámina se van caminando por donde llegaron.
     7–14 La semana: el Brickie del día camina al escritorio, toma su parte de una pila de papeles, la lleva
          y entra con ella al computador (las pilas bajan porque se las llevan); Jorge lo sigue con la mirada
          y se le va pasando la pena. En el paso de Jorge no entra nadie: él timbra la adjudicación.
     15+  Jorge feliz: los Brickies salen del computador, se reparten alrededor del escritorio y celebran con
          saltitos (Armando a la derecha); le pasan papeles, él los timbra y los deja en la bandeja de listos.
   Cada Brickie tiene un estado derivado de la lámina, así que retroceder o saltar con #N no depende de haber
   visto la animación anterior.
   Todo cambio de estado es gradual (ánimo, mirada, posiciones), hacia adelante y hacia atrás.

   Sin WebGL no hace nada: queda la casa SVG de siempre. Con prefers-reduced-motion: estados fijos.
   Un solo requestAnimationFrame, en pausa con la pestaña oculta o en la portada; pixelRatio acotado. */

const TINTA = '#101014', BLANCO = '#ffffff';
const GRADIENTE = [70, 160, 255];                      // el mismo sombreado toon de 3 pasos que los monos
const LUZ = { ambiente: 0.55 * Math.PI, directa: 0.62 * Math.PI, desde: [-2, 3, 4] };

/* Puesta en el escenario de 1920×1080 (px del escenario). */
const LIENZO = { x: 1000, y: 300, w: 920, h: 780 };    // dónde vive el canvas de Jorge
const SUELO = 905;                                     // la línea de suelo (#suelo) donde pisan todos
const ESCRITORIO_X = 1535;                             // centro del escritorio en el escenario
const PX = 82;                                         // px por unidad en el frente del escritorio
const CAM = { fov: 22, elev: 0.17 };
const ARMANDO = { x: 1240, der: 1785, fuera: -170, tam: 232, pie: 0.9, v: 540 };
  // x: donde llega (lámina 5); der: a la derecha del escritorio desde que llegan los Brickies; fuera: fuera del
  // cuadro. tam: lado del canvas (montado a ese tamaño, sin escalar por CSS): dibuja ~1,35× el alto de un Brickie.
  // pie: fracción del alto donde pisa; v: px/s al caminar.
const BK = { tam: 150, pie: 0.93, top: 765 };          // las .bk de index.html: 150 px, pisan al 93 %
const FILA = { fuera: -110, v: 430, sep: 175 };        // la llegada en fila: centro de partida, px/s y distancia entre ellos

/* Colores de Jorge y su oficina. */
const C = {
  piel: '#F2C4A0', pielOsc: '#E3A27E', pelo: '#3B2A22', camisa: '#A9CBEF', corbata: '#C4502F',
  pantalon: '#2E3445', zapato: '#1E1E24', silla: '#3A3A46', madera: '#E4B77E', maderaOsc: '#C98F55',
  monitor: '#2A2A33', teclado: '#E9E9E4', papel: '#FFFFFF', carpeta: '#EBC86A', maceta: '#C4502F',
  hoja: '#2E9E5B', taza: '#FFFFFF', cafe: '#6B4226', nube: '#A3A9B4', gota: '#5B8BD6', mejilla: '#F28B7E',
  boca: '#5A1F22', lengua: '#E06666', timbre: '#C8102E', casco: '#F2C230'
};

/* Ánimo por lámina (0 = agobiado, 1 = feliz) y qué mira Jorge. */
function guion(k, L) {
  const l = L[k];
  const paso = l?.dataset.bk ? +l.dataset.i : -1;
  if (k <= 0) return { ve: false, animo: 0, mira: 'pantalla', armando: false, feliz: false, paso: -1, accion: 'triste' };
  if (k <= 4) return { ve: true, animo: 0, mira: 'pantalla', armando: false, feliz: false, paso: -1, accion: 'triste' };
  if (k === 5) return { ve: true, animo: 0.14, mira: 'armando', armando: true, feliz: false, paso: -1, accion: 'quieto' };
  if (k === 6) return { ve: true, animo: 0.26, mira: 'fila', armando: true, feliz: false, paso: -1, accion: 'quieto' };
  if (paso < 0 && !l?.classList.contains('fin') && !/Antes/.test(l?.dataset.kick || '') && k < L.length - 2)
    return { ve: true, animo: 0.34, mira: 'fila', armando: true, feliz: false, paso: -1, accion: 'quieto' };
  if (paso >= 0) return { ve: true, animo: Math.min(0.82, 0.4 + paso * 0.07), mira: 'paso', armando: true, feliz: false, paso,
    accion: l.dataset.bk === 'tu' ? 'timbra' : 'semana' };
  return { ve: true, animo: 1, mira: 'feliz', armando: true, feliz: true, paso: -1, accion: 'feliz' };
}

/* Dónde se paran los Brickies cuando Jorge trabaja feliz: x del centro y, si van sobre el escritorio, en qué
   punto de la cubierta (coordenadas de la escena); si no, pisan la línea de suelo. */
const FELIZ = {
  uni: { mesa: [-2.55, 0.55] },          // sobre el escritorio, junto a los papeles: le pasa las hojas
  archi: { x: 1190 },                    // a la izquierda del escritorio: la derecha es de Armando
  compi: { x: 1330 },
  billi: { x: 1465 },
  cady: { x: 1600 },
  dell: { mesa: [2.45, 0.6] }            // sobre el escritorio, en la esquina de la cajonera
};

const suave = (a, b, x) => { const t = Math.max(0, Math.min(1, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const mezcla = (a, b, t) => a + (b - a) * t;
const campana = (a, b, x) => (x <= a || x >= b) ? 0 : Math.sin(Math.PI * (x - a) / (b - a));

export async function iniciar({ monos, H = {} } = {}) {
  const E = document.getElementById('escena');
  if (!E || E.querySelector('#j3')) return false;
  let THREE;
  try {
    const prueba = document.createElement('canvas');
    if (!(prueba.getContext('webgl2') || prueba.getContext('webgl'))) return false;
    THREE = await import('../vendor/three.module.min.js');
  } catch (e) { console.warn('Jorge sigue sin 3D.', e); return false; }

  const quieto = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;
  const L = [...document.querySelectorAll('.lam')];
  const V3 = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);

  /* ---------- lienzo y renderer ---------- */
  const lienzo = document.createElement('canvas');
  lienzo.id = 'j3';
  lienzo.setAttribute('aria-hidden', 'true');
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas: lienzo, alpha: true, antialias: true, powerPreference: 'low-power' });
  } catch (e) { console.warn('Jorge sigue sin 3D.', e); return false; }
  renderer.setClearColor(0x000000, 0);
  renderer.setPixelRatio(1);
  lienzo.addEventListener('webglcontextlost', e => e.preventDefault());

  const estilo = document.createElement('style');
  estilo.textContent = CSS;
  document.head.append(estilo);
  const primeraBk = E.querySelector('.bk');
  E.insertBefore(lienzo, primeraBk);
  E.classList.add('j3');
  if (quieto) E.classList.add('j3-quieto');

  const datos = new Uint8Array(GRADIENTE);
  const gradiente = new THREE.DataTexture(datos, datos.length, 1, THREE.RedFormat);
  gradiente.minFilter = gradiente.magFilter = THREE.NearestFilter;
  gradiente.needsUpdate = true;
  const mats = new Map();
  const mat = color => { if (!mats.has(color)) mats.set(color, new THREE.MeshToonMaterial({ color, gradientMap: gradiente })); return mats.get(color); };
  const malla = (geo, m) => new THREE.Mesh(geo, typeof m === 'string' ? mat(m) : m);

  function rectRedondo(w, h, r) {
    const s = new THREE.Shape(), x = -w / 2, y = -h / 2;
    s.moveTo(x + r, y); s.lineTo(x + w - r, y); s.quadraticCurveTo(x + w, y, x + w, y + r);
    s.lineTo(x + w, y + h - r); s.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
    s.lineTo(x + r, y + h); s.quadraticCurveTo(x, y + h, x, y + h - r);
    s.lineTo(x, y + r); s.quadraticCurveTo(x, y, x + r, y);
    return s;
  }
  function extruir(shape, prof, bisel, segs = 4) {
    const geo = new THREE.ExtrudeGeometry(shape, { depth: Math.max(0.001, prof - 2 * bisel), bevelEnabled: bisel > 0,
      bevelThickness: bisel, bevelSize: bisel, bevelSegments: segs, curveSegments: 12 });
    geo.translate(0, 0, -(prof - 2 * bisel) / 2);
    return geo;
  }
  /* Caja de cantos redondeados: w (x) × h (y) × d (z). */
  const caja = (w, h, d, r, color, bisel = Math.min(r, 0.04)) => malla(extruir(rectRedondo(w, h, r), d, bisel), color);
  /* Cilindro de alto 1 que se estira entre dos puntos. */
  const ARRIBA = V3(0, 1, 0), aux = V3();
  function entre(m, a, b) {
    const d = aux.subVectors(a, b), l = d.length() || 1e-4;
    m.position.addVectors(a, b).multiplyScalar(0.5);
    m.quaternion.setFromUnitVectors(ARRIBA, d.divideScalar(l));
    m.scale.set(1, l, 1);
  }

  /* ---------- escena ---------- */
  const escena = new THREE.Scene();
  escena.add(new THREE.AmbientLight(BLANCO, LUZ.ambiente));
  const sol = new THREE.DirectionalLight(BLANCO, LUZ.directa);
  sol.position.set(...LUZ.desde);
  escena.add(sol);

  const camara = new THREE.PerspectiveCamera(CAM.fov, LIENZO.w / LIENZO.h, 0.5, 120);
  {
    const D = LIENZO.h / (PX * 2 * Math.tan(THREE.MathUtils.degToRad(CAM.fov) / 2));
    const mira = V3(0, 2.6, 0);
    const pon = () => { camara.position.set(mira.x, mira.y + D * Math.sin(CAM.elev), mira.z + D * Math.cos(CAM.elev)); camara.lookAt(mira); camara.updateMatrixWorld(); };
    pon();
    // El pie delantero del escritorio cae justo en la línea de suelo, en ESCRITORIO_X.
    for (let i = 0; i < 4; i++) {
      const p = aPantalla(V3(0, 0, 0.85));
      mira.x -= (ESCRITORIO_X - p.x) / PX; mira.y += (SUELO - p.y) / PX;
      pon();
    }
  }
  /* Escena → px del escenario. */
  function aPantalla(v) {
    const p = v.clone().project(camara);
    return { x: LIENZO.x + (p.x + 1) / 2 * LIENZO.w, y: LIENZO.y + (1 - p.y) / 2 * LIENZO.h };
  }
  /* px del escenario → px de la ventana (para mirar() de los monos). */
  function aVentana(p) {
    const r = E.getBoundingClientRect(), s = r.width / 1920;
    return { x: r.left + p.x * s, y: r.top + p.y * s };
  }

  /* Sombra de contacto bajo el escritorio y la silla. */
  const sombra = malla(new THREE.CircleGeometry(1, 48), new THREE.MeshBasicMaterial({ color: TINTA, transparent: true, opacity: 0.12, depthWrite: false }));
  sombra.rotation.x = -Math.PI / 2; sombra.scale.set(3.7, 1.9, 1); sombra.position.set(0, 0.005, -0.35);
  escena.add(sombra);

  /* ---------- escritorio ---------- */
  const MESA = { y: 2.4, ancho: 6.5, fondo: 2.1 };
  const mesa = new THREE.Group(); escena.add(mesa);
  {
    const cubierta = malla(extruir(rectRedondo(MESA.ancho, MESA.fondo, 0.14), 0.22, 0.05), C.madera);   // en xy y girada: queda acostada
    cubierta.rotation.x = Math.PI / 2; cubierta.position.y = MESA.y - 0.11;
    mesa.add(cubierta);
    const canto = malla(new THREE.BoxGeometry(MESA.ancho - 0.2, 0.05, 0.02), C.maderaOsc);
    canto.position.set(0, MESA.y - 0.2, MESA.fondo / 2 + 0.002); mesa.add(canto);
    const frente = caja(MESA.ancho - 0.9, 1.8, 0.12, 0.08, C.maderaOsc);
    frente.position.set(0, 1.28, 0.72); mesa.add(frente);
    const cajonera = caja(1.5, 1.9, 1.7, 0.1, C.madera);
    cajonera.position.set(2.25, 1.2, -0.05); mesa.add(cajonera);
    for (const y of [1.75, 1.2, 0.65]) {
      const tirador = caja(0.5, 0.09, 0.08, 0.04, TINTA); tirador.position.set(2.25, y, 0.82); mesa.add(tirador);
      const linea = malla(new THREE.BoxGeometry(1.36, 0.025, 0.02), C.maderaOsc); linea.position.set(2.25, y + 0.27, 0.81); mesa.add(linea);
    }
    for (const [x, z] of [[-3.0, 0.82], [-3.0, -0.82]]) {
      const pata = malla(new THREE.CylinderGeometry(0.09, 0.08, MESA.y - 0.2, 16), TINTA);
      pata.position.set(x, (MESA.y - 0.2) / 2, z); mesa.add(pata);
    }
  }

  /* Monitor de lado, con la pantalla hacia Jorge y un poco hacia nosotros. */
  const pantallas = {};
  function lamina(feliz) {
    const c = document.createElement('canvas'); c.width = 512; c.height = 320;
    const g = c.getContext('2d');
    g.fillStyle = '#FFFFFF'; g.fillRect(0, 0, 512, 320);
    if (!feliz) {
      g.fillStyle = '#E9E9E4'; g.fillRect(0, 0, 512, 42);
      for (let i = 0; i < 7; i++) {
        const y = 52 + i * 38;
        for (let j = 0; j < 4; j++) {
          const malo = (i * 7 + j * 3) % 5 === 1;
          g.fillStyle = malo ? '#F3B3A0' : '#ECECE8';
          g.fillRect(12 + j * 124, y, 112 - (i + j) % 3 * 14, 26);
        }
      }
      g.fillStyle = '#C4502F'; g.font = 'bold 190px sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle';
      g.fillText('?', 390, 175); g.fillText('?', 150, 190);
    } else {
      g.fillStyle = '#149E5C'; g.fillRect(0, 0, 512, 42);
      const cols = ['#149E5C', '#2F6BFF', '#F2A900'];
      [440, 330, 250].forEach((w, i) => {
        const y = 70 + i * 82;
        g.fillStyle = '#101014'; g.font = 'bold 54px sans-serif'; g.textBaseline = 'middle'; g.fillText(String(i + 1), 18, y + 26);
        g.fillStyle = cols[i]; g.fillRect(66, y, w - 66, 52);
      });
      g.strokeStyle = '#FFFFFF'; g.lineWidth = 16; g.lineCap = g.lineJoin = 'round';
      g.beginPath(); g.moveTo(330, 96); g.lineTo(356, 118); g.lineTo(400, 72); g.stroke();
    }
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4;
    return t;
  }
  pantallas.triste = lamina(false); pantallas.feliz = lamina(true);
  const monitor = new THREE.Group(); mesa.add(monitor);
  const pantalla = malla(new THREE.PlaneGeometry(1.62, 1.0), new THREE.MeshBasicMaterial({ map: pantallas.triste }));
  // destello de la pantalla cuando un Brickie entra o sale del computador
  const destello = malla(new THREE.PlaneGeometry(1.62, 1.0), new THREE.MeshBasicMaterial({ color: '#FFFFFF', transparent: true, opacity: 0, depthWrite: false }));
  {
    const marco = caja(1.84, 1.2, 0.12, 0.08, C.monitor); marco.position.y = 1.15; monitor.add(marco);
    pantalla.position.set(0, 1.15, 0.065); monitor.add(pantalla);
    destello.position.set(0, 1.15, 0.07); monitor.add(destello);
    const cuello = caja(0.2, 0.6, 0.1, 0.05, C.monitor); cuello.position.set(0, 0.38, -0.12); monitor.add(cuello);
    const pie = caja(0.8, 0.07, 0.5, 0.03, C.monitor); pie.position.set(0, 0.04, -0.08); monitor.add(pie);
    monitor.position.set(1.55, MESA.y, -0.45); monitor.rotation.y = -0.62;
  }
  /* Teclado, mouse, taza y planta. */
  {
    const teclado = caja(1.45, 0.08, 0.5, 0.04, C.teclado); teclado.position.set(0.05, MESA.y + 0.04, -0.15); mesa.add(teclado);
    for (let f = 0; f < 3; f++) {
      const fila = malla(new THREE.BoxGeometry(1.25, 0.03, 0.09), '#C9C9C2');
      fila.position.set(0.05, MESA.y + 0.09, -0.3 + f * 0.14); mesa.add(fila);
    }
    const mouse = malla(new THREE.SphereGeometry(0.13, 16, 10), C.teclado); mouse.scale.set(0.8, 0.45, 1.1);
    mouse.position.set(1.0, MESA.y + 0.04, -0.05); mesa.add(mouse);
  }
  const taza = new THREE.Group(); mesa.add(taza);
  {
    const cuerpo = malla(new THREE.CylinderGeometry(0.2, 0.18, 0.42, 24), C.taza); cuerpo.position.y = 0.21; taza.add(cuerpo);
    const cafe = malla(new THREE.CircleGeometry(0.17, 20), C.cafe); cafe.rotation.x = -Math.PI / 2; cafe.position.y = 0.4; taza.add(cafe);
    const asa = malla(new THREE.TorusGeometry(0.11, 0.035, 8, 16), C.taza); asa.position.set(0.2, 0.22, 0); taza.add(asa);
    const franja = malla(new THREE.CylinderGeometry(0.203, 0.19, 0.08, 24), C.corbata); franja.position.y = 0.24; taza.add(franja);
    taza.position.set(-0.95, MESA.y, 0.5);
  }
  const vapor = [];
  for (let i = 0; i < 3; i++) {
    const v = malla(new THREE.SphereGeometry(0.07, 10, 8), new THREE.MeshBasicMaterial({ color: '#FFFFFF', transparent: true, opacity: 0, depthWrite: false }));
    taza.add(v); vapor.push(v);
  }
  const planta = new THREE.Group(), hojas = new THREE.Group(); mesa.add(planta);
  {
    const maceta = malla(new THREE.CylinderGeometry(0.3, 0.22, 0.5, 20), C.maceta); maceta.position.y = 0.25; planta.add(maceta);
    const borde = malla(new THREE.CylinderGeometry(0.34, 0.34, 0.1, 20), C.maceta); borde.position.y = 0.48; planta.add(borde);
    hojas.position.y = 0.5; planta.add(hojas);
    [[0, 0.62, 0], [-0.7, 0.5, 0.3], [0.7, 0.5, -0.2], [-0.35, 0.44, -0.9], [0.4, 0.42, 1.0]].forEach(([rz, l, ry]) => {
      const tallo = new THREE.Group(); tallo.rotation.set(0, ry, rz);
      const hoja = malla(new THREE.SphereGeometry(0.17, 14, 10), C.hoja); hoja.scale.set(0.75, 1.5, 0.4); hoja.position.y = l * 0.75;
      const palo = malla(new THREE.CylinderGeometry(0.025, 0.03, l * 0.6, 6), C.hoja); palo.position.y = l * 0.3;
      tallo.add(palo, hoja); tallo.userData.rz = rz; hojas.add(tallo);
    });
    planta.position.set(2.85, MESA.y, -0.62);
  }

  /* Papeles: pilas de hojas sueltas (instanciadas). Triste: altas y desordenadas. Feliz: pocas y alineadas. */
  const PILAS = [
    { x: -2.45, z: -0.35, max: 34, min: 2 },
    { x: -1.6, z: 0.12, max: 22, min: 0 },
    { x: -2.4, z: 0.62, max: 9, min: 0 },
    { x: 1.55, z: 0.55, max: 0, min: 7, listos: true }     // bandeja de listos, a la derecha del teclado
  ];
  const HOJA = { w: 0.92, h: 0.042, d: 1.12 };
  const nHojas = PILAS.reduce((n, p) => n + Math.max(p.max, p.min) + 3, 0);
  const papeles = new THREE.InstancedMesh(new THREE.BoxGeometry(HOJA.w, HOJA.h, HOJA.d), mat(C.papel), nHojas);
  papeles.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  mesa.add(papeles);
  const hojasInfo = [];
  {
    let semilla = 7; const azar = () => (semilla = (semilla * 16807) % 2147483647) / 2147483647;
    const col = new THREE.Color();
    PILAS.forEach((p, ip) => {
      const n = Math.max(p.max, p.min) + 3;
      for (let i = 0; i < n; i++) {
        const carpeta = !p.listos && i % 6 === 3;
        hojasInfo.push({ pila: ip, i, dx: (azar() - 0.5) * 0.3, dz: (azar() - 0.5) * 0.3, ry: (azar() - 0.5) * 0.8, rz: (azar() - 0.5) * 0.08 });
        papeles.setColorAt(hojasInfo.length - 1, col.set(carpeta ? C.carpeta : p.listos && i % 3 === 0 ? '#E3F4E9' : C.papel));
      }
    });
    papeles.instanceColor.needsUpdate = true;
  }
  const bandeja = new THREE.Group(); mesa.add(bandeja);
  {
    const base = caja(1.12, 0.06, 1.3, 0.04, '#7FB89A'); base.position.y = 0.03; bandeja.add(base);
    for (const s of [-1, 1]) { const lado = caja(0.06, 0.2, 1.3, 0.025, '#7FB89A'); lado.position.set(s * 0.56, 0.1, 0); bandeja.add(lado); }
    bandeja.position.set(PILAS[3].x, MESA.y, PILAS[3].z);
  }
  const hojaM = new THREE.Object3D();
  let ultimoOrden = -1, extraListos = 0;
  function ordenarPapeles(m) {
    const clave = Math.round(m * 200) + extraListos * 1000 + PILAS.map((p, i) => p.listos ? 0 : pilaN(i)).join(',');
    if (clave === ultimoOrden) return;
    ultimoOrden = clave;
    const desorden = 1 - suave(0.15, 0.95, m);
    hojasInfo.forEach((h, idx) => {
      const p = PILAS[h.pila];
      let n = p.listos ? Math.round(mezcla(p.max, p.min, suave(0.05, 0.95, m))) : pilaN(h.pila);
      if (p.listos) n = Math.min(Math.max(p.max, p.min) + 3, n + extraListos);
      if (h.i >= n) { hojaM.scale.setScalar(0); hojaM.updateMatrix(); papeles.setMatrixAt(idx, hojaM.matrix); return; }
      const alto = h.i / Math.max(1, n);   // las de arriba se desordenan más
      const d = desorden * (0.35 + 0.65 * alto);
      hojaM.position.set(p.x + h.dx * d, MESA.y + (p.listos ? 0.07 : 0) + HOJA.h * (h.i + 0.5) * 1.05, p.z + h.dz * d);
      hojaM.rotation.set(0, h.ry * d, h.rz * d);
      hojaM.scale.setScalar(1);
      hojaM.updateMatrix();
      papeles.setMatrixAt(idx, hojaM.matrix);
    });
    papeles.instanceMatrix.needsUpdate = true;
  }
  /* La hoja que viaja (de Uni a Jorge, de Jorge a la bandeja) y su timbre. */
  const hojaViaje = new THREE.Group(); mesa.add(hojaViaje);
  const hojaV = malla(new THREE.BoxGeometry(HOJA.w, HOJA.h, HOJA.d), C.papel); hojaViaje.add(hojaV);
  const marca = malla(new THREE.CircleGeometry(0.2, 24), new THREE.MeshBasicMaterial({ color: C.timbre, transparent: true, opacity: 0 }));
  marca.rotation.x = -Math.PI / 2; marca.position.set(0.12, HOJA.h / 2 + 0.003, 0.1); hojaViaje.add(marca);
  hojaViaje.visible = false;
  const timbre = new THREE.Group();
  {
    const mango = malla(new THREE.SphereGeometry(0.14, 16, 12), C.timbre); mango.position.y = 0.42; mango.scale.y = 0.9;
    const cuello = malla(new THREE.CylinderGeometry(0.06, 0.08, 0.3, 12), '#8A5A2B'); cuello.position.y = 0.22;
    const base = caja(0.4, 0.12, 0.3, 0.03, TINTA); base.position.y = 0.06;
    timbre.add(mango, cuello, base);
  }
  timbre.visible = false; escena.add(timbre);

  /* ---------- Jorge ---------- */
  const J = { cadera: V3(0, 1.72, -1.62) };
  const jorge = new THREE.Group(); escena.add(jorge);
  /* Silla. */
  {
    const asiento = malla(extruir(rectRedondo(1.6, 1.45, 0.25), 0.28, 0.08), C.silla); asiento.rotation.x = Math.PI / 2;
    asiento.position.set(0, 1.5, -1.6); jorge.add(asiento);
    const respaldo = caja(1.75, 1.75, 0.26, 0.4, C.silla, 0.08); respaldo.position.set(0, 2.75, -2.42); respaldo.rotation.x = -0.1; jorge.add(respaldo);
    const poste = malla(new THREE.CylinderGeometry(0.08, 0.08, 1.2, 12), TINTA); poste.position.set(0, 0.85, -1.6); jorge.add(poste);
    const barra = malla(new THREE.CylinderGeometry(0.07, 0.07, 1.0, 10), TINTA); barra.position.set(0, 2.0, -2.35); barra.rotation.x = -0.1; jorge.add(barra);
  }
  /* Piernas sentadas (casi no se ven: las tapa el frente del escritorio). */
  {
    const pant = mat(C.pantalon);
    for (const s of [-1, 1]) {
      const muslo = malla(new THREE.CapsuleGeometry(0.27, 0.8, 4, 12), pant); muslo.rotation.x = Math.PI / 2;
      muslo.position.set(s * 0.36, 1.75, -1.05); jorge.add(muslo);
      const canilla = malla(new THREE.CapsuleGeometry(0.22, 1.05, 4, 12), pant); canilla.position.set(s * 0.38, 1.0, -0.55); jorge.add(canilla);
      const zapato = malla(new THREE.SphereGeometry(0.26, 16, 10), C.zapato); zapato.scale.set(0.9, 0.55, 1.4);
      zapato.position.set(s * 0.4, 0.14, -0.38); jorge.add(zapato);
    }
  }
  /* Tronco: gira sobre la cadera (encorvado ↔ erguido). */
  const tronco = new THREE.Group(); tronco.position.copy(J.cadera); jorge.add(tronco);
  {
    const camisa = malla(new THREE.CapsuleGeometry(0.66, 0.55, 8, 20), C.camisa);
    camisa.scale.set(1.12, 1, 0.84); camisa.position.y = 0.82; tronco.add(camisa);
    const panza = malla(new THREE.SphereGeometry(0.7, 20, 14), C.camisa); panza.scale.set(1.05, 0.9, 0.9); panza.position.set(0, 0.42, 0.08); tronco.add(panza);
    const cuello = malla(new THREE.CylinderGeometry(0.24, 0.26, 0.3, 16), C.piel); cuello.position.y = 1.62; tronco.add(cuello);
    for (const s of [-1, 1]) {   // cuello de la camisa: dos solapas blancas
      const solapa = malla(new THREE.ConeGeometry(0.17, 0.34, 3), BLANCO);
      solapa.position.set(s * 0.15, 1.45, 0.5); solapa.rotation.set(0.35, 0, s * 2.3); solapa.scale.z = 0.4; tronco.add(solapa);
    }
    const nudo = malla(new THREE.SphereGeometry(0.1, 12, 10), C.corbata); nudo.scale.set(1, 0.9, 0.6); nudo.position.set(0, 1.38, 0.56); tronco.add(nudo);
    const forma = new THREE.Shape(); forma.moveTo(-0.07, 0); forma.lineTo(0.07, 0); forma.lineTo(0.13, -0.62); forma.lineTo(0, -0.75); forma.lineTo(-0.13, -0.62); forma.closePath();
    const corbata = malla(extruir(forma, 0.05, 0.015, 2), C.corbata); corbata.position.set(0, 1.33, 0.57); corbata.rotation.x = -0.32; tronco.add(corbata);
    const bolsillo = malla(new THREE.BoxGeometry(0.28, 0.24, 0.02), '#93B9E2'); bolsillo.position.set(-0.36, 1.0, 0.55); bolsillo.rotation.set(-0.15, -0.45, 0); tronco.add(bolsillo);
    const lapiz = malla(new THREE.CylinderGeometry(0.03, 0.03, 0.26, 8), C.casco); lapiz.position.set(-0.32, 1.15, 0.55); lapiz.rotation.set(-0.15, 0, 0.1); tronco.add(lapiz);
  }
  const HOMBRO = { x: 0.74, y: 1.28 };
  /* Cabeza: pivote en el cuello. */
  const cuelloP = new THREE.Group(); cuelloP.position.set(0, 1.62, 0.02); tronco.add(cuelloP);
  const cabeza = new THREE.Group(); cabeza.position.set(0, 0.86, 0.04); cuelloP.add(cabeza);
  const R = 0.9;
  const cara = {};
  {
    const craneo = malla(new THREE.SphereGeometry(R, 40, 28), C.piel); craneo.scale.set(1, 0.97, 0.95); cabeza.add(craneo);
    for (const s of [-1, 1]) {
      const oreja = malla(new THREE.SphereGeometry(0.2, 16, 12), C.piel); oreja.scale.set(0.5, 1, 0.75); oreja.position.set(s * 0.88, -0.02, -0.02); cabeza.add(oreja);
    }
    const pelo = malla(new THREE.SphereGeometry(R * 1.035, 40, 20, 0, Math.PI * 2, 0, 1.2), C.pelo);
    pelo.rotation.x = -0.5; pelo.position.y = 0.02; cabeza.add(pelo);
    const nuca = malla(new THREE.SphereGeometry(R * 1.02, 32, 16, 0, Math.PI * 2, 0, 1.3), C.pelo);
    nuca.rotation.x = -1.3; nuca.scale.set(1, 1, 0.95); cabeza.add(nuca);
    const mecha = malla(new THREE.CapsuleGeometry(0.065, 0.2, 4, 8), C.pelo); mecha.position.set(0.12, 0.96, 0.12); cabeza.add(mecha);
    cara.mecha = mecha;
    const nariz = malla(new THREE.SphereGeometry(0.17, 18, 14), C.pielOsc); nariz.scale.set(1, 0.85, 0.8); nariz.position.set(0, -0.1, 0.9); cabeza.add(nariz);
    cara.ojos = []; cara.pupilas = []; cara.parpados = []; cara.cejas = []; cara.mejillas = []; cara.bigote = [];
    for (const s of [-1, 1]) {
      const ojo = new THREE.Group(); ojo.position.set(s * 0.31, 0.15, 0.79); cabeza.add(ojo);
      const blanco = malla(new THREE.SphereGeometry(0.17, 24, 16), BLANCO); blanco.scale.z = 0.55; ojo.add(blanco);
      const pupila = malla(new THREE.SphereGeometry(0.088, 16, 12), new THREE.MeshBasicMaterial({ color: TINTA })); pupila.scale.z = 0.45; pupila.position.z = 0.085; ojo.add(pupila);
      // Párpado: medio domo que gira desde atrás del ojo (abierto) hasta taparlo (cerrado); aplanado como el ojo.
      const parpado = malla(new THREE.SphereGeometry(0.188, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2), C.piel);
      const pg = new THREE.Group(), plano = new THREE.Group(); plano.scale.z = 0.6; pg.add(parpado); plano.add(pg); ojo.add(plano);
      cara.ojos.push(ojo); cara.pupilas.push(pupila); cara.parpados.push(pg);
      const ceja = malla(new THREE.CapsuleGeometry(0.05, 0.27, 4, 8), C.pelo); ceja.rotation.z = Math.PI / 2;
      const cg = new THREE.Group(); cg.position.set(s * 0.32, 0.43, 0.72); cg.add(ceja); cabeza.add(cg); cara.cejas.push(cg);
      const mejilla = malla(new THREE.SphereGeometry(0.15, 16, 12), new THREE.MeshBasicMaterial({ color: C.mejilla, transparent: true, opacity: 0 }));
      mejilla.scale.z = 0.3; mejilla.position.set(s * 0.53, -0.22, 0.67); mejilla.rotation.y = s * 0.6; cabeza.add(mejilla); cara.mejillas.push(mejilla);
      const bg = new THREE.Group(); bg.position.set(s * 0.06, -0.27, 0.84); cabeza.add(bg);
      const pelos = malla(new THREE.CapsuleGeometry(0.085, 0.2, 4, 10), C.pelo); pelos.rotation.z = Math.PI / 2; pelos.position.x = s * 0.15; pelos.scale.z = 0.7;
      bg.add(pelos); bg.userData.s = s; cara.bigote.push(bg);
    }
    const bocaAbierta = malla(new THREE.CircleGeometry(0.21, 28, Math.PI, Math.PI), C.boca);
    bocaAbierta.position.set(0, -0.5, 0.735); bocaAbierta.rotation.x = 0.6; cabeza.add(bocaAbierta);
    const lengua = malla(new THREE.CircleGeometry(0.11, 20, 0, Math.PI), C.lengua); lengua.position.set(0, -0.2, 0.004); bocaAbierta.add(lengua);
    cara.bocaAbierta = bocaAbierta;
    cara.boca = malla(new THREE.BufferGeometry(), new THREE.MeshBasicMaterial({ color: TINTA })); cabeza.add(cara.boca);
    cara.curva = null;
  }
  function boca(curva, ancho) {
    if (cara.curva !== null && Math.abs(curva - cara.curva) < 0.004 && Math.abs(ancho - cara.ancho) < 0.004) return;
    cara.curva = curva; cara.ancho = ancho;
    const y = -0.53, z = 0.76;
    const c = new THREE.QuadraticBezierCurve3(V3(-ancho, y + curva * 0.35, z - 0.05), V3(0, y - curva, z + 0.02), V3(ancho, y + curva * 0.35, z - 0.05));
    cara.boca.geometry.dispose();
    cara.boca.geometry = new THREE.TubeGeometry(c, 20, 0.035, 8, false);
  }
  /* Brazos: hombro, codo y mano, puestos cada cuadro con una IK de dos huesos hacia la mano. */
  const BRAZO = { a: 0.86, b: 0.82 };
  const brazos = [-1, 1].map(s => {
    const hombro = malla(new THREE.SphereGeometry(0.26, 16, 12), C.camisa);
    const brazo = malla(new THREE.CylinderGeometry(0.21, 0.19, 1, 14), C.camisa);
    const puno = malla(new THREE.CylinderGeometry(0.2, 0.2, 1, 14), C.camisa);   // manga arremangada en el codo
    const codo = malla(new THREE.SphereGeometry(0.16, 12, 10), C.piel);
    const ante = malla(new THREE.CylinderGeometry(0.15, 0.13, 1, 12), C.piel);
    const mano = malla(new THREE.SphereGeometry(0.2, 16, 12), C.piel); mano.scale.set(1, 0.75, 1.1);
    jorge.add(hombro, brazo, puno, codo, ante, mano);
    return { s, hombro, brazo, puno, codo, ante, mano, meta: V3(), polo: V3() };
  });
  const tmp = { S: V3(), E: V3(), u: V3(), n: V3(), p: V3(), w: V3() };
  function ponerBrazo(b) {
    const { S, E, u, n, p, w } = tmp;
    tronco.localToWorld(S.set(b.s * HOMBRO.x, HOMBRO.y, 0));
    jorge.worldToLocal(S);
    const T = b.meta;
    u.subVectors(T, S); let d = u.length(); u.normalize();
    d = Math.min(d, BRAZO.a + BRAZO.b - 0.02);
    const x = (BRAZO.a * BRAZO.a - BRAZO.b * BRAZO.b + d * d) / (2 * d), h = Math.sqrt(Math.max(0, BRAZO.a * BRAZO.a - x * x));
    n.copy(b.polo).addScaledVector(u, -b.polo.dot(u)).normalize();
    E.copy(S).addScaledVector(u, x).addScaledVector(n, h);
    w.copy(S).addScaledVector(u, d);
    b.hombro.position.copy(S);
    entre(b.brazo, S, E);
    p.lerpVectors(S, E, 0.82); entre(b.puno, p, E); b.puno.scale.x = b.puno.scale.z = 1.08;
    b.codo.position.copy(E);
    entre(b.ante, E, w);
    b.mano.position.copy(w);
    b.mano.quaternion.copy(b.ante.quaternion);
  }

  /* Nubecita con lluvia (triste) y destellos (feliz), sobre la cabeza. */
  const nube = new THREE.Group(); escena.add(nube);
  {
    const gris = mat(C.nube);
    [[0, 0, 0.42], [-0.42, -0.08, 0.3], [0.45, -0.06, 0.33], [0.18, 0.2, 0.3], [-0.2, 0.16, 0.28]].forEach(([x, y, r]) => {
      const b = malla(new THREE.SphereGeometry(r, 18, 12), gris); b.position.set(x, y, 0); b.scale.z = 0.7; nube.add(b);
    });
  }
  const gotas = [];
  for (let i = 0; i < 5; i++) {
    const g = malla(new THREE.CapsuleGeometry(0.04, 0.12, 3, 8), C.gota); nube.add(g); gotas.push({ m: g, x: -0.5 + i * 0.25, f: i * 0.37 });
  }
  const destellos = [];
  {
    const f = new THREE.Shape(); const n = 4;
    for (let i = 0; i < n * 2; i++) { const a = i * Math.PI / n, r = i % 2 ? 0.07 : 0.24; f[i ? 'lineTo' : 'moveTo'](Math.sin(a) * r, Math.cos(a) * r); }
    f.closePath();
    const geo = new THREE.ShapeGeometry(f);
    for (let i = 0; i < 4; i++) {
      const d = malla(geo, new THREE.MeshBasicMaterial({ color: i % 2 ? '#F2C230' : '#FF5A36', side: THREE.DoubleSide }));
      escena.add(d); destellos.push({ m: d, f: i * 1.6, x: [-1.35, 1.3, -1.0, 1.45][i], y: [0.55, 0.9, 1.25, 0.2][i] });
    }
  }
  const suspiro = new THREE.Group(); escena.add(suspiro);
  {
    const m = new THREE.MeshBasicMaterial({ color: '#DDE3EA', transparent: true, opacity: 0, depthWrite: false });
    [[0, 0, 0.16], [0.17, 0.07, 0.12], [-0.15, 0.05, 0.11]].forEach(([x, y, r]) => { const b = malla(new THREE.SphereGeometry(r, 12, 10), m); b.position.set(x, y, 0); suspiro.add(b); });
    suspiro.userData.m = m;
  }

  /* ---------- Armando (el mono de la app) ---------- */
  const arm = document.createElement('div');
  arm.className = 'j3-arm';
  E.insertBefore(arm, primeraBk);
  const hArm = monos?.montar?.(arm, 'armando', { tamaño: ARMANDO.tam, guia: true }) || null;
  const armTop = SUELO - ARMANDO.tam * ARMANDO.pie;
  const ponArmando = (x, ms = 0) => {
    arm.style.transitionDuration = ms ? ms + 'ms, .3s' : '0s, .3s';
    arm.style.transform = `translate(${x - ARMANDO.tam / 2}px, ${armTop}px)`;
  };
  ponArmando(ARMANDO.fuera);
  /* Dónde está ahora (también a medio camino): el translate que el navegador está pintando. */
  const armandoAhora = () => {
    const tr = getComputedStyle(arm).transform;
    return (tr && tr !== 'none' ? new DOMMatrixReadOnly(tr).m41 : ARMANDO.fuera - ARMANDO.tam / 2) + ARMANDO.tam / 2;
  };
  /* Camina hasta x (centro) a paso parejo; la cola del globo lo sigue. */
  function caminaArmando(x, alLlegar) {
    clearTimeout(st.armTimer);
    const desde = armandoAhora(), d = x - desde, ms = quieto ? 0 : Math.round(Math.abs(d) / ARMANDO.v * 1000);
    st.armX = x;
    E.style.setProperty('--j3-cola', x + 'px'); E.style.setProperty('--j3-cola-ms', ms + 'ms');
    if (ms < 40) { ponArmando(x); hArm?.rumbo(0); alLlegar?.(); return; }
    ponArmando(desde); void arm.offsetWidth; ponArmando(x, ms);
    hArm?.mirar(); hArm?.rumbo(Math.sign(d)); hArm?.estado('trabaja');
    st.armTimer = setTimeout(() => { hArm?.rumbo(0); hArm?.estado('listo'); alLlegar?.(); }, ms);
  }

  /* ---------- los Brickies ----------
     Los mueve este módulo entero: posición de los pies (x, y en px del escenario), escala y opacidad van a
     variables CSS que una regla !important aplica a la .bk (así no pelea con lo que index.html pone en cada
     lámina). Cada uno tiene un estado lógico (est), derivado de la lámina:
       fuera  fuera del cuadro por la izquierda (antes de que Armando los llame)
       fila   en su lugar de la fila (atenuado en las láminas de paso si no es el del día)
       viaje  el del día: camina al escritorio, toma su parte de una pila, la lleva y entra con ella al monitor
       dentro ya entró al computador (no se ve); su parte de la pila ya no está en el escritorio
       feliz  salió del computador y celebra alrededor de Jorge
     Pasar de un estado a otro arma un plan (tramos con duración) desde donde esté, hacia adelante o atrás. */
  const PASO = {};                                        // id → índice del paso (data-i) en que trabaja
  L.forEach(l => { if (l.dataset.bk) PASO[l.dataset.bk] = +l.dataset.i; });
  /* De qué pila saca cada uno y cuántas hojas: entre todos dejan las pilas en su mínimo. */
  const CARGA = { uni: [0, 11], compi: [1, 11], billi: [2, 9], archi: [0, 11], dell: [1, 11], cady: [0, 10] };
  const VIAJE = { v: 520, salto: 1590, escala: 0.22, hop: 55 };   // px/s; x desde donde salta al monitor
  escena.updateMatrixWorld(true);
  const monW = V3(); pantalla.getWorldPosition(monW);
  const MON = aPantalla(monW);
  const MON_PIE = { x: MON.x, y: MON.y + 18 };           // dónde quedan los pies, ya chiquito, dentro de la pantalla
  const tomaX = ip => aPantalla(V3(PILAS[ip].x, 0, 0.85)).x;
  /* px del escenario → punto de la escena en el plano z. */
  const rayo = V3();
  function deEscenario(px, py, z) {
    rayo.set((px - LIENZO.x) / LIENZO.w * 2 - 1, 1 - (py - LIENZO.y) / LIENZO.h * 2, 0.5).unproject(camara).sub(camara.position).normalize();
    return camara.position.clone().addScaledVector(rayo, (z - camara.position.z) / rayo.z);
  }

  const bks = [...E.querySelectorAll('.bk')].map(el => {
    const id = el.dataset.k || el.querySelector('.bkm')?.dataset.id;
    const izq = parseFloat(el.style.left) || 0, c = izq + BK.tam / 2;
    return { el, id, izq, c, h: H[id], est: 'fuera', x: FILA.fuera, y: SUELO, s: 1, o: 0, dim: 1, hop: -1,
      dentro: false, tomo: false, carga: null, plan: null, pila: null };
  });
  [...bks].sort((p, q) => q.c - p.c).forEach((b, r) => { b.rIn = r; });
  [...bks].sort((p, q) => p.c - q.c).forEach((b, r) => { b.rOut = r; });
  [...bks].sort((p, q) => (PASO[p.id] ?? 9) - (PASO[q.id] ?? 9)).forEach((b, r) => { b.rFeliz = r; });
  /* Dónde va cada uno cuando Jorge está feliz (pies, en px del escenario). */
  for (const b of bks) {
    const f = FELIZ[b.id] || { x: b.c };
    if (f.mesa) { const p = aPantalla(V3(f.mesa[0], MESA.y, f.mesa[1])); b.fx = p.x; b.fy = p.y; }
    else { b.fx = f.x; b.fy = SUELO; }
  }
  /* La pila que carga cada uno: hojas sueltas (y una carpeta), en la escena. */
  for (const b of bks) {
    const [, n] = CARGA[b.id] || [0, 8];
    const g = new THREE.Group(); g.visible = false; escena.add(g);
    for (let i = 0; i < n; i++) {
      const hoja = malla(new THREE.BoxGeometry(HOJA.w, HOJA.h, HOJA.d), i % 5 === 2 ? C.carpeta : C.papel);
      hoja.position.set(Math.sin(i * 2.1) * 0.04, HOJA.h * (i + 0.5) * 1.05, Math.cos(i * 1.7) * 0.04);
      hoja.rotation.y = Math.sin(i * 1.3) * 0.08; g.add(hoja);
    }
    g.scale.setScalar(0.8);
    b.pila = g;
  }

  function ponBk(b) {
    const hop = b.hop >= 0 ? Math.abs(Math.sin(Math.min(2, b.hop) * Math.PI)) * 38 : 0;
    const st = b.el.style;
    st.setProperty('--j3x', (b.x - b.c).toFixed(1) + 'px');
    st.setProperty('--j3y', (b.y - SUELO - hop).toFixed(1) + 'px');
    st.setProperty('--j3s', b.s.toFixed(3));
    st.setProperty('--j3o', (b.o * b.dim).toFixed(3));
    b.el.classList.toggle('j3-camina', !!b.plan || b.est !== 'fila');
  }
  bks.forEach(ponBk);

  /* Un plan: tramos {t, dur, f(q) → pose, rumbo?, ini?, fin?, medio?} uno tras otro desde la pose actual. */
  function plan(b, t0) {
    const cur = { x: b.x, y: b.y, s: b.s, o: b.o }, segs = [];
    let t = t0;
    const P = {
      tramo(dur, f, extra = {}) { const de = { ...cur }; segs.push({ t, dur, f: q => f(q, de), ...extra }); t += dur; Object.assign(cur, f(1, de)); return P; },
      espera(seg) { return seg > 0 ? P.tramo(seg, (q, de) => de) : P; },
      camina(x, v = VIAJE.v) {
        const d = Math.abs(x - cur.x); if (d < 1) return P;
        return P.tramo(d / v, (q, de) => ({ x: mezcla(de.x, x, q), y: SUELO, s: 1, o: 1 }), { rumbo: Math.sign(x - cur.x) });
      },
      alSuelo() {   // si está sobre la mesa, se baja de un salto
        if (Math.abs(cur.y - SUELO) < 1) return P;
        return P.tramo(0.55, (q, de) => ({ x: de.x, y: mezcla(de.y, SUELO, q) - Math.sin(q * Math.PI) * 50, s: 1, o: 1 }));
      },
      aparece(x) { return P.tramo(0.35, (q) => ({ x, y: SUELO, s: 1, o: q }), { ini: () => { b.dentro = false; b.tomo = false; b.carga = null; } }); },
      desaparece(fin) { return P.tramo(0.3, (q, de) => ({ ...de, o: de.o * (1 - q) }), { fin }); },
      toma(ip) {   // un saltito frente a la pila y la pila (su parte) le queda encima
        return P.tramo(0.75, (q, de) => ({ ...de, y: SUELO - Math.sin(q * Math.PI) * VIAJE.hop }),
          { medio: 0.45, alMedio: () => { b.tomo = true; b.carga = { t: performance.now() / 1000, ip }; b.h?.reaccionar('si'); } });
      },
      entra() {    // salta en arco al monitor achicándose; la pila entra primero
        return P.tramo(0.9, (q, de) => {
          const e = suave(0, 1, q);
          return { x: mezcla(de.x, MON_PIE.x, e), y: mezcla(de.y, MON_PIE.y, e) - Math.sin(q * Math.PI) * 120,
            s: mezcla(de.s, VIAJE.escala, suave(0.3, 1, q)), o: de.o * (1 - suave(0.72, 1, q)) };
        }, { ini: () => { b.entrando = performance.now() / 1000; },
          fin: () => { b.dentro = true; b.tomo = true; b.carga = null; b.entrando = null; st.flash = performance.now() / 1000; } });
      },
      sale(x, y) { // salta desde la pantalla, creciendo, hasta (x, y)
        return P.tramo(0.95, (q, de) => {
          const e = suave(0, 1, q);
          return { x: mezcla(MON_PIE.x, x, e), y: mezcla(MON_PIE.y, y, e) - Math.sin(q * Math.PI) * 130,
            s: mezcla(VIAJE.escala, 1, suave(0, 0.7, q)), o: suave(0, 0.18, q) };
        }, { ini: () => { b.dentro = false; st.flash = performance.now() / 1000; } });
      },
      listo(est, fin) { segs.fin = fin; segs.est = est; return P; }
    };
    P.terminar = () => { b.plan = { segs, i: 0 }; };
    return P;
  }
  function cortar(b) {
    const p = b.plan; if (!p) return;
    const s = p.segs[p.i];
    if (s?.on && s.rumbo) { b.h?.rumbo(0); b.h?.estado('listo'); }
    b.plan = null; b.entrando = null;
  }
  /* Pone a b de una en el estado (al cargar en una lámina, sin animación o con movimiento reducido). */
  function fijar(b, est) {
    cortar(b); b.est = est; b.carga = null; b.hop = -1;
    const P = { fuera: [FILA.fuera, SUELO, 1, 0, false, false], fila: [b.c, SUELO, 1, 1, false, false],
      viaje: [MON_PIE.x, MON_PIE.y, VIAJE.escala, 0, true, true], dentro: [MON_PIE.x, MON_PIE.y, VIAJE.escala, 0, true, true],
      feliz: [b.fx, b.fy, 1, 1, false, true] }[est];
    [b.x, b.y, b.s, b.o, b.dentro, b.tomo] = P;
    b.h?.rumbo(0); b.h?.estado('listo');
    if (est === 'feliz') mirarJorge(b.h); else b.h?.mirar();
    ponBk(b);
  }
  function irA(b, meta, t, salto) {
    const de = b.est;
    if (de === meta) return;
    if (salto || quieto) { fijar(b, meta); return; }
    if (de === 'viaje' && meta === 'dentro' && b.plan) { b.est = 'dentro'; return; }   // que termine de entrar
    cortar(b);
    b.est = meta; b.hop = -1;
    if (b.carga && meta !== 'dentro' && meta !== 'feliz') { b.carga = null; b.tomo = false; }
    const P = plan(b, t);
    if (meta === 'fuera') {
      if (de === 'fila' || de === 'viaje') P.alSuelo().espera(b.rOut * FILA.sep / (FILA.v * 1.6)).camina(FILA.fuera, FILA.v * 1.6);
      else P.desaparece();
      P.listo('fuera', () => fijar(b, 'fuera'));
    } else if (meta === 'fila') {
      if (de === 'fuera') P.espera(b.rIn * FILA.sep / FILA.v).camina(b.c, FILA.v);
      else if (b.dentro) P.sale(VIAJE.salto, SUELO).tramo(0, q => ({ x: VIAJE.salto, y: SUELO, s: 1, o: 1 }), { ini: () => { b.tomo = false; } }).camina(b.c);
      else P.alSuelo().camina(b.c);
      P.listo('fila', () => { b.h?.mirar(); });
    } else if (meta === 'viaje') {
      const [ip] = CARGA[b.id] || [0];
      if (b.dentro || de === 'fuera' || de === 'feliz') P.desaparece().aparece(b.c);
      else P.alSuelo().camina(b.c);
      P.espera(0.6).camina(tomaX(ip)).toma(ip).espera(0.15).camina(VIAJE.salto).espera(0.2).entra().listo('dentro');
      b.est = 'viaje';
    } else if (meta === 'dentro') {
      if (de === 'feliz') P.espera(b.rFeliz * 0.18).alSuelo().camina(VIAJE.salto).entra();
      else P.desaparece(() => { b.dentro = true; b.tomo = true; });
      P.listo('dentro', () => { b.x = MON_PIE.x; b.y = MON_PIE.y; b.s = VIAJE.escala; b.o = 0; });
    } else if (meta === 'feliz') {
      if (!b.dentro) {
        if (de === 'viaje') P.entra();
        else P.desaparece(() => { b.dentro = true; b.tomo = true; });
      }
      P.espera(0.5 + b.rFeliz * 0.3).sale(b.fx, b.fy).listo('feliz', () => { b.hop = 0; mirarJorge(b.h); b.h?.reaccionar('si'); });
    }
    P.terminar();
  }
  /* Avanza los planes y lo demás de los Brickies; true si alguno se está moviendo. */
  function moverBks(t, dt) {
    let alguno = false;
    const pasoAct = st.g.paso >= 0;
    for (const b of bks) {
      const dimMeta = pasoAct && b.est === 'fila' ? 0.3 : 1;
      b.dim += (dimMeta - b.dim) * (quieto ? 1 : 1 - Math.exp(-dt * 6));
      if (b.hop >= 0) { b.hop += dt / 0.42; if (b.hop >= 2) b.hop = -1; alguno = true; }
      const p = b.plan;
      if (p) {
        alguno = true;
        while (p.i < p.segs.length) {
          const s = p.segs[p.i];
          if (t < s.t) break;
          if (!s.on) { s.on = true; s.ini?.(); if (s.rumbo) { b.h?.mirar(); b.h?.rumbo(s.rumbo); b.h?.estado('trabaja'); } }
          const q = s.dur > 0 ? Math.min(1, (t - s.t) / s.dur) : 1;
          if (s.medio != null && !s.yaMedio && q >= s.medio) { s.yaMedio = true; s.alMedio?.(); }
          Object.assign(b, s.f(q));
          if (q < 1) break;
          if (s.rumbo) { b.h?.rumbo(0); b.h?.estado('listo'); }
          s.fin?.(); p.i++;
        }
        if (b.plan === p && p.i >= p.segs.length) { b.plan = null; if (p.segs.est) b.est = p.segs.est; p.segs.fin?.(); }
      }
      ponBk(b);
      /* La pila que carga: vuela de la pila al Brickie, va sobre su cabeza y entra al monitor. */
      const pg = b.pila;
      if (b.carga) {
        const cab = deEscenario(b.x, b.y - 136 * b.s, 1.3);
        const q = suave(0, 0.35, t - b.carga.t);
        if (q < 1) {
          const ip = b.carga.ip, p = PILAS[ip];
          const desde = V3(p.x, MESA.y + HOJA.h * pilaN(ip) * 1.05, p.z);
          cab.lerp(desde, 1 - q); cab.y += Math.sin(q * Math.PI) * 0.3;
        }
        let esc = 0.9;
        if (b.entrando != null) {
          const e = suave(0, 0.55, t - b.entrando);
          cab.lerp(monW, e); esc *= 1 - e * 0.9;
        }
        pg.position.copy(cab); pg.scale.setScalar(esc * Math.max(0.3, b.s)); pg.visible = esc > 0.06;
        pg.rotation.set(0, 0.25, Math.sin(t * 9) * 0.03 * (b.plan ? 1 : 0));
      } else pg.visible = false;
    }
    return alguno;
  }
  /* Hojas que quedan en cada pila: las de máximo menos lo que ya se llevaron. */
  function pilaN(ip) {
    const p = PILAS[ip];
    let n = p.max;
    for (const b of bks) { const c = CARGA[b.id]; if (b.tomo && c && c[0] === ip) n -= c[1]; }
    return Math.max(p.min, n);
  }

  /* ---------- tamaño del lienzo ---------- */
  function medir() {
    const s = E.getBoundingClientRect().width / 1920 || 1;
    const pr = Math.min(window.devicePixelRatio || 1, 2);
    const f = Math.min(s * pr, 2);
    renderer.setSize(Math.round(LIENZO.w * f), Math.round(LIENZO.h * f), false);
    pedir();
  }
  addEventListener('resize', medir);

  /* ---------- estado ---------- */
  const st = {
    k: -1, g: guion(0, L), animo: 0, miraY: 0.4, miraX: 0.1, t0: performance.now() / 1000, cambio: 0,
    armOn: false, armTimer: 0, felizOn: false, timers: [], parpadeo: -1, proxParpadeo: 2, ultimoT: null,
    tramite: -1, proxTramite: 0, proxBk: 0, armX: ARMANDO.fuera, caminan: false, flash: -9, proxFiesta: 0
  };
  const cabezaPx = () => { const v = V3(); cabeza.getWorldPosition(v); return aPantalla(v); };

  function limpiar() { st.timers.forEach(clearTimeout); st.timers = []; }

  function aLamina(k) {
    if (k === st.k) return;
    const antes = st.k, g = guion(k, L), primera = antes < 0;
    st.k = k; st.g = g; st.cambio = performance.now() / 1000;
    if (primera || quieto) st.animo = g.animo;
    lienzo.classList.toggle('on', g.ve);
    pantalla.material.map = g.animo >= 0.5 ? pantallas.feliz : pantallas.triste;

    /* Armando: llega caminando desde la izquierda hasta el escritorio; cuando llegan los Brickies se corre
       a la derecha del escritorio; al retroceder, deshace el camino o se va por donde vino. */
    const armMeta = g.armando ? (k >= 6 ? ARMANDO.der : ARMANDO.x) : ARMANDO.fuera;
    if (g.armando !== st.armOn || armMeta !== st.armX) {
      const llega = g.armando && !st.armOn;
      st.armOn = g.armando;
      E.classList.toggle('j3-arm-on', g.armando);
      if (g.armando) arm.classList.add('on');
      if (primera || quieto) {
        clearTimeout(st.armTimer); st.armX = armMeta; ponArmando(armMeta); hArm?.rumbo(0);
        E.style.setProperty('--j3-cola', armMeta + 'px'); E.style.setProperty('--j3-cola-ms', '0ms');
        if (!g.armando) arm.classList.remove('on');
      } else if (!g.armando) {
        caminaArmando(ARMANDO.fuera, () => { arm.classList.remove('on'); hArm?.estado('espera'); });
      } else {
        if (llega) ponArmando(ARMANDO.fuera);
        const va = () => caminaArmando(armMeta, () => mirarJorge(hArm));
        if (k === 6 && antes === 5) {   // un saltito para llamar a los Brickies y se va a su lugar
          clearTimeout(st.armTimer); st.armX = armMeta;
          setTimeout(() => hArm?.reaccionar('salta'), 150);
          st.armTimer = setTimeout(va, 750);
        } else va();
      }
    }

    /* Los Brickies: cada uno va al estado que pide la lámina (ver «los Brickies» arriba). */
    const ahora = performance.now() / 1000;
    for (const b of bks) {
      const i = PASO[b.id];
      const meta = k < 6 ? 'fuera' : g.feliz ? 'feliz' : g.paso >= 0 && i != null ? (i < g.paso ? 'dentro' : i === g.paso ? 'viaje' : 'fila') : 'fila';
      irA(b, meta, ahora, primera && meta !== 'viaje');
    }

    /* Feliz: Jorge trabaja con ellos alrededor. */
    if (g.feliz !== st.felizOn) {
      limpiar();
      st.felizOn = g.feliz;
      E.classList.toggle('j3-feliz', g.feliz);
      if (g.feliz) { st.proxTramite = 4.5; st.tramite = -1; st.proxFiesta = 4.2; } else { hojaViaje.visible = false; timbre.visible = false; }
    }
    pedir();
  }
  function mirarJorge(h) { if (!h) return; const p = aVentana(cabezaPx()); h.mirar(p.x, p.y); }

  /* ---------- pose de cada cuadro ---------- */
  function posar(t, dt) {
    const g = st.g;
    st.animo += (g.animo - st.animo) * (quieto ? 1 : 1 - Math.exp(-dt * 1.5));
    const m = st.animo, triste = 1 - m, tl = t - st.cambio;
    const vivo = !quieto;

    /* Mirada: a la pantalla, a Armando, a la fila de Brickies, al del día o al público. */
    const hp = { x: ESCRITORIO_X, y: 560 };
    const hacia = x => Math.max(-0.85, Math.min(0.85, Math.atan2((x - hp.x) / PX, 6.5)));
    let yaw = 0, pitch = 0;
    if (g.mira === 'pantalla') {   // teclea mirando la pantalla; al rascarse y al suspirar nos mira
      const c = t % 10, fuera = vivo ? suave(2.5, 3.0, c) * (1 - suave(8.6, 9.1, c)) : 1;
      yaw = mezcla(0.32, 0.02, fuera); pitch = mezcla(0.12, -0.02, fuera);
    }
    else if (g.mira === 'armando') { yaw = hacia(st.armX); pitch = 0.1; }
    else if (g.mira === 'fila') { yaw = hacia(700); pitch = 0.08; }
    else if (g.mira === 'paso') { const b = bks.find(x => x.id === L[st.k]?.dataset.bk); yaw = b ? hacia(b.x) : 0.45; pitch = 0.06; if (g.accion === 'timbra') { yaw = 0.05; pitch = 0.3; } }
    else if (g.mira === 'feliz') {
      const c = (t % 9) / 9;   // pantalla, público, Uni, pantalla, Dell
      yaw = c < 0.3 ? 0.45 : c < 0.45 ? 0 : c < 0.62 ? -0.55 : c < 0.85 ? 0.45 : 0.75; pitch = c < 0.3 || (c > 0.62 && c < 0.85) ? 0.08 : -0.05;
    }
    // En la semana, cada tanto vuelve a su pantalla a anotar.
    if (g.accion === 'semana' && vivo && tl > 2.2 && (tl % 6) > 3.6) { yaw = 0.5; pitch = 0.12; }
    const kf = vivo ? 1 - Math.exp(-dt * 4.5) : 1;
    st.miraY += (yaw - st.miraY) * kf; st.miraX += (pitch - st.miraX) * kf;

    /* Acciones en bucle. */
    let rasca = 0, suspira = 0, timbra = 0, impacto = 0, teclea = 0, ritmo = 0;
    if (vivo) {
      if (g.accion === 'triste') {
        const c = t % 10;
        rasca = suave(2.6, 3.1, c) * (1 - suave(4.7, 5.2, c));
        suspira = campana(6.2, 8.4, c);
        teclea = Math.max(0, 1 - rasca - suave(5.6, 6.0, c) * (1 - suave(8.6, 9.0, c))); ritmo = 5;
      } else if (g.accion === 'semana') { teclea = (tl % 6) > 3.6 ? 1 : 0.15; ritmo = 9; }
      else if (g.accion === 'timbra') {
        const c = tl % 3.2;
        timbra = suave(0.2, 0.6, c) * (1 - suave(2.4, 2.9, c));
        impacto = campana(1.05, 1.4, c);
      } else if (g.accion === 'feliz') { teclea = 1; ritmo = 15; }
    }
    /* Trámite feliz: Uni le pasa una hoja, Jorge la timbra y va a la bandeja de listos. */
    let manoTramite = null;
    if (g.accion === 'feliz' && vivo) {
      if (st.tramite < 0 && tl > st.proxTramite) { st.tramite = t; bks.find(b => b.id === 'uni')?.h?.reaccionar('si'); }
      if (st.tramite >= 0) {
        const u = t - st.tramite;
        const ini = V3(FELIZ.uni.mesa[0] + 0.25, MESA.y + 1.6, FELIZ.uni.mesa[1]);
        const pos = V3(0.3, MESA.y + 0.12, 0.42), fin = V3(PILAS[3].x, MESA.y + 0.5, PILAS[3].z);
        hojaViaje.visible = true;
        if (u < 0.9) {
          const q = suave(0, 0.9, u);
          hojaViaje.position.lerpVectors(ini, pos, q); hojaViaje.position.y += Math.sin(q * Math.PI) * 0.9;
          hojaViaje.rotation.set(0, (1 - q) * 1.4, Math.sin(q * Math.PI) * 0.25);
          marca.material.opacity = 0;
        } else if (u < 2.3) {
          hojaViaje.position.copy(pos); hojaViaje.rotation.set(0, 0, 0);
          timbra = suave(0.9, 1.2, u) * (1 - suave(2.0, 2.3, u));
          impacto = campana(1.45, 1.75, u);
          if (u > 1.6) marca.material.opacity = 0.9;
        } else if (u < 3.0) {
          const q = suave(2.3, 3.0, u);
          hojaViaje.position.lerpVectors(pos, fin, q); hojaViaje.position.y += Math.sin(q * Math.PI) * 0.35;
          manoTramite = q;
        } else {
          hojaViaje.visible = false; st.tramite = -1; st.proxTramite = tl + 3 + Math.random() * 1.5;
          extraListos = (extraListos + 1) % 6;
          bks.find(b => b.id === 'dell')?.h?.reaccionar('si');
        }
      }
    }
    if (g.accion !== 'feliz') hojaViaje.visible = false;
    if (g.accion === 'timbra' && vivo) {
      hojaViaje.visible = true; hojaViaje.position.set(0.3, MESA.y + 0.12, 0.42); hojaViaje.rotation.set(0, 0, 0);
      marca.material.opacity = (tl % 3.2) > 1.2 && (tl % 3.2) < 3.0 ? 0.9 : 0;
    }
    if (quieto && g.accion === 'timbra') { hojaViaje.visible = true; hojaViaje.position.set(0.3, MESA.y + 0.12, 0.42); marca.material.opacity = 0.9; }

    /* Postura. */
    const respira = vivo ? Math.sin(t * 1.6) : 0;
    tronco.rotation.x = mezcla(0.24, -0.05, m) - suspira * 0.12 + respira * 0.012 + impacto * 0.05;
    tronco.rotation.z = vivo ? Math.sin(t * 0.6) * 0.02 * triste : 0;
    tronco.rotation.y = st.miraY * 0.25;
    tronco.position.y = J.cadera.y + suspira * 0.06 + (vivo ? Math.abs(Math.sin(t * 4.2)) * 0.03 * suave(0.85, 1, m) : 0);
    const caeHombro = triste * 0.12 - suspira * 0.1;
    cuelloP.rotation.set(mezcla(0.2, -0.05, m) + st.miraX - suspira * 0.2 + rasca * 0.1, st.miraY * 0.75, rasca * -0.18 + triste * 0.06 + (vivo ? Math.sin(t * 4) * 0.035 * suave(0.85, 1, m) : 0));
    cuelloP.position.y = 1.62 - triste * 0.08;

    /* Cara. */
    if (vivo && t > st.proxParpadeo) { st.parpadeo = t; st.proxParpadeo = t + 2.4 + Math.random() * 3; }
    const pb = (t - st.parpadeo) / 0.16, cierre = pb >= 0 && pb < 1 ? Math.sin(pb * Math.PI) : 0;
    const sorpresa = (g.mira === 'armando' ? 1 : 0) * campana(0, 3.5, tl) * (vivo ? 1 : 0);
    const parpado = Math.max(mezcla(0.95, 0.12, suave(0, 0.9, m)) - sorpresa * 0.6 + suspira * 0.4, 0) + cierre * 2;
    cara.parpados.forEach((p, i) => {
      p.rotation.x = -Math.PI / 2 + Math.min(parpado, 2) * Math.PI / 4;
      p.rotation.z = (i ? -1 : 1) * 0.35 * triste;   // caídos hacia afuera
    });
    cara.pupilas.forEach(p => { p.position.x = Math.sin(st.miraY) * 0.03; p.position.y = -st.miraX * 0.06 - triste * 0.02; });
    cara.cejas.forEach((c, i) => {
      const s = i ? 1 : -1;
      c.rotation.z = -s * 0.42 * triste;
      c.position.y = 0.43 + 0.06 * m + sorpresa * 0.1 + suspira * 0.05;
    });
    boca(mezcla(-0.13, 0.13, m), mezcla(0.2, 0.25, m));
    cara.boca.position.y = triste * -0.02;
    const abre = suave(0.7, 1, m) * (vivo ? 0.85 + Math.sin(t * 2.3) * 0.15 : 1);
    cara.bocaAbierta.scale.set(1.15, Math.max(0.001, abre), 1); cara.bocaAbierta.visible = abre > 0.02;
    cara.bigote.forEach(b => { b.rotation.z = b.userData.s * (-0.35 * triste + 0.18 * m); b.position.y = -0.27 + 0.03 * m; });
    cara.mejillas.forEach(c => { c.material.opacity = 0.55 * suave(0.6, 1, m); });
    cara.mecha.rotation.z = -0.5 + triste * 1.4 + (vivo ? Math.sin(t * 3) * 0.08 : 0); cara.mecha.position.x = 0.14 + triste * 0.1;

    /* Manos. */
    jorge.updateMatrixWorld(true);
    const tecla = (s, f) => {
      const alza = teclea * Math.max(0, Math.sin(t * ritmo + f)) * (ritmo > 10 ? 0.08 : 0.06);
      return V3(0.05 + s * 0.36 + Math.sin(t * ritmo * 0.23 + f) * 0.05 * teclea, MESA.y + 0.2 + alza, -0.12);
    };
    const reposo = s => V3(s * 0.55, MESA.y + 0.17, -0.25);
    for (const b of brazos) {
      const s = b.s;
      let meta = teclea > 0.01 || g.accion === 'feliz' || g.accion === 'triste' ? tecla(s, s > 0 ? 0 : Math.PI) : reposo(s);
      if (teclea <= 0.01 && g.accion !== 'triste') meta = reposo(s);
      b.polo.set(s * 1, -0.9, -0.4);
      if (s < 0 && rasca > 0) {   // mano izquierda a rascarse la cabeza, por el costado y atrás: no tapa la cara
        const p = V3(-0.62, 0.72, -0.25 + Math.sin(t * 18) * 0.07); cabeza.localToWorld(p); jorge.worldToLocal(p);
        meta.lerp(p, rasca); b.polo.lerp(V3(-1, 0.2, -0.6), rasca);
      }
      if (suspira > 0) meta.lerp(reposo(s), suspira);
      if (s > 0 && timbra > 0) {   // timbre: sube y cae sobre la hoja
        const arriba = V3(0.95, MESA.y + 1.0, 0.45), abajo = V3(0.42, MESA.y + 0.62, 0.42);
        const golpe = abajo.clone().lerp(arriba, 1 - impacto);
        meta.lerp(golpe, timbra); b.polo.lerp(V3(1, -0.4, -0.6), timbra);
      }
      if (s > 0 && manoTramite != null) meta.lerp(V3(1.2, MESA.y + 0.35, 0.3), campana(0, 1, manoTramite) * 0.6);
      b.meta.copy(meta);
      ponerBrazo(b);
    }
    timbre.visible = timbra > 0.05;
    if (timbre.visible) { timbre.position.copy(brazos[1].mano.position); timbre.position.y -= 0.52; jorge.localToWorld(timbre.position); timbre.rotation.set(0, 0.3, 0); }

    /* Escritorio: papeles, pantalla, planta, café. */
    ordenarPapeles(m);
    destello.material.opacity = 0.85 * Math.exp(-Math.max(0, performance.now() / 1000 - st.flash) * 4);
    /* La fiesta: cada tanto uno (o Armando) da saltitos de alegría. */
    if (g.feliz && vivo && tl > st.proxFiesta) {
      st.proxFiesta = tl + 2.2 + Math.random() * 1.8;
      const libres = bks.filter(b => b.est === 'feliz' && !b.plan && b.hop < 0);
      if (libres.length) { const b = libres[Math.floor(Math.random() * libres.length)]; b.hop = 0; if (Math.random() < 0.5) b.h?.reaccionar('si'); }
      if (Math.random() < 0.3) hArm?.reaccionar('salta');
    }
    bandeja.visible = m > 0.45;
    pantalla.material.map = m >= 0.5 ? pantallas.feliz : pantallas.triste;
    hojas.children.forEach(h => { h.rotation.z = h.userData.rz * mezcla(1.9, 1, m) + triste * 0.25 * (h.userData.rz >= 0 ? 1 : -1); h.rotation.x = triste * 0.5; });
    hojas.rotation.z = triste * -0.25;
    vapor.forEach((v, i) => {
      const c = vivo ? ((t * 0.5 + i / 3) % 1) : 0.5;
      v.position.set(Math.sin(c * 6 + i) * 0.06, 0.5 + c * 0.7, 0);
      v.material.opacity = 0.75 * Math.sin(c * Math.PI) * suave(0.5, 0.9, m);
      v.scale.setScalar(0.7 + c);
    });

    /* Nube (sale de a poco cuando mejora el ánimo) y destellos (feliz). */
    const cab = V3(); cabeza.getWorldPosition(cab);
    const nubeS = 1 - suave(0.08, 0.42, m);
    nube.visible = nubeS > 0.01;
    nube.position.set(cab.x - 0.15, cab.y + 1.38 + (vivo ? Math.sin(t * 1.3) * 0.05 : 0), cab.z + 0.2);
    nube.scale.setScalar(nubeS);
    gotas.forEach(gt => {
      const c = vivo ? (t * 1.2 + gt.f) % 1 : 0.4;
      gt.m.position.set(gt.x, -0.3 - c * 0.75, 0.05);
      gt.m.visible = c < 0.85;
    });
    destellos.forEach(d => {
      const c = vivo ? Math.max(0, Math.sin(t * 2.2 + d.f)) : 0.8;
      const s = Math.pow(c, 2) * suave(0.85, 1, m);
      d.m.visible = s > 0.02;
      d.m.position.set(cab.x + d.x, cab.y + d.y, cab.z + 0.3);
      d.m.scale.setScalar(s * 1.2); d.m.rotation.z = t * 0.8 + d.f;
    });
    const sp = suspira > 0 ? (t % 10 - 6.6) / 2 : -1;
    suspiro.visible = sp > 0.3 && sp < 1;
    if (suspiro.visible) {
      const q = (sp - 0.3) / 0.7, b = V3(0, -0.5, 0.95); cabeza.localToWorld(b);
      suspiro.position.set(b.x - 0.5 * q, b.y + 0.2 + q * 0.6, b.z + 0.3);
      suspiro.scale.setScalar(0.6 + q * 0.8); suspiro.userData.m.opacity = 0.85 * Math.sin(q * Math.PI);
    }
  }

  /* ---------- bucle ---------- */
  let raf = 0, mostrar = 0;
  function cuadro(ms) {
    raf = 0;
    if (document.hidden) return;
    const t = ms / 1000, dt = st.ultimoT == null ? 0 : Math.min(0.1, t - st.ultimoT);
    st.ultimoT = t;
    const k = L.findIndex(l => l.classList.contains('on'));
    if (k >= 0) aLamina(k);
    st.caminan = moverBks(performance.now() / 1000, dt);
    posar(t, dt);
    renderer.render(escena, camara);
    if (st.g.ve) mostrar = t;
    if (!quieto && (st.g.ve || st.caminan || t - mostrar < 1)) raf = requestAnimationFrame(cuadro);
  }
  function pedir() { if (!raf && !document.hidden) raf = requestAnimationFrame(cuadro); }
  document.addEventListener('visibilitychange', () => { if (document.hidden) { cancelAnimationFrame(raf); raf = 0; st.ultimoT = null; } else pedir(); });
  new MutationObserver(pedir).observe(E, { attributes: true, subtree: true, attributeFilter: ['class'] });
  medir();
  window.__jorge = () => ({ k: st.k, animo: +st.animo.toFixed(2), accion: st.g.accion, armando: st.armOn, armX: Math.round(armandoAhora()),
    feliz: st.felizOn, raf: !!raf, bks: bks.map(b => [b.id, Math.round(b.x), b.est, +b.o.toFixed(2)]) });
  return true;
}

const CSS = `
.j3 #casa{display:none}
#j3{position:absolute;left:${LIENZO.x}px;top:${LIENZO.y}px;width:${LIENZO.w}px;height:${LIENZO.h}px;pointer-events:none;opacity:0;transition:opacity .7s}
#j3.on{opacity:1}
.j3-arm{position:absolute;left:0;top:0;width:${ARMANDO.tam}px;height:${ARMANDO.tam}px;pointer-events:none;opacity:0;transition-property:transform,opacity;transition-timing-function:linear,ease;transition-duration:0s,.3s}
.j3-arm.on{opacity:1}.j3-arm canvas{display:block;width:100%;height:100%}
.j3 #dice::after{left:calc(var(--j3-cola, ${ARMANDO.x}px) - 1148px);transition:left var(--j3-cola-ms, 0ms) linear,opacity .3s}
.j3 .bk b,.j3 .bk span{transition-delay:.15s}
.j3 .bk.j3-camina b,.j3 .bk.j3-camina span{opacity:0!important;transition:none!important}
.j3:not(.j3-arm-on) #dice::after{opacity:0}
#escena.j3 .bk{transform:translate(var(--j3x,0px),var(--j3y,0px)) scale(var(--j3s,1))!important;transform-origin:50% 93%;opacity:var(--j3o,1)!important;transition:none!important}
.j3-feliz .bk b,.j3-feliz .bk span{opacity:0!important;transition:opacity .2s!important}
.j3-quieto .j3-arm{transition:none!important}
`;
