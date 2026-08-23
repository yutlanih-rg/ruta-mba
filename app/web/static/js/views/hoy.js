// Vista Hoy (v2, bento editorial). Orden obligatorio (PLAN.md): (1) evidencia de la semana y días desde
// el último intento, (2) bloqueo raíz, (3) días para el go/no-go, (4) tareas del día. El checklist NO va primero.
// Sin XP, sin insignias, sin rachas, sin celebraciones. Cero se muestra con sobriedad.
import { api } from '../api.js';
import { el, esc, fmtDate, days, daysShort, num, dateMark, frenteLabel, viaLabel, toast, plural } from '../util.js';

const FRENTES = ['gmat', 'toefl', 'ensayos', 'recomendaciones', 'sponsorship', 'financiamiento', 'documentos', 'fisico', 'ingles', 'logistica'];

export async function render(root, params, ctx) {
  const d = await api.get('/api/hoy');
  ctx.setVia(d.via);
  root.innerHTML = '';
  const ev = d.evidence, g = d.gate, rb = d.root_blocker, ac = d.active_constraint;

  // ---------- cabecera
  root.appendChild(el(`<div class="view-head">
    <div><span class="eyebrow">${esc(fmtDate(d.today, { long: true }))}</span><h1 style="margin-top:.5rem">Hoy</h1></div>
    <span class="spacer"></span>
    <span class="sub">${esc(viaLabel(d.via))} · ancla ${d.anchor ? `${esc(d.anchor.school)} ${dateMark({ date: d.anchor.deadline, source: d.anchor.source, basis: d.anchor.basis })}` : '—'}</span>
  </div>`));

  // ---------- (1) evidencia — bento 8/4
  const weekH = ev.available ? ev.week_hours : null;
  const planned = ev.week_planned || 13;
  const maxBar = Math.max(planned, ...(ev.weeks || []).map(w => w.evidence));
  const weeks = (ev.weeks || []);
  const bars = weeks.map((w, i) => {
    const h = maxBar ? Math.max(2, Math.round(100 * w.evidence / maxBar)) : 2;
    const d0 = w.week_start.slice(5).replace('-', '/');
    return `<div class="wb ${i === weeks.length - 1 ? 'cur' : ''} ${!w.evidence ? 'empty' : ''}" title="Semana del ${fmtDate(w.week_start)}: ${num(w.evidence, 1)} h de ${num(w.planned, 1)} planeadas"><i style="height:${w.evidence ? h : 2}%"></i><span>${d0}</span></div>`;
  }).join('');
  // "no disponible" y "cero" NO se dibujan igual (CLAUDE.md): si la base de GMAT-Tutor no se pudo leer
  // se muestra un guion; si se leyó y no hay intentos, el dato existe y es "Nunca", con los días que van.
  const noDisponible = !ev.available;
  const nunca = ev.available && ev.days_since_last_attempt == null;
  const diasDePlan = ev.plan_start
    ? Math.max(0, Math.round((new Date(d.today) - new Date(ev.plan_start)) / 86400000))
    : null;
  const sinceTxt = noDisponible ? '—' : (nunca ? 'Nunca' : ev.days_since_last_attempt);
  const sinceNote = noDisponible
    ? `GMAT-Tutor no se pudo leer: ${esc(ev.error || '')}. Se muestra como no disponible, no como cero.`
    : nunca
      ? `Cero intentos registrados en GMAT-Tutor.${diasDePlan != null ? ` Van ${diasDePlan} ${plural(diasDePlan, 'día', 'días')} desde el arranque del plan sin uno solo.` : ''}`
      : `${ev.attempts} ${plural(ev.attempts, 'intento', 'intentos')} en total · último ${esc((ev.last_attempt_at || '').slice(0, 10))}`;

  // La gráfica solo se dibuja cuando hay historia real: rellenar ocho semanas con celdas vacías
  // inventa un pasado que no existe (el plan arrancó hace poco).
  const semanasConDatos = weeks.length;
  const hayGrafica = ev.available && semanasConDatos >= 3;
  const todoCero = ev.available && semanasConDatos > 0 && weeks.every(w => !w.evidence);
  const chartHtml = hayGrafica
    ? `<div class="week-chart" style="grid-template-columns:repeat(${semanasConDatos},1fr)"><span class="goal">${num(planned, 0)} h / semana</span>${bars}${todoCero ? `<span class="none">${semanasConDatos} ${plural(semanasConDatos, 'semana', 'semanas')} sin una sola hora con evidencia</span>` : ''}</div>`
    : `<p class="chart-none">${noDisponible
        ? 'Sin gráfica: la evidencia no se pudo leer.'
        : `Sin gráfica todavía: solo hay ${semanasConDatos} ${plural(semanasConDatos, 'semana', 'semanas')} de historia desde el arranque del plan. Aparece a partir de la tercera. La referencia sigue siendo ${num(planned, 0)} h por semana.`}</p>`;

  root.appendChild(el(`<section class="bento">
    <div class="shell reveal b8"><div class="core" style="display:flex;flex-direction:column">
      <span class="eyebrow">Evidencia de la semana</span>
      <div class="hero-num" style="margin-top:1rem">
        <div class="display xl ${!weekH ? 'zero' : ''} num">${ev.available ? num(weekH, 1) : '—'}<span class="unit">/ ${num(planned, 0)} h</span></div>
        <div style="flex:1;min-width:220px">${chartHtml}</div>
      </div>
      <p class="lede" style="margin-top:auto;padding-top:2rem">${ev.available
        ? `Horas reales leídas de GMAT-Tutor: intentos y sesiones cerradas. Desde el ${esc(fmtDate(ev.plan_start))}: <b>${num(ev.evidence_hours, 1)} h</b> con evidencia de ${num(ev.planned, 0)} planeadas.`
        : 'Las horas se leen de GMAT-Tutor; marcar "estudié" a mano no cuenta.'}</p>
    </div></div>
    <div class="shell reveal b4"><div class="core" style="display:flex;flex-direction:column;gap:1.5rem">
      <div>
        <span class="eyebrow">Último intento de GMAT</span>
        <div class="display l ${noDisponible || nunca ? 'zero' : ''} ${nunca ? 'word' : 'num'}" style="margin-top:.75rem">${sinceTxt}<span class="unit">${noDisponible || nunca ? '' : plural(ev.days_since_last_attempt, 'día', 'días')}</span></div>
        ${noDisponible ? '<span class="tag" style="margin-top:.5rem;display:inline-block">no disponible</span>' : ''}
        <p class="small muted" style="margin-top:.5rem">${sinceNote}</p>
      </div>
      <div style="border-top:1px solid var(--ink-4);padding-top:1.25rem">
        <span class="eyebrow">Deuda acumulada</span>
        <div class="display l ${ev.available && ev.debt > 0 ? '' : 'zero'} num" style="margin-top:.75rem">${ev.available ? num(ev.debt, 1) : '—'}<span class="unit">h</span></div>
        <p class="small muted" style="margin-top:.5rem">Planeadas menos evidencia desde el arranque. No se reinicia sola.</p>
        <button class="btn ghost sm" id="replan-btn" style="margin-top:.75rem">Registrar replanificación</button>
      </div>
    </div></div>
  </section>`));

  // ---------- (2) bloqueo raíz — 12
  const m = rb.milestone;
  let title, why, extra = '';
  if (rb.kind === 'diagnostico') {
    title = `El <em>Examen de Práctica Oficial 1</em> sigue sin presentarse.`;
    why = `${esc(rb.text)} Fecha límite segura ${m ? dateMark({ date: m.due, source: m.source, basis: m.basis }) : '—'} (${m ? days(m.days_left) : '—'}). Este hito se marca solo cuando GMAT-Tutor lo registre; aquí no hay casilla.`;
  } else if (rb.kind === 'umbral') {
    title = `Diagnóstico hecho. Falta fijar el <em>umbral</em> del go/no-go.`;
    why = esc(rb.text);
    extra = `<div class="form-row" style="margin-top:1rem"><input type="number" id="umbral-in" placeholder="p. ej. 645" style="width:8rem"><button class="btn sm" id="umbral-btn">Fijar umbral</button></div>`;
  } else {
    title = m ? `Restricción activa: <em>${esc(m.title)}</em>.` : 'Sin hitos pendientes en la cadena.';
    why = m ? `Fecha límite segura ${dateMark({ date: m.due, source: m.source, basis: m.basis })} (${days(m.days_left)}), derivada de ${esc(m.anchor_title || '')}.${d.constraint_on_estimate ? ' Descansa sobre una fecha estimada: conviene verificarla.' : ''}` : '';
  }
  const chain = d.chain_gmat || [];
  root.appendChild(el(`<section class="bento">
    <div class="shell reveal b12 accent"><div class="core">
      <span class="eyebrow">Bloqueo raíz</span>
      <p class="blocker-title" style="margin-top:.9rem">${title}</p>
      <p class="why">${why}</p>${extra}
      ${chain.length ? `<div class="chain-strip">${chain.map(c => `<span class="step ${c.done ? 'done' : ''} ${ac && ac.id === c.id ? 'on' : ''}" title="${esc(c.title)}"><b>${esc(c.short)}</b> <span>${fmtDate(c.due, { year: false })}</span></span>`).join('')}</div>` : ''}
      ${ac && rb.kind !== 'restriccion' ? `<p class="small muted" style="margin-top:1.1rem">Restricción activa de la cadena: <b>${esc(ac.title)}</b> · ${dateMark({ date: ac.due, source: ac.source, basis: ac.basis })} · ${days(ac.days_left)}${d.constraint_on_estimate ? ' · <span class="tag ghost">sobre estimado</span>' : ''}</p>` : ''}
      ${d.anchor ? `<p class="xs faint" style="margin-top:.4rem">Ancla: ${esc(d.anchor.school)} ${esc(d.anchor.round)} · ${dateMark({ date: d.anchor.deadline, source: d.anchor.source, basis: d.anchor.basis })} · ${d.anchor_mode === 'capturadas' ? 'la más temprana de tus aplicaciones' : 'la más temprana de todas las escuelas (aún no hay aplicaciones capturadas)'}.</p>` : ''}
    </div></div>
  </section>`));

  // ---------- (3) go/no-go — 4/8
  const resolved = !!g.resuelto_en;
  const total = g.total_days || 88, left = Math.max(0, g.days_to_resolution), pct = total ? Math.min(1, Math.max(0, (total - left) / total)) : 0;
  const R = 56, C = 2 * Math.PI * R;
  const estado = {
    'bloqueado-sin-umbral': 'Umbral sin fijar: requiere el diagnóstico.',
    'pendiente-score': `Umbral ${g.umbral}. Falta el score oficial.`,
    'evaluable': `Umbral ${g.umbral} · score ${g.score_oficial} → ${g.cumple ? 'cumple' : 'no cumple'}.`,
  }[g.estado] || (g.estado.startsWith('resuelto') ? `Resuelto como ${g.resultado} el ${esc((g.resuelto_en || '').slice(0, 10))}.` : g.estado);
  root.appendChild(el(`<section class="bento">
    <div class="shell reveal b4"><div class="core" style="display:flex;gap:1.25rem;align-items:center">
      <div class="ring"><svg viewBox="0 0 132 132"><circle class="track" cx="66" cy="66" r="${R}"/><circle class="prog" cx="66" cy="66" r="${R}" stroke-dasharray="${C}" stroke-dashoffset="${C * (1 - pct)}"/></svg>
        <div class="c"><b class="num">${resolved ? esc(g.resultado) : left}</b><small>${resolved ? 'resuelto' : plural(left, 'día', 'días')}</small></div></div>
      <div>
        <span class="eyebrow">Go / no-go</span>
        <p class="small" style="margin-top:.6rem"><b>${esc(fmtDate(g.fecha_resolucion, { long: true }))}</b></p>
        <p class="small muted" style="margin-top:.35rem">${esc(estado)}</p>
        <p class="xs faint" style="margin-top:.35rem">${Math.round(pct * 100)} % del camino transcurrido.</p>
        <div class="form-row" style="margin-top:.75rem">
          ${resolved ? `<button class="btn ghost xs" id="gate-reopen">Reabrir</button>` : `<button class="btn ghost xs" data-resolve="go">go</button><button class="btn ghost xs" data-resolve="no-go">no-go</button>`}
        </div>
      </div>
    </div></div>
    <div class="shell reveal b8"><div class="core">
      <span class="eyebrow">Vencidos y próximos 14 días</span>
      <div style="margin-top:.75rem">${renderChainMini(d.overdue, d.soon)}</div>
    </div></div>
  </section>`));

  // ---------- (4) tareas del día
  const tasks = d.tasks || [];
  root.appendChild(el(`<section class="bento">
    <div class="shell reveal b12 flat"><div class="core">
      <span class="eyebrow">Tareas del día</span>
      <ul class="list" id="task-list" style="margin-top:.5rem">${tasks.length ? tasks.map(taskRow).join('') : '<li class="empty">Sin tareas capturadas para hoy.</li>'}</ul>
      <form class="form-row" id="task-form" style="margin-top:1rem">
        <input type="text" name="title" placeholder="Nueva tarea concreta (p. ej. agendar el Practice Exam 1)" style="flex:1;min-width:14rem" required>
        <select name="frente"><option value="">frente…</option>${FRENTES.map(f => `<option value="${f}">${frenteLabel(f)}</option>`).join('')}</select>
        <input type="date" name="due_date" value="${esc(d.today)}">
        <button class="btn sm" type="submit">Agregar <span class="arr">↑</span></button>
      </form>
      <p class="xs faint" style="margin-top:.75rem">Una tarea marcada no suma horas. Las horas entran solo por evidencia.</p>
      <div class="form-row" style="margin-top:1rem;justify-content:flex-end"><button class="btn ghost sm" id="brain-btn" title="Escribe un .md con el estado de hoy en 19.Second-brain/raw/inbox/">Exportar estado al segundo cerebro <span class="arr">→</span></button></div>
    </div></div>
  </section>`));

  // ---------- handlers
  root.querySelector('#task-form').addEventListener('submit', async (e) => {
    e.preventDefault(); const f = e.target;
    try { await api.post('/api/tasks', { title: f.title.value, frente: f.frente.value || null, due_date: f.due_date.value || null }); f.title.value = ''; toast('Tarea agregada'); rerender(); } catch (err) { toast(err.message); }
  });
  root.querySelectorAll('[data-task-done]').forEach(cb => cb.addEventListener('change', async (e) => {
    try { await api.put('/api/tasks/' + e.target.dataset.taskDone, { status: e.target.checked ? 'hecha' : 'pendiente' }); rerender(); } catch (err) { toast(err.message); }
  }));
  root.querySelectorAll('[data-task-del]').forEach(b => b.addEventListener('click', async (e) => {
    try { await api.del('/api/tasks/' + e.currentTarget.dataset.taskDel); rerender(); } catch (err) { toast(err.message); }
  }));
  root.querySelectorAll('[data-resolve]').forEach(b => b.addEventListener('click', async (e) => {
    const r = e.currentTarget.dataset.resolve;
    if (!confirm(`Resolver la compuerta como "${r}". Todo el calendario se recalcula a la otra vía; no se pierde nada capturado. ¿Continuar?`)) return;
    const note = prompt('Nota (opcional): qué score, qué decisión, por qué.') || null;
    try { const res = await api.post('/api/gate/resolve', { result: r, note }); toast('Compuerta resuelta: ' + r + ' · ' + viaLabel(res.via)); rerender(); } catch (err) { toast(err.message); }
  }));
  const ro = root.querySelector('#gate-reopen');
  if (ro) ro.addEventListener('click', async () => { if (!confirm('¿Reabrir la compuerta y volver a la vía 2027?')) return; try { await api.post('/api/gate/reopen'); rerender(); } catch (err) { toast(err.message); } });
  const ub = root.querySelector('#umbral-btn');
  if (ub) ub.addEventListener('click', async () => {
    try { await api.put('/api/gate/umbral', { umbral: Number(root.querySelector('#umbral-in').value) }); toast('Umbral fijado'); rerender(); } catch (err) { toast(err.message); }
  });
  root.querySelector('#replan-btn').addEventListener('click', async () => {
    const h = prompt('Horas a descontar de la deuda (replanificación explícita):'); if (!h) return;
    const note = prompt('Motivo (obligatorio):'); if (!note) { toast('La replanificación requiere nota'); return; }
    try { await api.post('/api/hours/replan', { hours: Number(h), note }); toast('Replanificación registrada'); rerender(); } catch (err) { toast(err.message); }
  });
  root.querySelector('#brain-btn').addEventListener('click', async () => {
    try { const r = await api.post('/api/export/brain'); toast('Exportado: ' + r.path.split(/[\/]/).pop()); } catch (err) { toast(err.message); }
  });
  function rerender() { render(root, params, ctx).then(() => ctx.reveal && ctx.reveal()); }
}

