// Vista Escuelas: comparador. duration_months es columna de primera clase; filtro por duración.
// Debe hacer visible que solo LBS e IESE cumplen "dos años" en Europa.
import { api } from '../api.js';
import { el, esc, fmtDate, dateMark, money, num, viaLabel, toast, tzShort } from '../util.js';

let filter = 'all';   // all | two | one | us | eu
let sortKey = 'target';
let sortDir = 1;

const COLS = [
  ['school', 'Escuela'], ['duration', 'Duración'], ['target', 'Deadline vía activa'], ['decision', 'Decisión'],
  ['other', 'Ronda otra vía'], ['tuition', 'Tuition'], ['living', 'Vida'], ['toefl', 'Inglés'], ['recs', 'Cartas'], ['status', 'Estado'],
];

export async function render(root, params, ctx) {
  const d = await api.get('/api/schools');
  ctx.setVia(d.track.id.replace('via-', ''));
  root.innerHTML = '';
  const twoEu = d.schools.filter(s => s.region === 'eu' && s.two_years).map(s => s.short_name);
  root.appendChild(el(`<div class="view-head">
    <div><span class="eyebrow">${d.schools.length} escuelas · ${esc(viaLabel(d.track.id.replace('via-', '')))}</span><h1 style="margin-top:.5rem">Escuelas</h1></div>
    <span class="spacer"></span>
    <span class="legend"><span class="date oficial">oficial</span><span class="date estimado">estimado · pasa el cursor</span></span></div>`));

  root.appendChild(el(`<section class="bento" style="margin-bottom:1.5rem">
    <div class="shell reveal b8 accent"><div class="core tight"><span class="eyebrow">Dos años fuera</span><p class="display m" style="margin-top:.4rem">En Europa solo <em style="color:var(--accent-2);font-style:italic">${twoEu.join(' e ')}</em> llegan a dos años.</p><p class="small muted" style="margin-top:.4rem">El resto son programas de 10–16 meses. En EE.UU. todos los registrados son de ~21 meses.</p></div></div>
    <div class="shell reveal b4"><div class="core tight"><span class="eyebrow">Deadlines de la vía activa</span><p class="display m" style="margin-top:.4rem">${esc(fmtDate(d.schools.map(s => s.target_round && s.target_round.deadline.date).filter(Boolean).sort()[0], { year: false }))} → ${esc(fmtDate(d.schools.map(s => s.target_round && s.target_round.deadline.date).filter(Boolean).sort().slice(-1)[0], { year: false }))}</p><p class="small muted" style="margin-top:.4rem">Del más temprano al más tardío entre las ${d.schools.length} escuelas.</p></div></div>
  </section>`));

  const bar = el(`<div class="filters">
    ${[['all', 'Todas'], ['two', 'Dos años (≥18 m)'], ['one', 'Un año (<18 m)'], ['us', 'EE.UU.'], ['eu', 'Europa'], ['apps', 'Con aplicación']].map(([k, l]) => `<button class="chip ${filter === k ? 'on' : ''}" data-f="${k}">${l}</button>`).join('')}
  </div>`);
  root.appendChild(bar);
  bar.querySelectorAll('[data-f]').forEach(b => b.addEventListener('click', () => { filter = b.dataset.f; render(root, params, ctx).then(() => ctx.reveal && ctx.reveal()); }));

  let list = d.schools.filter(s => {
    if (filter === 'two') return s.two_years;
    if (filter === 'one') return !s.two_years;
    if (filter === 'us') return s.region === 'us';
    if (filter === 'eu') return s.region === 'eu';
    if (filter === 'apps') return !!s.app;
    return true;
  });
  const key = (s) => ({
    school: s.short_name || s.name, duration: s.duration_months || 0,
    target: (s.target_round && s.target_round.deadline.date) || '9999',
    decision: (s.target_round && s.target_round.decision && s.target_round.decision.date) || '9999',
    other: (s.other_round && s.other_round.deadline.date) || '9999',
    tuition: (s.tuition && s.tuition.amount) || 0, living: (s.living_cost && s.living_cost.amount) || 0,
    toefl: s.toefl && s.toefl.waiver_possible ? 0 : 1, recs: (s.application && s.application.recommendations) || 0,
    status: (s.app && s.app.status) || 'zzz',
  })[sortKey];
  list.sort((a, b) => { const x = key(a), y = key(b); return (x > y ? 1 : x < y ? -1 : 0) * sortDir; });

  const maxDur = Math.max(...d.schools.map(s => s.duration_months || 0));
  const wrap = el(`<div class="shell reveal"><div class="table-wrap"><table class="cmp"><thead><tr>
    ${COLS.map(([k, l]) => `<th data-sort="${k}" class="${sortKey === k ? 'sorted' : ''} ${['tuition', 'living', 'recs'].includes(k) ? 'num' : ''}">${l}${sortKey === k ? (sortDir > 0 ? ' ↑' : ' ↓') : ''}</th>`).join('')}
  </tr></thead><tbody>
    ${list.map(s => rowHtml(s, maxDur)).join('')}
  </tbody></table></div></div>`);
  root.appendChild(wrap);
  wrap.querySelectorAll('th[data-sort]').forEach(th => th.addEventListener('click', () => {
    const k = th.dataset.sort; if (sortKey === k) sortDir = -sortDir; else { sortKey = k; sortDir = 1; } render(root, params, ctx).then(() => ctx.reveal && ctx.reveal());
  }));
  wrap.querySelectorAll('[data-add]').forEach(b => b.addEventListener('click', async (e) => {
    try { await api.post('/api/applications', { school_id: e.target.dataset.add, status: 'aplicando' }); toast('Aplicación creada'); render(root, params, ctx).then(() => ctx.reveal && ctx.reveal()); } catch (err) { toast(err.message); }
  }));

  // detalle expandible
  const detail = el('<div id="school-detail" style="margin-top:1rem"></div>');
  root.appendChild(detail);
  wrap.querySelectorAll('[data-open]').forEach(a => a.addEventListener('click', async (e) => {
    e.preventDefault();
    const s = await api.get('/api/schools/' + e.target.dataset.open);
    detail.innerHTML = ''; detail.appendChild(schoolDetail(s));
    detail.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }));
  if (params && params[0]) {
    const s = await api.get('/api/schools/' + params[0]).catch(() => null);
    if (s) { detail.appendChild(schoolDetail(s)); }
  }
  root.appendChild(el(`<p class="xs faint" style="margin-top:.75rem">Tuition y vida por año académico (EE.UU.) o por programa completo (Europa), en la moneda de la escuela; ver nota en cada celda. Los montos que no tenemos con fuente aparecen como <span class="pending"></span> y no se inventan.</p>`));
}

