// Vista Calendario (v2): bandas por mes con cabecera editorial, marcador de hoy, gate, restricción activa dominante.
import { api } from '../api.js';
import { el, esc, fmtDate, fmtMonth, monthKey, days, daysShort, dateMark, frenteLabel, viaLabel, toast, tzShort, plural } from '../util.js';

let showDone = false, onlyCritical = false, school = '';
const MES_L = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];

export async function render(root, params, ctx) {
  const d = await api.get('/api/calendario');
  ctx.setVia(d.via);
  root.innerHTML = '';
  const ac = d.active_constraint;
  root.appendChild(el(`<div class="view-head">
    <div><span class="eyebrow">${esc(viaLabel(d.via))}</span><h1 style="margin-top:.5rem">Calendario</h1></div>
    <span class="spacer"></span>
    <span class="sub">ancla ${d.anchor ? `${esc(d.anchor.school)} ${esc(d.anchor.round)} · ${dateMark({ date: d.anchor.deadline, source: d.anchor.source, basis: d.anchor.basis })}` : '—'} · ${d.anchor_mode === 'capturadas' ? 'tus aplicaciones' : 'todas las escuelas'}</span>
    <span class="legend"><span class="date oficial">oficial</span><span class="date estimado">estimado</span></span>
  </div>`));

  if (ac) {
    root.appendChild(el(`<section class="bento" style="margin-bottom:1.5rem"><div class="shell reveal b12 accent"><div class="core tight" style="display:flex;gap:1.5rem;align-items:center;flex-wrap:wrap">
      <div><span class="eyebrow">Restricción activa</span><p class="display m" style="margin-top:.4rem">${esc(ac.title)}</p></div>
      <span class="spacer" style="flex:1"></span>
      <div class="mini-kpi"><b class="num">${daysShort(ac.days_left)}</b><span class="xs faint">${dateMark({ date: ac.due, source: ac.source, basis: ac.basis })}</span></div>
      <div class="mini-kpi"><b style="font-size:1.1rem">${esc(ac.anchor_title || '')}</b><span class="xs faint">ancla · ${ac.lead_days} d de margen${d.constraint_on_estimate ? ' · sobre estimado' : ''}</span></div>
    </div></div></section>`));
  }

  const bar = el(`<div class="filters">
    <button class="chip ${!onlyCritical ? 'on' : ''}" data-f="all">Todo</button>
    <button class="chip ${onlyCritical ? 'on' : ''}" data-f="crit">Solo ruta crítica</button>
    <label class="chip" style="display:inline-flex;align-items:center;gap:.4rem"><input type="checkbox" class="check" id="show-done" ${showDone ? 'checked' : ''}>mostrar hechos</label>
    <span style="flex:1"></span>
    <a class="btn ghost xs" id="ics-btn" href="/api/export/ics" download title="Descarga deadlines, cadena de hitos y go/no-go como calendario. Las fechas estimadas llevan (est.) en el título.">calendario .ics</a>
    <select id="school-sel"><option value="">Cadena global (ancla)</option>${d.per_school.map(s => `<option value="${s.school_id}" ${school === s.school_id ? 'selected' : ''}>${esc(s.school)} — ${esc(s.round)} ${esc(fmtDate(s.deadline))}</option>`).join('')}</select>
  </div>`);
  root.appendChild(bar);
  bar.querySelectorAll('[data-f]').forEach(b => b.addEventListener('click', () => { onlyCritical = b.dataset.f === 'crit'; rerender(); }));
  bar.querySelector('#show-done').addEventListener('change', (e) => { showDone = e.target.checked; rerender(); });
  bar.querySelector('#school-sel').addEventListener('change', (e) => { school = e.target.value; rerender(); });

  let events = d.events, activeId = ac && ac.id;
  if (school) {
    const ps = await api.get('/api/calendario/escuela/' + school);
    activeId = ps.active_constraint && ps.active_constraint.id;
    events = [
      { kind: 'deadline', date: ps.deadline, time: ps.deadline_time, tz: ps.deadline_tz, title: `${ps.school} — ${ps.round}`, source: ps.deadline_source, basis: ps.deadline_basis, days: ps.days_to_deadline, captured: ps.captured, round_id: ps.round_id },
      ...ps.milestones.filter(m => m.due).map(m => ({ kind: 'milestone', date: m.due, title: m.title, id: m.id, frente: m.frente, source: m.source, basis: m.basis, critical: m.critical, done: m.done, skipped: m.skipped, overdue: m.overdue, days: m.days_left, anchor_title: m.anchor_title, evidence_key: m.evidence_key, is_active_constraint: activeId === m.id, description: m.description, done_source: m.done_source })),
      ...d.events.filter(e => e.kind === 'gate'),
    ].sort((a, b) => a.date.localeCompare(b.date));
    root.appendChild(el(`<p class="note" style="margin-bottom:1.25rem">Cadena de <b>${esc(ps.school)}</b> (${esc(ps.round)}, ${dateMark({ date: ps.deadline, source: ps.deadline_source, basis: ps.deadline_basis })}${ps.deadline_time ? ' ' + esc(ps.deadline_time) + ' ' + esc(tzShort(ps.deadline_tz)) : ''}). ${ps.captured ? 'Aplicación capturada.' : 'Aún no capturada en Aplicaciones.'}</p>`));
  }
  events = events.filter(e => {
    if (e.kind === 'milestone') {
      if (!showDone && (e.done || e.skipped)) return false;
      if (onlyCritical && !e.critical && !e.is_active_constraint) return false;
    }
    if (onlyCritical && e.kind === 'deadline' && !e.captured && d.anchor && e.round_id !== d.anchor.round_id) return false;
    return true;
  });

  // agrupar por mes
  const groups = [];
  for (const e of events) {
    const k = monthKey(e.date);
    let g = groups[groups.length - 1];
    if (!g || g.key !== k) { g = { key: k, items: [] }; groups.push(g); }
    g.items.push(e);
  }
  const tl = el('<div class="tl"></div>');
  let todayDrawn = false;
  for (const g of groups) {
    const [y, m] = g.key.split('-').map(Number);
    const block = el(`<div class="tl-month reveal">
      <div class="mh"><div class="mm">${MES_L[m - 1]}</div><div class="my">${y}</div><div class="mc">${g.items.length} ${g.items.length === 1 ? 'evento' : 'eventos'}</div></div>
      <div class="tl-items"></div></div>`);
    const items = block.querySelector('.tl-items');
    for (const e of g.items) {
      if (!todayDrawn && e.date > d.today) { items.appendChild(el(`<div class="tl-item" style="grid-template-columns:1fr;padding:.2rem 0;border:0"><span class="xs" style="color:var(--accent-2);letter-spacing:.14em;text-transform:uppercase;font-weight:600;border-top:1.5px solid var(--accent);padding-top:.25rem">hoy · ${esc(fmtDate(d.today))}</span></div>`)); todayDrawn = true; }
      items.appendChild(renderEvent(e));
    }
    tl.appendChild(block);
  }
  root.appendChild(tl);
  renderFrescura(root, d, ctx);
  tl.querySelectorAll('[data-mark]').forEach(b => b.addEventListener('click', async (e) => {
    const id = e.currentTarget.dataset.mark, st = e.currentTarget.dataset.status;
    try { await api.put('/api/milestones/' + id, { status: st }); toast(st === 'hecho' ? 'Hito marcado a mano' : 'Hito reabierto'); rerender(); } catch (err) { toast(err.message); }
  }));
  function rerender() { render(root, params, ctx).then(() => ctx.reveal && ctx.reveal()); }
}

