/* Los tipos de hallazgo que sumó el backend (exclusion, validez_corta, anticipo_alto, plazo_mayor, iva_o_moneda): frase
   propia (no la genérica), su integrante y su color, evidencia, la celda de origen, sus cifras, la consulta y su pregunta.
   Frases sin API: la sospecha de IVA, UF con IVA, la validez contra el mínimo, la línea dudosa del itemizado (sin
   consulta) y su registro, la respuesta con cambio de id, el reinicio que borró un cierre. Contra la API, sobre Eléctricas
   (alto-maule-electricas, que trae los cinco): el muelle los cuenta, la respuesta del oferente con el criterio de Dell y
   una cifra que cambia el hallazgo de id (no se cuenta como cerrado), la respuesta de una exclusión (sin cifras), decidir
   todo, el registro de Archi en palabras y «Repetir la llegada» que borra un cierre. En modo ejemplo, las cuatro
   condiciones comerciales del mock en su escena. Cady con frase_corta lo cubre cady; origen_dato, historico. */
import fs from 'node:fs';

const NUEVOS = ['exclusion', 'validez_corta', 'anticipo_alto', 'plazo_mayor', 'iva_o_moneda'];
const CONDICIONES = ['exclusion', 'validez_corta', 'anticipo_alto', 'plazo_mayor'];