function rowHtml(s, maxDur) {
  const t = s.target_round, o = s.other_round;
  const durW = s.duration_months ? Math.round(60 * s.duration_months / maxDur) : 0;
  const tu = s.tuition || {}, lc = s.living_cost || {};
  const toefl = s.toefl || {};
  const recs = (s.application || {}).recommendations;
  return `<tr class="${s.app && ['descartada', 'rechazado'].includes(s.app.status) ? 'dim' : ''}">
    <td><span class="school"><a href="#escuelas/${s.id}" data-open="${s.id}">${esc(s.short_name || s.name)}</a><small>${esc(s.city || '')} · ${s.region === 'us' ? 'EE.UU.' : esc(s.country)} · <a href="#escuela/${s.id}" style="color:var(--accent-2)">por dentro →</a></small></span></td>
    <td class="nowrap" title="${esc(s.duration_note || '')}"><span class="dur ${s.two_years ? 'two' : ''}"><span class="bar"><i style="width:${Math.round(100 * (s.duration_months || 0) / maxDur)}%"></i></span><b>${s.duration_months ? s.duration_months + ' m' : '<span class="pending"></span>'}</b>${s.two_years ? ' <span class="tag accent">2 años</span>' : ''}</span></td>
    <td>${t ? `${dateMark(t.deadline, { time: false })}${t.deadline.time ? ` <span class="xs faint">${esc(t.deadline.time)} ${esc(tzShort(t.deadline.tz))}</span>` : ''}<br><span class="xs faint">${esc(t.label || t.round)}${t.via ? ' · vía explícita' : ''}</span>` : '<span class="pending"></span>'}</td>
    <td>${t && t.decision ? dateMark(t.decision) : '<span class="faint">—</span>'}</td>
    <td>${o ? `${dateMark(o.deadline)}<br><span class="xs faint">${esc(o.label || o.round)}</span>` : '<span class="pending"></span>'}</td>
    <td class="num" title="${esc(tu.note || '')}">${tu.amount != null ? `${money(tu.amount, tu.currency)}<br><span class="xs faint">${tu.period === 'total' ? 'programa' : 'por año'}${tu.source_url && !/clearadmit|mim-essay|joinleland|englishaidol/.test(tu.source_url) ? '' : ' · 2ª fuente'}</span>` : '<span class="pending"></span>'}</td>
    <td class="num" title="${esc(lc.note || '')}">${lc.amount != null ? `${money(lc.amount, lc.currency)}<br><span class="xs faint">${lc.period === 'total' ? 'programa' : 'por año'}</span>` : '<span class="pending"></span>'}</td>
    <td title="${esc((toefl.policy || '') + ' ' + (toefl.waiver_note || ''))}">${toeflTag(toefl)}<br><span class="xs faint">${esc(shortToefl(toefl))}</span></td>
    <td class="num">${recs != null ? recs : '—'}</td>
    <td>${s.app ? `<span class="tag ${['aplicando', 'enviada', 'entrevista', 'admitido'].includes(s.app.status) ? 'accent' : ''}">${esc(s.app.status)}</span>` : `<button class="btn ghost sm" data-add="${s.id}">+ aplicar</button>`}</td>
  </tr>`;
}