function renderEvent(e) {
  const cls = ['tl-item', e.kind, e.source === 'estimado' ? 'estimado' : '', e.done ? 'done' : '', e.overdue ? 'overdue' : '', e.is_active_constraint ? 'active' : ''].join(' ');
  if (e.kind === 'deadline') {
    return el(`<div class="${cls}">
      <span class="d">${dateMark({ date: e.date, source: e.source, basis: e.basis }, { year: false })}</span>
      <span class="t"><b style="font-family:var(--serif);font-size:1.05rem;letter-spacing:-.01em">${esc(e.title)}</b>${e.time ? ` <span class="xs faint">${esc(e.time)} ${esc(tzShort(e.tz))}</span>` : ''}${e.captured ? ' <span class="tag accent">aplicando</span>' : ''}</span>
      <span class="r">${daysShort(e.days)}</span></div>`);
  }
  if (e.kind === 'gate') {
    return el(`<div class="${cls}">
      <span class="d">${dateMark({ date: e.date, source: e.source || 'oficial', basis: e.basis }, { year: false })}</span>
      <span class="t"><b style="font-family:var(--serif);font-size:1.05rem">${esc(e.title)}</b><small>${esc(e.estado)}${e.resultado ? ' · ' + esc(e.resultado) : ''}</small></span>
      <span class="r">${daysShort(e.days)}</span></div>`);
  }
  const evid = e.evidence_key && e.evidence_key.startsWith('gmat_');
  const action = e.done
    ? (e.done_source === 'manual' ? `<button class="btn ghost xs" data-mark="${e.id}" data-status="pendiente">reabrir</button>` : `<span class="xs faint">evidencia</span>`)
    : (evid ? `<span class="xs faint" title="Lo resuelve GMAT-Tutor">por evidencia</span>` : `<button class="btn ghost xs" data-mark="${e.id}" data-status="hecho">hecho</button>`);
  return el(`<div class="${cls}">
    <span class="d">${dateMark({ date: e.date, source: e.source, basis: e.basis }, { year: false })}</span>
    <span class="t"><span class="fr ${esc(e.frente)}"></span>${e.is_active_constraint ? '<span class="tag accent">restricción activa</span> ' : ''}${e.critical && !e.is_active_constraint ? '<span class="tag">ruta crítica</span> ' : ''}${esc(e.title)}
      <small>${esc(frenteLabel(e.frente))} · desde ${esc(e.anchor_title || '')}${e.description ? ' · ' + esc(e.description) : ''}</small></span>
    <span class="r">${daysShort(e.days)} ${action}</span></div>`);
}


