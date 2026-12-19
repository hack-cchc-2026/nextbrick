/* «Abrir en AutoCAD» en la escena de Cady, contra el puente real (cad/autocad/puente.py en 127.0.0.1:8765, con una
   carpeta temporal propia) y un AutoCAD falso que hace lo que nextbrick.lsp hace en esa carpeta (NBRUN, NBESCUCHA y un
   dibujo que falla). El recorrido enciende y apaga el puente: sin puente no hay botón ni errores; con puente aparece,
   dibuja, muestra cada estado, se rinde a los dos minutos y deja de seguir el pedido al cambiar de lote, de régimen o
   de escena. El puerto 8765 tiene que estar libre al empezar. El puente necesita el Python del proyecto (con ezdxf y
   cad/src): NEXTBRICK_PYTHON, o cad/.venv/bin/python, o .venv/bin/python en la raíz del repo, o python3. */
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

export default async function autocad(t) {
  const { check, hasta, espera, $, E, h1, muelleBtn, MOCK, VIT, pedidos, nativeFetch, antes, valorDe } = t;
  if (!(await nativeFetch('http://127.0.0.1:8765/autocad/estado').then(() => false, () => true)))
    throw new Error('Hay algo escuchando en 127.0.0.1:8765 (¿el puente de AutoCAD?): apágalo antes de correr este recorrido.');
  // el tope de dos minutos se prueba adelantando el reloj de la página
  const ahoraReal = Date.now; let salto = 0; Date.now = () => ahoraReal() + salto;
  const K = ayudantesCady(t);
  const { abierta, regimenAct, cambiarLote, aCady } = K;
  t.esperables(/AutoCAD no responde|En modo ejemplo solo está El Quisco/);
  await t.arrancar();
  await t.llegar(t.esperado.hallazgos);
  await K.adjudicar('Aqua Montaje');
  t.boton('Ahora, ¿cabe en el lote? →').click();
  await hasta(() => E().querySelector('.plano'), 8000, 'Cady');
  // ---- Abrir en AutoCAD: el puente real con una carpeta propia y un AutoCAD falso ----
  const PY = pythonDelPuente();
  const ACAD_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'nextbrick-acad-'));
  const PUENTE = 'http://127.0.0.1:8765/autocad';
  let puenteProc = null;
  const puenteDirecto = async (ruta, metodo = 'GET', cuerpo) => {
    const r = await nativeFetch(PUENTE + ruta, { method: metodo, headers: cuerpo ? { 'Content-Type': 'application/json' } : undefined,
      body: cuerpo ? JSON.stringify(cuerpo) : undefined });
    return r.json();
  };
  const puenteVivo = () => puenteDirecto('/estado').then(j => j.ok === true, () => false);
  async function encenderPuente() {
    fs.rmSync(ACAD_DIR, { recursive: true, force: true });
    fs.mkdirSync(ACAD_DIR, { recursive: true });
    puenteProc = spawn(PY, [t.REPO + 'cad/autocad/puente.py', '--carpeta', ACAD_DIR, '--puerto', '8765'],
      { cwd: t.REPO + 'cad', env: { ...process.env, PYTHONPATH: `${t.REPO}cad/src:${t.REPO}cad/autocad` }, stdio: 'ignore' });
    let salio = false; puenteProc.once('exit', () => { salio = true; });
    const t0 = Date.now();
    while (!(await puenteVivo())) { if (salio || Date.now() - t0 > 15000) throw new Error(`el puente no partió con ${PY}: ¿tiene ezdxf y lo de cad/? (indícalo con NEXTBRICK_PYTHON)`); await espera(150); }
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
  // AutoCAD falso: lo que hace nextbrick.lsp con pendiente.lsp (NBRUN) y con escucha.txt (NBESCUCHA).
  let nAcad = 0, hechoError = null, escuchaT = null, ocupado = false;
  const ruta = n => `${ACAD_DIR}/${n}`;
  async function nbrun() {
    if (ocupado || !fs.existsSync(ruta('pendiente.lsp'))) return false;
    ocupado = true;
    try {
      const xs = [...fs.readFileSync(ruta('pendiente.lsp'), 'utf8').matchAll(/"([^"]*)"/g)].map(m => m[1]);
      fs.unlinkSync(ruta('pendiente.lsp'));
      const id = `falso${++nAcad}`;
      fs.writeFileSync(ruta(`req-${id}.tmp`), JSON.stringify({ accion: xs[0], vit: xs[2], lote: xs[3], regimen: xs[4], pendiente: xs[1] }));
      fs.renameSync(ruta(`req-${id}.tmp`), ruta(`req-${id}.json`));
      await hasta(() => fs.existsSync(ruta(`res-${id}.lsp`)), 8000, 'respuesta del puente');
      fs.writeFileSync(ruta(`hecho-${id}.txt`), hechoError ? `error ${hechoError}` : 'ok 160 0 0 0');
      return true;
    } finally { ocupado = false; }
  }
  const latido = () => fs.writeFileSync(ruta('escucha.txt'), 'escuchando');
  function escuchar(si) {
    clearInterval(escuchaT); escuchaT = null;
    if (!si) { fs.rmSync(ruta('escucha.txt'), { force: true }); return; }
    latido();
    let n = 0;
    escuchaT = setInterval(() => { if (++n % 4 === 0) latido(); nbrun(); }, 250);
  }
  const nPuente = (metodo, que) => pedidos.filter(p => p.startsWith(`${metodo} /autocad/${que}`)).length;
  const acadB = () => $('acadB');
  const acadE = () => $('acadE')?.textContent;
  // la instrucción que mostró el puente al último POST /autocad/dibujar, como la escribe Cady (con punto final)
  const instruccion = () => { const i = String(K.acadDibujar.at(-1)?.instruccion || '').trim(); return i && !/[.…!?]$/.test(i) ? i + '.' : i; };
  const enPantalla = () => ({ vit: VIT, lote: valorDe('cLote'), regimen: regimenAct() });
  async function flujoAutocad() {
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
    const tC = Date.now();
    await aCady();
    await hasta(() => !E().querySelector('[aria-busy=true]'), 4000, 'Cady pintada');
    await espera(1100);
    check(!acadB() && nPuente('GET', 'estado') - e0 === 2, 'puente que no contesta: a los ~800 ms se da por ausente, sin botón');
    K.acadColgado = false;
    // se enciende el puente con la persona en Cady: no aparece solo (no hay sondeo); al volver a entrar, sí
    await encenderPuente();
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

    // modo manual: enviando → la instrucción del puente (sin AutoCAD abierto: que lo abra, cargue NextBrick y escriba NBRUN) → NBRUN → dibujado
    const d0 = nPuente('POST', 'dibujar'), c0 = K.acadCuerpos.length;
    acadB().focus(); acadB().click();
    check(acadE() === 'Enviándolo a AutoCAD…' && acadB().getAttribute('aria-disabled') === 'true' && t.w.document.activeElement === acadB(), 'manual: «Enviándolo a AutoCAD…», el botón espera la respuesta (aria-disabled) y conserva el foco');
    acadB().click();
    check(nPuente('POST', 'dibujar') - d0 === 1, 'un segundo clic mientras se envía no manda otro pedido');
    await hasta(() => acadE() === instruccion(), 3000, 'instrucción NBRUN');
    check(acadB().getAttribute('aria-disabled') === 'false' && t.w.document.activeElement === acadB(), `manual: muestra la instrucción del puente («${instruccion().slice(0, 60)}…»); el foco sigue en el botón`);
    check(/NBRUN/.test(instruccion()), 'manual: la instrucción dice cómo hacer que AutoCAD lo tome (NBRUN)');
    check(nPuente('POST', 'dibujar') - d0 === 1, 'un clic, un pedido');
    check(JSON.stringify(K.acadCuerpos[c0]) === JSON.stringify(enPantalla()), `manda la VIT, el lote y el régimen de la pantalla (${JSON.stringify(K.acadCuerpos[c0])})`);
    const est = await puenteDirecto('/estado');
    check(est.pendiente != null, 'el puente dejó el pedido pendiente para NBRUN');
    await espera(2200);
    const pend1 = nPuente('GET', 'pendiente');
    check(pend1 >= 1 && pend1 <= 3, `mientras espera, sigue el pedido cada ~1 s (${pend1} en 2,2 s)`);
    check(await nbrun(), 'AutoCAD falso: NBRUN toma el pedido');
    await hasta(() => acadE() === 'Ya está dibujado en AutoCAD.', 4000, 'dibujado');
    check(t.w.document.activeElement === acadB(), 'dibujado: el foco sigue en el botón');
    let u = (await puenteDirecto('/estado')).ultimo;
    check(u && u.lote === enPantalla().lote && u.regimen === enPantalla().regimen && u.vit === VIT, `AutoCAD muestra lo de la pantalla (${u?.lote}, ${u?.regimen})`);
    const pend2 = nPuente('GET', 'pendiente');
    await espera(2200);
    check(nPuente('GET', 'pendiente') === pend2, 'dibujado: deja de preguntar');
    // la vista (planta / 3D) no toca el pedido
    E().querySelector('[data-v=isometrica]').click();
    await hasta(() => abierta() === 'isometrica', 2000, '3D');
    check(acadE() === 'Ya está dibujado en AutoCAD.', 'cambiar a la vista 3D deja el estado');
    E().querySelector('[data-v=planta]').click();
    await hasta(() => abierta() === 'planta', 2000, 'planta');

    // NBESCUCHA: lo toma solo; no se muestra la instrucción
    escuchar(true);
    const regOtro = regimenAct() === 'general' ? 'art_6_2_9' : 'general';
    E().querySelector(`[data-r=${regOtro}]`).click();
    await hasta(() => regimenAct() === regOtro, 2000, 'otro régimen');
    check(acadE() === '' && !!acadB(), 'otro régimen: el estado del pedido anterior se borra');
    const vistos = new Set();
    acadB().click();
    await hasta(() => { vistos.add(acadE()); return acadE() === 'Ya está dibujado en AutoCAD.'; }, 4000, 'dibujado con NBESCUCHA');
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
    await hasta(() => acadE() === instruccion(), 3000, 'manual otra vez');
    await puenteDirecto('/dibujar', 'POST', { vit: VIT, lote: 'el-quisco-01', regimen: 'general' });
    await hasta(() => acadE()?.startsWith('No lo pude dibujar'), 3000, 'reemplazado');
    check(/^No lo pude dibujar en AutoCAD\. Lo reemplazó un pedido más nuevo/.test(acadE()), `reemplazado: «${acadE()}»`);

    // tope: sin NBRUN, a los dos minutos deja de esperar
    acadB().click();
    await hasta(() => acadE() === instruccion(), 3000, 'esperando NBRUN');
    salto = 121000;
    await hasta(() => acadE() === 'Esperé dos minutos y AutoCAD no lo tomó.', 3000, 'tope');
    salto = 0;
    const pT = nPuente('GET', 'pendiente');
    await espera(1500);
    check(nPuente('GET', 'pendiente') === pT, 'tope: deja de preguntar');

    // cambiar de régimen, de lote o de escena cancela el seguimiento
    const cancela = async (como, hacer, volver) => {
      acadB().click();
      await hasta(() => acadE() === instruccion(), 3000, `esperando (${como})`);
      await hacer();
      const p0 = nPuente('GET', 'pendiente');
      await espera(2300);
      check(nPuente('GET', 'pendiente') === p0, `${como}: deja de seguir el pedido`);
      check(!$('acadE') || acadE() === '', `${como}: no queda estado del pedido anterior`);
      if (volver) await volver();
    };
    await cancela('cambiar de régimen', async () => {
      const r = regimenAct() === 'general' ? 'art_6_2_9' : 'general';
      E().querySelector(`[data-r=${r}]`).click();
      await hasta(() => regimenAct() === r, 2000, 'régimen');
    });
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

    // el puente se cae mientras espera: lo dice; al volver a entrar, el botón ya no está
    acadB().click();
    await hasta(() => acadE() === instruccion(), 3000, 'esperando antes de apagar');
    await apagarPuente();
    await hasta(() => acadE()?.startsWith('No lo pude dibujar'), 4000, 'puente caído');
    check(acadE() === 'No lo pude dibujar en AutoCAD. AutoCAD no responde.', `puente caído: «${acadE()}»`);
    await aCady();
    await espera(300);
    check(!acadB() && $('acad').innerHTML === '', 'puente apagado: al volver a entrar, el botón ya no está');
    check(!(await puenteVivo()), 'el puente quedó apagado');
    check(!pedidos.some(p => p.startsWith('POST /autocad/verificar')), 'el front no pide /autocad/verificar');
  }

  try {
    await flujoAutocad();
  } finally {
    await apagarPuente();
    fs.rmSync(ACAD_DIR, { recursive: true, force: true });
  }
}
