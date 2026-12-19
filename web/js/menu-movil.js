/* En teléfono, la cabecera se come la pantalla: «¿Quién decide?», «Armando» y «Repetir» pasan a un menú «⋯».
   Se mueven a un contenedor que en escritorio es display:contents (se ven igual que antes) y en teléfono es un
   desplegable. app.js los sigue encontrando por id; las pruebas de tests/web no cargan este archivo. */
const $ = id => document.getElementById(id);

function montar() {
  const fila = document.querySelector('.top > span:last-child');
  if (!fila || $('masMenu')) return;
  const menu = document.createElement('div');
  menu.id = 'masMenu';
  const boton = document.createElement('button');
  boton.id = 'masBtn';
  boton.type = 'button';
  boton.textContent = '⋯';
  boton.setAttribute('aria-label', 'Más acciones');
  boton.setAttribute('aria-expanded', 'false');
  boton.setAttribute('aria-controls', 'masMenu');
  ['quien', 'armandoBtn', 'rep'].map($).filter(Boolean).forEach(b => menu.append(b));
  fila.append(boton, menu);

  const abrir = si => { fila.classList.toggle('mas-abierto', si); boton.setAttribute('aria-expanded', String(si)); };
  boton.addEventListener('click', () => abrir(!fila.classList.contains('mas-abierto')));
  menu.addEventListener('click', e => { if (e.target.closest('button')) abrir(false); });
  document.addEventListener('click', e => { if (!fila.contains(e.target)) abrir(false); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && fila.classList.contains('mas-abierto')) { abrir(false); boton.focus(); } });
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', montar);
else montar();
