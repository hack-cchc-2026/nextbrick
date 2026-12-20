/* Archi se presenta en el tutorial (contrato en web/js/guia/LEEME.md).

   Archi recuerda al proveedor (paso 05). Tiene dos fuentes y dice solo la que se ve:
   - el cierre de los contratos de la empresa (aumentos de obra y atrasos), si los hay;
   - el historial de adjudicaciones cargado (en Lota, datos públicos de Mercado Público): cuántas se readjudicaron a
     otro proveedor. El dato no dice por qué, así que nunca se lee como un incumplimiento.
   En Lota no hay contratos con la empresa: ahí no se habla de aumentos de obra ni de atrasos.

   Con un pendiente suyo: dos globos (quién soy y de dónde lo saco; el caso de la pantalla con sus cifras y que decides
   tú). Sin pendiente: uno, desde su tarjeta de la ficha. */

const plural = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;

/* De dónde lo saco, según lo que trae el hallazgo (o, sin hallazgo, las dos fuentes posibles). */
function fuente(h, obra) {
  const contratos = (h?.contratos || []).length > 0, adj = (h?.adjudicaciones || []).length > 0;
  const publicas = 'adjudicaciones públicas de Mercado Público';
  if (contratos && adj) return `Lo saco del cierre de tus contratos y del historial de adjudicaciones que cargaste.`;
  if (contratos) return 'Lo saco del cierre de tus contratos anteriores: aumentos de obra y atrasos.';
  if (adj) return obra?.lota ? `Aquí lo saco del historial que cargaste: ${publicas}.` : 'Aquí lo saco del historial de adjudicaciones que cargaste.';
  return 'Lo saco del cierre de tus contratos y del historial de adjudicaciones que cargues.';
}

/* Qué hago, en una frase: «en otras compras» si lo que se ve son adjudicaciones; «en otras obras» si son contratos. */
function hace(h) {
  const donde = (h?.contratos || []).length ? 'en otras obras' : (h?.adjudicaciones || []).length ? 'en otras compras' : 'en otras obras y compras';
  return `Antes de que elijas, reviso cómo le fue a cada oferente ${donde}.`;
}

/* El motivo de las readjudicaciones: la API lo deja entre paréntesis al final del resumen. */
function motivo(h) {
  const m = String(h?.resumen_readjudicaciones || '').match(/\(([^)]+)\)\s*\.?$/)?.[1] || '';
  return !m || /no est[aá] en el dato/i.test(m) ? 'El dato público no dice por qué' : `El dato dice «${m}»`;
}

/* El caso de la pantalla, con sus cifras. */
function caso(h, u) {
  const of = u.oferenteDe(h);
  const cs = h.contratos || [], N = cs.length;
  const a = cs.filter(c => c.aumento_pct > 0).length, t = cs.filter(c => c.atraso_dias > 0).length;
  const { n, k } = u.readjudicadas(h);
  const decides = () => u.rv.abierto() ? 'Tú decides si lo tomas en cuenta.' : 'Esto ya lo decidiste tú.';
  if (N) {
    const de = x => N === 1 ? 'en su único contrato contigo' : `en ${x} de sus ${N} contratos contigo`;
    const base = a ? `${of} cobró aumentos de obra ${de(a)}`
      : t ? `${of} se atrasó ${de(t)}`
      : `${of} cerró ${N === 1 ? 'su único contrato' : `sus ${N} contratos`} contigo sin aumentos ni atrasos`;
    const mas = k ? `, y ${k} de sus ${n} adjudicaciones públicas se ${k === 1 ? 'readjudicó' : 'readjudicaron'} a otro proveedor` : '';
    return a || t || k ? `${base}${mas}. Eso no descarta su oferta. ${decides()}`
      : `${base}. Nada en su historial cambia la lectura de su oferta. ${decides()}`;
  }
  if (n && k) return `${of} tiene ${plural(n, 'adjudicación', 'adjudicaciones')} y ${k} se ${k === 1 ? 'readjudicó' : 'readjudicaron'} `
    + `a otro proveedor. ${motivo(h)}, así que no lo leo como un incumplimiento. ${decides()}`;
  if (n) return `${of} tiene ${plural(n, 'adjudicación', 'adjudicaciones')} y ${n === 1 ? 'no se readjudicó' : 'ninguna se readjudicó'} `
    + `a otro proveedor. Nada en su historial cambia la lectura de su oferta. ${decides()}`;
  return `${of} no tiene contratos anteriores contigo ni adjudicaciones en el historial. No tengo con qué compararla. ${decides()}`;
}

export default {
  id: 'archi',
  pasos: ({ pag, h, obra, util: u }) => {
    if (pag !== 'pendiente' || !h) {
      /* Sin pendiente: se presenta desde su tarjeta de la ficha. */
      return [{
        titulo: 'Recuerdo a cada proveedor.',
        texto: () => {
          const nada = /^nada pendiente/i.test(u.txt(u.$('#inicio #ap-archi .fi-nada')));
          const como = obra?.lota ? { adjudicaciones: [{}] } : null;   // en Lota, su fuente es Mercado Público
          return `Hola, soy Archi. ${hace(como)} ${fuente(como, obra)}${nada ? ` En esta ${obra?.material ? 'compra' : 'obra'} no tengo nada pendiente.` : ''}`;
        },
        buscar: () => [u.$('#inicio #ap-archi')]
      }];
    }
    return [{
      titulo: 'Recuerdo a cada proveedor.',
      texto: `Hola, soy Archi. ${hace(h)} ${fuente(h, obra)}`,
      /* El historial que se ve y la línea «De dónde lo saqué». */
      buscar: () => u.suyo('archi') ? u.$$('#inicio .rv-main :is(.rv-ev, .fm-de)') : [u.$('#inicio .rv-lado')]
    }, {
      titulo: 'Esto encontré en su historial.',
      texto: () => caso(h, u),
      /* El hallazgo con sus cifras: lo que se decide en esta página. */
      buscar: () => u.suyo('archi') ? u.$$('#inicio .rv-main :is(.fm-cod, h1, .rv-det)') : [u.$('#inicio .rv-lado')]
    }];
  }
};
