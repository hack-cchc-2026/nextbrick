/* Lo común a los recorridos de Cady: el interceptor de /api/cad (fallas y demoras por ruta o por lote, cuerpos de
   /verificar y URL de /inicio que manda el front), el puente local de AutoCAD (127.0.0.1:8765) y lo esperado de la API. */
export const LOTE0 = 'el-quisco-01';
export const primeraOracion = s => String(s || '').split(/(?<=\.)\s+(?=[A-ZÁÉÍÓÚÑ¿«])/)[0];
export const sinRutas = s => String(s || '').replace(/\s*\([^()]*\/[a-z][^()]*\)/g, '');
const CABE = { verde: 'cabe', amarillo: 'cabe con complementos', gris: 'faltan datos', rojo: 'no cabe' };
export const textoLote = l => {
  const n = CABE[l.semaforo] ? l.nombre.replace(/\s*\(aquí cabe\)/, '') : l.nombre;
  return (n.startsWith(l.comuna) ? n : `${n} (${l.comuna})`) + (l.fuera_de_region ? ` · otra región (${l.region_nombre})` : '')
    + (CABE[l.semaforo] ? ` · ${CABE[l.semaforo]}` : '');
};

export function ayudantesCady(t) {
  const { MOCK, BASE, LIC, VIT } = t;
  const k = {
    cadFalla: {},      // ruta (o 'verificar|lote') → [{status, cuerpo}] que se responden una vez cada uno
    cadDemora: {},     // 'verificar|lote' → ms
    cadCuerpos: [],    // los /verificar que manda el front
    cadUrls: [],       // las URL de /inicio que pide
    acadCuerpos: [],   // lo que el front le manda al puente
    acadColgado: false,   // el puente no contesta (p. ej. el navegador esperando el permiso de red local)
    acadDibujar: [],   // lo que el puente contestó a cada POST /autocad/dibujar
    presetAct: 'equilibrado',
  };
  t.regla(async (url, o) => {
    if (url.host === '127.0.0.1:8765') {
      if (o.body) k.acadCuerpos.push(JSON.parse(o.body));
      if (k.acadColgado) return new Promise((_, mal) => o.signal?.addEventListener('abort', () => mal(o.signal.reason)));
      if (url.pathname === '/autocad/dibujar') {
        const r = await t.nativeFetch(url, o);
        k.acadDibujar.push(await r.clone().json().catch(() => null));
        return r;
      }
      return;
    }
    if (!url.pathname.startsWith('/api/cad/') && !url.pathname.startsWith('/mock/cad/')) return;
    if (url.pathname === '/api/cad/verificar') k.cadCuerpos.push(JSON.parse(o.body));
    if (url.pathname === '/api/cad/inicio') k.cadUrls.push(url);
    const lote = o.body ? JSON.parse(o.body).lote : null;
    const clave = lote ? `verificar|${lote}` : url.pathname;
    const f = k.cadFalla[clave]?.shift() || k.cadFalla[url.pathname]?.shift();
    if (f) return t.responder(f.status, f.cuerpo);
    if (k.cadDemora[clave]) await t.espera(k.cadDemora[clave]);
  });
  k.cadDirecta = (lote, { lic = LIC, preset = k.presetAct, sin = false } = {}) => t.cadDirecta(lote, sin ? {} : { licitacion: lic, preset });
  k.inicioDirecto = async (lic = LIC, preset = k.presetAct) => {
    const r = await t.nativeFetch(`${BASE}api/cad/inicio?licitacion=${encodeURIComponent(lic)}&preset=${preset}`);
    if (!r.ok) throw new Error(`inicio ${lic} → ${r.status}`);
    return r.json();
  };
  k.lotesDe = async ini => { const ls = await t.cadLotes(); return ini.lotes.candidatos.map(c => ({ id: c.lote, nombre: c.nombre,
    comuna: c.comuna, fuera_de_region: c.fuera_de_region, region_nombre: c.region_nombre, semaforo: c.semaforo, historia: ls.find(l => l.id === c.lote)?.historia })); };
  /* La vivienda de /vit con ese id (la que nombra el titular). */
  k.vitDe = async id => (MOCK ? await t.mockJson('cad/vit') : await (await t.nativeFetch(`${BASE}api/cad/vit`)).json()).find(v => v.id === id);
  k.historiaDe = async id => (await t.cadLotes()).find(l => l.id === id)?.historia || '';
  k.nInicio = () => t.pedidos.filter(p => p === 'GET /api/cad/inicio').length;
  k.ultimoCuerpo = () => k.cadCuerpos.at(-1) || {};
  k.img = () => t.E().querySelector('.plano img');
  k.imgUrl = () => new URL(k.img().getAttribute('src'), t.w.location.href);
  k.noCumple = g => [...g.chequeos, ...(g.condiciones_regimen || [])].filter(c => c.estado !== 'cumple');
  k.cumple = g => [...g.chequeos, ...(g.condiciones_regimen || [])].filter(c => c.estado === 'cumple');
  k.abierta = () => t.E().querySelector('[data-accion=vista][aria-pressed=true]')?.dataset.v;
  k.regimenAct = () => t.E().querySelector('[data-accion=regimen][aria-pressed=true]')?.dataset.r;
  k.cambiarLote = id => t.elegirClic('cLote', id);
  /* salir a Dell y volver: una entrada nueva a la escena */
  k.aCady = async () => {
    t.muelleBtn('dell').click();
    await t.enDell();
    t.muelleBtn('cady').click();
    await t.hasta(() => t.E().querySelector('.plano'), 6000, 'Cady');
  };
  /* Adjudica desde Dell con el selector (sin decidir los hallazgos: no hace falta para adjudicar). */
  k.adjudicar = async (oferente = 'Aqua Montaje') => {
    t.muelleBtn('dell').click();
    await t.hasta(() => t.$('aQuien'), 6000, 'Dell para adjudicar');
    t.elegirClic('aQuien', oferente);
    t.boton('Adjudicar').click();
    t.boton('Sí, adjudicar').click();   // adjudicar pide confirmación
    await t.hasta(() => t.E().querySelector('.resp'), 4000, `adjudicada a ${oferente}`);
  };
  k.puenteLibre = () => t.nativeFetch('http://127.0.0.1:8765/autocad/estado').then(() => false, () => true);
  void VIT; void MOCK;
  return k;
}