function shortToefl(t) {
  const p = (t.policy || '');
  const m = p.match(/TOEFL(?: iBT)?[^0-9IP]{0,14}(\d{3})/);
  const i = p.match(/IELTS[^0-9]{0,12}(\d\.\d)/i);
  const parts = [];
  if (m) parts.push('TOEFL ' + m[1]);
  if (i) parts.push('IELTS ' + i[1]);
  if (parts.length) return parts.join(' · ');
  if (/C1/.test(p)) return 'nivel C1';
  return t.waiver_possible ? 'se evalúa en entrevista' : 'sin mínimo publicado';
}
function toeflTag(t) {
  const p = (t.policy || '') + ' ' + (t.waiver_note || '');
  if (/NO acepta|Sin TOEFL|no hay examen/i.test(p)) return '<span class="tag ok">sin examen</span>';
  if (t.waiver_possible) return '<span class="tag warn">no obligatorio</span>';
  return '<span class="tag">requerido</span>';
}

function schoolDetail(s) {
  const j = s.json || {};
  const rounds = s.rounds || [];
  return el(`<div class="shell reveal in"><div class="core">
    <div class="view-head" style="margin-bottom:1.25rem"><div><span class="eyebrow">${esc(s.city || '')} · ${s.duration_months} meses</span><h2 class="display m" style="margin-top:.4rem">${esc(s.name)}</h2></div><span class="spacer"></span><a class="btn sm" href="#escuela/${esc(s.id)}">Por dentro <span class="arr">→</span></a> <a class="btn ghost sm" href="${esc(s.admissions_url || s.website || '#')}" target="_blank" rel="noopener">admisiones <span class="arr">↗</span></a></div>
    <div class="school-hero">
      <div>
        <span class="eyebrow">Rondas</span>
        <ul class="list">${rounds.map(r => `<li><span class="when">${dateMark(r.deadline, { year: true })}</span><span class="what">${esc(r.label || r.round)} <span class="xs faint">${esc(r.intake)}${r.via ? ' · sirve a ' + esc(viaLabel(r.via)) : ''}</span>${r.notes ? `<br><span class="xs muted">${esc(r.notes)}</span>` : ''}</span><span class="who">${r.decision ? 'decisión ' + dateMark(r.decision, { year: false }) : ''}</span></li>`).join('')}</ul>
      </div>
      <div>
        <span class="eyebrow">Requisitos</span>
        <p class="small" style="margin-top:.75rem"><b>Inglés.</b> ${esc((j.toefl || {}).policy || '—')} <span class="muted">${esc((j.toefl || {}).waiver_note || '')}</span></p>
        <p class="small" style="margin-top:.5rem"><b>GMAT/GRE.</b> ${esc((j.gmat || {}).policy || '—')}</p>
        <p class="small" style="margin-top:.5rem"><b>Aplicación.</b> ${esc((j.application || {}).essays || '')} ${(j.application || {}).recommendations != null ? `· ${j.application.recommendations} ${j.application.recommendations === 1 ? 'carta' : 'cartas'}` : ''} · ${esc((j.application || {}).interview || '')}</p>
        <p class="small" style="margin-top:.5rem"><b>Costo.</b> ${esc((j.tuition || {}).note || '')} ${esc((j.living_cost || {}).note || '')}</p>
        <p class="small muted" style="margin-top:.5rem">${esc(s.fit_notes || '')}</p>
      </div>
    </div>
    ${s.essays && s.essays.length ? `<hr><span class="eyebrow">Ensayos ${esc(s.essays[0].cycle || '')}</span><div class="prose" style="margin-top:.75rem">${s.essays.map(e => `<p style="margin-bottom:.6rem"><span class="xs faint" style="font-family:var(--sans)">${esc(e.kind)}${e.word_limit ? ' · ' + e.word_limit + ' palabras' : ''}${e.char_limit ? ' · ' + e.char_limit + ' caracteres' : ''}</span><br><span class="q">${esc(e.prompt)}</span></p>`).join('')}</div>` : ''}
  </div></div>`);
}
