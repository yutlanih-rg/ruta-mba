// Utilidades de render. Todo texto de UI en español.
const MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
const MESES_L = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
const DIAS = ['lun', 'mar', 'mié', 'jue', 'vie', 'sáb', 'dom'];

export function esc(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}
export function el(html) {
  const t = document.createElement('template'); t.innerHTML = html.trim(); return t.content.firstElementChild;
}
export function parseDate(s) { if (!s) return null; const [y, m, d] = s.slice(0, 10).split('-').map(Number); return new Date(y, m - 1, d); }
export function fmtDate(s, opts = {}) {
  const d = parseDate(s); if (!d) return '—';
  const day = d.getDate(), mon = MESES[d.getMonth()], y = d.getFullYear();
  if (opts.long) return `${day} de ${MESES_L[d.getMonth()]} de ${y}`;
  if (opts.wd) return `${DIAS[(d.getDay() + 6) % 7]} ${day} ${mon}`;
  return opts.year === false ? `${day} ${mon}` : `${day} ${mon} ${y}`;
}
export function fmtMonth(s) { const d = parseDate(s); return d ? `${MESES_L[d.getMonth()]} ${d.getFullYear()}` : ''; }
export function monthKey(s) { return s ? s.slice(0, 7) : ''; }
export function plural(n, one, many) { return n === 1 ? one : many; }
export function days(n) {
  if (n == null) return '—';
  if (n === 0) return 'hoy';
  if (n < 0) return `hace ${-n} ${plural(-n, 'día', 'días')}`;
  return `en ${n} ${plural(n, 'día', 'días')}`;
}
export function daysShort(n) {
  if (n == null) return '—';
  if (n === 0) return 'hoy';
  return (n < 0 ? '−' : '') + Math.abs(n) + ' d';
}
export function num(n, dec = 0) {
  if (n == null || isNaN(n)) return '—';
  return Number(n).toLocaleString('es-MX', { minimumFractionDigits: dec, maximumFractionDigits: dec });
}
export function money(amount, cur) {
  if (amount == null) return '';
  const sym = { USD: 'US$', EUR: '€', GBP: '£', CHF: 'CHF ' }[cur] || (cur ? cur + ' ' : '');
  return sym + num(amount);
}
// Fecha con marca de procedencia: forma (cuadro lleno / círculo punteado) + texto "est." + tooltip con la base.
export function dateMark(block, opts = {}) {
  if (!block || !block.date) return `<span class="pending"></span>`;
  const src = block.source || block.date_source || 'oficial';
  const basis = block.basis || block.date_basis || '';
  const extra = (block.time ? ` ${block.time}` : '') + (block.tz ? ` ${tzShort(block.tz)}` : '');
  const title = src === 'estimado' ? `Estimado. ${basis}` : `Oficial${block.url ? ' · ' + block.url : ''}${block.checked_on ? ' · verificado ' + block.checked_on : ''}`;
  return `<span class="date ${src}" title="${esc(title)}">${fmtDate(block.date, opts)}${opts.time ? esc(extra) : ''}</span>`;
}
export function tzShort(tz) {
  return { 'America/New_York': 'ET', 'America/Chicago': 'CT', 'America/Los_Angeles': 'PT', 'Europe/London': 'UK', 'Europe/Paris': 'CET', 'Europe/Madrid': 'CET', 'Europe/Zurich': 'CET' }[tz] || tz;
}
export function frenteLabel(f) {
  return { gmat: 'GMAT', toefl: 'TOEFL', ensayos: 'Ensayos', recomendaciones: 'Recomendaciones', sponsorship: 'Patrocinio', financiamiento: 'Financiamiento', documentos: 'Documentos', fisico: 'Físico', ingles: 'Inglés', logistica: 'Logística' }[f] || f || '';
}
export function viaLabel(v) { return { '2027-r2': 'Vía 2027 · R2', '2028-r1': 'Vía 2028 · R1' }[v] || v; }
export function toast(msg) {
  let t = document.querySelector('.toast');
  if (!t) { t = el('<div class="toast"></div>'); document.body.appendChild(t); }
  t.textContent = msg; t.classList.add('show');
  clearTimeout(t._h); t._h = setTimeout(() => t.classList.remove('show'), 2200);
}
export const ICONS = {
  sun: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>',
  moon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>',
  refresh: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M21 12a9 9 0 1 1-3-6.7"/><path d="M21 3v6h-6"/></svg>',
};
