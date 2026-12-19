/* --mock | --api <url> (o NEXTBRICK_API=<url>), y nombres de recorridos sueltos para correr solo esos. */
export function opciones(argv) {
  let modo = null, base = null, forzar = false;
  const nombres = [];
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--mock') modo = 'mock';
    else if (a === '--api') { modo = 'api'; base = argv[++i]; }
    else if (a.startsWith('--api=')) { modo = 'api'; base = a.slice(6); }
    else if (a === '--forzar') forzar = true;
    else if (a.startsWith('--')) throw new Error(`No conozco la opción ${a}`);
    else nombres.push(a);
  }
  if (!modo && process.env.NEXTBRICK_API) { modo = 'api'; base = process.env.NEXTBRICK_API; }
  if (!modo) modo = 'mock';
  if (modo === 'api') {
    if (!base) throw new Error('--api necesita la URL del backend, p. ej. --api http://127.0.0.1:8000');
    const u = new URL(base);
    if (!['127.0.0.1', 'localhost', '[::1]'].includes(u.hostname) && !forzar)
      throw new Error(`Las pruebas escriben en la API (deciden, suben, crean y reinician las demos): solo contra un backend local. ${u.host} no lo es (--forzar si de verdad quieres).`);
  }
  return { modo, base, nombres, forzar };
}
