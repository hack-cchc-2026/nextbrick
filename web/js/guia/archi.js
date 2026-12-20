/* Archi se presenta en el tutorial (contrato en web/js/guia/LEEME.md).

   Archi recuerda al proveedor (paso 05). Tiene dos fuentes y dice solo la que se ve:
   - el cierre de los contratos de la empresa (aumentos de obra y atrasos), si los hay;
   - el historial de adjudicaciones cargado (en Lota, datos públicos de Mercado Público): cuántas se readjudicaron a
     otro proveedor. El dato no dice por qué, así que nunca se lee como un incumplimiento.
   En Lota no hay contratos con la empresa: ahí no se habla de aumentos de obra ni de atrasos.

   Un solo globo: «Hola, soy Archi.», qué hago y de dónde lo saco, el caso de la pantalla con sus cifras y que decides
   tú. Sin pendiente, desde su tarjeta de la ficha. */

const plural = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;

/* Qué hago y de dónde lo saco, en una frase, según lo que trae el hallazgo (o, sin hallazgo, la obra). */
function hace(h, obra) {
  const contratos = (h?.contratos || []).length > 0, adj = (h?.adjudicaciones || []).length > 0;
  const base = 'Hola, soy Archi. Reviso cómo le fue a cada oferente';
  if (contratos && adj) return `${base}, con el cierre de tus contratos y las adjudicaciones que cargaste.`;
  if (contratos) return `${base} en otras obras, con el cierre de tus contratos: aumentos de obra y atrasos.`;
  if (adj) return obra?.lota ? `${base} en otras compras, con las adjudicaciones públicas de Mercado Público.`
    : `${base} en otras compras, con el historial de adjudicaciones que cargaste.`;
  return `${base} en otras obras y compras, con el cierre de tus contratos y las adjudicaciones que cargues.`;
}

/* El motivo de las readjudicaciones: la API lo deja entre paréntesis al final del resumen. */
function motivo(h) {
  const m = String(h?.resumen_readjudicaciones || '').match(/\(([^)]+)\)\s*\.?$/)?.[1] || '';
  return !m || /no est[aá] en el dato/i.test(m) ? 'el dato no dice por qué' : `el dato dice «${m}»`;
}

/* El caso de la pantalla, con sus cifras. */
function caso(h, u) {
  const of = u.oferenteDe(h);
  const cs = h.contratos || [], N = cs.length;
  const a = cs.filter(c => c.aumento_pct > 0).length, t = cs.filter(c => c.atraso_dias > 0).length;
  const { n, k } = u.readjudicadas(h);
  const decides = u.rv.abierto() ? 'Tú decides si lo tomas en cuenta.' : 'Esto ya lo decidiste tú.';
  const readj = k === 1 ? 'se readjudicó' : 'se readjudicaron';
  if (N) {
    const de = x => N === 1 ? 'en su único contrato contigo' : `en ${x} de sus ${N} contratos contigo`;
    const base = a ? `${of} cobró aumentos de obra ${de(a)}`
      : t ? `${of} se atrasó ${de(t)}`
      : `${of} cerró ${N === 1 ? 'su único contrato' : `sus ${N} contratos`} contigo sin aumentos ni atrasos`;
    const mas = k ? `, y ${k} de sus ${n} adjudicaciones ${readj} a otro proveedor` : '';
    const largo = `${base}${mas}. Eso no descarta su oferta. ${decides}`;
    return !(a || t || k) ? `${base}. ${decides}` : largo.length <= 170 ? largo : `${base}${mas}. ${decides}`;
  }
  if (n && k) return `${of} tiene ${n} y ${k} ${readj} a otro proveedor; ${motivo(h)}. ${decides}`;
  if (n) return `${of} tiene ${plural(n, 'adjudicación', 'adjudicaciones')} y ${n === 1 ? 'no se readjudicó' : 'ninguna se readjudicó'} a otro proveedor. ${decides}`;
  return `${of} no tiene contratos anteriores contigo ni adjudicaciones en el historial: no tengo con qué compararla. ${decides}`;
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
          return `${hace(como, obra)}${nada ? ` En esta ${obra?.material ? 'compra' : 'obra'} no tengo nada pendiente.` : ''}`;
        },
        buscar: () => [u.$('#inicio #ap-archi')]
      }];
    }
    return [{
      titulo: 'Recuerdo a cada proveedor.',
      texto: () => u.suyo('archi') ? `${hace(h, obra)} ${caso(h, u)}`
        : `${hace(h, obra)} Lo que encontré yo está en mi tarjeta de la ficha de la obra.`,
      /* El hallazgo con sus cifras: lo que se decide en esta página. */
      buscar: () => u.suyo('archi') ? u.$$('#inicio .rv-main :is(.fm-cod, h1, .rv-det)') : [u.$('#inicio .rv-lado')]
    }];
  }
};