// Lo que falta por confirmar. No adorna: si una fecha es estimada o una escuela no tiene ronda para
// la via activa, se dice aqui. Si /api/frescura falla, la seccion simplemente no aparece.
async function renderFrescura(root, d, ctx) {
  let f;
  try { f = await api.get('/api/frescura'); } catch (e) { return; }
  const t = f.totales;
  const via = d.via;
  const huecos = (f.cobertura || []).filter(c => c.faltan.includes(via));
  const est = (f.estimadas || []);
  const sec = el(`<section class="bento" style="margin-top:3.5rem"><div class="shell reveal b12"><div class="core">
    <span class="eyebrow">Lo que falta por confirmar</span>
    <p class="note" style="margin-top:.6rem">El calendario se dibuja con lo que hay. Esto es lo que todavía no ha publicado la escuela o lleva tiempo sin re-verificarse.</p>
    <div style="display:flex;gap:2rem;flex-wrap:wrap;margin:1.1rem 0 .4rem">
      <div class="mini-kpi"><b class="num">${t.estimadas_vigentes}</b><span class="xs faint">${plural(t.estimadas_vigentes, 'fecha estimada vigente', 'fechas estimadas vigentes')}<br>de ${t.fechas} con procedencia</span></div>
      <div class="mini-kpi"><b class="num">${t.verificacion_vieja}</b><span class="xs faint">${plural(t.verificacion_vieja, 'verificada hace', 'verificadas hace')}<br>${f.umbral_dias} días o más</span></div>
      <div class="mini-kpi"><b class="num">${huecos.length}</b><span class="xs faint">${plural(huecos.length, 'escuela sin ronda', 'escuelas sin ronda')}<br>para ${esc(viaLabel(via))}</span></div>
      <div class="mini-kpi"><b class="num">${t.montos_nulos}</b><span class="xs faint">${plural(t.montos_nulos, 'monto de dinero', 'montos de dinero')}<br>todavía en blanco</span></div>
    </div>
    <div id="fr-body"></div>
  </div></div></section>`);
  const body = sec.querySelector('#fr-body');
  for (const c of huecos) {
    const otra = Object.keys(c.tiene).find(k => k !== via && c.tiene[k]);
    body.appendChild(el(`<p class="note warn" style="margin-top:.9rem"><b>${esc(c.school)}</b> no tiene ronda para ${esc(viaLabel(via))}, así que el motor la deja fuera de este plan.${otra ? ` Sí sirve a ${esc(viaLabel(otra))}: ${esc(c.tiene[otra].round)}, ${esc(fmtDate(c.tiene[otra].deadline))}.` : ''}</p>`));
  }
  if (est.length) {
    const det = el(`<details style="margin-top:1rem"><summary class="xs" style="cursor:pointer;letter-spacing:.14em;text-transform:uppercase;color:var(--ink-2)">ver ${est.length === 1 ? 'la fecha estimada' : `las ${est.length} fechas estimadas`}</summary>
      <div class="tl-items" style="margin-top:.6rem"></div></details>`);
    const box = det.querySelector('.tl-items');
    for (const e of est) {
      box.appendChild(el(`<div class="tl-item" style="border:0;padding:.3rem 0">
        <span class="d">${dateMark({ date: e.date, source: 'estimado', basis: e.basis }, { year: true })}</span>
        <span class="t">${esc(e.school)} <small>${esc(e.path)}${e.basis ? ' · ' + esc(e.basis) : ' · sin base declarada'}</small></span>
        <span class="r"></span></div>`));
    }
    body.appendChild(det);
  }
  root.appendChild(sec);
  // la seccion llega despues de que el router ya corrio reveal(): sin esto se queda en opacity 0
  if (ctx && ctx.reveal) ctx.reveal(root);
}
