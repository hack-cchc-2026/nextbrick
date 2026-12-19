/* El cierre del contrato con Archi (paso 11): sin adjudicar no se ofrece; se adjudica a Sanitaria Cordillera desde Dell
   y se entra por el panel de Archi; validaciones del formulario (monto, fecha día-mes-año, atraso, aumentos que se agregan
   y quitan); 400 real (una partida que no es del contrato) y 400 de fecha simulado; el ejemplo (+15 %, 20 días) con la
   ficha que pasa de limpia a hallazgo y lo que suma Billi; el cierre guardado al volver a abrir; corregirlo; el registro;
   «Repetir la llegada» lo borra; 409 real si la licitación deja de estar adjudicada. En modo ejemplo: el formulario y el
   aviso de que necesita la API. */
import { YO, latin1, ayudantesRegistro } from '../lib/registro.mjs';

export default async function cierre(t) {
  const { check, hasta, espera, $, E, h1, boton, muelleBtn, fondo, MOCK, LIC, apiDirecta, pedidos, autores, aria, opcionesDe, elegirClic, valorDe } = t;
  const CIERRE = new RegExp(`^POST /api/estudio/licitaciones/${LIC}/cierre$`);
  t.esperables(/En modo ejemplo no se puede cerrar|NB-NO-ESTA-000|no puede ser futura|ya no está adjudicada|no está adjudicada|cierre respondió|Hubo demasiados pedidos seguidos|Algo falló de este lado|El archivo pesa demasiado|No pude hacerlo|No encontré lo que buscaba/);
  await t.arrancar({ autor: YO });
  const { F, P, esperado } = t;
  const { R, regLineas, esperadoRegistro, enRegistro, sinTablas } = await ayudantesRegistro(t);
  const HS = structuredClone(esperado.hallazgos);
  await t.llegar(HS);

  const ADJ = 'Sanitaria Cordillera';
  const dd = n => String(n).padStart(2, '0');
  const campoFecha = d => `${dd(d.getDate())}-${dd(d.getMonth() + 1)}-${d.getFullYear()}`;
  const FECHA = campoFecha(new Date(Date.now() - 9 * 864e5)), FUTURA = campoFecha(new Date(Date.now() + 2 * 864e5));
  const RUTA_CIERRE = `/api/estudio/licitaciones/${LIC}/cierre`;
  const escribir = (id, v) => t.escribir(id, v);
  const soltarCampo = id => $(id).dispatchEvent(new t.w.Event('change', { bubbles: true }));
  const enviarK = () => E().querySelector('#kForm [type=submit]').click();
  const avisoK = () => E().querySelector('#kForm .aviso')?.textContent || '';
  const postsCierre = () => pedidos.filter(p => p === `POST ${RUTA_CIERRE}`).length;
  const parrafos = () => [...E().querySelectorAll('.dice > p')].map(p => p.textContent);
  const sinNativos = msg => check(!E().querySelector('select, dialog, textarea, input:not([type=text]):not([type=file]), [style*=sticky]'), `${msg}: sin <select>, <dialog>, fecha o número nativos ni sticky`);

  async function adjudicarDesdeDell(oferente) {
    muelleBtn('dell').click();
    await hasta(() => $('aQuien'), 4000, 'Dell para adjudicar');
    elegirClic('aQuien', oferente);
    boton('Adjudicar').click();
    boton('Sí, adjudicar').click();   // adjudicar pide confirmación
    await hasta(() => E().querySelector('.resp'), 4000, `adjudicada a ${oferente}`);
  }

  /* Formulario de cierre recién abierto (vacío): validaciones, sin pedir nada a la API. Deja escrito el ejemplo (+15 %, 20 días). */
  async function validacionesCierre(cot, M) {
    const n0 = postsCierre();
    const ins = [...E().querySelectorAll('#kForm input')];
    check(ins.length === 5 && $('kPpc') && ins.every(i => i.type === 'text'), `campos propios de texto, con el PPC opcional (${ins.map(i => i.type).join(',')})`);
    check(['kMonto', 'kFecha', 'kAtraso', 'kPpc'].every(id => $(id).getAttribute('inputmode') === 'numeric'), 'monto, fecha, atraso y PPC con teclado numérico');
    check(E().querySelector('label[for=kPpc]')?.textContent === 'De lo que prometía hacer cada semana, ¿cuánto cumplía? (opcional)' && /0 a 100 %/.test($('kPpc').closest('.campo').textContent) && $('kPpc').value === '', `PPC: la pregunta, en blanco («${E().querySelector('label[for=kPpc]')?.textContent}»)`);
    check($('kAtraso').closest('.campo').nextElementSibling === $('kPpc').closest('.campo'), 'el PPC va después de los días de atraso');
    sinNativos('formulario de cierre');
    check($('kMonto-n').textContent === `Adjudicaste ${F.clp(cot.neto_ofertado)}. En pesos, con los aumentos incluidos.`, `el monto adjudicado a la vista: «${$('kMonto-n').textContent}»`);
    check($('kForm').lastElementChild.matches('.acc') && $('kForm').lastElementChild.firstElementChild.type === 'submit' && boton('Volver sin cerrar'), 'las acciones van al final del formulario');
    check(t.w.document.activeElement === $('kMonto'), 'el foco parte en el monto');
    check(E().querySelectorAll('.aum').length === 0 && !!boton('＋ Agregar un aumento'), 'parte sin aumentos, con «＋ Agregar un aumento»');
    enviarK();
    check(avisoK() === 'Escribe cuánto se pagó en total al terminar la obra.' && t.w.document.activeElement === $('kMonto') && $('kMonto').getAttribute('aria-invalid') === 'true', `sin monto: «${avisoK()}», con el foco en el monto`);
    escribir('kMonto', 'mucho');
    check(!E().querySelector('#kForm .aviso') && !$('kMonto').hasAttribute('aria-invalid'), 'al escribir se quita el aviso');
    enviarK();
    check(avisoK().startsWith('Escribe el monto en pesos, solo con números'), `monto con letras: «${avisoK()}»`);
    escribir('kMonto', String(M));
    check($('kMontoDif').textContent === `${F.clp(M - cot.neto_ofertado)} más que lo adjudicado: +15 %.`, `diferencia mientras se escribe: «${$('kMontoDif').textContent}»`);
    soltarCampo('kMonto');
    check($('kMonto').value === F.num(M, 0), `al salir, el monto queda con sus puntos (${$('kMonto').value})`);
    enviarK();
    check(avisoK() === 'Escribe el día en que terminó la obra.' && t.w.document.activeElement === $('kFecha'), 'sin fecha: aviso y foco en la fecha');
    escribir('kFecha', '31-02-2026'); enviarK();
    check(avisoK() === 'Escribe la fecha como día-mes-año, por ejemplo 30-11-2026.', `fecha que no existe: «${avisoK()}»`);
    escribir('kFecha', FUTURA); enviarK();
    check(avisoK().startsWith('La obra no puede haber terminado después de hoy'), `fecha futura: «${avisoK()}»`);
    escribir('kFecha', FECHA); enviarK();
    check(avisoK() === 'Escribe los días de atraso: 0 si terminó a tiempo.' && t.w.document.activeElement === $('kAtraso'), 'sin atraso: aviso y foco');
    escribir('kAtraso', '2,5'); enviarK();
    check(avisoK() === 'Escribe los días de atraso con números, sin decimales.', `atraso con decimales: «${avisoK()}»`);
    escribir('kAtraso', '20');
    escribir('kPpc', 'mucho'); enviarK();
    check(avisoK() === 'Escribe un número de 0 a 100, por ejemplo 85. Si no lo sabes, déjalo en blanco.' && t.w.document.activeElement === $('kPpc') && $('kPpc').getAttribute('aria-invalid') === 'true', `PPC con letras: «${avisoK()}», con el foco ahí`);
    escribir('kPpc', '150'); enviarK();
    check(avisoK() === 'Escribe un número de 0 a 100, por ejemplo 85. Si no lo sabes, déjalo en blanco.' && t.w.document.activeElement === $('kPpc'), `PPC fuera de rango: «${avisoK()}»`);
    escribir('kPpc', '');   // opcional: en blanco se puede cerrar
    check(!E().querySelector('#kForm .aviso') && !$('kPpc').hasAttribute('aria-invalid'), 'al escribir en el PPC se quita su aviso');
    boton('＋ Agregar un aumento').click();
    check(E().querySelectorAll('.aum').length === 1 && t.w.document.activeElement === $('kA0Descripcion'), 'agregar un aumento: aparece uno y el foco va a «Qué se agregó»');
    check($('kMonto').value === F.num(M, 0) && $('kFecha').value === FECHA && $('kAtraso').value === '20', 'agregar un aumento no borra lo escrito');
    check(E().querySelector('.aum').getAttribute('role') === 'group' && E().querySelector('.aum b').textContent === 'Aumento 1', 'cada aumento es un grupo con su nombre');
    escribir('kA0Monto', '5000'); enviarK();
    check(avisoK() === 'En el aumento 1, cuéntame qué se agregó.' && t.w.document.activeElement === $('kA0Descripcion'), `aumento a medias: «${avisoK()}»`);
    escribir('kA0Descripcion', 'Más cañería de 110'); enviarK();
    check(avisoK() === 'En el aumento 1, cuéntame por qué se pagó.' && t.w.document.activeElement === $('kA0Motivo'), `aumento sin motivo: «${avisoK()}»`);
    escribir('kA0Motivo', 'La cubicación del estudio quedó corta');
    escribir('kA0Monto', String(M - cot.neto_ofertado)); soltarCampo('kA0Monto');
    boton('＋ Agregar un aumento').click();
    check(E().querySelectorAll('.aum').length === 2 && t.w.document.activeElement === $('kA1Descripcion'), 'la lista crece de a uno');
    E().querySelectorAll('[data-accion=cierre-quitar]')[1].click();
    check(E().querySelectorAll('.aum').length === 1 && t.w.document.activeElement === $('kAgregar') && $('kA0Descripcion').value === 'Más cañería de 110', 'quitar el segundo deja el primero y el foco en «＋ Agregar»');
    check(postsCierre() === n0, 'las validaciones no piden nada a la API');
  }

  async function flujoCierre() {
    const cot = esperado.lic.cotizaciones.find(c => c.oferente === ADJ), CORTO = cot.oferente_corto, M = Math.round(cot.neto_ofertado * 1.15);
    // sin adjudicar no se ofrece
    muelleBtn('dell').click();
    await hasta(() => $('aQuien'), 4000, 'Dell sin adjudicar');
    check(!E().querySelector('[data-accion=cierre]'), 'sin adjudicar: Dell no ofrece cerrar el contrato');
    muelleBtn('archi').click(); await espera(30);
    boton('¿De dónde saca esto Archi?').click();
    check(!$('como').hidden && !E().querySelector('[data-accion=cierre]'), 'sin adjudicar: el panel de Archi no ofrece cerrar el contrato');
    await adjudicarDesdeDell(ADJ);
    const cady = boton('Ahora, ¿qué le pide el lote? →'), enlace = boton('Cerrar el contrato');
    check(!!enlace && enlace.closest('.acc') === cady.closest('.acc') && enlace.previousElementSibling === cady && enlace.classList.contains('saltar'), 'Dell: «Cerrar el contrato» discreto, después de «Ahora, ¿qué le pide el lote? →»');
    // desde el panel de Archi
    muelleBtn('archi').click(); await espera(30);
    const desde = h1();
    boton('¿De dónde saca esto Archi?').click();
    const enPanel = $('como').querySelector('[data-accion=cierre]');
    check(enPanel?.textContent === 'Cerrar el contrato' && $('como').textContent.includes(`Anoto cómo terminó con ${CORTO}`), 'panel de Archi: «Cerrar el contrato» con el adjudicado');
    enPanel.click();
    check(h1() === 'Déjame ver si ya anoté cómo terminó.' && $('sumar').hidden, 'mientras busca el cierre guardado, Archi lo dice');
    await hasta(() => $('kForm'), 4000, 'formulario de cierre');
    check(h1() === `Cuéntame cómo terminó la obra con ${CORTO}.` && E().querySelector('.cod').textContent === `Cierre del contrato · ${ADJ}`, `cierre: «${h1()}»`);
    check(E().querySelector('.lado .nom')?.textContent === 'Archi' && fondo() === P.integrante('archi').fondo && muelleBtn('archi').getAttribute('aria-current') === 'true', 'el cierre lo cuenta Archi, con su color y marcado en el muelle');
    if (!MOCK) check(pedidos.includes(`GET ${RUTA_CIERRE}`) && pedidos.includes(`GET /api/estudio/licitaciones/${LIC}/presupuesto`), 'pide el cierre guardado (404) y las partidas del contrato');
    await validacionesCierre(cot, M);
    if (MOCK) {
      check(!$('kA0Partida'), 'mock: sin partidas, no pregunta la partida');
      enviarK();
      await hasta(() => avisoK(), 3000, 'aviso del modo ejemplo');
      check(avisoK() === 'En modo ejemplo no se puede cerrar el contrato: para eso hace falta la versión conectada.', `mock: «${avisoK()}»`);
      check($('kMonto').value === F.num(M, 0) && $('kA0Descripcion').value === 'Más cañería de 110' && t.w.document.activeElement === E().querySelector('#kForm [type=submit]'), 'mock: el formulario conserva lo escrito y el foco vuelve a «Guardar»');
      boton('Volver sin cerrar').click(); await espera(30);
      check(h1() === desde, `«Volver sin cerrar» regresa a donde estaba («${h1().slice(0, 40)}»)`);
      $('rep').click();
      await t.llegar(HS);
      muelleBtn('dell').click(); await hasta(() => $('aQuien'), 4000, 'Dell tras repetir (mock)');
      check(!E().querySelector('[data-accion=cierre]'), 'tras repetir, Dell ya no ofrece cerrar el contrato');
      return;
    }
    // la partida, con el selector propio sobre las partidas con precio del adjudicado
    const pres = await apiDirecta(`/licitaciones/${LIC}/presupuesto`);
    const codigos = pres.partidas.filter(p => p.oferentes.some(o => o.oferente === ADJ && o.estado === 'partida')).map(p => p.codigo);
    aria('kA0Partida', '¿De qué partida? (opcional)', ['', ...codigos], '', 'partida del aumento');
    // 400 real: una partida que no es del contrato (como si la lista estuviera vieja)
    opcionesDe('kA0Partida').at(-1).dataset.valor = 'NB-NO-ESTA-000';
    elegirClic('kA0Partida', 'NB-NO-ESTA-000');
    enviarK();
    check(h1() === `Anotando cómo terminó la obra con ${CORTO}…` && muelleBtn('dell').disabled && $('rep').disabled, 'mientras guarda: Archi lo dice y no se puede repetir la llegada');
    await hasta(() => avisoK(), 4000, '400 real');
    check(t.ultima(CIERRE)?.status === 400 && avisoK() === t.ultima(CIERRE).cuerpo.detail && avisoK().includes('NB-NO-ESTA-000'), `400 real: el detail de la API en la misma escena («${avisoK().slice(0, 70)}…»)`);
    check($('kMonto').value === F.num(M, 0) && $('kA0Descripcion').value === 'Más cañería de 110' && t.w.document.activeElement === E().querySelector('#kForm [type=submit]'), 'tras el 400, el formulario conserva lo escrito');
    // 400 por la fecha (depende del día en Chile: simulado) va al campo de la fecha
    t.falla(CIERRE, { status: 400, cuerpo: { detail: `La fecha de término (2026-12-20) no puede ser futura.` } });
    enviarK();
    await hasta(() => avisoK(), 4000, '400 de fecha');
    check($('k-fecha-aviso')?.textContent === 'La fecha de término (2026-12-20) no puede ser futura.' && t.w.document.activeElement === $('kFecha'), '400 de fecha: el aviso va en la fecha, con el foco ahí');
    // el ejemplo: Cordillera +15 % y 20 días, con el aumento en la cañería de 110
    elegirClic('kA0Partida', 'NB-ALC-PVC-110');
    enviarK();
    await hasta(() => E().querySelector('.dice h2'), 8000, 'resultado del cierre');
    const r = t.ultima(CIERRE).cuerpo, f = F.cierreTxt(r, CORTO);
    check(t.ultima(CIERRE).status === 200 && r.aumento_obra_pct === 15 && r.cierre.atraso_dias === 20 && r.cierre.monto_final_clp === M, `la API registró el ejemplo (+${r.aumento_obra_pct} %, ${r.cierre.atraso_dias} días)`);
    check(r.cierre.aumentos.length === 1 && r.cierre.aumentos[0].partida_codigo === 'NB-ALC-PVC-110' && r.cierre.aumentos[0].monto_clp === M - cot.neto_ofertado, 'el aumento va con su partida y monto');
    check(r.cierre.fecha_termino === FECHA.split('-').reverse().join('-') && r.cierre.nota === null, `fecha en ISO (${r.cierre.fecha_termino}) y sin nota`);
    check(t.ultima(CIERRE).enviado.ppc === null && r.cierre.ppc === null && f.ppc === '' && !parrafos().some(x => x.includes('cada semana')), 'PPC en blanco: va null y el resultado no lo cuenta');
    check(!r.ficha_antes.destaca && r.ficha_despues.destaca, 'el ejemplo: la ficha de Cordillera pasa de limpia a hallazgo');
    check(h1() === f.titular && h1() === `La obra con ${CORTO} terminó un 15 % sobre lo adjudicado y con 20 días de atraso.`, `titular: «${h1()}»`);
    const ps = parrafos();
    check(ps[0] === f.detalle && f.detalle === `Adjudicaste ${F.clp(cot.neto_ofertado)} y se pagaron ${F.clp(M)}. El aumento que me contaste es de ${F.clp(M - cot.neto_ofertado)}: más cañería de 110 (la cubicación del estudio quedó corta).`, `detalle: «${ps[0]}»`);
    check(ps.includes(f.ficha) && f.ficha === `${CORTO} pasa de ficha limpia a tener historia: 1 de 4 contratos con aumento de obra y 20 días de atraso en total.`, `ficha antes → después: «${f.ficha}»`);
    check(ps.includes('En la próxima licitación donde cotice, te lo muestro como hallazgo antes de que adjudiques.'), 'dice que pasa a ser hallazgo');
    check(ps.includes(f.pondera) && /^Dell le baja el puntaje: de 100 a \d+ en aumentos de obra y de 100 a \d+ en plazos, sobre 100\.$/.test(f.pondera), `lo que pondera Dell: «${f.pondera}»`);
    check(ps.includes(f.billi) && f.billi.startsWith(`Suma a su memoria los ${r.precios_agregados.length} precios que pagaste en esta obra, en UF del `) && r.precios_agregados.length === codigos.length, `Billi: «${f.billi}»`);
    check([...E().querySelectorAll('.dice h2')].map(h => h.textContent).join('|').startsWith(`Lo que recuerdo de ${CORTO}|Lo que guarda Billi`), 'secciones en palabras de Archi y Billi');
    check(!E().querySelector('.pesos') || !E().querySelector('.pesos').textContent.includes('Lo anoté'), 'recién anotado: no dice «Lo anoté…»');
    sinTablas('resultado del cierre');
    const accK = E().querySelector('.dice').lastElementChild;
    check(accK.matches('.acc') && accK.contains(boton('Volver →')) && accK.contains(boton('Corregir el cierre')), 'resultado: «Volver →» y «Corregir el cierre» al final');
    check(autores.find(a => a[0] === `POST ${RUTA_CIERRE}`)?.[1] === latin1(YO) && r.cierre.autor === YO, 'POST …/cierre lleva X-Autor y queda a tu nombre');
    // en la API: guardado, en el histórico, y la ficha de Cordillera ya es hallazgo
    const g = await apiDirecta(`/licitaciones/${LIC}/cierre`), hist = await apiDirecta('/historico');
    check(g.cierre.monto_final_clp === M && hist.cierres.n === 1 && hist.cierres.precios === r.precios_agregados.length, `GET …/cierre y /historico lo tienen (${hist.cierres.n} cierre, ${hist.cierres.precios} precios)`);
    // la ficha con historia se muestra en la próxima licitación donde cotice: en esta no aparece como hallazgo nuevo
    check(!(await apiDirecta(`/licitaciones/${LIC}/hallazgos`)).some(h => h.tipo === 'ficha_proveedor' && h.oferente === ADJ), 'en esta licitación la API no suma la ficha de Cordillera como hallazgo (se ve en la próxima)');
    // el cierre ya existente: al volver a abrirlo, lo guardado en vez del formulario
    boton('Volver →').click(); await espera(30);
    check(h1() === desde, '«Volver →» regresa a donde estaba');
    muelleBtn('dell').click();
    await hasta(() => boton('Cerrar el contrato'), 4000, 'Dell adjudicada');
    const nGet = pedidos.filter(p => p === `GET ${RUTA_CIERRE}`).length;
    boton('Cerrar el contrato').click();
    await hasta(() => E().querySelector('.dice h2'), 4000, 'cierre guardado');
    const fg = F.cierreTxt(g, CORTO);
    check(pedidos.filter(p => p === `GET ${RUTA_CIERRE}`).length === nGet + 1 && !$('kForm') && h1() === fg.titular, 'ya cerrado: muestra lo guardado en vez del formulario');
    check(parrafos().includes(fg.ficha) && E().querySelector('.pesos')?.textContent === `Lo anoté ${R.cuando(g.cierre.registrado_en)}, a nombre de ${YO}.`, `guardado: «${E().querySelector('.pesos')?.textContent}»`);
    // corregirlo: el formulario con lo guardado; cerrar de nuevo reemplaza
    boton('Corregir el cierre').click();
    check($('kMonto').value === F.num(M, 0) && $('kFecha').value === FECHA && $('kAtraso').value === '20' && $('kA0Descripcion').value === 'Más cañería de 110'
      && $('kA0Monto').value === F.num(M - cot.neto_ofertado, 0) && valorDe('kA0Partida') === 'NB-ALC-PVC-110' && t.w.document.activeElement === $('kMonto'), 'Corregir: el formulario con lo guardado');
    check($('kPpc').value === '', 'Corregir: el PPC sigue en blanco');
    escribir('kAtraso', '25');
    escribir('kPpc', '72,5 %');
    escribir('kNota', 'Cordillera pidió <b>más plazo</b> por lluvia');
    enviarK();
    await hasta(() => E().querySelector('.dice h2') && t.ultima(CIERRE)?.cuerpo?.cierre?.atraso_dias === 25, 6000, 'cierre corregido');
    const r2 = t.ultima(CIERRE).cuerpo, f2 = F.cierreTxt(r2, CORTO);
    check(r2.cierre.reemplaza_cierre_previo === true && E().querySelector('.pesos')?.textContent === 'Reemplacé el cierre que tenía anotado.', 'corregido: reemplaza el anterior y lo dice');
    check(h1() === f2.titular && h1().endsWith('con 25 días de atraso.') && parrafos().includes(f2.ficha), `corregido: «${h1()}»`);
    check(parrafos().includes('Tu nota: «Cordillera pidió <b>más plazo</b> por lluvia».') && !E().querySelector('.dice b'), 'la nota se muestra literal');
    check(r2.cierre.ppc === 72.5 && t.ultima(CIERRE).enviado.ppc === 72.5, `PPC «72,5 %» enviado como 72.5 (escala 0–100 de la API): ${r2.cierre.ppc}`);
    check(f2.ppc === 'De lo que prometía hacer cada semana, cumplía el 72,5 %: lo anoto en su historial.' && parrafos().indexOf(f2.ppc) === parrafos().indexOf(f2.ficha) + 1, `el resultado cuenta el PPC, junto a lo que recuerda del proveedor: «${f2.ppc}»`);
    boton('Corregir el cierre').click();
    check($('kPpc').value === '72,5', `Corregir: el PPC guardado vuelve al formulario (${$('kPpc').value})`);
    boton('Volver sin cerrar').click(); await espera(30);
    // el registro: el cierre y su corrección, en palabras
    $('quien').click();
    await enRegistro();
    const { lineas } = await esperadoRegistro(), vistas = regLineas();
    check(JSON.stringify(vistas) === JSON.stringify(lineas), `registro: las líneas son las de la API en palabras (${vistas.length})`);
    check(vistas[0]?.[0] === `Corregiste el cierre del contrato con ${ADJ}: +15 % y 25 días de atraso.` && vistas[1]?.[0] === `Cerraste el contrato con ${ADJ}: +15 % y 20 días de atraso.` && vistas[0][1].endsWith('· tú'), `registro: «${vistas[0]?.[0]}» / «${vistas[1]?.[0]}»`);
    boton('Volver →').click(); await espera(30);
    // repetir la llegada borra el cierre
    $('rep').click();
    await t.llegar(HS);
    check(await apiDirecta(`/licitaciones/${LIC}/cierre`).then(() => false, e => /404/.test(e.message)), 'Repetir la llegada borra el cierre (GET …/cierre da 404)');
    check((await apiDirecta('/historico')).cierres.n === 0 && !(await apiDirecta(`/licitaciones/${LIC}/hallazgos`)).some(h => h.oferente === ADJ && h.tipo === 'ficha_proveedor'), 'y lo que sumó al histórico y a la ficha');
    muelleBtn('dell').click(); await hasta(() => $('aQuien'), 4000, 'Dell tras repetir');
    check(!E().querySelector('[data-accion=cierre]'), 'tras repetir, Dell ya no ofrece cerrar el contrato');
    // 409 real: la licitación deja de estar adjudicada mientras el formulario está abierto (otra ventana)
    await adjudicarDesdeDell(ADJ);
    boton('Cerrar el contrato').click();
    await hasta(() => $('kForm'), 4000, 'formulario de cierre (409)');
    check($('kMonto').value === '' && E().querySelectorAll('.aum').length === 0, 'tras repetir, el formulario parte vacío');
    escribir('kMonto', String(M)); escribir('kFecha', FECHA); escribir('kAtraso', '0');
    await apiDirecta(`/licitaciones/${LIC}/reiniciar`, 'POST');
    enviarK();
    await hasta(() => avisoK(), 4000, '409 real');
    check(t.ultima(CIERRE).status === 409 && avisoK() === 'La licitación ya no está adjudicada (quizás se repitió la llegada en otra ventana). Vuelve a adjudicarla antes de cerrar el contrato.', `409 real: «${avisoK()}»`);
    $('rep').click();
    await t.llegar(HS);
  }
  await flujoCierre();
}