export default async function tipos(t) {
  const { check, hasta, espera, $, E, h1, prog, boton, muelleBtn, fondo, pendTxt, MOCK, LIC, BASE, apiDirecta, mockJson } = t;
  const LE = 'alto-maule-electricas';
  await t.arrancar(MOCK ? {} : { url: `${BASE}?licitacion=${LE}` });
  const { F, P } = t;
  const sinPunto = x => String(x).trim().replace(/[.:;,]+$/, '');

  frases();

  /* Un hallazgo de los tipos nuevos, en su escena. cs: las consultas por hallazgo (con la ya enviada, su estado reemplaza
     a «Preguntarle al oferente»). */
  function enSuEscena(h, hs, n, cs = {}) {
    const f = F.frasesDe(h, hs), p = E().querySelector('.dice>p')?.textContent || '', ev = E().querySelector('.dice > .ev');
    const quien = h.tipo === 'iva_o_moneda' ? 'Uni' : 'Compi';
    check(h1() === f.titular && !h1().includes(h.tipo.replace(/_/g, ' ')) && !!p && !/de referencia\.$/.test(p),
      `${n}: ${h.tipo} con frase propia, no la genérica («${h1()}» / «${p}»)`);
    check(E().querySelector('.lado .nom').textContent === quien && P.integranteDe(h).nombre === quien && fondo() === P.integrante(quien.toLowerCase()).fondo, `${n}: ${h.tipo} lo presenta ${quien}, con su color`);
    check(!!ev, `${n}: ${h.tipo} con evidencia`);
    const fu = E().querySelector('.fu')?.textContent || '';
    check(fu.includes(h.fuente.archivo) && (h.fuente.fila == null || fu.includes(String(h.fuente.fila))), `${n}: «De dónde lo saqué» con la celda de origen («${fu.slice(0, 90)}…»)`);
    const txt = `${h1()} ${p} ${ev?.textContent || ''}`;
    const cifras = h.tipo === 'iva_o_moneda' ? [F.clp(h.referencia), h.unidad === 'UF' ? F.num(h.valor, 2) : F.clp(h.valor)]
      : h.tipo === 'exclusion' ? [F.num(h.referencia)] : [F.num(h.valor), F.num(h.referencia)];
    check(cifras.every(c => txt.includes(c)), `${n}: ${h.tipo} cita sus cifras (${cifras.join(', ')})`);
    if (h.texto_original) check(txt.includes(sinPunto(h.texto_original)), `${n}: ${h.tipo} cita lo que dice la cotización`);
    const salio = ['enviada', 'respondida'].includes(cs[h.id]?.estado);
    check(!!boton('Preguntarle al oferente') === !salio && !!f.consulta, `${n}: ${h.tipo} ${salio ? 'con su consulta ya enviada' : 'ofrece «Preguntarle al oferente»'}`);
    check(f.ok !== 'Confirmar' && !!boton(f.ok) && !!boton(f.no) && f.rno !== 'Descartada. Ajusto el umbral de esa partida.', `${n}: ${h.tipo} con su pregunta («${f.ok}» / «${f.no}»)`);
    check(!!f.codigo && E().querySelector('.dice .cod')?.textContent.startsWith(f.codigo), `${n}: ${h.tipo} rotulado «${f.codigo}»`);
  }
  /* Avanza con «Verlo después →» hasta el hallazgo h. */
  async function hastaHallazgo(h, hs) {
    for (let k = 0; k < 30 && h1() !== F.frasesDe(h, hs).titular; k++) { boton('Verlo después →')?.click(); await espera(40); }
    return check(h1() === F.frasesDe(h, hs).titular, `llego a ${h.tipo} de ${h.oferente_corto}`);
  }

  if (MOCK) {
    // las cuatro condiciones comerciales del mock, con su borrador de consulta, en su escena
    const hs = mockJson('hallazgos'), cs = mockJson('consultas');
    const nuevos = hs.filter(h => NUEVOS.includes(h.tipo));
    check(nuevos.length === 4 && nuevos.every(h => CONDICIONES.includes(h.tipo) && cs[h.id]?.asunto), `modo ejemplo: trae ${nuevos.length} condiciones comerciales, con su borrador`);
    await t.llegar(hs);
    muelleBtn('compi').click(); await espera(40);
    for (const h of nuevos) if (await hastaHallazgo(h, hs)) enSuEscena(h, hs, 'modo ejemplo');
    return;
  }

  // ---- contra la API: Eléctricas ----
  const hs0 = await apiDirecta(`/licitaciones/${LE}/hallazgos`);
  check(NUEVOS.every(x => hs0.some(h => h.tipo === x)), `${LE} trae los cinco tipos nuevos`);
  const p0 = hs0[0];
  await hasta(() => h1() === F.frasesDe(p0, hs0).titular, 20000, 'llegada de Eléctricas');
  check(p0.tipo === 'iva_o_moneda' && E().querySelector('.lado .nom').textContent === 'Uni', `abre con lo primero de la API (${p0.tipo}, Uni)`);
  for (const c of P.CUADRILLA) {
    const n = hs0.filter(h => h.estado === 'pendiente' && P.integranteDe(h)?.id === c.id).length;
    check(muelleBtn(c.id).querySelector('.gl').textContent === String(n), `el muelle cuenta ${n} de ${c.nombre}`);
  }
  check(hs0.filter(h => CONDICIONES.includes(h.tipo)).every(h => P.integranteDe(h).id === 'compi'), 'las condiciones comerciales son de Compi');
  check(prog() === pendTxt(hs0.length), `cabecera «${prog()}»`);

  // criterio de Dell: precio
  muelleBtn('dell').click();
  await hasta(() => E().querySelector('[data-p=precio]'), 8000, 'Dell');
  E().querySelector('[data-p=precio]').click();
  await hasta(() => E().querySelector('[data-p=precio]')?.getAttribute('aria-pressed') === 'true', 8000, 'criterio precio');

  /* Borrador → «Ya la envié» → «Llegó la respuesta» con texto y, si va, la cantidad. Devuelve lo que se mandó. */
  async function responderOferente(texto, cantidad = null) {
    boton('Preguntarle al oferente').click();
    await hasta(() => E().querySelector('.consulta dd'), 8000, 'borrador');
    boton('Ya la envié').click();
    await hasta(() => boton('Llegó la respuesta'), 5000, 'enviada');
    boton('Llegó la respuesta').click();
    await hasta(() => $('rTexto'), 3000, 'formulario de respuesta');
    t.escribir('rTexto', texto);
    if (cantidad != null) t.escribir('rCantidad', String(cantidad));
    E().querySelector('#rForm [type=submit]').click();
    await hasta(() => $('rResultado'), 30000, 'resultado de la respuesta');
    return t.ultima(/\/consulta\/respuesta$/)?.enviado;
  }

  // una cifra que cambia el hallazgo de id (cantidad baja → alta): no se cuenta como cerrado
  muelleBtn('compi').click(); await espera(40);
  const hb = hs0.find(h => h.tipo === 'cantidad_baja');
  await hastaHallazgo(hb, hs0);
  const nueva = Math.round(hb.referencia * 3);
  const cuerpo = await responderOferente('Revisamos: son bastantes más metros.', nueva);
  check(cuerpo?.criterio === 'precio' && cuerpo.cantidad_corregida === nueva, `la respuesta manda el criterio de Dell (${JSON.stringify(cuerpo)})`);
  const hs1 = await apiDirecta(`/licitaciones/${LE}/hallazgos`);
  const sucesor = hs1.find(h => h.oferente === hb.oferente && h.codigo === hb.codigo && h.id !== hb.id);
  check(!!sucesor && !hs1.some(h => h.id === hb.id), `la API cambió el hallazgo de id (${sucesor?.tipo})`);
  if (sucesor) {
    const dice = $('rResultado').textContent;
    check(h1() === F.frasesDe(sucesor, hs1).titular, `la escena sigue en el hallazgo nuevo («${h1()}»)`);
    check(dice.includes('el hallazgo sigue, ahora de otra forma') && !/se cierra|id_nuevo/.test(dice), `dice que sigue («${dice}»)`);
    check(!boton('Seguir →') && !!boton(F.frasesDe(sucesor, hs1).ok), 'no lo da por cerrado: quedan sus botones de decisión');
    check(prog() === pendTxt(hs1.filter(h => h.estado === 'pendiente').length) && hs1.length === hs0.length, `no se cuenta como cerrado («${prog()}»)`);
    check($('consultaP').textContent.includes('criterio precio'), 'el ranking de la respuesta es el del criterio de Dell');
    check(!E().textContent.includes('equilibrado'), 'no habla del criterio equilibrado');
  }
  boton('Cerrar')?.click(); await espera(30);

  // consulta y respuesta de una condición comercial (sin cifras que corregir)
  const he = hs1.find(h => h.tipo === 'exclusion');
  await hastaHallazgo(he, hs1);
  const c2 = await responderOferente('Confirmamos que los trámites TE1 van por cuenta del mandante.');
  check(c2?.criterio === 'precio' && c2.cantidad_corregida === undefined, 'respuesta de una exclusión: solo el texto y el criterio');
  check($('rResultado').textContent === `Anoté lo que respondió ${he.oferente_corto}. No trae una cifra nueva: el hallazgo queda como estaba.`, `Compi anota la respuesta («${$('rResultado').textContent}»)`);
  check(!$('rCantidad') && !$('rPrecio'), 'la exclusión no pide cifras');
  boton('Cerrar').click(); await espera(30);

  // decidir todo: cada tipo nuevo en su escena
  const vistos = new Set();
  for (let k = 0; k < 40 && prog() !== 'Todo revisado'; k++) {
    const hs = await apiDirecta(`/licitaciones/${LE}/hallazgos`);
    const h = await hasta(() => hs.find(x => x.estado === 'pendiente' && F.frasesDe(x, hs).titular === h1()), 5000, `pendiente a la vista («${h1()}»)`);
    if (NUEVOS.includes(h.tipo)) {
      const cs = Object.fromEntries((await apiDirecta(`/licitaciones/${LE}/consultas`)).map(c => [c.hallazgo_id, c]));
      enSuEscena(h, hs, `Eléctricas ${k + 1}`, cs); vistos.add(h.tipo);
    }
    const f = F.frasesDe(h, hs);
    boton(f.ok).click();
    await hasta(() => E().querySelector('.resp'), 4000, 'respuesta');
    if (h.tipo !== 'codigo_dudoso') check(E().querySelector('.resp').textContent === f.rok, `${h.tipo} responde «${f.rok}»`);
    const quien = P.integranteDe(h).id;
    check(muelleBtn(quien).querySelector('.gl').textContent === String(hs.filter(x => x.estado === 'pendiente' && x.id !== h.id && P.integranteDe(x).id === quien).length), `el muelle descuenta ${h.tipo}`);
    await hasta(() => h1() !== f.titular, 5000, 'avance');
  }
  check(NUEVOS.every(x => vistos.has(x)), `se vieron los cinco tipos (${[...vistos].join(', ')})`);
  await hasta(() => h1().startsWith('Con tu criterio'), 8000, 'Dell al final');

  // el registro de Archi: cada decisión en palabras, ninguna genérica
  $('quien').click();
  await hasta(() => $('regLista')?.querySelector('li'), 8000, 'registro');
  const reg = $('regLista').textContent;
  for (const [x, dice] of [['exclusion', 'deja fuera'], ['validez_corta', 'vence antes de lo necesario'], ['anticipo_alto', '% de anticipo'],
    ['plazo_mayor', 'pide más plazo que el del estudio'], ['iva_o_moneda', 'quedó en pesos netos']])
    check(reg.includes(dice), `el registro cuenta ${x} («…${dice}…»)`);
  check(!/un hallazgo de|Quedó registrado/.test(reg), 'el registro no tiene líneas genéricas');
  check(new RegExp(`[Ll]e pregunt(aste|ó) a ${he.oferente_corto} por `).test(reg) && reg.includes(`la respuesta de ${he.oferente_corto}`) && /la respuesta de .*: corrigió la cantidad a /.test(reg),
    'el registro cuenta las consultas y las respuestas');
  boton('Volver →').click(); await espera(40);

  // adjudicar, un cierre de contrato y «Repetir la llegada»: el registro cuenta que se borró el cierre
  await hasta(() => $('aQuien'), 8000, 'Dell para adjudicar');
  boton('Adjudicar').click();
  boton('Sí, adjudicar').click();   // adjudicar pide confirmación
  await hasta(() => boton('Ahora, ¿qué le pide el lote? →'), 8000, 'adjudicada');
  const adj = (await apiDirecta(`/licitaciones/${LE}`)).adjudicacion.oferente;
  const dd = n => String(n).padStart(2, '0'), d = new Date(Date.now() - 9 * 864e5);
  const ci = await apiDirecta(`/licitaciones/${LE}/cierre`, 'POST', { monto_final_clp: 150000000, fecha_termino: `${d.getFullYear()}-${dd(d.getMonth() + 1)}-${dd(d.getDate())}`, atraso_dias: 12, aumentos: [] });
  $('rep').click();
  await hasta(() => prog() === pendTxt(hs0.length), 20000, 'llegada tras repetir');
  const ev = (await apiDirecta(`/licitaciones/${LE}/auditoria`)).filter(e => e.accion === 'reiniciar').at(-1);
  check(ev?.despues?.borro_cierre === true && ev.despues.cierre_oferente === adj, `la API anotó que se borró el cierre (${JSON.stringify(ev?.despues)})`);
  $('quien').click();
  await hasta(() => $('regLista')?.querySelector('.fu') || /Todavía no hay nada/.test($('regT')?.textContent || ''), 8000, 'registro tras repetir');
  const corte = $('regLista').textContent;
  check(corte.includes(`el cierre del contrato con ${adj}`) && corte.includes(`(+${F.num(ci.aumento_obra_pct, 1)} %)`), `Archi cuenta que se borró el cierre («${corte.slice(Math.max(0, corte.indexOf('Lo último')), corte.indexOf('Lo último') + 200)}»)`);

  /* Sin API: frases que la demo no trae (sospecha de IVA, UF con IVA, validez, la línea del itemizado, cambio de id,
     el reinicio que borró un cierre). */
  function frases() {
    const sos = { id: 's', paso: '02', tipo: 'iva_o_moneda', oferente: 'Faradio Montajes', oferente_corto: 'Faradio', motivo: 'sospecha_iva',
      valor: 119000000, referencia: 100000000, delta_pct: 18.6, unidad: 'CLP', diferencia_clp: 19000000, fuente: { archivo: 'f.xlsx' }, fuentes: [] };
    const fs_ = F.frasesDe(sos, [sos]);
    check(fs_.titular === 'Creo que Faradio cotizó con IVA y no lo dice.' && fs_.detalle.includes(F.clp(100000000)) && fs_.detalle.includes('18,6 %') && fs_.ok === 'Sí, trae IVA',
      `frases: sospecha de IVA («${fs_.titular}» / «${fs_.detalle}»)`);
    check(P.integranteDe(sos).id === 'uni', 'frases: la sospecha de IVA es de Uni');
    const uf = { ...sos, motivo: 'normalizada', valor: 2692.53, referencia: 111939417, unidad: 'UF', diferencia_clp: null,
      moneda_iva: { moneda_original: 'UF', iva_original: 'incluido', uf_usada: { fecha: '2026-12-18', valor_clp: 41574.08 } } };
    const fu = F.frasesDe(uf, [uf]);
    check(fu.titular === 'Faradio cotizó en UF y con IVA: la llevé a pesos netos.' && fu.detalle.includes('2.692,53 UF con IVA') && fu.detalle.includes('18 de diciembre') && fu.detalle.includes('$41.574,08'),
      `frases: UF con IVA («${fu.titular}» / «${fu.detalle}»)`);
    const min = { id: 'v', paso: '04', tipo: 'validez_corta', oferente: 'Redes del Pacífico', oferente_corto: 'Redes', valor: 7, referencia: 15, unidad: 'DÍAS',
      fuentes: [{ texto: 'Validez de la oferta: dura 7 días, menos que el mínimo de 15' }], texto_original: 'Validez: 7 días' };
    check(F.frasesDe(min, [min]).titular === 'La oferta de Redes vale solo 7 días.' && F.frasesDe(min, [min]).detalle.startsWith('Tu empresa pide que dure al menos 15 días.'), 'frases: validez contra el mínimo de la empresa');
    const it = { id: 'i', paso: '03', tipo: 'codigo_dudoso', oferente: F.ITEMIZADO, oferente_corto: F.ITEMIZADO, codigo: 'NB-ALC-PVC-110', partida_nombre: 'Cañería PVC 110 mm',
      valor: 300, referencia: null, unidad: 'ML', texto_original: 'Tubo PVC 110', fuente: { archivo: 'it.csv', fila: 4 } };
    const fi = F.frasesDe(it, [it]);
    check(fi.titular === '«Tubo PVC 110» la tomé como cañería PVC 110 mm.' && !/oferente|cotiza/i.test(fi.detalle) && fi.consulta === false, `frases: línea del itemizado con candidato, sin consulta («${fi.detalle}»)`);
    const linea = F.registroLineas([{ fecha: '2026-12-19T10:00:00+00:00', accion: 'decidir_hallazgo', objetivo: 'i', antes: {}, despues: { estado: 'confirmada' }, autor: 'sin nombre' }], { hallazgos: [{ ...it, codigo: null, partida_nombre: null }] })[0].texto;
    check(linea === 'Se dejó fuera «Tubo PVC 110» de la comparación', `frases: registro de la línea sin partida («${linea}»)`);
    // cambio de id: no se cuenta como cerrado
    const baja = { id: 'b', tipo: 'cantidad_baja', oferente: 'Redes del Pacífico', oferente_corto: 'Redes', codigo: 'X', partida_nombre: 'Cañería PVC 110 mm', unidad: 'ML', valor: 100, referencia: 200, delta_pct: -50 };
    const alta = { ...baja, id: 'b2', tipo: 'cantidad_alta', valor: 600, delta_pct: 200 };
    const r = { consulta: { ultima_respuesta: { texto: 'Son 600', correccion: { cantidad: { corregida: 600 } } } }, hallazgo_despues: alta, cerrado: false,
      hallazgo_cambio_id: true, id_nuevo: 'b2', nota: 'Con la corrección, el hallazgo sigue abierto, ahora como cantidad_alta y con otro id (id_nuevo)',
      ranking: { preset: 'precio', antes: [{ oferente: baja.oferente, posicion: 2, ofertado: 1 }], despues: [{ oferente: baja.oferente, posicion: 1, ofertado: 1 }] } };
    const ro = F.respuestaOferente(r, baja);
    check(ro.dice.startsWith('Con 600 metros, el hallazgo sigue, ahora de otra forma: ') && !/se cierra|id_nuevo/.test(ro.dice) && ro.ranking.includes('criterio precio'), `frases: respuesta con cambio de id («${ro.dice}» / «${ro.ranking}»)`);
    check(F.respuestaOferente({ ...r, hallazgo_despues: null, cerrado: true, hallazgo_cambio_id: false, id_nuevo: null }, baja).dice.endsWith('Este hallazgo se cierra.'), 'frases: cerrado: true cierra');
    const reinicio = F.registroLineas([{ fecha: '2026-12-19T10:00:00+00:00', accion: 'reiniciar', objetivo: LIC, antes: { decisiones: 0, adjudicacion: 'Instala Sur', cotizaciones_subidas: 0 },
      despues: { decisiones: 0, adjudicacion: null, cotizaciones_subidas: 0, borro_cierre: true, cierre_oferente: 'Instala Sur', aumento_obra_pct: 15 }, autor: 'sin nombre' }])[0].texto;
    check(reinicio === 'Se repitió la llegada y se borró todo: la adjudicación a Instala Sur y el cierre del contrato con Instala Sur (+15 %)', `frases: reinicio con cierre («${reinicio}»)`);
    const contrato = fs.readFileSync(t.WEB + 'js/api.js', 'utf8').match(/consulta\/respuesta[\s\S]*?GET {2}\/licitaciones\/\{id\}\/consultas/)?.[0];
    check(!!contrato && !/equilibrado/.test(contrato.replace(/sin él, 'equilibrado'/, '')), 'el contrato de api.js ya no dice que el ranking de la respuesta es siempre «equilibrado»');
  }
}
