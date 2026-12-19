/* Teléfono y ventanas chicas: lo que jsdom puede ver sin layout. La zona de archivo de subir.js con el texto de mouse
   («Suelta aquí…») y el de dedo («Toca aquí…»), y con archivo solo su nombre; y las reglas de css/app.css: la columna
   nunca más ancha que la pantalla, bajo 760 px el integrante en una fila y su panel debajo, el monto de Dell, el plano
   de Cady de lado, objetivos de 44 px con el dedo, y nada pegado con sticky salvo .lado. Igual en los dos modos. */
import fs from 'node:fs';
import { pathToFileURL } from 'node:url';

export default async function telefono(t) {
  const { check, WEB } = t;
  await t.arrancar({ reiniciar: false });   // no escribe nada: basta con el documento
  const w = t.w;
  const sub = await import(pathToFileURL(WEB + 'js/subir.js').href);
  const frag = html => { const d = w.document.createElement('div'); d.innerHTML = html; return d; };

  // la zona de archivo
  const vacia = frag(sub.zona(null)), b = vacia.querySelector('label b');
  const m = b?.querySelector('.solo-mouse'), d = b?.querySelector('.solo-dedo');
  check(m?.textContent === 'Suelta aquí el archivo o haz clic para elegirlo' && d?.textContent === 'Toca aquí para elegir el archivo' && b.firstElementChild === m,
    `zona de archivo: el texto de mouse y el de dedo, el de mouse primero («${b?.textContent}»)`);
  const conArchivo = frag(sub.zona(new File(['x'], 'oferta.csv', { type: 'text/csv' })));
  check(!conArchivo.querySelector('.solo-mouse, .solo-dedo') && conArchivo.querySelector('label b')?.textContent === 'oferta.csv',
    'zona con archivo: su nombre, sin los textos de elegir');

  // las reglas del CSS
  const css = fs.readFileSync(WEB + 'css/app.css', 'utf8');
  const bloque = (desde, inicio) => { const s = desde.slice(desde.indexOf(inicio)); return s.slice(0, s.indexOf('\n}\n') + 2); };
  check(/\nbody\{grid-template-columns:minmax\(0,1fr\)\}/.test(css), 'CSS: la columna de la página nunca es más ancha que la pantalla');
  const tel = css.slice(css.indexOf('body{grid-template-columns:minmax(0,1fr)}'));
  const b760 = bloque(tel, '@media (max-width:760px)');
  check(b760.includes('grid-template-columns:72px minmax(0,1fr)') && b760.includes('.lado .mono{grid-row:1/4;width:72px}') && b760.includes('.lado .como{grid-column:1/-1'),
    'CSS 760: el integrante en una fila (mono de 72 px) y su panel debajo, a todo el ancho');
  check(b760.includes('.f .m{display:block;grid-column:2') && b760.includes('.plano-v{overflow-x:auto') && b760.includes('.plano img{width:620px')
    && b760.includes('.ev-hist td{white-space:nowrap}') && b760.includes('.refpub .chq{grid-template-columns:minmax(0,1fr)}'),
    'CSS 760: el monto de Dell bajo el oferente, el plano de Cady de lado, cifras del historial enteras, normas que no ensanchan');
  check(css.includes('.solo-dedo{display:none}') && css.includes('@media (pointer:coarse){.solo-mouse{display:none}.solo-dedo{display:inline}}'),
    'CSS: con el mouse, «soltar o hacer clic»; con el dedo, «tocar»');
  const bDedo = bloque(tel, '@media (max-width:760px),(pointer:coarse) and (max-width:1099px)');
  check(/\.acc \.saltar[^{]*\.crit button[^{]*\.lado>button[^{]*\{min-height:44px\}/.test(bDedo) && bDedo.includes('.sel-l [role=option]{padding-block:12px;min-height:44px}')
    && bDedo.includes('.top button{position:relative;z-index:1;padding-block:12px;margin-block:-12px}'),
    'CSS dedo: botones, opciones del selector y la cabecera de al menos 44 px (bajo 1100 px)');
  const pegados = [...css.replace(/\/\*[\s\S]*?\*\//g, '').matchAll(/([^{}]+)\{[^}]*position:sticky/g)].map(x => x[1].trim());
  check(pegados.length === 1 && pegados[0] === '.lado', `CSS: nada nuevo pegado con sticky (${pegados.join(' | ')})`);
  check(!/sticky[^}]*bottom|bottom[^}]*sticky/.test(css), 'CSS: ninguna acción pegada abajo');
}
