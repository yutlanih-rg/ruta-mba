// Ruta MBA — arranque, tema y enrutador por hash. Sin framework.
import { api } from './api.js';
import { el, esc, ICONS, viaLabel, toast } from './util.js';
import * as hoy from './views/hoy.js';
import * as calendario from './views/calendario.js';
import * as escuelas from './views/escuelas.js';
import * as aplicaciones from './views/aplicaciones.js';
import * as patrocinio from './views/patrocinio.js';
import * as finanzas from './views/finanzas.js';
import * as historias from './views/historias.js';
import * as ensayos from './views/ensayos.js';
import * as entrevista from './views/entrevista.js';
import * as escuela from './views/escuela.js';

const VIEWS = { hoy, calendario, escuelas, aplicaciones, patrocinio, finanzas, historias, ensayos, entrevista, escuela };
const NAV = [['hoy', 'Hoy'], ['calendario', 'Calendario'], ['escuelas', 'Escuelas'], ['escuela', 'Por dentro'], ['aplicaciones', 'Aplicaciones'], ['patrocinio', 'Patrocinio'], ['finanzas', 'Finanzas'], ['historias', 'Historias'], ['ensayos', 'Ensayos'], ['entrevista', 'Entrevista']];

// ---------- tema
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

// ---------- chrome
function renderChrome(boot) {
  const app = document.getElementById('app');
  app.innerHTML = '';
  const top = el(`<header class="top"><div class="top-in"><div class="top-bar">
    <a class="brand" href="#hoy">Ruta MBA <small>${esc(boot.today)}</small></a>
    <nav class="nav">${NAV.map(([k, l]) => `<a href="#${k}" data-view="${k}">${l}</a>`).join('')}</nav>
    <div class="top-right">
      <span class="via-pill" id="via-pill">${esc(viaLabel((boot.active_track || '').replace('via-', '')))}</span>
      <button class="icon-btn" id="theme-btn" title="Tema claro / oscuro"></button>
    </div></div></div></header>`);
  app.appendChild(top);
  app.appendChild(el('<main id="view"></main>'));
  top.querySelector('#theme-btn').addEventListener('click', () => {
    applyTheme(document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark');
  });
  applyTheme(document.documentElement.getAttribute('data-theme'));
}

// entrada escalonada de tarjetas (.reveal) con IntersectionObserver
const io = ('IntersectionObserver' in window) ? new IntersectionObserver((entries) => {
  entries.forEach(en => { if (en.isIntersecting) { en.target.classList.add('in'); io.unobserve(en.target); } });
}, { rootMargin: '0px 0px -8% 0px' }) : null;
export function reveal(root) {
  const items = root.querySelectorAll('.reveal:not(.in)');
  items.forEach((n, i) => { n.style.transitionDelay = (Math.min(i, 8) * 60) + 'ms'; if (io) io.observe(n); else n.classList.add('in'); });
  // respaldo: si el observer no dispara (pestaña oculta, navegador raro), nada queda invisible
  setTimeout(() => items.forEach(n => n.classList.add('in')), 1200);
}

export function setVia(via) {
  const p = document.getElementById('via-pill');
  if (p) p.textContent = viaLabel(via);
}

// ---------- router
let current = null;
async function route() {
  const hash = (location.hash || '#hoy').slice(1);
  const [name, ...rest] = hash.split('/');
  const view = VIEWS[name] || VIEWS.hoy;
  document.querySelectorAll('.nav a').forEach(a => a.classList.toggle('on', a.dataset.view === (VIEWS[name] ? name : 'hoy')));
  const root = document.getElementById('view');
  root.innerHTML = '<p class="faint">Cargando…</p>';
  current = name;
  try {
    await view.render(root, rest, { setVia, reveal: () => reveal(root) });
    reveal(root);
  } catch (e) {
    root.innerHTML = `<div class="note warn">No se pudo cargar la vista: ${esc(e.message)}</div>`;
    console.error(e);
  }
}

// ---------- arranque
(async function main() {
  initTheme();
  let boot;
  try { boot = await api.get('/api/bootstrap'); }
  catch (e) {
    document.getElementById('app').innerHTML = `<main><div class="note warn">El servidor no responde: ${esc(e.message)}</div></main>`;
    return;
  }
  renderChrome(boot);
  window.addEventListener('hashchange', route);
  route();
})();
