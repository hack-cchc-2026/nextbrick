/* El registro de quién decidió qué (Archi): lo esperado sale de GET …/auditoria pasado por frases.registroLineas. */
export const YO = 'José Ñuñez';
/* X-Autor viaja en UTF-8 dentro de una cabecera: lo que ve fetch son los bytes como latin-1. */
export const latin1 = x => String.fromCharCode(...new TextEncoder().encode(x));

export async function ayudantesRegistro(t) {
  const R = await t.modulo('registro');
  const regLineas = () => [...t.E().querySelectorAll('.reg li')].map(li => [li.querySelector('p').textContent, li.querySelector('small').textContent]);
  const eventos = async () => t.MOCK ? t.A.auditoria(t.LIC) : t.apiDirecta(`/licitaciones/${t.LIC}/auditoria`);
  const hallazgos = async () => t.MOCK ? t.A.getHallazgos(t.LIC) : t.apiDirecta(`/licitaciones/${t.LIC}/hallazgos`);
  /* Las líneas en palabras, de la más nueva a la más vieja, hasta el último reinicio (todo: también lo de antes). */
  async function esperadoRegistro(todo = false) {
    const ls = t.F.registroLineas(await eventos(), { hallazgos: await hallazgos(), yo: t.A.autor() });
    const k = todo ? -1 : ls.findIndex(l => l.reinicio);
    return { lineas: (k < 0 ? ls : ls.slice(0, k)).map(l => [l.texto + '.', [R.hora(l.fecha), l.quien].filter(Boolean).join(' · ')]), corte: k < 0 ? null : ls[k] };
  }
  const enRegistro = () => t.hasta(() => t.E().querySelector('#regLista') && !t.E().querySelector('#regLista .hace'), 4000, 'registro cargado');
  const sinTablas = msg => t.check(!t.E().querySelector('table, pre, select, dialog') && !/[{}]|"accion"|decidir_hallazgo/.test(t.E().querySelector('.dice').textContent), `${msg}: sin tablas, JSON ni controles nativos`);
  return { R, regLineas, eventos, esperadoRegistro, enRegistro, sinTablas };
}