function taskRow(t) {
  return `<li class="${t.status === 'hecha' ? 'done' : ''}">
    <input type="checkbox" class="check" data-task-done="${t.id}" ${t.status === 'hecha' ? 'checked' : ''}>
    <span class="what">${esc(t.title)}</span>
    <span class="who">${t.frente ? esc(frenteLabel(t.frente)) : ''}${t.due_date ? ' · ' + esc(fmtDate(t.due_date, { year: false })) : ''}</span>
    <button class="btn danger xs" data-task-del="${t.id}" title="Eliminar">×</button></li>`;
}

function renderChainMini(overdue, soon) {
  const rows = [...overdue.map(m => ({ ...m, _over: true })), ...soon];
  if (!rows.length) return '<p class="empty">Nada vencido ni próximo en la cadena.</p>';
  return `<ul class="list">${rows.map(m => `<li class="${m._over ? 'overdue' : ''}">
    <span class="when">${dateMark({ date: m.due, source: m.source, basis: m.basis }, { year: false })}</span>
    <span class="what"><span class="fr ${esc(m.frente)}"></span>${esc(m.title)} <span class="faint xs">${esc(frenteLabel(m.frente))}${m.evidence_key ? ' · evidencia' : ''}</span></span>
    <span class="who">${daysShort(m.days_left)}</span></li>`).join('')}</ul>
  <p class="xs faint" style="margin-top:.6rem">Vista completa en <a href="#calendario">Calendario</a>.</p>`;
}
