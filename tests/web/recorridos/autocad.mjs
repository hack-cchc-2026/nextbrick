/* «Abrir en AutoCAD» en la escena de Cady, contra el puente real (el servidor y la carpeta de intercambio de
   cad/autocad, en 127.0.0.1:8765, con una carpeta temporal propia) y un AutoCAD falso. Lo único simulado es el Mac: un
   arnés de Python arranca el puente con lo que toca AutoCAD inyectado (si la app corre —`ps`—, abrirla con un DXF —`open
   -a`— y escribir en su línea de comandos —teclas—), como hacen las pruebas de cad/autocad/tests. El AutoCAD falso hace lo
   que nextbrick.lsp hace en esa carpeta (cargarse y atender el pedido, NBRUN, NBESCUCHA, NBMUEVE y un dibujo que falla).
   Nunca se abre AutoCAD ni se escribe en él.

   Recorre: sin puente no hay botón ni errores; con el puente anterior (sin /autocad/abrir) se usa /autocad/dibujar como
   antes; con el de ahora, «Abrir en AutoCAD» va por /autocad/abrir y cuenta el estado real de AutoCAD (cerrado y no se
   puede abrir, cerrado y se abre con la lámina, abierto con NextBrick, escuchando); en modo un clic, cada paso hasta
   dejar AutoCAD atento, qué cambió al mover la casa en AutoCAD, una falla, un reinicio del puente y el puente que se cae.
   El puerto 8765 tiene que estar libre al empezar. El puente necesita el Python del proyecto (con ezdxf y cad/src):
   NEXTBRICK_PYTHON, o cad/.venv/bin/python, o .venv/bin/python en la raíz del repo, o python3. */
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { ayudantesCady } from '../lib/cady.mjs';

function pythonDelPuente() {
  if (process.env.NEXTBRICK_PYTHON) return process.env.NEXTBRICK_PYTHON;
  for (const r of ['../../../cad/.venv/bin/python', '../../../.venv/bin/python']) {
    const venv = new URL(r, import.meta.url).pathname;
    if (fs.existsSync(venv)) return venv;
  }
  return 'python3';
}

/* El puente de cad/autocad (Puente + servidor_local) con el Mac inyectado. argv: carpeta de intercambio, carpeta de
   control y modo (manual | un_clic | teclas, el «dibuja y suelta»). En la carpeta de control: «abierto» (AutoCAD corre desde esa hora), «no-abre»
   (`open -a` no encuentra AutoCAD), «dialogo» (AutoCAD tiene un aviso abierto); el puente anota «abiertos.txt» (los DXF
   que abrió) y «teclas.txt» (lo que escribió en AutoCAD), y «version.txt» (la versión de nextbrick.lsp en el disco). */
const ARNES = `
import sys, time
from pathlib import Path
import puente as P, servidor_local as SL, teclas as T, un_clic as U
from nextbrick_cad.datos import cargar_datos

carpeta, ctl, modo = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
ctl.mkdir(parents=True, exist_ok=True)
(ctl / "version.txt").write_text(P.version_en_disco() or "")

def desde():
    try:
        return float((ctl / "abierto").read_text())
    except (OSError, ValueError):
        return None

def dibujo():
    try:
        return (ctl / "abiertos.txt").read_text().split()[-1]
    except (OSError, IndexError):
        return "Dibujo1.dwg"

def abridor(ruta):
    if (ctl / "no-abre").exists():
        return ("No encontré AutoCAD en /Applications/Autodesk: ábralo y abra el archivo a mano, o indique dónde está "
                "con NEXTBRICK_AUTOCAD_APP (o puente.py --autocad-app).")
    with open(ctl / "abiertos.txt", "a") as f:
        f.write(ruta.name + "\\n")
    if desde() is None:
        (ctl / "abierto").write_text(str(time.time()))
    return None

def falla():
    if desde() is None:
        return "NO_CORRE"
    return "DIALOGO" if (ctl / "dialogo").exists() else None

def escritor(texto):
    c = falla()
    if c:
        return T.Resultado(False, c)
    with open(ctl / "teclas.txt", "a") as f:
        f.write(texto + "\\n")
    return T.Resultado(True, "OK", "AXStandardWindow:" + dibujo())

def sondeo():
    c = falla()
    if c == "NO_CORRE":
        return T.Sondeo(corre=False, codigo=c)
    if c:
        return T.Sondeo(True, True, False, "AXDialog", "Aviso", c)
    return T.Sondeo(True, True, True, "AXStandardWindow", dibujo(), "OK")

def registro(s):
    with open(ctl / "registro.txt", "a") as f:
        f.write(s + "\\n")

p = P.Puente(carpeta, cargar_datos(), registro=registro, colores=False)
p.preparar()
un, suelta = modo == "un_clic", modo == "teclas"
kw = {}
if un or suelta:
    kw = dict(escritor=escritor, sondeo=sondeo, tiempos=U.Tiempos(abrir_s=20, sin_titulo_s=2, anuncio_s=0.5, carga_s=8,
              toma_s=4, dibujo_s=10, escucha_s=6, entre_fallas_s=1, intervalo=0.1))
s = SL.iniciar(p, 8765, un_clic=un, teclas=suelta, abridor=abridor, autocad_desde=desde, **kw)
p.bucle(0.1)
`;

