// Ruta MBA — versión estática, solo micrositios de escuela, para compartir por link.
// No hay servidor: los datos vienen de /data/*.json pre-generados, mapeados a las mismas
// rutas /api/... que usa la app real (ver vercel.json) para poder reusar escuela.js sin tocarlo.
import { el, esc, ICONS } from './util.js';
import * as escuela from './views/escuela.js';

function applyTheme(t) {
  document.documentElement.setAttribute('data-theme', t);
  localStorage.setItem('theme', t);
  const b = document.getElementById('theme-btn');
  if (b) b.innerHTML = t === 'dark' ? ICONS.sun : ICONS.moon;
}
function initTheme() {
  const saved = localStorage.getItem('theme');
  const pref = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  applyTheme(saved || pref);
}

function renderChrome() {
  const app = document.getElementById('app');
  app.innerHTML = '';
  const top = el(`<header class="top"><div class="top-in"><div class="top-bar">
    <a class="brand" href="#escuela">Ruta MBA <small>escuelas</small></a>
    <div class="top-right"><button class="icon-btn" id="theme-btn" title="Tema claro / oscuro"></button></div>
  </div></div></header>`);
  app.appendChild(top);
  app.appendChild(el('<main id="view"></main>'));
  top.querySelector('#theme-btn').addEventListener('click', () => {
    applyTheme(document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark');
  });
  applyTheme(document.documentElement.getAttribute('data-theme'));
}

// entrada escalonada de tarjetas (.reveal), igual que en la app completa
const io = ('IntersectionObserver' in window) ? new IntersectionObserver((entries) => {
  entries.forEach(en => { if (en.isIntersecting) { en.target.classList.add('in'); io.unobserve(en.target); } });
}, { rootMargin: '0px 0px -8% 0px' }) : null;
function reveal(root) {
  const items = root.querySelectorAll('.reveal:not(.in)');
  items.forEach((n, i) => { n.style.transitionDelay = (Math.min(i, 8) * 60) + 'ms'; if (io) io.observe(n); else n.classList.add('in'); });
  setTimeout(() => items.forEach(n => n.classList.add('in')), 1200);
}

async function route() {
  const hash = (location.hash || '#escuela').slice(1);
  const [, ...rest] = hash.split('/');
  const root = document.getElementById('view');
  root.innerHTML = '<p class="faint">Cargando…</p>';
  try {
    await escuela.render(root, rest, { setVia: () => {}, reveal: () => reveal(root) });
    reveal(root);
  } catch (e) {
    root.innerHTML = `<div class="note warn">No se pudo cargar: ${esc(e.message)}</div>`;
    console.error(e);
  }
}

initTheme();
renderChrome();
window.addEventListener('hashchange', route);
route();