export default async function autocad(t) {
  const { check, hasta, espera, $, E, h1, muelleBtn, MOCK, VIT, pedidos, nativeFetch, antes, valorDe } = t;
  if (!(await nativeFetch('http://127.0.0.1:8765/autocad/estado').then(() => false, () => true)))
    throw new Error('Hay algo escuchando en 127.0.0.1:8765 (¿el puente de AutoCAD?): apágalo antes de correr este recorrido.');
  // el tope de dos minutos se prueba adelantando el reloj de la página
  const ahoraReal = Date.now; let salto = 0; Date.now = () => ahoraReal() + salto;
  const K = ayudantesCady(t);
  const { abierta, regimenAct, cambiarLote, aCady } = K;
  // el puente anterior: /autocad/estado sin estado_autocad (ni lo demás nuevo) y sin /autocad/abrir
  let anterior = false;
  const acadAbrir = [];   // lo que el puente contestó a cada POST /autocad/abrir
  t.regla(async (url, o) => {
    if (url.host !== '127.0.0.1:8765') return;
    if (anterior && url.pathname === '/autocad/abrir') return t.responder(404, { ok: false, error: 'No existe: use /autocad/estado, /autocad/dibujar, /autocad/verificar o /autocad/pendiente/{id}.' });
    if (anterior && url.pathname === '/autocad/estado') {
      const j = await (await nativeFetch(url, o)).json();
      for (const k of ['estado_autocad', 'que_hacer', 'dibujo_nextbrick', 'version_lisp', 'version_archivo', 'desactualizado', 'un_clic', 'pendiente', 'actividad_autocad_hace_s', 'version_puente', 'version_lsp']) delete j[k];
      if (j.modo !== 'manual') j.modo = 'teclas';
      return t.responder(200, j);
    }
    if (url.pathname === '/autocad/abrir') {
      const r = await nativeFetch(url, o);
      acadAbrir.push(await r.clone().json().catch(() => null));
      return r;
    }
  });
  t.esperables(/AutoCAD no responde|En modo ejemplo solo está El Quisco/);
  await t.arrancar();
  await t.llegar(t.esperado.hallazgos);
  await K.adjudicar('Aqua Montaje');
  t.boton('Ahora, ¿qué le pide el lote? →').click();
  await hasta(() => E().querySelector('.plano'), 8000, 'Cady');
  // ---- el puente real con una carpeta propia, el Mac inyectado y un AutoCAD falso ----
  const PY = pythonDelPuente();
  const BASE_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'nextbrick-acad-'));
  const ACAD_DIR = path.join(BASE_DIR, 'ipc'), CTL = path.join(BASE_DIR, 'ctl'), ARNES_PY = path.join(BASE_DIR, 'arnes.py');
  fs.writeFileSync(ARNES_PY, ARNES);
  const PUENTE = 'http://127.0.0.1:8765/autocad';
  let puenteProc = null;
  const puenteDirecto = async (ruta, metodo = 'GET', cuerpo) => {
    const r = await nativeFetch(PUENTE + ruta, { method: metodo, headers: cuerpo ? { 'Content-Type': 'application/json' } : undefined,
      body: cuerpo ? JSON.stringify(cuerpo) : undefined });
    return r.json();
  };
  const puenteVivo = () => puenteDirecto('/estado').then(j => j.ok === true, () => false);
  /* limpio: carpeta de intercambio y AutoCAD de cero (cerrado); sin limpiar, el puente se reinicia sobre lo que había. */
  async function encenderPuente(modo = 'manual', { limpio = true } = {}) {
    if (limpio) {
      for (const d of [ACAD_DIR, CTL]) { fs.rmSync(d, { recursive: true, force: true }); fs.mkdirSync(d, { recursive: true }); }
      vistas = 0;
    }
    puenteProc = spawn(PY, [ARNES_PY, ACAD_DIR, CTL, modo],
      { cwd: t.REPO + 'cad', env: { ...process.env, PYTHONPATH: `${t.REPO}cad/src:${t.REPO}cad/autocad` }, stdio: 'ignore' });
    let salio = false; puenteProc.once('exit', () => { salio = true; });
    const t0 = Date.now();
    while (!(await puenteVivo())) { if (salio || Date.now() - t0 > 15000) throw new Error(`el puente no partió con ${PY}: ¿tiene ezdxf y lo de cad/? (indícalo con NEXTBRICK_PYTHON)`); await espera(100); }
  }
  async function apagarPuente() {
    if (!puenteProc) return;
    const p = puenteProc; puenteProc = null;
    if (p.exitCode !== null || p.signalCode !== null) return;
    const fin = new Promise(ok => p.once('exit', ok));
    p.kill('SIGTERM');
    await fin;
  }
  process.on('exit', () => puenteProc?.kill('SIGKILL'));

  // ---- AutoCAD falso: lo que hace nextbrick.lsp con la carpeta (cargarse, NBRUN, NBESCUCHA, NBMUEVE) ----
  let nAcad = 0, hechoError = null, escuchaT = null, ocupado = false, sordo = false, vistas = 0;
  const ruta = n => `${ACAD_DIR}/${n}`, ctl = n => `${CTL}/${n}`;
  const leer = f => { try { return fs.readFileSync(f, 'utf8'); } catch { return ''; } };
  async function pedirAlPuente(req) {
    const id = `falso${++nAcad}`;
    fs.writeFileSync(ruta(`req-${id}.tmp`), JSON.stringify({ ...req, version_lisp: leer(ctl('version.txt')).trim(), dibujo: dibujoAbierto() }));
    fs.renameSync(ruta(`req-${id}.tmp`), ruta(`req-${id}.json`));
    await hasta(() => fs.existsSync(ruta(`res-${id}.lsp`)), 8000, 'respuesta del puente');
    fs.writeFileSync(ruta(`hecho-${id}.txt`), hechoError ? `error ${hechoError}` : 'ok 160 0 0 0');
  }
  async function nbrun() {
    if (ocupado || !fs.existsSync(ruta('pendiente.lsp'))) return false;
    ocupado = true;
    try {
      const xs = [...fs.readFileSync(ruta('pendiente.lsp'), 'utf8').matchAll(/"([^"]*)"/g)].map(m => m[1]);
      fs.unlinkSync(ruta('pendiente.lsp'));
      await pedirAlPuente({ accion: xs[0], vit: xs[2], lote: xs[3], regimen: xs[4], pendiente: xs[1] });
      return true;
    } finally { ocupado = false; }
  }
  /* NBMUEVE: la casa dibujada (la que dejó el puente en ultimo.json), un paso en los términos del lote. */
  async function nbmueve(mover) {
    const u = JSON.parse(leer(ruta('ultimo.json')));
    await pedirAlPuente({ accion: 'mover', vit: u.vit, lote: u.lote, regimen: u.regimen, huella: u.huella, lote_poligono: u.lote_poligono, mover });
  }
  const latido = () => fs.writeFileSync(ruta('escucha.txt'), 'escuchando');
  function escuchar(si) {
    clearInterval(escuchaT); escuchaT = null;
    if (!si) { fs.rmSync(ruta('escucha.txt'), { force: true }); return; }
    latido();
    let n = 0;
    escuchaT = setInterval(() => { if (++n % 4 === 0) latido(); nbrun(); }, 250);
  }
  const dibujoAbierto = () => leer(ctl('abiertos.txt')).split('\n').filter(Boolean).at(-1) || 'Dibujo1.dwg';
  const abrirAutocad = () => fs.writeFileSync(ctl('abierto'), String(Date.now() / 1000 - 5));
  const cerrarAutocad = () => { escuchar(false); for (const f of ['abierto', 'teclas.txt']) fs.rmSync(ctl(f), { force: true }); fs.rmSync(ruta('lisp.txt'), { force: true }); };
  /* nextbrick.lsp se carga (APPLOAD, o la carga que escribió el puente): se anuncia en lisp.txt y, si el puente lo
     cargó (un-clic.txt), devuelve el saludo y atiende el pedido pendiente ahí mismo. */
  async function cargarLisp() {
    const v = leer(ctl('version.txt')).trim(), d = dibujoAbierto();
    const uc = leer(ruta('un-clic.txt')).split('\n');
    const sid = uc[2] === 'cargando' ? uc[1] : '';
    if (sid) fs.unlinkSync(ruta('un-clic.txt'));
    fs.writeFileSync(ruta('lisp.txt'), `nextbrick.lsp ${v} cargado en ${d}\nversion=${v}\ndibujo=${d}\nhora=1\nsaludo=${sid}\n`);
    if (sid) await nbrun();
  }
  /* Lo que el puente escribe en AutoCAD (modo un clic): la carga de nextbrick.lsp y NBESCUCHA. sordo: AutoCAD no reacciona. */
  const teclasT = setInterval(async () => {
    const ls = leer(ctl('teclas.txt')).split('\n').filter(Boolean);
    while (vistas < ls.length) {
      const x = ls[vistas++];
      if (sordo) continue;
      if (x.startsWith('(load ')) await cargarLisp();
      else if (x === 'NBESCUCHA') escuchar(true);
    }
  }, 100);
  const teclas = () => leer(ctl('teclas.txt')).split('\n').filter(Boolean);

  const nPuente = (metodo, que) => pedidos.filter(p => p.startsWith(`${metodo} /autocad/${que}`)).length;
  const acadB = () => $('acadB');
  const acadE = () => $('acadE')?.textContent;
  // la instrucción que mostró el puente al último POST /autocad/dibujar, como la escribe Cady (con punto final)
  const instruccion = () => { const i = String(K.acadDibujar.at(-1)?.instruccion || '').trim(); return i && !/[.…!?]$/.test(i) ? i + '.' : i; };
  const enPantalla = () => ({ vit: VIT, lote: valorDe('cLote'), regimen: regimenAct() });
  const DIBUJADO = 'Ya está dibujado en AutoCAD.';
  const ATENTO = 'Ya está dibujado en AutoCAD, y AutoCAD quedó atento: lo próximo que mandes se dibuja solo.';
  const otroRegimen = async () => {
    const r = regimenAct() === 'general' ? 'art_6_2_9' : 'general';
    E().querySelector(`[data-r=${r}]`).click();
    await hasta(() => regimenAct() === r, 2000, 'otro régimen');
    return r;
  };
  /* Entrar de nuevo a Cady (otra escena y vuelta) con el puente ya encendido: una pregunta y el botón sin estado. */
  const reentrar = async () => { await aCady(); await hasta(() => acadB() && acadE() === '', 4000, 'botón «Abrir en AutoCAD»'); };

  async function sinPuente() {
    const e0 = nPuente('GET', 'estado');
    // sin puente: ni botón ni aviso; una sola pregunta por entrada, sin bucle
    check(!acadB() && $('acad')?.innerHTML === '', 'sin puente: Cady no ofrece «Abrir en AutoCAD» ni avisa nada');
    await aCady();
    await espera(300);
    check(nPuente('GET', 'estado') - e0 === 1 && !acadB(), `sin puente: al entrar, una pregunta (${nPuente('GET', 'estado') - e0}) y nada a la vista`);
    await espera(2000);
    check(nPuente('GET', 'estado') - e0 === 1, 'sin puente: no vuelve a preguntar mientras está en la escena');
    // el puente no contesta: se rinde a los ~800 ms, sin botón ni error
    K.acadColgado = true;
    await aCady();
    await hasta(() => !E().querySelector('[aria-busy=true]'), 4000, 'Cady pintada');
    await espera(1100);
    check(!acadB() && nPuente('GET', 'estado') - e0 === 2, 'puente que no contesta: a los ~800 ms se da por ausente, sin botón');
    K.acadColgado = false;
  }

  /* La app publicada (https) hablando con el puente de este computador: Chrome pregunta antes («acceso a la red local») y
     deja el pedido esperando la respuesta. Cady no pregunta sola: ofrece «Conectar con AutoCAD» y espera a la persona.
     Aquí se simula el navegador: la página en otro equipo (hostname), lo que dice navigator.permissions y el pedido que
     queda esperando. */
  async function permisoDelNavegador() {
    const acadC = () => $('acadC');
    const lugar = globalThis.location, nav = globalThis.navigator;
    let permiso = 'prompt', espera0 = null;   // espera0: el pedido al puente que el navegador tiene detenido
    const nombres = [];
    globalThis.location = new Proxy(lugar, { get: (o, k) => k === 'hostname' ? 'nextbrick.example' : o[k] });
    Object.defineProperty(globalThis, 'navigator', { configurable: true, value: { ...nav,
      permissions: { query: async ({ name }) => { nombres.push(name); if (name !== 'local-network-access') throw new TypeError('nombre desconocido'); return { state: permiso }; } } } });
    let detener = true;
    t.regla((url, o) => {
      if (!detener || url.host !== '127.0.0.1:8765' || url.pathname !== '/autocad/estado') return;
      return new Promise((ok, mal) => { espera0 = { ok, mal, url, o }; o.signal?.addEventListener('abort', () => mal(o.signal.reason)); });
    });
    try {
      // el navegador va a preguntar: ni una pregunta sola al puente; se ofrece conectar
      const e0 = nPuente('GET', 'estado');
      await aCady();
      await hasta(() => acadC(), 3000, '«Conectar con AutoCAD»');
      check(nPuente('GET', 'estado') === e0 && !acadB(), 'permiso por pedir: Cady no le pregunta sola al puente (no salta el aviso del navegador)');
      check(acadC().textContent === 'Conectar con AutoCAD' && acadE() === '¿Tienes AutoCAD en este computador?', `permiso por pedir: ofrece conectar («${acadE()}»)`);
      check(nombres.includes('loopback-network') && nombres.includes('local-network-access'), 'pregunta por el permiso con los nombres que el navegador conozca');

      // clic: una pregunta que espera a la persona (no se rinde a los ~800 ms) y dice qué hacer
      acadC().click();
      await hasta(() => espera0, 2000, 'el pedido al puente');
      await espera(1300);
      check(nPuente('GET', 'estado') - e0 === 1 && acadC()?.getAttribute('aria-disabled') === 'true' && /Tu navegador te va a preguntar/.test(acadE()),
        `conectando: sigue esperando la respuesta y lo dice («${acadE()}»)`);
      acadC().click();
      await espera(100);
      check(nPuente('GET', 'estado') - e0 === 1, 'conectando: otro clic no manda otra pregunta');

      // la persona dice que no
      permiso = 'denied'; espera0.mal(new TypeError('Failed to fetch')); espera0 = null;
      await hasta(() => /bloqueada/.test(acadE() || ''), 2000, 'permiso negado');
      check(!acadB() && acadC()?.getAttribute('aria-disabled') === 'false' && /candado/.test(acadE()), `permiso negado: dice cómo desbloquearlo («${acadE()}»)`);

      // dice que sí, pero el puente no está encendido
      acadC().click();
      await hasta(() => espera0, 2000, 'el pedido al puente');
      permiso = 'granted'; espera0.mal(new TypeError('Failed to fetch')); espera0 = null;
      await hasta(() => /No encontré el programa/.test(acadE() || ''), 2000, 'sin puente');
      check(!acadB() && !!acadC(), `permiso dado y puente apagado: lo dice y deja reintentar («${acadE()}»)`);

      // con el puente encendido y el permiso por pedir: conectar → sí → «Abrir en AutoCAD»
      await encenderPuente('manual');
      permiso = 'prompt';
      await aCady();
      await hasta(() => acadC(), 3000, '«Conectar con AutoCAD»');
      acadC().click();
      await hasta(() => espera0, 2000, 'el pedido al puente');
      permiso = 'granted';
      { const { ok, url, o } = espera0; espera0 = null; ok(t.nativeFetch(url, o)); }
      await hasta(() => acadB(), 3000, '«Abrir en AutoCAD»');
      check(!acadC() && acadB().textContent === 'Abrir en AutoCAD' && acadE() === '', 'permiso dado y puente encendido: aparece «Abrir en AutoCAD»');
      // con el permiso ya dado, al volver a entrar se pregunta sola, como siempre
      detener = false;
      const e1 = nPuente('GET', 'estado');
      await aCady();
      await hasta(() => acadB(), 3000, '«Abrir en AutoCAD»');
      check(nPuente('GET', 'estado') - e1 === 1 && !acadC(), 'permiso ya dado: al entrar pregunta sola y muestra el botón');

      // «Reiniciar demo»: el puente descarta lo que esperaba y lo dice; el pedido en pantalla se suelta
      const acadR = () => $('acadR');
      check(acadR()?.textContent === 'Reiniciar demo', 'con puente: «Reiniciar demo» junto a «Abrir en AutoCAD»');
      abrirAutocad(); await cargarLisp();
      acadB().click();
      await hasta(() => /NBRUN/.test(acadE() || ''), 4000, 'pedido esperando NBRUN');
      const r0 = nPuente('POST', 'reiniciar');
      acadR().click();
      await hasta(() => /desde cero\.$/.test(acadE() || ''), 3000, 'demo reiniciada');
      check(nPuente('POST', 'reiniciar') - r0 === 1 && acadE().startsWith('Descarté 1 pedido que esperaba.'), `reiniciar: descarta el pedido que esperaba y lo dice («${acadE()}»)`);
      const est = await (await t.nativeFetch('http://127.0.0.1:8765/autocad/estado')).json();
      check(est.pendiente === null && est.ultimo === null, 'reiniciar: el puente queda sin pedido y sin último resultado');
      await espera(1500);
      check(/desde cero\.$/.test(acadE()), 'reiniciar: el pedido descartado no vuelve a la pantalla como error');
      cerrarAutocad();
    } finally {
      detener = false;
      globalThis.location = lugar;
      Object.defineProperty(globalThis, 'navigator', { configurable: true, value: nav });
      await apagarPuente();
    }
    // de vuelta en este computador y sin puente: nada a la vista, como al empezar
    await aCady();
    await hasta(() => $('acad')?.innerHTML === '', 3000, 'sin puente, nada');
    check(!acadB() && !acadC(), 'de vuelta sin puente: ni botón ni «Conectar»');
  }

  /* El puente anterior: /autocad/dibujar, la instrucción del puente, NBRUN y NBESCUCHA, como siempre. */
  async function puenteAnterior() {
    anterior = true;
    await encenderPuente('manual');
    await espera(1500);
    check(!acadB(), 'con la persona ya en Cady, encender el puente no muestra nada (no hay sondeo)');
    const e1 = nPuente('GET', 'estado');
    await aCady();
    await hasta(() => acadB(), 3000, 'botón «Abrir en AutoCAD»');
    check(nPuente('GET', 'estado') - e1 === 1, 'al volver a entrar, una sola pregunta al puente');
    check(acadB().textContent === 'Abrir en AutoCAD' && acadE() === '', 'con puente: «Abrir en AutoCAD», todavía sin estado');
    const fu = E().querySelector('.dice > .fu'), slot = $('acad');
    check(antes(fu, slot) && E().querySelector('.dice').lastElementChild === slot, 'el botón va al final, después de «Descargar DXF» y el origen del lote');
    const css = fs.readFileSync(t.WEB + 'css/app.css', 'utf8').split('\n').filter(l => /\.acad/.test(l));
    check(css.length > 0 && css.every(l => !/sticky|fixed/.test(l)), 'el botón no va pegado (sin sticky ni fixed)');
    check($('acadE').getAttribute('role') === 'status', 'el estado se anuncia (role=status)');

    // AutoCAD cerrado: diga lo que diga el puente (el anterior aconsejaba «use Abrir en AutoCAD», el botón que se apretó), Cady dice qué hacer
    const a0 = nPuente('POST', 'abrir');
    acadB().click();
    await hasta(() => K.acadDibujar.length && acadE() !== 'Enviándolo a AutoCAD…', 3000, 'AutoCAD cerrado');
    const consejo = K.acadDibujar.at(-1)?.instruccion || '';
    check(/Abrir en AutoCAD/.test(consejo) ? acadE() === 'AutoCAD no está abierto. Ábrelo y vuelve a intentarlo.' : (!/Abrir en AutoCAD/.test(acadE()) && /AutoCAD/.test(acadE())),
      `anterior, AutoCAD cerrado: no repite el consejo circular del puente («${acadE()}»)`);
    check(nPuente('POST', 'abrir') === a0, 'puente anterior: no pide /autocad/abrir');

    // AutoCAD abierto con NextBrick: enviando → la instrucción del puente (NBRUN) → NBRUN → dibujado
    abrirAutocad(); await cargarLisp();
    await otroRegimen(); await otroRegimen();
    const d0 = nPuente('POST', 'dibujar'), c0 = K.acadCuerpos.length;
    acadB().focus(); acadB().click();
    check(acadE() === 'Enviándolo a AutoCAD…' && acadB().getAttribute('aria-disabled') === 'true' && t.w.document.activeElement === acadB(), 'manual: «Enviándolo a AutoCAD…», el botón espera la respuesta (aria-disabled) y conserva el foco');
    acadB().click();
    check(nPuente('POST', 'dibujar') - d0 === 1, 'un segundo clic mientras se envía no manda otro pedido');
    await hasta(() => acadE() === instruccion(), 3000, 'instrucción NBRUN');
    check(acadB().getAttribute('aria-disabled') === 'false' && t.w.document.activeElement === acadB(), `manual: muestra la instrucción del puente («${instruccion().slice(0, 60)}»); el foco sigue en el botón`);
    check(/NBRUN/.test(instruccion()), 'manual: la instrucción dice cómo hacer que AutoCAD lo tome (NBRUN)');
    check(JSON.stringify(K.acadCuerpos[c0]) === JSON.stringify(enPantalla()), `manda la VIT, el lote y el régimen de la pantalla (${JSON.stringify(K.acadCuerpos[c0])})`);
    check((await puenteDirecto('/estado')).pendiente != null, 'el puente dejó el pedido pendiente para NBRUN');
    await espera(2200);
    const pend1 = nPuente('GET', 'pendiente');
    check(pend1 >= 1 && pend1 <= 3, `mientras espera, sigue el pedido cada ~1 s (${pend1} en 2,2 s)`);
    check(await nbrun(), 'AutoCAD falso: NBRUN toma el pedido');
    await hasta(() => acadE() === DIBUJADO, 4000, 'dibujado');
    check(t.w.document.activeElement === acadB(), 'dibujado: el foco sigue en el botón');
    let u = (await puenteDirecto('/estado')).ultimo;
    check(u && u.lote === enPantalla().lote && u.regimen === enPantalla().regimen && u.vit === VIT, `AutoCAD muestra lo de la pantalla (${u?.lote}, ${u?.regimen})`);
    const pend2 = nPuente('GET', 'pendiente'), est2 = nPuente('GET', 'estado');
    await espera(2200);
    check(nPuente('GET', 'pendiente') === pend2 && nPuente('GET', 'estado') === est2, 'dibujado con el puente anterior: deja de preguntar');
    // la vista (planta / 3D) no toca el pedido
    E().querySelector('[data-v=isometrica]').click();
    await hasta(() => abierta() === 'isometrica', 2000, '3D');
    check(acadE() === DIBUJADO, 'cambiar a la vista 3D deja el estado');
    E().querySelector('[data-v=planta]').click();
    await hasta(() => abierta() === 'planta', 2000, 'planta');

    // NBESCUCHA: lo toma solo; no se muestra la instrucción
    escuchar(true);
    const regOtro = await otroRegimen();
    check(acadE() === '' && !!acadB(), 'otro régimen: el estado del pedido anterior se borra');
    const vistos = new Set();
    acadB().click();
    await hasta(() => { vistos.add(acadE()); return acadE()?.startsWith('Ya está dibujado'); }, 4000, 'dibujado con NBESCUCHA');
    check(![...vistos].some(x => /NBRUN/.test(x)) && vistos.has('Enviándolo a AutoCAD…'), `NBESCUCHA: «Enviándolo a AutoCAD…» y luego dibujado, sin pedir comandos (${[...vistos].join(' / ')})`);
    u = (await puenteDirecto('/estado')).ultimo;
    check(u?.regimen === regOtro && u?.lote === enPantalla().lote, `NBESCUCHA: AutoCAD muestra el régimen nuevo (${u?.regimen})`);

    // un dibujo que falla en AutoCAD; el texto llega escapado
    hechoError = 'Falló el dibujo <b id="acadx">x</b>';
    acadB().click();
    await hasta(() => acadE()?.startsWith('No lo pude dibujar'), 4000, 'error de AutoCAD');
    check(acadE() === 'No lo pude dibujar en AutoCAD. Falló el dibujo <b id="acadx">x</b>.' && !$('acadx'), `error de AutoCAD, literal: «${acadE()}»`);
    check(acadB().getAttribute('aria-disabled') === 'false', 'tras el error se puede volver a enviar');
    hechoError = null;
    escuchar(false);
    await espera(4200);   // el latido de escucha.txt envejece: el puente vuelve a modo manual

    // otro pedido (otra pestaña, un agente) reemplaza al de la app
    acadB().click();
    await hasta(() => acadE() === instruccion() && /NBRUN/.test(acadE()), 3000, 'manual otra vez');
    await puenteDirecto('/dibujar', 'POST', { vit: VIT, lote: 'el-quisco-01', regimen: 'general' });
    await hasta(() => acadE()?.startsWith('No lo pude dibujar'), 3000, 'reemplazado');
    check(/^No lo pude dibujar en AutoCAD\. Lo reemplazó un pedido más nuevo/.test(acadE()), `reemplazado: «${acadE()}»`);

    // tope: sin NBRUN, a los dos minutos deja de esperar
    acadB().click();
    await hasta(() => acadE() === instruccion() && /NBRUN/.test(acadE()), 3000, 'esperando NBRUN');
    salto = 121000;
    await hasta(() => acadE() === 'Esperé dos minutos y AutoCAD no lo tomó.', 3000, 'tope');
    salto = 0;
    const pT = nPuente('GET', 'pendiente');
    await espera(1500);
    check(nPuente('GET', 'pendiente') === pT, 'tope: deja de preguntar');

    // cambiar de régimen, de lote o de escena cancela el seguimiento
    const cancela = async (como, hacer, volver) => {
      acadB().click();
      await hasta(() => acadE() === instruccion() && /NBRUN/.test(acadE()), 3000, `esperando (${como})`);
      await hacer();
      const p0 = nPuente('GET', 'pendiente');
      await espera(2300);
      check(nPuente('GET', 'pendiente') === p0, `${como}: deja de seguir el pedido`);
      check(!$('acadE') || acadE() === '', `${como}: no queda estado del pedido anterior`);
      if (volver) await volver();
    };
    await cancela('cambiar de régimen', otroRegimen);
    const L = valorDe('cLote');
    await cancela('cambiar de lote', async () => {
      cambiarLote('el-quisco-02');
      await hasta(() => MOCK ? E().querySelector('[role=alert]') : (valorDe('cLote') === 'el-quisco-02' && E().querySelector('.plano')), 6000, 'otro lote');
    }, async () => { cambiarLote(L); await hasta(() => valorDe('cLote') === L && acadB(), 6000, 'de vuelta'); });
    const eX = nPuente('GET', 'estado');
    await cancela('ir a otra escena', async () => {
      muelleBtn('dell').click();
      await hasta(() => h1().startsWith('Con tu criterio'), 4000, 'Dell');
    });
    muelleBtn('cady').click();
    await hasta(() => acadB(), 6000, 'Cady de nuevo');
    check(nPuente('GET', 'estado') - eX === 1 && acadE() === '', 'al volver: una pregunta y el botón sin estado');

    // AutoCAD muestra otra cosa: nada automático
    u = (await puenteDirecto('/estado')).ultimo;
    const dA = nPuente('POST', 'dibujar');
    if (!MOCK) { cambiarLote('el-quisco-03'); await hasta(() => valorDe('cLote') === 'el-quisco-03' && acadB(), 6000, 'otro lote'); }
    await aCady();
    await hasta(() => acadB(), 3000, 'botón');
    await espera(1200);
    check(u && (u.lote !== valorDe('cLote') || u.regimen !== regimenAct()) && nPuente('POST', 'dibujar') === dA && acadE() === '',
      `AutoCAD muestra ${u?.lote} · ${u?.regimen} y la pantalla ${valorDe('cLote')} · ${regimenAct()}: no se manda nada solo`);
    check(nPuente('POST', 'abrir') === a0, 'puente anterior: nunca pidió /autocad/abrir');
    await apagarPuente();
    cerrarAutocad();
    anterior = false;
  }

  /* El puente de ahora, sin modo un clic: /autocad/abrir y el estado real de AutoCAD. */
  async function puenteManual() {
    await encenderPuente('manual');
    await reentrar();
    const d0 = nPuente('POST', 'dibujar'), a0 = nPuente('POST', 'abrir'), c0 = K.acadCuerpos.length;
    // AutoCAD cerrado y no está en este computador: lo dice, y qué hacer (nada de «use Abrir en AutoCAD»)
    fs.writeFileSync(ctl('no-abre'), '');
    acadB().click();
    check(acadE() === 'Enviándolo a AutoCAD…', 'ahora: «Enviándolo a AutoCAD…»');
    await hasta(() => acadE() !== 'Enviándolo a AutoCAD…', 8000, 'AutoCAD que no se abre');
    check(acadAbrir.at(-1)?.accion === 'error_al_abrir' && acadAbrir.at(-1)?.estado_autocad === 'cerrado', `el puente no pudo abrir AutoCAD (${acadAbrir.at(-1)?.accion})`);
    check(acadE() === 'No encontré AutoCAD en este computador. Ábrelo y vuelve a intentarlo; si igual no lo encuentro, descarga el DXF y ábrelo en AutoCAD.',
      `AutoCAD cerrado y sin poder abrirlo: «${acadE()}»`);
    check(!/«Abrir en AutoCAD»|NEXTBRICK|Applications|puente/i.test(acadE()), 'sin el consejo circular, sin rutas ni nombres del puente');
    check(nPuente('POST', 'abrir') - a0 === 1 && nPuente('POST', 'dibujar') === d0, 'el puente de ahora va por /autocad/abrir, no por /autocad/dibujar');
    check(JSON.stringify(K.acadCuerpos[c0]) === JSON.stringify(enPantalla()), `/autocad/abrir lleva la VIT, el lote y el régimen de la pantalla (${JSON.stringify(K.acadCuerpos[c0])})`);
    const p0 = nPuente('GET', 'pendiente');
    await espera(1500);
    check(nPuente('GET', 'pendiente') === p0 && acadB().getAttribute('aria-disabled') === 'false', 'no pudo abrir: no sigue nada y se puede volver a intentar');
    fs.rmSync(ctl('no-abre'));

    // AutoCAD cerrado: el puente lo abre con la lámina ya dibujada (un DXF), sin comandos
    await otroRegimen();
    acadB().click();
    await hasta(() => acadE()?.startsWith('Abrí AutoCAD'), 8000, 'AutoCAD abierto con la lámina');
    check(acadE() === 'Abrí AutoCAD con la lámina ya dibujada. Si estaba cerrado, tarda unos segundos en aparecer.', `cerrado: «${acadE()}»`);
    const dxf = leer(ctl('abiertos.txt')).split('\n').filter(Boolean);
    check(dxf.length === 1 && dxf[0].endsWith('.dxf') && dxf[0].includes(enPantalla().lote) && dxf[0].includes(enPantalla().regimen), `el puente abrió en AutoCAD la lámina de la pantalla (${dxf[0]})`);
    check((await puenteDirecto('/estado')).estado_autocad === 'abierto_sin_nextbrick', 'AutoCAD quedó abierto, sin NextBrick cargado');
    const pA = nPuente('GET', 'pendiente');
    await espera(1500);
    check(nPuente('GET', 'pendiente') === pA, 'abierto con la lámina: no se queda esperando un NBRUN');

    // abierto, con NextBrick cargado: queda pendiente y pide NBRUN
    await cargarLisp();
    await otroRegimen();
    acadB().click();
    await hasta(() => acadE() === 'Escribe NBRUN en AutoCAD.', 4000, 'NBRUN');
    check(acadAbrir.at(-1)?.accion === 'pendiente' && acadAbrir.at(-1)?.estado_autocad === 'cargado', 'abierto con NextBrick: el pedido queda para NBRUN');
    check(await nbrun(), 'AutoCAD falso: NBRUN toma el pedido');
    await hasta(() => acadE() === DIBUJADO, 4000, 'dibujado');

    // escuchando: AutoCAD lo dibuja solo, y Cady dice que quedó atento
    escuchar(true);
    await otroRegimen();
    acadB().click();
    await hasta(() => acadE() === ATENTO, 4000, 'dibujado y atento');
    check(acadAbrir.at(-1)?.estado_autocad === 'escuchando', 'escuchando: el pedido se dibujó solo');
    await apagarPuente();
    cerrarAutocad();
  }

  /* El modo un clic: el puente abre AutoCAD, carga NextBrick, lo dibuja y lo deja atento; NBMUEVE; fallas y reinicio. */
  async function puenteUnClic() {
    await encenderPuente('un_clic');
    await reentrar();
    check((await puenteDirecto('/estado')).modo === 'un_clic', 'el puente está en modo un clic');
    const a0 = nPuente('POST', 'abrir'), d0 = nPuente('POST', 'dibujar');
    const vistos = [];
    acadB().click();
    await hasta(() => { const x = acadE(); if (vistos.at(-1) !== x) vistos.push(x); return x === ATENTO; }, 15000, 'un clic: dibujado y atento');
    check(nPuente('POST', 'abrir') - a0 === 1 && nPuente('POST', 'dibujar') === d0, 'un clic, un pedido (/autocad/abrir)');
    check(acadAbrir.at(-1)?.un_clic === true && acadAbrir.at(-1)?.estado_autocad === 'cerrado', 'con AutoCAD cerrado, el puente lo abre y sigue solo');
    check(vistos.includes('Estoy abriendo AutoCAD con la lámina. No escribas en AutoCAD mientras tanto…'), `cuenta los pasos: ${vistos.join(' / ')}`);
    check(vistos.every(x => !/NBRUN|APPLOAD|NBESCUCHA/.test(x)), 'un clic: nunca pide escribir comandos');
    const tc = teclas();
    check(tc.length === 2 && tc[0].startsWith('(load ') && tc[1] === 'NBESCUCHA', `el puente escribió en AutoCAD solo la carga y NBESCUCHA (${tc.join(' | ')})`);
    const est = await puenteDirecto('/estado');
    check(est.estado_autocad === 'escuchando' && est.ultimo?.lote === enPantalla().lote && est.ultimo?.regimen === enPantalla().regimen,
      `AutoCAD quedó escuchando y muestra lo de la pantalla (${est.ultimo?.lote}, ${est.ultimo?.regimen})`);

    // la persona mueve la casa en AutoCAD (NBMUEVE): Cady dice cómo quedó y qué cambió
    await espera(300);
    const e0 = nPuente('GET', 'estado');
    await nbmueve({ direccion: 'izquierda', metros: 30 });
    await hasta(() => acadE()?.startsWith('Probaste la casa 30 m a la izquierda en AutoCAD'), 5000, 'movida en AutoCAD');
    const u = (await puenteDirecto('/estado')).ultimo;
    check(u?.accion === 'mover' && u.movimiento === '30 m a la izquierda', `el puente anotó el movimiento (${u?.accion}, ${u?.movimiento})`);
    check(/^Probaste la casa 30 m a la izquierda en AutoCAD: ahora (no cabe|cabe|me faltan)/.test(acadE()), `tras mover: «${acadE()}»`);
    check(u?.cambio ? acadE().includes(`Lo que cambió: ${u.cambio}`) : acadE().includes('Con ese paso no cambió ninguna medida.'),
      `tras mover: lo que cambió, como lo dice el puente (${u?.cambio})`);
    check(nPuente('GET', 'estado') - e0 <= 5, `mientras está dibujado, mira el estado cada ~2 s (${nPuente('GET', 'estado') - e0})`);
    const regAntes = regimenAct();
    await otroRegimen();
    const eM = nPuente('GET', 'estado');
    await espera(2500);
    check(nPuente('GET', 'estado') === eM && acadE() === '', 'otro régimen: deja de mirar AutoCAD y borra lo de antes');
    await otroRegimen();
    check(regimenAct() === regAntes, 'de vuelta al régimen de antes');

    // un aviso abierto en AutoCAD: no escribe y dice qué hacer
    escuchar(false);
    fs.writeFileSync(ctl('dialogo'), '');
    await espera(1200);
    acadB().click();
    await hasta(() => acadE()?.startsWith('No lo pude dibujar'), 8000, 'aviso abierto');
    check(acadE() === 'No lo pude dibujar en AutoCAD. AutoCAD tiene una ventana de aviso abierta y no escribí nada. Ciérrala y vuelve a intentarlo.', `aviso abierto: «${acadE()}»`);
    fs.rmSync(ctl('dialogo'));

    // el puente se reinicia mientras sigue un pedido: no se rinde al primer silencio y dice que se perdió el pedido
    await espera(1200);   // tras una falla, el puente no vuelve a escribir tan seguido
    sordo = true;   // AutoCAD no reacciona a la carga: el pedido queda en curso
    acadB().click();
    await hasta(() => /cargando Brickies/.test(acadE() || ''), 6000, 'cargando');
    await apagarPuente();
    await espera(1200);
    check(/cargando Brickies/.test(acadE()), `un silencio corto del puente no corta el pedido («${acadE()}»)`);
    await encenderPuente('un_clic', { limpio: false });
    await hasta(() => acadE()?.startsWith('No lo pude dibujar'), 10000, 'tras el reinicio');
    check(acadE() === 'No lo pude dibujar en AutoCAD. El programa que me conecta con AutoCAD se reinició y perdió el pedido. Vuelve a intentarlo.', `reinicio: «${acadE()}»`);
    sordo = false;

    // el puente se cae mientras sigue un pedido: lo dice en palabras; al volver a entrar, el botón ya no está
    sordo = true;
    acadB().click();
    await hasta(() => /cargando Brickies/.test(acadE() || ''), 6000, 'cargando, antes de apagar');
    await apagarPuente();
    await hasta(() => acadE()?.startsWith('No lo pude dibujar'), 12000, 'puente caído');
    check(acadE() === 'No lo pude dibujar en AutoCAD. Se apagó el programa que me conecta con AutoCAD en este computador. Vuelve a encenderlo y prueba de nuevo.', `puente caído: «${acadE()}»`);
    sordo = false;
    await aCady();
    await espera(300);
    check(!acadB() && $('acad').innerHTML === '', 'puente apagado: al volver a entrar, el botón ya no está');
    check(!(await puenteVivo()), 'el puente quedó apagado');
    check(!pedidos.some(p => p.startsWith('POST /autocad/verificar') || p.startsWith('POST /autocad/mover')), 'el front no pide /autocad/verificar ni /autocad/mover');
  }

  /* Dibuja y suelta (puente 1.4, el de la demo): abre AutoCAD, carga NextBrick y lo dibuja; AutoCAD queda libre. Nunca
     espera el paso «escuchando» ni dice que AutoCAD quedó atento. */
  async function puenteSuelta() {
    await encenderPuente('teclas');
    await reentrar();
    const est0 = await puenteDirecto('/estado');
    check(est0.modo === 'teclas' && est0.version_puente === '1.4', `el puente está en dibuja y suelta (${est0.modo}, ${est0.version_puente})`);
    const vistos = [], LIBRE = 'Ya está dibujado en AutoCAD, y AutoCAD quedó libre: puedes seguir usándolo.';
    acadB().click();
    await hasta(() => { const x = acadE(); if (vistos.at(-1) !== x) vistos.push(x); return x === LIBRE; }, 15000, 'dibuja y suelta: dibujado y libre');
    check(vistos.every(x => !/atento|NBESCUCHA|NBRUN|APPLOAD/.test(x)), `dibuja y suelta: ni «atento» ni comandos (${vistos.join(' / ')})`);
    check(!teclas().includes('NBESCUCHA'), `dibuja y suelta: el puente nunca escribe NBESCUCHA (${teclas().join(' | ')})`);
    const pe = await puenteDirecto(`/pendiente/${acadAbrir.at(-1)?.pendiente_id}`);
    check(pe.estado === 'dibujado' && !pe.pasos.some(x => x.id === 'escuchando') && pe.escuchando === false, `dibuja y suelta: /pendiente sin paso «escuchando» (${JSON.stringify(pe.pasos)})`);
    await espera(300);
    await nbmueve({ mejor: true });
    await hasta(() => acadE()?.startsWith('Probaste la casa a la mejor posición en AutoCAD'), 5000, 'a la mejor posición');
    check(/(mejor posición|ninguna posición|donde menos falla)\.$/.test(acadE()), `tras «Mejor»: dónde quedó, de la línea de NBMUEVE («${acadE()}»)`);
    await apagarPuente();
  }

  try {
    await sinPuente();
    await permisoDelNavegador();
    await puenteAnterior();
    await puenteManual();
    await puenteUnClic();
    await puenteSuelta();
  } finally {
    clearInterval(teclasT);
    escuchar(false);
    await apagarPuente();
    fs.rmSync(BASE_DIR, { recursive: true, force: true });
  }
}
